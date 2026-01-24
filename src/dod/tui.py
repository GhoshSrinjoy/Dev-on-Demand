from __future__ import annotations

import os
import random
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

# --- Configuration: The Gemini Color Palette ---
GEMINI_BLUE = "#2d7ff9"
GEMINI_PURPLE = "#9c27b0"
GEMINI_CYAN = "#00d2ff"
GEMINI_WHITE = "#ffffff"

COMMANDS = [
    ("new <name>", "Create new GPU project"),
    ("up [-d]", "Start container"),
    ("down", "Stop container"),
    ("list", "Show GPU profiles"),
    ("doctor", "Check system"),
    ("--help", "Show all commands"),
]

console = Console()


def make_layout() -> Layout:
    """Define the grid layout with FIXED sizes to prevent stretching."""
    layout = Layout(name="root")

    # We use 'size' instead of 'ratio'.
    # This forces the layout to be exactly this tall, bringing the footer up.
    layout.split(
        Layout(name="header", size=4),       # Top Title
        Layout(name="body", size=15),        # Main content
        Layout(name="spacer", size=2),       # The padding row
        Layout(name="footer", size=3),       # Input/footer area
    )

    # Split the body row into sidebar and main stream
    layout["body"].split_row(
        Layout(name="side", ratio=1),
        Layout(name="stream", ratio=2),
    )

    # Split sidebar into stats and commands
    layout["side"].split(
        Layout(name="stats", size=7),
        Layout(name="commands", size=8),
    )

    return layout


def get_header() -> Panel:
    """Creates the gradient title."""
    grid = Table.grid(expand=True)
    grid.add_column(justify="center", ratio=1)

    title = Text(" ✧ GEMINI TUI SYSTEMS ✧ ", style=f"bold {GEMINI_WHITE}")
    subtitle = Text("AI ARCHITECTURE • NEURAL LINK ESTABLISHED", style=f"{GEMINI_CYAN}")

    grid.add_row(title)
    grid.add_row(subtitle)

    return Panel(grid, style=f"{GEMINI_PURPLE}")


def get_stats_panel() -> Panel:
    """Generates the side panel with system stats."""
    table = Table(show_header=False, expand=True, box=None, padding=(0, 1))
    table.add_column("Stat", style=GEMINI_BLUE)
    table.add_column("Value", justify="right", style=GEMINI_WHITE)

    # Fake stats
    cpu_usage = random.randint(12, 45)
    mem_usage = random.randint(40, 60)
    neural_load = random.randint(88, 99)

    table.add_row("CPU CORE", f"{cpu_usage}%")
    table.add_row("MEMORY", f"{mem_usage}%")
    table.add_row("NEURAL NET", f"{neural_load}%")
    table.add_row("LATENCY", f"{random.randint(10, 40)}ms")
    table.add_row("CONTEXT", "1M TOKENS")

    return Panel(
        table,
        title="[bold white]SYSTEM DIAGNOSTICS[/]",
        border_style=GEMINI_BLUE,
        padding=(0, 1),
    )


def get_commands_panel() -> Panel:
    """Command cheat-sheet."""
    table = Table(show_header=False, expand=True, box=None, padding=(0, 1))
    table.add_column("Cmd", style=GEMINI_CYAN, no_wrap=True)
    table.add_column("Desc", style=GEMINI_WHITE)

    for cmd, desc in COMMANDS:
        table.add_row(cmd, desc)

    return Panel(
        table,
        title="[bold white]COMMANDS[/]",
        border_style=GEMINI_BLUE,
        padding=(0, 1),
    )


def _make_stream_markup() -> str:
    lines = []
    chars = "010101XYGEMINIµ∆Ω"
    colors = [GEMINI_BLUE, GEMINI_PURPLE, GEMINI_CYAN]

    for _ in range(10):
        line_str = ""
        for _ in range(40):
            char = random.choice(chars)
            color = random.choice(colors)
            if random.random() > 0.8:
                line_str += f"[{GEMINI_WHITE}]{char}[/]"
            else:
                line_str += f"[{color}]{char}[/]"
        lines.append(line_str)

    return "\n".join(lines)


def get_stream_panel(log_lines: deque[str]) -> Panel:
    """Shows command output, or a data stream when idle."""
    if log_lines:
        visible = list(log_lines)[-10:]
        text_block = Text("\n".join(visible), style=GEMINI_WHITE)
    else:
        text_block = Text.from_markup(_make_stream_markup())

    return Panel(
        text_block,
        title="[bold white]DATA STREAM[/]",
        border_style=GEMINI_CYAN,
        padding=(1, 2),
    )


def get_footer(status: str) -> Panel:
    """The input prompt area."""
    text = Text(f" > {status}", style=f"dim {GEMINI_WHITE}")
    text.append("  (type 'exit' to quit)", style=f"{GEMINI_CYAN}")
    return Panel(text, border_style=GEMINI_PURPLE)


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
