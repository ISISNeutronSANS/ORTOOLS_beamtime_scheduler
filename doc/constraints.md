# Constraints & Objectives Reference

The Beamtime Scheduler coordinates schedules by solving a multi-objective optimization problem. This document provides a mathematical and technical reference for all **Hard Constraints** and **Soft Objectives**.

---

## 1. Hard Constraints (Feasibility Guarantees)

A schedule is feasible if and only if it satisfies all of the following rules for all active experiments:

### A. Non-Overlap Constraints (`AddNoOverlap`)

1. **Instrument Exclusivity**:
   At most one active experiment may run on an instrument at any given time.
   $$\forall \text{ instrument } k, \quad \text{NoOverlap}\left( \left\{ \mathcal{I}_i \mid \text{instrument}_i = k \right\} \right)$$

2. **Disjunctive Staff Scientist Coverage**:
   * Experiments without assigned local contacts (`local_contact = "None"` or empty) impose no staff constraint and run without staff locks.
   * Single local contacts (`local_contact = "JD"`) require dedicated coverage:
     $$\forall \text{ scientist } c, \quad \text{NoOverlap}\left( \left\{ \mathcal{I}_i \mid \text{local\_contact}_i = c \right\} \right)$$
   * **Compound Local Contacts** (e.g. `"JD/NM"`): A slash-delimited list indicates that **either** scientist can supervise. The solver assigns supervisor variable $b_{i,c} \in \{0, 1\}$ for each candidate $c \in \{\text{JD}, \text{NM}\}$:
     $$\sum_{c} b_{i,c} = \text{present}_i$$
     Enforcing `NoOverlap` for each scientist guarantees neither is double-booked while providing operational flexibility.

3. **User Group Exclusivity**:
   A single research team cannot participate in two concurrent experiments on the same day.
   $$\forall \text{ user group } u, \quad \text{NoOverlap}\left( \left\{ \mathcal{I}_i \mid \text{user\_group}_i = u \right\} \right)$$

---

### B. User Black-Out Unavailability & Domain Reduction
Proposals often specify dates when researchers cannot attend.
* **Pre-Solver Domain Pruning**: For an experiment of duration $d_i$, start slot $s$ is valid only if every day in $[s, s + d_i - 1]$ is available:
  $$\mathcal{A}_i = \left\{ s \in [0, N - d_i] \;\middle|\; \forall t \in [s, s + d_i - 1], \, t \notin \mathcal{U}_{u_i} \right\}$$
* If $\mathcal{A}_i = \emptyset$, the experiment is marked unfeasible upfront, forcing $\text{present}_i = 0$.

---

### C. Advanced Operational Constraints

#### 1. Per-Instrument Sliding Recovery Window (`recovery_window > 0`)
To prevent instrument fatigue and allow equipment calibration, there must be at least one day without user experiments in every sliding window of $W$ consecutive days (e.g., $W = 10$).
* **Instrument Active State**: Day $t$ is active on instrument $k$ if at least one user experiment is running (maintenance days and catch-up days are excluded, satisfying recovery requirements):
  $$\text{active}_{k,t} = \bigvee_{i \in \text{UserExps}_k} \left( \text{present}_i \land \text{start}_i \le t < \text{end}_i \right)$$
* **Sliding Window Constraint**:
  $$\forall k, \forall t \in [0, N - W], \quad \sum_{\tau=0}^{W-1} \text{active}_{k, t+\tau} \le W - 1$$

#### 2. Weekend Setup-Change Prohibition (`no_weekend_setup_change = True`)
Swapping sample environments requires specialized engineering support unavailable over weekends.
* **Back-to-Back Transition Event**:
  $$\text{b2b}_{i,j} = 1 \iff \text{present}_i = 1 \land \text{present}_j = 1 \land \text{instrument}_i = \text{instrument}_j \land \text{env}_i \neq \text{env}_j \land \text{end}_i = \text{start}_j$$
* **Weekend Exclusion**:
  If $\text{b2b}_{i,j} = 1$, the transition day $\text{start}_j$ cannot fall on Saturday or Sunday:
  $$\forall s \in \{\text{Saturdays}, \text{Sundays}\}, \quad \text{start}_j \neq s \quad \text{OnlyEnforceIf}(\text{b2b}_{i,j})$$

---

## 2. Multi-Objective Optimization (Soft Objectives)

When multiple feasible schedules exist, the solver minimizes total operational cost:

