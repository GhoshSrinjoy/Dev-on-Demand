# Dev on Demand (dod)

Zero-config GPU dev environments. One command to generate a devcontainer, start it, and work inside it.

## What it does
- Auto-detects project type and generates `.devcontainer` if missing.
- Starts/stops a GPU-ready container with a simple CLI.
- Works as a Python CLI and a packaged Windows exe.

## Commands
| Command | Description |
| --- | --- |
| `dod new my-project` | Create new project + devcontainer |
| `dod new my-project -t train` | Create training-focused project |
| `dod new my-project -p cuda121-torch24` | Use specific GPU profile |
| `dod up` | Start container + drop into shell |
| `dod up -d` | Start in background |
| `dod down` | Stop container |
| `dod shell` | Open another shell |
| `dod run python train.py` | Run command in container |
| `dod open` | Open VS Code |
| `dod list` | List GPU profiles |
| `dod doctor` | Check system requirements |

## Workflows
1) New project from scratch
```
dod new my-ml-project -t train
cd my-ml-project
dod up
```
2) Existing project
```
cd my-existing-project
dod up
```

## Templates
| Template | What you get |
| --- | --- |
| `minimal` | Basic torch project |
| `train` | torch + transformers + datasets + wandb + config structure |

## Notes
- If `.devcontainer` already exists, it is reused.
- Inside the container, use `uv` for install/sync/update/remove (fast and stable).

## Known Issues
- BUG1: `dist/dod.exe` currently uses a hardcoded TUI and does not render the full CLI output/tables. The exe UI needs to be wired to the CLI rendering pipeline (tui.py style integrated with cli.py output).
- BUG2: Container operations (download/update/install/remove) still use pip/poetry in places. Requirement: use `uv` for all package operations inside containers.

