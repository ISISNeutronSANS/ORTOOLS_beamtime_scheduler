# Feature Inventory: OR-Tools Beamtime Scheduler

## 1. Classification Scheme

Following the criteria in `REHABILITATION.md`:
* **IMPLEMENTED**: Code evidence exists in the codebase.
* **PARTIAL**: Functionality is implemented incompletely or only for special cases.
* **UNVERIFIED**: Correctness has not been established through automated tests.
* **DEFECTIVE**: A specific defect or bug is verified by concrete evidence.
* **UNCLEAR**: Intended specification or behavior cannot be established from existing code or docs.

---

## 2. Comprehensive Feature Matrix

| Feature / Capability | Classification | Location (File & Lines) | Supporting Evidence & Verification Status |
| :--- | :--- | :--- | :--- |
| **Instrument Exclusivity** | `IMPLEMENTED` | `scheduler_engine.py:126-128` | Verified by `tests/test_constraints.py:test_instrument_conflict`. Ensures $\le 1$ active beam on an instrument per slot. |
| **Local Contact Exclusivity** | `IMPLEMENTED` | `scheduler_engine.py:108-124, 129-131` | Verified by `test_local_contact_conflict`, `test_lc_none_no_cross_instrument_conflict`, and `test_compound_local_contact_disjunctive_assignment`. LC `'None'` is unconstrained; compound contacts (e.g. `'JD/NM'`) use disjunctive supervisor assignment. |
| **User Group Exclusivity** | `IMPLEMENTED` | `scheduler_engine.py:132-134` | Verified by `test_user_group_conflict`. Ensures $\le 1$ active experiment per user group at any time. |
| **Domain-Pruned Unavailability** | `IMPLEMENTED` | `scheduler_engine.py:35-49` | Verified by `test_unavailable_usergroup` & `test_multi_day_respects_unavailability`. Pre-pruning reduces CP-SAT search space. |
| **Multi-Day Interval Non-Overlap** | `IMPLEMENTED` | `scheduler_engine.py:84-88` | Verified by `test_multi_day_no_overlap_instrument` and `test_multi_day_no_overlap_local_contact`. |
| **Sliding Recovery Window** | `IMPLEMENTED` | `scheduler_engine.py:305-335` | Verified by `test_recovery_window_enforced` (8 beams across 10 days) and `test_recovery_window_allows_maintenance_day`. |
| **Weekend Setup Change Prohibition** | `IMPLEMENTED` | `scheduler_engine.py:399-456` | Verified by `test_weekend_setup_change_prohibited` and `test_weekend_setup_change_allowed_for_same_env`. |
| **Unscheduled Penalty (`miss_vars`)** | `IMPLEMENTED` | `scheduler_engine.py:77-79, 147, 230` | Verified by `test_over_subscribed_beams_dropped_gracefully`. Drops lowest priority beam and incurs `unsched_penalty`. |
| **Presence-Aware Group Compactness** | `IMPLEMENTED` | `scheduler_engine.py:234-263` | Verified by `test_user_group_instrument_stability`. Computes span excess using presence-aware adjusted variables (`adj_min`, `adj_max`). |
| **Environment Setup Stability (Far Penalty)** | `IMPLEMENTED` | `scheduler_engine.py:270-286` | Verified by `test_environment_instrument_stability_far_apart_penalised`. Penalizes environment span $> 1$. |
| **Setup-Change Recovery Buffer (`gap_between_diff_env`)** | `IMPLEMENTED` | `scheduler_engine.py:338-396` | Verified by `test_gap_between_diff_env_soft_penalty`. Penalizes consecutive touchpoints of different environments. |
| **Weekend Start Penalty** | `IMPLEMENTED` | `scheduler_engine.py:155-177` | Verified by `test_weekend_start_penalty_avoids_weekend`. Penalizes starts on Saturday or Sunday by `weekend_start_penalty`. |
| **Weekend Adjacency Reward** | `IMPLEMENTED` | `scheduler_engine.py:202-228, 287-302` | Verified by `test_same_sample_environment_over_weekend`, `test_friday_saturday_weekend_reward_awarded`, and `test_sample_environment_weekend_reward`. Correctly isolates Fri-Sat and Sat-Sun pairings across both same user group and same sample environment. |
| **Preferred / Desired Dates** | `IMPLEMENTED` | `scheduler_engine.py:180-198` | Verified by `test_preferred_dates_awarded_bonus`. Correctly models soft preferred date intervals without forcing presence. |
| **Earliness Preference (`earliness_w`)** | `IMPLEMENTED` | `scheduler_engine.py:458-470` | Verified by `test_earliness_preference_pulls_early` and `test_earliness_unscheduled_beams_zero_penalty`. Minimized only for scheduled beams ($p_i = 1$). |
| **Objective Scaling Tie-Breaker** | `IMPLEMENTED` | `scheduler_engine.py:29, 460` | Scales other soft objectives by $10\times$ when `earliness_w > 0`. |
| **Problem Instance: Summer 2026** | `IMPLEMENTED` | `problem_generator.py:9-70` | Verified by `tests/test_characterisation.py:test_summer_2026_characterisation` (13 beams scheduled, 0 invariant violations). |
| **Problem Instance: Autumn 2026** | `IMPLEMENTED` | `problem_generator.py:73-128` | Verified by `tests/test_characterisation.py:test_autumn_2026_characterisation` under both Autumn-specific trade-offs and standard weights. |
| **Problem Instance: Late 2026** | `IMPLEMENTED` | `problem_generator.py:131-182` | Verified by `tests/test_characterisation.py:test_late_2026_characterisation` (9 beams scheduled). |
| **Problem Instance: Early 2027** | `IMPLEMENTED` | `problem_generator.py:185-247` | Verified by `tests/test_characterisation.py:test_early_2027_characterisation` (12 beams scheduled). |
| **Problem Instance: Unified 2026-2027** | `IMPLEMENTED` | `problem_generator.py:250-371` | Verified by `tests/test_characterisation.py:test_unified_2026_2027_characterisation` (21 beams scheduled). |
| **Excel Export Integration** | `IMPLEMENTED` | `excel_integration.py`, `fill_schedule_excel.py` | Verified by `tests/test_excel_integration.py:test_export_schedule_creates_backup_and_populates`. Writes schedule with automated timestamped backups. |
| **Excel Ingestion / Parsing** | `IMPLEMENTED` | `excel_integration.py:load_experiment_metadata`, `parse_date_intervals` | Verified by `tests/test_excel_integration.py` (7 tests). Dynamically loads all 18 proposals, sample environments, staff, and parses single-day and date-interval constraints from dedicated `Unavailability` and `Preferred dates` columns in `Experimental Stack 2026`. |
| **Desktop GUI Application** | `IMPLEMENTED` | `gui/main_window.py`, `gui/app.py` | Verified by `tests/test_gui.py:test_main_window_headless_initialization`. Native PyQt desktop application with file dialogs, period configuration, and one-click export. |
| **Interactive Calendar Schedule View** | `IMPLEMENTED` | `gui/widgets/calendar_view.py` | Verified by `tests/test_gui.py:test_calendar_widget_headless`. Monthly grid view with color-coded sample environment badges, weekend highlights, tooltips, and month navigation. |
| **Chronological List Schedule View** | `IMPLEMENTED` | `gui/widgets/list_view.py` | Verified by `tests/test_gui.py:test_list_widget_headless`. Searchable, sortable tabular schedule view displaying all daily assignments. |
| **Asynchronous Solver Worker** | `IMPLEMENTED` | `gui/model.py:SolverWorker` | Verified by `tests/test_gui.py`. Executes CP-SAT solver on a background `QThread` without freezing the desktop window. |
| **Infeasibility Diagnostics** | `IMPLEMENTED` | `scheduler_engine.py`, `gui/main_window.py` | Gracefully reports infeasibility in GUI status bar and error dialogs without unhandled crashes. |
