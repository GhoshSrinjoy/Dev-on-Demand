"""Project detection and environment setup.

Detects the user's project type and configures the container
to install their dependencies automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class ProjectType(str, Enum):
    """Detected project types."""
    UV = "uv"                    # pyproject.toml with uv.lock
    POETRY = "poetry"           # pyproject.toml with poetry
    PIP = "pip"                 # requirements.txt
    PYPROJECT = "pyproject"     # pyproject.toml (generic)
    SETUP_PY = "setup_py"       # setup.py
    UNKNOWN = "unknown"         # No Python project detected


@dataclass
class DetectedProject:
    """Information about a detected project."""

    project_type: ProjectType
    root: Path
    python_version: str | None = None  # From pyproject.toml if specified

    # What files exist
    has_pyproject: bool = False
    has_uv_lock: bool = False
    has_poetry_lock: bool = False
    has_requirements: bool = False
    has_setup_py: bool = False

    def get_install_command(self) -> str:
        """Get the command to install project dependencies."""
        match self.project_type:
            case ProjectType.UV:
                return "uv sync --frozen"
            case ProjectType.POETRY:
                return "poetry install --no-interaction"
            case ProjectType.PIP:
                return "pip install -r requirements.txt"
            case ProjectType.PYPROJECT:
                return "pip install -e ."
            case ProjectType.SETUP_PY:
                return "pip install -e ."
            case ProjectType.UNKNOWN:
                return ""

    def get_post_create_commands(self) -> list[str]:
        """Get commands to run after container creation."""
        cmds = []

        install_cmd = self.get_install_command()
        if install_cmd:
            # Add error handling so container doesn't fail if deps fail
            cmds.append(f"{install_cmd} || echo 'Warning: dependency install failed'")

        return cmds


def detect_project(path: Path) -> DetectedProject:
    """Detect the project type in a directory."""

    has_pyproject = (path / "pyproject.toml").exists()
    has_uv_lock = (path / "uv.lock").exists()
    has_poetry_lock = (path / "poetry.lock").exists()
    has_requirements = (path / "requirements.txt").exists()
    has_setup_py = (path / "setup.py").exists()

    python_version = None

    # Try to extract Python version from pyproject.toml
    if has_pyproject:
        python_version = _extract_python_version(path / "pyproject.toml")

    # Determine project type (order matters - most specific first)
    if has_pyproject and has_uv_lock:
        project_type = ProjectType.UV
    elif has_pyproject and has_poetry_lock:
        project_type = ProjectType.POETRY
    elif has_requirements:
        project_type = ProjectType.PIP
    elif has_pyproject:
        project_type = ProjectType.PYPROJECT
    elif has_setup_py:
        project_type = ProjectType.SETUP_PY
    else:
        project_type = ProjectType.UNKNOWN

    return DetectedProject(
        project_type=project_type,
        root=path,
        python_version=python_version,
        has_pyproject=has_pyproject,
        has_uv_lock=has_uv_lock,
        has_poetry_lock=has_poetry_lock,
        has_requirements=has_requirements,
        has_setup_py=has_setup_py,
    )


def _extract_python_version(pyproject_path: Path) -> str | None:
    """Extract Python version requirement from pyproject.toml."""
    try:
        import tomllib
    except ImportError:
        # Python < 3.11
        try:
            import tomli as tomllib
        except ImportError:
            return None

    try:
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        # Check for requires-python
        requires = data.get("project", {}).get("requires-python", "")
        if requires:
            # Extract version like ">=3.10" -> "3.10"
            import re
            match = re.search(r"(\d+\.\d+)", requires)
            if match:
                return match.group(1)

        return None
    except Exception:
        return None
