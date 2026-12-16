# Scientific Models & Mathematical Specification: OR-Tools Beamtime Scheduler

## 1. Domain Modeling & Scientific Context

In large-scale research facilities such as the ISIS Neutron and Muon Source, beamtime allocation must balance physical beamline capacities, scientific sample environment constraints, operational staffing (Local Contacts / Instrument Scientists), and external user constraints.

The problem is modeled as a discrete-time **Constraint Satisfaction and Optimization Problem (COP)** solved over a planning horizon $T = \{0, 1, \dots, N-1\}$ of calendar days.

### 1.1 Temporal Units & Dimensions
* **Time Step**: 1 timeslot = 1 calendar day ($24 \text{ hours}$, midnight-to-midnight).
* **Durations**: Integer day counts $d_i \ge 1$.
* **Domains**: Discrete integer domains. All calculations are integer-based; no floating-point arithmetic is used within the CP-SAT engine.

---

## 2. Mathematical Formulation

### 2.1 Decision Variables per Beamtime Request $i \in \{1, \dots, B\}$

For each requested experiment $i$ with duration $d_i \in \mathbb{Z}^+$:
1. **Presence Indicator**: $p_i \in \{0, 1\}$ ($1$ if scheduled, $0$ if unscheduled).
2. **Miss Indicator**: $m_i \in \{0, 1\}$, with constraint:
   $$p_i + m_i = 1$$
3. **Start Slot**: $s_i \in \mathcal{A}_i \subseteq \{0, \dots, N - d_i\}$, where $\mathcal{A}_i$ is the reduced domain.
4. **End Slot**: $e_i \in \{d_i, \dots, N\}$, constrained by:
   $$e_i = s_i + d_i$$
5. **Optional Interval Variable**:
   $$\mathcal{I}_i = \text{OptionalInterval}(s_i, d_i, e_i, p_i)$$
   $\mathcal{I}_i$ is active in resource constraints if and only if $p_i = 1$.

### 2.2 Domain Reduction (Pre-Solver Pruning)

For user group $u_i$ and requested duration $d_i$, let $\mathcal{U}_{u_i} \subset T$ be the set of days marked as unavailable.
The valid start domain $\mathcal{A}_i$ is:
$$\mathcal{A}_i = \left\{ s \in \{0, \dots, N - d_i\} \;\middle|\; \forall t \in [s, s + d_i - 1], \, t \notin \mathcal{U}_{u_i} \right\}$$
If $\mathcal{A}_i = \emptyset$, then $p_i$ is forced to $0$, and a dummy start variable is assigned.

---

### 2.3 Hard Operational Constraints

#### 1. Instrument Exclusivity (Physical Non-Overlap)
$$\forall \text{ instrument } k, \quad \text{NoOverlap}\left( \left\{ \mathcal{I}_i \mid \text{instrument}_i = k \right\} \right)$$

#### 2. Staff Scientist (Local Contact) Coverage
$$\forall \text{ staff member } c, \quad \text{NoOverlap}\left( \left\{ \mathcal{I}_i \mid \text{local\_contact}_i = c \right\} \right)$$

#### 3. User Group Exclusivity
$$\forall \text{ user group } u, \quad \text{NoOverlap}\left( \left\{ \mathcal{I}_i \mid \text{user\_group}_i = u \right\} \right)$$

#### 4. Sliding Recovery Window (`recovery_window = W > 0`)
To prevent instrument fatigue and allow equipment calibration, there must be at least one day without user experiments in every sliding window of $W$ consecutive days.
Let $a_{i,t} \in \{0, 1\}$ indicate if experiment $i$ is active on day $t$:
$$a_{i,t} = 1 \iff p_i = 1 \land s_i \le t < e_i$$
Instrument active day indicator $D_t \in \{0, 1\}$:
$$D_t = \bigvee_{i \in \text{UserExps}} a_{i,t} = \max_{i \in \text{UserExps}} (a_{i,t})$$
Sliding window constraint:
$$\forall t \in \{0, \dots, N - W\}, \quad \sum_{k=0}^{W-1} D_{t+k} \le W - 1$$

#### 5. Weekend Setup Change Prohibition (`no_weekend_setup_change = True`)
Swapping sample environments requires engineering support unavailable over weekends.
For two experiments $i, j$ on the same instrument with $\text{env}_i \neq \text{env}_j$:
$$\text{b2b}_{i,j} = 1 \iff p_i = 1 \land p_j = 1 \land e_i = s_j$$
$$\forall s \in \text{WeekendSlots}, \quad s_j \neq s \quad \text{OnlyEnforceIf}(\text{b2b}_{i,j})$$

---

### 2.4 Multi-Objective Cost Function

The objective is to minimize total cost:
$$\min \left[ \text{SCALE} \times \left( C_{\text{miss}} + C_{\text{compact}} + C_{\text{env}} + C_{\text{b2b}} + C_{\text{we\_start}} - R_{\text{weekend}} \right) + C_{\text{earliness}} \right]$$

#### 1. Unscheduled Penalty ($C_{\text{miss}}$)
$$C_{\text{miss}} = \sum_{i=1}^B w_{\text{unsched}} \cdot m_i$$

#### 2. Presence-Aware Group Compactness ($C_{\text{compact}}$)
To cluster experiments belonging to the same user group $u$ on instrument $k$:
$$\text{adj\_min}_i = \begin{cases} s_i & \text{if } p_i = 1 \\ N & \text{if } p_i = 0 \end{cases}, \quad \text{adj\_max}_i = \begin{cases} s_i & \text{if } p_i = 1 \\ -N & \text{if } p_i = 0 \end{cases}$$
$$\text{span}_{u,k} = \max_{i \in \mathcal{G}_{u,k}}(\text{adj\_max}_i) - \min_{i \in \mathcal{G}_{u,k}}(\text{adj\_min}_i)$$
$$\text{excess}_{u,k} = \max\left(0, \, \text{span}_{u,k} - \left( \sum_{i \in \mathcal{G}_{u,k}} p_i - 1 \right)\right)$$
$$C_{\text{compact}} = \sum_{u, k} w_{\text{soft}} \cdot \text{excess}_{u,k}$$

