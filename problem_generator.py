from datetime import date, timedelta
from typing import List
from domain import (
    Timeslot, Instrument, Beamtime, Availability, AvailabilityType,
    TimeTable, create_availability_list
)



def generate_late_2026_problem() -> TimeTable:
    """
    First Cycle from Excel sheet 'Experimental Stack 2026':
    Cycle Dates: 18 November 2026 to 13 December 2026 (inclusive).
    Maintenance Day: 2nd December 2026.
    """
    timeslot_list: List[Timeslot] = []
    start_date = date(2026, 11, 18)
    end_date = date(2026, 12, 13)
    d = start_date
    tid = 0
    while d <= end_date:
        timeslot_list.append(Timeslot(tid, d))
        tid += 1
        d += timedelta(days=1)

    zoom = Instrument(1, "ZOOM")
    instrument_list = [zoom]
    
    # late 2026 cycle beamtimes
    beamtime_list = [
        Beamtime(1, "None", "SANS", "Maintenance Day", zoom, duration_days=1),
        Beamtime(2, "SC", "NM", "BT", zoom, duration_days=3),
        Beamtime(3, "Linkam", "NM/DAV", "WS", zoom, duration_days=1),
        Beamtime(4, "levitator", "LC", "SA", zoom, duration_days=4),
        Beamtime(5, "SC", "RD", "DR", zoom, duration_days=2),
        Beamtime(6, "SC", "LC", "SE", zoom, duration_days=3),
        Beamtime(7, "SC", "None", "LP", zoom, duration_days=2),
        Beamtime(8, "SC", "JD", "SJ", zoom, duration_days=3),
        Beamtime(9, "HTS", "DH", "GS", zoom, duration_days=4),
    ]

    maint_unavail1 = create_availability_list("Maintenance Day", date(2026, 11, 18), date(2026, 12, 1), AvailabilityType.UNAVAILABLE)
    maint_unavail2 = create_availability_list("Maintenance Day", date(2026, 12, 3), date(2026, 12, 13), AvailabilityType.UNAVAILABLE)

    se_unavail1 = create_availability_list("SE", date(2026, 11, 18), date(2026, 12, 7), AvailabilityType.UNAVAILABLE)
    se_unavail2 = create_availability_list("SE", date(2026, 12, 11), date(2026, 12, 13), AvailabilityType.UNAVAILABLE)

    lp_unavail1 = create_availability_list("LP", date(2026, 12, 1), date(2026, 12, 13), AvailabilityType.UNAVAILABLE)

    sj_unavail1 = create_availability_list("SJ", date(2026, 11, 25), date(2026, 12, 4), AvailabilityType.UNAVAILABLE)

    gs_unavail1 = create_availability_list("GS", date(2026, 11, 18), date(2026, 11, 18), AvailabilityType.UNAVAILABLE)

    availability_list = [
        maint_unavail1, maint_unavail2,
        se_unavail1, se_unavail2,
        lp_unavail1,
        sj_unavail1,
        gs_unavail1
    ]

    return TimeTable(availability_list, timeslot_list, instrument_list, beamtime_list)


