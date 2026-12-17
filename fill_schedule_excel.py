"""
Solves the unified 2026-2027 problem and populates the Excel workbook safely.
Uses dynamic metadata extraction from 'Experimental Stack 2026' and automated backups.
"""

import sys
from problem_generator import generate_unified_2026_2027_problem
from scheduler_engine import solve_with_ortools
from excel_integration import export_schedule_to_excel

def main():
    excel_file = "ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx"
    if len(sys.argv) > 1:
        excel_file = sys.argv[1]

    print("Generating unified 2026-2027 problem...")
    tt = generate_unified_2026_2027_problem()

    print("Solving with OR-Tools CP-SAT...")
    solution = solve_with_ortools(
        tt,
        return_solution=True,
        recovery_window=10,
        earliness_w=1,
        gap_between_diff_env=True,
        no_weekend_setup_change=True,
    )

    if solution is None or not solution.is_feasible:
        print("Error: No feasible solution found!")
        sys.exit(1)

    print("Status:", solution.status)
    print("Objective Value:", solution.objective)

    print(f"Exporting schedule to {excel_file}...")
    filled_count = export_schedule_to_excel(excel_file, tt, solution, make_backup=True)
    print(f"Successfully populated {filled_count} scheduled days in 'Scheduling cycles'.")

if __name__ == "__main__":
    main()
