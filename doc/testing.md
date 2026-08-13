# Execution & Testing Guide

This document describes how to set up the scheduler, execute the optimization models, and run the automated test suite to verify constraints and objective weights.

---

## 1. Prerequisites & Environment Setup

The scheduler is written in Python and requires the Google OR-Tools and Pytest packages.

### Installation
You can install the necessary dependencies via pip or using the included requirements file:
```bash
pip install -r requirements.txt
```

---

## 2. Decoupled Problem Configurations (`problem_generator.py`)

All cycle data, beamline requests, and user unavailability ranges are isolated in `problem_generator.py`. 
To modify experiment details, add new user groups, or adjust unavailability dates, edit the corresponding generator function inside `problem_generator.py`:
- `generate_summer_2026_problem()` (May/June 2026 cycle on ZOOM)
- `generate_autumn_2026_problem()` (September/October 2026 cycle on ZOOM)
- `generate_late_2026_problem()` (November/December 2026 First Cycle, static estimate, maintenance Dec 2)
- `generate_early_2027_problem()` (February/March 2027 Second Cycle, static estimate, maintenance Feb 17 & Mar 10)
- `generate_unified_2026_2027_problem()` (Globally optimized unified scheduling space for both cycles)

---

## 3. Executing the Scheduler Scripts

### A. Run Late 2026 and Early 2027 Cycles (`run_new_cycles.py`)
This runner script is specifically configured to load and solve both of the new cycles extracted from the Excel spreadsheet. It supports three modes of execution:

1. **Globally Optimized Unified Schedule** (Recommended):
   Solves both cycles together. Dynamically places the 8 flexible experiments (`DR`, `LP`, `GE`, `SJ`, `GS`, `BH`, `CJ`, `TO`) in whichever cycle is most optimal to balance staff workloads, cluster sample environments, and minimize scheduling holes. Enforces a strict block-out for the transition gap (Dec 14 – Feb 2).
   ```bash
   python run_new_cycles.py unified
   ```

2. **Static Estimate - Late 2026 Cycle Only**:
   Solves just the first cycle statically.
   ```bash
   python run_new_cycles.py late
   ```

3. **Static Estimate - Early 2027 Cycle Only**:
   Solves just the second cycle statically.
   ```bash
   python run_new_cycles.py early
   ```

4. **Run All Three Sequentially**:
   ```bash
   python run_new_cycles.py all
   ```

---

## 4. Understanding Solver Outputs

A successful execution will print the solver's termination status followed by the assigned schedule:

```text
Status: OPTIMAL
Beamtime(id=1, env=None, lc=SANS, ug=Maintenance Day, inst=ZOOM, dur=7) -> 2026-09-18 .. 2026-09-24 (Friday .. Thursday)
...
  If a beamtime has no valid slots due to conflicts/unavailability, it will output:
  `Warning: Beamtime <id> (<group>) has NO available slots - will be unscheduled`

---

## 5. Running Automated Tests

The test suite validates the correctness of the mathematical formulation, proving that individual constraints and objectives act as intended under both wrapper endpoints.

To run the tests, execute `pytest` in the root of the project directory:

```bash
python -m pytest test_contraints_ortools.py
```

### Detailed Test Inventory

The test suite contains **10 unit tests** which set up isolated micro-problems to verify specific scheduling constraints and objective forces.

| Test Name | Focus | Validation Logic |
| :--- | :--- | :--- |
| `test_instrument_conflict` | Hard Constraint | Verifies that two experiments sharing the same instrument cannot be scheduled on the same day. |
| `test_local_contact_conflict` | Hard Constraint | Verifies that a local contact (LC) cannot be scheduled to support two active experiments on the same day. |
| `test_user_group_conflict` | Hard Constraint | Verifies that a single user group cannot be scheduled for two experiments on the same day. |
| `test_user_group_instrument_stability` | Soft Objective | Proves that the compactness objective successfully pulls same-group and same-instrument beamtimes together into consecutive slots. |
| `test_environment_instrument_stability_far_apart_penalised` | Soft Objective | Proves that the environment setup far-apart penalty correctly forces experiments sharing a sample environment close together. |
| `test_same_sample_environment_over_weekend` | Soft Objective | Validates that the solver selects a Friday/Saturday start or Saturday/Sunday span over a weekday span due to the weekend adjacency reward. |
| `test_unavailable_usergroup` | Hard Constraint | Proves that a user group's beamtime is not scheduled on any day marked as unavailable. |
| `test_multi_day_no_overlap_instrument` | Interval Constraint | Validates that multi-day instrument bookings do not overlap on *any* day within their active intervals. |
| `test_multi_day_no_overlap_local_contact` | Interval Constraint | Validates that multi-day LC bookings do not overlap on *any* day within their active intervals. |
| `test_multi_day_respects_unavailability` | Interval Constraint | Confirms that a multi-day experiment is never scheduled across a block-out period, even if only a single day in the middle is unavailable. |

---

## 6. Writing New Tests

When adding new constraints or objectives:
1. Open `test_contraints_ortools.py`.
2. Construct a minimal timetable with dummy dates, instrument list, and beamtimes.
3. Define the desired expected layout in assertions using `solve_with_ortools_single(tt)`.
4. Run `pytest` to verify.
