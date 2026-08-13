# Wrapper for Autumn 2026 Zoom Scheduler (maintained for backwards compatibility)
from domain import (
    Timeslot, Instrument, Beamtime, Availability, AvailabilityType,
    TimeTable, create_availability_list
)
from problem_generator import generate_autumn_2026_problem

def solve_with_ortools(tt: TimeTable, return_solution: bool = False):
    """
    Autumn 2026 ZOOM specific solver wrapper.
    Delegates to the unified scheduler engine with customized Autumn weights.
    """
    import scheduler_engine
    return scheduler_engine.solve_with_ortools(
        tt,
        return_solution=return_solution,
        unsched_penalty=10,
        weekend_start_penalty=100,
        med_w=1,
        soft_w=1
    )

def generate_problem() -> TimeTable:
    """
    Autumn 2026 ZOOM Problem Generator (Legacy Wrapper).
    Isolates the actual problem configuration to problem_generator.py.
    """
    return generate_autumn_2026_problem()

if __name__ == "__main__":
    # Solves Autumn 2026 problem using specified Autumn parameters
    tt = generate_problem()
    solve_with_ortools(tt)
