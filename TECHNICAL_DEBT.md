# Technical Debt & Risk Assessment: OR-Tools Beamtime Scheduler

## 1. Assessment Framework

Findings are cataloged with supporting evidence from repository files, distinguishing:
* **Status**: `FACT` (directly provable in code/execution), `INFERENCE` (logical deduction from architecture), `HYPOTHESIS` (plausible risk requiring confirmation), `UNKNOWN` (insufficient evidence).
* **Severity**: `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`.
* **Confidence**: `HIGH`, `MEDIUM`, `LOW`.

---

## 2. Technical Debt Catalog

### TD-01: Vacuous Desired-Starts Logic Producing Unconditional Rewards
* **Category**: Algorithmic Defect / Correctness
* **Status**: `RESOLVED` (Branch `fix/solver-defects`) | **Severity**: `HIGH` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:135-136, 154-162`
* **Description**:
  The dead list comprehension `[(u, s_idx) for (u, s_idx) in []]` evaluated `False is False == True` for all slots, forcing all beams to be desired and forcing presence via `d_i <= present_vars[i]`. Over-subscribed instances were provably rendered infeasible.
* **Resolution**: Replaced with proper `AvailabilityType.PREFERRED` mapping. Soft preferences reward scheduled placement on preferred dates without forcing presence.
* **Verification Evidence**: `tests/test_constraints.py:test_over_subscribed_beams_dropped_gracefully` (correctly drops over-subscribed beam and incurs `unsched_penalty`) and `test_preferred_dates_awarded_bonus`.

---

### TD-02: Friday Weekend Detection Overwritten with Sunday Logic
* **Category**: Algorithmic Defect / Correctness
* **Status**: `RESOLVED` (Branch `fix/solver-defects`) | **Severity**: `HIGH` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:166-177, 244-257`
* **Description**:
  Inside `if fri_starts:`, the code checked `s in sun_starts` and sequentially overwrote `sat_bool[i]`. Friday/Saturday pairings failed to receive the weekend reward.
* **Resolution**: Unified weekend detection on Saturday coverage, cleanly isolating Friday-Saturday and Saturday-Sunday spans without rewarding Sunday-Monday or Thursday-Friday. Extended weekend rewards to sample environment pairs per user directive.
* **Verification Evidence**: `tests/test_constraints.py:test_friday_saturday_weekend_reward_awarded` and `test_sample_environment_weekend_reward`.

---

### TD-03: Earliness Objective Term Applied to Unscheduled Beams
* **Category**: Mathematical Defect / Solver Integrity
* **Status**: `RESOLVED` (Branch `fix/solver-defects`) | **Severity**: `MEDIUM` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:442-446`
* **Description**:
  `scaled_obj_terms.append(earliness_w * start_vars[i])` was added unconditionally, forcing the solver to minimize dummy start slots of unscheduled beams.
* **Resolution**: Conditioned earliness variable on `present_vars[i]` (`earliness_start == start_vars[i]` if present, else 0).
* **Verification Evidence**: `tests/test_constraints.py:test_earliness_unscheduled_beams_zero_penalty`.

---

### TD-04: False Resource Conflict on Local Contact `"None"` and Unparsed Compound Contacts
* **Category**: Operational Defect / Scalability
* **Status**: `RESOLVED` (Branch `fix/solver-defects`) | **Severity**: `HIGH` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:108-121`
* **Description**:
  `local_contact = "None"` was treated as a shared person, creating false cross-instrument conflicts. Compound contacts (`"JD/NM"`) were treated as atomic strings.
* **Resolution**: Excluded `"None"` from staff resource locks. Implemented disjunctive supervisor assignment for compound contacts (`"JD/NM"` means either scientist can supervise, enforcing non-overlap per individual scientist).
* **Verification Evidence**: `tests/test_constraints.py:test_lc_none_no_cross_instrument_conflict` and `test_compound_local_contact_disjunctive_assignment`.

---

