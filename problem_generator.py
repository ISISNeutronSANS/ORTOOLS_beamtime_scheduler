from datetime import date, timedelta
from typing import List
from domain import (
    Timeslot, Instrument, Beamtime, Availability, AvailabilityType,
    TimeTable, create_availability_list
)

def generate_summer_2026_problem() -> TimeTable:
    timeslot_list: List[Timeslot] = []
    start_date = date(2026, 5, 6)
    end_date = date(2026, 6, 10)
    d = start_date
    tid = 0
    while d <= end_date:
        timeslot_list.append(Timeslot(tid, d))
        tid += 1
        d += timedelta(days=1)

    zoom = Instrument(1, "ZOOM")
    instrument_list = [zoom]
    
    # summer cycle 2026 beamtimes
    beamtime_list = [
        Beamtime(1,  "None", "SANS", "Maintenance Day", zoom, duration_days=1),
        Beamtime(2,  "None", "SANS", "Catch up Day", zoom, duration_days=1),
        Beamtime(3,  "None", "SANS", "Catch up Day", zoom, duration_days=1),
        Beamtime(4,  "H",      "DH", "W",     zoom, duration_days=3),
        Beamtime(5,  "None", "SANS", "Catch up Day", zoom, duration_days=1),
        Beamtime(6,  "SC", "LC 2", "C",     zoom, duration_days=1),
        Beamtime(7,  "SC", "Leide", "M", zoom, duration_days=4),
        Beamtime(8, "B", "LC4", "G", zoom, duration_days=3),
        Beamtime(9, "Gel SC", "JD", "M",     zoom, duration_days=3),
        Beamtime(10, "SC",      "LC5", "E",     zoom, duration_days=2),
        Beamtime(11, "SC", "JD", "Lu",     zoom, duration_days=3),
        Beamtime(12, "R", "LC7", "R",     zoom, duration_days=3),
        Beamtime(13, "E", "YZ", "G",     zoom, duration_days=3),
    ]

    maintenance_unavail1 = create_availability_list("Maintenance Day", date(2026, 5, 6), date(2026, 5, 19), AvailabilityType.UNAVAILABLE)
    maintenance_unavail2 = create_availability_list("Maintenance Day", date(2026, 5, 21), date(2026, 6, 10), AvailabilityType.UNAVAILABLE)

    edler_unavail1 = create_availability_list("E", date(2026, 5, 14), date(2026, 6, 17), AvailabilityType.UNAVAILABLE)
    edler_unavail2 = create_availability_list("E", date(2026, 5, 24), date(2026, 6, 30), AvailabilityType.UNAVAILABLE)

    g_unavail1 = create_availability_list("G", date(2026, 5, 16), date(2026, 6, 17), AvailabilityType.UNAVAILABLE)
    g_unavail2 = create_availability_list("G", date(2026, 5, 23), date(2026, 5, 30), AvailabilityType.UNAVAILABLE)
    g_unavail3 = create_availability_list("G", date(2026, 6, 5), date(2026, 6, 5), AvailabilityType.UNAVAILABLE)

    c_unavail1 = create_availability_list("C", date(2026, 5, 6), date(2026, 6, 5), AvailabilityType.UNAVAILABLE)
    c_unavail2 = create_availability_list("C", date(2026, 6, 8), date(2026, 6, 10), AvailabilityType.UNAVAILABLE)

    m_unavail1 = create_availability_list("M", date(2026, 5, 6), date(2026, 5, 24), AvailabilityType.UNAVAILABLE)
    m_unavail2 = create_availability_list("M", date(2026, 6, 6), date(2026, 6, 10), AvailabilityType.UNAVAILABLE)

    l_unavail1 = create_availability_list("L", date(2026, 5, 14), date(2026, 5, 25), AvailabilityType.UNAVAILABLE)
    l_unavail2 = create_availability_list("L", date(2026, 6, 1), date(2026, 6, 10), AvailabilityType.UNAVAILABLE)

    r_unavail1 = create_availability_list("R", date(2026, 5, 10), date(2026, 5, 10), AvailabilityType.UNAVAILABLE)
    gu_unavail1 = create_availability_list("Gu", date(2026, 6, 1), date(2026, 6, 10), AvailabilityType.UNAVAILABLE)

    availability_list = [
        maintenance_unavail1, maintenance_unavail2,
        c_unavail1, c_unavail2, m_unavail1, m_unavail2,
        l_unavail1, l_unavail2, r_unavail1, gu_unavail1,
        g_unavail1, g_unavail2, g_unavail3,
        e_unavail1, e_unavail2
    ]

    return TimeTable(availability_list, timeslot_list, instrument_list, beamtime_list)


