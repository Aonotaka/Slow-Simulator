from __future__ import annotations

from pathlib import Path

from .models import BoundaryTags, MeshConfig


def write_block_mesh_dict(case_dir: Path, mesh: MeshConfig) -> None:
    system_dir = case_dir / "system"
    system_dir.mkdir(parents=True, exist_ok=True)

    size = mesh.base_cell_size
    pad = mesh.domain_padding

    content = f"""FoamFile
{{
    version 2.0;
    format ascii;
    class dictionary;
    object blockMeshDict;
}}

convertToMeters 1;

vertices
(
    ({-pad} {-pad} {-pad})
    ({pad} {-pad} {-pad})
    ({pad} {pad} {-pad})
    ({-pad} {pad} {-pad})
    ({-pad} {-pad} {pad})
    ({pad} {-pad} {pad})
    ({pad} {pad} {pad})
    ({-pad} {pad} {pad})
);

blocks
(
    hex (0 1 2 3 4 5 6 7) ({max(1, int(2*pad/size))} {max(1, int(2*pad/size))} {max(1, int(2*pad/size))}) simpleGrading (1 1 1)
);

edges
(
);

boundary
(
    outer
    {{
        type patch;
        faces
        (
            (0 4 7 3)
            (1 2 6 5)
            (0 1 5 4)
            (2 3 7 6)
            (0 3 2 1)
            (4 5 6 7)
        );
    }}
);

mergePatchPairs
(
);
"""
    (system_dir / "blockMeshDict").write_text(content, encoding="utf-8")


def write_snappy_hex_mesh_dict(case_dir: Path, stl_name: str, boundaries: BoundaryTags, mesh: MeshConfig) -> None:
    system_dir = case_dir / "system"
    system_dir.mkdir(parents=True, exist_ok=True)

    content = f"""FoamFile
{{
    version 2.0;
    format ascii;
    class dictionary;
    object snappyHexMeshDict;
}}

castellatedMesh true;
snap true;
addLayers false;

geometry
{{
    {stl_name}
    {{
        type triSurfaceMesh;
        name moldPart;
    }}
}}

castellatedMeshControls
{{
    maxLocalCells 1000000;
    maxGlobalCells 5000000;
    minRefinementCells 10;
    nCellsBetweenLevels 3;

    features (); 

    refinementSurfaces
    {{
        moldPart
        {{
            level ({mesh.refinement_level} {mesh.refinement_level});
            patchInfo
            {{
                type wall;
            }}
        }}
    }}

    locationInMesh (0 0 0);
}}

snapControls
{{
    nSmoothPatch 5;
    tolerance 2.0;
    nSolveIter 80;
    nRelaxIter 5;
}}

meshQualityControls
{{
    #include \"meshQualityDict\"
}}
"""
    (system_dir / "snappyHexMeshDict").write_text(content, encoding="utf-8")


def write_thermophysical_properties(case_dir: Path, material_name: str, cross_wlf: dict, tait: dict) -> None:
    constant_dir = case_dir / "constant"
    constant_dir.mkdir(parents=True, exist_ok=True)

    content = f"""FoamFile
{{
    version 2.0;
    format ascii;
    class dictionary;
    object thermophysicalProperties;
}}

material \"{material_name}\";

crossWLF
{{
    TStar {cross_wlf['TStar']};
    D1 {cross_wlf['D1']};
    D2 {cross_wlf['D2']};
    D3 {cross_wlf['D3']};
    A1 {cross_wlf['A1']};
    A2 {cross_wlf['A2']};
    n {cross_wlf['n']};
}}

tait
{{
    b1m {tait['b1m']};
    b2m {tait['b2m']};
    b3m {tait['b3m']};
    b4m {tait['b4m']};
    b1s {tait['b1s']};
    b2s {tait['b2s']};
    b3s {tait['b3s']};
    b4s {tait['b4s']};
    b5 {tait['b5']};
    b6 {tait['b6']};
    b7 {tait['b7']};
    b8 {tait['b8']};
    b9 {tait['b9']};
    C {tait['C']};
    vt {tait['vt']};
}}
"""
    (constant_dir / "thermophysicalProperties").write_text(content, encoding="utf-8")


def write_control_dict(case_dir: Path, delta_t: float, end_time: float = 2.0) -> None:
    system_dir = case_dir / "system"
    system_dir.mkdir(parents=True, exist_ok=True)

    content = f"""FoamFile
{{
    version 2.0;
    format ascii;
    class dictionary;
    object controlDict;
}}

application openInjMoldSim;
startFrom latestTime;
stopAt endTime;
endTime {end_time};
deltaT {delta_t};
writeControl timeStep;
writeInterval 100;
purgeWrite 0;
writeFormat ascii;
writePrecision 8;
writeCompression off;
timeFormat general;
timePrecision 8;
runTimeModifiable true;
"""
    (system_dir / "controlDict").write_text(content, encoding="utf-8")


def write_packing_boundary_overrides(case_dir: Path, boundaries: BoundaryTags) -> None:
    zero_dir = case_dir / "0"
    zero_dir.mkdir(parents=True, exist_ok=True)

    file_content = f"""FoamFile
{{
    version 2.0;
    format ascii;
    class volScalarField;
    object alpha.plastic;
}}

dimensions [0 0 0 0 0 0 0];
internalField uniform 0;

boundaryField
{{
    {boundaries.inlet}
    {{
        type fixedValue;
        value uniform 1;
    }}

    {boundaries.outlet}
    {{
        type wall;
    }}
}}
"""

    (zero_dir / "alpha.plastic.packing").write_text(file_content, encoding="utf-8")
