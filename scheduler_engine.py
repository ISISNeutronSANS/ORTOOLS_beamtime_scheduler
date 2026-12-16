from datetime import date, timedelta
from typing import List, Dict, Set, Optional, Tuple
from ortools.sat.python import cp_model
from domain import TimeTable, AvailabilityType, Timeslot

def solve_with_ortools(
    tt: TimeTable,
    return_solution: bool = False,
    unsched_penalty: int = 1000,
    weekend_start_penalty: int = 0,
    med_w: int = 10,
    soft_w: int = 1,
    recovery_window: int = 0,
    earliness_w: int = 0,
    gap_between_diff_env: bool = False,
    no_weekend_setup_change: bool = False
):
    model = cp_model.CpModel()

    timeslots = tt.timeslot_list
    beamtimes = tt.beamtime_list
    availabilities = tt.availability_list

    n_slots = len(timeslots)
    n_beam = len(beamtimes)

    # Scale factor for objective terms to allow earliness to act as a secondary preference (tie-breaker)
    SCALE = 10 if earliness_w > 0 else 1

    # Map date -> slot index
    date_to_slot: Dict[date, int] = {ts.day: ts.id for ts in timeslots}

    # Expand availability ranges into per-day sets
    unavailable: Set[Tuple[str, int]] = set()
    preferred: Set[Tuple[str, int]] = set()
    for av in availabilities:
        d = av.start_date
        while d <= av.end_date:
            if d in date_to_slot:
                s = date_to_slot[d]
                if av.availability_type == AvailabilityType.UNAVAILABLE:
                    unavailable.add((av.user_group, s))
                elif av.availability_type == AvailabilityType.PREFERRED:
                    preferred.add((av.user_group, s))
            d += timedelta(days=1)

    # Precompute saturday, sunday, and friday slots
    saturday_slots = {ts.id for ts in timeslots if ts.day_of_week == "Saturday"}
    sunday_slots = {ts.id for ts in timeslots if ts.day_of_week == "Sunday"}
    friday_slots = {ts.id for ts in timeslots if ts.day_of_week == "Friday"}

    # Per-beam allowed start slots (domain reduction).
    allowed_slots_per_beam: List[List[int]] = []
    for bt in beamtimes:
        dur = max(1, bt.duration_days)
        allowed: List[int] = []
        for s in range(0, n_slots - dur + 1):
            if any((bt.user_group, t) in unavailable for t in range(s, s + dur)):
                continue
            allowed.append(s)
        allowed_slots_per_beam.append(allowed)  # may be empty

    # Start vars, presence booleans, miss penalty booleans
    start_vars: List[cp_model.IntVar] = []
    present_vars: List[cp_model.BoolVar] = []
    miss_vars: List[cp_model.BoolVar] = []
    end_vars: List[Optional[cp_model.IntVar]] = [None] * n_beam
    intervals: List[Optional[cp_model.IntervalVar]] = [None] * n_beam

    for i, bt in enumerate(beamtimes):
        allowed = allowed_slots_per_beam[i]
        present = model.NewBoolVar(f"present_bt_{bt.id}")
        present_vars.append(present)
        miss = model.NewBoolVar(f"miss_bt_{bt.id}")
        # miss == 1 - present
        model.Add(present + miss == 1)
        miss_vars.append(miss)

        # create start var (domain pruned if allowed non-empty, otherwise fallback domain)
        if allowed:
            start = model.NewIntVarFromDomain(cp_model.Domain.FromValues(allowed), f"start_bt_{bt.id}")
            # create end and optional interval tied to presence
            dur = max(1, bt.duration_days)
            end = model.NewIntVar(0, n_slots, f"end_bt_{bt.id}")
            model.Add(end == start + dur)
            interval = model.NewOptionalIntervalVar(start, dur, end, present, f"intv_bt_{bt.id}")
            start_vars.append(start)
            end_vars[i] = end
            intervals[i] = interval
        else:
            # No allowed starts: create dummy start var (unused) and force absent
            start = model.NewIntVar(0, n_slots - 1, f"start_bt_{bt.id}_dummy")
            model.Add(present == 0)
            start_vars.append(start)
            end_vars[i] = None
            intervals[i] = None
            print(f"  Warning: Beamtime {bt.id} ({bt.user_group}) has NO available slots - will be unscheduled")

    # NoOverlap per resource key (instrument, local_contact, user_group)
    inst_to_intervals: Dict[int, List[cp_model.IntervalVar]] = {}
    lc_to_intervals: Dict[str, List[cp_model.IntervalVar]] = {}
    ug_to_intervals: Dict[str, List[cp_model.IntervalVar]] = {}
    for i, bt in enumerate(beamtimes):
        iv = intervals[i]
        if iv is not None:
            inst_to_intervals.setdefault(bt.instrument.id, []).append(iv)
            ug_to_intervals.setdefault(bt.user_group, []).append(iv)
            
            # Local contact coverage: ignore 'None', empty, or unassigned staff
            raw_lc = str(bt.local_contact).strip() if bt.local_contact is not None else ""
            if raw_lc and raw_lc.lower() not in ("none", ""):
                # Support compound contacts (e.g. 'JD/NM' means either scientist can supervise)
                candidates = [c.strip() for c in raw_lc.split("/") if c.strip() and c.strip().lower() != "none"]
                if len(candidates) == 1:
                    lc_to_intervals.setdefault(candidates[0], []).append(iv)
                elif len(candidates) > 1:
                    dur = max(1, bt.duration_days)
                    assigned_vars = []
                    for cand in candidates:
                        assigned_bool = model.NewBoolVar(f"lc_assign_{cand}_bt_{bt.id}")
                        iv_cand = model.NewOptionalIntervalVar(start_vars[i], dur, end_vars[i], assigned_bool, f"intv_{cand}_bt_{bt.id}")
                        lc_to_intervals.setdefault(cand, []).append(iv_cand)
                        assigned_vars.append(assigned_bool)
                    # Either scientist supervises if present; none if absent
                    model.Add(sum(assigned_vars) == present_vars[i])

    for ints in inst_to_intervals.values():
        if len(ints) > 1:
            model.AddNoOverlap(ints)
    for ints in lc_to_intervals.values():
        if len(ints) > 1:
            model.AddNoOverlap(ints)
    for ints in ug_to_intervals.values():
        if len(ints) > 1:
            model.AddNoOverlap(ints)

    # ---------- Soft objectives ----------
    obj_terms = []

    # desired and saturday booleans (per beam). Use AddAllowedAssignments to map start -> membership.
    desired_bool: List[Optional[cp_model.BoolVar]] = [None] * n_beam
    sat_bool: List[Optional[cp_model.BoolVar]] = [None] * n_beam

    for i, bt in enumerate(beamtimes):
        allowed = allowed_slots_per_beam[i]
        if not allowed:
            # nothing to do: beam cannot be scheduled (present==0 enforced earlier)
            # ensure miss gets penalized
            obj_terms.append(unsched_penalty * miss_vars[i])
            continue

        dur = max(1, bt.duration_days)
        # desired membership: start slots where any scheduled day overlaps a preferred date
        desired_starts = [s for s in allowed if any((bt.user_group, t) in preferred for t in range(s, s + dur))]

        # weekend start detection (if penalty is active)
        if weekend_start_penalty > 0:
            starts_on_saturday = [s for s in allowed if s in saturday_slots]
            starts_on_sunday = [s for s in allowed if s in sunday_slots]
            
            if starts_on_saturday:
                starts_sat_bool = model.NewBoolVar(f"starts_on_sat_bt_{bt.id}")
                pairs: List[List[int]] = []
                for s in allowed:
                    pairs.append([s, 1 if s in starts_on_saturday else 0])
                model.AddAllowedAssignments([start_vars[i], starts_sat_bool], pairs)
                model.Add(starts_sat_bool <= present_vars[i])
                obj_terms.append(weekend_start_penalty * starts_sat_bool)
            
            if starts_on_sunday:
                starts_sun_bool = model.NewBoolVar(f"starts_on_sun_bt_{bt.id}")
                pairs: List[List[int]] = []
                for s in allowed:
                    pairs.append([s, 1 if s in starts_on_sunday else 0])
                model.AddAllowedAssignments([start_vars[i], starts_sun_bool], pairs)
                model.Add(starts_sun_bool <= present_vars[i])
                obj_terms.append(weekend_start_penalty * starts_sun_bool)

        # desired boolean (rewards starting on preferred dates when beam is present)
        if desired_starts:
            start_is_desired = model.NewBoolVar(f"start_is_desired_bt_{bt.id}")
            pairs: List[List[int]] = []
            for s in allowed:
                pairs.append([s, 1 if s in desired_starts else 0])
            model.AddAllowedAssignments([start_vars[i], start_is_desired], pairs)
            d_i = model.NewBoolVar(f"desired_bt_{bt.id}")
            model.Add(d_i <= start_is_desired)
            model.Add(d_i <= present_vars[i])
            model.Add(d_i >= start_is_desired + present_vars[i] - 1)
            desired_bool[i] = d_i
            obj_terms.append(-med_w * d_i)

        # weekend active detection: beam covers Saturday
        # An adjacent pair (span <= 1) where at least one beam covers Saturday
        # strictly isolates Friday-Saturday and Saturday-Sunday pairings.
        sat_starts = [s for s in allowed if any(t in saturday_slots for t in range(s, s + dur))]
        if sat_starts:
            start_covers_sat = model.NewBoolVar(f"start_covers_sat_bt_{bt.id}")
            pairs = []
            for s in allowed:
                pairs.append([s, 1 if s in sat_starts else 0])
            model.AddAllowedAssignments([start_vars[i], start_covers_sat], pairs)
            sat_i = model.NewBoolVar(f"sat_active_bt_{bt.id}")
            model.Add(sat_i <= start_covers_sat)
            model.Add(sat_i <= present_vars[i])
            model.Add(sat_i >= start_covers_sat + present_vars[i] - 1)
            sat_bool[i] = sat_i

        # penalize if not scheduled
        obj_terms.append(unsched_penalty * miss_vars[i])

    # ---------- Group-based linearizations with presence-awareness ----------
    # Build adjusted start variables so absent beams don't affect min/max
    adj_min_vars: List[cp_model.IntVar] = []
    adj_max_vars: List[cp_model.IntVar] = []
    for i in range(n_beam):
        # adj_min: if present -> start, else -> n_slots (large)
        adj_min = model.NewIntVar(0, n_slots, f"adj_min_bt_{i}")
        model.Add(adj_min == start_vars[i]).OnlyEnforceIf(present_vars[i])
        model.Add(adj_min == n_slots).OnlyEnforceIf(present_vars[i].Not())
        adj_min_vars.append(adj_min)
        # adj_max: if present -> start, else -> -n_slots (small)
        adj_max = model.NewIntVar(-n_slots, n_slots, f"adj_max_bt_{i}")
        model.Add(adj_max == start_vars[i]).OnlyEnforceIf(present_vars[i])
        model.Add(adj_max == -n_slots).OnlyEnforceIf(present_vars[i].Not())
        adj_max_vars.append(adj_max)

    # 1) user_group + instrument compactness (use present count)
    ug_inst_to_indices: Dict[Tuple[str, int], List[int]] = {}
    for i, bt in enumerate(beamtimes):
        ug_inst_to_indices.setdefault((bt.user_group, bt.instrument.id), []).append(i)

    for key, idxs in ug_inst_to_indices.items():
        if len(idxs) < 2:
            continue
        min_var = model.NewIntVar(0, n_slots, f"min_uginst_{key[0].replace(' ','_')}_{key[1]}")
        max_var = model.NewIntVar(-n_slots, n_slots, f"max_uginst_{key[0].replace(' ','_')}_{key[1]}")
        model.AddMinEquality(min_var, [adj_min_vars[i] for i in idxs])
        model.AddMaxEquality(max_var, [adj_max_vars[i] for i in idxs])
        span = model.NewIntVar(-n_slots, n_slots, f"span_uginst_{key[0].replace(' ','_')}_{key[1]}")
        model.Add(span == max_var - min_var)
        # present count
        pc = model.NewIntVar(0, len(idxs), f"pc_uginst_{key[0].replace(' ','_')}_{key[1]}")
        model.Add(pc == sum(present_vars[i] for i in idxs))
        # compact_excess >= span - (pc - 1)
        compact_excess = model.NewIntVar(0, n_slots, f"compact_excess_{key[0].replace(' ','_')}_{key[1]}")
        model.Add(compact_excess >= span - (pc - 1))
        model.Add(compact_excess >= 0)
        # penalize compact_excess but scaled by presence implicitly (pc)
        obj_terms.append(soft_w * compact_excess)

        # weekend reward: if any present beam has sat_bool and span <=1
        sat_vars = [sat_bool[i] for i in idxs if sat_bool[i] is not None]
        if sat_vars:
            short_span = model.NewBoolVar(f"short_span_uginst_{key[0].replace(' ','_')}_{key[1]}")
            model.Add(span <= 1).OnlyEnforceIf(short_span)
            model.Add(span > 1).OnlyEnforceIf(short_span.Not())
            sat_present = model.NewBoolVar(f"sat_present_uginst_{key[0].replace(' ','_')}_{key[1]}")
            model.Add(sum(sat_vars) >= sat_present)
            model.Add(sum(sat_vars) <= len(sat_vars) * sat_present)
            weekend_reward = model.NewBoolVar(f"weekend_reward_uginst_{key[0].replace(' ','_')}_{key[1]}")
            model.Add(weekend_reward <= short_span)
            model.Add(weekend_reward <= sat_present)
            model.Add(weekend_reward >= short_span + sat_present - 1)
            obj_terms.append(-med_w * weekend_reward)

    # 2) environment + instrument far penalty (span)
    env_inst_to_indices: Dict[Tuple[str, int], List[int]] = {}
    for i, bt in enumerate(beamtimes):
        env_inst_to_indices.setdefault((bt.environment, bt.instrument.id), []).append(i)

    SPAN_THRESHOLD = 1
    for key, idxs in env_inst_to_indices.items():
        if len(idxs) < 2:
            continue
        min_var = model.NewIntVar(0, n_slots, f"min_envinst_{key[0].replace(' ','_')}_{key[1]}")
        max_var = model.NewIntVar(-n_slots, n_slots, f"max_envinst_{key[0].replace(' ','_')}_{key[1]}")
        model.AddMinEquality(min_var, [adj_min_vars[i] for i in idxs])
        model.AddMaxEquality(max_var, [adj_max_vars[i] for i in idxs])
        span = model.NewIntVar(-n_slots, n_slots, f"span_envinst_{key[0].replace(' ','_')}_{key[1]}")
        model.Add(span == max_var - min_var)
        far = model.NewBoolVar(f"far_envinst_{key[0].replace(' ','_')}_{key[1]}")
        model.Add(span >= SPAN_THRESHOLD + 1).OnlyEnforceIf(far)
        model.Add(span <= SPAN_THRESHOLD).OnlyEnforceIf(far.Not())
        obj_terms.append(soft_w * far)

        # weekend reward for same sample environment on same instrument
        env_sat_vars = [sat_bool[i] for i in idxs if sat_bool[i] is not None]
        if env_sat_vars:
            env_short_span = model.NewBoolVar(f"short_span_envinst_{key[0].replace(' ','_')}_{key[1]}")
            model.Add(span <= 1).OnlyEnforceIf(env_short_span)
            model.Add(span > 1).OnlyEnforceIf(env_short_span.Not())
            env_sat_present = model.NewBoolVar(f"sat_present_envinst_{key[0].replace(' ','_')}_{key[1]}")
            model.Add(sum(env_sat_vars) >= env_sat_present)
            model.Add(sum(env_sat_vars) <= len(env_sat_vars) * env_sat_present)
            env_weekend_reward = model.NewBoolVar(f"weekend_reward_envinst_{key[0].replace(' ','_')}_{key[1]}")
            model.Add(env_weekend_reward <= env_short_span)
            model.Add(env_weekend_reward <= env_sat_present)
            model.Add(env_weekend_reward >= env_short_span + env_sat_present - 1)
            obj_terms.append(-med_w * env_weekend_reward)

    # ---------- Recovery Window Constraint (at least one free day every W days) ----------
    if recovery_window > 0:
        day_is_active_vars = []
        for t in range(n_slots):
            active_vars = []
            for i, bt in enumerate(beamtimes):
                if bt.user_group == "Maintenance Day":
                    continue
                
                allowed = allowed_slots_per_beam[i]
                dur = max(1, bt.duration_days)
                possible_starts = [s for s in allowed if s <= t and s >= t - dur + 1]
                if possible_starts:
                    start_in_range = model.NewBoolVar(f"start_in_range_{bt.id}_{t}")
                    model.AddAllowedAssignments([start_vars[i], start_in_range], [[s, 1 if s in possible_starts else 0] for s in allowed])
                    
                    active_var = model.NewBoolVar(f"active_{bt.id}_on_day_{t}")
                    model.Add(active_var <= start_in_range)
                    model.Add(active_var <= present_vars[i])
                    model.Add(active_var >= start_in_range + present_vars[i] - 1)
                    active_vars.append(active_var)
            
            day_is_active = model.NewBoolVar(f"day_is_active_{t}")
            if active_vars:
                model.AddMaxEquality(day_is_active, active_vars)
            else:
                model.Add(day_is_active == 0)
            day_is_active_vars.append(day_is_active)
            
        for t in range(n_slots - recovery_window + 1):
            model.Add(sum(day_is_active_vars[t + k] for k in range(recovery_window)) <= recovery_window - 1)

    # ---------- Back-to-Back Different Environments Penalty ----------
    if gap_between_diff_env:
        for i, bt_i in enumerate(beamtimes):
            if bt_i.user_group == "Maintenance Day":
                continue
            for j in range(i + 1, n_beam):
                bt_j = beamtimes[j]
                if bt_j.user_group == "Maintenance Day":
                    continue
                if bt_i.instrument.id != bt_j.instrument.id:
                    continue
                if bt_i.environment == bt_j.environment:
                    continue # Same environment, no penalty!
                
                # Penalize if end_i == start_j
                diff = model.NewIntVar(-n_slots, n_slots, f"diff_{bt_i.id}_{bt_j.id}")
                model.Add(diff == start_vars[j] - (start_vars[i] + max(1, bt_i.duration_days)))
                
                is_zero = model.NewBoolVar(f"is_zero_{bt_i.id}_{bt_j.id}")
                model.Add(diff == 0).OnlyEnforceIf(is_zero)
                
                diff_neg = model.NewBoolVar(f"diff_neg_{bt_i.id}_{bt_j.id}")
                diff_pos = model.NewBoolVar(f"diff_pos_{bt_i.id}_{bt_j.id}")
                model.Add(diff <= -1).OnlyEnforceIf(diff_neg)
                model.Add(diff >= 1).OnlyEnforceIf(diff_pos)
                model.Add(diff_neg + diff_pos == is_zero.Not())
                
                b2b_i_j = model.NewBoolVar(f"b2b_{bt_i.id}_{bt_j.id}")
                model.Add(b2b_i_j <= is_zero)
                model.Add(b2b_i_j <= present_vars[i])
                model.Add(b2b_i_j <= present_vars[j])
                model.Add(b2b_i_j >= is_zero + present_vars[i] + present_vars[j] - 2)
                
                obj_terms.append(soft_w * b2b_i_j)
                
                # Penalize if end_j == start_i
                diff_rev = model.NewIntVar(-n_slots, n_slots, f"diff_rev_{bt_i.id}_{bt_j.id}")
                model.Add(diff_rev == start_vars[i] - (start_vars[j] + max(1, bt_j.duration_days)))
                
                is_zero_rev = model.NewBoolVar(f"is_zero_rev_{bt_i.id}_{bt_j.id}")
                model.Add(diff_rev == 0).OnlyEnforceIf(is_zero_rev)
                
                diff_neg_rev = model.NewBoolVar(f"diff_neg_rev_{bt_i.id}_{bt_j.id}")
                diff_pos_rev = model.NewBoolVar(f"diff_pos_rev_{bt_i.id}_{bt_j.id}")
                model.Add(diff_rev <= -1).OnlyEnforceIf(diff_neg_rev)
                model.Add(diff_rev >= 1).OnlyEnforceIf(diff_pos_rev)
                model.Add(diff_neg_rev + diff_pos_rev == is_zero_rev.Not())
                
                b2b_j_i = model.NewBoolVar(f"b2b_rev_{bt_i.id}_{bt_j.id}")
                model.Add(b2b_j_i <= is_zero_rev)
                model.Add(b2b_j_i <= present_vars[i])
                model.Add(b2b_j_i <= present_vars[j])
                model.Add(b2b_j_i >= is_zero_rev + present_vars[i] + present_vars[j] - 2)
                
                obj_terms.append(soft_w * b2b_j_i)

    # ---------- Forbid Weekend Setup Changes ----------
    if no_weekend_setup_change:
        weekend_slots_list = list(saturday_slots.union(sunday_slots))
        for i, bt_i in enumerate(beamtimes):
            if bt_i.user_group == "Maintenance Day":
                continue
            for j in range(i + 1, n_beam):
                bt_j = beamtimes[j]
                if bt_j.user_group == "Maintenance Day":
                    continue
                if bt_i.instrument.id != bt_j.instrument.id:
                    continue
                if bt_i.environment == bt_j.environment:
                    continue
                
                # Check end_i == start_j
                diff = model.NewIntVar(-n_slots, n_slots, f"we_diff_{bt_i.id}_{bt_j.id}")
                model.Add(diff == start_vars[j] - (start_vars[i] + max(1, bt_i.duration_days)))
                is_zero = model.NewBoolVar(f"we_is_zero_{bt_i.id}_{bt_j.id}")
                model.Add(diff == 0).OnlyEnforceIf(is_zero)
                
                diff_neg = model.NewBoolVar(f"we_diff_neg_{bt_i.id}_{bt_j.id}")
                diff_pos = model.NewBoolVar(f"we_diff_pos_{bt_i.id}_{bt_j.id}")
                model.Add(diff <= -1).OnlyEnforceIf(diff_neg)
                model.Add(diff >= 1).OnlyEnforceIf(diff_pos)
                model.Add(diff_neg + diff_pos == is_zero.Not())
                
                b2b_i_j = model.NewBoolVar(f"we_b2b_{bt_i.id}_{bt_j.id}")
                model.Add(b2b_i_j <= is_zero)
                model.Add(b2b_i_j <= present_vars[i])
                model.Add(b2b_i_j <= present_vars[j])
                model.Add(b2b_i_j >= is_zero + present_vars[i] + present_vars[j] - 2)
                
                # If b2b_i_j is 1, start_j cannot be Saturday or Sunday
                for s in weekend_slots_list:
                    model.Add(start_vars[j] != s).OnlyEnforceIf(b2b_i_j)
                
                # Check end_j == start_i
                diff_rev = model.NewIntVar(-n_slots, n_slots, f"we_diff_rev_{bt_i.id}_{bt_j.id}")
                model.Add(diff_rev == start_vars[i] - (start_vars[j] + max(1, bt_j.duration_days)))
                is_zero_rev = model.NewBoolVar(f"we_is_zero_rev_{bt_i.id}_{bt_j.id}")
                model.Add(diff_rev == 0).OnlyEnforceIf(is_zero_rev)
                
                diff_neg_rev = model.NewBoolVar(f"we_diff_neg_rev_{bt_i.id}_{bt_j.id}")
                diff_pos_rev = model.NewBoolVar(f"we_diff_pos_rev_{bt_i.id}_{bt_j.id}")
                model.Add(diff_rev <= -1).OnlyEnforceIf(diff_neg_rev)
                model.Add(diff_rev >= 1).OnlyEnforceIf(diff_pos_rev)
                model.Add(diff_neg_rev + diff_pos_rev == is_zero_rev.Not())
                
                b2b_j_i = model.NewBoolVar(f"we_b2b_rev_{bt_i.id}_{bt_j.id}")
                model.Add(b2b_j_i <= is_zero_rev)
                model.Add(b2b_j_i <= present_vars[i])
                model.Add(b2b_j_i <= present_vars[j])
                model.Add(b2b_j_i >= is_zero_rev + present_vars[i] + present_vars[j] - 2)
                
                # If b2b_j_i is 1, start_i cannot be Saturday or Sunday
                for s in weekend_slots_list:
                    model.Add(start_vars[i] != s).OnlyEnforceIf(b2b_j_i)

    # Scale all existing soft terms and add earliness preference
    scaled_obj_terms = [term * SCALE for term in obj_terms]
    
    if earliness_w > 0:
        for i, bt in enumerate(beamtimes):
            if bt.user_group == "Maintenance Day":
                continue
            # Minimize start slot only when the experiment is scheduled (present_vars[i] == 1)
            earliness_start = model.NewIntVar(0, n_slots, f"earliness_start_{bt.id}")
            model.Add(earliness_start == start_vars[i]).OnlyEnforceIf(present_vars[i])
            model.Add(earliness_start == 0).OnlyEnforceIf(present_vars[i].Not())
            scaled_obj_terms.append(earliness_w * earliness_start)

    # final objective
    if scaled_obj_terms:
        model.Minimize(sum(scaled_obj_terms))
    else:
        model.Minimize(0)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 120.0
    solver.parameters.num_search_workers = 8

    status = solver.Solve(model)
    print("Status:", solver.StatusName(status))

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("No solution found.")
        return None

    if return_solution:
        result = {}
        for i, bt in enumerate(beamtimes):
            present = solver.Value(present_vars[i])
            if present:
                s = solver.Value(start_vars[i])
                e = solver.Value(end_vars[i]) if end_vars[i] is not None else s + max(1, bt.duration_days)
                result[bt.id] = {"start": timeslots[s], "end": timeslots[e - 1]}
            else:
                result[bt.id] = {"start": None, "end": None}
        result["objective"] = solver.ObjectiveValue()
        return result

    # Print schedule
    for i, bt in enumerate(beamtimes):
        present = solver.Value(present_vars[i])
        if present:
            s = solver.Value(start_vars[i])
            e = solver.Value(end_vars[i])
            ts = timeslots[s]
            end_day = timeslots[e - 1].day
            print(f"{bt} -> {ts.day} .. {end_day} ({ts.day_of_week} .. {timeslots[e - 1].day_of_week})")
        else:
            print(f"{bt} -> NOT SCHEDULED")
