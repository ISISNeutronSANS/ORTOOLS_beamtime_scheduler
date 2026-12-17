# Release Note: refactor/performance-and-domain

- `scheduler_engine`: Deduplicated quadratic transition constraint linearizations, unifying back-to-back gap penalties and weekend setup prohibitions into a single pass and reducing model construction overhead.
- `scheduler_engine`: Scoped recovery window constraints per instrument independently, preventing activity on one instrument from suppressing scheduling on another.
- `domain`: Introduced `ScheduleResult` providing type-safe properties (`is_feasible`, `status`, `objective`) while preserving full dictionary indexing compatibility.
- `excel_integration`: Implemented dynamic proposal and metadata extraction from the `Experimental Stack 2026` sheet, eliminating hardcoded proposal dictionaries.
- `fill_schedule_excel`: Integrated automatic timestamped backups and dynamic metadata loading into the Excel schedule export pipeline.
- `CI`: Added GitHub Actions multi-platform workflow (`.github/workflows/ci.yml`) and `pyproject.toml` configuration.