def generate_autumn_2026_problem() -> TimeTable:
    timeslot_list: List[Timeslot] = []
    start_date = date(2026, 9, 18)
    end_date = date(2026, 10, 22)
    d = start_date
    tid = 0
    while d <= end_date:
        timeslot_list.append(Timeslot(tid, d))
        tid += 1
        d += timedelta(days=1)

    zoom = Instrument(1, "ZOOM")
    instrument_list = [zoom]
    
    # autumn cycle 2026 beamtimes
    beamtime_list = [
        Beamtime(1,  "None", "SANS", "Maintenance Day", zoom, duration_days=7),
        Beamtime(2,  "SC", "LC2", "D",     zoom, duration_days=3),
        Beamtime(3,  "7T", "DH", "K", zoom, duration_days=4),
        Beamtime(4, "SC", "LCP", "B", zoom, duration_days=5),
        Beamtime(5, "SC", "LC3", "G",     zoom, duration_days=3),
        Beamtime(6, "7T", "DH", "K2",     zoom, duration_days=5),
        Beamtime(7, "SC",      "LCP", "S",     zoom, duration_days=3),
        Beamtime(8, "SC",       "JD", "G",     zoom, duration_days=3),
    ]

    maintenance_unavail1 = create_availability_list("Maintenance Day", date(2026, 9, 16), date(2026, 9, 28), AvailabilityType.UNAVAILABLE)
    maintenance_unavail2 = create_availability_list("Maintenance Day", date(2026, 10, 7), date(2026, 10, 22), AvailabilityType.UNAVAILABLE)

    g_unavail1 = create_availability_list("G", date(2026, 9, 16), date(2026, 9, 25), AvailabilityType.UNAVAILABLE)
    g_unavail2 = create_availability_list("G", date(2026, 9, 30), date(2026, 10, 2), AvailabilityType.UNAVAILABLE)
    g_unavail3 = create_availability_list("G", date(2026, 10, 9), date(2026, 10, 11), AvailabilityType.UNAVAILABLE)

    k_unavail1 = create_availability_list("K", date(2026, 9, 16), date(2026, 9, 21), AvailabilityType.UNAVAILABLE)
    k_unavail2 = create_availability_list("K", date(2026, 9, 30), date(2026, 10, 15), AvailabilityType.UNAVAILABLE)

    b_unavail1 = create_availability_list("B", date(2026, 9, 19), date(2026, 9, 30), AvailabilityType.UNAVAILABLE)
    b_unavail2 = create_availability_list("B", date(2026, 10, 7), date(2026, 10, 9), AvailabilityType.UNAVAILABLE)
    b_unavail3 = create_availability_list("B", date(2026, 10, 15), date(2026, 10, 15), AvailabilityType.UNAVAILABLE)

    s_unavail1 = create_availability_list("S", date(2026, 9, 16), date(2026, 9, 21), AvailabilityType.UNAVAILABLE)

    k2_unavail1 = create_availability_list("K2", date(2026, 9, 16), date(2026, 9, 21), AvailabilityType.UNAVAILABLE)
    k2_unavail2 = create_availability_list("K2", date(2026, 9, 30), date(2026, 10, 22), AvailabilityType.UNAVAILABLE)

    availability_list = [
        maintenance_unavail1, maintenance_unavail2,
        g_unavail1, g_unavail2, g_unavail3,
        k_unavail1, k_unavail2,
        b_unavail1, b_unavail2, b_unavail3,
        s_unavail1,
        k2_unavail1, k2_unavail2
    ]

    return TimeTable(availability_list, timeslot_list, instrument_list, beamtime_list)
