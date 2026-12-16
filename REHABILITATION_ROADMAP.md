# Rehabilitation Roadmap: OR-Tools Beamtime Scheduler

## 1. Architectural Component Assessment

In accordance with Phase 4 of `REHABILITATION.md`, components are evaluated and categorized:

| Component | Assessment | Rationale |
| :--- | :--- | :--- |
| **`domain.py`** | `REFACTOR` | Core dataclasses are clean and effective, but require cleanup of Enum dataclass anti-pattern, renaming of misnamed helper `create_availability_list`, and validation logic for compound LCs and maintenance tags. |
| **`scheduler_engine.py`** | `REFACTOR` | The CP-SAT interval formulation and domain reduction are mathematically sound. However, algorithmic defects (`desired_starts`, `fri_starts` copy-paste, `earliness_w` leakage, LC `"None"` exclusivity) and quadratic duplicate constraints must be repaired. |
| **`test_contraints_ortools.py`** | `REFACTOR` & `EXPAND` | Existing 10 tests are well-structured, but test file name is misspelled, placed in root instead of `tests/`, and omits coverage for all advanced constraints and problem instances. |
| **`fill_schedule_excel.py`** | `REFACTOR` | Writing logic works, but hardcoded metadata and in-place file mutation without backups are high-risk. Should extract metadata dynamically from the workbook. |
| **`problem_generator.py`** | `RETAIN` / `REFACTOR` | Retain historical cycle functions for regression benchmarks; introduce dynamic problem ingestion from Excel. |
| **`doc/` & Repository Structure** | `REFACTOR` | Consolidate duplicate files (`doc/README.md` and `doc/overview.md`), move tests into `tests/`, and add automated CI workflows. |

---

## 2. Prioritised Rehabilitation Tasks

```
Phase 1: Verification Baseline & Characterisation
  [Task 1.1] Characterisation Tests for Existing Cycles
  [Task 1.2] Test Suite Reorganisation & Advanced Constraint Tests
       |
       v
Phase 2: Core Algorithmic & Solver Defect Fixes
  [Task 2.1] Repair Weekend Adjacency Logic & Fri-Sat Defect
  [Task 2.2] Resolve Desired-Starts Vacuous Logic
  [Task 2.3] Fix Local Contact "None" & Parse Compound Contacts
  [Task 2.4] Fix Earliness Minimization Leakage on Unscheduled Beams
       |
       v
Phase 3: Performance, Deduplication & Domain Refinement
  [Task 3.1] Deduplicate Back-to-Back Environment Linearizations
  [Task 3.2] Multi-Instrument Recovery Window & Maintenance Types
  [Task 3.3] Domain Model Cleanup & Structured Solution Object
       |
       v
Phase 4: Robust Data Integration & Excel Pipeline
  [Task 4.1] Dynamic Metadata & Constraint Parser from Excel
  [Task 4.2] Safe Excel Exporter with Atomic Writes & Backups
       |
       v
Phase 5: Sustainable Engineering & CI Safeguards
  [Task 5.1] Automated GitHub Actions CI Workflow
  [Task 5.2] Code Formatting, Linting & Type Checking (Ruff/MyPy)
  [Task 5.3] Documentation Consolidation & Release Notes
```

---

### Phase 1: Verification Baseline & Characterisation

#### Task 1.1: Characterisation Tests for Problem Cycles
* **Objective**: Establish baseline characterisation tests capturing solver output and objective values for Summer 2026, Autumn 2026, Late 2026, Early 2027, and Unified 2026-2027 problems.
* **Affected Components**: `tests/test_characterisation.py`
* **Dependencies**: None.
* **Acceptance Criteria**: Running `pytest tests/test_characterisation.py` confirms that baseline schedules are deterministically recorded and assertable.
* **Verification Strategy**: Compare solver outputs and objective values against baseline values.
* **Complexity**: Low | **Risk Reduction**: High.

#### Task 1.2: Test Suite Reorganisation & Advanced Constraint Coverage
* **Objective**: Relocate `test_contraints_ortools.py` to `tests/test_constraints.py` (fixing spelling) and implement unit tests for `recovery_window`, `gap_between_diff_env`, `no_weekend_setup_change`, `earliness_w`, and `weekend_start_penalty`.
* **Affected Components**: `test_contraints_ortools.py`, `tests/test_constraints.py`
* **Dependencies**: Task 1.1.
* **Acceptance Criteria**: 100% of CP-SAT constraints have dedicated, isolated micro-tests.
* **Verification Strategy**: Execute `pytest tests/test_constraints.py`.
* **Complexity**: Medium | **Risk Reduction**: High.

