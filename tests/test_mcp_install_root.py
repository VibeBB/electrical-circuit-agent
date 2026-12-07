import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


def test_mcp_config_uses_only_the_sdk_root_placeholder() -> None:
    config = Path(__file__).resolve().parents[1] / "plugins/circuit/.mcp.json"
    placeholders = set(re.findall(r"\$\{[^}]+\}", config.read_text(encoding="utf-8")))
    assert placeholders == {"${SKILL_ROOT}"}
    servers = json.loads(config.read_text(encoding="utf-8"))["mcpServers"]
    for server in servers.values():
        assert server["args"][-1] == "${SKILL_ROOT}"


def test_mcp_loads_the_sdk_selected_installation(tmp_path: Path) -> None:
    sdk = pytest.importorskip("openhands.sdk.plugin")
    source = Path(__file__).resolve().parents[1] / "plugins/circuit"
    installed = tmp_path / "custom state" / "plugins/installed/circuit"
    scripts = installed / "scripts"
    scripts.mkdir(parents=True)
    shutil.copytree(source / ".plugin", installed / ".plugin")
    shutil.copyfile(source / ".mcp.json", installed / ".mcp.json")
    (scripts / "circuit_launcher.py").write_text(
        "import sys\nprint(sys.argv[1])\n", encoding="utf-8"
    )

    servers = sdk.Plugin.load(installed).mcp_config
    assert set(servers) == {"circuit", "konnect"}
    for name, server in servers.items():
        assert server.command is not None and server.args is not None
        result = subprocess.run(
            [server.command, *server.args],
            cwd=tmp_path,
            env={"HOME": str(tmp_path)},
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        assert result.stdout.strip() == ("konnect" if name == "konnect" else "mcp_server")
