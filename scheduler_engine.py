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
    soft_w: int = 1
):
    model = cp_model.CpModel()

    timeslots = tt.timeslot_list
    beamtimes = tt.beamtime_list
    availabilities = tt.availability_list

    n_slots = len(timeslots)
    n_beam = len(beamtimes)

    # Map date -> slot index
    date_to_slot: Dict[date, int] = {ts.day: ts.id for ts in timeslots}

    # Expand availability ranges into per-day sets
    unavailable: Set[Tuple[str, int]] = set()
    for av in availabilities:
        d = av.start_date
        while d <= av.end_date:
            if d in date_to_slot:
                s = date_to_slot[d]
                if av.availability_type == AvailabilityType.UNAVAILABLE:
                    unavailable.add((av.user_group, s))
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
            lc_to_intervals.setdefault(bt.local_contact, []).append(iv)
            ug_to_intervals.setdefault(bt.user_group, []).append(iv)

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
        # desired membership
        desired_starts = [s for s in allowed if any(((bt.user_group, t) in [(u, s_idx) for (u, s_idx) in []]) is False for t in range(s, s + dur))]

        # saturday membership
        sat_starts = [s for s in allowed if any(t in saturday_slots for t in range(s, s + dur))]
        sun_starts = [s for s in allowed if any(t in sunday_slots for t in range(s, s + dur))]
        fri_starts = [s for s in allowed if any(t in friday_slots for t in range(s, s + dur))]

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

        # desired boolean (if there were desired starts, map via table and ensure desired implies present)
        if desired_starts:
            d_i = model.NewBoolVar(f"desired_bt_{bt.id}")
            pairs: List[List[int]] = []
            for s in allowed:
                pairs.append([s, 1 if s in desired_starts else 0])
            model.AddAllowedAssignments([start_vars[i], d_i], pairs)
            # desired implies present
            model.Add(d_i <= present_vars[i])
            desired_bool[i] = d_i
            obj_terms.append(-med_w * d_i)

        if sat_starts:
            s_i = model.NewBoolVar(f"sat_bt_{bt.id}")
            pairs: List[List[int]] = []
            for s in allowed:
                pairs.append([s, 1 if s in sat_starts else 0])
            model.AddAllowedAssignments([start_vars[i], s_i], pairs)
            model.Add(s_i <= present_vars[i])
            sat_bool[i] = s_i
        if sun_starts:
            s_i = model.NewBoolVar(f"sat_bt_{bt.id}")
            pairs: List[List[int]] = []
            for s in allowed:
                pairs.append([s, 1 if s in sun_starts else 0])
            model.AddAllowedAssignments([start_vars[i], s_i], pairs)
            model.Add(s_i <= present_vars[i])
            sat_bool[i] = s_i
        if fri_starts:
            s_i = model.NewBoolVar(f"sat_bt_{bt.id}")
            pairs: List[List[int]] = []
            for s in allowed:
                pairs.append([s, 1 if s in sun_starts else 0])
            model.AddAllowedAssignments([start_vars[i], s_i], pairs)
            model.Add(s_i <= present_vars[i])
            sat_bool[i] = s_i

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

    # final objective
    if obj_terms:
        model.Minimize(sum(obj_terms))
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
