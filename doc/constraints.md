# Constraints & Objectives Reference

The Beamtime Scheduler coordinates schedules by solving a multi-objective optimization problem. This document provides a mathematical and technical reference for all **Hard Constraints** and **Soft Objectives** implemented in the CP-SAT formulation.

---

## 1. Hard Constraints (Feasibility Rules)

A schedule is considered **feasible** if and only if all hard constraints are satisfied for every scheduled (present) beamtime interval.

### Resource No-Overlap Constraints
No-overlap rules are implemented using the CP-SAT solver's cumulative resource constraint engine (`model.AddNoOverlap`). This is highly efficient and automatically handles varying task durations.

#### A. Instrument Exclusivity (Physical Limit)
An instrument can host at most one active experiment at any timeslot.
$$\forall \text{ Instrument } k, \quad \text{NoOverlap}(\{ \text{Interval}_i \mid \text{instrument}_i = k \})$$

#### B. Local Contact (LC) Coverage (Staffing Limit)
A local contact (beamline scientist) can supervise at most one active experiment at any timeslot across all instruments they support.
$$\forall \text{ Local Contact } c, \quad \text{NoOverlap}(\{ \text{Interval}_i \mid \text{local\_contact}_i = c \})$$

#### C. User Group Exclusivity (User Capability Limit)
A user group can participate in at most one active experiment at any timeslot.
$$\forall \text{ User Group } u, \quad \text{NoOverlap}(\{ \text{Interval}_i \mid \text{user\_group}_i = u \})$$

### User Group Unavailability
A user group cannot be scheduled for any experiment during timeslots where they are unavailable. This is enforced during **domain reduction** (see [Architecture & Domain Model](./architecture.md)):
$$\forall i, \quad \forall t \in [\text{start}_i, \, \text{end}_i - 1], \quad (\text{user\_group}_i, t) \notin \text{unavailable\_set}$$

---

## 2. Multi-Objective Optimization (Soft Objectives)

When multiple feasible schedules exist, the solver minimizes a total cost function composed of several soft objectives. Weights differ between the Summer and Autumn configurations.

### Weights & Parameters Comparison

| Parameter | Description | Summer 2026 Weight | Autumn 2026 Weight |
| :--- | :--- | :--- | :--- |
| `UNSCHED_PENALTY` | Cost for failing to schedule a requested beamtime | `1000` | `10` |
| `WEEKEND_START_PENALTY` | Cost for starting an experiment on a weekend day | `0` (Disabled) | `100` |
| `MED_W` | Medium weight (Weekend reward / Desired starts) | `10` | `1` |
| `SOFT_W` | Soft weight (Compactness / Setup far penalties) | `1` | `1` |

---

## 3. Mathematical Formulations of Soft Objectives

### A. Unscheduled (Miss) Penalty
The scheduler must maximize the number of scheduled experiments. If a beamtime $i$ is not present, a penalty is applied.
$$\text{Cost}_{\text{miss}} = \sum_{i} \text{UNSCHED\_PENALTY} \times \text{miss}_i$$

---

### B. Presence-Aware Compactness (User Group & Instrument Stability)
We want to cluster experiments belonging to the same user group on the same instrument sequentially, minimizing "dead days" and travel overhead.

#### The Challenge of Absent Beams
In a partial scheduling model, some experiments might be left unscheduled (`present_i = 0`). If we compute the span as $\max(\text{start}) - \min(\text{start})$, we must prevent the start variables of **absent** beams from skewing the results.

To solve this, we define presence-aware **Adjusted Start Variables**:
$$\text{adj\_min}_i = \begin{cases} \text{start}_i & \text{if } \text{present}_i = 1 \\ N & \text{if } \text{present}_i = 0 \end{cases}$$
$$\text{adj\_max}_i = \begin{cases} \text{start}_i & \text{if } \text{present}_i = 1 \\ -N & \text{if } \text{present}_i = 0 \end{cases}$$
*(where $N$ is the total number of timeslots in the cycle).*

#### Enforcing Presence-Aware Extremes in CP-SAT:
```python
model.Add(adj_min == start_vars[i]).OnlyEnforceIf(present_vars[i])
model.Add(adj_min == n_slots).OnlyEnforceIf(present_vars[i].Not())

model.Add(adj_max == start_vars[i]).OnlyEnforceIf(present_vars[i])
model.Add(adj_max == -n_slots).OnlyEnforceIf(present_vars[i].Not())
```

