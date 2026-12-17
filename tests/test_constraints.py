"""
Unit and acceptance tests for all CP-SAT constraints and soft objectives.

Covers:
- Hard constraints: instrument conflict, local contact conflict, user group conflict,
  blackout unavailability, multi-day non-overlap, sliding recovery window,
  weekend setup change prohibition.
- Soft objectives: presence compactness, sample environment clustering,
  weekend adjacency reward, weekend start penalty, setup gap penalty, earliness.
"""

import pytest
from datetime import date, timedelta

from domain import (
    Timeslot,
    Instrument,
    Beamtime,
    TimeTable,
    Availability,
    AvailabilityType,
)
from scheduler_engine import solve_with_ortools


def make_timeslots(*dates):
    """Helper to construct Timeslot objects for arbitrary dates."""
    return [Timeslot(i, d) for i, d in enumerate(dates)]


def _get_start_end(sol, bt_id):
    """Extract start and end Timeslots from solution dictionary."""
    entry = sol[bt_id]
    if isinstance(entry, dict):
        return entry["start"], entry["end"]
    return entry, entry


inst1 = Instrument(1, "ZOOM")
inst2 = Instrument(2, "SANS2D")


# ====================================================================
# 1. HARD RESOURCE EXCLUSIVITY CONSTRAINTS
# ====================================================================

