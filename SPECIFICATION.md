# Independent Functional & Scientific Specification: OR-Tools Beamtime Scheduler

## 1. System Purpose & Operational Scope

The **OR-Tools Beamtime Scheduler** plans scientific user experiment cycles on beamline instruments at facilities such as the ISIS Neutron and Muon Source. The system operates on discrete daily timeslots, assigning experiment reservations to calendar dates while guaranteeing operational feasibility and optimizing beamline utilization and experiment quality.

This specification serves as the authoritative functional and mathematical contract for the codebase, independent of legacy implementation artifacts.

---

## 2. Domain Data Specification

### 2.1 Core Types & Units

* **Timeslot (`Timeslot`)**:
  * Unit: Discrete calendar day ($24\text{ hours}$, 00:00:00 to 23:59:59).
  * `id`: Sequential zero-based integer index ($0, \dots, N-1$).
  * `day`: `datetime.date`.
  * `day_of_week`: Weekday name (`"Monday" \dots "Sunday"`).
  * `is_weekend`: Boolean (`True` if Saturday or Sunday).

* **Instrument (`Instrument`)**:
  * `id`: Unique integer identifier.
  * `name`: Instrument name (e.g., `"ZOOM"`).

* **Local Contact (`LocalContact`)**:
  * Staff scientist responsible for beamline supervision.
  * Representation: List of candidate staff IDs, e.g. `["JD"]`, `["NM"]`.
  * **Compound Staff Rule** (Authoritative): A specification like `"JD/NM"` indicates that **either** scientist can supervise the experiment. An experiment is feasibly covered if at least one listed scientist is available and not concurrently supervising another experiment on that day.
  * **Unassigned Staff Rule** (Authoritative): A local contact value of `"None"`, `""`, or `None` signifies that no dedicated staff coverage is required. Such experiments are completely unconstrained by staff availability across all instruments.

* **Beamtime Request (`Beamtime`)**:
  * `id`: Unique integer identifier.
  * `user_group`: Identifier for the research team / proposal code (e.g., `"BT"`, `"AD"`).
  * `environment`: Sample environment equipment string (e.g., `"SC"`, `"7T"`, `"Rheometer"`).
  * `local_contact`: Staff scientist identifier or disjunctive list (e.g., `["JD", "NM"]`).
  * `instrument`: Target `Instrument`.
  * `duration_days`: Positive integer $d_i \ge 1$ days.
  * `is_maintenance`: Boolean flag indicating non-experimental operational days (e.g., maintenance, beam calibration, recovery).

* **Availability & Date Preferences (`Availability`)**:
  * `user_group`: Target user group.
  * `start_date`: Inclusive boundary date.
  * `end_date`: Inclusive boundary date ($start\_date \le end\_date$).
  * `availability_type`: Enumeration:
    * `UNAVAILABLE`: Hard black-out date range. The group cannot be scheduled for any day within this range.
    * `PREFERRED`: Soft preference range. The user prefers their experiment to begin or run within this range (receives a reward bonus).

---

## 3. Mathematical Constraints Specification

### 3.1 Hard Constraints (Feasibility Invariants)

A schedule is valid if and only if all scheduled (present) experiments satisfy:

1. **Instrument Non-Overlap**:
   For any instrument $k$, at most one active experiment may run on day $t$:
   $$\forall k, \forall t \in T, \quad \sum_{i \in \mathcal{B}_{k}} \mathbb{I}(p_i = 1 \land s_i \le t < e_i) \le 1$$

2. **Staff Coverage (Local Contact Disjunctive Supervision)**:
   * Experiments with `local_contact = None` impose no staff constraint.
   * For experiments requiring staff $L_i = \{c_1, \dots, c_k\}$, the solver must select an active supervisor $c \in L_i$ such that no supervisor is double-booked:
     $$\forall \text{ staff member } c, \forall t \in T, \quad \sum_{i: c \in L_i} \mathbb{I}(p_i = 1 \land \text{supervisor}_i = c \land s_i \le t < e_i) \le 1$$