#### 3. Sample Environment Setup Stability ($C_{\text{env}}$)
To prevent frequent environment changes, setups with span $> 1$ day incur a penalty:
$$\text{far}_{e,k} = 1 \iff \max_{i \in \mathcal{E}_{e,k}}(\text{adj\_max}_i) - \min_{i \in \mathcal{E}_{e,k}}(\text{adj\_min}_i) > 1$$
$$C_{\text{env}} = \sum_{e, k} w_{\text{soft}} \cdot \text{far}_{e,k}$$

#### 4. Setup-Change Recovery Buffer ($C_{\text{b2b}}$)
Penalizes consecutive scheduling of different environments without a gap:
$$C_{\text{b2b}} = \sum_{i < j, \, \text{env}_i \neq \text{env}_j} w_{\text{soft}} \cdot \text{b2b}_{i,j}$$

#### 5. Weekend Start Penalty ($C_{\text{we\_start}}$)
$$C_{\text{we\_start}} = \sum_{i} w_{\text{we\_start}} \cdot \left( \mathbb{I}(s_i \in \text{Sat}) + \mathbb{I}(s_i \in \text{Sun}) \right) \cdot p_i$$

#### 6. Weekend Adjacency Reward ($R_{\text{weekend}}$)
Rewards scheduling related experiments over a weekend ($span \le 1$ and overlapping weekend):
$$R_{\text{weekend}} = \sum_{u,k} w_{\text{med}} \cdot \text{weekend\_reward}_{u,k}$$

#### 7. Earliness Preference & Objective Scaling ($C_{\text{earliness}}$)
When `earliness_w > 0`, `SCALE = 10` is applied to all soft terms, and earliness acts as a tie-breaker:
$$C_{\text{earliness}} = \sum_{i} w_{\text{earliness}} \cdot s_i$$

---

## 3. Mathematical & Algorithmic Flaws Identified

### 3.1 Defective Desired Starts Formulation (`scheduler_engine.py:136`)
* **Code**:
  ```python
  desired_starts = [s for s in allowed if any(((bt.user_group, t) in [(u, s_idx) for (u, s_idx) in []]) is False for t in range(s, s + dur))]
  ```
* **Analysis**: `[(u, s_idx) for (u, s_idx) in []]` is an empty list `[]`. The condition `(bt.user_group, t) in []` evaluates to `False`. Thus `False is False` is always `True`.
* **Empirical Evidence**: Every single beamtime is treated as having desired starts on all dates, awarding an unintended bonus of `-med_w` to every scheduled beamtime.

### 3.2 Weekend Adjacency Logic Flaw (`scheduler_engine.py:173-177`)
* **Code**:
  ```python
  if fri_starts:
      s_i = model.NewBoolVar(f"sat_bt_{bt.id}")
      pairs: List[List[int]] = []
      for s in allowed:
          pairs.append([s, 1 if s in sun_starts else 0])  # Bug: sun_starts used instead of fri_starts
      model.AddAllowedAssignments([start_vars[i], s_i], pairs)
      model.Add(s_i <= present_vars[i])
      sat_bool[i] = s_i
  ```
* **Analysis**: Copy-paste defect. Inside `if fri_starts:`, it tests `s in sun_starts`. Furthermore, `sat_bool[i]` is repeatedly overwritten by `sat_starts`, `sun_starts`, and `fri_starts`.
* **Empirical Evidence**: Friday/Saturday pairings fail to receive the weekend reward (`Obj: -20.0` instead of `-30.0`). Only Sunday overlaps trigger it.
* **Semantic Conflict**: The grouping is implemented on `(user_group, instrument)` in line 243, while documentation and test naming refer to `same_sample_environment_over_weekend`.

### 3.3 Leakage of Earliness Minimization into Unscheduled Beams (`scheduler_engine.py:445`)
* **Code**:
  ```python
  if earliness_w > 0:
      for i, bt in enumerate(beamtimes):
          if bt.user_group == "Maintenance Day":
              continue
          scaled_obj_terms.append(earliness_w * start_vars[i])
  ```
* **Analysis**: `start_vars[i]` is added to the minimization objective even when $p_i = 0$ (unscheduled). For unscheduled beamtimes, the solver is forced to arbitrarily minimize the dummy start variable.

### 3.4 Local Contact `"None"` and Compound Contact Inconsistencies
* **Analysis**:
  1. Setting `local_contact = "None"` causes all such beamtimes to be grouped together under staff resource `"None"`. On multi-instrument facilities, two experiments without a local contact cannot run simultaneously on the same day.
  2. Compound contacts such as `"JD/NM"` are treated as atomic strings, preventing the solver from detecting that `"JD"` cannot simultaneously supervise another experiment.

---

## 4. Reproducibility & Solver Determinism

1. **Solver Determinism**:
   * Google OR-Tools CP-SAT is deterministic given identical models and single-threaded execution (`num_search_workers = 1`).
   * `scheduler_engine.py:452` sets `num_search_workers = 8`. Multi-threaded search introduces non-deterministic thread racing unless a fixed random seed is specified (`random_seed`).
2. **Execution Time Limit**:
   * Configured to `max_time_in_seconds = 120.0`. If a complex instance does not prove optimality within 120s, it returns a feasible solution whose objective may vary slightly across runs due to search worker non-determinism.
