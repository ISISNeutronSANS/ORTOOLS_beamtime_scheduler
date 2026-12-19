"""
Excel Integration Pipeline for OR-Tools Beamtime Scheduler.

Provides:
1. Dynamic proposal and metadata extraction from 'Experimental Stack 2026' sheet.
2. Safe schedule export to 'Scheduling cycles' sheet with automatic timestamped backups.
"""

from __future__ import annotations
import os
import re
import shutil
from datetime import date, datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
import openpyxl

from domain import TimeTable


def parse_single_date_token(token: str) -> Optional[Tuple[date, date]]:
    """
    Parses a single date or date interval string into a (start_date, end_date) tuple.
    
    Supported formats:
    - Single day: '12/12/2026' or '2026-12-12'
    - Short interval: '12-18/12/2026' or '08-10/12/2026'
    - Full interval: '25/11/2026-04/12/2026' or '25/11/2026 - 04/12/2026'
    - Cross-month interval: '25/11-04/12/2026' or '25/11 - 04/12/2026'
    - ISO interval: '2026-12-12 - 2026-12-18' or '2026-12-12 to 2026-12-18'
    """
    token = token.strip()
    if not token:
        return None

    # 1. Full date range: DD/MM/YYYY - DD/MM/YYYY
    m = re.match(
        r"^(\d{1,2})/(\d{1,2})/(\d{4})\s*(?:[-–—]|to)\s*(\d{1,2})/(\d{1,2})/(\d{4})$",
        token,
        re.IGNORECASE,
    )
    if m:
        d1, m1, y1, d2, m2, y2 = map(int, m.groups())
        s, e = date(y1, m1, d1), date(y2, m2, d2)
        return (min(s, e), max(s, e))

    # 2. Cross-month range: DD/MM - DD/MM/YYYY
    m = re.match(
        r"^(\d{1,2})/(\d{1,2})\s*(?:[-–—]|to)\s*(\d{1,2})/(\d{1,2})/(\d{4})$",
        token,
        re.IGNORECASE,
    )
    if m:
        d1, m1, d2, m2, y = map(int, m.groups())
        s, e = date(y, m1, d1), date(y, m2, d2)
        return (min(s, e), max(s, e))

    # 3. Same-month range: DD-DD/MM/YYYY
    m = re.match(
        r"^(\d{1,2})\s*(?:[-–—]|to)\s*(\d{1,2})/(\d{1,2})/(\d{4})$",
        token,
        re.IGNORECASE,
    )
    if m:
        d1, d2, mth, y = map(int, m.groups())
        s, e = date(y, mth, d1), date(y, mth, d2)
        return (min(s, e), max(s, e))

    # 4. ISO full range: YYYY-MM-DD - YYYY-MM-DD
    m = re.match(
        r"^(\d{4})-(\d{1,2})-(\d{1,2})\s*(?:[-–—]|to)\s*(\d{4})-(\d{1,2})-(\d{1,2})$",
        token,
        re.IGNORECASE,
    )
    if m:
        y1, m1, d1, y2, m2, d2 = map(int, m.groups())
        s, e = date(y1, m1, d1), date(y2, m2, d2)
        return (min(s, e), max(s, e))

    # 5. Single date: DD/MM/YYYY
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", token)
    if m:
        d, mth, y = map(int, m.groups())
        dt = date(y, mth, d)
        return (dt, dt)

    # 6. Single date: YYYY-MM-DD
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", token)
    if m:
        y, mth, d = map(int, m.groups())
        dt = date(y, mth, d)
        return (dt, dt)

    return None


def parse_date_intervals(raw_val: Any) -> List[Tuple[date, date]]:
    """
    Parses a raw cell value into a list of (start_date, end_date) tuples.
    Can accept a string with comma/semicolon/newline-separated intervals,
    or directly an openpyxl date/datetime object.
    """
    if raw_val is None:
        return []

    if isinstance(raw_val, datetime):
        d = raw_val.date()
        return [(d, d)]

    if isinstance(raw_val, date):
        return [(raw_val, raw_val)]

    s_val = str(raw_val).strip()
    if not s_val:
        return []

    intervals: List[Tuple[date, date]] = []
    tokens = re.split(r"[,;\n]+", s_val)
    for tok in tokens:
        res = parse_single_date_token(tok)
        if res is not None:
            intervals.append(res)

    return intervals


def format_date_intervals(intervals: List[Tuple[date, date]]) -> str:
    """
    Formats a list of (start_date, end_date) tuples into a human-readable,
    standardized string representation. E.g.:
    - Single day: '12/12/2026'
    - Single interval in same month: '12-18/12/2026'
    - Interval spanning months: '25/11/2026-04/12/2026'
    - Multiple entries: comma-separated
    """
    parts = []
    for start, end in intervals:
        if start == end:
            parts.append(f"{start.day:02d}/{start.month:02d}/{start.year:04d}")
        elif start.month == end.month and start.year == end.year:
            parts.append(f"{start.day:02d}-{end.day:02d}/{start.month:02d}/{start.year:04d}")
        elif start.year == end.year:
            parts.append(f"{start.day:02d}/{start.month:02d}-{end.day:02d}/{end.month:02d}/{start.year:04d}")
        else:
            parts.append(f"{start.day:02d}/{start.month:02d}/{start.year:04d}-{end.day:02d}/{end.month:02d}/{end.year:04d}")
    return ", ".join(parts)