3. **User Group Non-Overlap**:
   A user group cannot participate in two concurrent experiments on the same day:
   $$\forall u, \forall t \in T, \quad \sum_{i \in \mathcal{B}_{u}} \mathbb{I}(p_i = 1 \land s_i \le t < e_i) \le 1$$

4. **Black-out Unavailability**:
   For any experiment $i$, no active day may fall within a black-out range for $u_i$:
   $$\forall i, \forall t \in [s_i, e_i - 1], \quad t \notin \mathcal{U}_{u_i} \quad \text{OnlyEnforceIf}(p_i)$$

5. **Per-Instrument Sliding Recovery Window (`recovery_window = W`)**:
   For each instrument $k$, within every sliding window of $W$ consecutive days, there must be at least one day without user experiments ($is\_maintenance = False$):
   $$\forall k, \forall t \in [0, N - W], \quad \sum_{\tau=0}^{W-1} \left( \bigvee_{i \in \text{UserExps}_k} (p_i \land s_i \le t + \tau < e_i) \right) \le W - 1$$

6. **Weekend Setup Change Prohibition (`no_weekend_setup_change = True`)**:
   If experiment $i$ is immediately followed by experiment $j$ on the same instrument ($e_i = s_j$) with different sample environments ($\text{env}_i \neq \text{env}_j$ and neither is maintenance), the transition day $s_j$ must not be Saturday or Sunday:
   $$\text{b2b}_{i,j} = 1 \implies s_j \notin \{\text{Saturdays}, \text{Sundays}\}$$

---

### 3.2 Soft Objectives Specification

The objective function minimizes total penalty (equivalently maximizes satisfaction):

$$\min \left[ \text{SCALE} \times \left( C_{\text{miss}} + C_{\text{compact}} + C_{\text{env\_far}} + C_{\text{setup\_gap}} + C_{\text{we\_start}} - R_{\text{weekend}} - R_{\text{preferred}} \right) + C_{\text{earliness}} \right]$$

1. **Unscheduled Penalty ($C_{\text{miss}}$)**:
   $$C_{\text{miss}} = \sum_{i=1}^B w_{\text{unsched}} \cdot (1 - p_i)$$
   *Default Weight*: $1000$ (Summer / Unified), $10$ (Autumn).

2. **Presence-Aware Group Compactness ($C_{\text{compact}}$)**:
   Clusters multiple beamtimes for the same user group on the same instrument into contiguous days:
   $$\text{span}_{u,k} = \max_{i \in \mathcal{G}_{u,k}, p_i=1}(s_i) - \min_{i \in \mathcal{G}_{u,k}, p_i=1}(s_i)$$
   $$\text{excess}_{u,k} = \max\left(0, \, \text{span}_{u,k} - \left( \sum_{i \in \mathcal{G}_{u,k}} p_i - 1 \right)\right)$$
   $$C_{\text{compact}} = \sum_{u, k} w_{\text{soft}} \cdot \text{excess}_{u,k}$$

3. **Sample Environment Setup Stability ($C_{\text{env\_far}}$)**:
   Groups identical sample environments together:
   $$\text{span}_{e,k} = \max_{i \in \mathcal{E}_{e,k}, p_i=1}(s_i) - \min_{i \in \mathcal{E}_{e,k}, p_i=1}(s_i)$$
   $$\text{far}_{e,k} = 1 \iff \text{span}_{e,k} > 1$$
   $$C_{\text{env\_far}} = \sum_{e, k} w_{\text{soft}} \cdot \text{far}_{e,k}$$

4. **Setup-Change Recovery Buffer ($C_{\text{setup\_gap}}$)**:
   Penalizes scheduling different sample environments back-to-back without a gap or maintenance day:
   $$C_{\text{setup\_gap}} = \sum_{i < j, \, \text{env}_i \neq \text{env}_j} w_{\text{soft}} \cdot (\text{b2b}_{i,j} + \text{b2b}_{j,i})$$