$$\min \left[ \text{SCALE} \times \left( C_{\text{miss}} + C_{\text{compact}} + C_{\text{env}} + C_{\text{setup\_gap}} + C_{\text{we\_start}} - R_{\text{weekend}} - R_{\text{preferred}} \right) + C_{\text{earliness}} \right]$$

### Parameter Weights Summary

| Parameter | Description | Default Weight | Autumn Config | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `UNSCHED_PENALTY` | Cost for failing to schedule an experiment | `1000` | `10` | High penalty prioritizes scheduling all proposals |
| `WEEKEND_START_PENALTY` | Cost for starting an experiment on Sat/Sun | `0` | `100` | In Autumn, avoids weekend starts even if dropping beams |
| `MED_W` | Medium reward weight (Weekend / Preferred dates) | `10` | `1` | Rewards optimal calendar placements |
| `SOFT_W` | Soft weight (Compactness excess / Setup far) | `1` | `1` | Governs clustering and setup transitions |
| `earliness_w` | Preference to pull experiments to earlier dates | `0` | `0` | Set to `1` in Unified cycle as secondary tie-breaker |

---

## 3. Mathematical Formulations of Soft Terms

### A. Unscheduled (Miss) Penalty ($C_{\text{miss}}$)
$$C_{\text{miss}} = \sum_{i} \text{UNSCHED\_PENALTY} \times (1 - \text{present}_i)$$

### B. Presence-Aware Group Compactness ($C_{\text{compact}}$)
To cluster multiple beamtimes for the same user group on the same instrument:
$$\text{adj\_min}_i = \begin{cases} \text{start}_i & \text{if } \text{present}_i = 1 \\ N & \text{if } \text{present}_i = 0 \end{cases}, \quad \text{adj\_max}_i = \begin{cases} \text{start}_i & \text{if } \text{present}_i = 1 \\ -N & \text{if } \text{present}_i = 0 \end{cases}$$
$$\text{span}_{u,k} = \max_{i \in \mathcal{G}_{u,k}}(\text{adj\_max}_i) - \min_{i \in \mathcal{G}_{u,k}}(\text{adj\_min}_i)$$
$$\text{excess}_{u,k} = \max\left(0, \, \text{span}_{u,k} - \left( \sum_{i \in \mathcal{G}_{u,k}} \text{present}_i - 1 \right)\right)$$
$$C_{\text{compact}} = \sum_{u,k} \text{SOFT\_W} \times \text{excess}_{u,k}$$

### C. Sample Environment Setup Stability ($C_{\text{env}}$)
Identical sample environments on the same instrument are clustered together:
$$\text{far}_{e,k} = 1 \iff \max_{i \in \mathcal{E}_{e,k}}(\text{adj\_max}_i) - \min_{i \in \mathcal{E}_{e,k}}(\text{adj\_min}_i) > 1$$
$$C_{\text{env}} = \sum_{e,k} \text{SOFT\_W} \times \text{far}_{e,k}$$

### D. Setup-Change Recovery Buffer ($C_{\text{setup\_gap}}$)
Penalizes consecutive scheduling of different sample environments without a buffer day:
$$C_{\text{setup\_gap}} = \sum_{i < j, \, \text{env}_i \neq \text{env}_j} \text{SOFT\_W} \times (\text{b2b}_{i,j} + \text{b2b}_{j,i})$$

### E. Weekend Adjacency Rewards ($R_{\text{weekend}}$)
Rewards scheduling related experiments over a weekend ($span \le 1$ touching Saturday):
* Applies to pairs sharing the same **User Group**, AND
* Applies to pairs sharing the same **Sample Environment**.
$$R_{\text{weekend}} = \sum_{u,k} \text{MED\_W} \times \text{we\_reward}_{u,k} + \sum_{e,k} \text{MED\_W} \times \text{we\_reward}_{e,k}$$

### F. Preferred Date Bonus ($R_{\text{preferred}}$)
Proposals with `AvailabilityType.PREFERRED` receive a bonus reward when scheduled on preferred dates:
$$R_{\text{preferred}} = \sum_{i} \text{MED\_W} \times \text{preferred\_start}_i$$

### G. Earliness Preference and Secondary Tie-Breaking ($C_{\text{earliness}}$)
When `earliness_w > 0`, all primary terms are scaled by $10\times$ (`SCALE = 10`), and earliness minimizes start slots of scheduled experiments without distorting primary rules:
$$C_{\text{earliness}} = \sum_{i} \text{earliness\_w} \times (\text{present}_i \cdot \text{start}_i)$$
*(Dummy variables of unscheduled beams contribute $0$ and cannot affect the objective).*
