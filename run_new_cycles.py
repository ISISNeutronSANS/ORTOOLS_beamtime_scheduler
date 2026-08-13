from problem_generator import (
    generate_late_2026_problem,
    generate_early_2027_problem,
    generate_unified_2026_2027_problem
)
from scheduler_engine import solve_with_ortools

if __name__ == "__main__":
    import sys
    
    # Check arguments or run all
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"

    if mode in ("1", "late", "all"):
        print("\n" + "="*70)
        print("SOLVING FIRST CYCLE (LATE 2026) - STATIC ESTIMATE:")
        print("Range: 18 Nov 2026 to 13 Dec 2026")
        print("Maintenance Day: 2nd Dec 2026")
        print("="*70)
        tt_late = generate_late_2026_problem()
        solve_with_ortools(tt_late)

    if mode in ("2", "early", "all"):
        print("\n" + "="*70)
        print("SOLVING SECOND CYCLE (EARLY 2027) - STATIC ESTIMATE:")
        print("Range: 3 Feb 2027 to 23 Mar 2027")
        print("Maintenance Days: 17th Feb 2027 & 10th Mar 2027")
        print("="*70)
        tt_early = generate_early_2027_problem()
        solve_with_ortools(tt_early)

    if mode in ("3", "unified", "all"):
        print("\n" + "="*70)
        print("SOLVING GLOBALLY UNIFIED SCHEDULER (LATE 2026 & EARLY 2027):")
        print("Range: 18 Nov 2026 to 23 Mar 2027")
        print("Transition Gap (Dec 14 to Feb 2) absolute block-out enforced.")
        print("Dynamically optimizing placement of DR, LP, GE, SJ, GS, BH, CJ, TO...")
        print("="*70)
        tt_unified = generate_unified_2026_2027_problem()
        solve_with_ortools(tt_unified)