5. **Weekend Start Penalty ($C_{\text{we\_start}}$)**:
   Penalizes starting an experiment on a weekend:
   $$C_{\text{we\_start}} = \sum_{i} w_{\text{we\_start}} \cdot p_i \cdot \mathbb{I}(s_i \in \text{Weekend})$$

6. **Weekend Adjacency Reward ($R_{\text{weekend}}$)** (Authoritative):
   Rewards scheduling related experiments over a weekend ($span \le 1$ across Saturday/Sunday).
   Applies to:
   - Pairs of experiments sharing the same **User Group**, AND
   - Pairs of experiments sharing the same **Sample Environment**.
   $$R_{\text{weekend}} = \sum_{(u,k)} w_{\text{med}} \cdot \text{we\_reward}_{u,k} + \sum_{(e,k)} w_{\text{med}} \cdot \text{we\_reward}_{e,k}$$

7. **Preferred Date Reward ($R_{\text{preferred}}$)** (Authoritative):
   Rewards starting or running an experiment within user-specified `PREFERRED` dates:
   $$R_{\text{preferred}} = \sum_{i} w_{\text{med}} \cdot p_i \cdot \mathbb{I}(s_i \in \text{PreferredDates}_i)$$

8. **Earliness Tie-Breaker ($C_{\text{earliness}}$)**:
   Pulls scheduled experiments toward earlier dates without overriding soft objectives:
   $$C_{\text{earliness}} = \sum_{i} w_{\text{earliness}} \cdot (p_i \cdot s_i)$$
   *Constraint*: Only applies when $p_i = 1$; unscheduled dummy slots contribute $0$.
   *Scaling*: `SCALE = 10` when $w_{\text{earliness}} > 0$.

---

## 4. Excel Integration & Data Provenance Specification

1. **Structured Input Format**:
   * Proposals are read from the `Experimental Stack 2026` sheet.
   * Required columns:
     * `Local Contact`: Staff name or slash-delimited candidates (e.g. `"NM"`, `"JD/NM"`, `"None"`).
     * `RB Number`: Proposal reference ID.
     * `User`: User group acronym.
     * `Unavailability`: Structured date restrictions (e.g. single days `12/12/2026`, short intervals `12-18/12/2026`, cross-month intervals `25/11/2026-04/12/2026`, or comma-separated lists).
     * `Preferred dates`: Structured date intervals (e.g. `08-10/12/2026`, `23-30/11/2026`).
     * `Days`: Integer duration $\ge 1$.
     * `Sample Environment`: Environment equipment string.
2. **Safe Export Pipeline**:
   * Schedules are written back to `Scheduling cycles` sheet.
   * Writing is atomic: written to temporary `.xlsx` and safely renamed.
   * Automatic timestamped backup (`<original>.backup_<timestamp>.xlsx`) is created before mutation.

---

## 5. Acceptance & Verification Criteria

1. **Characterisation Baseline**:
   * Summer 2026, Autumn 2026, Late 2026, Early 2027, and Unified 2026/2027 problems execute to completion and produce deterministic, assertable results.
2. **Hard Constraint Invariants**:
   * $0$ overlaps on any instrument.
   * $0$ overlaps on any individual staff member.
   * $0$ overlaps on any user group.
   * $0$ days scheduled on unavailable dates.
   * $0$ sliding windows violating $W-1$ active days per instrument.
   * $0$ weekend environment setup transitions when forbidden.
3. **Soft Objective Invariants**:
   * Friday/Saturday and Saturday/Sunday pairings both correctly earn weekend rewards for both same user group and same sample environment.
   * Unscheduled beams have zero impact on earliness terms.
   * Preferred dates award bonuses only when scheduled on preferred slots.
