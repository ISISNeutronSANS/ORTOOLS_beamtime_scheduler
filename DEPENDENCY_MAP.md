# Dependency Map: OR-Tools Beamtime Scheduler

## 1. Internal Module Dependency Graph

The internal modules form a Directed Acyclic Graph (DAG) with no circular dependencies:

```
                  +-------------------+
                  |     domain.py     |
                  +---------+---------+
                            |
             +--------------+--------------+
             |                             |
             v                             v
+------------------------+    +-------------------------+
|  problem_generator.py  |    |   scheduler_engine.py   |
+------------+-----------+    +------------+------------+
             |                             |
             +--------------+--------------+
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
+-------------------+ +-------------+ +--------------------------------------+
| run_new_cycles.py | | OR_Tool_... | |         fill_schedule_excel.py       |
+-------------------+ +-------------+ +-------------------+------------------+
                                                          |
                                                          v
                                        +------------------------------------+
                                        | ZOOM_experiments_...xlsx (Disk)   |
                                        +------------------------------------+
```

### Module Call Details

| Source File | Imported Module | Imported Symbols / Usage |
| :--- | :--- | :--- |
| `scheduler_engine.py` | `domain` | `TimeTable`, `AvailabilityType`, `Timeslot` |
| `problem_generator.py` | `domain` | `Timeslot`, `Instrument`, `Beamtime`, `Availability`, `AvailabilityType`, `TimeTable`, `create_availability_list` |
| `OR_Tool_scheduler.py` | `domain` | Re-exports all domain types for backward compatibility |
| `OR_Tool_scheduler.py` | `scheduler_engine` | `solve_with_ortools` |
| `OR_Tool_scheduler.py` | `problem_generator` | `generate_summer_2026_problem` |
| `OR_Tool_scheduler_Autumn2026_ZOOM.py` | `domain` | Re-exports all domain types |
| `OR_Tool_scheduler_Autumn2026_ZOOM.py` | `problem_generator` | `generate_autumn_2026_problem` |
| `OR_Tool_scheduler_Autumn2026_ZOOM.py` | `scheduler_engine` | `solve_with_ortools` (dynamically imported inside function) |
| `run_new_cycles.py` | `problem_generator` | `generate_late_2026_problem`, `generate_early_2027_problem`, `generate_unified_2026_2027_problem` |
| `run_new_cycles.py` | `scheduler_engine` | `solve_with_ortools` |
| `fill_schedule_excel.py` | `problem_generator` | `generate_unified_2026_2027_problem` |
| `fill_schedule_excel.py` | `scheduler_engine` | `solve_with_ortools` |
| `test_contraints_ortools.py` | `OR_Tool_scheduler` | Re-exported domain classes and `solve_with_ortools` wrapper |

---

## 2. External Dependencies

Declared in `requirements.txt`:

| Package | Specified Version | Runtime Purpose | Coupling Severity |
| :--- | :--- | :--- | :--- |
| `ortools` | `>=9.0.0` | Provides CP-SAT constraint programming solver (`cp_model.CpModel`, `cp_model.CpSolver`). | **High**: The core algorithm is intrinsically coupled to the Google OR-Tools CP-SAT API. |
| `pytest` | `>=7.0.0` | Test framework for regression and characterisation test execution. | **Low**: Standard testing tool; decoupled from production execution. |
| `openpyxl` | `>=3.0.0` | Reading/writing Excel `.xlsx` spreadsheets in `fill_schedule_excel.py`. | **Medium**: Used only in the Excel integration script. |

### Standard Library Dependencies
* `datetime` (`date`, `datetime`, `timedelta`): Fundamental domain time types.
* `dataclasses` (`dataclass`, `field`): Domain models.
* `enum` (`Enum`, `auto`): Availability enumeration.
* `typing` (`List`, `Dict`, `Set`, `Optional`, `Tuple`): Static type annotations.
* `sys`: CLI argument parsing in `run_new_cycles.py`.

---

## 3. Implicit & Environmental Dependencies

1. **Working Directory & File Path Coupling**:
   * `fill_schedule_excel.py` hardcodes relative filename `"ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx"`. Executing the script from any directory other than the project root raises `FileNotFoundError`.
2. **Spreadsheet Layout Coupling**:
   * Sheet name must strictly equal `'Scheduling cycles'`.
   * Date matching expects `datetime` or `date` in Column A.
   * Hardcoded destination columns: Column C (RB), Column D (User), Column E (SE), Column F (LC), Column G (Notes).
   * Modifying columns in the Excel template immediately corrupts output.
3. **Implicit Problem String Coupling**:
   * `scheduler_engine.py` hardcodes magic string `"Maintenance Day"` in lines 288, 318, 323, 379, 384, 440 to bypass recovery and earliness constraints. Renaming maintenance tasks or introducing other non-experimental events breaks solver logic.
   * Local contact string `"None"` is treated as a valid resource key rather than absent staff.
