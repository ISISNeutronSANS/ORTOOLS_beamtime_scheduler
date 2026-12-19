"""
Unit tests for excel_integration pipeline.
Verifies dynamic metadata ingestion, proposal disambiguation, safe export, and backup generation.
"""

import os
import shutil
from datetime import date
import openpyxl
import pytest

from domain import Timeslot, Instrument, Beamtime, TimeTable, ScheduleResult
from excel_integration import (
    load_experiment_metadata,
    export_schedule_to_excel,
    parse_single_date_token,
    parse_date_intervals,
    format_date_intervals,
)


EXCEL_FILE = "ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx"


def test_load_experiment_metadata():
    """Verify that all 18 user proposals and maintenance slots are dynamically loaded."""
    metadata = load_experiment_metadata(EXCEL_FILE)

    assert "BT" in metadata
    assert metadata["BT"]["rb"] == 2510575
    assert metadata["BT"]["se"] == "SC"
    assert metadata["BT"]["lc"] == "NM"

    # Verify disambiguation for WS (Linkam vs Rheometer)
    assert "WS_Linkam" in metadata
    assert metadata["WS_Linkam"]["rb"] == 2520443
    assert metadata["WS_Linkam"]["se"] == "Linkam"

    assert "WS_Rheometer" in metadata
    assert metadata["WS_Rheometer"]["rb"] == 2620282
    assert metadata["WS_Rheometer"]["se"] == "Rheometer"

    # Verify maintenance defaults
    assert "Maintenance Day" in metadata
    assert metadata["Maintenance Day"]["rb"] == "Maintenance"


def test_export_schedule_creates_backup_and_populates(tmp_path):
    """Verify that schedule export creates a timestamped backup and populates target rows."""
    temp_excel = str(tmp_path / "test_schedule.xlsx")
    shutil.copy2(EXCEL_FILE, temp_excel)

    inst = Instrument(1, "ZOOM")
    # Nov 18, 2026 is row in Scheduling cycles
    ts_start = Timeslot(0, date(2026, 11, 18))
    ts_end = Timeslot(2, date(2026, 11, 20))
    bt = Beamtime(1, "SC", "NM", "BT", inst, duration_days=3)
    tt = TimeTable([], [ts_start, Timeslot(1, date(2026, 11, 19)), ts_end], [inst], [bt])

    sol_dict = {1: {"start": ts_start, "end": ts_end}}
    sol = ScheduleResult(sol_dict, objective=0.0, status="OPTIMAL")

    filled_count = export_schedule_to_excel(temp_excel, tt, sol, make_backup=True)
    assert filled_count == 3, f"Expected 3 filled days for a 3-day beamtime, got {filled_count}"

    # Verify backup was created
    backups = [f for f in os.listdir(str(tmp_path)) if "backup_" in f]
    assert len(backups) == 1, "Expected exactly 1 backup file created"

    # Verify spreadsheet content
    wb = openpyxl.load_workbook(temp_excel, data_only=True)
    sheet = wb["Scheduling cycles"]

    # Search for Nov 18 row
    nov18_row = None
    for r in range(1, sheet.max_row + 1):
        v = sheet.cell(r, 1).value
        if hasattr(v, "year") and v.year == 2026 and v.month == 11 and v.day == 18:
            nov18_row = r
            break

    assert nov18_row is not None, "Row for 2026-11-18 should exist"
    assert sheet.cell(nov18_row, 3).value == 2510575  # Column C: RB
    assert sheet.cell(nov18_row, 4).value == "BT"     # Column D: User
    assert sheet.cell(nov18_row, 5).value == "SC"     # Column E: SE
    assert sheet.cell(nov18_row, 6).value == "NM"     # Column F: LC
    assert sheet.cell(nov18_row, 7).value == "Scheduled"
    wb.close()


def test_parse_single_date_token():
    """Verify parsing of individual date tokens across supported representations."""
    # Single days
    assert parse_single_date_token("12/12/2026") == (date(2026, 12, 12), date(2026, 12, 12))
    assert parse_single_date_token("2026-12-12") == (date(2026, 12, 12), date(2026, 12, 12))

    # Short intervals (same month)
    assert parse_single_date_token("12-18/12/2026") == (date(2026, 12, 12), date(2026, 12, 18))
    assert parse_single_date_token("08-10/12/2026") == (date(2026, 12, 8), date(2026, 12, 10))

    # Full intervals
    assert parse_single_date_token("25/11/2026-04/12/2026") == (date(2026, 11, 25), date(2026, 12, 4))
    assert parse_single_date_token("25/11/2026 - 04/12/2026") == (date(2026, 11, 25), date(2026, 12, 4))
    assert parse_single_date_token("25/11/2026 to 04/12/2026") == (date(2026, 11, 25), date(2026, 12, 4))

    # Cross-month intervals (DD/MM - DD/MM/YYYY)
    assert parse_single_date_token("25/11-04/12/2026") == (date(2026, 11, 25), date(2026, 12, 4))
    assert parse_single_date_token("25/11 - 04/12/2026") == (date(2026, 11, 25), date(2026, 12, 4))

    # ISO intervals
    assert parse_single_date_token("2026-11-25 - 2026-12-04") == (date(2026, 11, 25), date(2026, 12, 4))

    # Inverted ranges automatically ordered
    assert parse_single_date_token("18-12/12/2026") == (date(2026, 12, 12), date(2026, 12, 18))

    # Empty / invalid
    assert parse_single_date_token("") is None
    assert parse_single_date_token("   ") is None
    assert parse_single_date_token("Not available next week") is None


