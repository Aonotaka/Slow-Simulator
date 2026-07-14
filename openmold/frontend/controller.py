from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from openmold.backend.materials import MaterialDatabase
from openmold.backend.models import BoundaryTags, SimulationConfig, SimulationPaths
from openmold.backend.orchestrator import OpenMoldOrchestrator, ProgressEvent


class SimulationWorker(QThread):
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int)
    pressure_signal = pyqtSignal(float, float)
    error_signal = pyqtSignal(str)
    complete_signal = pyqtSignal()

    def __init__(self, orchestrator: OpenMoldOrchestrator, config: SimulationConfig) -> None:
        super().__init__()
        self.orchestrator = orchestrator
        self.config = config

    def run(self) -> None:
        try:
            self.orchestrator.prepare_case(self.config, self._on_event)
            self.orchestrator.run_pipeline(self.config, self._on_event)
            self.complete_signal.emit()
        except Exception as exc:  # pylint: disable=broad-except
            self.error_signal.emit(str(exc))

    def _on_event(self, event: ProgressEvent) -> None:
        self.log_signal.emit(event.message)
        if event.progress is not None:
            self.progress_signal.emit(event.progress)
        if event.time is not None and event.pressure is not None:
            self.pressure_signal.emit(event.time, event.pressure)


class AppController(QObject):
    def __init__(self, db_path: Path) -> None:
        super().__init__()
        self.material_db = MaterialDatabase(db_path)
        self.material_db.load()
        self.orchestrator = OpenMoldOrchestrator(self.material_db)
        self.worker: SimulationWorker | None = None

    def get_material_options(self) -> list[dict[str, str]]:
        return self.material_db.list_materials()

    def start_simulation(
        self,
        case_dir: Path,
        cad_file: Path,
        material_id: str,
        inlet: str,
        outlet: str,
        walls: list[str],
    ) -> SimulationWorker:
        config = SimulationConfig(
            name=case_dir.name,
            material_id=material_id,
            paths=SimulationPaths(case_dir=case_dir, cad_file=cad_file),
            boundaries=BoundaryTags(inlet=inlet, outlet=outlet, walls=walls),
        )

        self.worker = SimulationWorker(self.orchestrator, config)
        self.worker.start()
        return self.worker

    def export_results(self, case_dir: Path) -> Path:
        return self.orchestrator.package_results(case_dir)

    def open_in_paraview(self, case_dir: Path) -> None:
        self.orchestrator.launch_paraview(case_dir)
