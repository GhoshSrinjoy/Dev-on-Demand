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

## Notes
- If `.devcontainer` already exists, it is reused.
- Inside the container, use `uv` with `--system` for install/sync/update/remove (fast and stable).
