# OpenMold Prototype (GUI Wrapper for openInjMoldSim)

This repository now contains a working prototype of OpenMold: a desktop GUI and Python orchestration layer that wraps OpenFOAM/openInjMoldSim into a Moldflow-style workflow.

## What Is Implemented

### 1. Decoupled MVC Architecture

- Frontend (View + Controller): `PyQt6` in `openmold/frontend`
- Backend (Model + Orchestration Engine): Python services in `openmold/backend`
- Solver stack integration: `blockMesh`, `snappyHexMesh`, `openInjMoldSim`, and ParaView launch hooks

Core entry points:

- `scripts/launch.py`
- `openmold/app.py`

### 2. Stage 1: CAD Ingestion & Mesh Preparation

- GUI allows selecting CAD files (`*.stp`, `*.step`, `*.stl`)
- User-specified boundary names for `inlet`, `outlet`, and `walls`
- Auto-generation of OpenFOAM dictionaries:
	- `system/blockMeshDict`
	- `system/snappyHexMeshDict`

Implementation:

- `openmold/backend/dicts.py`
- `openmold/frontend/views/main_window.py`

### 3. Stage 2: Material Database & Thermophysical File Generation

- Local JSON rheology database with sample HDPE/PP/ABS
- Includes Cross-WLF and Modified Tait constants
- On material selection, backend writes:
	- `constant/thermophysicalProperties`

Implementation:

- `openmold/data/materials.json`
- `openmold/backend/materials.py`
- `openmold/backend/dicts.py`

### 4. Stage 3: Dynamic Simulation Orchestration (AllRun Wrapper)

- Asynchronous execution with `QThread` + `subprocess` (UI stays responsive)
- Automated sequence:
	1. `blockMesh`
	2. `surfaceFeatureExtract`
	3. `snappyHexMesh -overwrite`
	4. launch `openInjMoldSim` for filling
	5. parse logs and detect fill threshold
	6. pause solver, switch outlet behavior, reduce `deltaT`
	7. resume for packing/cooling

Implementation:

- `openmold/backend/orchestrator.py`
- `openmold/backend/parsers.py`
- `openmold/frontend/controller.py`

### 5. Stage 4: Result Parsing & Live Telemetry

- Stdout log stream parsing (time, pressure, fill ratio, continuity)
- Live progress updates in GUI
- Live pressure-vs-time list telemetry (ready to swap to chart widget)
- Post-processing actions:
	- package case to `.tar.gz`
	- launch ParaView with `alpha.plastic` preconfigured

Implementation:

- `openmold/backend/parsers.py`
- `openmold/backend/orchestrator.py`
- `openmold/frontend/views/main_window.py`

## Hazard Guardrails Implemented

1. OpenFOAM env sourcing is mandatory:
	 - backend builds shell commands prefixed by `source /opt/openfoam7/etc/bashrc && ...`
2. Paths with spaces are blocked:
	 - explicit validation throws an actionable error
3. Distribution note:
	 - project supports bundling local binaries or using a containerized OpenFOAM runtime

Implementation:

- `openmold/backend/openfoam_env.py`

## Project Structure

```
openmold/
	app.py
	data/materials.json
	backend/
		dicts.py
		materials.py
		models.py
		openfoam_env.py
		orchestrator.py
		parsers.py
	frontend/
		controller.py
		views/main_window.py
scripts/
	launch.py
requirements.txt
```

## Quick Start

1. Install Python dependencies:

```bash
pip install -r requirements.txt
```

2. Launch OpenMold GUI:

```bash
python scripts/launch.py
```

3. In the app:

- Choose a case directory (no spaces in path)
- Select CAD file
- Select material
- Set patch names for inlet/outlet/walls
- Click `Run Simulation`

## Detailed Step-by-Step User Guide

This section is a complete user walkthrough from first launch to result review.

### Step 1: Verify software prerequisites

Before launching OpenMold, verify these dependencies are available:

- Python 3.10 or newer
- OpenFOAM 7 installed at `/opt/openfoam7`
- `openInjMoldSim` executable available after sourcing OpenFOAM environment
- ParaView installed (optional but recommended for post-processing)

Quick checks:

1. Open terminal in project root.
2. Run:

	```bash
	python --version
	```

3. Run:

	```bash
	bash -lc "source /opt/openfoam7/etc/bashrc && which openInjMoldSim"
	```

If no path is printed for `openInjMoldSim`, fix OpenFOAM/solver installation first.

### Step 2: Install Python dependencies

1. In terminal at project root, run:

	```bash
	pip install -r requirements.txt
	```

2. Wait for installation to complete.
3. If installation fails, install missing system libraries for Qt/VTK and retry.

### Step 3: Prepare your simulation case folder

