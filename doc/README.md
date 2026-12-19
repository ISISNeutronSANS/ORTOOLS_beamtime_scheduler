# OR-Tools Beamtime Scheduler Documentation

Welcome to the documentation for the **OR-Tools Beamtime Scheduler**, a constraint programming (CP) scheduling system developed to optimize and plan user experiment cycles on beamline instruments (such as ZOOM) at scientific research facilities.

This tool utilizes the Google OR-Tools CP-SAT solver to schedule multi-day beamtime allocations while satisfying hard operational constraints (instrument availability, staff coverage, user group black-outs, and recovery windows) and optimizing soft preferences (experiment compactness, sample environment setup reuse, weekend clustering, and scheduling earliness).

---

## Document Index

To navigate the system, technical documentation is divided into the following guides:

1. **[Architecture & Domain Model](./architecture.md)**
   - Explains the decoupled architecture (`domain.py`, `scheduler_engine.py`, `excel_integration.py`, `gui/`).
   - Details domain dataclasses (`Timeslot`, `Instrument`, `Beamtime`, `Availability`, `ScheduleResult`).
   - Explains domain reduction and optional interval modeling using CP-SAT.
2. **[Constraints & Objectives Reference](./constraints.md)**
   - Formally documents every hard constraint (instrument, user, disjunctive staff coverage, recovery windows, weekend setup changes).
   - Details mathematical formulations of soft objectives (compactness, setup stability, weekend adjacency rewards, preferred dates, and earliness).
3. **[Execution & Testing Guide](./testing.md)**
   - Explains how to launch the PyQt desktop GUI and run command-line scheduling pipelines.
   - Details the automated test inventory across 48 tests.
4. **Root Technical Specifications**:
   - [`SPECIFICATION.md`](../SPECIFICATION.md): Authoritative independent functional and scientific specification.
   - [`ARCHITECTURE.md`](../ARCHITECTURE.md): Structural decomposition, component interfaces, and quality metrics.
   - [`FEATURE_INVENTORY.md`](../FEATURE_INVENTORY.md): Feature catalog and implementation status.
   - [`SCIENTIFIC_MODELS.md`](../SCIENTIFIC_MODELS.md): Mathematical formulations, solver parameters, and units.
   - [`TECHNICAL_DEBT.md`](../TECHNICAL_DEBT.md): Audit catalog and record of resolved deficiencies.
   - [`DEPENDENCY_MAP.md`](../DEPENDENCY_MAP.md): Module DAG and library dependencies.

---

## File Map of the Repository

* **`gui/`**:
  * Native desktop application built with PyQt.
  * `app.py`: Desktop application launcher.
  * `main_window.py`: Primary desktop window containing period selectors, proposal tables, and solver controls.
  * `model.py`: Application state model and asynchronous solver worker (`QThread`).
  * `widgets/calendar_view.py`: Interactive monthly calendar grid color-coded by sample environment.
  * `widgets/list_view.py`: Searchable, sortable chronological table of daily assignments.
* **`excel_integration.py`**:
  * Ingestion and export pipeline for Microsoft Excel `.xlsx` spreadsheets.
  * Dynamically extracts proposal metadata from `Experimental Stack 2026` sheet.
  * Parses structured `Unavailability` and `Preferred dates` columns supporting single days (`12/12/2026`), same-month intervals (`12-18/12/2026`), and cross-month intervals.
  * Exports schedules with automatic timestamped backups (`*.backup_<timestamp>`).
* **`domain.py`**:
  * Core domain models (`Timeslot`, `Instrument`, `Beamtime`, `Availability`, `TimeTable`, `ScheduleResult`).
* **`scheduler_engine.py`**:
  * Constraint programming engine formulating and solving CP-SAT models.
* **`problem_generator.py`**:
  * Benchmark problem generators with pseudonymized proposal codes (`Summer 2026`, `Autumn 2026`, `Late 2026`, `Early 2027`, `Unified`).
* **`fill_schedule_excel.py`**:
  * Command-line script to solve and populate the unified schedule into Excel.
* **`run_new_cycles.py`**:
  * Command-line runner for Late 2026, Early 2027, and Unified cycle benchmarks.
* **`tests/`**:
  * `test_constraints.py`: Unit and acceptance tests for all mathematical constraints and objectives.
  * `test_characterisation.py`: Benchmark characterisation tests asserting 0 invariant violations across all 5 cycles.
  * `test_excel_integration.py`: Tests for dynamic Excel proposal extraction, date-interval parsing, and backup generation.
  * `test_gui.py`: Automated headless tests for PyQt desktop components and offscreen calendar rendering.
