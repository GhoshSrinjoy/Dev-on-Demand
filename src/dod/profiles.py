"""Bundled known-good profiles.

These profiles represent tested, compatible combinations of CUDA, PyTorch,
and kernel libraries. Using a profile is the fastest path because we can
point to prebuilt images.
"""

from __future__ import annotations

from dataclasses import dataclass

# Where prebuilt profile images live. Override per-invocation with $DOD_REGISTRY.
# Must be lowercase (Docker reference requirement); matches the GHCR owner.
DEFAULT_REGISTRY = "ghcr.io/ghoshsrinjoy/dod"


@dataclass
class Profile:
    """A known-good configuration profile."""

    name: str
    description: str
    distro: str
    cuda: str
    python: str
    pytorch: str
    pytorch_cuda: str
    flash_attn: str | None = None
    triton: str | None = None
    xformers: str | None = None
    mamba_ssm: str | None = None
    causal_conv1d: str | None = None

    # Whether a prebuilt image exists for this profile
    # Set to False until we publish images to a registry
    has_prebuilt: bool = False

    def get_prebuilt_tag(self, registry: str = DEFAULT_REGISTRY) -> str:
        """Generate the prebuilt image tag for this profile."""
        parts = [
            f"cuda{self.cuda.replace('.', '')}",
            f"torch{self.pytorch.replace('.', '')}",
            f"py{self.python.replace('.', '')}",
        ]
        if self.flash_attn:
            parts.append(f"fa{self.flash_attn.replace('.', '')}")
        if self.triton:
            parts.append(f"tri{self.triton.replace('.', '')}")
        if self.mamba_ssm:
            parts.append(f"mamba{self.mamba_ssm.replace('.', '')}")
        return f"{registry}:{'-'.join(parts)}"


# Known-good profiles - tested combinations
# CUDA image format: nvidia/cuda:<version>-devel-ubuntu<version>
# PyTorch wheels: https://download.pytorch.org/whl/cu<cuda_version>
# Sources:
#   - PyTorch: https://pytorch.org/get-started/previous-versions/
#   - Flash-attn: https://github.com/Dao-AILab/flash-attention/releases
#   - Triton: https://pypi.org/project/triton/
#   - Mamba: https://pypi.org/project/mamba-ssm/
#   - CUDA images: https://hub.docker.com/r/nvidia/cuda/tags
PROFILES: dict[str, Profile] = {
    # CUDA 12.4 + PyTorch 2.5.1 (recommended for modern GPUs)
    # Verified: PyTorch 2.5.1 supports cu124, flash-attn 2.7.x works with CUDA 12.x
    "cuda124-torch25": Profile(
        name="cuda124-torch25",
        description="CUDA 12.4 + PyTorch 2.5.1 (recommended)",
        distro="ubuntu22.04",
        cuda="12.4.1",
        python="3.11",
        pytorch="2.5.1",
        pytorch_cuda="12.4",
        flash_attn="2.7.3",
        triton="3.1.0",
    ),
    # CUDA 12.4 + PyTorch 2.5.1 + Mamba (state space models)
    # mamba-ssm 2.2.4 is stable with PyTorch 2.5/2.6, causal-conv1d >= 1.4.0 required
    "cuda124-torch25-mamba": Profile(
        name="cuda124-torch25-mamba",
        description="CUDA 12.4 + PyTorch 2.5.1 + Mamba",
        distro="ubuntu22.04",
        cuda="12.4.1",
        python="3.11",
        pytorch="2.5.1",
        pytorch_cuda="12.4",
        flash_attn="2.7.3",
        triton="3.1.0",
        mamba_ssm="2.2.4",
        causal_conv1d="1.5.0.post8",
    ),
    # CUDA 12.1 + PyTorch 2.4.1 (wider compatibility)
    # PyTorch 2.4.1 officially supports cu121
    "cuda121-torch24": Profile(
        name="cuda121-torch24",
        description="CUDA 12.1 + PyTorch 2.4.1 (stable)",
        distro="ubuntu22.04",
        cuda="12.1.1",
        python="3.11",
        pytorch="2.4.1",
        pytorch_cuda="12.1",
        flash_attn="2.6.3",
        triton="3.0.0",
    ),
    # CUDA 11.8 + PyTorch 2.4.1 (older GPUs like RTX 20xx, GTX 10xx)
    # PyTorch 2.4.1 supports cu118, flash-attn 2.6.x works with CUDA 11.8+
    "cuda118-torch24": Profile(
        name="cuda118-torch24",
        description="CUDA 11.8 + PyTorch 2.4.1 (older GPUs)",
        distro="ubuntu22.04",
        cuda="11.8.0",
        python="3.10",
        pytorch="2.4.1",
        pytorch_cuda="11.8",
        flash_attn="2.6.3",
        triton="2.3.1",
    ),
    # Minimal profiles - fastest build, no extra kernels
    # Use these if you don't need flash-attn/triton and want faster container builds
    "cuda124-minimal": Profile(
        name="cuda124-minimal",
        description="CUDA 12.4 + PyTorch 2.5.1 only (fast build)",
        distro="ubuntu22.04",
        cuda="12.4.1",
        python="3.11",
        pytorch="2.5.1",
        pytorch_cuda="12.4",
    ),
    "cuda118-minimal": Profile(
        name="cuda118-minimal",
        description="CUDA 11.8 + PyTorch 2.4.1 only (fast build)",
        distro="ubuntu22.04",
        cuda="11.8.0",
        python="3.10",
        pytorch="2.4.1",
        pytorch_cuda="11.8",
    ),
}

# Default profile - most users should use this
DEFAULT_PROFILE = "cuda124-torch25"


def get_profile(name: str) -> Profile:
    """Get a profile by name."""
    if name not in PROFILES:
        available = ", ".join(sorted(PROFILES.keys()))
        raise ValueError(f"Unknown profile: {name}. Available profiles: {available}")
    return PROFILES[name]


def list_profiles() -> list[Profile]:
    """List all available profiles."""
    return list(PROFILES.values())
