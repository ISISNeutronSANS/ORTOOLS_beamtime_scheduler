# Release Note: feature/excel-date-columns-and-ingestion

- `excel_integration`: Added dedicated `Unavailability` and `Preferred dates` columns to the input spreadsheet (`Experimental Stack 2026` in `ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx`), standardizing date inputs and replacing unstructured notes.
- `excel_integration`: Implemented `parse_date_intervals` and `parse_single_date_token` to parse single days (`12/12/2026`), same-month intervals (`12-18/12/2026`), cross-month intervals (`25/11/2026-04/12/2026`), and delimited lists with robust error tolerance and backward compatibility for legacy 6-column sheets.
- `excel_integration`: Implemented `format_date_intervals` to serialize parsed date intervals back into clean human-readable strings.
- `gui`: Updated `SchedulerGUIModel.load_proposals_from_excel` to map parsed `unavailable_intervals` and `preferred_intervals` directly to `ProposalItem.unavailable_dates` and `preferred_dates`, automatically enforcing them as CP-SAT solver constraints in `build_timetable()`.
- `gui`: Updated `SchedulerMainWindow` proposals table to display separate `Unavailability` and `Preferred Dates` columns.
- `tests`: Added 5 unit tests in `tests/test_excel_integration.py` covering token parsing, interval lists, string formatting, Excel column extraction, and legacy sheet backward compatibility.
