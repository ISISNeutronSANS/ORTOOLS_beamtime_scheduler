# Architecture & Domain Model

This document describes the software architecture, domain representation, and modeling approach used in the Beamtime Scheduler. 

The codebase follows a decoupled design to ensure maintainability, testability, and operational flexibility across four pillars:
1. **Domain Data Layer (`domain.py`)**: Defines immutable domain dataclasses, standard availability enums, and structured solver outcomes.
2. **Solver Optimization Engine (`scheduler_engine.py`)**: Builds the CP-SAT model and executes the optimization with parameterizable weights.
3. **Integration Pipeline (`excel_integration.py`)**: Dynamically ingests proposals and manages safe spreadsheet exports with automated backups.
4. **Desktop Presentation Layer (`gui/`)**: Provides an interactive PyQt graphical interface with month calendars and schedule tables.

---

## 1. Modular Architecture Overview

```
+---------------------------------------------------------+
|                  Desktop GUI (gui/)                     |
|                                                         |
| - gui/app.py (Desktop Launcher)                         |
| - gui/main_window.py (Period inputs, weights, export)   |
| - gui/widgets/calendar_view.py (Color-coded calendar)   |
| - gui/widgets/list_view.py (Chronological table)        |
| - gui/model.py (QThread asynchronous solver worker)     |
+----------------------------+----------------------------+
                             |
                             v
+---------------------------------------------------------+
|               excel_integration.py                      |
|                                                         |
| - load_experiment_metadata(excel_path) -> metadata_map  |
| - parse_date_intervals(raw_val) -> [(start, end), ...]  |
| - export_schedule_to_excel(excel_path, tt, solution)    |
+----------------------------+----------------------------+
                             |
                             v
+---------------------------------------------------------+
|                  problem_generator.py                   |
|                                                         |
| - Historical benchmarks (Summer, Autumn, Late, Early)   |
| - generate_unified_2026_2027_problem() -> TimeTable     |
+----------------------------+----------------------------+
                             |
                             v
+---------------------------------------------------------+
|                        domain.py                        |
|                                                         |
| - Timeslot, Instrument, Beamtime, Availability,         |
|   TimeTable, AvailabilityType, ScheduleResult           |
+----------------------------+----------------------------+
                             |
                             v
+---------------------------------------------------------+
|                   scheduler_engine.py                   |
|                                                         |
| - solve_with_ortools(tt, return_solution, weights...)   |
+---------------------------------------------------------+
```

---

## 2. Core Domain Model (`domain.py`)

The scheduler uses Python's standard `dataclasses` library to define a strongly-typed representation of the scheduling domain.

### Domain Classes Detail

#### `Timeslot` (`frozen=True`)
Represents a discrete calendar day ($24\text{ hours}$).
* **Attributes**:
  * `id`: sequential integer (`0` to `N-1`), utilized as the variable domain by OR-Tools.
  * `day`: standard python `datetime.date`.
  * `start_time`: computed midnight timestamp.
  * `day_of_week`: string representation (e.g., `"Monday"`, `"Saturday"`).

#### `Instrument` (`frozen=True`)
Represents a physical beamline instrument (e.g., `"ZOOM"`).
* **Attributes**:
  * `id`: unique identifier.
  * `name`: display name of the instrument.

#### `Beamtime`
Represents a single requested reservation slot for an experiment.
* **Attributes**:
  * `id`: unique integer identifier.
  * `environment`: string identifier representing the sample environment (e.g., `"SC"`, `"7T"`, `"Rheometer"`).
  * `local_contact`: assigned staff scientist (e.g., `"NM"`, `"JD"`), compound contact (e.g. `"JD/NM"`), or `"None"`.
  * `user_group`: proposal code (e.g., `"BT"`, `"WI"`).
  * `instrument`: reference to target `Instrument`.
  * `duration_days`: duration of the experiment in days ($d_i \ge 1$).
  * `is_maintenance`: boolean flag identifying facility maintenance or recovery slots.
  * `timeslot`: assigned start `Timeslot` (populated after solving).

#### `Availability` (`frozen=True`)
Represents black-out dates or user-preferred scheduling dates.
* **Attributes**:
  * `user_group`: target proposal code.
  * `start_date` / `end_date`: boundary dates.
  * `availability_type`: `AvailabilityType.UNAVAILABLE` (hard black-outs) or `AvailabilityType.PREFERRED` (bonus reward slots).

#### `TimeTable`
An aggregate container holding `availability_list`, `timeslot_list`, `instrument_list`, and `beamtime_list`.

#### `ScheduleResult` (`dict` subclass)
Structured outcome returned by `solve_with_ortools(return_solution=True)`:
* Provides full dictionary indexing (`result[bt_id]` and `result["objective"]`).
* Exposes type-safe properties: `.objective`, `.status`, `.is_feasible`.

---

## 3. Solver Preparation & Domain Reduction (`scheduler_engine.py`)

Before passing the problem to the CP-SAT solver, the engine performs domain reduction:
1. Availability ranges are mapped into per-day tuples:
   $$\text{unavailable\_set} = \{ (\text{user\_group}, \text{slot\_id}) \}$$
2. For each beamtime $i$, allowed start days $\mathcal{A}_i$ are pre-computed:
   $$\mathcal{A}_i = \left\{ s \in [0, N - d_i] \;\middle|\; \forall t \in [s, s + d_i - 1], \, (\text{user\_group}_i, t) \notin \text{unavailable\_set} \right\}$$
3. If $\mathcal{A}_i = \emptyset$, presence is forced to 0 upfront, avoiding wasted search effort.

---

## 4. Modeling in CP-SAT

Each requested beamtime is modeled as an **optional interval variable**:
$$\mathcal{I}_i = \text{NewOptionalIntervalVar}(\text{start}_i, \text{duration}_i, \text{end}_i, \text{present}_i)$$

* **Presence**: $\text{present}_i + \text{miss}_i = 1$.
* **Staffing Flexibility**: Slash-delimited local contacts (e.g. `"JD/NM"`) create disjunctive optional intervals for candidate scientists, allowing either scientist to supervise while preventing double-booking.
* **Unassigned Staff**: Local contacts with `"None"` or empty strings are excluded from staff locks.

---

## 5. Desktop Application Architecture (`gui/`)

The desktop application is built with PyQt using a Model-View-Controller pattern:
* **`gui/model.py` (`SchedulerGUIModel`)**: Bridge between user inputs and domain logic. Executes `solve_with_ortools` on a background `QThread` (`SolverWorker`).
* **`gui/widgets/calendar_view.py` (`CalendarScheduleWidget`)**: Renders monthly grids with colored experiment blocks, environment tags, weekend highlighting, and tooltips.
* **`gui/widgets/list_view.py` (`ListScheduleWidget`)**: Searchable, sortable chronological table of daily assignments.
* **`gui/main_window.py` (`SchedulerMainWindow`)**: Primary desktop window containing period inputs, proposal stack checklists, solver parameter spinboxes, and Excel export buttons.
