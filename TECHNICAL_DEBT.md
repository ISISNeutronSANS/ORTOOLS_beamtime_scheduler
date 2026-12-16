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
* **Status**: `FACT` | **Severity**: `MEDIUM` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:288-313`
* **Description**:
  The recovery window constraint checks `bt.user_group == "Maintenance Day"` and computes a single global `day_is_active_vars` array across all instruments.
* **Impact**: On multi-instrument facilities, an experiment running on instrument 1 marks the day as active for instrument 2, incorrectly forcing instrument 2 to shut down. Also ignores `"Catch up Day"`.
* **Recommended Action**: Parameterize recovery windows per instrument (`recovery_window_per_inst: Dict[int, int]`), and introduce an explicit `is_maintenance` boolean on `Beamtime` or `user_group` category.
* **Required Verification**: Multi-instrument test with independent recovery schedules.

---

### TD-06: Quadratic Reified Difference Linearizations
* **Category**: Solver Performance & Code Duplication
* **Status**: `FACT` | **Severity**: `MEDIUM` | **Confidence**: `HIGH`
* **Affected File**: `scheduler_engine.py:316-374, 377-434`
* **Description**:
  Both `gap_between_diff_env` and `no_weekend_setup_change` check back-to-back transitions $e_i = s_j$ by constructing intermediate difference variables (`diff`, `is_zero`, `diff_neg`, `diff_pos`, `b2b_i_j`) for all pairs $i < j$. This creates duplicate constraints and auxiliary variables $O(B^2)$ twice.
* **Impact**: Unnecessary solver memory consumption and model construction overhead.
* **Recommended Action**: Deduplicate the back-to-back transition detection into a single reusable helper/variable and simplify with idiomatic CP-SAT constraints.
* **Required Verification**: Verify identical solver solutions with reduced variable counts.

---

### TD-07: Fragile Excel Integration with Hardcoded Metadata
* **Category**: Maintainability & Data Integrity
* **Status**: `FACT` | **Severity**: `HIGH` | **Confidence**: `HIGH`
* **Affected File**: `fill_schedule_excel.py:18-91`
* **Description**:
  `fill_schedule_excel.py` contains a hardcoded `metadata` dictionary mapping user acronyms (`"BT"`, `"WS_Linkam"`, etc.) to RB numbers, scientists, and environments. It directly mutates the source spreadsheet in place without backups, atomic writes, or error recovery.
* **Impact**: Any change in user proposals or file corruption destroys schedule data without provenance.
* **Recommended Action**: Parse metadata directly from the `Experimental Stack 2026` sheet in the workbook; implement atomic file writing with timestamped backups.
* **Required Verification**: Automated test verifying round-trip workbook loading, schedule population, and backup generation.

---

### TD-08: Complete Absence of Automated Tests for Recent Constraints & Problem Instances
* **Category**: Testing & Verification
* **Status**: `FACT` | **Severity**: `HIGH` | **Confidence**: `HIGH`
* **Affected File**: `test_contraints_ortools.py`
* **Description**:
  `test_contraints_ortools.py` only contains 10 tests for basic constraints. Zero automated tests exist for:
  * `recovery_window`
  * `gap_between_diff_env`
  * `no_weekend_setup_change`
  * `earliness_w`
  * `weekend_start_penalty`
  * `problem_generator.py` cycles (Summer 2026, Autumn 2026, Late 2026, Early 2027, Unified 2026/2027)
  * Infeasible or degenerate instances
* **Impact**: Code regressions and algorithmic bugs in advanced constraints cannot be detected automatically.
* **Recommended Action**: Expand unit test suite to cover all constraint flags, problem generators, and edge cases.
* **Required Verification**: Achieve $>90\%$ branch and line coverage across `scheduler_engine.py` and `problem_generator.py`.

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
