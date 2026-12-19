# Execution & Testing Guide

This document describes how to launch the graphical desktop interface, execute command-line scheduling pipelines, and run the automated test suites verifying mathematical constraints, characterisation baselines, Excel I/O, and GUI components.

---

## 1. Prerequisites & Environment Setup

The scheduler is written in Python and requires Google OR-Tools, OpenPyXL, and PyQt.

### Installation
Install the project dependencies via pip:
```bash
pip install -r requirements.txt
```
Or install in development mode with dev dependencies:
```bash
pip install -e ".[dev]"
```

---

## 2. Launching the Desktop Application (PyQt GUI)

The scheduler features a native desktop application with an interactive calendar view, chronological schedule list, proposal stack preview, and parameter tuning controls:

```bash
# Launch via module runner
python -m gui.app

# OR launch script directly
python gui/app.py
```

### GUI Features
1. **Source Selection**: Load proposals directly from Excel (`ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx`).
2. **Cycle Period Configuration**: Select cycle start and end dates with interactive calendar pickers.
3. **Maintenance Day Management**: Add or remove facility maintenance blackout days.
4. **Interactive Calendar View**: View scheduled experiments on a monthly calendar grid color-coded by sample environment.
5. **Searchable List View**: Filter daily assignments by proposal code, environment, or staff contact.
6. **One-Click Export**: Save schedules directly back into the workbook with automatic timestamped backups.

---

## 3. Command-Line Execution

### A. Run Benchmarks & Historical Cycles (`run_new_cycles.py`)
```bash
# Globally optimized unified schedule (Late 2026 + Early 2027)
python run_new_cycles.py unified

# Static estimate for Late 2026 cycle only
python run_new_cycles.py late

# Static estimate for Early 2027 cycle only
python run_new_cycles.py early

# Run all sequentially
python run_new_cycles.py all
```

### B. Direct Excel Schedule Population (`fill_schedule_excel.py`)
Solves the unified 2026–2027 problem and populates the `Scheduling cycles` sheet with automated backup generation:
```bash
python fill_schedule_excel.py
```

### C. Legacy Cycle Wrappers
```bash
python OR_Tool_scheduler.py                     # Summer 2026
python OR_Tool_scheduler_Autumn2026_ZOOM.py      # Autumn 2026
```

---

## 4. Running the Automated Test Suite

The test suite contains **48 automated tests** organized across focused suites under `tests/`.

### A. Run Fast Test Suite (Recommended for Iteration)
Runs all unit, acceptance, GUI, and Excel tests (excluding slow multi-month global optimizations):
```bash
python -m pytest -m "not slow"
```
*(Executes 47 tests in under 3 seconds).*

### B. Run Full Test Suite (Including All Cycle Benchmarks)
```bash
python -m pytest
```

---

## 5. Test Suite Structure & Inventory

### 1. Constraint & Acceptance Suite (`tests/test_constraints.py` — 26 Tests)
Validates individual mathematical constraints and objectives in isolated micro-problems:
* **Resource Exclusivity**: Instrument exclusivity, local contact exclusivity, and user group exclusivity.
* **Unavailability & Intervals**: Domain pruning and multi-day interval non-overlap.
* **Advanced Constraints**:
  * `test_recovery_window_enforced`: Proves sliding window enforces $\le W-1$ active days.
  * `test_recovery_window_multi_instrument_independent`: Proves recovery is scoped per instrument independently.
  * `test_recovery_window_allows_maintenance_day`: Proves maintenance days satisfy recovery requirements without leaving dead time.
  * `test_weekend_setup_change_prohibited`: Proves back-to-back transitions between different environments cannot occur on Saturday or Sunday.
  * `test_weekend_setup_change_allowed_for_same_env`: Proves same-environment transitions are permitted over weekends.
* **Disjunctive Staffing & Bug Fixes**:
  * `test_lc_none_no_cross_instrument_conflict`: Proves experiments with LC `"None"` do not conflict across instruments.
  * `test_compound_local_contact_disjunctive_assignment`: Proves compound local contacts (e.g. `"JD/NM"`) assign whichever scientist is free without double-booking.
  * `test_over_subscribed_beams_dropped_gracefully`: Proves over-subscribed schedules drop proposals and incur `unsched_penalty` instead of failing with `INFEASIBLE`.
  * `test_friday_saturday_weekend_reward_awarded`: Proves Friday–Saturday spans receive weekend rewards.
  * `test_sample_environment_weekend_reward`: Proves shared sample environments trigger weekend rewards even across different user groups.
  * `test_preferred_dates_awarded_bonus`: Proves `AvailabilityType.PREFERRED` date ranges grant bonus rewards.
  * `test_earliness_unscheduled_beams_zero_penalty`: Proves dummy variables of unscheduled beams do not distort earliness.

### 2. Characterisation Benchmark Suite (`tests/test_characterisation.py` — 5 Tests)
Asserts physical invariants (0 instrument overlaps, 0 user overlaps, 0 interval ruptures, 0 unavailability breaches) across complete facility cycles:
* `test_summer_2026_characterisation`: 13 proposals scheduled.
* `test_autumn_2026_characterisation`: Verified under both Autumn trade-off weights and standard penalties.
* `test_late_2026_characterisation`: 9 proposals scheduled.
* `test_early_2027_characterisation`: 12 proposals scheduled.
* `test_unified_2026_2027_characterisation`: 21 proposals scheduled in global unified horizon.

### 3. Excel Integration Suite (`tests/test_excel_integration.py` — 7 Tests)
* `test_load_experiment_metadata`: Verifies dynamic extraction of all 18 proposals, disambiguation (`WS_Linkam` vs `WS_Rheometer`), and maintenance tags.
* `test_export_schedule_creates_backup_and_populates`: Verifies safe export and automated backup file generation.
* `test_parse_single_date_token`: Validates parsing of individual date strings (single days, same-month intervals, cross-month intervals, ISO ranges, inverted bounds).
* `test_parse_date_intervals`: Validates parsing of comma/semicolon/newline-delimited lists, direct date objects, and empty/None values.
* `test_format_date_intervals`: Validates serialization of date interval tuples back to standard human-readable strings.
* `test_load_experiment_metadata_date_columns`: Asserts that `load_experiment_metadata` accurately populates `unavailable_intervals` and `preferred_intervals` from the updated workbook.
* `test_legacy_format_backward_compatibility`: Verifies backward compatibility when loading legacy 6-column spreadsheets without separate date columns.

### 4. Headless GUI Suite (`tests/test_gui.py` — 5 Tests)
* `test_gui_model_load_proposals`: Verifies model proposal ingestion.
* `test_gui_model_build_timetable`: Verifies cycle range and maintenance timetable generation.
* `test_calendar_widget_headless`: Verifies offscreen calendar grid rendering, color badges, and month navigation.
* `test_list_widget_headless`: Verifies table row population and real-time text search filtering.
* `test_main_window_headless_initialization`: Verifies main desktop window startup and widget bindings.

### 5. Legacy Compatibility Suite (`test_contraints_ortools.py` — 10 Tests)
* Preserved for backwards compatibility with earlier build scripts.
