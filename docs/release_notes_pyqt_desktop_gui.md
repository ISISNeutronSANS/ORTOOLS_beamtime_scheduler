# Release Note: feature/pyqt-desktop-gui

- `gui`: Added a native Python desktop application (`PyQt`) allowing beamline scientists to interactively load proposal stacks, configure cycle periods, tune solver weights, and generate schedules.
- `gui.widgets.calendar_view`: Implemented an interactive calendar grid view displaying scheduled beamtimes as color-coded badges by sample environment with staff tags, weekend highlighting, tooltips, and month navigation.
- `gui.widgets.list_view`: Implemented a sortable and searchable chronological table view displaying all scheduled beamtime assignments.
- `gui.model`: Implemented asynchronous solving on a background `QThread` to ensure desktop UI responsiveness during optimization.
- `gui.main_window`: Integrated one-click Excel schedule export with automated backups.