---

### Phase 2: Core Algorithmic & Solver Defect Fixes

#### Task 2.1: Repair Weekend Adjacency Logic & Fri-Sat Overwrite Defect
* **Objective**: Fix line `scheduler_engine.py:174` where `s in sun_starts` is tested in `if fri_starts:`, prevent overwriting of `sat_bool[i]`, and clarify weekend reward semantics.
* **Affected Components**: `scheduler_engine.py`
* **Dependencies**: Task 1.2.
* **Acceptance Criteria**: Fri-Sat and Sat-Sun experiment pairings correctly trigger the weekend adjacency reward; Thu-Fri or Sun-Mon pairings do not.
* **Verification Strategy**: Dedicated pytest cases covering all day pairings across weekends.
* **Complexity**: Low | **Risk Reduction**: High.

#### Task 2.2: Resolve Vacuous Desired-Starts Term
* **Objective**: Remove the dead list comprehension `[(u, s_idx) for (u, s_idx) in []]` in `scheduler_engine.py:136`. Either support explicit `desired_dates` via `domain.Availability` or remove the dead term until specified.
* **Affected Components**: `domain.py`, `scheduler_engine.py`
* **Dependencies**: Task 1.2.
* **Acceptance Criteria**: Solver does not award `-med_w` unconditionally to all scheduled beams. Objective value accurately reflects true operational penalties/rewards.
* **Verification Strategy**: Unit test with and without desired dates.
* **Complexity**: Low | **Risk Reduction**: High.

#### Task 2.3: Correct Local Contact `"None"` and Compound Contacts
* **Objective**: Exclude `"None"`, `""`, and `None` from `lc_to_intervals` resource locks; split slash-separated local contacts (`"JD/NM"`) into atomic staff members.
* **Affected Components**: `scheduler_engine.py`
* **Dependencies**: Task 1.2.
* **Acceptance Criteria**: Two experiments with LC `"None"` on different instruments can run simultaneously. An experiment with LC `"JD/NM"` blocks both `"JD"` and `"NM"` from conflicting assignments.
* **Verification Strategy**: Isolated micro-tests with multi-instrument and compound LC schedules.
* **Complexity**: Medium | **Risk Reduction**: High.

#### Task 2.4: Eliminate Earliness Leakage on Unscheduled Beams
* **Objective**: Ensure `earliness_w * start_vars[i]` is only minimized for scheduled beams ($p_i = 1$).
* **Affected Components**: `scheduler_engine.py`
* **Dependencies**: Task 1.2.
* **Acceptance Criteria**: Unscheduled beamtimes have zero contribution to the earliness objective term.
* **Verification Strategy**: Test with an unscheduled beam verifying its start variable does not alter the objective value.
* **Complexity**: Low | **Risk Reduction**: Medium.

---

### Phase 3: Performance, Deduplication & Domain Refinement

#### Task 3.1: Deduplicate Back-to-Back Environment Transitions
* **Objective**: Refactor lines 316-434 in `scheduler_engine.py` to construct shared boolean variables for consecutive transitions $e_i = s_j$, removing duplicate quadratic variable instantiation between `gap_between_diff_env` and `no_weekend_setup_change`.
* **Affected Components**: `scheduler_engine.py`
* **Dependencies**: Phase 2.
* **Acceptance Criteria**: Number of intermediate variables created is halved; model solving behavior is identical.
* **Verification Strategy**: Model variable count comparison and characterisation regression test.
* **Complexity**: Medium | **Risk Reduction**: Medium.

#### Task 3.2: Per-Instrument Recovery Window & Maintenance Tagging
* **Objective**: Scope recovery window constraints per instrument, and replace hardcoded `"Maintenance Day"` string checks with domain-level attributes (e.g. `is_maintenance: bool`).
* **Affected Components**: `domain.py`, `scheduler_engine.py`, `problem_generator.py`
* **Dependencies**: Phase 2.
* **Acceptance Criteria**: Multi-instrument problems enforce independent recovery windows per beamline. Non-user maintenance events are explicitly modeled.
* **Verification Strategy**: Multi-instrument test case with staggered maintenance windows.
* **Complexity**: Medium | **Risk Reduction**: Medium.

#### Task 3.3: Domain Model Refinement & Structured Solution Return
* **Objective**: Remove `@dataclass` from `AvailabilityType(Enum)`, deprecate misnamed `create_availability_list`, and replace untyped dictionary in `solve_with_ortools(return_solution=True)` with a typed `ScheduleResult` dataclass.
* **Affected Components**: `domain.py`, `scheduler_engine.py`
* **Dependencies**: Phase 2.
* **Acceptance Criteria**: Clean type annotations with `mypy --strict`; no string `"objective"` key collision risk.
* **Verification Strategy**: Static type checking and test suite execution.
* **Complexity**: Low | **Risk Reduction**: Medium.

