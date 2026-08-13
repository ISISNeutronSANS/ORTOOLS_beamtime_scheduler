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

### Advanced Hard Constraints

#### D. Sliding-Window Recovery Days (`recovery_window > 0`)
To prevent instrument fatigue and allow regular calibration and hardware cooldown, we require at least one completely free recovery day (no user experiments running) within any sliding window of $W$ consecutive days (e.g., $W = 10$).

1. **Daily Active State Definition**:
   For each day $t \in [0, N-1]$, we define a boolean variable $\text{active\_on\_day}_{i,t}$ indicating if user experiment $i$ covers day $t$:
   $$\text{active\_on\_day}_{i,t} = 1 \iff \text{present}_i = 1 \land \text{start}_i \le t \land t < \text{end}_i$$
2. **Instrument Active State**:
   A day $t$ is active ($\text{day\_is\_active}_t = 1$) if at least one user experiment (excluding Maintenance Days) is running on that day. This is modeled using logical max-equality (equivalent to a logical OR):
   $$\text{day\_is\_active}_t = \max_{i \in \text{user\_experiments}} (\text{active\_on\_day}_{i,t})$$
3. **Sliding Window Constraint**:
   For every sliding window of size $W$, the sum of active days cannot exceed $W - 1$ (guaranteeing at least one free day):
   $$\forall t \in [0, N - W], \quad \sum_{k=0}^{W-1} \text{day\_is\_active}_{t+k} \le W - 1$$

#### E. Weekend Setup-Change Prohibition (`no_weekend_setup_change = True`)
Changing sample environments (e.g., switching from a 7T magnet to a Rheometer) requires specialized engineering support and calibration, which should not occur over weekends.

1. **Back-to-Back Transition Event**:
   For any two user experiments $i$ and $j$ on the same instrument with different sample environments ($\text{env}_i \neq \text{env}_j$):
   $$\text{b2b}_{i,j} = 1 \iff \text{present}_i = 1 \land \text{present}_j = 1 \land \text{end}_i = \text{start}_j$$
2. **Weekend Exclusion**:
   If $\text{b2b}_{i,j} = 1$, the transition day (which is $\text{start}_j$) cannot fall on any Saturday or Sunday:
   $$\forall s \in \{\text{Saturdays}, \text{Sundays}\}, \quad \text{start}_j \neq s \quad \text{OnlyEnforceIf}(\text{b2b}_{i,j})$$

---

## 2. Multi-Objective Optimization (Soft Objectives)

When multiple feasible schedules exist, the solver minimizes a total cost function composed of several soft objectives. Weights differ between the Summer and Autumn configurations.

### Weights & Parameters Comparison

| Parameter | Description | Summer 2026 Weight | Autumn 2026 Weight | Unified Excel Weight |
| :--- | :--- | :--- | :--- | :--- |
| `UNSCHED_PENALTY` | Cost for failing to schedule a requested beamtime | `1000` | `10` | `1000` |
| `WEEKEND_START_PENALTY` | Cost for starting an experiment on a weekend day | `0` | `100` | `0` |
| `MED_W` | Medium weight (Weekend reward / Desired starts) | `10` | `1` | `10` |
| `SOFT_W` | Soft weight (Compactness / Setup far penalties) | `1` | `1` | `1` |
| `earliness_w` | Preference to pull experiments to earlier dates | `0` (Disabled) | `0` (Disabled) | `1` (Tie-breaker) |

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

### D. Setup-Change Recovery Buffer (`gap_between_diff_env = True`)
While we want to group identical sample environments together back-to-back, we highly prefer to have a **free recovery day** or Maintenance Day between **different** sample environments to give engineers ample time to physically swap and calibrate equipment.

For any two user experiments $i$ and $j$ on the same instrument utilizing different environments ($\text{env}_i \neq \text{env}_j$):
1. We compute the back-to-back boolean variable:
   $$\text{b2b}_{i,j} = 1 \iff \text{present}_i = 1 \land \text{present}_j = 1 \land \text{end}_i = \text{start}_j$$
2. If they are scheduled back-to-back, a soft penalty is applied:
   $$\text{Cost}_{\text{setup\_change}} = \sum_{i, j \text{ with diff env}} \text{SOFT\_W} \times \text{b2b}_{i,j}$$
This soft penalty penalizes consecutive touchpoints of different environments, effectively driving the solver to place recovery days exactly during setup transitions.

---

### E. Earliness Preference and Objective Scaling (`earliness_w > 0`)
To make the schedule denser in earlier dates and thinner in the future, we add a soft preference to minimize the start timeslots of all scheduled experiments.

To ensure earliness acts strictly as a **secondary tie-breaker** and never overrules more important rules (such as scheduling presence, compactness, or environment grouping), we scale all existing objective terms by a factor of 10:

$$\text{Minimize} \quad 10 \times \left( \text{Cost}_{\text{miss}} + \text{Cost}_{\text{compact}} + \text{Cost}_{\text{env}} + \text{Cost}_{\text{setup\_change}} - \text{Cost}_{\text{weekend\_reward}} \right) + \sum_{i} \text{earliness\_w} \times \text{start\_vars}[i]$$

This mathematical layout guarantees that the solver will never break up a clustered environment or unschedule an experiment just to make it run earlier. But when multiple optimal configurations are possible, it pulls them as early as possible.
