"""Launcher for dod - opens interactive terminal session.

When user double-clicks dod.exe, this:
1. Opens a terminal window
2. Shows welcome message
3. Keeps terminal open for interactive use
"""

import os
import sys
from pathlib import Path


def main():
    # If launched with arguments, run the CLI directly
    if len(sys.argv) > 1:
        from dod.cli import app
        app()
        return

    # Otherwise, launch interactive mode
    try:
        from dod.tui import run
        run()
    except KeyboardInterrupt:
        print("\nGoodbye!")


def print_banner():
    """Print welcome banner."""
    print("""
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║              Dev on Demand (dod)                          ║
║              GPU dev environments, one command            ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝

Commands:
  dod new <name>     Create new GPU project
  dod up             Start container & enter shell
  dod down           Stop container
  dod list           Show available GPU profiles
  dod doctor         Check system requirements
  dod --help         Show all commands

""")


def interactive_shell():
    """Run interactive command loop."""
    from dod.cli import app
    import subprocess

    while True:
        try:
            # Get user input
            cmd = input("dod> ").strip()

            if not cmd:
                continue

            if cmd in ("exit", "quit", "q"):
                print("Goodbye!")
                break

            if cmd == "help":
                cmd = "--help"

            # Parse and execute
            args = cmd.split()

            # Run as subprocess so we stay in the loop
            exe_path = sys.executable
            if getattr(sys, 'frozen', False):
                # Running as compiled exe
                exe_path = sys.executable
                result = subprocess.run([exe_path] + args)
            else:
                # Running as Python script
                result = subprocess.run([sys.executable, "-m", "dod.cli"] + args)

        except KeyboardInterrupt:
            print("\nUse 'exit' to quit")
        except EOFError:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()