---

### Phase 4: Robust Data Integration & Excel Pipeline

#### Task 4.1: Dynamic Metadata & Constraint Ingestion from Excel
* **Objective**: Develop an Excel ingestion module that reads proposal metadata (RB number, user, days, SE, LC, notes) and unavailability comments directly from `ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx` (`Experimental Stack 2026` sheet) into a `TimeTable`.
* **Affected Components**: `excel_parser.py`, `fill_schedule_excel.py`
* **Dependencies**: Phase 3.
* **Acceptance Criteria**: Eliminates hardcoded `metadata` dictionary; parses available ranges automatically.
* **Verification Strategy**: Test parsing against the real spreadsheet and asserting equivalence with `generate_unified_2026_2027_problem()`.
* **Complexity**: High | **Risk Reduction**: High.

#### Task 4.2: Safe Excel Exporter with Atomic Writes & Backups
* **Objective**: Refactor `fill_schedule_excel.py` to write to a temporary file before atomic rename, and generate timestamped backups before modification.
* **Affected Components**: `fill_schedule_excel.py`
* **Dependencies**: Phase 3.
* **Acceptance Criteria**: Accidental script termination or open-file locks cannot corrupt the source `.xlsx` file.
* **Verification Strategy**: Unit test with simulated write failures.
* **Complexity**: Low | **Risk Reduction**: High.

---

### Phase 5: Sustainable Engineering & CI Safeguards

#### Task 5.1: Automated CI Workflow
* **Objective**: Add `.github/workflows/ci.yml` running `pytest` across Python 3.10, 3.11, 3.12, 3.13, 3.14 on Linux, macOS, and Windows.
* **Affected Components**: `.github/workflows/ci.yml`
* **Dependencies**: Phase 1-4.
* **Acceptance Criteria**: CI passes on all platforms.
* **Verification Strategy**: GitHub Actions run.
* **Complexity**: Low | **Risk Reduction**: Medium.

#### Task 5.2: Code Quality Safeguards (Ruff & MyPy)
* **Objective**: Add `pyproject.toml` with Ruff and MyPy configurations to enforce formatting, linting, and type consistency.
* **Affected Components**: `pyproject.toml`
* **Dependencies**: None.
* **Acceptance Criteria**: `ruff check .` and `mypy .` run with zero errors.
* **Verification Strategy**: Static check execution.
* **Complexity**: Low | **Risk Reduction**: Medium.

#### Task 5.3: Documentation Consolidation
* **Objective**: Consolidate `doc/overview.md` and `doc/README.md`, fix references in `ReleaseNotesGuides.md`, and refine component `AGENTS.md` files.
* **Affected Components**: `doc/`, `AGENTS.md`
* **Dependencies**: None.
* **Acceptance Criteria**: Zero duplicate documentation files; accurate links throughout.
* **Complexity**: Low | **Risk Reduction**: Low.

---

## 3. Unresolved Questions Requiring Human Clarification

Before entering implementation phases, the following domain decisions require input from facility staff / scientific software lead:

1. **Weekend Adjacency Reward Semantics**:
   * *Question*: Should the weekend reward apply to experiments sharing the same **Sample Environment** (as stated in test name `test_same_sample_environment_over_weekend` and `doc/constraints.md`) or experiments sharing the same **User Group** (as currently implemented in `scheduler_engine.py:243`)?
2. **Desired Start Dates Intent**:
   * *Question*: In `scheduler_engine.py:136`, `desired_starts` logic was non-functional. Was the intention to allow user groups to specify preferred start dates (with bonus reward `-med_w`) in addition to black-out unavailability dates?
3. **Compound Local Contact Semantics**:
   * *Question*: When an experiment lists `"JD/NM"` or `"NM/DAV"`, does this require **both** scientists to be present (both blocked from other duties) or does it mean **either** scientist can supervise (flexibility / either one blocked)?
4. **Local Contact `"None"` on Multi-Instrument Facilities**:
   * *Question*: Should experiments with `local_contact = "None"` be completely unrestricted by LC coverage across instruments?
5. **Excel Workflow Ownership**:
   * *Question*: Is the Excel workbook intended to remain the primary human interface for entering proposals and reviewing schedules, or will a web/GUI interface eventually replace it? Should free-text comments in Excel be standardized into structured date columns?
