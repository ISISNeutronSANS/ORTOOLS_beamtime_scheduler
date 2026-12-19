"""
Main Window for the OR-Tools Beamtime Scheduler Desktop Application.
"""

from __future__ import annotations
import os
from datetime import date
from typing import Optional, List, Dict, Any

try:
    from PyQt5.QtCore import Qt, QDate
    from PyQt5.QtGui import QFont, QColor
    from PyQt5.QtWidgets import (
        QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
        QGroupBox, QLabel, QLineEdit, QPushButton, QDateEdit, QSpinBox,
        QCheckBox, QTableWidget, QTableWidgetItem, QTabWidget, QFileDialog,
        QMessageBox, QStatusBar, QProgressBar, QHeaderView, QListWidget, QListWidgetItem
    )
except ImportError:
    try:
        from PyQt6.QtCore import Qt, QDate
        from PyQt6.QtGui import QFont, QColor
        from PyQt6.QtWidgets import (
            QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
            QGroupBox, QLabel, QLineEdit, QPushButton, QDateEdit, QSpinBox,
            QCheckBox, QTableWidget, QTableWidgetItem, QTabWidget, QFileDialog,
            QMessageBox, QStatusBar, QProgressBar, QHeaderView, QListWidget, QListWidgetItem
        )
    except ImportError:
        from PySide6.QtCore import Qt, QDate
        from PySide6.QtGui import QFont, QColor
        from PySide6.QtWidgets import (
            QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
            QGroupBox, QLabel, QLineEdit, QPushButton, QDateEdit, QSpinBox,
            QCheckBox, QTableWidget, QTableWidgetItem, QTabWidget, QFileDialog,
            QMessageBox, QStatusBar, QProgressBar, QHeaderView, QListWidget, QListWidgetItem
        )

from domain import TimeTable, ScheduleResult
from excel_integration import format_date_intervals
from gui.model import SchedulerGUIModel, ProposalItem
from gui.widgets.calendar_view import CalendarScheduleWidget
from gui.widgets.list_view import ListScheduleWidget


DEFAULT_EXCEL_PATH = "ZOOM_experiments_2026 - 2nd half_autoscheduling.xlsx"


