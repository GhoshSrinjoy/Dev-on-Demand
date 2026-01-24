"""Schema definitions for dod.yml configuration files.

This module defines the Pydantic models that validate and parse user configuration.
The schema is designed to be:
- Strict: no silent "latest" anywhere
- Composable: profiles can override base config
- Reproducible: generates pinned manifests
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator


class Distro(str, Enum):
    """Supported base distributions."""

    UBUNTU_22_04 = "ubuntu22.04"
    UBUNTU_24_04 = "ubuntu24.04"


class CudaVersion(str, Enum):
    """Supported CUDA versions."""

    CUDA_11_8 = "11.8"
    CUDA_12_1 = "12.1"
    CUDA_12_4 = "12.4"
    CUDA_12_6 = "12.6"


class BaseImage(BaseModel):
    """Base image specification - either explicit image or components."""

    # Option 1: explicit image tag
    image: str | None = None

    # Option 2: component-based (distro + cuda)
    distro: Distro | None = None
    cuda: CudaVersion | None = None

    @model_validator(mode="after")
    def validate_base(self) -> "BaseImage":
        has_image = self.image is not None
        has_components = self.distro is not None or self.cuda is not None

        if has_image and has_components:
            raise ValueError("Specify either 'image' or 'distro/cuda', not both")
        if not has_image and not has_components:
            raise ValueError("Must specify either 'image' or 'distro' + 'cuda'")
        if has_components and (self.distro is None or self.cuda is None):
            raise ValueError("Both 'distro' and 'cuda' are required when not using explicit image")

        return self

    def resolve_image_tag(self) -> str:
        """Return the concrete Docker image tag."""
        if self.image:
            return self.image

        # Map to NVIDIA CUDA images
        distro_map = {
            Distro.UBUNTU_22_04: "ubuntu22.04",
            Distro.UBUNTU_24_04: "ubuntu24.04",
        }
        distro_tag = distro_map[self.distro]
        return f"nvidia/cuda:{self.cuda.value}-devel-{distro_tag}"


class PytorchConfig(BaseModel):
    """PyTorch version configuration."""

    version: str = Field(..., description="PyTorch version (e.g., '2.7.0')")
    cuda: CudaVersion = Field(..., description="CUDA version for PyTorch wheel")
    index_url: str | None = Field(
        None,
        description="Custom PyTorch index URL (defaults to official PyTorch index)",
    )

    def get_index_url(self) -> str:
        """Get the pip index URL for this PyTorch version."""
        if self.index_url:
            return self.index_url
        # Use official PyTorch wheel index
        cuda_tag = self.cuda.value.replace(".", "")
        return f"https://download.pytorch.org/whl/cu{cuda_tag}"


class KernelsConfig(BaseModel):
    """GPU kernel library versions.

    All fields are optional - only include what you need.
    Setting a field to null/omitting it means "don't install".
    """

    flash_attn: str | None = Field(None, description="flash-attn version")
    triton: str | None = Field(None, description="triton version")
    xformers: str | None = Field(None, description="xformers version")
    mamba_ssm: str | None = Field(None, description="mamba-ssm version")
    causal_conv1d: str | None = Field(None, description="causal-conv1d version")

    def get_install_list(self) -> list[str]:
        """Return list of pip install specifications."""
        packages = []
        if self.flash_attn:
            packages.append(f"flash-attn=={self.flash_attn}")
        if self.triton:
            packages.append(f"triton=={self.triton}")
        if self.xformers:
            packages.append(f"xformers=={self.xformers}")
        if self.mamba_ssm:
            packages.append(f"mamba-ssm=={self.mamba_ssm}")
        if self.causal_conv1d:
            packages.append(f"causal-conv1d=={self.causal_conv1d}")
        return packages


class CacheMount(BaseModel):
    """Cache mount configuration for Docker build/runtime."""

    pip: bool = Field(True, description="Cache pip downloads")
    uv: bool = Field(True, description="Cache uv downloads")
    huggingface: bool = Field(True, description="Cache HuggingFace models")
    torch: bool = Field(True, description="Cache torch hub models")


class SystemConfig(BaseModel):
    """System-level configuration."""

    apt_packages: list[str] = Field(default_factory=list, description="Additional apt packages")
    env: dict[str, str] = Field(default_factory=dict, description="Environment variables")


class VSCodeConfig(BaseModel):
    """VS Code devcontainer settings."""

    extensions: list[str] = Field(
        default_factory=lambda: [
            "ms-python.python",
            "ms-python.vscode-pylance",
            "charliermarsh.ruff",
        ],
        description="VS Code extensions to install",
    )
    settings: dict = Field(default_factory=dict, description="VS Code settings overrides")


class ProjectConfig(BaseModel):
    """Project-specific configuration."""

    uv_sync: bool = Field(True, description="Run 'uv sync' on container start")
    working_dir: str = Field("/workspace", description="Working directory in container")
    command: str = Field("sleep infinity", description="Container command")
    post_create_command: str | None = Field(None, description="Command to run after container creation")


class DodConfig(BaseModel):
    """Root configuration schema for dod.yml.

    Example:
    ```yaml
    base:
      distro: ubuntu22.04
      cuda: "12.4"

    python: "3.11"

    pytorch:
      version: "2.7.0"
      cuda: "12.4"

    kernels:
      flash_attn: "2.6.3"
      triton: "3.1.0"

    system:
      apt_packages:
        - git
        - curl
      env:
        CUDA_VISIBLE_DEVICES: "0"

    caches:
      pip: true
      huggingface: true

    vscode:
      extensions:
        - ms-python.python

    project:
      uv_sync: true
      command: "sleep infinity"
    ```
    """

    # Profile reference (mutually exclusive with explicit config)
    profile: str | None = Field(None, description="Use a predefined profile by name")

    # Base image configuration
    base: BaseImage | None = None

    # Python version
    python: str | None = Field(None, description="Python version (e.g., '3.11')")

    # PyTorch configuration
    pytorch: PytorchConfig | None = None

    # GPU kernel libraries
    kernels: KernelsConfig = Field(default_factory=KernelsConfig)

    # System configuration
    system: SystemConfig = Field(default_factory=SystemConfig)

    # Cache mounts
    caches: CacheMount = Field(default_factory=CacheMount)

    # VS Code settings
    vscode: VSCodeConfig = Field(default_factory=VSCodeConfig)

    # Project settings
    project: ProjectConfig = Field(default_factory=ProjectConfig)

    @model_validator(mode="after")
    def validate_config(self) -> "DodConfig":
        """Validate that either profile OR explicit config is provided."""
        has_profile = self.profile is not None
        has_explicit = self.base is not None

        if has_profile and has_explicit:
            raise ValueError("Cannot specify both 'profile' and explicit configuration")

        # If no profile, require base config
        if not has_profile and not has_explicit:
            raise ValueError("Must specify either 'profile' or 'base' configuration")

        return self

    @classmethod
    def from_yaml(cls, path: Path) -> "DodConfig":
        """Load configuration from a YAML file."""
        with open(path) as f:
            data = yaml.safe_load(f)
        return cls.model_validate(data)

    @classmethod
    def from_yaml_string(cls, content: str) -> "DodConfig":
        """Load configuration from a YAML string."""
        data = yaml.safe_load(content)
        return cls.model_validate(data)


class ResolvedConfig(BaseModel):
    """Fully resolved configuration with all values pinned.

    This is the output of the resolver - no optionals, no profiles,
    just concrete values ready for rendering.
    """

    base_image: str = Field(..., description="Resolved Docker image tag")
    python_version: str = Field(..., description="Python version")
    pytorch_version: str = Field(..., description="PyTorch version")
    pytorch_cuda: str = Field(..., description="PyTorch CUDA version")
    pytorch_index_url: str = Field(..., description="PyTorch pip index URL")
    kernels: list[str] = Field(..., description="Kernel packages to install")
    apt_packages: list[str] = Field(..., description="System packages to install")
    env_vars: dict[str, str] = Field(..., description="Environment variables")
    caches: CacheMount = Field(..., description="Cache mount configuration")
    vscode_extensions: list[str] = Field(..., description="VS Code extensions")
    vscode_settings: dict = Field(..., description="VS Code settings")
    working_dir: str = Field(..., description="Container working directory")
    command: str = Field(..., description="Container command")
    post_create_command: str | None = Field(None, description="Post-create command")
    uv_sync: bool = Field(..., description="Whether to run uv sync")

    # Build strategy
    build_strategy: Literal["prebuilt", "local"] = Field(
        ..., description="Whether to use prebuilt image or build locally"
    )
    prebuilt_image: str | None = Field(None, description="Prebuilt image tag if using pull mode")
