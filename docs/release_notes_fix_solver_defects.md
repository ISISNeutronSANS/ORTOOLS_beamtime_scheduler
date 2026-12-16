# Release Note: fix/solver-defects

- `scheduler_engine`: Replaced non-functional desired-starts logic with support for user `PREFERRED` date ranges, allowing over-subscribed schedules to drop lower priority proposals gracefully rather than reporting false infeasibility.
- `scheduler_engine`: Fixed weekend adjacency detection to accurately reward Friday–Saturday and Saturday–Sunday pairings across both shared user groups and shared sample environments.
- `scheduler_engine`: Excluded unassigned local contacts (`"None"`) from cross-instrument staff locks, and added disjunctive supervisor staffing for compound local contacts (e.g. `"JD/NM"`).
- `scheduler_engine`: Conditioned earliness minimization on experiment presence, preventing unscheduled dummy variables from altering the objective value.
