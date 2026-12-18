"""
Desktop Application launcher for OR-Tools Beamtime Scheduler.

Usage:
    python -m gui.app
    python gui/app.py
"""

import sys
import os

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

try:
    from PyQt5.QtWidgets import QApplication
except ImportError:
    try:
        from PyQt6.QtWidgets import QApplication
    except ImportError:
        from PySide6.QtWidgets import QApplication

from gui.main_window import SchedulerMainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = SchedulerMainWindow()
    window.show()
    sys.exit(app.exec_() if hasattr(app, "exec_") else app.exec())


if __name__ == "__main__":
    main()
