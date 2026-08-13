# OR-Tools Beamtime Scheduler Documentation

Welcome to the documentation for the **OR-Tools Beamtime Scheduler**, a constraint programming (CP) scheduling tool developed to optimize and plan user experiment cycles on beamline instruments (such as SANS/ZOOM) at scientific facilities.

This tool utilizes the Google OR-Tools CP-SAT solver to schedule multi-day beamtime allocations while automatically satisfying strict hard operational constraints (such as instrument availability, local contact coverage, and user group schedules) and optimizing for soft preferences (such as experiment compactness, sample environment reuse, and weekend work policies).

The codebase is designed with a modular, highly decoupled architecture separating the domain data models, the solver optimization engine, and concrete problem instances.

---

## Document Index

To help you navigate the system, the documentation is divided into the following sections:

1. **[Architecture & Domain Model](./architecture.md)**
   - Explains the modular code separation (`domain.py`, `scheduler_engine.py`, `problem_generator.py`).
   - Details the object-oriented domain classes (`Timeslot`, `Instrument`, `Beamtime`, `Availability`, `TimeTable`).
   - Details how domain reduction and interval modeling are structured using the Google OR-Tools CP-SAT framework.
2. **[Constraints & Objectives Reference](./constraints.md)**
   - Formally documents every hard constraint (no-overlap of instruments, local contacts, and user groups).
   - Details domain-pruning logic for group unavailability.
   - Explains the mathematical formulations of the soft objectives (compactness, sample environment setup stability, and weekend rewards/penalties).
3. **[Execution & Testing Guide](./testing.md)**
   - Explains how to configure problem generation, run the scheduler variants, and execute the extensive unit test suite.
   - Covers interpreting the solver outputs and status codes.

---

## File Map of the Repository

- **`domain.py`**:
  - The core domain module.
  - Contains immutable data definitions using standard typed dataclasses (`Timeslot`, `Instrument`, `Beamtime`, etc.).
- **`scheduler_engine.py`**:
  - The core constraint programming solver engine.
  - Contains the mathematical formulation of CP-SAT variables, hard constraints, and parameterized objective weights.
- **`problem_generator.py`**:
  - The isolated data configuration file.
  - Contains distinct, isolated problem generator functions for scheduling cycles:
    - **Summer 2026**: Summer ZOOM cycle (May 6 - June 10, 2026).
    - **Autumn 2026**: Autumn ZOOM cycle (Sept 18 - Oct 22, 2026).
    - **Late 2026** (First Cycle from Excel): 18 Nov - 13 Dec 2026. Includes Dec 2 as a maintenance day.
    - **Early 2027** (Second Cycle from Excel): 3 Feb - 23 Mar 2027. Includes Feb 17 and Mar 10 as maintenance days.
    - **Unified 2026/2027 (Globally Optimized)**: Combines Late 2026 and Early 2027 into a single, continuous scheduling space, using an absolute block-out range for the transition gap (Dec 14 - Feb 2). This allows 8 flexible experiments (`DR`, `LP`, `GE`, `SJ`, `GS`, `BH`, `CJ`, `TO`) to be dynamically shifted to whichever cycle is most suitable for overall compactness and resource load.
- **`run_new_cycles.py`**:
  - Runner script to execute, solve, and print schedule timetables for Late 2026, Early 2027, and the globally unified scheduling problem.
- **`OR_Tool_scheduler.py`**:
  - Backwards-compatible entrypoint wrapper.
  - Re-exports domain and engine symbols for existing API clients and tests.
  - Runs the Summer 2026 problem using standard default Summer weights when executed as a script.
- **`OR_Tool_scheduler_Autumn2026_ZOOM.py`**:
  - Backwards-compatible entrypoint wrapper.
  - Runs the Autumn 2026 problem configuration with customized Autumn penalty weights when executed as a script.
- **`test_contraints_ortools.py`**:
  - A comprehensive suite of unit tests written in `pytest`.
  - Verifies both hard constraints and optimization weights by constructing isolated, deterministic micro-scheduling problems.
- **`requirements.txt`**:
  - Third-party package requirements (`ortools` and `pytest`).

---

## High-Level Workflow

The scheduler processes input data through a structured pipeline:

```
+-------------------------------------+
| Define Timetable Data in            |
| 'problem_generator.py'              |
+------------------+------------------+
                   |
                   v (Pass TimeTable to)
+------------------+------------------+
| Domain Pruning & Reduction          |
| in 'scheduler_engine.py'            |
+------------------+------------------+
                   |
                   v (Inject custom weights to)
+------------------+------------------+
| CP-SAT Solver Execution             |
| in 'scheduler_engine.py'            |
+------------------+------------------+
                   |
                   v (Output results to)
+------------------+------------------+
| Wrapper entrypoints & Pytest logs   |
+-------------------------------------+
```

For a detailed look at the internal data structures that make this possible, proceed to the **[Architecture & Domain Model](./architecture.md)** documentation.
