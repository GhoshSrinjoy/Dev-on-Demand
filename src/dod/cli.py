"""CLI for Dev on Demand (dod).

Zero-config GPU dev environments. Just run:
    dod up      # Start container and drop into shell
    dod down    # Stop container
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Annotated, Callable, TypeVar

import typer
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from dod import __version__
from dod.profiles import DEFAULT_PROFILE, DEFAULT_REGISTRY, get_profile, list_profiles
from dod.project import detect_project
from dod.renderer import render
from dod.resolver import resolve
from dod.schema import DodConfig

app = typer.Typer(
    name="dod",
    help="Dev on Demand - GPU dev environments, one command.",
    no_args_is_help=True,
)
console = Console()

CONFIG_FILENAME = "dod.yml"
T = TypeVar("T")


def _use_progress() -> bool:
    return os.environ.get("DOD_TUI") != "1" and os.environ.get("DOD_NO_PROGRESS") != "1"


def _is_tui_mode() -> bool:
    return os.environ.get("DOD_TUI") == "1"


def _run_steps(steps: list[tuple[str, Callable[[], T]]]) -> list[T]:
    if not _use_progress():
        results = []
        for desc, func in steps:
            rprint(f"[dim]{desc}...[/dim]")
            results.append(func())
        return results

    with Progress(
        SpinnerColumn(),
        BarColumn(),
        TextColumn("{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as progress:
        task_id = progress.add_task("Working...", total=len(steps))
        results = []
        for desc, func in steps:
            progress.update(task_id, description=desc)
            results.append(func())
            progress.advance(task_id)
        return results


def _run_subprocess(cmd: list[str], *, fail_msg: str, not_found_msg: str) -> None:
    try:
        subprocess.run(cmd, check=True)
    except FileNotFoundError:
        rprint(f"[red]{not_found_msg}[/red]")
        raise typer.Exit(1)
    except subprocess.CalledProcessError as e:
        rprint(f"[red]{fail_msg}[/red]")
        raise typer.Exit(e.returncode)


def _registry() -> str:
    """Registry for prebuilt images; override with $DOD_REGISTRY."""
    return os.environ.get("DOD_REGISTRY") or DEFAULT_REGISTRY


def get_project_root() -> Path:
    return Path.cwd()


def find_config() -> Path | None:
    """Find dod.yml in current directory or parents."""
    current = Path.cwd()
    for parent in [current, *current.parents]:
        config_path = parent / CONFIG_FILENAME
        if config_path.exists():
            return config_path
    return None


def ensure_devcontainer(
    project_root: Path,
    profile: str | None = None,
    *,
    quiet: bool = False,
    prefer_prebuilt: bool = False,
) -> tuple[Path, str | None, str | None]:
    """Ensure .devcontainer exists, create if not."""
    compose_file = project_root / ".devcontainer" / "compose.yml"

    if compose_file.exists():
        return compose_file, None, None

    # Auto-generate devcontainer
    if not quiet:
        rprint("[dim]No .devcontainer found, generating...[/dim]")

    # Detect project
    detected = detect_project(project_root)
    project_type = detected.project_type.value
    if detected.project_type.value != "unknown":
        if not quiet:
            rprint(f"[dim]Detected project type: {detected.project_type.value}[/dim]")

    # Use profile or default
    profile_name = profile or DEFAULT_PROFILE
    get_profile(profile_name)  # Validate it exists

    # Generate minimal config
    config_dict = {
        "profile": profile_name,
        "project": {
            "uv_sync": detected.project_type.value == "uv",
            "working_dir": "/workspace",
            "command": "sleep infinity",
        },
    }

    # Set post-create command based on project type
    install_cmd = detected.get_install_command()
    if install_cmd:
        config_dict["project"]["post_create_command"] = install_cmd

    config = DodConfig.model_validate(config_dict)
    resolved = resolve(config, registry=_registry(), prefer_prebuilt=prefer_prebuilt)
    rendered = render(resolved)
    rendered.write(project_root)

    if not quiet:
        rprint(
            f"[green]Generated .devcontainer/[/green] using profile [cyan]{profile_name}[/cyan]"
        )

    return compose_file, profile_name, project_type


@app.command()
def up(
    profile: Annotated[
        str | None,
        typer.Option("--profile", "-p", help="GPU profile to use"),
    ] = None,
    build: Annotated[
        bool,
        typer.Option("--build", "-b", help="Force rebuild"),
    ] = False,
    detach: Annotated[
        bool,
        typer.Option("--detach", "-d", help="Run in background, don't attach shell"),
    ] = False,
    pull: Annotated[
        bool,
        typer.Option("--pull", help="Use a prebuilt image from the registry instead of building"),
    ] = False,
) -> None:
    """Start GPU environment and drop into shell.

    Examples:
        dod up                    # Start with defaults, drop into bash
        dod up -p cuda121-torch24 # Use specific profile
        dod up -d                 # Start in background
        dod up -b                 # Force rebuild
        dod up --pull             # Pull a prebuilt image (set $DOD_REGISTRY to override)
    """
    project_root = get_project_root()

    compose_file: Path | None = None
    profile_used: str | None = None

    def _prepare() -> None:
        nonlocal compose_file, profile_used
        compose_file, profile_used, _ = ensure_devcontainer(
            project_root, profile, quiet=True, prefer_prebuilt=pull
        )

    def _start() -> None:
        if compose_file is None:
            raise typer.Exit(1)
        cmd = ["docker", "compose", "-f", str(compose_file), "up", "-d"]
        if build:
            cmd.insert(-1, "--build")
        _run_subprocess(
            cmd,
            fail_msg="Failed to start container",
            not_found_msg="Docker not found. Is Docker installed and running?",
        )

    _run_steps(
        [
            ("Preparing devcontainer", _prepare),
            ("Starting container", _start),
        ]
    )

    if compose_file is None:
        raise typer.Exit(1)

    rprint("[green]Container running.[/green]")
    if profile_used:
        rprint(f"[dim]Profile: {profile_used}[/dim]")

    # Drop into shell unless detached
    if not detach:
        rprint("[dim]Attaching to container...[/dim]\n")
        exec_cmd = ["docker", "compose", "-f", str(compose_file), "exec", "dev", "bash"]
        try:
            subprocess.run(exec_cmd)
        except KeyboardInterrupt:
            pass


@app.command()
def down() -> None:
    """Stop and remove the container."""
    project_root = get_project_root()
    compose_file = project_root / ".devcontainer" / "compose.yml"

    if not compose_file.exists():
        rprint("[yellow]No container to stop.[/yellow]")
        return

    cmd = ["docker", "compose", "-f", str(compose_file), "down"]

    _run_steps(
        [
            (
                "Stopping container",
                lambda: _run_subprocess(
                    cmd,
                    fail_msg="Failed to stop container",
                    not_found_msg="Docker not found. Is Docker installed and running?",
                ),
            )
        ]
    )
    rprint("[green]Container stopped.[/green]")


@app.command()
def shell() -> None:
    """Open a shell in the running container."""
    project_root = get_project_root()
    compose_file = project_root / ".devcontainer" / "compose.yml"

    if not compose_file.exists():
        rprint("[red]No .devcontainer found. Run [cyan]dod up[/cyan] first.[/red]")
        raise typer.Exit(1)

    exec_cmd = ["docker", "compose", "-f", str(compose_file), "exec", "dev", "bash"]

    try:
        subprocess.run(exec_cmd)
    except subprocess.CalledProcessError:
        rprint("[red]Container not running. Run [cyan]dod up[/cyan] first.[/red]")
        raise typer.Exit(1)
    except KeyboardInterrupt:
        pass


@app.command()
def run(
    command: Annotated[list[str], typer.Argument(help="Command to run in container")],
) -> None:
    """Run a command inside the container.

    Examples:
        dod run python train.py
        dod run nvidia-smi
        dod run pytest
    """
    project_root = get_project_root()
    compose_file = project_root / ".devcontainer" / "compose.yml"

    if not compose_file.exists():
        rprint("[red]No .devcontainer found. Run [cyan]dod up[/cyan] first.[/red]")
        raise typer.Exit(1)

    exec_cmd = ["docker", "compose", "-f", str(compose_file), "exec", "dev"] + list(command)

    try:
        result = subprocess.run(exec_cmd)
        raise typer.Exit(result.returncode)
    except subprocess.CalledProcessError as e:
        raise typer.Exit(e.returncode)


def _read_workspace_folder(project_root: Path) -> str:
    """Read workspaceFolder from devcontainer.json (defaults to /workspace)."""
    dc = project_root / ".devcontainer" / "devcontainer.json"
    try:
        data = json.loads(dc.read_text())
    except (OSError, json.JSONDecodeError):
        return "/workspace"
    folder = data.get("workspaceFolder")
    return folder if isinstance(folder, str) and folder else "/workspace"


def dev_container_uri(project_root: Path, workspace_folder: str) -> str:
    """Build the VS Code dev-container folder URI.

    Format: vscode-remote://dev-container+<hex>/<workspace_folder>
    where <hex> is the hex-encoded absolute host path to the folder containing
    .devcontainer, and the path component is the workspace folder *inside* the
    container. This is what the Dev Containers extension uses to open a folder
    already attached, instead of opening it locally and prompting to reopen.
    """
    host_path = str(project_root.resolve())
    hex_path = host_path.encode("utf-8").hex()
    return f"vscode-remote://dev-container+{hex_path}{workspace_folder}"


@app.command(name="open")
def open_vscode(
    no_attach: Annotated[
        bool,
        typer.Option(
            "--no-attach",
            help="Open the folder locally and click 'Reopen in Container' yourself",
        ),
    ] = False,
) -> None:
    """Open VS Code attached to the dev container.

    By default this opens VS Code already attached to the container using a
    dev-container remote URI. Use --no-attach if the Dev Containers extension
    isn't installed or its build differs from dod's compose setup.
    """
    project_root = get_project_root()

    code_cmd = shutil.which("code")
    if not code_cmd:
        rprint("[red]VS Code 'code' command not found in PATH.[/red]")
        rprint(
            "[dim]Enable it from VS Code: Command Palette -> "
            "'Shell Command: Install code command in PATH'.[/dim]"
        )
        raise typer.Exit(1)

    ensure_devcontainer(project_root, quiet=True)

    if no_attach:
        _run_subprocess(
            [code_cmd, str(project_root)],
            fail_msg="Failed to open VS Code",
            not_found_msg="VS Code 'code' command not found in PATH.",
        )
        rprint("[dim]Click 'Reopen in Container' when prompted.[/dim]")
        return

    workspace_folder = _read_workspace_folder(project_root)
    uri = dev_container_uri(project_root, workspace_folder)
    _run_subprocess(
        [code_cmd, "--folder-uri", uri],
        fail_msg="Failed to open VS Code",
        not_found_msg="VS Code 'code' command not found in PATH.",
    )
    rprint("[green]Opening VS Code attached to the container...[/green]")
    rprint(
        "[dim]First launch builds/starts the container. If VS Code opens "
        "unattached, install the 'Dev Containers' extension or run "
        "[cyan]dod open --no-attach[/cyan].[/dim]"
    )


@app.command()
def new(
    name: Annotated[str, typer.Argument(help="Project directory name")],
    profile: Annotated[
        str | None,
        typer.Option("--profile", "-p", help="GPU profile to use"),
    ] = None,
    template: Annotated[
        str,
        typer.Option("--template", "-t", help="Project template"),
    ] = "minimal",
) -> None:
    """Create a new project with GPU environment.

    Examples:
        dod new my-project                    # Create minimal project
        dod new my-project -t train           # Create training project
        dod new my-project -p cuda121-torch24 # Use specific profile
    """
    project_root = Path.cwd() / name

    if project_root.exists():
        rprint(f"[red]Directory already exists:[/red] {project_root}")
        raise typer.Exit(1)

    profile_name = profile or DEFAULT_PROFILE
    template_used = template

    def _create_dir() -> None:
        project_root.mkdir(parents=True)

    def _create_files() -> None:
        nonlocal template_used
        if template == "minimal":
            _create_minimal_template(project_root, name, quiet=True)
        elif template == "train":
            _create_train_template(project_root, name, quiet=True)
        else:
            template_used = "minimal"
            _create_minimal_template(project_root, name, quiet=True)

    def _write_devcontainer() -> None:
        config_dict = {
            "profile": profile_name,
            "project": {
                "uv_sync": True,
                "working_dir": "/workspace",
                "command": "sleep infinity",
                "post_create_command": "uv sync",
            },
        }

        config = DodConfig.model_validate(config_dict)
        resolved = resolve(config, registry=_registry())
        rendered = render(resolved)
        rendered.write(project_root)

    _run_steps(
        [
            ("Creating project folder", _create_dir),
            ("Generating template files", _create_files),
            ("Writing devcontainer", _write_devcontainer),
        ]
    )

    rprint(f"[green]Project created.[/green] {project_root}")
    if template_used != template:
        rprint(f"[yellow]Unknown template '{template}', used minimal.[/yellow]")
    rprint(f"[dim]Profile: {profile_name}[/dim]")
    rprint(f"[dim]Next: cd {name} && dod up[/dim]")


def _create_minimal_template(project_root: Path, name: str, *, quiet: bool = False) -> None:
    """Create a minimal Python project."""
    # pyproject.toml
    pyproject = f"""\
