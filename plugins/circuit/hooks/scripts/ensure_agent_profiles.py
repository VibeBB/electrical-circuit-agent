#!/usr/bin/env python3
"""SessionStart hook: provision the vibebb-* agent profile for this plugin.

OpenHands Agent Canvas resolves a conversation's agent from
``~/.openhands/agent-profiles/<name>.json`` (schema_version 3,
``OpenHandsAgentProfile``). Profiles use the ``vibebb-author`` lane and
do not select persisted MCP servers. Attached plugins supply their MCP
servers separately, after profile resolution. Existing VibeBB profiles
are migrated without changing other server references or routing fields.

Fields deliberately left at defaults/not set:

- ``tools``: ``None`` — the server's standard tool set (terminal, file
  editor, task, finish); VibeBB sub-agents ride the same conversation and
  need ``task`` available.
- ``persona``/``disabled_skills``: keep the stock persona and every
  discovered skill — sisters coordinate through each other's skills.
- ``verification`` (native critic): left off; VibeBB keeps its own review
  lane plus deterministic gates as the verdict authority, and a second
  always-on reviewer would double review cost for no verdict.
- ``meta_profile_ref``/``enable_classify_and_switch_llm_tool``: off; the
  explicit author/review lanes already declare routing.
- ``tool_concurrency_limit``: leave at the SDK default.

Advisory only: prints a JSON finding and always exits 0.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path
from typing import cast

_SCHEMA_VERSION = 3
_CONDENSER = {
    "condenser_kind": "llm_summarizing",
    "max_size": 60,
    "max_tokens": 140_000,
    "keep_first": 2,
}
_LEGACY_SUFFIX = (
    "This profile scopes to the VibeBB {name} plugin. Deterministic gates "
    "are the only verdict authority; generated artifacts under out/ are "
    "read-only — change design inputs and regenerate instead of editing "
    "them by hand."
)
_SUFFIX = (
    "This profile is for the VibeBB {name} role. Deterministic gates "
    "are the only verdict authority; generated artifacts under out/ are "
    "read-only — change design inputs and regenerate instead of editing "
    "them by hand."
)


def _atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _profile(plugin_name: str) -> dict[str, object]:
    return {
        "schema_version": _SCHEMA_VERSION,
        "id": str(uuid.uuid4()),
        "name": f"vibebb-{plugin_name}",
        "revision": 0,
        "agent_kind": "openhands",
        "llm_profile_ref": "vibebb-author",
        "mcp_server_refs": [],
        "secret_refs": [],
        "condenser": dict(_CONDENSER),
        "system_message_suffix": _SUFFIX.format(name=plugin_name),
    }


def _migrate_profile(path: Path, plugin_name: str) -> bool:
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return False
    profile = cast(dict[str, object], raw)
    if (
        profile.get("schema_version") != _SCHEMA_VERSION
        or profile.get("name") != f"vibebb-{plugin_name}"
        or profile.get("agent_kind") != "openhands"
    ):
        return False
    refs = profile.get("mcp_server_refs")
    migrate_refs = isinstance(refs, list) and plugin_name in refs
    migrate_condenser = "condenser" not in profile
    if not migrate_refs and not migrate_condenser:
        return False
    if migrate_refs:
        profile["mcp_server_refs"] = [ref for ref in cast(list[object], refs) if ref != plugin_name]
    if migrate_condenser:
        profile["condenser"] = dict(_CONDENSER)
    if profile.get("system_message_suffix") == _LEGACY_SUFFIX.format(name=plugin_name):
        profile["system_message_suffix"] = _SUFFIX.format(name=plugin_name)
    _atomic_write(path, json.dumps(profile, indent=2) + "\n")
    return True


def main() -> int:
    plugin_name = Path(__file__).resolve().parents[2].name
    store = Path.home() / ".openhands" / "agent-profiles"
    dest = store / f"vibebb-{plugin_name}.json"
    findings: list[str] = []
    provisioned = False
    migrated = False

    try:
        if dest.is_file():
            migrated = _migrate_profile(dest, plugin_name)
            if migrated:
                findings.append(f"migrated vibebb-{plugin_name}")
            else:
                findings.append(f"vibebb-{plugin_name} already present")
        else:
            _atomic_write(dest, json.dumps(_profile(plugin_name), indent=2) + "\n")
            provisioned = True
            findings.append(f"provisioned vibebb-{plugin_name}")
    except (OSError, ValueError) as exc:
        findings.append(f"could not update {dest}: {exc}")

    print(
        json.dumps(
            {
                "hook": "ensure-agent-profiles",
                "profile": f"vibebb-{plugin_name}",
                "provisioned": provisioned,
                "migrated": migrated,
                "findings": findings,
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
