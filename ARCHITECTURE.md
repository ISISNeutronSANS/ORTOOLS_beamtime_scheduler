# Architecture & System Design: OR-Tools Beamtime Scheduler

## 1. Executive Architectural Summary

The **OR-Tools Beamtime Scheduler** is an operations research optimization tool designed to plan and schedule multi-day scientific user experiments on neutron and X-ray beamlines (specifically the ZOOM instrument at the ISIS Neutron and Muon Source). It models beamtime planning as a Constraint Satisfaction and Optimization Problem (COP) using Google OR-Tools CP-SAT (Constraint Programming - Satisfiability).

The system coordinates hard physical and operational constraints (instrument availability, staffing coverage, user unavailability) and optimizes soft preferences (experiment compactness, sample environment setup stability, recovery day placement, weekend transition policies, and scheduling earliness).

---

## 2. Architectural Layers & Component Responsibilities

The codebase follows a tiered separation of concerns across domain models, solver engine, problem configurations, runner scripts, and external I/O:

```
+-----------------------------------------------------------------------------------+
|                                External Layer                                     |
|  - ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx (Input data & Output)     |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                             Integration & Runners                                 |
|  - fill_schedule_excel.py (Direct Excel population)                              |
|  - run_new_cycles.py (CLI runner for Late 2026, Early 2027, Unified cycles)       |
|  - OR_Tool_scheduler.py (Legacy entrypoint wrapper for Summer 2026)               |
|  - OR_Tool_scheduler_Autumn2026_ZOOM.py (Legacy entrypoint wrapper for Autumn 2026)|
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                             Problem Definition Layer                              |
|  - problem_generator.py                                                           |
|    - generate_summer_2026_problem() -> TimeTable                                  |
|    - generate_autumn_2026_problem() -> TimeTable                                  |
|    - generate_late_2026_problem() -> TimeTable                                    |
|    - generate_early_2027_problem() -> TimeTable                                   |
|    - generate_unified_2026_2027_problem() -> TimeTable                            |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                                Domain Data Layer                                  |
|  - domain.py                                                                      |
|    - Timeslot (immutable day representation)                                      |
|    - Instrument (instrument ID & name)                                            |
|    - Beamtime (reservation request: env, LC, user, dur, timeslot)                 |
|    - Availability (black-out calendar date intervals)                             |
|    - TimeTable (aggregate problem instance)                                       |
|    - AvailabilityType (Enum)                                                      |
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
|      4. Advanced Constraints (Recovery window, Weekend setup changes)             |
|      5. Soft Objective Modeling (Compactness, Env clustering, Earliness)          |
|      6. CP-SAT Solving & Schedule Projection                                      |
+-----------------------------------------------------------------------------------+
```

---

## 3. Component Details & Public Interfaces

### 3.1 Domain Data Layer (`domain.py`)

Defines data containers using standard Python `@dataclass`.

* **`Timeslot`** (`frozen=True`):
  * `id: int`: Ordinal index within the scheduling horizon ($0 \dots N-1$).
  * `day: datetime.date`: Calendar date.
  * `start_time: datetime`: Midnight timestamp computed in `__post_init__`.
  * `day_of_week: str`: Full weekday name computed in `__post_init__`.
* **`Instrument`** (`frozen=True`):
  * `id: int`: Numeric instrument identifier.
  * `name: str`: Instrument name (e.g., `"ZOOM"`).
* **`Beamtime`** (mutable):
  * `id: int`: Unique identifier.
  * `environment: str`: Sample environment (e.g., `"SC"`, `"7T"`, `"Rheometer"`).
  * `local_contact: str`: Assigned staff scientist or `"None"`.
  * `user_group: str`: Research group / proposal code.
  * `instrument: Instrument`: Associated instrument.
  * `duration_days: int = 1`: Duration in days.
  * `timeslot: Optional[Timeslot] = None`: Assigned start slot post-optimization.
* **`Availability`** (`frozen=True`):
  * `user_group: str`: Target user group.
  * `start_date: datetime.date`: Inclusive start date.
  * `end_date: datetime.date`: Inclusive end date.
  * `availability_type: AvailabilityType`: Status (`UNAVAILABLE`).
