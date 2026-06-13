"""Tests for the config resolver and its compatibility matrix.

The resolver turns user input (DodConfig) into a fully-pinned ResolvedConfig and
flags version mismatches. These tests lock in the known-good behaviour so changes
to the matrix or profile set are intentional.
"""

from __future__ import annotations

import pytest

from dod.profiles import DEFAULT_PROFILE, DEFAULT_REGISTRY, PROFILES
from dod.resolver import resolve, validate_compatibility
from dod.schema import DodConfig


def _explicit_config(**overrides) -> DodConfig:
    """Build an explicit (non-profile) config, overriding pieces per test."""
    data = {
        "base": {"distro": "ubuntu22.04", "cuda": "12.4"},
        "python": "3.11",
        "pytorch": {"version": "2.5.1", "cuda": "12.4"},
    }
    data.update(overrides)
    return DodConfig.model_validate(data)


# --- Profile resolution -------------------------------------------------------


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_every_profile_resolves(name: str) -> None:
    """Every bundled profile must resolve without raising."""
    resolved = resolve(DodConfig.model_validate({"profile": name}))
    assert resolved.base_image.startswith("nvidia/cuda:")
    assert resolved.python_version
    assert resolved.pytorch_version


def test_default_profile_kernels_are_pinned() -> None:
    resolved = resolve(DodConfig.model_validate({"profile": DEFAULT_PROFILE}))
    # No silent "latest": every kernel spec is an exact pin.
    assert resolved.kernels == ["flash-attn==2.7.3", "triton==3.1.0"]
    assert all("==" in spec for spec in resolved.kernels)


def test_profile_without_prebuilt_builds_locally() -> None:
    # All bundled profiles currently have has_prebuilt=False.
    resolved = resolve(DodConfig.model_validate({"profile": DEFAULT_PROFILE}))
    assert resolved.build_strategy == "local"
    assert resolved.prebuilt_image is None


def test_pytorch_index_url_matches_cuda() -> None:
    resolved = resolve(DodConfig.model_validate({"profile": DEFAULT_PROFILE}))
    assert resolved.pytorch_index_url == "https://download.pytorch.org/whl/cu124"


# --- Prebuilt image wiring ----------------------------------------------------


def test_prefer_prebuilt_opts_into_registry_image() -> None:
    resolved = resolve(
        DodConfig.model_validate({"profile": DEFAULT_PROFILE}),
        registry="ghcr.io/acme/dod",
        prefer_prebuilt=True,
    )
    assert resolved.build_strategy == "prebuilt"
    assert resolved.prebuilt_image.startswith("ghcr.io/acme/dod:")


def test_default_registry_is_used_when_unspecified() -> None:
    resolved = resolve(
        DodConfig.model_validate({"profile": DEFAULT_PROFILE}), prefer_prebuilt=True
    )
    assert resolved.prebuilt_image.startswith(DEFAULT_REGISTRY + ":")


def test_prefer_prebuilt_is_ignored_with_custom_kernels() -> None:
    # A prebuilt image bakes the profile's kernels, so a custom set forces local.
    resolved = resolve(
        DodConfig.model_validate({"profile": DEFAULT_PROFILE, "kernels": {"xformers": "0.0.28"}}),
        prefer_prebuilt=True,
    )
    assert resolved.build_strategy == "local"
    assert resolved.prebuilt_image is None


# --- Compatibility matrix -----------------------------------------------------


def test_profiles_are_pre_validated() -> None:
    """Profiles skip validation entirely (they are curated)."""
    assert validate_compatibility(DodConfig.model_validate({"profile": DEFAULT_PROFILE})) == []


def test_explicit_known_good_combo_has_no_errors() -> None:
    assert validate_compatibility(_explicit_config()) == []


def test_flash_attn_requires_modern_cuda() -> None:
    # flash-attn 2.7.x needs CUDA >= 12.0; pairing it with 11.8 is an error.
    cfg = _explicit_config(
        base={"distro": "ubuntu22.04", "cuda": "11.8"},
        python="3.10",
        pytorch={"version": "2.4.1", "cuda": "11.8"},
        kernels={"flash_attn": "2.7.0"},
    )
    errors = validate_compatibility(cfg)
    fa = [e for e in errors if e.component == "flash_attn"]
    assert len(fa) == 1
    assert fa[0].severity == "error"


def test_mamba_requires_causal_conv1d() -> None:
    cfg = _explicit_config(kernels={"mamba_ssm": "2.2.4"})
    errors = validate_compatibility(cfg)
    mamba = [e for e in errors if e.component == "mamba_ssm"]
    assert len(mamba) == 1
    assert mamba[0].severity == "error"


def test_mamba_with_causal_conv1d_is_ok() -> None:
    cfg = _explicit_config(kernels={"mamba_ssm": "2.2.4", "causal_conv1d": "1.5.0"})
    assert [e for e in validate_compatibility(cfg) if e.component == "mamba_ssm"] == []


def test_mismatched_pytorch_cuda_warns() -> None:
    # base image CUDA 12.4 but PyTorch built for 12.1 -> warning, not error.
    cfg = _explicit_config(pytorch={"version": "2.5.1", "cuda": "12.1"})
    warnings = [e for e in validate_compatibility(cfg) if e.severity == "warning"]
    assert any(e.component == "pytorch" for e in warnings)