class SchedulerMainWindow(QMainWindow):
    """Primary application window coordinating GUI model, user inputs, and output views."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("OR-Tools Beamtime Scheduler - Instrument ZOOM")
        self.resize(1300, 850)

        self.model = SchedulerGUIModel(self)
        self._init_ui()
        self._connect_signals()

        # Auto-load default workbook if present
        if os.path.exists(DEFAULT_EXCEL_PATH):
            self.file_path_edit.setText(os.path.abspath(DEFAULT_EXCEL_PATH))
            self._on_load_clicked()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # ---------------- 1. TOP FILE BAR ----------------
        file_box = QGroupBox("Proposals Source")
        file_layout = QHBoxLayout(file_box)
        file_layout.setContentsMargins(10, 8, 10, 8)

        file_lbl = QLabel("Workbook:")
        file_lbl.setStyleSheet("font-weight: bold;")
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setPlaceholderText("Select ZOOM_experiments.xlsx...")
        
        self.browse_btn = QPushButton("Browse...")
        self.browse_btn.clicked.connect(self._on_browse_clicked)

        self.load_btn = QPushButton("Load Proposals")
        self.load_btn.setStyleSheet("font-weight: bold; background-color: #f1f5f9; padding: 4px 12px;")
        self.load_btn.clicked.connect(self._on_load_clicked)

        file_layout.addWidget(file_lbl)
        file_layout.addWidget(self.file_path_edit)
        file_layout.addWidget(self.browse_btn)
        file_layout.addWidget(self.load_btn)
        main_layout.addWidget(file_box)

        # ---------------- 2. MAIN SPLITTER (LEFT CONFIG / RIGHT VIEWS) ----------------
        splitter = QSplitter(Qt.Orientation.Horizontal if hasattr(Qt, "Orientation") else Qt.Horizontal)

        # LEFT PANEL: Configuration & Controls
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(10)

        # Cycle Period Group
        period_box = QGroupBox("Scheduling Period")
        period_layout = QVBoxLayout(period_box)
        
        date_row1 = QHBoxLayout()
        date_row1.addWidget(QLabel("Start Date:"))
        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDate(QDate(2026, 11, 18))
        date_row1.addWidget(self.start_date_edit)
        period_layout.addLayout(date_row1)

        date_row2 = QHBoxLayout()
        date_row2.addWidget(QLabel("End Date:"))
        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDate(QDate(2026, 12, 13))
        date_row2.addWidget(self.end_date_edit)
        period_layout.addLayout(date_row2)

        # Maintenance Days Manager
        maint_lbl = QLabel("Maintenance Days:")
        maint_lbl.setStyleSheet("font-weight: bold; margin-top: 4px;")
        period_layout.addWidget(maint_lbl)
        
        self.maint_list = QListWidget()
        self.maint_list.setMaximumHeight(70)
        # Default maintenance day for Late 2026
        self.maint_list.addItem("2026-12-02")
        period_layout.addWidget(self.maint_list)

        maint_btn_row = QHBoxLayout()
        self.maint_date_edit = QDateEdit()
        self.maint_date_edit.setCalendarPopup(True)
        self.maint_date_edit.setDate(QDate(2026, 12, 2))
        self.add_maint_btn = QPushButton("Add Date")
        self.add_maint_btn.clicked.connect(self._on_add_maint_clicked)
        self.remove_maint_btn = QPushButton("Remove")
        self.remove_maint_btn.clicked.connect(self._on_remove_maint_clicked)
        maint_btn_row.addWidget(self.maint_date_edit)
        maint_btn_row.addWidget(self.add_maint_btn)
        maint_btn_row.addWidget(self.remove_maint_btn)
        period_layout.addLayout(maint_btn_row)

        left_layout.addWidget(period_box)

        # Solver Options Group
        opt_box = QGroupBox("Optimization Rules & Weights")
        opt_layout = QVBoxLayout(opt_box)

        row_rec = QHBoxLayout()
        row_rec.addWidget(QLabel("Recovery Window (days):"))
        self.rec_spin = QSpinBox()
        self.rec_spin.setRange(0, 30)
        self.rec_spin.setValue(10)
        self.rec_spin.setToolTip("At least 1 free recovery day every W days")
        row_rec.addWidget(self.rec_spin)
        opt_layout.addLayout(row_rec)

        row_early = QHBoxLayout()
        row_early.addWidget(QLabel("Earliness Preference:"))
        self.early_spin = QSpinBox()
        self.early_spin.setRange(0, 20)
        self.early_spin.setValue(1)
        self.early_spin.setToolTip("Tie-breaker pulling experiments earlier")
        row_early.addWidget(self.early_spin)
        opt_layout.addLayout(row_early)

        row_we = QHBoxLayout()
        row_we.addWidget(QLabel("Weekend Start Penalty:"))
        self.we_start_spin = QSpinBox()
        self.we_start_spin.setRange(0, 1000)
        self.we_start_spin.setValue(0)
        row_we.addWidget(self.we_start_spin)
        opt_layout.addLayout(row_we)

        self.cb_gap = QCheckBox("Recovery Gap Between Different Environments")
        self.cb_gap.setChecked(True)
        opt_layout.addWidget(self.cb_gap)

        self.cb_no_we_setup = QCheckBox("Prohibit Weekend Setup Changes")
        self.cb_no_we_setup.setChecked(True)
        opt_layout.addWidget(self.cb_no_we_setup)

        left_layout.addWidget(opt_box)

        # Big Solve Action Button
        self.solve_btn = QPushButton("Generate Schedule")
        self.solve_btn.setStyleSheet(
            "QPushButton { background-color: #2563eb; color: white; font-size: 14px; font-weight: bold; padding: 10px; border-radius: 6px; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
            "QPushButton:disabled { background-color: #94a3b8; }"
        )
        self.solve_btn.clicked.connect(self._on_solve_clicked)
        left_layout.addWidget(self.solve_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        left_layout.addWidget(self.progress_bar)

        left_layout.addStretch()
        splitter.addWidget(left_widget)

        # RIGHT PANEL: Visual Output Tabs
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(8, 0, 0, 0)

        self.tabs = QTabWidget()
        self.calendar_widget = CalendarScheduleWidget(self)
        self.list_widget = ListScheduleWidget(self)
        self.proposals_table = QTableWidget()

        self.tabs.addTab(self.calendar_widget, "📅 Calendar View")
        self.tabs.addTab(self.list_widget, "📋 Schedule Table")
        self.tabs.addTab(self.proposals_table, "📑 Proposal Stack")
        right_layout.addWidget(self.tabs)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        main_layout.addWidget(splitter)

        # ---------------- 3. BOTTOM EXPORT BAR ----------------
        bottom_layout = QHBoxLayout()
        self.status_lbl = QLabel("Ready")
        self.status_lbl.setStyleSheet("font-weight: bold; color: #475569;")
        
        self.export_btn = QPushButton("Export Schedule to Excel")
        self.export_btn.setStyleSheet(
            "QPushButton { background-color: #059669; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #047857; }"
            "QPushButton:disabled { background-color: #94a3b8; }"
        )
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._on_export_clicked)

        bottom_layout.addWidget(self.status_lbl)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.export_btn)
        main_layout.addLayout(bottom_layout)

    def _connect_signals(self):
        self.model.proposals_loaded.connect(self._populate_proposals_table)
        self.model.solve_started.connect(self._on_solve_started)
        self.model.solve_completed.connect(self._on_solve_completed)
        self.model.solve_failed.connect(self._on_solve_failed)
        self.model.export_completed.connect(self._on_export_completed)
        self.model.export_failed.connect(self._on_export_failed)

    def _on_browse_clicked(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Experiment Stack Excel File",
            "",
            "Excel Files (*.xlsx *.xlsm);;All Files (*)",
        )
        if file_path:
            self.file_path_edit.setText(file_path)
            self._on_load_clicked()

    def _on_load_clicked(self):
        path = self.file_path_edit.text().strip()
        if not path or not os.path.exists(path):
            QMessageBox.warning(self, "File Not Found", f"Specified Excel file does not exist:\n{path}")
            return

        try:
            count = self.model.load_proposals_from_excel(path)
            self.status_lbl.setText(f"Loaded {count} proposals from {os.path.basename(path)}")
        except Exception as ex:
            QMessageBox.critical(self, "Load Error", f"Failed to load proposals:\n{str(ex)}")

    def _populate_proposals_table(self):
        headers = ["ID", "User", "RB Number", "Environment", "Staff", "Days", "Unavailability", "Preferred Dates"]
        self.proposals_table.clear()
        self.proposals_table.setColumnCount(len(headers))
        self.proposals_table.setHorizontalHeaderLabels(headers)
        self.proposals_table.setRowCount(len(self.model.proposals))
        self.proposals_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch if hasattr(QHeaderView, "ResizeMode") else QHeaderView.Stretch)

        for row, p in enumerate(self.model.proposals):
            self.proposals_table.setItem(row, 0, QTableWidgetItem(str(p.id)))
            self.proposals_table.setItem(row, 1, QTableWidgetItem(p.user_group))
            self.proposals_table.setItem(row, 2, QTableWidgetItem(p.rb_number))
            self.proposals_table.setItem(row, 3, QTableWidgetItem(p.environment))
            self.proposals_table.setItem(row, 4, QTableWidgetItem(p.local_contact))
            self.proposals_table.setItem(row, 5, QTableWidgetItem(str(p.duration_days)))
            unavail_str = format_date_intervals(p.unavailable_dates) if p.unavailable_dates else p.notes
            pref_str = format_date_intervals(p.preferred_dates) if p.preferred_dates else ""
            self.proposals_table.setItem(row, 6, QTableWidgetItem(unavail_str))
            self.proposals_table.setItem(row, 7, QTableWidgetItem(pref_str))

    def _on_add_maint_clicked(self):
        qdate = self.maint_date_edit.date()
        date_str = f"{qdate.year():04d}-{qdate.month():02d}-{qdate.day():02d}"
        for i in range(self.maint_list.count()):
            if self.maint_list.item(i).text() == date_str:
                return
        self.maint_list.addItem(date_str)

    def _on_remove_maint_clicked(self):
        row = self.maint_list.currentRow()
        if row >= 0:
            self.maint_list.takeItem(row)

    def _on_solve_clicked(self):
        if not self.model.proposals:
            QMessageBox.warning(self, "No Proposals", "Please load proposals before solving.")
            return

        start_q = self.start_date_edit.date()
        end_q = self.end_date_edit.date()
        start_d = date(start_q.year(), start_q.month(), start_q.day())
        end_d = date(end_q.year(), end_q.month(), end_q.day())

        if start_d > end_d:
            QMessageBox.warning(self, "Invalid Period", "Cycle Start Date cannot be after End Date.")
            return

        maint_dates = []
        for i in range(self.maint_list.count()):
            txt = self.maint_list.item(i).text().strip()
            parts = [int(p) for p in txt.split("-")]
            maint_dates.append(date(parts[0], parts[1], parts[2]))

        try:
            timetable = self.model.build_timetable(start_d, end_d, maint_dates)
        except Exception as ex:
            QMessageBox.critical(self, "Timetable Error", str(ex))
            return

        options = {
            "recovery_window": self.rec_spin.value(),
            "earliness_w": self.early_spin.value(),
            "weekend_start_penalty": self.we_start_spin.value(),
            "gap_between_diff_env": self.cb_gap.isChecked(),
            "no_weekend_setup_change": self.cb_no_we_setup.isChecked(),
            "unsched_penalty": 1000,
            "med_w": 10,
            "soft_w": 1,
        }

        self.model.start_solve(timetable, options)

    def _on_solve_started(self):
        self.solve_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.status_lbl.setText("Running OR-Tools CP-SAT Solver...")

    def _on_solve_completed(self, solution: ScheduleResult):
        self.solve_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.export_btn.setEnabled(True)

        sched_count = sum(1 for e in solution.values() if isinstance(e, dict) and e.get("start"))
        self.status_lbl.setText(
            f"Status: {solution.status} | Objective: {solution.objective:.1f} | "
            f"Scheduled {sched_count} experiments"
        )

        metadata_map = {p.user_group: {"rb": p.rb_number} for p in self.model.proposals}
        self.calendar_widget.set_schedule(self.model.current_timetable, solution)
        self.list_widget.set_schedule(self.model.current_timetable, solution, metadata_map)
        self.tabs.setCurrentIndex(0)  # Switch to Calendar View

    def _on_solve_failed(self, error_msg: str):
        self.solve_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText("Solver failed.")
        QMessageBox.critical(self, "Solve Error", error_msg)

    def _on_export_clicked(self):
        try:
            filled = self.model.export_to_excel()
            QMessageBox.information(
                self,
                "Export Complete",
                f"Successfully exported schedule!\nFilled {filled} days in sheet 'Scheduling cycles'.\n"
                f"A backup of the workbook was created automatically.",
            )
        except Exception as ex:
            QMessageBox.critical(self, "Export Error", f"Failed to export to Excel:\n{str(ex)}")

    def _on_export_completed(self, count: int):
        self.status_lbl.setText(f"Exported {count} scheduled days to Excel.")

    def _on_export_failed(self, error_msg: str):
        self.status_lbl.setText("Export failed.")
