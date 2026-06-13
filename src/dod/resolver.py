"""Configuration resolver with compatibility validation.

The resolver takes a DodConfig (user input) and produces a ResolvedConfig
(concrete, pinned values ready for rendering).

Key responsibilities:
1. Resolve profile references to concrete values
2. Fill in defaults where needed
3. Validate version compatibility (CUDA/Torch/kernel matrix)
4. Determine build strategy (prebuilt vs local)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from packaging.version import Version

from dod.profiles import DEFAULT_REGISTRY, PROFILES, get_profile
from dod.schema import CudaVersion, DodConfig, KernelsConfig, ResolvedConfig


@dataclass
class CompatibilityError:
    """Describes a version compatibility issue."""

    component: str
    message: str
    severity: Literal["error", "warning"]


# Known compatibility matrix
# Maps (CUDA version, PyTorch version) -> compatible
# Source: https://pytorch.org/get-started/previous-versions/
TORCH_CUDA_COMPAT: dict[tuple[str, str], bool] = {
    # PyTorch 2.5.x (latest stable)
    ("12.4", "2.5"): True,
    ("12.1", "2.5"): True,
    ("11.8", "2.5"): True,
    # PyTorch 2.4.x
    ("12.4", "2.4"): True,
    ("12.1", "2.4"): True,
    ("11.8", "2.4"): True,
    # PyTorch 2.3.x
    ("12.1", "2.3"): True,
    ("11.8", "2.3"): True,
    # PyTorch 2.2.x
    ("12.1", "2.2"): True,
    ("11.8", "2.2"): True,
    # PyTorch 2.1.x
    ("12.1", "2.1"): True,
    ("11.8", "2.1"): True,
    # PyTorch 2.0.x
    ("11.8", "2.0"): True,
    ("11.7", "2.0"): True,
}

# Flash-Attention compatibility (requires specific CUDA versions)
# Source: https://github.com/Dao-AILab/flash-attention
# FlashAttention-2 requires CUDA 12.0+ (they recommend 11.8+ for older versions)
FA_MIN_CUDA: dict[str, str] = {
    "2.7": "12.0",  # FA 2.7.x requires CUDA 12.0+
    "2.6": "11.8",
    "2.5": "11.8",
    "2.4": "11.7",
}

# Triton compatibility
# Source: https://pypi.org/project/triton/
# Triton 3.x requires CUDA 12.x, bundled CUDA toolchain since 3.2.0
TRITON_CUDA_COMPAT: dict[str, list[str]] = {
    "3.1": ["12.1", "12.4"],
    "3.0": ["12.1", "12.4"],
    "2.3": ["11.8", "12.1", "12.4"],
    "2.2": ["11.8", "12.1"],
}


def _version_major_minor(v: str) -> str:
    """Extract major.minor from version string."""
    parts = v.split(".")
    return f"{parts[0]}.{parts[1]}" if len(parts) >= 2 else v


def _validate_kernels(kernels: KernelsConfig, cuda_ver: str) -> list[CompatibilityError]:
    """Validate GPU kernel choices against a CUDA version (major.minor string)."""
    errors: list[CompatibilityError] = []

    # Flash-Attention requires a minimum CUDA version
    if kernels.flash_attn:
        fa_ver = _version_major_minor(kernels.flash_attn)
        if fa_ver in FA_MIN_CUDA and Version(cuda_ver) < Version(FA_MIN_CUDA[fa_ver]):
            errors.append(
                CompatibilityError(
                    component="flash_attn",
                    message=f"flash-attn {fa_ver}.x requires CUDA >= {FA_MIN_CUDA[fa_ver]}, "
                    f"but you have {cuda_ver}",
                    severity="error",
                )
            )

    # Triton works with a known set of CUDA versions
    if kernels.triton:
        tri_ver = _version_major_minor(kernels.triton)
        if tri_ver in TRITON_CUDA_COMPAT and cuda_ver not in TRITON_CUDA_COMPAT[tri_ver]:
            compatible = ", ".join(TRITON_CUDA_COMPAT[tri_ver])
            errors.append(
                CompatibilityError(
                    component="triton",
                    message=f"Triton {tri_ver}.x works best with CUDA {compatible}, you have {cuda_ver}",
                    severity="warning",
                )
            )

    # Mamba requires causal_conv1d
    if kernels.mamba_ssm and not kernels.causal_conv1d:
        errors.append(
            CompatibilityError(
                component="mamba_ssm",
                message="mamba-ssm requires causal-conv1d. Add 'causal_conv1d' to your config.",
                severity="error",
            )
        )

    return errors


def validate_compatibility(config: DodConfig) -> list[CompatibilityError]:
    """Validate version compatibility and return any issues."""
    errors: list[CompatibilityError] = []

    if config.profile:
        # Curated profiles are pre-validated, but a user may layer kernel
        # overrides on top of one (e.g. via the interactive picker) - check those
        # against the profile's CUDA version.
        if config.kernels.get_install_list():
            profile = get_profile(config.profile)
            errors += _validate_kernels(config.kernels, _version_major_minor(profile.cuda))
        return errors

    if not config.pytorch or not config.base:
        return errors

    # Get CUDA version
    if config.base.cuda:
        cuda_ver = config.base.cuda.value
    else:
        # Can't validate without knowing CUDA version
        return errors

    torch_ver = _version_major_minor(config.pytorch.version)
    torch_cuda = config.pytorch.cuda.value

    # Check PyTorch CUDA wheel compatibility
    if torch_cuda != cuda_ver:
        errors.append(
            CompatibilityError(
                component="pytorch",
                message=f"PyTorch CUDA version ({torch_cuda}) doesn't match base image CUDA ({cuda_ver}). "
                f"This may cause issues. Consider aligning them.",
                severity="warning",
            )
        )

    # Check known Torch/CUDA compatibility
    compat_key = (cuda_ver, torch_ver)
    if compat_key not in TORCH_CUDA_COMPAT:
        errors.append(
            CompatibilityError(
                component="pytorch",
                message=f"CUDA {cuda_ver} + PyTorch {torch_ver} is not in the known-good compatibility matrix. "
                f"This combination may work but hasn't been tested.",
                severity="warning",
            )
        )

    errors += _validate_kernels(config.kernels, cuda_ver)
    return errors


def resolve(
    config: DodConfig,
    registry: str = DEFAULT_REGISTRY,
    *,
    prefer_prebuilt: bool = False,
) -> ResolvedConfig:
    """Resolve a user config into a fully pinned configuration.

    Args:
        config: User configuration from dod.yml
        registry: Docker registry for prebuilt images
        prefer_prebuilt: Opt in to pulling a prebuilt image for the profile
            (e.g. `dod up --pull`) even if the profile isn't marked as published.

    Returns:
        ResolvedConfig with all values pinned
    """
    if config.profile:
        # Use profile values
        profile = get_profile(config.profile)

        # A user-supplied kernels block (e.g. from the interactive picker)
        # replaces the profile's kernel set; otherwise use the profile defaults.
        override = config.kernels.get_install_list()
        if override:
            kernels = override
        else:
            kernels = []
            if profile.flash_attn:
                kernels.append(f"flash-attn=={profile.flash_attn}")
            if profile.triton:
                kernels.append(f"triton=={profile.triton}")
            if profile.xformers:
                kernels.append(f"xformers=={profile.xformers}")
            if profile.mamba_ssm:
                kernels.append(f"mamba-ssm=={profile.mamba_ssm}")
            if profile.causal_conv1d:
                kernels.append(f"causal-conv1d=={profile.causal_conv1d}")

        # Determine build strategy. A prebuilt image bakes the profile's exact
        # kernels, so a custom kernel override forces a local build.
        use_prebuilt = (profile.has_prebuilt or prefer_prebuilt) and not override
        build_strategy: Literal["prebuilt", "local"] = "prebuilt" if use_prebuilt else "local"
        prebuilt_image = profile.get_prebuilt_tag(registry) if use_prebuilt else None

        # Get PyTorch index URL
        cuda_tag = profile.pytorch_cuda.replace(".", "")
        pytorch_index = f"https://download.pytorch.org/whl/cu{cuda_tag}"

        return ResolvedConfig(
            base_image=f"nvidia/cuda:{profile.cuda}-devel-{profile.distro}",
            python_version=profile.python,
            pytorch_version=profile.pytorch,
            pytorch_cuda=profile.pytorch_cuda,
            pytorch_index_url=pytorch_index,
            kernels=kernels,
            apt_packages=config.system.apt_packages,
            env_vars=config.system.env,
            caches=config.caches,
            vscode_extensions=config.vscode.extensions,
            vscode_settings=config.vscode.settings,
            working_dir=config.project.working_dir,
            command=config.project.command,
            post_create_command=config.project.post_create_command,
            uv_sync=config.project.uv_sync,
            build_strategy=build_strategy,
            prebuilt_image=prebuilt_image,
        )

    # Explicit configuration
    assert config.base is not None
    assert config.pytorch is not None
    assert config.python is not None

    return ResolvedConfig(
        base_image=config.base.resolve_image_tag(),
        python_version=config.python,
        pytorch_version=config.pytorch.version,
        pytorch_cuda=config.pytorch.cuda.value,
        pytorch_index_url=config.pytorch.get_index_url(),
        kernels=config.kernels.get_install_list(),
        apt_packages=config.system.apt_packages,
        env_vars=config.system.env,
        caches=config.caches,
        vscode_extensions=config.vscode.extensions,
        vscode_settings=config.vscode.settings,
        working_dir=config.project.working_dir,
        command=config.project.command,
        post_create_command=config.project.post_create_command,
        uv_sync=config.project.uv_sync,
        # Custom configs always build locally (no prebuilt)
        build_strategy="local",
        prebuilt_image=None,
    )
