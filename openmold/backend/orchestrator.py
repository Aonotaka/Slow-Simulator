from __future__ import annotations

import os
import shlex
import signal
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .dicts import (
    write_block_mesh_dict,
    write_control_dict,
    write_packing_boundary_overrides,
    write_snappy_hex_mesh_dict,
    write_thermophysical_properties,
)
from .materials import MaterialDatabase
from .models import SimulationConfig
from .openfoam_env import build_shell_prefix, validate_case_path
from .parsers import LogParser


@dataclass
class ProgressEvent:
    message: str
    progress: int | None = None
    pressure: float | None = None
    time: float | None = None
    fill_ratio: float | None = None


class OpenMoldOrchestrator:
    def __init__(self, material_db: MaterialDatabase) -> None:
        self.material_db = material_db
        self.log_parser = LogParser()
        self._solver_process: subprocess.Popen[str] | None = None

    def prepare_case(self, cfg: SimulationConfig, on_event: Callable[[ProgressEvent], None]) -> None:
        validate_case_path(cfg.paths.case_dir)

        material = self.material_db.get_material(cfg.material_id)

        write_block_mesh_dict(cfg.paths.case_dir, cfg.mesh)
        write_snappy_hex_mesh_dict(
            cfg.paths.case_dir,
            stl_name=cfg.paths.cad_file.name,
            boundaries=cfg.boundaries,
            mesh=cfg.mesh,
        )
        write_thermophysical_properties(
            cfg.paths.case_dir,
            material_name=material["name"],
            cross_wlf=material["cross_wlf"],
            tait=material["tait"],
        )
        write_control_dict(cfg.paths.case_dir, cfg.runtime.filling_delta_t)
        write_packing_boundary_overrides(cfg.paths.case_dir, cfg.boundaries)

        on_event(ProgressEvent("Case dictionaries generated", progress=10))

    def run_pipeline(self, cfg: SimulationConfig, on_event: Callable[[ProgressEvent], None]) -> None:
        shell_prefix = build_shell_prefix(cfg.runtime.foam_bashrc)

        def run_cmd(command: str, progress: int, label: str) -> None:
            full_cmd = f"{shell_prefix}{command}"
            on_event(ProgressEvent(f"Running: {label}", progress=progress))
            completed = subprocess.run(
                ["bash", "-lc", full_cmd],
                cwd=cfg.paths.case_dir,
                check=False,
                text=True,
                capture_output=True,
                env=os.environ.copy(),
            )
            if completed.returncode != 0:
                raise RuntimeError(
                    f"{label} failed with code {completed.returncode}:\n"
                    f"STDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
                )

        run_cmd("blockMesh", 20, "blockMesh")
        run_cmd("surfaceFeatureExtract", 30, "surfaceFeatureExtract")
        run_cmd("snappyHexMesh -overwrite", 40, "snappyHexMesh")

        self._run_filling_and_switch_to_packing(cfg, on_event, shell_prefix)

    def _run_filling_and_switch_to_packing(
        self,
        cfg: SimulationConfig,
        on_event: Callable[[ProgressEvent], None],
        shell_prefix: str,
    ) -> None:
        solver_cmd = f"{shell_prefix}openInjMoldSim"
        self._solver_process = subprocess.Popen(
            ["bash", "-lc", solver_cmd],
            cwd=cfg.paths.case_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=os.environ.copy(),
        )

        switched = False
        if not self._solver_process.stdout:
            raise RuntimeError("Could not capture solver output stream")

        for raw_line in self._solver_process.stdout:
            line = raw_line.rstrip()
            frame = self.log_parser.parse(line)
            on_event(
                ProgressEvent(
                    message=line,
                    pressure=frame.pressure,
                    time=frame.sim_time,
                    fill_ratio=frame.fill_ratio,
                )
            )

            if (
                not switched
                and frame.fill_ratio is not None
                and frame.fill_ratio >= cfg.runtime.outlet_fill_threshold
            ):
                on_event(ProgressEvent("Outlet threshold reached, switching to packing", progress=70))
                self._pause_solver()
                write_control_dict(cfg.paths.case_dir, cfg.runtime.packing_delta_t)
                self._apply_packing_boundary(cfg.paths.case_dir)
                self._resume_solver()
                switched = True
                on_event(ProgressEvent("Packing stage started", progress=80))

        return_code = self._solver_process.wait()
        if return_code != 0:
            raise RuntimeError(f"openInjMoldSim exited with code {return_code}")

        on_event(ProgressEvent("Simulation completed", progress=100))

    def _pause_solver(self) -> None:
        if self._solver_process and self._solver_process.poll() is None:
            self._solver_process.send_signal(signal.SIGSTOP)

    def _resume_solver(self) -> None:
        if self._solver_process and self._solver_process.poll() is None:
            self._solver_process.send_signal(signal.SIGCONT)

    def _apply_packing_boundary(self, case_dir: Path) -> None:
        src = case_dir / "0" / "alpha.plastic.packing"
        dst = case_dir / "0" / "alpha.plastic"
        if src.exists():
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    def package_results(self, case_dir: Path) -> Path:
        out_dir = Path(tempfile.mkdtemp(prefix="openmold-export-"))
        archive = out_dir / f"{case_dir.name}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(case_dir, arcname=case_dir.name)
        return archive

    def launch_paraview(self, case_dir: Path) -> None:
        foam_file = case_dir / f"{case_dir.name}.foam"
        if not foam_file.exists():
            foam_file.write_text("", encoding="utf-8")

        state_script = case_dir / "openmold_state.py"
        state_script.write_text(
            "\n".join(
                [
                    "from paraview.simple import *",
                    f"reader = OpenFOAMReader(FileName='{foam_file}')",
                    "reader.CellArrays = ['alpha.plastic']",
                    "view = GetActiveViewOrCreate('RenderView')",
                    "display = Show(reader, view)",
                    "ColorBy(display, ('CELLS', 'alpha.plastic'))",
                    "Render()",
                ]
            ),
            encoding="utf-8",
        )

        cmd = f"paraview --script={shlex.quote(str(state_script))}"
        subprocess.Popen(["bash", "-lc", cmd], cwd=case_dir)