def load_experiment_metadata(excel_path: str) -> Dict[str, Dict[str, Any]]:
    """
    Extracts proposal metadata directly from the 'Experimental Stack 2026' sheet.
    
    Dynamically maps columns for Local Contact, RB Number, User, Unavailability,
    Preferred Dates, Days, and Sample Environment.
    
    Returns a dictionary mapping lookup keys (user group acronym and disambiguated
    keys like 'WS_Linkam' / 'WS_Rheometer') to metadata records:
    {
        'rb': proposal RB number,
        'user': user group code,
        'se': sample environment,
        'lc': local contact,
        'days': requested days,
        'unavailability_raw': raw text from Unavailability column,
        'preferred_dates_raw': raw text from Preferred dates column,
        'unavailable_intervals': list of (start_date, end_date) tuples,
        'preferred_intervals': list of (start_date, end_date) tuples,
        'dates_raw': raw date notes from sheet (for backward compatibility)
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
    
    # Pre-populate Maintenance Day and Catch up Day
    metadata_map["Maintenance Day"] = {
        "rb": "Maintenance",
        "user": "Maintenance Day",
        "se": "None",
        "lc": "SANS",
        "days": 1,
        "unavailability_raw": "",
        "preferred_dates_raw": "",
        "unavailable_intervals": [],
        "preferred_intervals": [],
        "dates_raw": "Facility maintenance",
    }
    metadata_map["Catch up Day"] = {
        "rb": "Catch-up",
        "user": "Catch up Day",
        "se": "None",
        "lc": "SANS",
        "days": 1,
        "unavailability_raw": "",
        "preferred_dates_raw": "",
        "unavailable_intervals": [],
        "preferred_intervals": [],
        "dates_raw": "Catch-up recovery",
    }

    # Dynamic header detection from row 2
    header_col_map: Dict[str, int] = {}
    for c in range(1, sheet.max_column + 1):
        v = sheet.cell(2, c).value
        if v is not None:
            norm = str(v).strip().lower()
            if "local" in norm or norm == "lc":
                header_col_map["lc"] = c
            elif "rb" in norm:
                header_col_map["rb"] = c
            elif "user" in norm:
                header_col_map["user"] = c
            elif "unavail" in norm or "impossible" in norm:
                header_col_map["unavail"] = c
            elif "prefer" in norm and "impossible" not in norm:
                header_col_map["pref"] = c
            elif "prefer" in norm and "impossible" in norm:
                header_col_map["legacy_dates"] = c
            elif "day" in norm or "duration" in norm:
                header_col_map["days"] = c
            elif "environment" in norm or "se" in norm or "sample" in norm:
                header_col_map["se"] = c

    col_lc = header_col_map.get("lc", 1)
    col_rb = header_col_map.get("rb", 2)
    col_user = header_col_map.get("user", 3)

    if "unavail" in header_col_map and "pref" in header_col_map:
        col_unavail = header_col_map["unavail"]
        col_pref = header_col_map["pref"]
        col_days = header_col_map.get("days", 6)
        col_se = header_col_map.get("se", 7)
    elif "legacy_dates" in header_col_map:
        col_unavail = header_col_map["legacy_dates"]
        col_pref = None
        col_days = header_col_map.get("days", 5)
        col_se = header_col_map.get("se", 6)
    else:
        # Positional fallback
        if sheet.max_column >= 7:
            col_unavail = 4
            col_pref = 5
            col_days = 6
            col_se = 7
        else:
            col_unavail = 4
            col_pref = None
            col_days = 5
            col_se = 6

    user_counts: Dict[str, int] = {}

    for r in range(3, sheet.max_row + 1):
        raw_lc = sheet.cell(r, col_lc).value
        raw_rb = sheet.cell(r, col_rb).value
        raw_user = sheet.cell(r, col_user).value
        raw_unavail = sheet.cell(r, col_unavail).value if col_unavail else None
        raw_pref = sheet.cell(r, col_pref).value if col_pref else None
        raw_days = sheet.cell(r, col_days).value
        raw_se = sheet.cell(r, col_se).value

        if raw_rb is not None and raw_user is not None:
            user = str(raw_user).strip()
            se = str(raw_se).strip() if raw_se is not None else "None"
            lc = str(raw_lc).strip() if raw_lc is not None else "None"
            days = int(raw_days) if raw_days is not None else 1
            rb = raw_rb if isinstance(raw_rb, (int, str)) else str(raw_rb)

            unavail_str = str(raw_unavail).strip() if raw_unavail is not None else ""
            pref_str = str(raw_pref).strip() if raw_pref is not None else ""

            unavail_intervals = parse_date_intervals(raw_unavail)
            pref_intervals = parse_date_intervals(raw_pref)

            record = {
                "rb": rb,
                "user": user,
                "se": se,
                "lc": lc,
                "days": days,
                "unavailability_raw": unavail_str,
                "preferred_dates_raw": pref_str,
                "unavailable_intervals": unavail_intervals,
                "preferred_intervals": pref_intervals,
                "dates_raw": unavail_str if unavail_str else pref_str,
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
