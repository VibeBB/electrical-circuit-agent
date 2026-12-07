"""Validate an AgentCanvas workspace selection on the host."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import cast

_MAX_REGISTRY_BYTES = 4 * 1024 * 1024


class WorkspaceError(ValueError):
    pass


def _paths(entries: object) -> set[Path]:
    if not isinstance(entries, list):
        raise WorkspaceError("invalid AgentCanvas workspace registry")
    paths: set[Path] = set()
    for entry in cast(list[object], entries):
        if not isinstance(entry, dict):
            raise WorkspaceError("invalid AgentCanvas workspace entry")
        entry_path = cast(dict[str, object], entry).get("path")
        if not isinstance(entry_path, str) or not Path(entry_path).is_absolute():
            raise WorkspaceError("invalid AgentCanvas workspace path")
        paths.add(Path(entry_path))
    return paths


def registered_workspace(value: object) -> Path:
    if not isinstance(value, str) or not value.startswith("/") or value.startswith("//"):
        raise WorkspaceError("workspace must be the absolute registered workspace path")
    path = Path(value)
    if ".." in path.parts or any(char in value for char in (":", ",", '"', "\x00", "\n", "\r")):
        raise WorkspaceError("workspace contains unsupported path components")
    home = Path.home().resolve()
    try:
        default_state = (home / ".openhands").resolve()
        persistence = os.environ.get("OH_PERSISTENCE_DIR")
        state = Path(persistence).expanduser().resolve() if persistence else default_state
        resolved = path.resolve(strict=True)
        if resolved != path or not resolved.is_dir():
            raise WorkspaceError("workspace must be a real directory without symlink components")
        with (state / "workspaces.json").open("rb") as registry:
            raw = registry.read(_MAX_REGISTRY_BYTES + 1)
        if len(raw) > _MAX_REGISTRY_BYTES:
            raise WorkspaceError("AgentCanvas workspace registry exceeds its size limit")
        data: object = json.loads(raw)
        if not isinstance(data, dict):
            raise WorkspaceError("unsupported AgentCanvas workspace registry")
        registry_data = cast(dict[str, object], data)
        if (
            type(registry_data.get("schema_version")) is not int
            or registry_data["schema_version"] != 1
        ):
            raise WorkspaceError("unsupported AgentCanvas workspace registry")
        registered = _paths(registry_data.get("workspaces"))
        parents = {parent.resolve() for parent in _paths(registry_data.get("workspaceParents", []))}
        registry_parent = (state / "agent-canvas" / "workspaces").resolve()
    except WorkspaceError:
        raise
    except (OSError, ValueError, RuntimeError) as exc:
        raise WorkspaceError("cannot resolve workspace or read the AgentCanvas registry") from exc
    if (
        resolved in {Path("/"), home, state, registry_parent, default_state}
        or resolved in parents
        or resolved in home.parents
        or resolved in state.parents
        or (
            (state in resolved.parents or default_state in resolved.parents)
            and registry_parent not in resolved.parents
        )
        or resolved in registry_parent.parents
        or any(resolved in entry.parents for entry in registered)
    ):
        raise WorkspaceError("workspace cannot be a registry or workspace parent")
    if resolved not in registered:
        raise WorkspaceError("workspace is not registered in AgentCanvas")
    return resolved
