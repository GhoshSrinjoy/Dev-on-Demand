"""Tests for CLI helpers that have logic worth pinning.

Focus on the dev-container URI builder, since a wrong path encoding silently
opens a broken VS Code window instead of attaching.
"""

from __future__ import annotations

import json

from dod.cli import _read_workspace_folder, dev_container_uri


def test_dev_container_uri_shape_and_roundtrip(tmp_path) -> None:
    uri = dev_container_uri(tmp_path, "/workspace")

    assert uri.startswith("vscode-remote://dev-container+")
    assert uri.endswith("/workspace")

    hex_part = uri[len("vscode-remote://dev-container+") : -len("/workspace")]
    decoded = bytes.fromhex(hex_part).decode("utf-8")
    assert decoded == str(tmp_path.resolve())


def test_dev_container_uri_uses_custom_workspace_folder(tmp_path) -> None:
    uri = dev_container_uri(tmp_path, "/code")
    assert uri.endswith("/code")


def test_read_workspace_folder_defaults_when_missing(tmp_path) -> None:
    assert _read_workspace_folder(tmp_path) == "/workspace"


def test_read_workspace_folder_reads_devcontainer_json(tmp_path) -> None:
    dc = tmp_path / ".devcontainer"
    dc.mkdir()
    (dc / "devcontainer.json").write_text(json.dumps({"workspaceFolder": "/code"}))
    assert _read_workspace_folder(tmp_path) == "/code"


def test_read_workspace_folder_tolerates_bad_json(tmp_path) -> None:
    dc = tmp_path / ".devcontainer"
    dc.mkdir()
    (dc / "devcontainer.json").write_text("{ not valid json")
    assert _read_workspace_folder(tmp_path) == "/workspace"