def generate_early_2027_problem() -> TimeTable:
    """
    Second Cycle from Excel sheet 'Experimental Stack 2026':
    Cycle Dates: 3 February 2027 to 23 March 2027 (inclusive).
    Maintenance Days: 17th February 2027 and 10th March 2027.
    """
    timeslot_list: List[Timeslot] = []
    start_date = date(2027, 2, 3)
    end_date = date(2027, 3, 23)
    d = start_date
    tid = 0
    while d <= end_date:
        timeslot_list.append(Timeslot(tid, d))
        tid += 1
        d += timedelta(days=1)

    zoom = Instrument(1, "ZOOM")
    instrument_list = [zoom]
    
    # early 2027 cycle beamtimes
    beamtime_list = [
        Beamtime(1, "None", "SANS", "Maintenance Day", zoom, duration_days=1),
        Beamtime(2, "None", "SANS", "Maintenance Day", zoom, duration_days=1),
        Beamtime(3, "Rheometer", "JD", "AD", zoom, duration_days=5),
        Beamtime(4, "Rheometer", "NM", "GE", zoom, duration_days=3),
        Beamtime(5, "E-Magnet sample changer", "DH", "CY", zoom, duration_days=1),
        Beamtime(6, "Rheometer", "NM", "WS", zoom, duration_days=1),
        Beamtime(7, "7T", "DAV", "CS", zoom, duration_days=2),
        Beamtime(8, "7T", "DAV", "MM", zoom, duration_days=4),
        Beamtime(9, "DLS set up", "JD/NM", "BH", zoom, duration_days=4),
        Beamtime(10, "Acustic Levitator", "NM", "CJ", zoom, duration_days=3),
        Beamtime(11, "SC", "JD", "FJ", zoom, duration_days=4),
        Beamtime(12, "Linkam", "LC", "TO", zoom, duration_days=1),
    ]

    maint_unavail1 = create_availability_list("Maintenance Day", date(2027, 2, 3), date(2027, 2, 16), AvailabilityType.UNAVAILABLE)
    maint_unavail2 = create_availability_list("Maintenance Day", date(2027, 2, 18), date(2027, 3, 9), AvailabilityType.UNAVAILABLE)
    maint_unavail3 = create_availability_list("Maintenance Day", date(2027, 3, 11), date(2027, 3, 23), AvailabilityType.UNAVAILABLE)

    ge_unavail1 = create_availability_list("GE", date(2027, 2, 3), date(2027, 2, 4), AvailabilityType.UNAVAILABLE)
    ge_unavail2 = create_availability_list("GE", date(2027, 2, 11), date(2027, 2, 22), AvailabilityType.UNAVAILABLE)

    cy_unavail1 = create_availability_list("CY", date(2027, 2, 3), date(2027, 2, 22), AvailabilityType.UNAVAILABLE)

    fj_unavail1 = create_availability_list("FJ", date(2027, 2, 3), date(2027, 3, 17), AvailabilityType.UNAVAILABLE)

    availability_list = [
        maint_unavail1, maint_unavail2, maint_unavail3,
        ge_unavail1, ge_unavail2,
        cy_unavail1,
        fj_unavail1
    ]

    return TimeTable(availability_list, timeslot_list, instrument_list, beamtime_list)