[project]
name = "{name}"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "torch",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
"""
    (project_root / "pyproject.toml").write_text(pyproject)

    # src directory
    src_dir = project_root / "src" / name.replace("-", "_")
    src_dir.mkdir(parents=True)
    (src_dir / "__init__.py").write_text("")

    # main.py
    main_py = """\
import torch

def main():
    print(f"PyTorch version: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")

if __name__ == "__main__":
    main()
"""
    (src_dir / "main.py").write_text(main_py)

    # .gitignore
    gitignore = """\
__pycache__/
*.pyc
.venv/
.env
*.egg-info/
dist/
build/
.devcontainer/
dod.lock
"""
    (project_root / ".gitignore").write_text(gitignore)

    if not quiet:
        rprint("  Created pyproject.toml")
        rprint(f"  Created src/{name.replace('-', '_')}/main.py")


def _create_train_template(project_root: Path, name: str, *, quiet: bool = False) -> None:
    """Create a training-focused project."""
    # pyproject.toml
    pyproject = f"""\
[project]
name = "{name}"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "torch",
    "transformers",
    "datasets",
    "accelerate",
    "wandb",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
"""
    (project_root / "pyproject.toml").write_text(pyproject)

    # src directory
    src_dir = project_root / "src" / name.replace("-", "_")
    src_dir.mkdir(parents=True)
    (src_dir / "__init__.py").write_text("")

    # train.py
    train_py = """\
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer
from datasets import load_dataset

