from __future__ import annotations

from pathlib import Path


class OpenFOAMEnvironmentError(RuntimeError):
    pass


def validate_case_path(case_dir: Path) -> None:
    path_str = str(case_dir)
    if " " in path_str:
        raise OpenFOAMEnvironmentError(
            "OpenFOAM tools do not support spaces in the case path. "
            f"Please move the case to a path without spaces: {path_str}"
        )


def build_shell_prefix(foam_bashrc: Path) -> str:
    if not foam_bashrc.exists():
        raise OpenFOAMEnvironmentError(
            f"OpenFOAM bashrc was not found at: {foam_bashrc}"
        )
    return f"source {foam_bashrc} && "
