"""Resolve a gated Electrical Circuit image candidate for the tagged version."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from scripts.bump_version import UV_LOCK, UV_LOCK_RE, BumpError, current_version

TOOLS = "ghcr.io/vibebb/circuit-tools"
SERVER = "ghcr.io/vibebb/circuit-server"
PAIR_PREDICATE = "https://vibebb.org/attestations/image-pair/v1"
REPO = "VibeBB/electrical-circuit-agent"
PUBLISHER = ".github/workflows/publish-circuit-images.yml"
INPUTS = (
    "docker/**",
    ".dockerignore",
    ".trivyignore",
    "fixtures/smoke-board/**",
    "scripts/trivy_report_utils.py",
    "src/**",
    "plugins/circuit/**",
    "libraries/**",
    "scripts/e2e_authoring.py",
    "scripts/konnect_client.py",
    "scripts/measure_image_tools.py",
    "scripts/print_locked_image.py",
    "scripts/pull_locked_image.py",
    "scripts/smoke_*",
    "pyproject.toml",
    "uv.lock",
    ".github/workflows/publish-circuit-images.yml",
    "scripts/package_level_sbom.py",
    ":(exclude)docker/image-digests.json",
    ":(exclude)plugins/circuit/skills/circuit-workflow/tools-image.json",
    ":(exclude)docker/README.md",
)
VERSION_RE = re.compile(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
SHA_RE = re.compile(r"[0-9a-f]{40}")
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], encoding="utf-8").strip()


def release_version(tag: str) -> str:
    root = Path.cwd()
    version = current_version(root)
    uv = UV_LOCK_RE.search((root / UV_LOCK).read_text(encoding="utf-8"))
    if not VERSION_RE.fullmatch(tag) or tag != f"v{version}" or uv is None or uv[2] != version:
        raise ValueError("tag does not match the release version files")
    return version


def _inputs_changed(source: str, sha: str) -> bool:
    return bool(git("diff", "--no-ext-diff", "--name-only", source, sha, "--", *INPUTS))


def _image(package: str, tag: str) -> str:
    digest = subprocess.check_output(
        [
            "docker",
            "buildx",
            "imagetools",
            "inspect",
            f"{package}:{tag}",
            "--format",
            "{{.Manifest.Digest}}",
        ],
        encoding="utf-8",
        timeout=60,
    ).strip()
    if not DIGEST_RE.fullmatch(digest):
        raise ValueError(f"invalid candidate digest for {package}")
    return f"{package}@{digest}"


def _attestation_options(source: str) -> list[str]:
    return [
        "--repo",
        REPO,
        "--signer-workflow",
        f"{REPO}/{PUBLISHER}",
        "--source-ref",
        "refs/heads/main",
        "--source-digest",
        source,
        "--signer-digest",
        source,
        "--deny-self-hosted-runners",
    ]


def verify_candidate(source: str, expected: tuple[str, str] | None = None) -> tuple[str, str]:
    if not SHA_RE.fullmatch(source):
        raise ValueError("invalid candidate source SHA")
    tools = _image(TOOLS, f"{source}-tools")
    server = _image(SERVER, f"{source}-server")
    if expected is not None and expected != (tools, server):
        raise ValueError("the candidate pair changed after validation")
    options = _attestation_options(source)
    subprocess.run(
        ["gh", "attestation", "verify", f"oci://{tools}", *options],
        check=True,
        timeout=120,
    )
    proof = subprocess.check_output(
        [
            "gh",
            "attestation",
            "verify",
            f"oci://{server}",
            *options,
            "--predicate-type",
            PAIR_PREDICATE,
            "--format",
            "json",
        ],
        encoding="utf-8",
        timeout=120,
    )
    predicate = {"tools": tools, "source": source}
    if not any(
        entry["verificationResult"]["statement"]["predicate"] == predicate
        for entry in json.loads(proof)
    ):
        raise ValueError("server provenance does not bind the gated tools digest")
    return tools, server


def resolve_candidate(sha: str) -> tuple[str, tuple[str, str]]:
    for source in git("rev-list", "--first-parent", sha).splitlines():
        if _inputs_changed(source, sha):
            break
        try:
            return source, verify_candidate(source)
        except (ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            print(f"Candidate {source} failed verification: {exc}", file=sys.stderr)
    raise ValueError("no provenance-verified pair found with unchanged image and gate inputs")


def validate(tag: str, source: str | None, expected: tuple[str, str] | None) -> dict[str, str]:
    version = release_version(tag)
    sha = git("rev-parse", "HEAD")
    if source is None:
        source, pair = resolve_candidate(sha)
    else:
        if source not in git("rev-list", "--first-parent", sha).splitlines():
            raise ValueError("candidate is not on the tagged commit's first-parent history")
        if _inputs_changed(source, sha):
            raise ValueError("candidate image or gate inputs differ from the tagged commit")
        pair = verify_candidate(source, expected)
    tools, server = pair
    return {"sha": sha, "version": version, "source": source, "tools": tools, "server": server}


def write_manifest(path: Path, tag: str, sha: str, tools: str, server: str) -> None:
    if not SHA_RE.fullmatch(sha) or not VERSION_RE.fullmatch(tag):
        raise ValueError("cannot write invalid release metadata")
    for ref, package in ((tools, TOOLS), (server, SERVER)):
        if not ref.startswith(f"{package}@") or not DIGEST_RE.fullmatch(
            ref.removeprefix(f"{package}@")
        ):
            raise ValueError("cannot write an unpinned image reference")
    path.write_text(
        json.dumps({"tools": tools, "server": server, "commit": sha, "tag": tag}) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    try:
        tag = os.environ["GITHUB_REF_NAME"]
        if len(sys.argv) == 3 and sys.argv[1] == "--write-manifest":
            write_manifest(
                Path(sys.argv[2]),
                tag,
                os.environ["RELEASE_SHA"],
                os.environ["TOOLS"],
                os.environ["SERVER"],
            )
            return 0
        source = image = None
        if sys.argv[1:] == ["--publish-check"]:
            source, image = (
                os.environ["CANDIDATE_SOURCE"],
                (os.environ["TOOLS"], os.environ["SERVER"]),
            )
            if not source or not image:
                raise ValueError("missing previously verified candidate")
        elif sys.argv[1:]:
            raise ValueError("unknown validation option")
        values = validate(tag, source, image)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            for key, value in values.items():
                print(f"{key}={value}", file=output)
    except (
        BumpError,
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"::error::Cannot validate Electrical Circuit release: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