def test_parse_date_intervals():
    """Verify parsing of delimited date interval lists and edge cases."""
    # List of single day and interval
    res = parse_date_intervals("12/12/2026, 14-18/12/2026")
    assert res == [
        (date(2026, 12, 12), date(2026, 12, 12)),
        (date(2026, 12, 14), date(2026, 12, 18)),
    ]

    # Semicolon / newline delimited
    res2 = parse_date_intervals("18/11/2026; 25/11/2026-04/12/2026\n03/02/2027-23/03/2027")
    assert len(res2) == 3
    assert res2[0] == (date(2026, 11, 18), date(2026, 11, 18))
    assert res2[1] == (date(2026, 11, 25), date(2026, 12, 4))
    assert res2[2] == (date(2027, 2, 3), date(2027, 3, 23))

    # Direct date object
    d = date(2026, 12, 12)
    assert parse_date_intervals(d) == [(d, d)]

    # None and empty
    assert parse_date_intervals(None) == []
    assert parse_date_intervals("") == []


def test_format_date_intervals():
    """Verify serialization of date intervals back to standard notation."""
    single = [(date(2026, 12, 12), date(2026, 12, 12))]
    assert format_date_intervals(single) == "12/12/2026"

    short = [(date(2026, 12, 12), date(2026, 12, 18))]
    assert format_date_intervals(short) == "12-18/12/2026"

    cross = [(date(2026, 11, 25), date(2026, 12, 4))]
    assert format_date_intervals(cross) == "25/11-04/12/2026"

    multi = [
        (date(2026, 12, 12), date(2026, 12, 12)),
        (date(2026, 12, 14), date(2026, 12, 18)),
    ]
    assert format_date_intervals(multi) == "12/12/2026, 14-18/12/2026"


def test_load_experiment_metadata_date_columns():
    """Verify that load_experiment_metadata populates unavailability and preferred intervals."""
    meta = load_experiment_metadata(EXCEL_FILE)

    # SJ: unavailable 25/11/2026-04/12/2026
    assert "SJ" in meta
    assert meta["SJ"]["unavailable_intervals"] == [
        (date(2026, 11, 25), date(2026, 12, 4))
    ]
    assert meta["SJ"]["preferred_intervals"] == []

    # SE: preferred 08-10/12/2026
    assert "SE" in meta
    assert meta["SE"]["preferred_intervals"] == [
        (date(2026, 12, 8), date(2026, 12, 10))
    ]

    # GS: unavailable single day (18/11/2026) and interval (03/02/2027-23/03/2027)
    assert "GS" in meta
    assert meta["GS"]["unavailable_intervals"] == [
        (date(2026, 11, 18), date(2026, 11, 18)),
        (date(2027, 2, 3), date(2027, 3, 23)),
    ]

    # DR: no constraints
    assert "DR" in meta
    assert meta["DR"]["unavailable_intervals"] == []
    assert meta["DR"]["preferred_intervals"] == []


def test_legacy_format_backward_compatibility(tmp_path):
    """Verify that load_experiment_metadata gracefully handles 6-column legacy sheets."""
    legacy_excel = str(tmp_path / "legacy.xlsx")
    wb = openpyxl.Workbook()
    s = wb.active
    s.title = "Experimental Stack 2026"

    # Header row (legacy 6 columns)
    s.cell(2, 1).value = "Local Contact"
    s.cell(2, 2).value = "RB Number"
    s.cell(2, 3).value = "user"
    s.cell(2, 4).value = "Preferred/Impossible dates"
    s.cell(2, 5).value = "Days"
    s.cell(2, 6).value = "Sample Environment"

    # Data row
    s.cell(3, 1).value = "JD"
    s.cell(3, 2).value = 2620354
    s.cell(3, 3).value = "SJ"
    s.cell(3, 4).value = "25/11/2026-04/12/2026"
    s.cell(3, 5).value = 3
    s.cell(3, 6).value = "SC"

    wb.save(legacy_excel)
    wb.close()

    meta = load_experiment_metadata(legacy_excel)
    assert "SJ" in meta
    assert meta["SJ"]["rb"] == 2620354
    assert meta["SJ"]["days"] == 3
    assert meta["SJ"]["se"] == "SC"
    assert meta["SJ"]["unavailable_intervals"] == [(date(2026, 11, 25), date(2026, 12, 4))]

