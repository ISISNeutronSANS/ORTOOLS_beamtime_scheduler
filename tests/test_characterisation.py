"""
Characterisation tests for OR-Tools Beamtime Scheduler.

These tests capture and assert the baseline solving behavior across all
historical and current cycle configurations in problem_generator.py:
1. Summer 2026 ZOOM cycle
2. Autumn 2026 ZOOM cycle
3. Late 2026 ZOOM cycle (First Cycle)
4. Early 2027 ZOOM cycle (Second Cycle)
5. Unified 2026-2027 globally optimized cycle

They verify that every cycle finds a feasible schedule where all requested
beamtimes are allocated, and that fundamental physical invariants hold.
"""

import pytest
from datetime import date, timedelta
from problem_generator import (
    generate_summer_2026_problem,
    generate_autumn_2026_problem,
    generate_late_2026_problem,
    generate_early_2027_problem,
    generate_unified_2026_2027_problem,
)
from scheduler_engine import solve_with_ortools


def _assert_invariants(tt, sol):
    """
    Verifies domain invariants on any valid schedule:
    1. Every scheduled beamtime has valid start and end Timeslots.
    2. Scheduled duration matches requested duration.
    3. No two beamtimes overlap on the same instrument.
    4. No two beamtimes overlap for the same user group.
    5. No beamtime runs on a date marked as unavailable for its user group.
    """
    scheduled_beams = [bt for bt in tt.beamtime_list if sol[bt.id]["start"] is not None]
    
    # Check duration and slot validity
    for bt in scheduled_beams:
        start_ts = sol[bt.id]["start"]
        end_ts = sol[bt.id]["end"]
        assert start_ts.id <= end_ts.id, f"Beamtime {bt.id}: start slot ({start_ts.id}) > end slot ({end_ts.id})"
        actual_duration = (end_ts.id - start_ts.id) + 1
        assert actual_duration == max(1, bt.duration_days), (
            f"Beamtime {bt.id}: expected duration {bt.duration_days}, got {actual_duration}"
        )

    # Check instrument non-overlap
    inst_usage = {}
    for bt in scheduled_beams:
        start_id = sol[bt.id]["start"].id
        end_id = sol[bt.id]["end"].id
        for slot in range(start_id, end_id + 1):
            key = (bt.instrument.id, slot)
            assert key not in inst_usage, (
                f"Instrument {bt.instrument.name} double-booked at slot {slot} by beamtimes {inst_usage[key]} and {bt.id}"
            )
            inst_usage[key] = bt.id

    # Check user group non-overlap (exclude 'Maintenance Day' / 'Catch up Day' which can be independent slots)
    ug_usage = {}
    for bt in scheduled_beams:
        if bt.user_group in ("Maintenance Day", "Catch up Day"):
            continue
        start_id = sol[bt.id]["start"].id
        end_id = sol[bt.id]["end"].id
        for slot in range(start_id, end_id + 1):
            key = (bt.user_group, slot)
            assert key not in ug_usage, (
                f"User group {bt.user_group} double-booked at slot {slot} by beamtimes {ug_usage[key]} and {bt.id}"
            )
            ug_usage[key] = bt.id

    # Check black-out unavailability
    for av in tt.availability_list:
        for bt in scheduled_beams:
            if bt.user_group != av.user_group:
                continue
            start_date = sol[bt.id]["start"].day
            end_date = sol[bt.id]["end"].day
            # Active interval [start_date, end_date] must not intersect [av.start_date, av.end_date]
            has_overlap = not (end_date < av.start_date or start_date > av.end_date)
            assert not has_overlap, (
                f"Beamtime {bt.id} ({bt.user_group}) scheduled {start_date}..{end_date} violates "
                f"unavailability {av.start_date}..{av.end_date}"
            )


def test_summer_2026_characterisation():
    tt = generate_summer_2026_problem()
    sol = solve_with_ortools(tt, return_solution=True)
    assert sol is not None, "Summer 2026 should be solvable"
    
    # All 13 beamtimes must be scheduled
    scheduled = [bt.id for bt in tt.beamtime_list if sol[bt.id]["start"] is not None]
    assert len(scheduled) == 13, f"Expected 13 scheduled beamtimes, got {len(scheduled)}"
    
    _assert_invariants(tt, sol)
    assert "objective" in sol


def test_autumn_2026_characterisation():
    tt = generate_autumn_2026_problem()
    # With Autumn weights (unsched_penalty=10, weekend_start_penalty=100),
    # dropping an experiment (10) is cheaper than starting on a weekend (100).
    sol = solve_with_ortools(
        tt,
        return_solution=True,
        unsched_penalty=10,
        weekend_start_penalty=100,
        med_w=1,
        soft_w=1,
    )
    assert sol is not None, "Autumn 2026 should be solvable"
    
    # 7 beamtimes scheduled, 1 dropped to avoid weekend start penalty of 100
    scheduled = [bt.id for bt in tt.beamtime_list if sol[bt.id]["start"] is not None]
    assert len(scheduled) == 7, f"Expected 7 scheduled beamtimes under Autumn weights, got {len(scheduled)}"
    _assert_invariants(tt, sol)
    assert "objective" in sol

    # With standard unsched_penalty=1000, all 8 beamtimes are scheduled
    sol_all = solve_with_ortools(
        tt,
        return_solution=True,
        unsched_penalty=1000,
        weekend_start_penalty=100,
        med_w=1,
        soft_w=1,
    )
    assert sol_all is not None
    scheduled_all = [bt.id for bt in tt.beamtime_list if sol_all[bt.id]["start"] is not None]
    assert len(scheduled_all) == 8, f"Expected all 8 scheduled under high unsched_penalty, got {len(scheduled_all)}"
    _assert_invariants(tt, sol_all)


def test_late_2026_characterisation():
    tt = generate_late_2026_problem()
    sol = solve_with_ortools(tt, return_solution=True)
    assert sol is not None, "Late 2026 should be solvable"
    
    scheduled = [bt.id for bt in tt.beamtime_list if sol[bt.id]["start"] is not None]
    assert len(scheduled) == 9, f"Expected 9 scheduled beamtimes, got {len(scheduled)}"
    
    _assert_invariants(tt, sol)
    assert "objective" in sol


def test_early_2027_characterisation():
    tt = generate_early_2027_problem()
    sol = solve_with_ortools(tt, return_solution=True)
    assert sol is not None, "Early 2027 should be solvable"
    
    scheduled = [bt.id for bt in tt.beamtime_list if sol[bt.id]["start"] is not None]
    assert len(scheduled) == 12, f"Expected 12 scheduled beamtimes, got {len(scheduled)}"
    
    _assert_invariants(tt, sol)
    assert "objective" in sol


@pytest.mark.slow
def test_unified_2026_2027_characterisation():
    tt = generate_unified_2026_2027_problem()
    sol = solve_with_ortools(
        tt,
        return_solution=True,
        recovery_window=10,
        earliness_w=1,
        gap_between_diff_env=True,
        no_weekend_setup_change=True,
    )
    assert sol is not None, "Unified 2026-2027 problem should be solvable"
    
    scheduled = [bt.id for bt in tt.beamtime_list if sol[bt.id]["start"] is not None]
    assert len(scheduled) == 21, f"Expected 21 scheduled beamtimes, got {len(scheduled)}"
    
    _assert_invariants(tt, sol)
    assert "objective" in sol