def generate_unified_2026_2027_problem() -> TimeTable:
    """
    Globally Optimized Unified Scheduling Problem.
    Combines the First Cycle (Late 2026) and Second Cycle (Early 2027) into a single continuous timetable.
    The transition gap (14 Dec 2026 to 2 Feb 2027) is modeled as a system-wide block-out range.
    
    This allows flexible experiments (DR, LP, GE, SJ, GS, BH, CJ, TO) to be dynamically scheduled
    in EITHER cycle based on what achieves global optimality for compactness, setup reuse, and resource coverage.
    """
    timeslot_list: List[Timeslot] = []
    start_date = date(2026, 11, 18)
    end_date = date(2027, 3, 23)
    d = start_date
    tid = 0
    while d <= end_date:
        timeslot_list.append(Timeslot(tid, d))
        tid += 1
        d += timedelta(days=1)

    zoom = Instrument(1, "ZOOM")
    instrument_list = [zoom]

    # Combined beamtimes
    beamtime_list = [
        # Three maintenance slots of 1 day each
        Beamtime(1, "None", "SANS", "Maintenance Day", zoom, duration_days=1),
        Beamtime(2, "None", "SANS", "Maintenance Day", zoom, duration_days=1),
        Beamtime(3, "None", "SANS", "Maintenance Day", zoom, duration_days=1),
        
        # Fixed to Cycle 1 (Nov-Dec 2026)
        Beamtime(4, "SC", "NM", "BT", zoom, duration_days=3),
        Beamtime(5, "Linkam", "NM/DAV", "WS_Linkam", zoom, duration_days=1),
        Beamtime(6, "levitator", "LC", "SA", zoom, duration_days=4),
        Beamtime(7, "SC", "LC", "SE", zoom, duration_days=3),
        
        # Fixed to Cycle 2 (Feb-Mar 2027)
        Beamtime(8, "Rheometer", "JD", "AD", zoom, duration_days=5),
        Beamtime(9, "E-Magnet sample changer", "DH", "CY", zoom, duration_days=1),
        Beamtime(10, "Rheometer", "NM", "WS_Rheometer", zoom, duration_days=1),
        Beamtime(11, "7T", "DAV", "CS", zoom, duration_days=2),
        Beamtime(12, "7T", "DAV", "MM", zoom, duration_days=4),
        Beamtime(13, "SC", "JD", "FJ", zoom, duration_days=4),
        
        # Flexible (Can run in EITHER Cycle 1 or Cycle 2)
        Beamtime(14, "SC", "RD", "DR", zoom, duration_days=2),
        Beamtime(15, "SC", "None", "LP", zoom, duration_days=2),
        Beamtime(16, "Rheometer", "NM", "GE", zoom, duration_days=3),
        Beamtime(17, "SC", "JD", "SJ", zoom, duration_days=3),
        Beamtime(18, "HTS", "DH", "GS", zoom, duration_days=4),
        Beamtime(19, "DLS set up", "JD/NM", "BH", zoom, duration_days=4),
        Beamtime(20, "Acustic Levitator", "NM", "CJ", zoom, duration_days=3),
        Beamtime(21, "Linkam", "LC", "TO", zoom, duration_days=1),
    ]

    availability_list: List[Availability] = []

    # 1. System Gap block-out (Dec 14, 2026 to Feb 2, 2027) for all groups (except Maintenance which is handled specifically)
    all_groups = [
        "BT", "WS_Linkam", "SA", "DR", "AD", "GE", "SE", "CY", 
        "WS_Rheometer", "LP", "SJ", "GS", "CS", "MM", "BH", "CJ", "FJ", "TO"
    ]
    for g in all_groups:
        availability_list.append(
            create_availability_list(g, date(2026, 12, 14), date(2027, 2, 2), AvailabilityType.UNAVAILABLE)
        )

    # 2. Maintenance Day: Must land on Dec 2, Feb 17, and Mar 10.
    # Therefore, unavailable Nov 18-Dec 1, Dec 3-Feb 16, Feb 18-Mar 9, and Mar 11-Mar 23.
    availability_list.extend([
        create_availability_list("Maintenance Day", date(2026, 11, 18), date(2026, 12, 1), AvailabilityType.UNAVAILABLE),
        create_availability_list("Maintenance Day", date(2026, 12, 3), date(2027, 2, 16), AvailabilityType.UNAVAILABLE),
        create_availability_list("Maintenance Day", date(2027, 2, 18), date(2027, 3, 9), AvailabilityType.UNAVAILABLE),
        create_availability_list("Maintenance Day", date(2027, 3, 11), date(2027, 3, 23), AvailabilityType.UNAVAILABLE)
    ])

    # 3. Fixed Cycle 1 groups: Unavailable in Cycle 2 (Feb 3 - Mar 23)
    cycle2_start = date(2027, 2, 3)
    cycle2_end = date(2027, 3, 23)
    for g in ["BT", "WS_Linkam", "SA"]:
        availability_list.append(
            create_availability_list(g, cycle2_start, cycle2_end, AvailabilityType.UNAVAILABLE)
        )
    
    # SE preferred Dec 8-10: Unavailable Nov 18 - Dec 7, and Dec 11 - Mar 23
    availability_list.extend([
        create_availability_list("SE", date(2026, 11, 18), date(2026, 12, 7), AvailabilityType.UNAVAILABLE),
        create_availability_list("SE", date(2026, 12, 11), date(2027, 3, 23), AvailabilityType.UNAVAILABLE)
    ])

    # 4. Fixed Cycle 2 groups: Unavailable in Cycle 1 (Nov 18 - Dec 13)
    cycle1_start = date(2026, 11, 18)
    cycle1_end = date(2026, 12, 13)
    for g in ["AD", "WS_Rheometer", "CS", "MM"]:
        availability_list.append(
            create_availability_list(g, cycle1_start, cycle1_end, AvailabilityType.UNAVAILABLE)
        )

    # CY available Feb 23 onwards: Unavailable Nov 18 - Feb 22
    availability_list.append(
        create_availability_list("CY", date(2026, 11, 18), date(2027, 2, 22), AvailabilityType.UNAVAILABLE)
    )

    # FJ available Mar 18 onwards: Unavailable Nov 18 - Mar 17
    availability_list.append(
        create_availability_list("FJ", date(2026, 11, 18), date(2027, 3, 17), AvailabilityType.UNAVAILABLE)
    )

    # 5. Flexible groups with specific individual restrictions (Transition gap already blocked out)
    # LP: Available Nov 17-30 or Feb 2-Mar 25 -> Unavailable Dec 1 to Dec 13
    availability_list.append(
        create_availability_list("LP", date(2026, 12, 1), date(2026, 12, 13), AvailabilityType.UNAVAILABLE)
    )

    # GE: Unavailable Feb 11 - Feb 22 (and Feb 3-4 due to second cycle restriction)
    availability_list.extend([
        create_availability_list("GE", date(2027, 2, 3), date(2027, 2, 4), AvailabilityType.UNAVAILABLE),
        create_availability_list("GE", date(2027, 2, 11), date(2027, 2, 22), AvailabilityType.UNAVAILABLE)
    ])

    # SJ: Unavailable Nov 25 - Dec 4
    availability_list.append(
        create_availability_list("SJ", date(2026, 11, 25), date(2026, 12, 4), AvailabilityType.UNAVAILABLE)
    )

    # GS: Unavailable Nov 18 - Nov 18
    availability_list.append(
        create_availability_list("GS", date(2026, 11, 18), date(2026, 11, 18), AvailabilityType.UNAVAILABLE)
    )

    return TimeTable(availability_list, timeslot_list, instrument_list, beamtime_list)
