from __future__ import annotations

import fcntl
import importlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def test_api_worker_cannot_replace_another_sessions_socket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scripts = Path(__file__).resolve().parents[1] / "plugins/circuit/scripts"
    monkeypatch.setattr(sys, "path", [str(scripts), *sys.path])
    launcher = importlib.import_module("circuit_launcher")
    package = tmp_path / "circuit"
    package.mkdir()
    (package / "__init__.py").touch()
    (package / "apiserver.py").write_text(
        "class ApiServerError(Exception): pass\n"
        "def start(ok):\n"
        "    if not ok: raise ApiServerError('start failed')\n"
        "    return True\n"
        "def status(): return None\n"
        "def stop(): return True\n",
        encoding="utf-8",
    )
    (package / "mcp_server.py").write_text(
        """import fcntl
import os
from circuit import apiserver

async def _run():
    assert apiserver.status() is None
    assert apiserver.stop() is False
    try:
        apiserver.start(False)
    except apiserver.ApiServerError as exc:
        expected = "owned by another" if os.environ.get("OWNER") else "start failed"
        assert expected in str(exc)
    else:
        raise AssertionError("start unexpectedly succeeded")
    if not os.environ.get("OWNER"):
        with apiserver.API_SOCKET_PATH.with_name("lifecycle.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lock, fcntl.LOCK_UN)
            assert apiserver.start(True)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                raise AssertionError("start did not retain ownership")
            assert apiserver.stop()
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
""",
        encoding="utf-8",
    )
    env = {
        **os.environ,
        "PYTHONPATH": str(tmp_path),
        "KICAD_API_SOCKET": f"ipc://{tmp_path}/api.sock",
    }
    command = [sys.executable, "-P", "-c", launcher._API_WORKER]
    with (tmp_path / "lifecycle.lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        subprocess.run(command, env={**env, "OWNER": "1"}, check=True)
    subprocess.run(command, env=env, capture_output=True, text=True, check=True)


@pytest.mark.parametrize(
    "selection",
    [
        "valid",
        "development_source",
        "checkout_source",
        "managed",
        "custom",
        "unregistered_managed",
        "other_state",
        "other",
        "missing",
        "invalid_type",
        "root",
        "home",
        "parent",
        "registry_parent",
        "configured_parent",
        "malformed",
        "symlink",
        "traversal",
        "unreadable",
    ],
)
def test_mcp_workspace_binding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    selection: str,
) -> None:
    scripts = Path(__file__).resolve().parents[1] / "plugins/circuit/scripts"
    monkeypatch.setattr(sys, "path", [str(scripts), *sys.path])
    module: ModuleType = importlib.import_module("circuit_launcher")
    development = selection in {"development_source", "checkout_source"}

    def _checkout_layout(_root: Path) -> bool:
        return development

    monkeypatch.setattr(module, "_checkout_layout", _checkout_layout)
    checkout = tmp_path / "checkout"
    if selection == "checkout_source":
        plugin = checkout / "plugins/circuit"
        manifest = plugin / ".plugin/plugin.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{"version": "1.3.1"}', encoding="utf-8")
        monkeypatch.setattr(module, "__file__", str(plugin / "scripts/circuit_launcher.py"))
        monkeypatch.delenv("CIRCUIT_SRC", raising=False)
        cached_package = (
            tmp_path / "home/.openhands/cache/extensions/electrical-circuit-agent-old/src/circuit"
        )
        cached_package.mkdir(parents=True)
        (cached_package / "__init__.py").touch()
        source = checkout / "src"
    else:
        source = tmp_path / "override-src"
        monkeypatch.setenv("CIRCUIT_SRC", str(source))
    package = source / "circuit"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    home = tmp_path / "home"
    workspace_parent = tmp_path / "projects"
    project = workspace_parent / "chosen workspace"
    other = workspace_parent / "other"
    state = tmp_path / "canvas-state" if selection == "custom" else home / ".openhands"
    registry_parent = state / "agent-canvas/workspaces"
    managed = registry_parent / "managed"
    unregistered_managed = registry_parent / "unregistered"
    other_state = home / ".openhands/plugins"
    for directory in (managed, unregistered_managed, other_state):
        directory.mkdir(parents=True)
    configured_parent = tmp_path / "configured-parent"
    for directory in (project, other, configured_parent):
        directory.mkdir(parents=True)
    alias = workspace_parent / "alias"
    alias.symlink_to(project, target_is_directory=True)
    registry = state / "workspaces.json"
    if selection != "unreadable":
        registry.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "workspaceParents": (
                        {"path": str(configured_parent)}
                        if selection == "malformed"
                        else [{"path": str(configured_parent)}]
                    ),
                    "workspaces": [
                        {"path": str(item)}
                        for item in (
                            project,
                            managed,
                            other_state,
                            home,
                            workspace_parent,
                            registry_parent,
                            configured_parent,
                            alias,
                            Path("/"),
                        )
                    ],
                }
            ),
            encoding="utf-8",
        )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("OH_PERSISTENCE_DIR", raising=False)
    if selection == "custom":
        monkeypatch.setenv("OH_PERSISTENCE_DIR", str(state))
    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(registry_parent))
    monkeypatch.chdir(registry_parent)
    choices: dict[str, object] = {
        "valid": str(project),
        "development_source": str(project),
        "checkout_source": str(project),
        "custom": str(managed),
        "managed": str(managed),
        "unregistered_managed": str(unregistered_managed),
        "other_state": str(other_state),
        "other": str(other),
        "invalid_type": 1,
        "root": "/",
        "home": str(home),
        "parent": str(workspace_parent),
        "registry_parent": str(registry_parent),
        "configured_parent": str(configured_parent),
        "malformed": str(project),
        "symlink": str(alias),
        "traversal": f"{project}/../{project.name}",
        "unreadable": str(project),
    }
    args = {} if selection == "missing" else {"workspace": choices[selection]}
    request = {
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": "probe", "arguments": args},
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request) + "\n"))
    monkeypatch.setattr(sys, "argv", ["circuit_launcher.py", "mcp_server"])
    launched: list[list[str]] = []
    pin: dict[str, object] = {"ref": "tools:test", "release_verified": not development}

    def image(_root: Path) -> str:
        return str(pin["ref"])

    def user(*_args: object) -> str:
        return "1000:1000"

    monkeypatch.setattr(module, "_ensure_image", image)
    monkeypatch.setattr(module, "_container_user", user)

    def run(command: list[str], message: dict[str, object]) -> dict[str, object]:
        launched.append(command)
        assert message["method"] == "tools/call"
        return {"content": []}

    monkeypatch.setattr(module.workspace_broker, "run_worker", run)
    assert module.main() == 0
    result = json.loads(capsys.readouterr().out)["result"]
    if selection in {"valid", "managed", "custom", "development_source", "checkout_source"}:
        project = managed if selection in {"managed", "custom"} else project
        assert result == {"content": []}
        [command] = launched
        assert command.count("--mount") == 1
        if development:
            container_source = module._CONTAINER_SRC
            assert command.count("-v") == 1
            assert command[command.index("-v") + 1] == f"{source}:{container_source}:ro"
            assert f"PYTHONPATH={container_source}" in command
        else:
            assert "-v" not in command
        assert (
            command[command.index("--mount") + 1] == f"type=bind,source={project},target={project}"
        )
        assert command[command.index("-w") + 1] == str(project)
        assert [item for item in command if item.startswith("OPENHANDS_PROJECT_DIR=")] == [
            f"OPENHANDS_PROJECT_DIR={project}"
        ]
        assert "circuit.mcp_server" in command
    else:
        assert not launched
        assert result["isError"] is True
        assert result["structuredContent"]["error_type"] == "WorkspaceError"


