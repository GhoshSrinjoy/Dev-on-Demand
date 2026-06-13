"""Tests for the devcontainer renderer.

Rather than full golden text files (brittle against whitespace churn), these assert
on the meaningful structure of each generated artifact: the kernel-install contract,
GPU reservations, valid JSON, and the prebuilt-vs-local build branch.
"""

from __future__ import annotations

import json

from dod.renderer import (
    render,
    render_compose,
    render_devcontainer_json,
    render_dockerfile,
)
from dod.resolver import resolve
from dod.schema import DodConfig


def _resolved(profile: str = "cuda124-torch25"):
    return resolve(DodConfig.model_validate({"profile": profile}))


def _kernel_run_lines(dockerfile: str) -> list[str]:
    return [
        line
        for line in dockerfile.splitlines()
        if line.startswith("RUN uv pip install") and "torch==" not in line
    ]


# --- Dockerfile ---------------------------------------------------------------


def test_dockerfile_installs_into_system_interpreter() -> None:
    # Without this, every `uv pip install` in the image fails ("no virtual environment").
    assert "ENV UV_SYSTEM_PYTHON=1" in render_dockerfile(_resolved())


def test_source_kernels_use_no_build_isolation() -> None:
    df = render_dockerfile(_resolved("cuda124-torch25-mamba"))
    for line in _kernel_run_lines(df):
        if any(k in line for k in ("flash-attn", "mamba-ssm", "causal-conv1d")):
            assert "--no-build-isolation" in line, line
        if "triton==" in line:
            # wheel-based kernels must NOT use the source-build flag
            assert "--no-build-isolation" not in line, line


def test_causal_conv1d_installed_before_mamba() -> None:
    # Regression: mamba-ssm's build imports causal-conv1d, so order matters.
    df = render_dockerfile(_resolved("cuda124-torch25-mamba"))
    lines = _kernel_run_lines(df)
    causal = next(i for i, ln in enumerate(lines) if "causal-conv1d" in ln)
    mamba = next(i for i, ln in enumerate(lines) if "mamba-ssm" in ln)
    assert causal < mamba


def test_minimal_profile_has_no_kernel_lines() -> None:
    df = render_dockerfile(_resolved("cuda124-minimal"))
    assert _kernel_run_lines(df) == []


# --- Compose ------------------------------------------------------------------


def test_compose_requests_all_gpus() -> None:
    compose = render_compose(_resolved())
    assert "driver: nvidia" in compose
    assert "capabilities: [gpu]" in compose
    assert "count: all" in compose


# --- devcontainer.json --------------------------------------------------------


def test_devcontainer_json_is_valid_and_complete() -> None:
    data = json.loads(render_devcontainer_json(_resolved()))
    assert data["dockerComposeFile"] == "compose.yml"
    assert data["service"] == "dev"
    assert data["workspaceFolder"] == "/workspace"
    assert "ms-python.python" in data["customizations"]["vscode"]["extensions"]


# --- build strategy branch ----------------------------------------------------


def test_local_strategy_writes_dockerfile() -> None:
    files = render(_resolved())
    assert files.dockerfile is not None


def test_prebuilt_strategy_skips_dockerfile() -> None:
    resolved = _resolved().model_copy(
        update={"build_strategy": "prebuilt", "prebuilt_image": "ghcr.io/acme/dod:tag"}
    )
    files = render(resolved)
    assert files.dockerfile is None
    assert f"DOD_IMAGE={resolved.prebuilt_image}" in files.env_file
