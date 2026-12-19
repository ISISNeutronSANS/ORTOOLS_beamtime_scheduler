# Architecture & System Design: OR-Tools Beamtime Scheduler

## 1. Executive Architectural Summary

The **OR-Tools Beamtime Scheduler** is an operations research optimization system designed to plan and schedule scientific user experiment cycles on beamline instruments (such as the ZOOM instrument at the ISIS Neutron and Muon Source). It models beamtime planning as a discrete-time Constraint Satisfaction and Optimization Problem (COP) using Google OR-Tools CP-SAT (Constraint Programming - Satisfiability).

The system coordinates hard physical and operational constraints (instrument availability, staff coverage, user black-out dates, recovery windows) and optimizes soft preferences (group compactness, sample environment setup stability, weekend adjacency rewards, and scheduling earliness).

---

## 2. Architectural Layers & Component Responsibilities

The system follows a tiered, decoupled architecture separating presentation, integration pipelines, benchmark configurations, domain data abstractions, and constraint optimization:

```
+-----------------------------------------------------------------------------------+
|                           Presentation Layer (Desktop GUI)                        |
|  - gui/app.py: Application launcher and high-DPI Qt configuration                 |
|  - gui/main_window.py: Primary desktop interface (period & solver controls)      |
|  - gui/widgets/calendar_view.py: Interactive monthly schedule calendar grid       |
|  - gui/widgets/list_view.py: Searchable, sortable chronological table             |
|  - gui/model.py: Application state management & background QThread solver worker  |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                                 Integration Layer                                 |
|  - excel_integration.py: Dynamic proposal extraction & safe atomic export        |
|  - fill_schedule_excel.py: CLI script for automated schedule population          |
|  - run_new_cycles.py: Multi-cycle benchmark execution CLI                        |
|  - OR_Tool_scheduler.py / OR_Tool_scheduler_Autumn2026_ZOOM.py: Legacy wrappers  |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                             Problem Definition Layer                              |
|  - problem_generator.py                                                           |
|    - generate_summer_2026_problem() -> TimeTable (anonymized proposal codes)      |
|    - generate_autumn_2026_problem() -> TimeTable (anonymized proposal codes)      |
|    - generate_late_2026_problem() -> TimeTable                                    |
|    - generate_early_2027_problem() -> TimeTable                                   |
|    - generate_unified_2026_2027_problem() -> TimeTable                            |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                                Domain Data Layer                                  |
|  - domain.py                                                                      |
|    - Timeslot: Discrete day container (id, date, day_of_week)                     |
|    - Instrument: Physical beamline identifier                                     |
|    - Beamtime: Reservation request (env, LC, user, dur, is_maintenance)           |
|    - Availability: Black-out (UNAVAILABLE) or bonus (PREFERRED) date intervals   |
|    - TimeTable: Aggregate problem specification container                         |
|    - ScheduleResult: Type-safe solver outcome with dict indexing compatibility     |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                            Solver Optimization Engine                             |
|  - scheduler_engine.py                                                            |
|    - solve_with_ortools(tt, return_solution, weights, flags...)                   |
|      1. Domain Reduction & Calendar Mapping (pre-solver pruning)                  |
|      2. CP-SAT Variable Instantiation (Optional intervals, presence booleans)    |
|      3. Hard Resource Constraints (AddNoOverlap for Inst, LC, User)               |
|      4. Disjunctive Staff Coverage (Multi-staff compound contacts e.g. "JD/NM")   |
|      5. Per-Instrument Sliding Recovery Windows (<= W-1 active days)              |
|      6. Unified Transition Deduplication (Gap penalties & Weekend prohibitions)   |
|      7. Soft Objective Modeling (Miss, Compactness, Env Far, Weekend, Earliness)  |
|      8. CP-SAT Solving & Schedule Projection -> ScheduleResult                    |
+-----------------------------------------------------------------------------------+
```

---

## 3. Component Details & Public Interfaces

### 3.1 Domain Data Layer (`domain.py`)

Defines data models using Python `@dataclass`.

* **`Timeslot`** (`frozen=True`):
  * `id: int`: Ordinal index within scheduling horizon ($0 \dots N-1$).
  * `day: datetime.date`: Calendar date.
  * `start_time: datetime`: Midnight timestamp computed in `__post_init__`.
  * `day_of_week: str`: Full weekday name computed in `__post_init__`.
* **`Instrument`** (`frozen=True`):
  * `id: int`: Numeric instrument identifier.
  * `name: str`: Instrument name (e.g. `"ZOOM"`).
* **`Beamtime`**:
  * `id: int`: Unique identifier.
  * `environment: str`: Sample environment (e.g. `"SC"`, `"7T"`, `"Rheometer"`).
  * `local_contact: str`: Assigned staff scientist, compound string (e.g. `"JD/NM"`), or `"None"`.
  * `user_group: str`: Research proposal code (e.g. `"BT"`, `"WI"`).
  * `instrument: Instrument`: Associated instrument.
  * `duration_days: int = 1`: Duration in days.
  * `is_maintenance: bool = False`: Flag indicating non-experimental maintenance days.
  * `timeslot: Optional[Timeslot] = None`: Assigned start slot post-optimization.
