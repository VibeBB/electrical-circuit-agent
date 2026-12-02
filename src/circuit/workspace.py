"""Workspace path validation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def workspace_schema(schema: dict[str, Any]) -> dict[str, Any]:
    return {
        **schema,
        "properties": {
            **schema.get("properties", {}),
            "workspace": {
                "type": "string",
                "description": "Absolute path of the selected conversation workspace.",
            },
        },
        "required": [*schema.get("required", []), "workspace"],
    }


def workspace_root() -> Path:
    return Path(os.environ.get("OPENHANDS_PROJECT_DIR") or Path.cwd()).resolve()


def selected_workspace(value: object) -> Path:
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ValueError("workspace must be the absolute path of the conversation workspace")
    directory = workspace_path(value)
    if not directory.is_dir():
        raise ValueError("workspace must be an existing directory")
    return directory


def workspace_path(value: str | Path, root: Path | None = None) -> Path:
    base = (root or workspace_root()).resolve()
    candidate = Path(value)
    raw = candidate if candidate.is_absolute() else base / candidate
    try:
        relative = raw.relative_to(base)
    except ValueError as exc:
        raise ValueError(f"path is outside the workspace: {value}") from exc
    current = base
    for part in relative.parts:
        if part == "..":
            current = current.parent
            if current != base and base not in current.parents:
                raise ValueError(f"path is outside the workspace: {value}")
        elif part not in ("", "."):
            current = current / part
        if current.is_symlink():
            raise ValueError(f"workspace path contains a symlink: {value}")
    resolved = raw.resolve()
    if resolved != base and base not in resolved.parents:
        raise ValueError(f"path is outside the workspace: {value}")
    return resolved


def reject_symlinks(path: Path) -> None:
    if path.is_symlink():
        raise ValueError(f"generated output path is a symlink: {path}")
    if path.is_dir():
        for child in path.rglob("*"):
            if child.is_symlink():
                raise ValueError(f"generated output path is a symlink: {child}")
