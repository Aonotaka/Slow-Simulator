from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from openmold.frontend.controller import AppController
from openmold.frontend.views.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)

    root = Path(__file__).resolve().parent
    db_path = root / "data" / "materials.json"

    controller = AppController(db_path)
    window = MainWindow(controller)
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
