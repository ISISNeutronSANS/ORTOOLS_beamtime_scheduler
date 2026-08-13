# Wrapper for Summer 2026 Zoom Scheduler (maintained for backwards compatibility)
from domain import (
    Timeslot, Instrument, Beamtime, Availability, AvailabilityType,
    TimeTable, create_availability_list
)
from scheduler_engine import solve_with_ortools
from problem_generator import generate_summer_2026_problem

def generate_problem() -> TimeTable:
    """
    Summer 2026 ZOOM Problem Generator (Legacy Wrapper).
    Isolates the actual problem configuration to problem_generator.py.
    """
    return generate_summer_2026_problem()

if __name__ == "__main__":
    # Solves Summer 2026 problem using standard default Summer weights
    tt = generate_problem()
    solve_with_ortools(tt)
