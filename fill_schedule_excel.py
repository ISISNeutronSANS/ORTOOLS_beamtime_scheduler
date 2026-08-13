import openpyxl
from datetime import date, datetime, timedelta
from problem_generator import generate_unified_2026_2027_problem
from scheduler_engine import solve_with_ortools

# 1. Solve the unified problem to get the optimal solution mapping
tt = generate_unified_2026_2027_problem()
solution = solve_with_ortools(tt, return_solution=True, recovery_window=10, earliness_w=1, gap_between_diff_env=True, no_weekend_setup_change=True)

if solution is None:
    print("Error: No solution found!")
    exit(1)

print("Status: Unified schedule solved successfully!")
print("Objective Value:", solution.get("objective"))

# 2. Map of user groups to their exact attributes from Excel sheet
metadata = {
    "BT": {"rb": 2510575, "user": "BT", "se": "SC", "lc": "NM"},
    "WS_Linkam": {"rb": 2520443, "user": "WS", "se": "Linkam", "lc": "NM/DAV"},
    "SA": {"rb": 2610613, "user": "SA", "se": "levitator", "lc": "LC"},
    "DR": {"rb": 2610677, "user": "DR", "se": "SC", "lc": "RD"},
    "AD": {"rb": 2620019, "user": "AD", "se": "Rheometer", "lc": "JD"},
    "GE": {"rb": 2620191, "user": "GE", "se": "Rheometer", "lc": "NM"},
    "SE": {"rb": 2620220, "user": "SE", "se": "SC", "lc": "LC"},
    "CY": {"rb": 2620272, "user": "CY", "se": "E-Magnet sample changer", "lc": "DH"},
    "WS_Rheometer": {"rb": 2620282, "user": "WS", "se": "Rheometer", "lc": "NM"},
    "LP": {"rb": 2620291, "user": "LP", "se": "SC", "lc": "None"},
    "SJ": {"rb": 2620354, "user": "SJ", "se": "SC", "lc": "JD"},
    "GS": {"rb": 2620382, "user": "GS", "se": "HTS", "lc": "DH"},
    "CS": {"rb": 2620475, "user": "CS", "se": "7T", "lc": "DAV"},
    "MM": {"rb": "2620596+2620714", "user": "MM", "se": "7T", "lc": ""},
    "BH": {"rb": 2620769, "user": "BH", "se": "DLS set up", "lc": "JD/NM"},
    "CJ": {"rb": 2620791, "user": "CJ", "se": "Acustic Levitator", "lc": "NM"},
    "FJ": {"rb": 2620890, "user": "FJ", "se": "SC", "lc": "JD"},
    "TO": {"rb": 2620904, "user": "TO", "se": "Linkam", "lc": "LC"},
    "Maintenance Day": {"rb": "Maintenance", "user": "Maintenance Day", "se": "None", "lc": "SANS"}
}

# 3. Load the workbook (data_only=False so we keep formulas in other sheets/cells if any!)
excel_file = "ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx"
wb = openpyxl.load_workbook(excel_file, data_only=False)
sheet = wb['Scheduling cycles']

# 4. Fill in the schedule day-by-day
print("Filling in schedules...")
filled_rows_count = 0

for bt in tt.beamtime_list:
    sol = solution.get(bt.id)
    if sol is None or sol["start"] is None:
        print(f"Warning: Beamtime {bt.id} ({bt.user_group}) was not scheduled!")
        continue
    
    start_ts = sol["start"]
    end_ts = sol["end"]
    
    # Extract metadata attributes
    info = metadata.get(bt.user_group, {"rb": "", "user": bt.user_group, "se": bt.environment, "lc": bt.local_contact})
    
    # Iterate through all scheduled days for this beamtime
    current_day = start_ts.day
    while current_day <= end_ts.day:
        # Search for matching row in Column A of the sheet
        found_row = None
        for r in range(1, sheet.max_row + 1):
            cell_val = sheet.cell(r, 1).value
            if isinstance(cell_val, (datetime, date)):
                if (cell_val.year == current_day.year and 
                    cell_val.month == current_day.month and 
                    cell_val.day == current_day.day):
                    found_row = r
                    break
        
        if found_row is not None:
            # Write attributes
            sheet.cell(found_row, 3).value = info["rb"]     # Column C: RB
            sheet.cell(found_row, 4).value = info["user"]   # Column D: User
            sheet.cell(found_row, 5).value = info["se"]     # Column E: SE
            sheet.cell(found_row, 6).value = info["lc"]     # Column F: LC
            sheet.cell(found_row, 7).value = "Scheduled"     # Column G: Notes
            filled_rows_count += 1
            print(f"  Row {found_row:02d} ({current_day}): Filled with {info['user']} ({info['rb']})")
        else:
            print(f"  Warning: No row found for date {current_day}!")
            
        current_day += timedelta(days=1)

# 5. Save the updated workbook
wb.save(excel_file)
print(f"Saved update! Filled {filled_rows_count} total days in sheet 'Scheduling cycles'.")
