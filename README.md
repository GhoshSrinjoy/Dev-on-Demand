# Dev on Demand (dod)

Zero-config GPU dev environments. One command to generate a devcontainer, start it, and work inside it.

![Dev on Demand dashboard](assets/dod-terminal.svg)

## What it does
- Auto-detects project type and generates `.devcontainer` if missing.
- Starts/stops a GPU-ready container with a simple CLI.
- Works as a Python CLI and a packaged Windows exe.

## Requirements

- **Docker Desktop**, running (use the WSL2 backend on Windows).
- **NVIDIA GPU** with a recent driver, plus the NVIDIA Container Toolkit so Docker can pass the GPU into containers.
- **WSL2** on Windows.
- **VS Code** with the **Dev Containers** extension (needed for `dod open`).
- To install from source: **Python 3.10+** and [uv](https://docs.astral.sh/uv/).

After installing, run `dod doctor` to check Docker, the GPU, and WSL2.

## Install

### Option A - Python (any OS)

Installs the `dod` command onto your PATH:

```bash
git clone https://github.com/GhoshSrinjoy/Dev-on-Demand.git
cd Dev-on-Demand
uv tool install .        # or: pipx install .   or: pip install .
dod --help
```

### Option B - Standalone Windows exe

Builds a single `dod.exe` that needs no Python at runtime:

```bat
git clone https://github.com/GhoshSrinjoy/Dev-on-Demand.git
cd Dev-on-Demand
build.bat
```
The executable is written to `dist\dod.exe`. Copy it to a folder on your PATH, then
run `dod` from any terminal. Double-clicking `dod.exe` opens the interactive dashboard.

## Commands
| Command | Description |
| --- | --- |
| `dod new my-project` | Create new project + devcontainer |
| `dod new my-project -t train` | Create training-focused project |
| `dod new my-project -p cuda121-torch24` | Use specific GPU profile |
| `dod init -i` | Pick profile + GPU kernels interactively |
| `dod up` | Start container + drop into shell |
| `dod up -d` | Start in background |
| `dod up --pull` | Use a prebuilt image instead of building |
| `dod down` | Stop container |
| `dod shell` | Open another shell |
| `dod run python train.py` | Run command in container |
| `dod open` | Open VS Code attached to the container |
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

## Installing GPU Kernels (inside container)

Use `uv` with `--system` flag to install packages:

**Flash Attention:**

```bash
# Install
uv pip install flash-attn --no-build-isolation --system

# Test
python -c "
import torch
from flash_attn import flash_attn_func
q = torch.randn(1, 8, 128, 64, device='cuda', dtype=torch.float16)
k = torch.randn(1, 8, 128, 64, device='cuda', dtype=torch.float16)
v = torch.randn(1, 8, 128, 64, device='cuda', dtype=torch.float16)
out = flash_attn_func(q, k, v)
print(f'Flash Attention works! Output: {out.shape}')
"
```

**Mamba:**

```bash
# Install (builds from source to match your PyTorch version)
uv pip install causal-conv1d --no-binary causal-conv1d --system
uv pip install mamba-ssm --no-binary mamba-ssm --no-build-isolation --system

# Test
python -c "
import torch
from mamba_ssm import Mamba
model = Mamba(d_model=256, d_state=16, d_conv=4, expand=2).cuda()
x = torch.randn(1, 64, 256, device='cuda')
out = model(x)
print(f'Mamba works! Output: {out.shape}')
"
```

**Quick GPU check:**

```bash
python -c "
import torch
print(f'CUDA: {torch.cuda.is_available()}')
print(f'GPU: {torch.cuda.get_device_name(0)}')
print(f'Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB')
"
```

## Interactive setup

Not sure which profile or kernels you need? Let the picker walk you through it:

```bash
dod init -i
```

It shows the available GPU profiles, lets you pick one, and (optionally) toggle
individual kernels (flash-attn, triton, xformers, mamba-ssm, causal-conv1d) with
versions. Your choices are validated against the profile's CUDA version and
written to `dod.yml`. Then run `dod up`.

## Prebuilt images

By default `dod up` builds the image locally. Once profile images have been
published to a registry, skip the build and pull instead:

```bash
dod up --pull                       # pull from the default registry
DOD_REGISTRY=ghcr.io/you/dod dod up --pull   # or your own registry
```

`--pull` is ignored when you've customized kernels (a prebuilt image bakes the
profile's exact kernel set, so a custom set falls back to a local build).

Publishing is automated by [.github/workflows/publish-images.yml](.github/workflows/publish-images.yml),
which builds one image per profile and pushes it to GHCR. To build/push locally:

```bash
python scripts/publish_image.py --profile all --push
```

## Notes
- If `.devcontainer` already exists, it is reused.
- Inside the container, use `uv` with `--system` for install/sync/update/remove (fast and stable).

[See how Dev on Demand works, step by step](https://ghoshsrinjoy.github.io/projects/dev-on-demand/). More of my work: [projects](https://ghoshsrinjoy.github.io/projects/) and [machine learning playgrounds](https://ghoshsrinjoy.github.io/spaces/) that run in your browser.
