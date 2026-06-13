# dod — Prompt for continuing the project

This prompt reflects the **current state of the repo** (not a greenfield build). `dod` already
exists as a working Python CLI; this prompt is written to hand to an AI engineer to *extend* it.

---

## **The Prompt**

> **Role:** Act as an Expert DevOps/MLOps Software Engineer joining an existing project.
>
> **Context — the tool already exists.** `dod` (Dev On Demand) is a working Python CLI that solves Windows ML "dependency hell" by generating a Linux GPU devcontainer and running the user's code inside it. **Do not propose rewrites or alternative languages — the stack is settled.** Read the codebase before suggesting anything.
>
> **Current stack & distribution:**
>
> * Python 3.10+, **Typer** (CLI), **Rich** (output/TUI), **Pydantic** (config schema), **PyYAML**, **packaging**.
> * Shipped as a standalone Windows `dod.exe` via **PyInstaller** (`dod.spec`, `build.bat`); entry point `launcher.py` runs the Rich TUI dashboard with no args, or the Typer CLI with args.
>
> **Current architecture (a resolve→render pipeline):**
>
> * `schema.py` — Pydantic models: user-facing `DodConfig` (`dod.yml`) → fully-pinned `ResolvedConfig`. Strict, no silent "latest."
> * `profiles.py` — known-good `(CUDA, PyTorch, Python, kernels)` combos (default `cuda124-torch25`); kernels = flash-attn / triton / xformers / mamba-ssm / causal-conv1d.
> * `resolver.py` — resolves a profile or explicit config and validates a CUDA/Torch/kernel **compatibility matrix**.
> * `renderer.py` — emits `.devcontainer/{devcontainer.json, compose.yml, Dockerfile, .env}` + a pinned `dod.lock`. GPU access via NVIDIA base images + compose `deploy.resources.reservations.devices`.
> * `project.py` — auto-detects uv/poetry/pip/pyproject/setup.py and picks the right install command.
> * `cli.py` — commands: `up`, `down`, `shell`, `run`, `open`, `new`, `init`, `list`, `doctor`, `version`. `dod up` is the zero-config path (auto-generates `.devcontainer` if missing); `init` only writes an optional `dod.yml`.
>
> **Known gaps — this is the work I want done. For each, read the relevant module first, then propose a design before coding:**
>
> 1. **True interactive package selection.** The original vision (a checkbox/menu wizard to pick ML packages + GPU profile) is unbuilt — today it's profile flags + hand-edited YAML. Build a Rich-based interactive picker that produces a valid `DodConfig`, reusing `profiles.py` and `resolver.py`'s validation. Decide how it fits with the existing `tui.py` dashboard.
> 2. **Publish & use prebuilt images.** All profiles have `has_prebuilt=False` and the registry is a placeholder, so every run builds locally. Design the GHCR build/publish flow and wire `build_strategy="prebuilt"` so common profiles pull instead of build.
> 3. **Fix kernel installs in the generated Dockerfile.** `renderer.py` only special-cases `flash-attn`; `mamba-ssm`/`causal-conv1d` need `--no-build-isolation` and source builds (which is why the README makes users install them manually). Make the rendered Dockerfile install all profile kernels correctly and reproducibly.
> 4. **Seamless VS Code attach.** `dod open` runs `code .` and relies on the user clicking "Reopen in Container." Make it open the folder already attached (e.g. a `vscode-remote://dev-container+<hex>` URI), with a graceful fallback.
> 5. **Tests.** There are none. Add `pytest` coverage starting with the resolver compatibility matrix and the renderer's generated-file output (golden-file style).
>
> **Cross-platform constraint:** host is Windows (WSL2 + Docker Desktop), target container is Linux/CUDA. `doctor` already checks Docker, GPU, and WSL2 — keep that working.
>
> **For whichever gap I point you at, deliver:** (a) a short design note on how it fits the existing pipeline, (b) the implementation matching the current code style (`from __future__ import annotations`, type hints, ruff rules in `pyproject.toml`), and (c) the tests. Touch only what the task needs; flag anything that would change the public CLI or `dod.yml` schema.

---

## **Why this version works better**

* **Matches reality:** Describes the tool that exists (Python/Typer/Rich/Pydantic, resolve→render pipeline) instead of asking the AI to re-decide settled questions like language choice or `dod init` as the entry point.
* **Points at real work:** Lists the actual open gaps (interactive picker, prebuilt images, kernel install bug, seamless VS Code attach, tests) rather than re-describing already-built features.
* **Forces grounding:** Tells the AI to read each module and propose a design before coding, and to match the existing code style — so changes fit the codebase instead of fighting it.
