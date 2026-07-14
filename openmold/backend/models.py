from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Phase = Literal["filling", "packing", "cooling"]


@dataclass
class SimulationPaths:
    case_dir: Path
    cad_file: Path


@dataclass
class BoundaryTags:
    inlet: str
    outlet: str
    walls: list[str]


@dataclass
class MeshConfig:
    base_cell_size: float = 0.001
    refinement_level: int = 3
    domain_padding: float = 0.01


@dataclass
class RuntimeConfig:
    foam_bashrc: Path = Path("/opt/openfoam7/etc/bashrc")
    filling_delta_t: float = 1e-7
    packing_delta_t: float = 1e-10
    outlet_fill_threshold: float = 0.99
    max_runtime_seconds: int = 8 * 60 * 60


@dataclass
class SimulationConfig:
    name: str
    material_id: str
    paths: SimulationPaths
    boundaries: BoundaryTags
    mesh: MeshConfig = field(default_factory=MeshConfig)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)
