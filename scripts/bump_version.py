"""Bump the circuit plugin version across every version-bearing file.

Updates plugins/circuit/.plugin/plugin.json, pyproject.toml, the package
version, SKILL.md frontmatter lines and the circuit-agent package entry in
uv.lock. Fails closed
if the source files disagree on the current version.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")

VERSION_FILES = [
    "plugins/circuit/.plugin/plugin.json",
    "pyproject.toml",
    "src/circuit/__init__.py",
    "plugins/circuit/skills/circuit-brief/SKILL.md",
    "plugins/circuit/skills/circuit-brief-rules/SKILL.md",
    "plugins/circuit/skills/circuit-firmware/SKILL.md",
    "plugins/circuit/skills/circuit-konnect/SKILL.md",
    "plugins/circuit/skills/circuit-libraries/SKILL.md",
    "plugins/circuit/skills/circuit-library-authoring/SKILL.md",
    "plugins/circuit/skills/circuit-library-guard/SKILL.md",
    "plugins/circuit/skills/circuit-out-rules/SKILL.md",
    "plugins/circuit/skills/circuit-verification/SKILL.md",
    "plugins/circuit/skills/circuit-workflow/SKILL.md",
]

_PATTERNS = {
    "plugins/circuit/.plugin/plugin.json": re.compile(r'"version":\s*"([^"]+)"'),
    "pyproject.toml": re.compile(r'(?m)^version = "([^"]+)"'),
    "src/circuit/__init__.py": re.compile(r'(?m)^__version__ = "([^"]+)"'),
    "plugins/circuit/skills/circuit-brief/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-brief-rules/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-firmware/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-konnect/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-libraries/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-library-authoring/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-library-guard/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-out-rules/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-verification/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
    "plugins/circuit/skills/circuit-workflow/SKILL.md": re.compile(r"(?m)^version: (.+)$"),
}

UV_LOCK = "uv.lock"
UV_LOCK_RE = re.compile(r'(?m)^(name = "circuit-agent"\nversion = )"([^"]+)"')


class BumpError(Exception):
    pass


def _read_versions(root: Path) -> dict[str, str]:
    versions: dict[str, str] = {}
    for rel, pattern in _PATTERNS.items():
        path = root / rel
        if not path.is_file():
            raise BumpError(f"{rel}: file not found")
        m = pattern.search(path.read_text(encoding="utf-8"))
        if m is None:
            raise BumpError(f"{rel}: version field not found")
        versions[rel] = m.group(1).strip()
    return versions


def _check_consistent(versions: dict[str, str]) -> str:
    current = versions[VERSION_FILES[0]]
    mismatch = {rel: v for rel, v in versions.items() if v != current}
    if mismatch:
        details = "; ".join(f"{rel}={v}" for rel, v in versions.items())
        raise BumpError(f"version mismatch across files: {details}")
    if not SEMVER_RE.match(current):
        raise BumpError(f"current version '{current}' is not X.Y.Z")
    return current


def current_version(root: Path) -> str:
    return _check_consistent(_read_versions(root))


def _bumped(current: str, kind: str) -> str:
    major, minor, patch = (int(x) for x in SEMVER_RE.match(current).groups())  # type: ignore[union-attr]
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def _gt(a: str, b: str) -> bool:
    pa = tuple(int(x) for x in SEMVER_RE.match(a).groups())  # type: ignore[union-attr]
    pb = tuple(int(x) for x in SEMVER_RE.match(b).groups())  # type: ignore[union-attr]
    return pa > pb


def _apply(root: Path, old: str, new: str) -> None:
    for rel, pattern in _PATTERNS.items():
        path = root / rel
        text = path.read_text(encoding="utf-8")
        replaced = pattern.sub(lambda m, v=new: m.group(0).replace(m.group(1), v), text, count=1)
        path.write_text(replaced, encoding="utf-8")
    lock = root / UV_LOCK
    if lock.is_file():
        text = lock.read_text(encoding="utf-8")
        replaced, n = UV_LOCK_RE.subn(rf'\g<1>"{new}"', text, count=1)
        if n != 1:
            raise BumpError(f"{UV_LOCK}: circuit-agent package entry not found")
        lock.write_text(replaced, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--bump", choices=["patch", "minor", "major"])
    group.add_argument("--set", dest="set_version", metavar="X.Y.Z")
    group.add_argument(
        "--list-files",
        action="store_true",
        help="print the versioned file list the writer touches, one per line",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--github-output", metavar="PATH")
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="repository root (default: parent of scripts/)",
    )
    args = parser.parse_args(argv)

    root = Path(args.root)
    if args.list_files:
        # The release workflow stages exactly this list; VERSION_FILES plus
        # uv.lock is the complete set _apply may write.
        print("\n".join([*VERSION_FILES, UV_LOCK]))
        return 0
    try:
        current = current_version(root)
        if args.set_version:
            new = args.set_version.lstrip("v")
            if not SEMVER_RE.fullmatch(new):
                raise BumpError(f"--set '{new}' is not X.Y.Z")
            if not _gt(new, current):
                raise BumpError(f"--set '{new}' must be greater than current '{current}'")
        else:
            new = _bumped(current, args.bump)
        if not args.dry_run:
            _apply(root, current, new)
    except BumpError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as fh:
            fh.write(f"version={new}\n")
    print(new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
