# OR-Tools Beamtime Scheduler

An operations research optimization tool designed to plan scientific user experiment cycles on beamline instruments (developed for the ZOOM instrument at the ISIS Neutron and Muon Source). It models beamtime scheduling as a Constraint Satisfaction and Optimization Problem (COP) using Google OR-Tools CP-SAT.

The system guarantees hard operational constraints (instrument availability, staff coverage, user black-out dates, recovery days) while optimizing soft preferences (experiment compactness, sample environment stability, weekend clustering, and scheduling earliness).

---

## 🚀 Quickstart

### 1. Installation
Install the package dependencies using Python 3.10+:
```bash
pip install -r requirements.txt
```
Or install in development mode with testing tools:
```bash
pip install -e ".[dev]"
```

### 2. Launch the Desktop Application (PyQt GUI)
Launch the graphical user interface:
```bash
python -m gui.app
# OR
python gui/app.py
```
* **Visual Calendar View**: Monthly calendar grid rendering scheduled experiments as color-coded badges by sample environment with staff tags and weekend highlighting.
* **Searchable Schedule Table**: Chronological list view filterable by proposal code, environment, or staff.
* **Interactive Period & Parameter Controls**: Configure cycle dates, manage maintenance days, and tune solver weights.
* **One-Click Excel Export**: Exports the schedule to Excel with automatic timestamped backup creation.

### 3. Command-Line Execution
Run benchmark cycles or automated Excel population directly from the terminal:
```bash
# Solve globally optimized unified schedule (Late 2026 + Early 2027)
python run_new_cycles.py unified

# Solve and populate schedule into Excel workbook
python fill_schedule_excel.py

# Legacy benchmark wrappers
python OR_Tool_scheduler.py
python OR_Tool_scheduler_Autumn2026_ZOOM.py
```

---

## 💡 Key Features & Constraints

* **Hard Physical & Resource Guarantees**:
  * **Instrument Exclusivity**: Strict non-overlap on physical beamlines.
  * **Disjunctive Staff Coverage**: Supports single contacts (`"JD"`) and flexible compound contacts (`"JD/NM"` where either scientist can supervise without double-booking). Experiments with LC `"None"` run unconstrained.
  * **User Non-Overlap**: Guarantees a research team cannot be booked simultaneously on multiple instruments.
  * **Per-Instrument Sliding Recovery Windows**: Requires at least 1 free recovery day every $W$ days per instrument (maintenance days satisfy recovery requirements).
  * **Weekend Setup-Change Prohibition**: Prohibits back-to-back transitions between different sample environments on Saturday and Sunday.
* **Multi-Objective Optimization**:
  * **Group Compactness**: Clusters multiple beamtimes for the same user group into contiguous days.
  * **Setup Stability**: Groups identical sample environments to minimize equipment changeovers.
  * **Weekend Adjacency Rewards**: Rewards scheduling related experiments over weekends for both shared user groups and shared sample environments.
  * **Preferred Dates**: Awards bonus rewards when proposals are scheduled within user-preferred date intervals.
  * **Earliness Tie-Breaker**: Secondary objective pulling scheduled experiments toward earlier dates without disrupting primary clustering.

---

## 🧪 Testing & Verification

The project includes an automated test suite with **53 tests** verifying constraint formulations, cycle characterisations, Excel I/O, date-interval parsing, and headless GUI widgets:

```bash
# Run fast test suite (52 tests in <3s)
python -m pytest -m "not slow"

# Run full test suite including global multi-month benchmark
python -m pytest
```

---

## 📚 Technical Documentation Index

* [`SPECIFICATION.md`](./SPECIFICATION.md): Authoritative independent functional and scientific specification.
* [`ARCHITECTURE.md`](./ARCHITECTURE.md): Comprehensive system architecture, layers, data flows, and component interfaces.
* [`FEATURE_INVENTORY.md`](./FEATURE_INVENTORY.md): Catalog of all implemented features with verification citations.
* [`SCIENTIFIC_MODELS.md`](./SCIENTIFIC_MODELS.md): Mathematical formulations, variable definitions, and CP-SAT models.
* [`DEPENDENCY_MAP.md`](./DEPENDENCY_MAP.md): Module DAG, external packages, and environmental couplings.
* [`TECHNICAL_DEBT.md`](./TECHNICAL_DEBT.md): Audit catalog and record of resolved deficiencies.
* [`REHABILITATION_ROADMAP.md`](./REHABILITATION_ROADMAP.md): Phased rehabilitation tasks and acceptance criteria.
* [`doc/architecture.md`](./doc/architecture.md): Architectural guide and domain model references.
* [`doc/constraints.md`](./doc/constraints.md): Detailed mathematical reference for all constraints and weights.
* [`doc/testing.md`](./doc/testing.md): Execution guide and test inventory.
