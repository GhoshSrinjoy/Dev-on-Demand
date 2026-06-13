"""Tests for the interactive picker's pure (non-prompting) logic and the
profile + kernel-override behavior it relies on in the resolver.
"""

from __future__ import annotations

from dod.interactive import build_config, config_to_yaml, minimal_profile_for
from dod.profiles import get_profile
from dod.resolver import resolve, validate_compatibility
from dod.schema import DodConfig


def test_build_config_profile_only() -> None:
    config = build_config("cuda124-torch25")
    assert config.profile == "cuda124-torch25"
    assert config.kernels.get_install_list() == []  # falls back to profile defaults


def test_build_config_with_kernel_override() -> None:
    config = build_config("cuda124-torch25", {"flash_attn": "2.7.3", "xformers": "0.0.28"})
    assert config.profile == "cuda124-torch25"
    assert set(config.kernels.get_install_list()) == {"flash-attn==2.7.3", "xformers==0.0.28"}


def test_kernel_override_replaces_profile_defaults_in_resolve() -> None:
    # Default profile bundles flash-attn + triton; overriding with only xformers
    # must yield exactly xformers (the latent "kernels ignored on profile" bug).
    config = build_config("cuda124-torch25", {"xformers": "0.0.28"})
    resolved = resolve(config)
    assert resolved.kernels == ["xformers==0.0.28"]


def test_no_override_keeps_profile_kernels() -> None:
    resolved = resolve(build_config("cuda124-torch25"))
    assert resolved.kernels == ["flash-attn==2.7.3", "triton==3.1.0"]


def test_picker_path_validates_kernel_overrides() -> None:
    # mamba without causal-conv1d, layered on a profile, must still be flagged.
    config = build_config("cuda124-torch25", {"mamba_ssm": "2.2.4"})
    errors = validate_compatibility(config)
    assert any(e.component == "mamba_ssm" and e.severity == "error" for e in errors)


def test_flash_attn_override_on_old_cuda_is_flagged() -> None:
    config = build_config("cuda118-torch24", {"flash_attn": "2.7.0"})
    errors = validate_compatibility(config)
    assert any(e.component == "flash_attn" and e.severity == "error" for e in errors)


def test_minimal_profile_matches_cuda_and_torch() -> None:
    # cuda124-torch25 has a kernel-free sibling at the same CUDA/PyTorch.
    minimal = minimal_profile_for(get_profile("cuda124-torch25"))
    p = get_profile(minimal)
    assert not any([p.flash_attn, p.triton, p.xformers, p.mamba_ssm, p.causal_conv1d])
    assert p.cuda == "12.4.1" and p.pytorch == "2.5.1"


def test_config_to_yaml_roundtrips() -> None:
    config = build_config("cuda124-torch25", {"flash_attn": "2.7.3"})
    yaml_text = config_to_yaml(config)
    assert "profile: cuda124-torch25" in yaml_text
    assert 'flash_attn: "2.7.3"' in yaml_text
    # The emitted YAML must parse back into an equivalent config.
    reparsed = DodConfig.from_yaml_string(yaml_text)
    assert reparsed.profile == "cuda124-torch25"
    assert reparsed.kernels.flash_attn == "2.7.3"


def test_config_to_yaml_profile_only_has_no_kernels_block() -> None:
    yaml_text = config_to_yaml(build_config("cuda124-minimal"))
    assert "kernels:" not in yaml_text
