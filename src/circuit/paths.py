"""Runtime paths shared by the circuit tools."""

from __future__ import annotations

import os
from pathlib import Path

API_SOCKET_PATH = Path("/tmp/circuit-kicad.sock")
KONNECT_SOCKET_URL = f"ipc://{API_SOCKET_PATH}"
STATE_FILE = Path(os.environ.get("CIRCUIT_STATE_DIR", "/tmp/circuit")) / "api-server.json"


def api_socket_path() -> Path:
    """Resolve the active KiCad API socket path from KICAD_API_SOCKET when set."""
    raw = os.environ.get("KICAD_API_SOCKET", "").strip()
    if not raw:
        return API_SOCKET_PATH
    if raw.startswith("ipc://"):
        raw = raw[len("ipc://") :]
    return Path(raw) if raw else API_SOCKET_PATH
