"""
Automated headless tests for PyQt Desktop Application components.
"""

from __future__ import annotations
import sys
import os
from datetime import date
import pytest

try:
    from PyQt5.QtWidgets import QApplication
except ImportError:
    try:
        from PyQt6.QtWidgets import QApplication
    except ImportError:
        from PySide6.QtWidgets import QApplication

from domain import Timeslot, Instrument, Beamtime, TimeTable, ScheduleResult
from gui.model import SchedulerGUIModel, ProposalItem
from gui.widgets.calendar_view import CalendarScheduleWidget
from gui.widgets.list_view import ListScheduleWidget
from gui.main_window import SchedulerMainWindow


EXCEL_FILE = "ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx"


@pytest.fixture(scope="session")
def qapp():
    """Provides a headless QApplication instance for GUI tests."""
    app = QApplication.instance()
    if app is None:
        # Use offscreen platform plugin for headless environments
        app = QApplication(["pytest_gui", "-platform", "offscreen"])
    return app


def test_gui_model_load_proposals():
    """Verify that GUI model loads proposals from Excel and populates ProposalItems."""
    model = SchedulerGUIModel()
    count = model.load_proposals_from_excel(EXCEL_FILE)
    assert count == 18, f"Expected 18 proposals, got {count}"
    assert len(model.proposals) == 18

    # Verify first proposal
    bt_item = next(p for p in model.proposals if p.user_group == "BT")
    assert bt_item.rb_number == "2510575"
    assert bt_item.environment == "SC"
    assert bt_item.local_contact == "NM"
    assert bt_item.duration_days == 3
    assert bt_item.enabled is True


def test_gui_model_build_timetable():
    """Verify that GUI model constructs a valid domain TimeTable with periods and maintenance."""
    model = SchedulerGUIModel()
    model.load_proposals_from_excel(EXCEL_FILE)

    start_d = date(2026, 11, 18)
    end_d = date(2026, 12, 13)
    maint_d = [date(2026, 12, 2)]

    tt = model.build_timetable(start_d, end_d, maint_d)
    assert len(tt.timeslot_list) == 26  # Nov 18 to Dec 13 inclusive
    assert len(tt.instrument_list) == 1
    assert tt.instrument_list[0].name == "ZOOM"

    # 18 user proposals + 1 maintenance day = 19 beamtimes
    assert len(tt.beamtime_list) == 19
    maint_bt = next(bt for bt in tt.beamtime_list if bt.user_group == "Maintenance Day")
    assert maint_bt.is_maintenance is True


def test_calendar_widget_headless(qapp):
    """Verify that CalendarScheduleWidget renders scheduled assignments correctly."""
    cal_widget = CalendarScheduleWidget()

    inst = Instrument(1, "ZOOM")
    ts1 = Timeslot(0, date(2026, 11, 18))
    ts2 = Timeslot(1, date(2026, 11, 19))
    bt = Beamtime(1, "SC", "NM", "BT", inst, duration_days=2)
    tt = TimeTable([], [ts1, ts2], [inst], [bt])

    sol_dict = {1: {"start": ts1, "end": ts2}}
    sol = ScheduleResult(sol_dict, objective=10.0, status="OPTIMAL")

    cal_widget.set_schedule(tt, sol)
    assert date(2026, 11, 18) in cal_widget.schedule_by_date
    assert date(2026, 11, 19) in cal_widget.schedule_by_date
    assert len(cal_widget.schedule_by_date[date(2026, 11, 18)]) == 1
    assert cal_widget.schedule_by_date[date(2026, 11, 18)][0]["user"] == "BT"

    # Test month navigation
    init_month = cal_widget.current_month
    cal_widget._next_month()
    assert cal_widget.current_month != init_month
    cal_widget._prev_month()
    assert cal_widget.current_month == init_month


def test_list_widget_headless(qapp):
    """Verify that ListScheduleWidget populates rows and responds to text filtering."""
    list_widget = ListScheduleWidget()

    inst = Instrument(1, "ZOOM")
    ts1 = Timeslot(0, date(2026, 11, 18))
    ts2 = Timeslot(1, date(2026, 11, 19))
    bt1 = Beamtime(1, "SC", "NM", "BT", inst, duration_days=1)
    bt2 = Beamtime(2, "7T", "DAV", "CS", inst, duration_days=1)
    tt = TimeTable([], [ts1, ts2], [inst], [bt1, bt2])

    sol_dict = {
        1: {"start": ts1, "end": ts1},
        2: {"start": ts2, "end": ts2},
    }
    sol = ScheduleResult(sol_dict, objective=0.0, status="OPTIMAL")
    meta = {"BT": {"rb": "2510575"}, "CS": {"rb": "2620475"}}

    list_widget.set_schedule(tt, sol, meta)
    assert list_widget.table.rowCount() == 2

    # Test filtering
    list_widget._apply_filter("BT")
    assert list_widget.table.rowCount() == 1
    list_widget._apply_filter("")
    assert list_widget.table.rowCount() == 2


def test_main_window_headless_initialization(qapp):
    """Verify that SchedulerMainWindow initializes all components and loads default workbook."""
    win = SchedulerMainWindow()
    assert win.model.current_excel_path is not None
    assert len(win.model.proposals) == 18
    assert win.proposals_table.rowCount() == 18
    assert win.proposals_table.columnCount() == 8
    assert len([p for p in win.model.proposals if p.unavailable_dates]) > 0
    assert win.tabs.count() == 3
    assert win.start_date_edit.date().isValid()
    assert win.end_date_edit.date().isValid()
