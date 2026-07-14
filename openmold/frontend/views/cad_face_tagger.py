from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

try:
    import pyvista as pv
    from pyvistaqt import QtInteractor
except Exception:  # pylint: disable=broad-except
    pv = None
    QtInteractor = None


class CadFaceTaggerDialog(QDialog):
    """Prototype mesh picker that tags selected faces as inlet/outlet/walls.

    This first version supports STL picking directly. STEP/STP can be converted to STL
    before loading if direct import is unavailable in the local VTK build.
    """

    def __init__(self, cad_file: Path, parent=None) -> None:
        super().__init__(parent)
        self.cad_file = cad_file
        self.tags = {"inlet": set(), "outlet": set(), "walls": set()}

        self.setWindowTitle("CAD Face Tagger")
        self.resize(1000, 700)

        layout = QVBoxLayout(self)

        if pv is None or QtInteractor is None:
            layout.addWidget(QLabel("PyVista/pyvistaqt is not available. Install requirements first."))
            return

        if cad_file.suffix.lower() not in {".stl", ".step", ".stp"}:
            layout.addWidget(QLabel("Unsupported file type for tagger."))
            return

        if cad_file.suffix.lower() in {".step", ".stp"}:
            layout.addWidget(
                QLabel(
                    "STEP/STP face picking is environment-dependent. "
                    "For this prototype, convert to STL if loading fails."
                )
            )

        self.plotter = QtInteractor(self)
        layout.addWidget(self.plotter.interactor)

        control_row = QHBoxLayout()
        self.label_combo = QComboBox()
        self.label_combo.addItems(["inlet", "outlet", "walls"])

        clear_btn = QPushButton("Clear Current Label")
        clear_btn.clicked.connect(self._clear_current)
        done_btn = QPushButton("Apply Tags")
        done_btn.clicked.connect(self.accept)

        control_row.addWidget(QLabel("Label Selected Face As"))
        control_row.addWidget(self.label_combo)
        control_row.addWidget(clear_btn)
        control_row.addStretch()
        control_row.addWidget(done_btn)
        layout.addLayout(control_row)

        self._load_mesh()

    def _load_mesh(self) -> None:
        try:
            mesh = pv.read(str(self.cad_file))
        except Exception as exc:  # pylint: disable=broad-except
            QMessageBox.critical(self, "Load Error", f"Could not load CAD/mesh: {exc}")
            return

        self.mesh = mesh.extract_surface().triangulate()
        self.mesh.cell_data["__face_id"] = list(range(self.mesh.n_cells))

        self.actor = self.plotter.add_mesh(self.mesh, color="lightgray", show_edges=True, pickable=True)
        self.plotter.enable_cell_picking(callback=self._on_pick, through=False, show_message=False)

    def _on_pick(self, picked) -> None:
        if picked is None or picked.n_cells == 0:
            return

        target = self.label_combo.currentText()
        ids = picked.cell_data.get("__face_id")
        if ids is None:
            return

        for key in self.tags:
            if key != target:
                self.tags[key] -= set(int(v) for v in ids)
        self.tags[target] |= set(int(v) for v in ids)

    def _clear_current(self) -> None:
        label = self.label_combo.currentText()
        self.tags[label].clear()