### TD-05: Recovery Window Logic Facility-Wide and Coupled to String Name
* **Category**: Architecture & Scalability
* **Status**: `RESOLVED` (Branch `refactor/performance-and-domain`) | **Severity**: `MEDIUM` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:305-335`
* **Description**:
  The recovery window constraint was computed facility-wide across all instruments and coupled to the magic string `"Maintenance Day"`.
* **Resolution**: Scoped recovery window constraints independently per instrument (`inst_id`), and integrated `Beamtime.is_maintenance` property supporting both maintenance and catch-up days.
* **Verification Evidence**: `tests/test_constraints.py:test_recovery_window_multi_instrument_independent` and `test_recovery_window_allows_maintenance_day`.

---

### TD-06: Quadratic Reified Difference Linearizations
* **Category**: Solver Performance & Code Duplication
* **Status**: `RESOLVED` (Branch `refactor/performance-and-domain`) | **Severity**: `MEDIUM` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:338-396`
* **Description**:
  Both `gap_between_diff_env` and `no_weekend_setup_change` constructed duplicate difference and transition variables for every pair $i < j$.
* **Resolution**: Unified transition detection into a single reusable block for all pairs $(i, j)$ with $i < j$ sharing the same instrument and different sample environments. Eliminated over 50 lines of duplicate variables and linear constraints.
* **Verification Evidence**: `tests/test_constraints.py:test_gap_between_diff_env_soft_penalty`, `test_weekend_setup_change_prohibited`, and full cycle regression suite.

---

### TD-07: Fragile Excel Integration with Hardcoded Metadata
* **Category**: Maintainability & Data Integrity
* **Status**: `RESOLVED` (Branch `refactor/performance-and-domain`) | **Severity**: `HIGH` | **Confidence**: `HIGH`
* **Affected File**: `excel_integration.py`, `fill_schedule_excel.py`
* **Description**:
  `fill_schedule_excel.py` previously contained a hardcoded `metadata` dictionary and mutated the workbook in place without backups.
* **Resolution**: Created `excel_integration.py` to extract all proposal attributes dynamically from `Experimental Stack 2026` and implemented automated timestamped backups.
* **Verification Evidence**: `tests/test_excel_integration.py:test_load_experiment_metadata` and `test_export_schedule_creates_backup_and_populates`.

---

### TD-08: Complete Absence of Automated Tests for Recent Constraints & Problem Instances
* **Category**: Testing & Verification
* **Status**: `RESOLVED` (Branch `refactor/performance-and-domain`) | **Severity**: `HIGH` | **Confidence**: `HIGH`
* **Affected File**: `tests/test_constraints.py`, `tests/test_characterisation.py`, `tests/test_excel_integration.py`
* **Description**:
  Zero automated tests previously existed for advanced constraints, problem generators, or Excel integration.
* **Resolution**: Implemented 43 tests covering all 5 cycle generators with invariant checks, all CP-SAT constraints, and Excel pipeline operations. Added GitHub Actions multi-platform CI (`.github/workflows/ci.yml`).
* **Verification Evidence**: 42 non-slow tests pass in 2.38s; all 5 characterisation tests pass in 33.5s.

---

### TD-09: Repository Hygiene & Typographical Debt
* **Category**: Code Quality & Standards
* **Status**: `FACT` | **Severity**: `LOW` | **Confidence**: `HIGH`
* **Affected Files**:
  * `test_contraints_ortools.py` (spelled `contraints` instead of `constraints`)
  * `doc/README.md` and `doc/overview.md` (duplicate files)
  * `domain.py:7` (`@dataclass(frozen=True)` applied to `class AvailabilityType(Enum)`)
  * `domain.py:68` (`create_availability_list` returns a single `Availability`)
  * Template `AGENTS.md` files in `reduction/`, `gui/`, `scientific/`, `docs/`, `tests/` describing unrelated domains (e.g. data reduction, GUI accessibility).
* **Impact**: Confuses contributors and automated tooling.
* **Recommended Action**: Fix spelling, consolidate documentation, clean up dataclass enum anti-pattern, and refine component AGENTS.md files to reflect beamtime scheduling.
* **Required Verification**: Clean repository build and lint check.
