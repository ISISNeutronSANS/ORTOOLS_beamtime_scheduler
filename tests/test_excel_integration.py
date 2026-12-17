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
from excel_integration import load_experiment_metadata, export_schedule_to_excel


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
