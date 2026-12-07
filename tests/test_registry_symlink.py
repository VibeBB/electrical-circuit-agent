import importlib.util
import json
from pathlib import Path

import pytest


def test_symlinked_registry_parent_is_not_a_workspace(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / "plugins/circuit/scripts/workspace_registry.py"
    spec = importlib.util.spec_from_file_location("tested_workspace_registry", script)
    assert spec is not None and spec.loader is not None
    registry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(registry)
    home = tmp_path / "home"
    managed = home / ".openhands/agent-canvas"
    managed.mkdir(parents=True)
    target = tmp_path / "real-workspaces"
    child = target / "project"
    child.mkdir(parents=True)
    (managed / "workspaces").symlink_to(target, target_is_directory=True)
    (managed.parent / "workspaces.json").write_text(
        json.dumps({"schema_version": 1, "workspaces": [{"path": str(target)}]}),
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("OH_PERSISTENCE_DIR", raising=False)
    with pytest.raises(registry.WorkspaceError, match="cannot be a registry or workspace parent"):
        registry.registered_workspace(str(target))


@pytest.mark.parametrize("persistence", [None, "/custom/persistence"])
def test_stdio_config_passes_agent_canvas_persistence(monkeypatch, persistence):
    from openhands.sdk.skills.utils import load_mcp_config

    if persistence is None:
        monkeypatch.delenv("OH_PERSISTENCE_DIR", raising=False)
    else:
        monkeypatch.setenv("OH_PERSISTENCE_DIR", persistence)
    config = Path(__file__).resolve().parents[1] / "plugins/circuit/.mcp.json"
    for server in load_mcp_config(config)["mcpServers"].values():
        assert server["env"]["OH_PERSISTENCE_DIR"] == (persistence or "")
