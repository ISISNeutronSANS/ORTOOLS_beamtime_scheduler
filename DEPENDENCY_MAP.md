# Dependency Map: OR-Tools Beamtime Scheduler

## 1. Internal Module Dependency Graph

The internal modules form a clean Directed Acyclic Graph (DAG) with no circular dependencies:

```
                                  +-------------------+
                                  |     domain.py     |
                                  +---------+---------+
                                            |
                       +--------------------+--------------------+
                       |                    |                    |
                       v                    v                    v
            +--------------------+ +-----------------+ +--------------------+
            | problem_generator  | |scheduler_engine | | excel_integration  |
            +----------+---------+ +--------+--------+ +---------+----------+
                       |                    |                    |
                       +----------+---------+                    |
                                  |                              |
            +---------------------+---------------------+        |
            |                     |                     |        |
            v                     v                     v        v
+-----------------------+ +---------------+ +------------------------+
|   run_new_cycles.py   | | OR_Tool_...   | | fill_schedule_excel.py |
+-----------------------+ +---------------+ +------------------------+
                                  |
                                  | (Imported by GUI Model)
                                  v
                       +--------------------+
                       |    gui/model.py    |
                       +---------+----------+
                                 |
                                 v
                       +--------------------+
                       | gui/main_window.py | <----+ gui/widgets/ (Calendar & List)
                       +---------+----------+
                                 |
                                 v
                       +--------------------+
                       |     gui/app.py     |
                       +--------------------+
```

### Module Call Details

| Source File | Imported Module | Imported Symbols / Usage |
| :--- | :--- | :--- |
| `scheduler_engine.py` | `domain` | `TimeTable`, `AvailabilityType`, `Timeslot`, `ScheduleResult` |
| `problem_generator.py` | `domain` | `Timeslot`, `Instrument`, `Beamtime`, `Availability`, `AvailabilityType`, `TimeTable`, `create_availability_list` |
| `excel_integration.py` | `domain` | `TimeTable` |
| `fill_schedule_excel.py` | `excel_integration` | `export_schedule_to_excel` |
| `fill_schedule_excel.py` | `problem_generator` | `generate_unified_2026_2027_problem` |
| `fill_schedule_excel.py` | `scheduler_engine` | `solve_with_ortools` |
| `gui/model.py` | `domain` | `Timeslot`, `Instrument`, `Beamtime`, `Availability`, `AvailabilityType`, `TimeTable`, `ScheduleResult` |
| `gui/model.py` | `scheduler_engine` | `solve_with_ortools` |
| `gui/model.py` | `excel_integration` | `load_experiment_metadata`, `export_schedule_to_excel` |
| `gui/widgets/calendar_view.py` | `domain` | `TimeTable`, `ScheduleResult` |
| `gui/widgets/list_view.py` | `domain` | `TimeTable`, `ScheduleResult` |
| `gui/main_window.py` | `gui.model` | `SchedulerGUIModel`, `ProposalItem` |
| `gui/main_window.py` | `gui.widgets.calendar_view` | `CalendarScheduleWidget` |
| `gui/main_window.py` | `gui.widgets.list_view` | `ListScheduleWidget` |
| `gui/app.py` | `gui.main_window` | `SchedulerMainWindow` |
| `run_new_cycles.py` | `problem_generator` | `generate_late_2026_problem`, `generate_early_2027_problem`, `generate_unified_2026_2027_problem` |
| `run_new_cycles.py` | `scheduler_engine` | `solve_with_ortools` |

---

## 2. External Dependencies

Declared in `requirements.txt` and `pyproject.toml`:

| Package | Specified Version | Runtime Purpose | Coupling Severity |
| :--- | :--- | :--- | :--- |
| `ortools` | `>=9.0.0` | Provides CP-SAT constraint programming solver (`cp_model.CpModel`, `cp_model.CpSolver`). | **High**: The core algorithm is intrinsically coupled to the Google OR-Tools CP-SAT API. |
| `openpyxl` | `>=3.0.0` | Reading proposal stacks and writing solved cycles into Excel `.xlsx` spreadsheets in `excel_integration.py`. | **Medium**: Used in the Excel ingestion and export pipelines. |
| `PyQt5` | `>=5.15.0` | Provides native desktop application GUI framework (`QtWidgets`, `QtCore`, `QtGui`). Compatible with PyQt6 and PySide6. | **Medium**: Used strictly for the desktop presentation layer in `gui/`. |
| `pytest` | `>=7.0.0` | Test framework for unit, characterisation, and headless GUI test execution. | **Low**: Testing tool; decoupled from production execution. |

### Standard Library Dependencies
* `datetime` (`date`, `datetime`, `timedelta`): Fundamental domain time types.
* `dataclasses` (`dataclass`, `field`): Domain models.
* `enum` (`Enum`, `auto`): Availability enumeration.
* `typing` (`List`, `Dict`, `Set`, `Optional`, `Tuple`, `Any`): Static type annotations.
* `os`, `shutil`: Path handling, file existence verification, atomic backups.
* `calendar`: Standard month calculations for `CalendarScheduleWidget`.
* `sys`: CLI argument parsing and `QApplication` lifecycle management.
