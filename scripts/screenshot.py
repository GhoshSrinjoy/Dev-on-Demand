"""Render a screenshot of the dod dashboard to assets/dod-terminal.svg.

Reuses the real dashboard panels from dod.tui and exports them with Rich's SVG
writer, so the image is a faithful, reproducible render of the TUI (no flaky
window-grab needed). Regenerate with:

    python scripts/screenshot.py
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

# Allow running straight from the repo without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from rich.console import Console  # noqa: E402

from dod import tui  # noqa: E402

# A plausible session: the output panel shows a finished `dod doctor` run.
SAMPLE_OUTPUT = [
    "$ dod doctor",
    "DoD System Check",
    "  [OK] Docker: Running",
    "  [OK] NVIDIA GPU: 1 GPU(s) available",
    "  [OK] WSL2: Available",
    "Ready! Run 'dod up' to start.",
]


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "assets" / "dod-terminal.svg"
    out.parent.mkdir(parents=True, exist_ok=True)

    console = Console(record=True, width=100, height=30)

    layout = tui.make_layout()
    log_lines: deque[str] = deque(SAMPLE_OUTPUT, maxlen=200)
    layout["header"].update(tui.get_header())
    layout["stats"].update(tui.get_stats_panel())
    layout["commands"].update(tui.get_commands_panel())
    layout["stream"].update(tui.get_stream_panel(log_lines))
    layout["footer"].update(tui.get_footer("Done (exit 0)"))

    console.print(layout)
    console.save_svg(str(out), title="Dev on Demand")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
