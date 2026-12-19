"""
GUI State Model and Background Solver Worker for OR-Tools Beamtime Scheduler.
"""

from __future__ import annotations
import os
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple, Any

try:
    from PyQt5.QtCore import QObject, pyqtSignal, QThread
except ImportError:
    try:
        from PyQt6.QtCore import QObject, pyqtSignal, QThread
    except ImportError:
        from PySide6.QtCore import QObject, Signal as pyqtSignal, QThread

from domain import (
    Timeslot,
    Instrument,
    Beamtime,
    Availability,
    AvailabilityType,
    TimeTable,
    ScheduleResult,
)
from scheduler_engine import solve_with_ortools
from excel_integration import load_experiment_metadata, export_schedule_to_excel


@dataclass
class ProposalItem:
    """Represents an experiment proposal configured in the GUI."""
    id: int
    user_group: str
    rb_number: str
    environment: str
    local_contact: str
    duration_days: int
    enabled: bool = True
    is_maintenance: bool = False
    notes: str = ""
    unavailable_dates: List[Tuple[date, date]] = field(default_factory=list)
    preferred_dates: List[Tuple[date, date]] = field(default_factory=list)


class SolverWorker(QThread):
    """Background worker thread to run CP-SAT solving without blocking the GUI."""
    finished_with_result = pyqtSignal(object)  # Emits ScheduleResult
    failed_with_error = pyqtSignal(str)

    def __init__(
        self,
        timetable: TimeTable,
        solver_options: Dict[str, Any],
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.timetable = timetable
        self.options = solver_options

    def run(self):
        try:
            result = solve_with_ortools(
                self.timetable,
                return_solution=True,
                unsched_penalty=self.options.get("unsched_penalty", 1000),
                weekend_start_penalty=self.options.get("weekend_start_penalty", 0),
                med_w=self.options.get("med_w", 10),
                soft_w=self.options.get("soft_w", 1),
                recovery_window=self.options.get("recovery_window", 0),
                earliness_w=self.options.get("earliness_w", 0),
                gap_between_diff_env=self.options.get("gap_between_diff_env", False),
                no_weekend_setup_change=self.options.get("no_weekend_setup_change", False),
            )
            if result is None or not getattr(result, "is_feasible", False):
                self.failed_with_error.emit("The schedule is infeasible under current constraints.")
            else:
                self.finished_with_result.emit(result)
        except Exception as ex:
            self.failed_with_error.emit(str(ex))


class SchedulerGUIModel(QObject):
    """Manages application data, configuration state, and coordination with solver/excel."""
    proposals_loaded = pyqtSignal()
    solve_started = pyqtSignal()
    solve_completed = pyqtSignal(object)
    solve_failed = pyqtSignal(str)
    export_completed = pyqtSignal(int)
    export_failed = pyqtSignal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.proposals: List[ProposalItem] = []
        self.instrument_name: str = "ZOOM"
        self.current_excel_path: Optional[str] = None
        self.current_solution: Optional[ScheduleResult] = None
        self.current_timetable: Optional[TimeTable] = None
        self._worker: Optional[SolverWorker] = None

    def load_proposals_from_excel(self, excel_path: str) -> int:
        """Loads proposals from Excel 'Experimental Stack 2026' into ProposalItems."""
        if not os.path.exists(excel_path):
            raise FileNotFoundError(f"File not found: {excel_path}")

        metadata_map = load_experiment_metadata(excel_path)
        self.current_excel_path = excel_path
        self.proposals.clear()

        pid = 1
        seen_rbs = set()
        for key, rec in metadata_map.items():
            rb = str(rec["rb"])
            # Skip synthetic maintenance records and duplicate compound keys
            if rb in ("Maintenance", "Catch-up") or rb in seen_rbs:
                continue
            seen_rbs.add(rb)

            item = ProposalItem(
                id=pid,
                user_group=rec["user"],
                rb_number=rb,
                environment=rec["se"],
                local_contact=rec["lc"],
                duration_days=rec["days"],
                enabled=True,
                is_maintenance=False,
                notes=rec.get("unavailability_raw", "") or rec.get("dates_raw", ""),
                unavailable_dates=list(rec.get("unavailable_intervals", [])),
                preferred_dates=list(rec.get("preferred_intervals", [])),
            )
            self.proposals.append(item)
            pid += 1

        self.proposals_loaded.emit()
        return len(self.proposals)

    def build_timetable(
        self,
        start_date: date,
        end_date: date,
        maintenance_dates: Optional[List[date]] = None,
    ) -> TimeTable:
        """Constructs a TimeTable domain object from active proposals and cycle dates."""
        if start_date > end_date:
            raise ValueError("Cycle start date must be before or equal to end date.")

        # Build timeslots
        timeslots: List[Timeslot] = []
        curr = start_date
        tid = 0
        while curr <= end_date:
            timeslots.append(Timeslot(tid, curr))
            tid += 1
            curr += timedelta(days=1)

        inst = Instrument(1, self.instrument_name)
        instrument_list = [inst]

        # Build beamtime list from enabled proposals
        beamtime_list: List[Beamtime] = []
        for prop in self.proposals:
            if not prop.enabled:
                continue
            bt = Beamtime(
                id=prop.id,
                environment=prop.environment,
                local_contact=prop.local_contact,
                user_group=prop.user_group,
                instrument=inst,
                duration_days=prop.duration_days,
                is_maintenance=prop.is_maintenance,
            )
            beamtime_list.append(bt)

        # Add maintenance days as 1-day beamtimes
        availability_list: List[Availability] = []
        if maintenance_dates:
            mid_start = max([p.id for p in self.proposals], default=0) + 1
            for m_idx, m_date in enumerate(sorted(maintenance_dates)):
                m_bt = Beamtime(
                    id=mid_start + m_idx,
                    environment="None",
                    local_contact="SANS",
                    user_group="Maintenance Day",
                    instrument=inst,
                    duration_days=1,
                    is_maintenance=True,
                )
                beamtime_list.append(m_bt)

                # Restrict maintenance beamtime strictly to its assigned calendar date
                # by making all days except m_date unavailable for this maintenance group
                if m_date > start_date:
                    av_before = Availability(
                        "Maintenance Day",
                        start_date,
                        m_date - timedelta(days=1),
                        AvailabilityType.UNAVAILABLE,
                    )
                    availability_list.append(av_before)
                if m_date < end_date:
                    av_after = Availability(
                        "Maintenance Day",
                        m_date + timedelta(days=1),
                        end_date,
                        AvailabilityType.UNAVAILABLE,
                    )
                    availability_list.append(av_after)

        # Add unavailabilities from active proposals
        for prop in self.proposals:
            if not prop.enabled:
                continue
            for unav_start, unav_end in prop.unavailable_dates:
                av = Availability(
                    prop.user_group,
                    unav_start,
                    unav_end,
                    AvailabilityType.UNAVAILABLE,
                )
                availability_list.append(av)
            for pref_start, pref_end in prop.preferred_dates:
                av = Availability(
                    prop.user_group,
                    pref_start,
                    pref_end,
                    AvailabilityType.PREFERRED,
                )
                availability_list.append(av)

        tt = TimeTable(availability_list, timeslots, instrument_list, beamtime_list)
        self.current_timetable = tt
        return tt

    def start_solve(self, timetable: TimeTable, solver_options: Dict[str, Any]):
        """Runs the solver in a background QThread."""
        self.solve_started.emit()
        self._worker = SolverWorker(timetable, solver_options)
        self._worker.finished_with_result.connect(self._on_solve_finished)
        self._worker.failed_with_error.connect(self._on_solve_failed)
        self._worker.start()

    def _on_solve_finished(self, result: ScheduleResult):
        self.current_solution = result
        self.solve_completed.emit(result)

    def _on_solve_failed(self, error_msg: str):
        self.solve_failed.emit(error_msg)

    def export_to_excel(self, destination_path: Optional[str] = None) -> int:
        """Exports the active schedule back into the Excel file."""
        target_file = destination_path or self.current_excel_path
        if not target_file:
            raise ValueError("No Excel file path specified for export.")
        if self.current_timetable is None or self.current_solution is None:
            raise ValueError("No active schedule to export.")

        try:
            filled = export_schedule_to_excel(
                target_file,
                self.current_timetable,
                self.current_solution,
                make_backup=True,
            )
            self.export_completed.emit(filled)
            return filled
        except Exception as ex:
            self.export_failed.emit(str(ex))
            raise
