import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize("override", ["unset", "invalid", "valid"])
def test_mcp_plugin_root_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, override: str
) -> None:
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

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CIRCUIT_PLUGIN_ROOT", raising=False)
    if override != "unset":
        override_root = tmp_path / "operator checkout"
        monkeypatch.setenv("CIRCUIT_PLUGIN_ROOT", str(override_root))
        override_scripts = override_root / "scripts"
        override_scripts.mkdir(parents=True)
        if override == "valid":
            (override_scripts / "circuit_launcher.py").write_text(
                "import sys\nprint('override:' + sys.argv[1])\n", encoding="utf-8"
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
        mode = "konnect" if name == "konnect" else "mcp_server"
        assert result.stdout.strip() == (f"override:{mode}" if override == "valid" else mode)
