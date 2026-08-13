# Architecture & Domain Model

This document describes the software architecture, domain representation, and modeling approach used in the Beamtime Scheduler. 

Following a major modular refactoring, the codebase is strictly decoupled to ensure maintainability, testability, and clarity. The logic is divided into three key pillars:
1. **Domain Data Layer (`domain.py`)**: Defines immutable domain dataclasses and standard types.
2. **Solver Optimization Engine (`scheduler_engine.py`)**: Builds the CP-SAT model and executes the solver with parameterizable weights.
3. **Problem Data Configuration (`problem_generator.py`)**: Stores raw experiment schedules and unavailable dates, isolated completely from the scheduling math.

---

## 1. Modular Architecture Overview

```
+---------------------------------------------------------+
|                  problem_generator.py                   |
|                                                         |
| - generate_summer_2026_problem() -> TimeTable           |
| - generate_autumn_2026_problem() -> TimeTable           |
+----------------------------+----------------------------+
                             |
                             | (Imports types & returns)
                             v
+---------------------------------------------------------+
|                        domain.py                        |
|                                                         |
| - Timeslot, Instrument, Beamtime, Availability,         |
|   TimeTable, AvailabilityType, create_availability_list |
+----------------------------+----------------------------+
                             |
                             | (Provides typed structure to)
                             v
+---------------------------------------------------------+
|                   scheduler_engine.py                   |
|                                                         |
| - solve_with_ortools(tt, return_solution, weights...)   |
+---------------------------------------------------------+
                             ^
                             | (Delegated & called by)
+----------------------------+----------------------------+
|  OR_Tool_scheduler.py / OR_Tool_scheduler_Autumn2026...  |
|  (Backwards-compatible wrappers & script entrypoints)   |
+---------------------------------------------------------+
```

---

## 2. Core Domain Model (`domain.py`)

The scheduler uses Python's standard `dataclasses` library to define a strongly-typed, immutable representation of the scheduling domain. This structure decouples the business logic and scheduling inputs from the solver implementation.

### Domain Classes Detail

#### `Timeslot`
Represents a discrete scheduler step, which is mapped to a calendar day.
* **Attributes**:
  * `id`: unique sequential integer (`0` to `N-1`), utilized as the variable domain value by OR-Tools.
  * `day`: standard python `datetime.date`.
  * `start_time`: automatically computed in `__post_init__` as the midnight datetime of that day.
  * `day_of_week`: string representation (e.g., `"Monday"`, `"Saturday"`), automatically generated.

#### `Instrument`
Represents a scientific instrument or beamline (e.g., "ZOOM").
* **Attributes**:
  * `id`: unique identifier.
  * `name`: display name of the instrument.

#### `Beamtime` (Experiment Reservation Request)
Represents a single requested reservation slot for an experiment.
* **Attributes**:
  * `id`: unique identifier.
  * `environment`: string identifier representing the sample environment (e.g., `"SC"` (Superconducting Magnet), `"7T"` (7-Tesla Magnet), `"Rheometer"`, `"None"`).
  * `local_contact`: name or ID of the assigned staff member who must support the experiment (e.g., `"SANS"`, `"DH"`).
  * `user_group`: name or ID of the user group executing the experiment.
  * `instrument`: reference to the `Instrument` object.
  * `duration_days`: duration of the experiment in days (defaults to 1).
  * `timeslot`: assigned start `Timeslot` (populated after solving).

#### `Availability`
Represents black-out dates for user groups.
* **Attributes**:
  * `user_group`: target user group.
  * `start_date` / `end_date`: boundary dates of the availability state.
  * `availability_type`: Enum indicating availability (currently `AvailabilityType.UNAVAILABLE`).

#### `TimeTable`
An aggregate container holding all data required to represent a scheduling problem instance.

---

## 3. Solver Preparation & Domain Reduction (`scheduler_engine.py`)

Before passing the problem to the OR-Tools solver, the scheduler performs an essential **domain reduction** step. This pre-computation filters out impossible states early, substantially shrinking the search space and speeding up solver convergence.

### Mapping Calendar Dates to Solver Indices
A dictionary mapping dates to timeslot IDs (`date_to_slot: Dict[date, int]`) is created. Using this, the availability rules (which are specified as date ranges) are converted into a flat set of unavailable timeslots per user group:
$$\text{unavailable\_set} = \{ (\text{user\_group}, \text{slot\_id}) \}$$

### Pruning Allowed Start Days
For each `Beamtime` $i$ with duration $d_i$:
- A timeslot $s$ is a **valid start slot** if and only if **none** of the timeslots in the range $[s, s + d_i - 1]$ are marked as unavailable for that user group.
- Formally, the set of allowed start slots $\mathcal{A}_i$ for beamtime $i$ in a cycle of $N$ timeslots is:
  $$\mathcal{A}_i = \left\{ s \in [0, N - d_i] \;\middle|\; \forall t \in [s, s + d_i - 1], \, (\text{user\_group}_i, t) \notin \text{unavailable\_set} \right\}$$

This set $\mathcal{A}_i$ is used as the strict domain for the CP-SAT start variables.

---

## 4. Modeling in CP-SAT

The scheduler utilizes the CP-SAT (Constraint Programming - Satisfiability) solver engine. Each experiment slot is modeled as an **optional interval variable**.

### Variables per Beamtime $i$

1. **Presence Boolean Variable (`present_i`)**:
   - `present_i == 1`: The experiment is scheduled.
   - `present_i == 0`: The experiment is left unscheduled (assigned a penalty in the objective).
2. **Miss Boolean Variable (`miss_i`)**:
   - Tied directly to presence: `present_i + miss_i == 1`.
3. **Start Integer Variable (`start_i`)**:
   - Bound by the pruned domain $\mathcal{A}_i$: `model.NewIntVarFromDomain(Domain.FromValues(allowed_slots))` if $\mathcal{A}_i \neq \emptyset$.
   - If $\mathcal{A}_i = \emptyset$, a dummy start variable is created and presence is forced to `0`: `model.Add(present_i == 0)`.
4. **End Integer Variable (`end_i`)**:
   - Constrained such that: `end_i == start_i + duration_i`.
5. **Optional Interval Variable (`interval_i`)**:
   - Declared using `model.NewOptionalIntervalVar(start_i, duration_i, end_i, present_i, name)`.
   - Optional intervals are critical because they only trigger constraints (such as `NoOverlap`) when `present_i == 1`.

---

## 5. Resource Grouping & Interval Collection

To enforce resource constraints efficiently, the scheduler maps each beamtime's optional interval variable to its underlying resources:

* **Instruments**: Map `instrument.id` $\to$ List of intervals.
* **Local Contacts**: Map `local_contact` string $\to$ List of intervals.
* **User Groups**: Map `user_group` string $\to$ List of intervals.

These maps allow the scheduler to easily apply `model.AddNoOverlap(intervals)` for each resource, ensuring that no single resource is over-allocated at any point in time.

To learn how these resource maps are used to build hard constraints and how the objective terms are calculated, see the **[Constraints & Objectives Reference](./constraints.md)**.
