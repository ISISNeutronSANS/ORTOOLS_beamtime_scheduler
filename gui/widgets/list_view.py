"""
Tabular Chronological List View Widget for Beamtime Schedules.
"""

from __future__ import annotations
from datetime import date, timedelta
from typing import Dict, List, Optional, Any

try:
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
        QTableWidget, QTableWidgetItem, QHeaderView
    )
except ImportError:
    try:
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import (
            QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
            QTableWidget, QTableWidgetItem, QHeaderView
        )
    except ImportError:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import (
            QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
            QTableWidget, QTableWidgetItem, QHeaderView
        )

from domain import TimeTable, ScheduleResult


class ListScheduleWidget(QWidget):
    """
    Renders a chronological, searchable table of daily experiment assignments.
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._all_rows: List[Dict[str, str]] = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Filter bar
        filter_layout = QHBoxLayout()
        filter_lbl = QLabel("Search Schedule:")
        filter_lbl.setStyleSheet("font-weight: bold; color: #334155;")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter by user group, sample environment, or staff...")
        self.search_input.textChanged.connect(self._apply_filter)
        self.search_input.setStyleSheet("padding: 6px; border: 1px solid #cbd5e1; border-radius: 4px;")

        filter_layout.addWidget(filter_lbl)
        filter_layout.addWidget(self.search_input)
        layout.addLayout(filter_layout)

        # Results Table
        self.table = QTableWidget()
        headers = ["Date", "Day of Week", "User Group", "RB Number", "Sample Environment", "Local Contact", "Duration", "Status"]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch if hasattr(QHeaderView, "ResizeMode") else QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.setStyleSheet(
            "QTableWidget { border: 1px solid #cbd5e1; border-radius: 6px; background-color: white; }"
            "QHeaderView::section { background-color: #f1f5f9; font-weight: bold; padding: 6px; border: none; }"
        )
        layout.addWidget(self.table)

    def set_schedule(self, timetable: TimeTable, solution: ScheduleResult, metadata_map: Optional[Dict[str, Dict]] = None):
        """Populates the list view from the solved schedule."""
        self._all_rows.clear()
        meta = metadata_map or {}

        # Collect scheduled entries
        entries = []
        for bt in timetable.beamtime_list:
            sol_entry = solution.get(bt.id)
            if not sol_entry or not sol_entry.get("start"):
                continue

            start_ts = sol_entry["start"]
            end_ts = sol_entry["end"]
            rec_meta = meta.get(bt.user_group, {})

            curr = start_ts.day
            while curr <= end_ts.day:
                entries.append({
                    "date": curr.strftime("%Y-%m-%d"),
                    "dow": curr.strftime("%A"),
                    "user": bt.user_group,
                    "rb": str(rec_meta.get("rb", "")),
                    "se": bt.environment,
                    "lc": bt.local_contact,
                    "duration": f"{bt.duration_days} days",
                    "status": "Scheduled",
                })
                curr += timedelta(days=1)

        # Sort chronologically by date
        entries.sort(key=lambda x: x["date"])
        self._all_rows = entries
        self._populate_table(self._all_rows)

    def _populate_table(self, rows: List[Dict[str, str]]):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))

        for row_idx, data in enumerate(rows):
            col_keys = ["date", "dow", "user", "rb", "se", "lc", "duration", "status"]
            for col_idx, key in enumerate(col_keys):
                item = QTableWidgetItem(data.get(key, ""))
                item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable if hasattr(Qt, "ItemFlag") else item.flags() ^ Qt.ItemIsEditable)
                # Highlight weekends
                if data["dow"] in ("Saturday", "Sunday") and col_idx in (0, 1):
                    item.setForeground(Qt.GlobalColor.darkRed if hasattr(Qt, "GlobalColor") else Qt.darkRed)
                self.table.setItem(row_idx, col_idx, item)

        self.table.setSortingEnabled(True)

    def _apply_filter(self, query: str):
        q = query.strip().lower()
        if not q:
            self._populate_table(self._all_rows)
            return

        filtered = [
            row for row in self._all_rows
            if q in row["user"].lower() or q in row["se"].lower() or q in row["lc"].lower() or q in row["rb"].lower()
        ]
        self._populate_table(filtered)
