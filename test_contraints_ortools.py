import pytest
from datetime import date, timedelta

from OR_Tool_scheduler import Timeslot, Instrument, Beamtime, TimeTable, Availability, AvailabilityType
from OR_Tool_scheduler import solve_with_ortools  # renamed OR-Tools solver
                                             # you add a small wrapper (below)

# run the test from a console with pytest test_constraints_ortools.py

# --------------------------------------------------------------------
# Helper: a wrapper that returns the solution mapping instead of printing
# --------------------------------------------------------------------
def solve_with_ortools_single(tt):
    """
    Runs the OR-tools model and returns:
       {
         beamtime_id: assigned_timeslot (Timeslot)   OR   beamtime_id: {"start": Timeslot, "end": Timeslot}
         "objective": objective_value
       }
    The solver implementation may return either a single Timeslot (legacy) or a dict with "start"/"end".
    This wrapper just forwards return_solution=True to the solver.
    """
    result = solve_with_ortools(tt, return_solution=True)
    return result

# Helper to normalize solver output (support both legacy and interval return formats)
def _get_start_end(sol, bt_id):
    entry = sol[bt_id]
    if isinstance(entry, dict):
        start = entry["start"]
        end = entry["end"]
    else:
        # legacy single-slot format: start == end
        start = entry
        end = entry
    return start, end

# --------------------------------------------------------------------
# Shared setup helpers
# --------------------------------------------------------------------

def make_timeslots(*dates):
    timeslots = []
    for i, d in enumerate(dates):
        ts = Timeslot(i, d)
        timeslots.append(ts)
    return timeslots

instrument1 = Instrument(1, "instrument1")
instrument2 = Instrument(2, "instrument2")

# --------------------------------------------------------------------
# TEST 1 — instrument_conflict
# --------------------------------------------------------------------
def test_instrument_conflict():
    # Two timeslots
    ts1, ts2 = make_timeslots(date(2024, 1, 4), date(2024, 1, 5))

    # Two beamtimes with SAME instrument → must be on different days
    bt1 = Beamtime(1, "env1", "LC1", "G1", instrument1)
    bt2 = Beamtime(2, "env2", "LC2", "G2", instrument1)

    # TimeTable (no availability needed)
    tt = TimeTable([], [ts1, ts2], [instrument1], [bt1, bt2])

    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    range1 = set(range(s1.id, e1.id + 1))
    range2 = set(range(s2.id, e2.id + 1))

    assert range1.isdisjoint(range2), "Beamtimes sharing an instrument must not share a day"


# --------------------------------------------------------------------
# TEST 2 — local_contact_conflict
# --------------------------------------------------------------------
def test_local_contact_conflict():
    ts1, ts2 = make_timeslots(date(2024, 1, 4), date(2024, 1, 5))

    bt1 = Beamtime(1, "env1", "LCX", "G1", instrument1)
    bt2 = Beamtime(2, "env2", "LCX", "G2", instrument2)

    tt = TimeTable([], [ts1, ts2], [instrument1, instrument2], [bt1, bt2])

    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    range1 = set(range(s1.id, e1.id + 1))
    range2 = set(range(s2.id, e2.id + 1))

    assert range1.isdisjoint(range2), "Local-contact conflict: LCX cannot supervise two beamtimes same day"


# --------------------------------------------------------------------
# TEST 3 — user_group_conflict
# --------------------------------------------------------------------
def test_user_group_conflict():
    ts1, ts2 = make_timeslots(date(2024, 1, 4), date(2024, 1, 5))

    bt1 = Beamtime(1, "env1", "LC1", "G1", instrument1)
    bt2 = Beamtime(2, "env2", "LC2", "G1", instrument2)

    tt = TimeTable([], [ts1, ts2], [instrument1, instrument2], [bt1, bt2])

    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    range1 = set(range(s1.id, e1.id + 1))
    range2 = set(range(s2.id, e2.id + 1))

    assert range1.isdisjoint(range2), "User group conflict: same group cannot run two experiments same day"


# --------------------------------------------------------------------
# TEST 4 — user_group_instrument_stability (reward adjacency)
# --------------------------------------------------------------------
def test_user_group_instrument_stability():
    ts1, ts2, ts3 = make_timeslots(
        date(2024, 1, 4),  # Thu
        date(2024, 1, 5),  # Fri
        date(2024, 1, 6)   # Sat
    )

    # Two beamtimes, same group & instrument → reward for consecutive days
    bt1 = Beamtime(1, "envA", "LC1", "G1", instrument1)
    bt2 = Beamtime(2, "envB", "LC2", "G1", instrument1)

    tt = TimeTable([], [ts1, ts2, ts3], [instrument1], [bt1, bt2])

    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    # consider start ids for adjacency
    assert abs(s2.id - s1.id) <= 1, "Optimization should pull same‑group same‑instrument beamtimes together"


