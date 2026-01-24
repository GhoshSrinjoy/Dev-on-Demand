"""Build script for creating dod executable."""

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    project_root = Path(__file__).parent.parent
    dist_dir = project_root / "dist"
    build_dir = project_root / "build"

    print("Building dod executable...")
    print(f"Platform: {platform.system()} {platform.machine()}")
    print(f"Python: {sys.executable}")
    if os.environ.get("CONDA_DEFAULT_ENV"):
        print(f"Conda env: {os.environ.get('CONDA_DEFAULT_ENV')}")
    if str(project_root / ".venv") in sys.executable:
        print("Note: Using the project .venv interpreter.")
        print("If PyInstaller is missing, run this script with the env that has it.")

    try:
        import PyInstaller  # type: ignore
        print(f"PyInstaller: {PyInstaller.__version__}")
    except Exception:
        print("PyInstaller is not available in this Python interpreter.")
        print("Install it with: python -m pip install -e \".[build]\"")
        print("Then re-run: python scripts/build.py")
        sys.exit(1)

    # Clean previous builds
    print("Cleaning old build artifacts...")
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    if build_dir.exists():
        shutil.rmtree(build_dir)

    # Run PyInstaller
    print("Starting PyInstaller build...")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        str(project_root / "dod.spec"),
    ]

    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=project_root)

    if result.returncode != 0:
        print("Build failed!")
        sys.exit(1)

    print("Checking build output...")
    if platform.system() == "Windows":
        exe_name = "dod.exe"
    else:
        exe_name = "dod"

    exe_path = dist_dir / exe_name

    if exe_path.exists():
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print(f"\nBuild successful!")
        print(f"Executable: {exe_path}")
        print(f"Size: {size_mb:.1f} MB")
        print(f"\nHow to use:")
        print(f"  1. Double-click dod.exe -> Opens interactive terminal")
        print(f"  2. Or add to PATH and use: dod up, dod new, etc.")
    else:
        print("Build failed - executable not found")
        sys.exit(1)

    # Clean up build folder (not needed after build)
    if build_dir.exists():
        print("Cleaning build folder...")
        shutil.rmtree(build_dir)
        print(f"\nCleaned up build folder")


if __name__ == "__main__":
    main()