* **`Availability`** (`frozen=True`):
  * `user_group: str`: Target proposal code.
  * `start_date: datetime.date`: Inclusive start date.
  * `end_date: datetime.date`: Inclusive end date.
  * `availability_type: AvailabilityType`: Status (`UNAVAILABLE` for hard black-outs, `PREFERRED` for bonus dates).
* **`TimeTable`**:
  * Aggregate container holding `availability_list`, `timeslot_list`, `instrument_list`, `beamtime_list`.
* **`ScheduleResult`** (`dict` subclass):
  * Provides backwards-compatible dictionary indexing (`result[bt_id]` and `result["objective"]`).
  * Provides structured properties: `.objective: float`, `.status: str`, `.is_feasible: bool`.

### 3.2 Optimization Engine (`scheduler_engine.py`)

* **Public Interface**:
  ```python
  def solve_with_ortools(
      tt: TimeTable,
      return_solution: bool = False,
      unsched_penalty: int = 1000,
      weekend_start_penalty: int = 0,
      med_w: int = 10,
      soft_w: int = 1,
      recovery_window: int = 0,
      earliness_w: int = 0,
      gap_between_diff_env: bool = False,
      no_weekend_setup_change: bool = False
  ) -> Optional[ScheduleResult]:
  ```
* **Capabilities**:
  * **Domain Reduction**: Prunes unavailable start slots prior to model building.
  * **Disjunctive Staffing**: Automatically parses slash-delimited staff strings (e.g. `"JD/NM"`), assigning whichever scientist is available without double-booking.
  * **Weekend Adjacency Isolation**: Accurately isolates Friday–Saturday and Saturday–Sunday pairings across both shared user groups and shared sample environments.
  * **Per-Instrument Recovery**: Enforces recovery windows per instrument independently.
  * **Unified Transitions**: Deduplicates difference variables and inequalities across gap penalties and weekend setup change prohibitions.

### 3.3 Desktop GUI (`gui/`)

Built with native PyQt (supporting PyQt5, PyQt6, and PySide6):
* **`SchedulerMainWindow` (`gui/main_window.py`)**:
  * Provides file selection, cycle date boundaries (`QDateEdit`), maintenance date manager, and parameter spinboxes.
* **`CalendarScheduleWidget` (`gui/widgets/calendar_view.py`)**:
  * Interactive month grid displaying scheduled beamtimes color-coded by sample environment with staff tags, weekend shading, and tooltips.
* **`ListScheduleWidget` (`gui/widgets/list_view.py`)**:
  * Chronological, sortable, and searchable table view displaying all daily assignments.
* **`SolverWorker` (`gui/model.py`)**:
  * Background `QThread` executing optimization asynchronously to keep the desktop interface fluid.

### 3.4 Excel Integration Pipeline (`excel_integration.py`)

* **`load_experiment_metadata(excel_path: str) -> Dict[str, Dict]`**:
  * Dynamically extracts all proposals, RB numbers, environments, staff, durations, and date constraints from the `Experimental Stack 2026` sheet.
  * Supports dedicated `Unavailability` and `Preferred dates` columns with dynamic header detection and legacy 6-column fallback.
* **`parse_date_intervals(raw_val: Any) -> List[Tuple[date, date]]`**:
  * Parses single days (`12/12/2026`), short intervals (`12-18/12/2026`), cross-month intervals (`25/11/2026-04/12/2026`), and delimited lists into structured `(start_date, end_date)` tuples.
* **`format_date_intervals(intervals: List[Tuple[date, date]]) -> str`**:
  * Formats date interval tuples into standardized human-readable strings for display in GUI tables.
* **`export_schedule_to_excel(excel_path, tt, solution, backup=True) -> int`**:
  * Creates timestamped backups (`*.backup_<timestamp>`) before mutating the workbook.
  * Populates dates into the `Scheduling cycles` sheet.

---

## 4. Architectural Quality Evaluation

| Criterion | Evaluation | Assessment & Findings |
| :--- | :--- | :--- |
| **Separation of Concerns** | High | Clear boundaries: Domain models (`domain.py`), mathematical engine (`scheduler_engine.py`), I/O pipeline (`excel_integration.py`), and presentation (`gui/`). |
| **Data Ingestion** | High | Dynamic proposal extraction directly from Excel sheets replaces hardcoded dictionaries. |
| **Thread Safety** | High | Long-running solver operations execute on a dedicated worker `QThread`, preventing UI freezes. |
| **Error Handling** | High | Infeasible states emit structured failures gracefully handled by status bars and error dialogs. |
| **Extensibility** | High | Per-instrument scoping allows straightforward multi-instrument scheduling without global variable leakage. |
| **Privacy & Anonymization** | High | Benchmark problem instances use standardized proposal acronyms, protecting personal family names. |