def test_konnect_reuses_first_workspace_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    scripts = Path(__file__).resolve().parents[1] / "plugins/circuit/scripts"
    monkeypatch.setattr(sys, "path", [str(scripts), *sys.path])
    launcher = importlib.import_module("circuit_launcher")
    home = tmp_path / "home"
    first, second = tmp_path / "first", tmp_path / "second"
    registry = home / ".openhands/workspaces.json"
    for path in (first, second, registry.parent):
        path.mkdir(parents=True)
    registry.write_text(
        json.dumps(
            {"schema_version": 1, "workspaces": [{"path": str(path)} for path in (first, second)]}
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("KICAD_API_SOCKET", "ipc:///tmp/host-wide/api.sock")

    def image(_root: Path) -> str:
        return "tools:test"

    monkeypatch.setattr(launcher, "_ensure_image", image)
    monkeypatch.setattr(launcher, "_container_user", lambda: "1000:1000")
    monkeypatch.setattr(sys, "argv", ["circuit_launcher.py", "konnect"])

    sessions: list[Session] = []

    class Session:
        def __init__(self, command: list[str]) -> None:
            self.command = command
            self.loaded = False
            self.closed = False
            sessions.append(self)

        def request(self, method: str, params: dict[str, Any]) -> dict[str, object]:
            if method == "tools/list":
                return {"tools": [{"name": "load", "inputSchema": {"type": "object"}}]}
            assert method == "tools/call"
            assert params["arguments"] == {"toolset": "board"}
            assert len(sessions) == 2
            was_loaded = self.loaded
            self.loaded = True
            return {"loaded": was_loaded}

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(launcher, "MCPSession", Session)

    def call(path: Path | None) -> dict[str, object]:
        args = {"toolset": "board"}
        if path is not None:
            args["workspace"] = str(path)
        return {"method": "tools/call", "params": {"name": "load", "arguments": args}}

    requests = [call(None), {"method": "tools/list"}, call(first), call(second), call(first)]
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            "".join(
                json.dumps({"jsonrpc": "2.0", "id": i, **request}) + "\n"
                for i, request in enumerate(requests)
            )
        ),
    )
    assert launcher.main() == 0
    results = [json.loads(line)["result"] for line in capsys.readouterr().out.splitlines()]
    assert results[0]["structuredContent"]["error_type"] == "WorkspaceError"
    assert results[1]["tools"][0]["inputSchema"]["required"] == ["workspace"]
    assert results[2] == {"loaded": False}
    assert results[3]["structuredContent"]["error_type"] == "WorkspaceError"
    assert results[4] == {"loaded": True}
    discovery, bound = sessions
    assert discovery.closed and bound.closed
    assert "--mount" not in discovery.command and "-v" not in discovery.command
    mounts = [arg for arg in bound.command if arg.startswith("type=bind,")]
    assert len(mounts) == 2
    assert mounts[0] == f"type=bind,source={first},target={first}"
    assert mounts[1].endswith(",target=/tmp/circuit-kicad")
    assert launcher._broker_socket_mount(first) != launcher._broker_socket_mount(second)
    assert bound.command[bound.command.index("-w") + 1] == str(first)
    assert f"OPENHANDS_PROJECT_DIR={first}" in bound.command
    assert [arg for arg in bound.command if arg.startswith("KICAD_API_SOCKET=")] == [
        "KICAD_API_SOCKET=ipc:///tmp/circuit-kicad/api.sock"
    ]
