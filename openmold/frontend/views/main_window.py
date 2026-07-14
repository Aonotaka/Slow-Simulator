from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QComboBox,
)

from openmold.frontend.controller import AppController, SimulationWorker
from openmold.frontend.views.cad_face_tagger import CadFaceTaggerDialog


class MainWindow(QMainWindow):
    def __init__(self, controller: AppController) -> None:
        super().__init__()
        self.controller = controller
        self.worker: SimulationWorker | None = None

        self.setWindowTitle("OpenMold")
        self.resize(1200, 780)

        root = QWidget(self)
        self.setCentralWidget(root)
        layout = QGridLayout(root)

        form_box = QGroupBox("Case Setup")
        form_layout = QFormLayout(form_box)

        self.case_dir_edit = QLineEdit()
        self.cad_file_edit = QLineEdit()
        self.inlet_edit = QLineEdit("inlet")
        self.outlet_edit = QLineEdit("outlet")
        self.walls_edit = QLineEdit("walls")

        browse_case = QPushButton("Browse")
        browse_case.clicked.connect(self._pick_case_dir)
        browse_cad = QPushButton("Browse")
        browse_cad.clicked.connect(self._pick_cad_file)

        case_row = QHBoxLayout()
        case_row.addWidget(self.case_dir_edit)
        case_row.addWidget(browse_case)

        cad_row = QHBoxLayout()
        cad_row.addWidget(self.cad_file_edit)
        cad_row.addWidget(browse_cad)

        self.material_combo = QComboBox()
        for material in self.controller.get_material_options():
            self.material_combo.addItem(f"{material['name']} ({material['category']})", material["id"])

        form_layout.addRow("Case Directory", case_row)
        form_layout.addRow("CAD File (STEP/STL)", cad_row)
        form_layout.addRow("Material", self.material_combo)
        form_layout.addRow("Inlet Patch", self.inlet_edit)
        form_layout.addRow("Outlet Patch", self.outlet_edit)
        form_layout.addRow("Wall Patches (, separated)", self.walls_edit)

        run_btn = QPushButton("Run Simulation")
        run_btn.clicked.connect(self._start)

        tag_faces_btn = QPushButton("Tag CAD Faces")
        tag_faces_btn.clicked.connect(self._tag_faces)

        export_btn = QPushButton("Export Results")
        export_btn.clicked.connect(self._export)

        paraview_btn = QPushButton("Open in ParaView")
        paraview_btn.clicked.connect(self._open_paraview)

        button_row = QHBoxLayout()
        button_row.addWidget(run_btn)
        button_row.addWidget(tag_faces_btn)
        button_row.addWidget(export_btn)
        button_row.addWidget(paraview_btn)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)

        self.pressure_points = QListWidget()
        self.pressure_points.setAlternatingRowColors(True)

        right_box = QGroupBox("Live Telemetry")
        right_layout = QVBoxLayout(right_box)
        right_layout.addWidget(QLabel("Cavity Pressure vs Time"))
        right_layout.addWidget(self.pressure_points)

        left_stack = QVBoxLayout()
        left_stack.addWidget(form_box)
        left_stack.addLayout(button_row)
        left_stack.addWidget(QLabel("Simulation Progress"))
        left_stack.addWidget(self.progress)
        left_stack.addWidget(QLabel("Console Log"))
        left_stack.addWidget(self.log_text)

        layout.addLayout(left_stack, 0, 0)
        layout.addWidget(right_box, 0, 1)
        layout.setColumnStretch(0, 3)
        layout.setColumnStretch(1, 2)

        footer = QLabel("VTK/PyVista face-picking panel can be plugged into this view as a dock widget.")
        footer.setAlignment(Qt.AlignmentFlag.AlignRight)
        left_stack.addWidget(footer)

    def _pick_case_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select OpenFOAM Case Directory")
        if path:
            self.case_dir_edit.setText(path)

    def _pick_cad_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select CAD File",
            filter="CAD Files (*.stp *.step *.stl)",
        )
        if path:
            self.cad_file_edit.setText(path)

    def _start(self) -> None:
        case_dir = self.case_dir_edit.text().strip()
        cad_file = self.cad_file_edit.text().strip()
        material_id = self.material_combo.currentData()

        if not case_dir or not cad_file:
            QMessageBox.warning(self, "Missing Input", "Please select case directory and CAD file.")
            return

        walls = [item.strip() for item in self.walls_edit.text().split(",") if item.strip()]
        self.progress.setValue(0)
        self.log_text.clear()
        self.pressure_points.clear()

        self.worker = self.controller.start_simulation(
            case_dir=Path(case_dir),
            cad_file=Path(cad_file),
            material_id=material_id,
            inlet=self.inlet_edit.text().strip(),
            outlet=self.outlet_edit.text().strip(),
            walls=walls,
        )

        self.worker.log_signal.connect(self._append_log)
        self.worker.progress_signal.connect(self.progress.setValue)
        self.worker.pressure_signal.connect(self._append_pressure)
        self.worker.error_signal.connect(self._error)
        self.worker.complete_signal.connect(self._complete)

    def _append_log(self, line: str) -> None:
        self.log_text.append(line)

    def _tag_faces(self) -> None:
        cad_file = self.cad_file_edit.text().strip()
        if not cad_file:
            QMessageBox.warning(self, "Missing CAD", "Select a CAD file first.")
            return

        dialog = CadFaceTaggerDialog(Path(cad_file), self)
        if dialog.exec():
            if dialog.tags["inlet"]:
                self.inlet_edit.setText("inlet")
            if dialog.tags["outlet"]:
                self.outlet_edit.setText("outlet")
            if dialog.tags["walls"]:
                self.walls_edit.setText("walls")
            QMessageBox.information(
                self,
                "Face Tags Captured",
                "Prototype face picks recorded. Patch names retained as inlet/outlet/walls.",
            )

    def _append_pressure(self, sim_time: float, pressure: float) -> None:
        self.pressure_points.addItem(f"t={sim_time:.6g}, p={pressure:.6g}")
        self.pressure_points.scrollToBottom()

    def _error(self, message: str) -> None:
        QMessageBox.critical(self, "Simulation Error", message)

    def _complete(self) -> None:
        QMessageBox.information(self, "Done", "Simulation pipeline completed.")

    def _export(self) -> None:
        case = self.case_dir_edit.text().strip()
        if not case:
            QMessageBox.warning(self, "Missing Case", "Choose a case directory first.")
            return
        archive = self.controller.export_results(Path(case))
        QMessageBox.information(self, "Export Complete", f"Results packaged at: {archive}")

    def _open_paraview(self) -> None:
        case = self.case_dir_edit.text().strip()
        if not case:
            QMessageBox.warning(self, "Missing Case", "Choose a case directory first.")
            return
        self.controller.open_in_paraview(Path(case))
        QMessageBox.information(self, "ParaView", "ParaView launch requested.")
