"""Resolve and authenticate the tools image for a published Electrical Circuit version."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import NamedTuple, cast
from urllib.error import HTTPError
from urllib.request import urlopen

REPOSITORY = "VibeBB/electrical-circuit-agent"
TOOLS = "ghcr.io/vibebb/circuit-tools"
SERVER = "ghcr.io/vibebb/circuit-server"
RELEASE_WORKFLOW = f"{REPOSITORY}/.github/workflows/release.yml"
MANIFEST = "circuit-image-pair.json"
BUNDLE = "circuit-image-pair.bundle.jsonl"
VERIFIER_PATH = "plugins/circuit/scripts/circuit_release_image.py"
VERSION_RE = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
SHA_RE = re.compile(r"[0-9a-f]{40}")
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")
MAX_ASSET_BYTES = 1024 * 1024


class ReleaseImage(NamedTuple):
    tools: str
    server: str
    commit: str


class MissingManifest(ValueError):
    def __init__(self, tag: str) -> None:
        super().__init__(f"missing release image metadata for {tag}")
        self.tag = tag


def _download(tag: str, asset: str) -> bytes:
    url = f"https://github.com/{REPOSITORY}/releases/download/{tag}/{asset}"
    with urlopen(url, timeout=30) as response:
        data = response.read(MAX_ASSET_BYTES + 1)
    if not data or len(data) > MAX_ASSET_BYTES:
        raise ValueError(f"invalid release asset size: {asset}")
    return data


def _manifest(data: bytes, tag: str) -> ReleaseImage:
    raw: object = json.loads(data)
    if not isinstance(raw, dict):
        raise ValueError("invalid Electrical Circuit release image metadata")
    entry = cast(dict[str, object], raw)
    tools = entry.get("tools")
    server = entry.get("server")
    commit = entry.get("commit")
    if (
        entry.keys() != {"tag", "tools", "server", "commit"}
        or entry.get("tag") != tag
        or not isinstance(tools, str)
        or not tools.startswith(f"{TOOLS}@")
        or not DIGEST_RE.fullmatch(tools.removeprefix(f"{TOOLS}@"))
        or not isinstance(server, str)
        or not server.startswith(f"{SERVER}@")
        or not DIGEST_RE.fullmatch(server.removeprefix(f"{SERVER}@"))
        or not isinstance(commit, str)
        or not SHA_RE.fullmatch(commit)
    ):
        raise ValueError("invalid Electrical Circuit release image metadata")
    return ReleaseImage(tools, server, commit)


def _release_tag(plugin_json: Path) -> str:
    plugin: object = json.loads(plugin_json.read_text(encoding="utf-8"))
    version = cast(dict[str, object], plugin).get("version") if isinstance(plugin, dict) else None
    if not isinstance(version, str) or not VERSION_RE.fullmatch(version):
        raise ValueError("invalid Electrical Circuit plugin version")
    return f"v{version}"


def resolve(plugin_json: Path) -> ReleaseImage:
    tag = _release_tag(plugin_json)
    try:
        data = _download(tag, MANIFEST)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        raise MissingManifest(tag) from exc
    with tempfile.TemporaryDirectory(prefix="circuit-image-") as tmp:
        manifest = Path(tmp) / MANIFEST
        manifest.write_bytes(data)
        bundle = Path(tmp) / BUNDLE
        bundle.write_bytes(_download(tag, BUNDLE))
        return verify_local(plugin_json, manifest, bundle)


def verify_local(plugin_json: Path, manifest: Path, bundle: Path) -> ReleaseImage:
    tag = _release_tag(plugin_json)
    with manifest.open("rb") as stream:
        data = stream.read(MAX_ASSET_BYTES + 1)
    if not data or len(data) > MAX_ASSET_BYTES:
        raise ValueError(f"invalid release asset size: {manifest.name}")
    if not 0 < bundle.stat().st_size <= MAX_ASSET_BYTES:
        raise ValueError(f"invalid release asset size: {bundle.name}")
    image = _manifest(data, tag)
    gh = shutil.which("gh")
    if gh is None:
        raise ValueError(
            "GitHub CLI (gh) is required to verify Electrical Circuit release metadata"
        )
    try:
        subprocess.run(
            [
                gh,
                "attestation",
                "verify",
                str(manifest),
                "--bundle",
                str(bundle),
                "--repo",
                REPOSITORY,
                "--signer-workflow",
                RELEASE_WORKFLOW,
                "--source-ref",
                f"refs/tags/{tag}",
                "--source-digest",
                image.commit,
                "--signer-digest",
                image.commit,
                "--deny-self-hosted-runners",
            ],
            check=True,
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )
    except subprocess.CalledProcessError as exc:
        output = "\n".join(part.strip() for part in (exc.stdout, exc.stderr) if part)
        detail = f": {output}" if output else ""
        raise ValueError(f"gh attestation verify exited {exc.returncode}{detail}") from exc
    return image


def resolve_if_released(plugin_json: Path) -> ReleaseImage | None:
    try:
        return resolve(plugin_json)
    except MissingManifest as missing:
        tag = missing.tag
        try:
            _download(tag, BUNDLE)
        except HTTPError as exc:
            if exc.code != 404:
                raise
        else:
            raise missing
        url = f"https://raw.githubusercontent.com/{REPOSITORY}/refs/tags/{tag}/{VERIFIER_PATH}"
        try:
            with urlopen(url, timeout=30):
                pass
        except HTTPError as exc:
            if exc.code == 404:
                return None
            raise
        release_url = f"https://api.github.com/repos/{REPOSITORY}/releases/tags/{tag}"
        try:
            with urlopen(release_url, timeout=30):
                pass
        except HTTPError as exc:
            if exc.code == 404:
                return None
            raise
        raise missing


def resolve_checkout(plugin_json: Path, root: Path) -> ReleaseImage | None:
    git = shutil.which("git")
    if git is None:
        return None
    branch = subprocess.run(
        [git, "symbolic-ref", "--quiet", "HEAD"], cwd=root, capture_output=True, timeout=15
    )
    if branch.returncode != 1:
        return None
    tag = _release_tag(plugin_json)
    match = subprocess.run(
        [git, "describe", "--tags", "--exact-match", "--match", tag, "HEAD"],
        cwd=root,
        capture_output=True,
        encoding="utf-8",
        timeout=15,
    )
    if match.returncode != 0 or match.stdout.strip() != tag:
        return None
    release = resolve_if_released(plugin_json)
    if release is not None:
        commit = subprocess.check_output(
            [git, "rev-parse", "--verify", "HEAD"],
            cwd=root,
            encoding="utf-8",
            timeout=15,
        ).strip()
        if release.commit != commit:
            raise ValueError(f"signed release image for {tag} does not match checkout commit")
    return release
