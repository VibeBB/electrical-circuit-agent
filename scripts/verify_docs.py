"""Verify Markdown links and the ADR index."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


def check_deepwiki() -> list[str]:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_deepwiki.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return []
    detail = (result.stderr or result.stdout).strip().splitlines()
    return [detail[-1] if detail else "DeepWiki config validation failed"]


LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def check_links() -> list[str]:
    errors: list[str] = []
    for markdown in ROOT.rglob("*.md"):
        if any(part in {".git", ".venv"} for part in markdown.parts):
            continue
        for target in LINK_PATTERN.findall(markdown.read_text(encoding="utf-8")):
            target = target.strip().strip("<>")
            if target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            path: Path = (markdown.parent / unquote(target.split("#", 1)[0])).resolve()
            if not path.exists():
                errors.append(f"{markdown.relative_to(ROOT)}: missing {target}")
    return errors


def check_adr_index() -> list[str]:
    index = (ROOT / "docs/README.md").read_text(encoding="utf-8")
    expected = sorted((ROOT / "docs/adr").glob("ADR-*.md"))
    errors: list[str] = []
    for adr in expected:
        relative = adr.relative_to(ROOT / "docs").as_posix()
        if relative not in index:
            errors.append(f"docs/README.md: missing ADR {relative}")
    return errors


def main() -> int:
    errors = check_links() + check_adr_index() + check_deepwiki()
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("documentation verification passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