# --------------------------------------------------------------------
# TEST 5 — environment_instrument_stability (penalty for far apart)
# --------------------------------------------------------------------
def test_environment_instrument_stability_far_apart_penalised():
    ts = make_timeslots(
        date(2024, 1, 4),
        date(2024, 1, 6),
        date(2024, 1, 10),
        date(2024, 1, 20)
    )

    bt1 = Beamtime(1, "envX", "LC1", "G1", instrument1)
    bt2 = Beamtime(2, "envX", "LC2", "G2", instrument1)

    tt = TimeTable([], ts, [instrument1], [bt1, bt2])

    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    assert abs(s1.id - s2.id) <= 1, \
        "Environment + instrument stability should keep related beamtimes close"


# --------------------------------------------------------------------
# TEST 6 — weekend adjacency reward
# --------------------------------------------------------------------
def test_same_sample_environment_over_weekend():
    # Saturday + Sunday + Monday
    ts_sat, ts_sun, ts_mon = make_timeslots(
        date(2024, 1, 6),  # Sat
        date(2024, 1, 7),  # Sun
        date(2024, 1, 8)   # Mon
    )

    bt1 = Beamtime(1, "envW", "LC1", "G1", instrument1)
    bt2 = Beamtime(2, "envW", "LC2", "G1", instrument1)

    tt = TimeTable([], [ts_sat, ts_sun, ts_mon], [instrument1], [bt1, bt2])
    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    assert (s1.day.weekday() == 5 and s2.day.weekday() == 6) or \
           (s1.day.weekday() == 6 and s2.day.weekday() == 5), \
           "Weekend adjacency should be rewarded (Sat/Sun)"


# --------------------------------------------------------------------
# TEST 7 — unavailable user group (hard constraint)
# --------------------------------------------------------------------
def test_unavailable_usergroup():
    ts1, ts2 = make_timeslots(date(2024, 1, 4), date(2024, 1, 5))

    av = Availability("G1", date(2024, 1, 4),date(2024, 1, 4), AvailabilityType.UNAVAILABLE)

    bt = Beamtime(1, "env", "LC", "G1", instrument1)

    tt = TimeTable([av], [ts1, ts2], [instrument1], [bt])
    sol = solve_with_ortools_single(tt)

    s, e = _get_start_end(sol, 1)

    assert s.day != date(2024, 1, 4), \
        "Beamtime must not be scheduled on an unavailable day"



# --------------------------------------------------------------------
# NEW TEST A — multi-day NoOverlap: instrument-level enforcement
# --------------------------------------------------------------------
def test_multi_day_no_overlap_instrument():
    # 5 consecutive days
    ts = [Timeslot(i, date(2024, 1, 1) + timedelta(days=i)) for i in range(5)]

    # Two beamtimes share the same instrument and each are 2-day long.
    bt1 = Beamtime(1, "envA", "LCA", "G1", instrument1, duration_days=2)
    bt2 = Beamtime(2, "envB", "LCB", "G2", instrument1, duration_days=2)

    tt = TimeTable([], ts, [instrument1], [bt1, bt2])
    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    range1 = set(range(s1.id, e1.id + 1))
    range2 = set(range(s2.id, e2.id + 1))

    assert range1.isdisjoint(range2), "Intervals sharing an instrument must not overlap (NoOverlap)"


# --------------------------------------------------------------------
# NEW TEST B — multi-day NoOverlap: local_contact-level enforcement
# --------------------------------------------------------------------
def test_multi_day_no_overlap_local_contact():
    # 6 consecutive days
    ts = [Timeslot(i, date(2024, 2, 1) + timedelta(days=i)) for i in range(6)]

    # Two beamtimes share the same local contact and have multi-day durations
    bt1 = Beamtime(1, "envA", "LCX", "G1", instrument1, duration_days=3)
    bt2 = Beamtime(2, "envB", "LCX", "G2", instrument2, duration_days=2)

    tt = TimeTable([], ts, [instrument1, instrument2], [bt1, bt2])
    sol = solve_with_ortools_single(tt)

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    range1 = set(range(s1.id, e1.id + 1))
    range2 = set(range(s2.id, e2.id + 1))

    assert range1.isdisjoint(range2), "Intervals sharing a local contact must not overlap (NoOverlap)"


# --------------------------------------------------------------------
# NEW TEST C — multi-day respects unavailability across covered days
# --------------------------------------------------------------------
def test_multi_day_respects_unavailability():
    # 5 consecutive days
    ts = [Timeslot(i, date(2024, 3, 1) + timedelta(days=i)) for i in range(5)]

    # Beam of duration 2 for group G1
    bt = Beamtime(1, "envX", "LCC", "G1", instrument1, duration_days=2)

    # Mark the middle day (index 2) as unavailable for G1
    unavailable = Availability("G1", ts[2].day, ts[2].day, AvailabilityType.UNAVAILABLE)

    tt = TimeTable([unavailable], ts, [instrument1], [bt])
    sol = solve_with_ortools_single(tt)

    s, e = _get_start_end(sol, 1)
    covered = set(range(s.id, e.id + 1))

    assert ts[2].id not in covered, "Multi-day beam must not be scheduled to cover an unavailable day"