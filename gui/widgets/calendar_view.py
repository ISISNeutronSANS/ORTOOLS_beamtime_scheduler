"""
Interactive Calendar View Widget for Beamtime Schedules.
"""

from __future__ import annotations
import calendar
from datetime import date, timedelta
from typing import Dict, List, Optional, Any

try:
    from PyQt5.QtCore import Qt, QDate
    from PyQt5.QtGui import QFont, QColor
    from PyQt5.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
        QPushButton, QFrame, QScrollArea, QSizePolicy
    )
except ImportError:
    try:
        from PyQt6.QtCore import Qt, QDate
        from PyQt6.QtGui import QFont, QColor
        from PyQt6.QtWidgets import (
            QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
            QPushButton, QFrame, QScrollArea, QSizePolicy
        )
    except ImportError:
        from PySide6.QtCore import Qt, QDate
        from PySide6.QtGui import QFont, QColor
        from PySide6.QtWidgets import (
            QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
            QPushButton, QFrame, QScrollArea, QSizePolicy
        )

from domain import TimeTable, ScheduleResult


# Color palette mapped by sample environment
ENV_PALETTES: Dict[str, Dict[str, str]] = {
    "SC": {"bg": "#ecfdf5", "border": "#10b981", "text": "#065f46"},
    "7T": {"bg": "#f5f3ff", "border": "#8b5cf6", "text": "#5b21b6"},
    "Rheometer": {"bg": "#fffbeb", "border": "#f59e0b", "text": "#92400e"},
    "Linkam": {"bg": "#f0f9ff", "border": "#0ea5e9", "text": "#0369a1"},
    "levitator": {"bg": "#fff1f2", "border": "#f43f5e", "text": "#9f1239"},
    "Acustic Levitator": {"bg": "#fff1f2", "border": "#f43f5e", "text": "#9f1239"},
    "HTS": {"bg": "#f0fdfa", "border": "#14b8a6", "text": "#115e59"},
    "HTS_cryostat": {"bg": "#f0fdfa", "border": "#14b8a6", "text": "#115e59"},
    "DLS set up": {"bg": "#fdf4ff", "border": "#d946ef", "text": "#86198f"},
    "E-Magnet sample changer": {"bg": "#fefce8", "border": "#eab308", "text": "#713f12"},
    "Bioreactor": {"bg": "#ecfeff", "border": "#06b6d4", "text": "#155e75"},
    "Gel SC": {"bg": "#f1f5f9", "border": "#64748b", "text": "#334155"},
    "EC cell": {"bg": "#fef2f2", "border": "#ef4444", "text": "#991b1b"},
    "Maintenance Day": {"bg": "#f1f5f9", "border": "#94a3b8", "text": "#475569"},
    "None": {"bg": "#f8fafc", "border": "#cbd5e1", "text": "#64748b"},
}

DEFAULT_PALETTE = {"bg": "#f8fafc", "border": "#94a3b8", "text": "#334155"}