def main():
    # Check GPU
    print(f"CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")
        print(f"Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")

    # TODO: Add your training code here
    print("Ready to train!")

if __name__ == "__main__":
    main()
"""
    (src_dir / "train.py").write_text(train_py)

    # config directory
    config_dir = project_root / "configs"
    config_dir.mkdir()
    (config_dir / "train.yaml").write_text("""\
# Training configuration
model:
  name: "gpt2"

training:
  batch_size: 8
  learning_rate: 5e-5
  epochs: 3
""")

    # data directory
    (project_root / "data").mkdir()
    (project_root / "data" / ".gitkeep").write_text("")

    # .gitignore
    gitignore = """\
__pycache__/
*.pyc
.venv/
.env
*.egg-info/
dist/
build/
.devcontainer/
dod.lock
wandb/
outputs/
checkpoints/
data/*
!data/.gitkeep
"""
    (project_root / ".gitignore").write_text(gitignore)

    if not quiet:
        rprint("  Created pyproject.toml (with torch, transformers, datasets)")
        rprint(f"  Created src/{name.replace('-', '_')}/train.py")
        rprint("  Created configs/train.yaml")
        rprint("  Created data/")


@app.command()
def init(
    profile: Annotated[
        str,
        typer.Option("--profile", "-p", help="Profile to use"),
    ] = DEFAULT_PROFILE,
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Overwrite existing files"),
    ] = False,
    interactive: Annotated[
        bool,
        typer.Option("--interactive", "-i", help="Pick profile and kernels interactively"),
    ] = False,
) -> None:
    """Generate dod.yml config file (optional - dod up works without it)."""
    project_root = get_project_root()
    config_path = project_root / CONFIG_FILENAME

    if config_path.exists() and not force:
        rprint(f"[yellow]Config already exists:[/yellow] {config_path}")
        rprint("Use --force to overwrite.")
        raise typer.Exit(1)

    if interactive:
        from dod.interactive import config_to_yaml, select_config

        config = select_config(console)
        config_path.write_text(config_to_yaml(config))
        rprint(f"[green]Created:[/green] {config_path}")
        rprint(f"[dim]Profile: {config.profile}[/dim]")
        rprint("[dim]Run 'dod up' to start the environment.[/dim]")
        return

    # Generate config
    config_content = f"""\
# Dev on Demand configuration
# Most users don't need this file - just run 'dod up'

profile: {profile}

# Uncomment to customize:
# kernels:
#   flash_attn: "2.6.3"
#   triton: "3.1.0"
#   mamba_ssm: "2.2.2"

# system:
#   apt_packages:
#     - ffmpeg
#   env:
#     CUDA_VISIBLE_DEVICES: "0"
"""

    def _detect() -> None:
        detect_project(project_root)

    def _write() -> None:
        config_path.write_text(config_content)

    _run_steps(
        [
            ("Detecting project", _detect),
            ("Writing config", _write),
        ]
    )
    rprint(f"[green]Created:[/green] {config_path}")
    rprint("[dim]Run 'dod up' to start the environment.[/dim]")


@app.command(name="list")
def list_cmd() -> None:
    """List available GPU profiles."""
    profiles = list_profiles()

    if _is_tui_mode():
        # Plain text output for TUI
        print("GPU Profiles:")
        print("-" * 60)
        for p in profiles:
            kernels = []
            if p.flash_attn:
                kernels.append("flash-attn")
            if p.triton:
                kernels.append("triton")
            if p.xformers:
                kernels.append("xformers")
            if p.mamba_ssm:
                kernels.append("mamba")
            kernel_str = ", ".join(kernels) if kernels else "-"
            stack = f"CUDA {p.cuda} / PyTorch {p.pytorch} / Python {p.python}"
            default = " (default)" if p.name == DEFAULT_PROFILE else ""
            print(f"{p.name}{default}")
            print(f"  Stack: {stack}")
            print(f"  Kernels: {kernel_str}")
        print("-" * 60)
        print("Usage: dod up -p <profile-name>")
        return

    table = Table(title="GPU Profiles", show_header=True)
    table.add_column("Profile", style="cyan")
    table.add_column("Stack")
    table.add_column("Kernels")

    for p in profiles:
        kernels = []
        if p.flash_attn:
            kernels.append("flash-attn")
        if p.triton:
            kernels.append("triton")
        if p.xformers:
            kernels.append("xformers")
        if p.mamba_ssm:
            kernels.append("mamba")
        kernel_str = ", ".join(kernels) if kernels else "-"

        stack = f"CUDA {p.cuda} / PyTorch {p.pytorch} / Python {p.python}"
        default = " (default)" if p.name == DEFAULT_PROFILE else ""

        table.add_row(p.name + default, stack, kernel_str)

    console.print(table)
    rprint("\nUsage: [cyan]dod up -p cuda121-torch24[/cyan]")


@app.command()
def doctor() -> None:
    """Check system requirements."""
    checks: list[tuple[str, bool, str]] = []

    def _check_docker() -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["docker", "info"], capture_output=True, text=True, timeout=10
            )
            ok = result.returncode == 0
            msg = "Running" if ok else "Not running"
        except FileNotFoundError:
            ok = False
            msg = "Not installed"
        except Exception as e:
            ok = False
            msg = str(e)
        return ok, msg

    def _check_gpu() -> tuple[bool, str]:
        try:
            result = subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--gpus",
                    "all",
                    "nvidia/cuda:12.4.1-base-ubuntu22.04",
                    "nvidia-smi",
                    "-L",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            ok = result.returncode == 0
            if ok:
                gpus = [
                    line
                    for line in result.stdout.strip().split("\n")
                    if line.startswith("GPU")
                ]
                msg = f"{len(gpus)} GPU(s) available"
            else:
                msg = "No GPU access"
        except Exception:
            ok = False
            msg = "Check failed"
        return ok, msg

    def _check_wsl() -> tuple[bool, str]:
        try:
            result = subprocess.run(["wsl", "--status"], capture_output=True, timeout=5)
            ok = result.returncode == 0
            msg = "Available" if ok else "Not configured"
        except Exception:
            ok = False
            msg = "Not available"
        return ok, msg

    steps: list[tuple[str, Callable[[], tuple[bool, str]]]] = [
        ("Checking Docker", _check_docker),
        ("Checking NVIDIA GPU", _check_gpu),
    ]
    if sys.platform == "win32":
        steps.append(("Checking WSL2", _check_wsl))

    results = _run_steps(steps)
    checks.append(("Docker", *results[0]))
    checks.append(("NVIDIA GPU", *results[1]))
    if sys.platform == "win32":
        checks.append(("WSL2", *results[2]))

    # Print
    if _is_tui_mode():
        # Plain text output for TUI
        print("DoD System Check")
        print("-" * 40)
        for name, ok, msg in checks:
            icon = "OK" if ok else "FAIL"
            print(f"  [{icon}] {name}: {msg}")
        print("-" * 40)
        if all(ok for _, ok, _ in checks):
            print("Ready! Run 'dod up' to start.")
        else:
            print("Some checks failed.")
        return

    rprint(Panel.fit("[bold]DoD System Check[/bold]"))
    for name, ok, msg in checks:
        icon = "[green]✓[/green]" if ok else "[red]✗[/red]"
        rprint(f"  {icon} {name}: {msg}")

    if all(ok for _, ok, _ in checks):
        rprint("\n[green]Ready![/green] Run [cyan]dod up[/cyan] to start.")
    else:
        rprint("[yellow]Some checks failed.[/yellow]")


@app.command()
def version() -> None:
    """Show version."""
    rprint(f"dod {__version__}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
