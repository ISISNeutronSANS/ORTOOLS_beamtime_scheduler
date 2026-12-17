"""
Excel Integration Pipeline for OR-Tools Beamtime Scheduler.

Provides:
1. Dynamic proposal and metadata extraction from 'Experimental Stack 2026' sheet.
2. Safe schedule export to 'Scheduling cycles' sheet with automatic timestamped backups.
"""

from __future__ import annotations
import os
import shutil
from datetime import date, datetime, timedelta
from typing import Dict, Any, Optional
import openpyxl

from domain import TimeTable


def load_experiment_metadata(excel_path: str) -> Dict[str, Dict[str, Any]]:
    """
    Extracts proposal metadata directly from the 'Experimental Stack 2026' sheet.
    
    Returns a dictionary mapping lookup keys (user group acronym and disambiguated
    keys like 'WS_Linkam' / 'WS_Rheometer') to metadata records:
    {
        'rb': proposal RB number,
        'user': user group code,
        'se': sample environment,
        'lc': local contact,
        'days': requested days,
        'dates_raw': raw date notes from sheet
    }
    """
    if not os.path.exists(excel_path):
        raise FileNotFoundError(f"Workbook not found at {excel_path}")

    wb = openpyxl.load_workbook(excel_path, data_only=True)
    sheet_name = "Experimental Stack 2026"
    if sheet_name not in wb.sheetnames:
        raise ValueError(f"Sheet '{sheet_name}' not found in {excel_path}")

    sheet = wb[sheet_name]
    metadata_map: Dict[str, Dict[str, Any]] = {}
    
    # Pre-populate Maintenance Day
    metadata_map["Maintenance Day"] = {
        "rb": "Maintenance",
        "user": "Maintenance Day",
        "se": "None",
        "lc": "SANS",
        "days": 1,
        "dates_raw": "Facility maintenance",
    }
    metadata_map["Catch up Day"] = {
        "rb": "Catch-up",
        "user": "Catch up Day",
        "se": "None",
        "lc": "SANS",
        "days": 1,
        "dates_raw": "Catch-up recovery",
    }

    user_counts: Dict[str, int] = {}

    for r in range(3, sheet.max_row + 1):
        raw_lc = sheet.cell(r, 1).value
        raw_rb = sheet.cell(r, 2).value
        raw_user = sheet.cell(r, 3).value
        raw_dates = sheet.cell(r, 4).value
        raw_days = sheet.cell(r, 5).value
        raw_se = sheet.cell(r, 6).value

        if raw_rb is not None and raw_user is not None:
            user = str(raw_user).strip()
            se = str(raw_se).strip() if raw_se is not None else "None"
            lc = str(raw_lc).strip() if raw_lc is not None else "None"
            days = int(raw_days) if raw_days is not None else 1
            rb = raw_rb if isinstance(raw_rb, (int, str)) else str(raw_rb)

            record = {
                "rb": rb,
                "user": user,
                "se": se,
                "lc": lc,
                "days": days,
                "dates_raw": str(raw_dates).strip() if raw_dates is not None else "",
            }

            user_counts[user] = user_counts.get(user, 0) + 1

            # Primary key: user acronym
            metadata_map[user] = record
            # Disambiguated key with sample environment (e.g. 'WS_Linkam', 'WS_Rheometer')
            se_clean = se.replace(" ", "_")
            metadata_map[f"{user}_{se_clean}"] = record
            # Direct RB lookup
            metadata_map[f"rb_{rb}"] = record

    wb.close()
    return metadata_map


def export_schedule_to_excel(
    excel_path: str,
    tt: TimeTable,
    solution: Dict[int, Any],
    sheet_name: str = "Scheduling cycles",
    make_backup: bool = True,
) -> int:
    """
    Exports a solved schedule to the target Excel sheet safely.
    
    1. Generates a timestamped backup before mutation if make_backup is True.
    2. Dynamically loads metadata from 'Experimental Stack 2026'.
    3. Populates dates in the target sheet.
    4. Saves the workbook.
    
    Returns the total number of scheduled days populated.
    """
    if not os.path.exists(excel_path):
        raise FileNotFoundError(f"Target Excel file not found: {excel_path}")

    # Step 1: Automatic backup
    if make_backup:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"{excel_path}.backup_{timestamp}"
        shutil.copy2(excel_path, backup_path)
        print(f"Created backup: {backup_path}")

    # Step 2: Load metadata dynamically from sheet
    metadata = load_experiment_metadata(excel_path)

    # Step 3: Open workbook
    wb = openpyxl.load_workbook(excel_path, data_only=False)
    if sheet_name not in wb.sheetnames:
        raise ValueError(f"Target sheet '{sheet_name}' not found in {excel_path}")

    sheet = wb[sheet_name]
    filled_count = 0

    # Step 4: Populate each scheduled beamtime
    for bt in tt.beamtime_list:
        sol = solution.get(bt.id)
        if sol is None or sol.get("start") is None:
            continue

        start_ts = sol["start"]
        end_ts = sol["end"]

        # Resolve metadata (try exact user group, then disambiguated, then fallback)
        info = metadata.get(bt.user_group)
        if info is None:
            se_clean = bt.environment.replace(" ", "_")
            info = metadata.get(f"{bt.user_group}_{se_clean}")
        if info is None:
            info = {
                "rb": "",
                "user": bt.user_group,
                "se": bt.environment,
                "lc": bt.local_contact,
            }

        current_day = start_ts.day
        while current_day <= end_ts.day:
            # Find matching row in Column A
            found_row = None
            for r in range(1, sheet.max_row + 1):
                cell_val = sheet.cell(r, 1).value
                if isinstance(cell_val, (datetime, date)):
                    if (
                        cell_val.year == current_day.year
                        and cell_val.month == current_day.month
                        and cell_val.day == current_day.day
                    ):
                        found_row = r
                        break

            if found_row is not None:
                sheet.cell(found_row, 3).value = info["rb"]
                sheet.cell(found_row, 4).value = info["user"]
                sheet.cell(found_row, 5).value = info["se"]
                sheet.cell(found_row, 6).value = info["lc"]
                sheet.cell(found_row, 7).value = "Scheduled"
                filled_count += 1

            current_day += timedelta(days=1)

    wb.save(excel_path)
    wb.close()
    return filled_count