1. Create or choose a case directory for the simulation.
2. Ensure the full path contains no spaces.
3. Place your CAD file where you can easily browse to it.
4. Supported input formats in GUI: `.stp`, `.step`, `.stl`.

Recommended example path:

- Good: `/home/user/openmold_cases/case_01`
- Bad: `/home/user/My Cases/case 01`

### Step 4: Launch OpenMold

1. In terminal, run:

	```bash
	python scripts/launch.py
	```

2. Wait for the OpenMold main window to appear.

### Step 5: Configure the case in GUI

In the Case Setup panel:

1. Click Browse beside Case Directory and select your case folder.
2. Click Browse beside CAD File and select your part geometry.
3. Choose a material from the Material dropdown (HDPE, PP, ABS samples included).
4. Set patch names:
	- Inlet Patch: default `inlet`
	- Outlet Patch: default `outlet`
	- Wall Patches: default `walls` (comma-separated if multiple)
5. Optional: click Tag CAD Faces for prototype face-picking workflow.

### Step 6: Start simulation pipeline

1. Click Run Simulation.
2. OpenMold automatically executes:
	1. Dictionary generation
	2. `blockMesh`
	3. `surfaceFeatureExtract`
	4. `snappyHexMesh -overwrite`
	5. `openInjMoldSim` filling stage
	6. Fill-threshold detection and dynamic switch to packing stage
	7. Packing/cooling continuation

During run:

- Progress bar shows coarse stage completion.
- Console Log shows live solver output.
- Live Telemetry lists pressure values over time.

### Step 7: Understand live run behavior

OpenMold watches solver stdout and attempts to parse:

- Simulation time
- Pressure
- Fill ratio
- Continuity error

When fill ratio reaches threshold (default 0.99 at outlet):

1. Solver is paused.
2. Outlet is switched from venting/open behavior to wall behavior.
3. Time step in control dictionary is reduced for packing stability.
4. Solver resumes for packing/cooling.

### Step 8: Confirm generated files

After or during run, verify key generated files exist inside your case:

- `system/blockMeshDict`
- `system/snappyHexMeshDict`
- `system/controlDict`
- `constant/thermophysicalProperties`
- `0/alpha.plastic.packing`

### Step 9: Export results package

1. Click Export Results.
2. OpenMold creates a compressed `.tar.gz` archive of the case.
3. GUI shows the archive output path.

Use this export for handoff, archival, or remote post-processing.

### Step 10: Open results in ParaView

1. Click Open in ParaView.
2. OpenMold generates a ParaView state script in the case directory.
3. ParaView launches with the `alpha.plastic` field preselected.

If ParaView does not launch, verify `paraview` is in system PATH.

## Troubleshooting Guide

### Problem: Solver command not found

Symptoms:

- Error mentions missing OpenFOAM binaries or `openInjMoldSim` not found.

Actions:

1. Verify `/opt/openfoam7/etc/bashrc` exists.
2. Verify solver path with:

	```bash
	bash -lc "source /opt/openfoam7/etc/bashrc && which openInjMoldSim"
	```

3. Fix OpenFOAM/solver installation and retry.

### Problem: Case path rejected

Symptoms:

- Error says path with spaces is unsupported.

Actions:

1. Move case folder to a path with no spaces.
2. Re-run from the new folder.

### Problem: Meshing stage fails

Symptoms:

- Failure during `surfaceFeatureExtract` or `snappyHexMesh`.

Actions:

1. Confirm CAD is watertight and valid.
2. Test with a known-good STL.
3. Reduce mesh refinement level in code if required.
4. Inspect OpenFOAM log text in GUI for geometry clues.

### Problem: No pressure telemetry shown

Symptoms:

- Simulation runs but Live Telemetry stays empty.

Actions:

1. This can happen when solver log text format differs.
2. Capture sample log lines from Console Log.
3. Adjust regex in `openmold/backend/parsers.py` to match your solver output format.

### Problem: ParaView button does nothing

Symptoms:

- Click action shows no ParaView window.

Actions:

1. Confirm ParaView is installed.
2. Run `paraview --version` in terminal.
3. Ensure GUI session can launch desktop apps.

## Recommended first-use checklist

1. Start with a simple STL geometry.
2. Use default patch names (`inlet`, `outlet`, `walls`).
3. Run one short case to validate environment.
4. Verify archive export and ParaView launch.
5. Move to production geometry only after baseline success.

## Notes

- This prototype expects OpenFOAM7 and `openInjMoldSim` to be installed in the runtime.
- Regex parsing is intentionally tolerant because solver log formats can vary between forks.
- A dedicated PyVista/VTK face-picking dock can be plugged into the current UI layout in the next iteration.