def test_instrument_conflict():
    """Two beamtimes on the same instrument must not share a day."""
    ts1, ts2 = make_timeslots(date(2026, 1, 4), date(2026, 1, 5))
    bt1 = Beamtime(1, "env1", "LC1", "G1", inst1)
    bt2 = Beamtime(2, "env2", "LC2", "G2", inst1)
    tt = TimeTable([], [ts1, ts2], [inst1], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    assert s1.id != s2.id, "Beamtimes on same instrument must not share a day"


def test_local_contact_conflict():
    """Staff member cannot supervise two beamtimes on the same day."""
    ts1, ts2 = make_timeslots(date(2026, 1, 4), date(2026, 1, 5))
    bt1 = Beamtime(1, "env1", "LCX", "G1", inst1)
    bt2 = Beamtime(2, "env2", "LCX", "G2", inst2)
    tt = TimeTable([], [ts1, ts2], [inst1, inst2], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    assert s1.id != s2.id, "LCX cannot supervise two beamtimes on the same day"


def test_user_group_conflict():
    """Same user group cannot run two experiments on the same day."""
    ts1, ts2 = make_timeslots(date(2026, 1, 4), date(2026, 1, 5))
    bt1 = Beamtime(1, "env1", "LC1", "G1", inst1)
    bt2 = Beamtime(2, "env2", "LC2", "G1", inst2)
    tt = TimeTable([], [ts1, ts2], [inst1, inst2], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    assert s1.id != s2.id, "Same user group cannot run two experiments on the same day"


def test_multi_day_no_overlap_instrument():
    """Multi-day beamtimes on same instrument must not overlap on any day."""
    ts = [Timeslot(i, date(2026, 1, 1) + timedelta(days=i)) for i in range(5)]
    bt1 = Beamtime(1, "envA", "LCA", "G1", inst1, duration_days=2)
    bt2 = Beamtime(2, "envB", "LCB", "G2", inst1, duration_days=2)
    tt = TimeTable([], ts, [inst1], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    range1 = set(range(s1.id, e1.id + 1))
    range2 = set(range(s2.id, e2.id + 1))
    assert range1.isdisjoint(range2), "Multi-day intervals on same instrument must be disjoint"


def test_multi_day_no_overlap_local_contact():
    """Multi-day beamtimes supervised by same LC must not overlap on any day."""
    ts = [Timeslot(i, date(2026, 2, 1) + timedelta(days=i)) for i in range(6)]
    bt1 = Beamtime(1, "envA", "LCX", "G1", inst1, duration_days=3)
    bt2 = Beamtime(2, "envB", "LCX", "G2", inst2, duration_days=2)
    tt = TimeTable([], ts, [inst1, inst2], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    range1 = set(range(s1.id, e1.id + 1))
    range2 = set(range(s2.id, e2.id + 1))
    assert range1.isdisjoint(range2), "Multi-day intervals for same LC must be disjoint"


# ====================================================================
# 2. UNAVAILABILITY CONSTRAINTS
# ====================================================================

def test_unavailable_usergroup():
    """Single-day experiment must not be scheduled on unavailable date."""
    ts1, ts2 = make_timeslots(date(2026, 1, 4), date(2026, 1, 5))
    av = Availability("G1", date(2026, 1, 4), date(2026, 1, 4), AvailabilityType.UNAVAILABLE)
    bt = Beamtime(1, "env", "LC", "G1", inst1)
    tt = TimeTable([av], [ts1, ts2], [inst1], [bt])

    sol = solve_with_ortools(tt, return_solution=True)
    s, e = _get_start_end(sol, 1)
    assert s.day == date(2026, 1, 5), "Must be scheduled on available day"


def test_multi_day_respects_unavailability():
    """Multi-day experiment must not cover any day marked unavailable."""
    ts = [Timeslot(i, date(2026, 3, 1) + timedelta(days=i)) for i in range(5)]
    bt = Beamtime(1, "envX", "LCC", "G1", inst1, duration_days=2)
    av = Availability("G1", ts[2].day, ts[2].day, AvailabilityType.UNAVAILABLE)
    tt = TimeTable([av], ts, [inst1], [bt])

    sol = solve_with_ortools(tt, return_solution=True)
    s, e = _get_start_end(sol, 1)
    covered = set(range(s.id, e.id + 1))
    assert ts[2].id not in covered, "Multi-day experiment must not cover unavailable day"


# ====================================================================
# 3. ADVANCED CONSTRAINTS (Recovery Window & Weekend Setup Change)
# ====================================================================

def test_recovery_window_enforced():
    """
    In a 10-day cycle with recovery_window = 5, any sliding 5-day window
    can have at most 4 active days, ensuring at least one recovery day per window.
    With 8 1-day beamtimes scheduled across 10 days, the solver must distribute
    them so no 5-day window is fully active.
    """
    ts = [Timeslot(i, date(2026, 1, 1) + timedelta(days=i)) for i in range(10)]
    # 8 1-day experiments across 10 days
    beams = [Beamtime(i, "env", f"LC{i}", f"G{i}", inst1, duration_days=1) for i in range(1, 9)]
    tt = TimeTable([], ts, [inst1], beams)

    sol = solve_with_ortools(tt, return_solution=True, recovery_window=5)
    assert sol is not None, "8 beams on 10 days with recovery_window=5 should be solvable"

    # Verify that in any window of 5 consecutive days, <= 4 are active
    active_days = set()
    for bt in beams:
        s, e = _get_start_end(sol, bt.id)
        for slot in range(s.id, e.id + 1):
            active_days.add(slot)

    assert len(active_days) == 8
    for start_slot in range(10 - 5 + 1):
        window = set(range(start_slot, start_slot + 5))
        active_in_window = window.intersection(active_days)
        assert len(active_in_window) <= 4, (
            f"Recovery window violated in window {start_slot}..{start_slot+4}: {len(active_in_window)} active days"
        )


def test_recovery_window_allows_maintenance_day():
    """
    Maintenance Day should not count as an active user experiment day,
    thereby satisfying the recovery requirement without leaving an unallocated gap.
    """
    ts = [Timeslot(i, date(2026, 1, 1) + timedelta(days=i)) for i in range(5)]
    # 4 user experiments and 1 maintenance day on day 3 (index 2)
    beams = [
        Beamtime(1, "env", "LC1", "G1", inst1, duration_days=1),
        Beamtime(2, "env", "LC2", "G2", inst1, duration_days=1),
        Beamtime(3, "None", "SANS", "Maintenance Day", inst1, duration_days=1),
        Beamtime(4, "env", "LC4", "G4", inst1, duration_days=1),
        Beamtime(5, "env", "LC5", "G5", inst1, duration_days=1),
    ]
    # Restrict maintenance day to day 3
    av_maint1 = Availability("Maintenance Day", ts[0].day, ts[1].day, AvailabilityType.UNAVAILABLE)
    av_maint2 = Availability("Maintenance Day", ts[3].day, ts[4].day, AvailabilityType.UNAVAILABLE)
    tt = TimeTable([av_maint1, av_maint2], ts, [inst1], beams)

    sol = solve_with_ortools(tt, return_solution=True, recovery_window=5)
    assert sol is not None
    # All 5 days should be scheduled because Maintenance Day acts as the recovery day
    scheduled = [bt.id for bt in beams if sol[bt.id]["start"] is not None]
    assert len(scheduled) == 5, "All 5 slots should be filled with maintenance acting as recovery"


def test_weekend_setup_change_prohibited():
    """
    When no_weekend_setup_change=True, two consecutive experiments on the same
    instrument with DIFFERENT sample environments cannot transition on Saturday or Sunday.
    """
    # Horizon: Thursday (May 7), Friday (May 8), Saturday (May 9), Sunday (May 10), Monday (May 11)
    dates = [date(2026, 5, 7) + timedelta(days=i) for i in range(5)]
    ts = make_timeslots(*dates)

    # bt1 uses 'SC', bt2 uses '7T' (different envs)
    bt1 = Beamtime(1, "SC", "LC1", "G1", inst1, duration_days=1)
    bt2 = Beamtime(2, "7T", "LC2", "G2", inst1, duration_days=1)

    # Force bt1 to Friday (May 8)
    av1 = Availability("G1", date(2026, 5, 7), date(2026, 5, 7), AvailabilityType.UNAVAILABLE)
    av2 = Availability("G1", date(2026, 5, 9), date(2026, 5, 11), AvailabilityType.UNAVAILABLE)

    # Force bt2 to either Saturday (May 9) or Monday (May 11)
    av3 = Availability("G2", date(2026, 5, 7), date(2026, 5, 8), AvailabilityType.UNAVAILABLE)
    av4 = Availability("G2", date(2026, 5, 10), date(2026, 5, 10), AvailabilityType.UNAVAILABLE)

    tt = TimeTable([av1, av2, av3, av4], ts, [inst1], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True, no_weekend_setup_change=True)
    assert sol is not None

    s1, e1 = _get_start_end(sol, 1)
    s2, e2 = _get_start_end(sol, 2)

    assert s1.day == date(2026, 5, 8), "bt1 must be on Friday"
    # Transition onto Saturday would be back-to-back setup change on weekend, which is forbidden
    assert s2.day != date(2026, 5, 9), "bt2 must NOT start on Saturday (forbidden weekend setup change)"
    assert s2.day == date(2026, 5, 11), "bt2 must be pushed to Monday"


def test_weekend_setup_change_allowed_for_same_env():
    """
    When no_weekend_setup_change=True, back-to-back transition IS permitted on weekends
    if both experiments share the SAME sample environment.
    """
    dates = [date(2026, 5, 8), date(2026, 5, 9)]  # Friday, Saturday
    ts = make_timeslots(*dates)

    # Both use 'SC'
    bt1 = Beamtime(1, "SC", "LC1", "G1", inst1, duration_days=1)
    bt2 = Beamtime(2, "SC", "LC2", "G2", inst1, duration_days=1)
    tt = TimeTable([], ts, [inst1], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True, no_weekend_setup_change=True)
    assert sol is not None
    s1, _ = _get_start_end(sol, 1)
    s2, _ = _get_start_end(sol, 2)
    # Both are scheduled on Friday and Saturday
    days = {s1.day, s2.day}
    assert days == {date(2026, 5, 8), date(2026, 5, 9)}


# ====================================================================
# 4. SOFT OBJECTIVES (Compactness, Far, Weekend, Earliness)
# ====================================================================

def test_user_group_instrument_stability():
    """Compactness objective pulls same-group same-instrument beamtimes into consecutive slots."""
    ts = make_timeslots(date(2026, 1, 4), date(2026, 1, 5), date(2026, 1, 6))
    bt1 = Beamtime(1, "envA", "LC1", "G1", inst1)
    bt2 = Beamtime(2, "envB", "LC2", "G1", inst1)
    tt = TimeTable([], ts, [inst1], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, _ = _get_start_end(sol, 1)
    s2, _ = _get_start_end(sol, 2)
    assert abs(s2.id - s1.id) <= 1, "Compactness should pull related beamtimes together"


def test_environment_instrument_stability_far_apart_penalised():
    """Sample environment setup stability keeps same-env beamtimes close."""
    ts = make_timeslots(
        date(2026, 1, 4),
        date(2026, 1, 6),
        date(2026, 1, 10),
        date(2026, 1, 20)
    )
    bt1 = Beamtime(1, "envX", "LC1", "G1", inst1)
    bt2 = Beamtime(2, "envX", "LC2", "G2", inst1)
    tt = TimeTable([], ts, [inst1], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, _ = _get_start_end(sol, 1)
    s2, _ = _get_start_end(sol, 2)
    assert abs(s1.id - s2.id) <= 1, "Same environment should be clustered"


def test_gap_between_diff_env_soft_penalty():
    """gap_between_diff_env adds soft_w penalty when different environments run back-to-back."""
    ts = make_timeslots(date(2026, 1, 4), date(2026, 1, 5), date(2026, 1, 6))
    bt1 = Beamtime(1, "envA", "LC1", "G1", inst1, duration_days=1)
    bt2 = Beamtime(2, "envB", "LC2", "G2", inst1, duration_days=1)
    tt = TimeTable([], ts, [inst1], [bt1, bt2])

    # When gap_between_diff_env=False, back-to-back has no setup penalty
    sol_no_gap = solve_with_ortools(tt, return_solution=True, gap_between_diff_env=False, soft_w=5)
    # When gap_between_diff_env=True, solver prefers to place a gap day between them if possible
    sol_gap = solve_with_ortools(tt, return_solution=True, gap_between_diff_env=True, soft_w=5)

    s1, e1 = _get_start_end(sol_gap, 1)
    s2, e2 = _get_start_end(sol_gap, 2)
    # Solver will separate them by 1 day (e.g. slots 0 and 2) to avoid b2b penalty
    assert abs(s1.id - s2.id) >= 2, "Solver should place a free gap day between different environments"


def test_weekend_start_penalty_avoids_weekend():
    """weekend_start_penalty forces solver to prefer weekday start over Saturday/Sunday."""
    # Friday (May 8) and Saturday (May 9)
    ts = make_timeslots(date(2026, 5, 8), date(2026, 5, 9))
    bt = Beamtime(1, "env", "LC", "G1", inst1, duration_days=1)
    tt = TimeTable([], ts, [inst1], [bt])

    sol = solve_with_ortools(tt, return_solution=True, weekend_start_penalty=100)
    s, _ = _get_start_end(sol, 1)
    assert s.day == date(2026, 5, 8), "Solver should avoid weekend start penalty by picking Friday"


def test_earliness_preference_pulls_early():
    """earliness_w > 0 pulls scheduled experiments to earlier timeslots."""
    ts = make_timeslots(date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3))
    bt = Beamtime(1, "env", "LC", "G1", inst1, duration_days=1)
    tt = TimeTable([], ts, [inst1], [bt])

    sol = solve_with_ortools(tt, return_solution=True, earliness_w=5)
    s, _ = _get_start_end(sol, 1)
    assert s.id == 0, "Earliness preference should place beamtime on the earliest slot (0)"


def test_same_sample_environment_over_weekend():
    """Weekend adjacency should reward scheduling on Saturday/Sunday."""
    ts = make_timeslots(date(2026, 1, 10), date(2026, 1, 11), date(2026, 1, 12))  # Sat, Sun, Mon
    bt1 = Beamtime(1, "envW", "LC1", "G1", inst1)
    bt2 = Beamtime(2, "envW", "LC2", "G1", inst1)
    tt = TimeTable([], ts, [inst1], [bt1, bt2])

    sol = solve_with_ortools(tt, return_solution=True)
    s1, _ = _get_start_end(sol, 1)
    s2, _ = _get_start_end(sol, 2)
    # Days should be Saturday and Sunday
    weekdays = {s1.day.weekday(), s2.day.weekday()}
    assert weekdays == {5, 6}, "Weekend adjacency should place experiments on Saturday & Sunday"


# ====================================================================
# 5. ACCEPTANCE TESTS FOR RESOLVED DEFECTS & SPECIFICATIONS
# ====================================================================

def test_over_subscribed_beams_dropped_gracefully():
    """
    VERIFICATION OF TD-01 FIX:
    When total beamtime requests exceed available capacity (e.g. 3 1-day experiments
    competing for 2 days on a single instrument), the solver must drop the lowest
    priority beam and return an OPTIMAL solution incurring unsched_penalty.
    """
    ts = make_timeslots(date(2026, 1, 1), date(2026, 1, 2))
    b1 = Beamtime(1, "env", "LC1", "G1", inst1, duration_days=1)
    b2 = Beamtime(2, "env", "LC2", "G2", inst1, duration_days=1)
    b3 = Beamtime(3, "env", "LC3", "G3", inst1, duration_days=1)
    tt = TimeTable([], ts, [inst1], [b1, b2, b3])

    sol = solve_with_ortools(tt, return_solution=True, unsched_penalty=1000)
    assert sol is not None, "Over-subscribed problem should be solvable by dropping one beam"
    scheduled_count = sum(1 for b in [b1, b2, b3] if sol[b.id]["start"] is not None)
    assert scheduled_count == 2, f"Expected 2 scheduled beams, got {scheduled_count}"
    assert sol["objective"] == 1000.0, f"Expected objective 1000.0 (one unsched penalty), got {sol['objective']}"


def test_lc_none_no_cross_instrument_conflict():
    """
    VERIFICATION OF TD-04 FIX:
    Beamtimes with local_contact='None' are unconstrained by staff coverage.
    Two experiments without an assigned local contact on different instruments
    can run simultaneously on the same day.
    """
    ts = make_timeslots(date(2026, 1, 1))
    b1 = Beamtime(1, "env", "None", "G1", inst1, duration_days=1)
    b2 = Beamtime(2, "env", "None", "G2", inst2, duration_days=1)
    tt = TimeTable([], ts, [inst1, inst2], [b1, b2])

    sol = solve_with_ortools(tt, return_solution=True)
    assert sol is not None, "LC None should not cause cross-instrument conflicts"
    assert sol[1]["start"] is not None and sol[2]["start"] is not None, "Both beams should be scheduled"


def test_compound_local_contact_disjunctive_assignment():
    """
    VERIFICATION OF COMPOUND LC SPECIFICATION:
    A compound local contact like 'JD/NM' means EITHER scientist can supervise.
    If 'JD' is busy supervising an experiment on ZOOM, 'NM' can supervise on SANS2D.
    If both 'JD' and 'NM' are busy, a third experiment cannot run on that day.
    """
    ts = make_timeslots(date(2026, 1, 1))
    # inst1 has JD, inst2 has JD/NM
    b1 = Beamtime(1, "env", "JD", "G1", inst1, duration_days=1)
    b2 = Beamtime(2, "env", "JD/NM", "G2", inst2, duration_days=1)
    tt = TimeTable([], ts, [inst1, inst2], [b1, b2])

    sol = solve_with_ortools(tt, return_solution=True)
    assert sol is not None, "Disjunctive compound LC should allow NM to cover b2"
    assert sol[1]["start"] is not None and sol[2]["start"] is not None

    # Now add a third instrument with NM busy:
    inst3 = Instrument(3, "LARMOR")
    b3 = Beamtime(3, "env", "NM", "G3", inst3, duration_days=1)
    tt_full = TimeTable([], ts, [inst1, inst2, inst3], [b1, b2, b3])
    sol_full = solve_with_ortools(tt_full, return_solution=True)
    assert sol_full is not None
    # Exactly 2 of the 3 can run because JD and NM can each supervise only one
    scheduled = sum(1 for b in [b1, b2, b3] if sol_full[b.id]["start"] is not None)
    assert scheduled == 2, f"Expected 2 scheduled beams when both staff are at capacity, got {scheduled}"


def test_friday_saturday_weekend_reward_awarded():
    """
    VERIFICATION OF TD-02 FIX:
    A Friday-Saturday pairing on the same user group correctly triggers the weekend
    adjacency reward (-med_w).
    """
    ts = make_timeslots(date(2026, 5, 7), date(2026, 5, 8), date(2026, 5, 9), date(2026, 5, 10))
    b1 = Beamtime(1, "env1", "LC1", "G1", inst1, duration_days=1)
    b2 = Beamtime(2, "env2", "LC2", "G1", inst1, duration_days=1)
    av1 = Availability("G1", date(2026, 5, 7), date(2026, 5, 7), AvailabilityType.UNAVAILABLE)
    av2 = Availability("G1", date(2026, 5, 10), date(2026, 5, 10), AvailabilityType.UNAVAILABLE)
    tt = TimeTable([av1, av2], ts, [inst1], [b1, b2])

    sol = solve_with_ortools(tt, return_solution=True, med_w=10, soft_w=0)
    assert sol is not None
    assert sol["objective"] == -10.0, f"Expected -10.0 (weekend reward awarded), got {sol['objective']}"


def test_sample_environment_weekend_reward():
    """
    VERIFICATION OF USER DECISION 1:
    The weekend reward applies also to experiments sharing the same sample environment,
    even when belonging to different user groups.
    """
    ts = make_timeslots(date(2026, 5, 8), date(2026, 5, 9))  # Friday, Saturday
    b1 = Beamtime(1, "SC", "LC1", "G1", inst1, duration_days=1)
    b2 = Beamtime(2, "SC", "LC2", "G2", inst1, duration_days=1)
    tt = TimeTable([], ts, [inst1], [b1, b2])

    sol = solve_with_ortools(tt, return_solution=True, med_w=10, soft_w=0)
    assert sol is not None
    assert sol["objective"] == -10.0, f"Expected -10.0 (sample environment weekend reward), got {sol['objective']}"


def test_preferred_dates_awarded_bonus():
    """
    VERIFICATION OF USER DECISION 2 (PREFERRED DATES):
    When a user group has a PREFERRED date range, scheduling the experiment
    on a preferred slot awards a -med_w bonus.
    """
    ts = make_timeslots(date(2026, 1, 1), date(2026, 1, 2))
    b = Beamtime(1, "env", "LC", "G1", inst1, duration_days=1)
    pref = Availability("G1", date(2026, 1, 1), date(2026, 1, 1), AvailabilityType.PREFERRED)
    tt = TimeTable([pref], ts, [inst1], [b])

    # With med_w=15, preferred placement gives objective -15
    sol = solve_with_ortools(tt, return_solution=True, med_w=15)
    assert sol is not None
    assert sol[1]["start"].day == date(2026, 1, 1)
    assert sol["objective"] == -15.0


def test_earliness_unscheduled_beams_zero_penalty():
    """
    VERIFICATION OF TD-03 FIX:
    Unscheduled beamtimes do not contribute their dummy start slot to the earliness objective.
    """
    ts = make_timeslots(date(2026, 1, 1), date(2026, 1, 2))
    b = Beamtime(1, "env", "LC", "G1", inst1, duration_days=1)
    # Mark all slots unavailable so beam is unscheduled
    av = Availability("G1", date(2026, 1, 1), date(2026, 1, 2), AvailabilityType.UNAVAILABLE)
    tt = TimeTable([av], ts, [inst1], [b])

    sol = solve_with_ortools(tt, return_solution=True, earliness_w=5, unsched_penalty=1000)
    assert sol is not None
    # SCALE = 10, unsched_penalty = 1000 -> 10000.0. Earliness contribution must be exactly 0.
    assert sol["objective"] == 10000.0, f"Expected 10000.0 (no earliness contribution), got {sol['objective']}"


def test_schedule_result_properties():
    """
    VERIFICATION OF TASK 3.3:
    ScheduleResult provides both dict indexing for backward compatibility
    and structured attributes (objective, status, is_feasible).
    """
    ts = make_timeslots(date(2026, 1, 1))
    b = Beamtime(1, "env", "LC", "G1", inst1, duration_days=1)
    tt = TimeTable([], ts, [inst1], [b])

    sol = solve_with_ortools(tt, return_solution=True)
    assert sol.is_feasible
    assert sol.status == "OPTIMAL"
    assert sol.objective == 0.0
    assert sol[1]["start"].id == 0
    assert sol["objective"] == 0.0


def test_recovery_window_multi_instrument_independent():
    """
    VERIFICATION OF TASK 3.2:
    Recovery window is enforced per-instrument independently.
    Activity on ZOOM does not falsely mark SANS2D as active.
    """
    ts = [Timeslot(i, date(2026, 1, 1) + timedelta(days=i)) for i in range(5)]
    # ZOOM has 4 beams; SANS2D has 4 beams
    beams_zoom = [Beamtime(i, "env", f"LC_Z{i}", f"G_Z{i}", inst1, duration_days=1) for i in range(1, 5)]
    beams_sans = [Beamtime(i, "env", f"LC_S{i}", f"G_S{i}", inst2, duration_days=1) for i in range(5, 9)]
    tt = TimeTable([], ts, [inst1, inst2], beams_zoom + beams_sans)

    # With recovery_window=5, both instruments can schedule their 4 beams
    sol = solve_with_ortools(tt, return_solution=True, recovery_window=5)
    assert sol is not None
    assert sol.is_feasible
    zoom_scheduled = sum(1 for b in beams_zoom if sol[b.id]["start"] is not None)
    sans_scheduled = sum(1 for b in beams_sans if sol[b.id]["start"] is not None)
    assert zoom_scheduled == 4
    assert sans_scheduled == 4