class CalendarScheduleWidget(QWidget):
    """
    Renders a month-by-month calendar view of beamtime allocations.
    Displays scheduled user proposals as colored badges with environment and staff tags.
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.current_year: int = date.today().year
        self.current_month: int = date.today().month
        self.schedule_by_date: Dict[date, List[Dict[str, Any]]] = {}

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # Header bar: Month Navigation
        nav_layout = QHBoxLayout()
        self.prev_btn = QPushButton("◀ Previous Month")
        self.prev_btn.clicked.connect(self._prev_month)
        self.prev_btn.setStyleSheet("padding: 5px 12px; font-weight: bold;")

        self.month_label = QLabel()
        self.month_label.setAlignment(Qt.AlignmentFlag.AlignCenter if hasattr(Qt, "AlignmentFlag") else Qt.AlignCenter)
        self.month_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #1e293b;")

        self.next_btn = QPushButton("Next Month ▶")
        self.next_btn.clicked.connect(self._next_month)
        self.next_btn.setStyleSheet("padding: 5px 12px; font-weight: bold;")

        nav_layout.addWidget(self.prev_btn)
        nav_layout.addStretch()
        nav_layout.addWidget(self.month_label)
        nav_layout.addStretch()
        nav_layout.addWidget(self.next_btn)
        main_layout.addLayout(nav_layout)

        # Weekdays header row (Monday - Sunday)
        header_grid = QGridLayout()
        header_grid.setSpacing(4)
        weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        for col, wday in enumerate(weekdays):
            lbl = QLabel(wday)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter if hasattr(Qt, "AlignmentFlag") else Qt.AlignCenter)
            is_we = col >= 5
            bg = "#e2e8f0" if is_we else "#f1f5f9"
            color = "#0f172a" if is_we else "#475569"
            lbl.setStyleSheet(f"background-color: {bg}; color: {color}; font-weight: bold; padding: 6px; border-radius: 4px;")
            header_grid.addWidget(lbl, 0, col)
        main_layout.addLayout(header_grid)

        # Scrollable calendar grid
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(4)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self.grid_container)
        scroll_area.setStyleSheet("QScrollArea { border: 1px solid #cbd5e1; border-radius: 6px; background: white; }")
        main_layout.addWidget(scroll_area)

        self._render_month()

    def set_schedule(self, timetable: TimeTable, solution: ScheduleResult):
        """Processes a solved schedule into a per-date mapping and updates the view."""
        self.schedule_by_date.clear()
        earliest_date: Optional[date] = None

        for bt in timetable.beamtime_list:
            sol_entry = solution.get(bt.id)
            if not sol_entry or not sol_entry.get("start"):
                continue

            start_ts = sol_entry["start"]
            end_ts = sol_entry["end"]
            curr = start_ts.day
            if earliest_date is None or curr < earliest_date:
                earliest_date = curr

            while curr <= end_ts.day:
                rec = {
                    "id": bt.id,
                    "user": bt.user_group,
                    "se": bt.environment,
                    "lc": bt.local_contact,
                    "is_maintenance": getattr(bt, "is_maintenance", False) or bt.user_group == "Maintenance Day",
                    "start": start_ts.day,
                    "end": end_ts.day,
                    "dur": bt.duration_days,
                }
                self.schedule_by_date.setdefault(curr, []).append(rec)
                curr += timedelta(days=1)

        # Navigate to the first month of the solved schedule
        if earliest_date:
            self.current_year = earliest_date.year
            self.current_month = earliest_date.month

        self._render_month()

    def _prev_month(self):
        if self.current_month == 1:
            self.current_month = 12
            self.current_year -= 1
        else:
            self.current_month -= 1
        self._render_month()

    def _next_month(self):
        if self.current_month == 12:
            self.current_month = 1
            self.current_year += 1
        else:
            self.current_month += 1
        self._render_month()

    def _clear_grid(self):
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _render_month(self):
        self._clear_grid()
        month_name = calendar.month_name[self.current_month]
        self.month_label.setText(f"{month_name} {self.current_year}")

        cal = calendar.Calendar(firstweekday=0)  # Monday first
        month_dates = list(cal.itermonthdates(self.current_year, self.current_month))

        for idx, day_date in enumerate(month_dates):
            row = idx // 7
            col = idx % 7

            cell_frame = QFrame()
            cell_frame.setMinimumSize(110, 95)
            cell_frame.setSizePolicy(QSizePolicy.Policy.Expanding if hasattr(QSizePolicy, "Policy") else QSizePolicy.Expanding,
                                     QSizePolicy.Policy.Expanding if hasattr(QSizePolicy, "Policy") else QSizePolicy.Expanding)

            is_current_month = (day_date.month == self.current_month)
            is_weekend = (col >= 5)

            # Styling for day cell background
            if is_current_month:
                bg_color = "#f8fafc" if is_weekend else "#ffffff"
                border_color = "#cbd5e1"
            else:
                bg_color = "#f1f5f9"
                border_color = "#e2e8f0"

            cell_frame.setStyleSheet(
                f"QFrame {{ background-color: {bg_color}; border: 1px solid {border_color}; border-radius: 4px; }}"
            )

            cell_layout = QVBoxLayout(cell_frame)
            cell_layout.setContentsMargins(4, 4, 4, 4)
            cell_layout.setSpacing(2)

            # Day number label
            day_num_lbl = QLabel(str(day_date.day))
            day_num_lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight if hasattr(Qt, "AlignmentFlag") else Qt.AlignTop | Qt.AlignRight)
            num_color = "#1e293b" if is_current_month else "#94a3b8"
            day_num_lbl.setStyleSheet(f"color: {num_color}; font-size: 11px; font-weight: bold; background: transparent; border: none;")
            cell_layout.addWidget(day_num_lbl)

            # Render scheduled beamtimes on this day
            events = self.schedule_by_date.get(day_date, [])
            for ev in events:
                badge = QFrame()
                badge_layout = QVBoxLayout(badge)
                badge_layout.setContentsMargins(3, 2, 3, 2)
                badge_layout.setSpacing(1)

                palette = ENV_PALETTES.get(ev["se"], DEFAULT_PALETTE)
                badge.setStyleSheet(
                    f"QFrame {{ background-color: {palette['bg']}; border: 1px solid {palette['border']}; border-radius: 3px; }}"
                )

                # Experiment title
                title_lbl = QLabel(f"<b>{ev['user']}</b> ({ev['se']})")
                title_lbl.setStyleSheet(f"color: {palette['text']}; font-size: 10px; background: transparent; border: none;")
                badge_layout.addWidget(title_lbl)

                # Staff contact label
                lc_lbl = QLabel(f"Staff: {ev['lc']}")
                lc_lbl.setStyleSheet("color: #64748b; font-size: 9px; background: transparent; border: none;")
                badge_layout.addWidget(lc_lbl)

                # Tooltip
                badge.setToolTip(
                    f"Proposal: {ev['user']}\n"
                    f"Environment: {ev['se']}\n"
                    f"Local Contact: {ev['lc']}\n"
                    f"Total Duration: {ev['dur']} days\n"
                    f"Schedule Span: {ev['start']} to {ev['end']}"
                )

                cell_layout.addWidget(badge)

            cell_layout.addStretch()
            self.grid_layout.addWidget(cell_frame, row, col)
