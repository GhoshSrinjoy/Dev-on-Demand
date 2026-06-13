from __future__ import annotations

import os
import shlex
import subprocess
import sys
from collections import deque

from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

# --- Configuration: DoD Color Palette ---
DOD_BLUE = "#2d7ff9"
DOD_PURPLE = "#9c27b0"
DOD_CYAN = "#00d2ff"
DOD_WHITE = "#ffffff"
DOD_GREEN = "#00c853"
DOD_YELLOW = "#ffd600"

COMMANDS = [
    ("new <name>", "Create project"),
    ("init -i", "Pick packages"),
    ("up", "Start container"),
    ("up -d", "Start detached"),
    ("down", "Stop container"),
    ("shell", "Open shell"),
    ("run <cmd>", "Run command"),
    ("list", "GPU profiles"),
    ("doctor", "Check system"),
    ("help", "All commands"),
]

console = Console()


def make_layout() -> Layout:
    """Define the grid layout."""
    layout = Layout(name="root")

    layout.split(
        Layout(name="header", size=4),
        Layout(name="body"),
        Layout(name="footer", size=3),
    )

    # Split the body row into sidebar and main output
    layout["body"].split_row(
        Layout(name="side", size=40),
        Layout(name="stream"),
    )

    # Split sidebar into project info and commands
    layout["side"].split(
        Layout(name="stats", size=6),
        Layout(name="commands"),
    )

    return layout


def get_header() -> Panel:
    """Creates the title header."""
    grid = Table.grid(expand=True)
    grid.add_column(justify="center", ratio=1)

    title = Text(" Dev on Demand (dod) ", style=f"bold {DOD_WHITE}")
    subtitle = Text("GPU Dev Environments • One Command", style=f"{DOD_CYAN}")

    grid.add_row(title)
    grid.add_row(subtitle)

    return Panel(grid, style=f"{DOD_PURPLE}")


def get_stats_panel() -> Panel:
    """Generates the side panel with project info."""
    table = Table(show_header=False, expand=True, box=None, padding=(0, 1))
    table.add_column("Label", style=DOD_BLUE)
    table.add_column("Value", justify="right", style=DOD_WHITE)

    # Real project info
    from pathlib import Path
    cwd = Path.cwd()
    has_devcontainer = (cwd / ".devcontainer").exists()
    has_config = (cwd / "dod.yml").exists()

    table.add_row("Directory", cwd.name)
    table.add_row("Devcontainer", "Yes" if has_devcontainer else "No")
    table.add_row("Config", "Yes" if has_config else "No")

    return Panel(
        table,
        title="[bold white]PROJECT[/]",
        border_style=DOD_BLUE,
        padding=(0, 1),
    )


def get_commands_panel() -> Panel:
    """Command cheat-sheet."""
    table = Table(show_header=False, expand=True, box=None, padding=(0, 1))
    table.add_column("Cmd", style=DOD_CYAN, no_wrap=True)
    table.add_column("Desc", style=DOD_WHITE)

    for cmd, desc in COMMANDS:
        table.add_row(cmd, desc)

    return Panel(
        table,
        title="[bold white]COMMANDS[/]",
        border_style=DOD_BLUE,
        padding=(0, 1),
    )


def get_stream_panel(log_lines: deque[str]) -> Panel:
    """Shows command output."""
    if log_lines:
        visible = list(log_lines)[-20:]
        text_block = Text("\n".join(visible), style=DOD_WHITE)
    else:
        text_block = Text("Ready. Type a command to get started.\n\nTry: list, doctor, help", style=f"dim {DOD_CYAN}")

    return Panel(
        text_block,
        title="[bold white]OUTPUT[/]",
        border_style=DOD_CYAN,
        padding=(0, 1),
    )


def get_footer(status: str) -> Panel:
    """The input prompt area."""
    text = Text(f"> {status}", style=f"{DOD_WHITE}")
    text.append("  |  'exit' to quit", style=f"dim {DOD_CYAN}")
    return Panel(text, border_style=DOD_PURPLE)


def _build_cli_command(args: list[str]) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable] + args
    return [sys.executable, "-m", "dod.cli"] + args


def _is_interactive(args: list[str]) -> bool:
    if not args:
        return False
    cmd = args[0]
    if cmd == "up":
        return "-d" not in args and "--detach" not in args
    if cmd in ("shell", "run"):
        return True
    if cmd == "init" and ("-i" in args or "--interactive" in args):
        # The picker reads stdin, so it must run attached to the terminal.
        return True
    return False


def _run_command(raw: str, live: Live) -> tuple[str, int, list[str]]:
    try:
        args = shlex.split(raw, posix=False)
    except ValueError as exc:
        return raw, 1, [f"Invalid command: {exc}"]

    if not args:
        return raw, 0, []

    if args[0] == "dod":
        args = args[1:]
    if not args:
        return raw, 0, []

    if args[0] == "help":
        args = ["--help"]

    display_cmd = " ".join(args)
    cmdline = _build_cli_command(args)

    env = os.environ.copy()
    env["DOD_TUI"] = "1"

    if _is_interactive(args):
        live.stop()
        try:
            result = subprocess.run(cmdline, env=env)
            return display_cmd, result.returncode, ["(interactive command ran in terminal)"]
        finally:
            live.start()

    result = subprocess.run(cmdline, capture_output=True, text=True, env=env)
    output: list[str] = []
    if result.stdout:
        output.extend(result.stdout.rstrip().splitlines())
    if result.stderr:
        output.extend(result.stderr.rstrip().splitlines())
    return display_cmd, result.returncode, output


def run() -> None:
    layout = make_layout()
    log_lines: deque[str] = deque(maxlen=200)
    status = "Waiting for user input..."

    with Live(layout, refresh_per_second=8, screen=True, auto_refresh=False) as live:
        while True:
            layout["header"].update(get_header())
            layout["stats"].update(get_stats_panel())
            layout["commands"].update(get_commands_panel())
            layout["stream"].update(get_stream_panel(log_lines))
            layout["footer"].update(get_footer(status))
            live.refresh()

            cmd = console.input("dod> ").strip()
            if not cmd:
                status = "Waiting for user input..."
                continue

            if cmd in ("exit", "quit", "q"):
                break

            status = f"Running: {cmd}"
            layout["footer"].update(get_footer(status))
            live.refresh()

            display_cmd, code, output = _run_command(cmd, live)
            log_lines.append(f"$ dod {display_cmd}")
            if output:
                for line in output:
                    log_lines.append(line)
            else:
                log_lines.append("(no output)")
            if code != 0:
                log_lines.append(f"(exit {code})")

            status = f"Done (exit {code})"


if __name__ == "__main__":
    run()