* **`TimeTable`** (mutable aggregate):
  * `availability_list: List[Availability]`
  * `timeslot_list: List[Timeslot]`
  * `instrument_list: List[Instrument]`
  * `beamtime_list: List[Beamtime]`

### 3.2 Optimization Engine (`scheduler_engine.py`)

* **Interface**:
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
  ) -> Optional[Dict]:
  ```
* **Return Format**:
  * If `return_solution=False`: Prints formatted timetable to `stdout`, returns `None`.
  * If `return_solution=True`: Returns dictionary mapping `beamtime.id` to `{"start": Timeslot, "end": Timeslot}` and `"objective": float`.

### 3.3 Problem Generators (`problem_generator.py`)

Encapsulates benchmark and production problem definitions:
* `generate_summer_2026_problem()`: 13 beamtimes, 36 days (May 6 – June 10, 2026).
* `generate_autumn_2026_problem()`: 8 beamtimes, 35 days (Sept 18 – Oct 22, 2026).
* `generate_late_2026_problem()`: 9 beamtimes, 26 days (Nov 18 – Dec 13, 2026).
* `generate_early_2027_problem()`: 12 beamtimes, 49 days (Feb 3 – Mar 23, 2027).
* `generate_unified_2026_2027_problem()`: 21 beamtimes, 126 days (Nov 18, 2026 – Mar 23, 2027) with 51-day holiday/shutdown block-out.

### 3.4 Integration & Execution (`fill_schedule_excel.py`, `run_new_cycles.py`)

* `fill_schedule_excel.py`: Direct script solving the unified problem and mutating rows in `ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx` using `openpyxl`.
* `run_new_cycles.py`: CLI dispatcher supporting arguments `late`, `early`, `unified`, `all`.

---

## 4. Data Flow Analysis

```
1. Problem Instantiation:
   Dates + Requests + Unavailability Ranges
     |
     v
   TimeTable Aggregate Container
     |
2. Domain Reduction:
   date_to_slot mapping -> unavailable set (user_group, slot)
   For each beamtime:
     Compute allowed_slots = {s | [s, s + dur - 1] has no unavailable slots}
     |
3. CP-SAT Model Construction:
   - For each beam:
       present_i in {0, 1}, miss_i in {0, 1}
       start_i in Domain.FromValues(allowed_slots)
       end_i = start_i + duration_i
       interval_i = NewOptionalIntervalVar(start_i, duration_i, end_i, present_i)
   - AddNoOverlap per Instrument
   - AddNoOverlap per Local Contact
   - AddNoOverlap per User Group
   - Sliding recovery window constraints (AddMaxEquality + window sum <= W-1)
   - Weekend setup change exclusion (Reified b2b & weekend forbidden starts)
   - Soft objectives (miss penalties, compactness excess, env far, setup gap, earliness)
     |
4. CP-SAT Solving:
   solver.Solve(model) -> Status: OPTIMAL / FEASIBLE / INFEASIBLE
     |
5. Solution Extraction:
   Extract solver values -> Map start/end slot indices back to Timeslot objects
     |
6. Downstream Presentation:
   Console printout OR dictionary return OR Excel spreadsheet mutation
```

---

## 5. Architectural Quality Evaluation

| Criterion | Evaluation | Assessment & Findings |
| :--- | :--- | :--- |
| **Separation of Concerns** | Medium | Good separation between domain definitions (`domain.py`) and solver logic (`scheduler_engine.py`). However, solver engine hardcodes string `"Maintenance Day"`, creating implicit domain coupling. |
| **Data Immutability** | Partial | `Timeslot`, `Instrument`, and `Availability` are frozen dataclasses, but `Beamtime.timeslot` is mutated post-solve, and `TimeTable` lists are mutable. |
| **Extensibility** | Low | Hardcoded string matching for local contacts, sample environments, and maintenance types prevents extension to multi-instrument facilities without code duplication. |
| **Data Ingestion** | Low | Data is hardcoded in Python files rather than ingested dynamically from structured sources (Excel/JSON/YAML). `fill_schedule_excel.py` only writes out results. |
| **Error Handling** | Low | Infeasible problems print to `stdout` and return `None`, causing unhandled `TypeError` downstream if callers expect dictionary output. |
| **State Leakage** | Low | No global variables in solver engine; instances are self-contained per invocation. |