#### Compactness Penalty Formulation:
For a group of beamtimes $\mathcal{G}_{u,k}$ belonging to user group $u$ on instrument $k$:
1. We define the active group boundaries:
   $$\text{min\_var} = \min_{i \in \mathcal{G}_{u,k}} (\text{adj\_min}_i)$$
   $$\text{max\_var} = \max_{i \in \mathcal{G}_{u,k}} (\text{adj\_max}_i)$$
2. We compute the schedule span:
   $$\text{span} = \text{max\_var} - \text{min\_var}$$
3. We count the active present experiments:
   $$\text{pc} = \sum_{i \in \mathcal{G}_{u,k}} \text{present}_i$$
4. We define the compactness excess (number of empty gap days within the span):
   $$\text{compact\_excess} = \max(0, \, \text{span} - (\text{pc} - 1))$$
5. We add this to the minimization objectives:
   $$\text{Cost}_{\text{compact}} = \sum_{u,k} \text{SOFT\_W} \times \text{compact\_excess}_{u,k}$$

---

### C. Sample Environment Setup Stability (Far Penalty)
Changing sample environments (e.g., swapping a 7-Tesla magnet for a Rheometer) requires significant manual labor, calibration, and beam downtime. Therefore, experiments using the **same sample environment** on the **same instrument** should be scheduled together.

For a group of beamtimes $\mathcal{E}_{e,k}$ utilizing sample environment $e$ on instrument $k$:
1. Compute the active boundaries and span of the group using the same adjusted-start method:
   $$\text{span} = \max_{i \in \mathcal{E}_{e,k}}(\text{adj\_max}_i) - \min_{i \in \mathcal{E}_{e,k}}(\text{adj\_min}_i)$$
2. We define a binary decision variable $\text{far}_{e,k} \in \{0, 1\}$ which is triggered if the span exceeds a designated threshold (default $\text{SPAN\_THRESHOLD} = 1$ day):
   $$\text{far}_{e,k} = 1 \iff \text{span} > \text{SPAN\_THRESHOLD}$$
3. A soft penalty is applied for each environment setup that is scheduled far apart:
   $$\text{Cost}_{\text{env}} = \sum_{e,k} \text{SOFT\_W} \times \text{far}_{e,k}$$

---

### D. Weekend Adjacency Reward
Running the same sample environments over the weekend maximizes beam utilization.
For a group $\mathcal{G}_{u,k}$, if they overlap a Saturday, Sunday, or Friday, and are tightly packed ($\text{span} \le 1$), the scheduler rewards this layout:
$$\text{weekend\_reward}_{u,k} = 1 \iff (\text{span} \le 1) \land (\exists i \in \mathcal{G}_{u,k} \text{ overlapping weekend})$$
$$\text{Objective Benefit} = - \text{MED\_W} \times \text{weekend\_reward}_{u,k}$$

---

### E. Weekend Start Penalty (Autumn 2026 ZOOM Only)
Starting a new experiment on a Saturday or Sunday is highly discouraged due to limited weekend technical support and staffing constraints.
1. The solver identifies timeslots corresponding to Saturdays and Sundays:
   $$\mathcal{W} = \{ s \mid \text{day}(s) \in \{\text{Saturday}, \text{Sunday}\} \}$$
2. For each beamtime $i$, a boolean variable $\text{starts\_weekend}_i$ is mapped using `AddAllowedAssignments`:
   $$\text{starts\_weekend}_i = 1 \iff \text{present}_i = 1 \land \text{start}_i \in \mathcal{W}$$
3. This is penalized heavily in the objective function:
   $$\text{Cost}_{\text{weekend\_start}} = \sum_{i} \text{WEEKEND\_START\_PENALTY} \times \text{starts\_weekend}_i$$

---

## 4. Total Cost Minimization

The complete objective function minimized by the CP-SAT solver is:

$$\text{Minimize} \quad \text{Cost}_{\text{miss}} + \text{Cost}_{\text{compact}} + \text{Cost}_{\text{env}} + \text{Cost}_{\text{weekend\_start}} - \text{Cost}_{\text{weekend\_reward}} - \text{Cost}_{\text{desired\_start}}$$

To learn how to execute the solver scripts and run the regression tests, see the **[Execution & Testing Guide](./testing.md)**.
