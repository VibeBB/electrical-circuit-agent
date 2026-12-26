import json
import subprocess
import sys
from contextlib import nullcontext
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pytest
from plugins.circuit.scripts import circuit_launcher as launcher
from plugins.circuit.scripts import circuit_release_image as resolver
from scripts import validate_release_candidate as candidate

SOURCE = "b" * 40
TOOLS = f"{candidate.TOOLS}@sha256:{'a' * 64}"
SERVER = f"{candidate.SERVER}@sha256:{'d' * 64}"


@pytest.mark.parametrize("match", [True, False])
def test_candidate_requires_server_proof_of_the_selected_tools(
    monkeypatch: pytest.MonkeyPatch, match: bool
) -> None:
    def inspect(package: str, tag: str) -> str:
        assert tag == f"{SOURCE}-{'tools' if package == candidate.TOOLS else 'server'}"
        return TOOLS if package == candidate.TOOLS else SERVER

    def attest(_args: list[str], *, encoding: str, timeout: int) -> str:
        assert f"oci://{SERVER}" in _args
        assert candidate.PAIR_PREDICATE in _args
        assert SOURCE in _args
        assert encoding == "utf-8" and timeout > 0
        predicate = {"tools": TOOLS if match else SERVER, "source": SOURCE}
        return json.dumps([{"verificationResult": {"statement": {"predicate": predicate}}}])

    def tools_attest(args: list[str], *, check: bool, timeout: int) -> None:
        assert f"oci://{TOOLS}" in args and SOURCE in args
        assert check and timeout > 0

    monkeypatch.setattr(candidate, "_image", inspect)
    monkeypatch.setattr(subprocess, "run", tools_attest)
    monkeypatch.setattr(subprocess, "check_output", attest)
    if match:
        assert candidate.verify_candidate(SOURCE) == (TOOLS, SERVER)
    else:
        with pytest.raises(ValueError, match="does not bind"):
            candidate.verify_candidate(SOURCE)


def test_manifest_requires_two_digest_pins_for_the_expected_packages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    manifest = tmp_path / resolver.MANIFEST
    plugin = tmp_path / "plugin.json"
    bundle = tmp_path / resolver.BUNDLE
    plugin.write_text('{"version":"1.2.3"}', encoding="utf-8")
    bundle.write_text("signed bundle", encoding="utf-8")
    candidate.write_manifest(manifest, "v1.2.3", SOURCE, TOOLS, SERVER)

    def which(_name: str) -> str:
        return "/usr/bin/gh"

    monkeypatch.setattr(resolver.shutil, "which", which)

    def signed(args: list[str], **_kwargs: object) -> None:
        assert resolver.RELEASE_WORKFLOW in args
        assert "refs/tags/v1.2.3" in args
        assert SOURCE in args

    monkeypatch.setattr(subprocess, "run", signed)
    assert resolver.verify_local(plugin, manifest, bundle) == (TOOLS, SERVER, SOURCE)
    original = manifest.read_text(encoding="utf-8")
    manifest.write_text(original.rstrip()[:-1] + ', "unexpected": true}', encoding="utf-8")
    with pytest.raises(ValueError, match="invalid"):
        resolver.verify_local(plugin, manifest, bundle)
    manifest.write_text(original, encoding="utf-8")
    bad = manifest.read_text(encoding="utf-8").replace(SERVER, TOOLS)
    manifest.write_text(bad, encoding="utf-8")
    with pytest.raises(ValueError, match="invalid"):
        resolver.verify_local(plugin, manifest, bundle)


def test_present_manifest_with_missing_bundle_never_falls_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    plugin = tmp_path / "plugin.json"
    plugin.write_text('{"version":"1.2.3"}', encoding="utf-8")

    def download(tag: str, asset: str) -> bytes:
        assert tag == "v1.2.3"
        if asset == resolver.MANIFEST:
            return b"{}"
        raise HTTPError(asset, 404, "Not Found", Message(), None)

    monkeypatch.setattr(resolver, "_download", download)
    with pytest.raises(HTTPError):
        resolver.resolve_if_released(plugin)


def test_verified_release_can_be_reused_without_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = tmp_path / "installed" / ".plugin" / "plugin.json"
    plugin.parent.mkdir(parents=True)
    plugin.write_text('{"version":"1.2.3"}', encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    candidate.write_manifest(manifest, "v1.2.3", SOURCE, TOOLS, SERVER)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("CIRCUIT_TOOLS_IMAGE", raising=False)
    offline = False
    present = False

    def which(name: str) -> str:
        return f"/usr/bin/{name}"

    monkeypatch.setattr(resolver.shutil, "which", which)

    def download(tag: str, asset: str) -> bytes:
        assert not offline and tag == "v1.2.3"
        return manifest.read_bytes() if asset == resolver.MANIFEST else b"signed bundle"

    def trusted_root(args: list[str], **_kwargs: object) -> bytes:
        assert not offline and args[-1] == "trusted-root"
        return b"trusted root"

    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        nonlocal present
        if args[0] == "/usr/bin/docker":
            assert args[-1] == TOOLS
            if args[1] == "pull":
                assert not offline
                present = True
            return subprocess.CompletedProcess(args, 0 if present else 1)
        assert Path(args[3]).read_bytes() == manifest.read_bytes()
        assert Path(args[5]).read_bytes() == b"signed bundle"
        assert Path(args[args.index("--custom-trusted-root") + 1]).read_bytes() == b"trusted root"
        assert resolver.RELEASE_WORKFLOW in args and SOURCE in args
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(resolver, "_download", download)
    monkeypatch.setattr(launcher, "circuit_release_image", resolver)
    monkeypatch.setattr(subprocess, "check_output", trusted_root)
    monkeypatch.setattr(subprocess, "run", run)
    plugin_root = plugin.parent.parent
    warmed = launcher._ensure_image(plugin_root, prewarm=True)  # pyright: ignore[reportPrivateUsage]
    assert warmed == TOOLS
    offline = True
    local = launcher._ensure_image(plugin_root, pull=False)  # pyright: ignore[reportPrivateUsage]
    assert local == TOOLS
    (tmp_path / ".cache/vibebb/verified-releases" / resolver.REPOSITORY / "v1.2.3.zip").write_bytes(
        b"invalid archive"
    )
    with pytest.raises(ValueError, match="invalid verified release cache"):
        resolver.resolve_if_released(plugin)


def test_version_bump_refuses_leading_zero() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/bump_version.py", "--set", "999.02.0", "--dry-run"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "not X.Y.Z" in result.stderr


@pytest.mark.parametrize("published", [True, False])
def test_missing_pair_assets_distinguish_pending_tag_from_public_release(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, published: bool
) -> None:
    plugin = tmp_path / "plugin.json"
    plugin.write_text('{"version":"1.2.3"}', encoding="utf-8")

    def urlopen(url: str, *, timeout: int) -> object:
        marker = f"https://raw.githubusercontent.com/{resolver.REPOSITORY}/refs/tags/v1.2.3"
        release = f"https://api.github.com/repos/{resolver.REPOSITORY}/releases/tags/v1.2.3"
        if url == f"{marker}/{resolver.VERIFIER_PATH}" or (published and url == release):
            return nullcontext()
        raise HTTPError(url, 404, "Not Found", Message(), None)

    monkeypatch.setattr(resolver, "urlopen", urlopen)
    if published:
        with pytest.raises(resolver.MissingManifest):
            resolver.resolve_if_released(plugin)
    else:
        assert resolver.resolve_if_released(plugin) is None


def test_legacy_lock_fallback_does_not_depend_on_release_api_quota(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin_json = tmp_path / "plugin.json"
    plugin_json.write_text('{"version":"1.2.3"}', encoding="utf-8")

    def urlopen(url: str, *, timeout: int) -> object:
        if url.startswith("https://api.github.com/"):
            raise HTTPError(url, 403, "API rate limit exceeded", Message(), None)
        raise HTTPError(url, 404, "Not Found", Message(), None)

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(resolver, "urlopen", urlopen)
    assert resolver.resolve_if_released(plugin_json) is None
    with pytest.raises(HTTPError, match="API rate limit exceeded"):
        resolver.resolve_if_released(plugin_json, allow_legacy=False)


def test_publisher_gates_pair_on_both_images_and_not_skipping_tools() -> None:
    workflow = Path(candidate.PUBLISHER).read_text(encoding="utf-8")
    for path in (
        "fixtures/smoke-board/**",
        "scripts/trivy_report_utils.py",
    ):
        assert path in candidate.INPUTS
        assert workflow.count(f'      - "{path}"') == 2
    proof = workflow.split("- name: Attest gated server with the exact tools base", 1)
    assert "Scan tools image (Trivy SARIF)" in proof[0]
    assert "Scan server image (Trivy SARIF)" in proof[0]
    assert "Attest server SBOM" in proof[0]
    assert "inputs.skip_tools != true" in proof[1].split("uses:", 1)[0]
    for suffix in (":latest", "main-latest-source", "CUSTOM_TAGS"):
        assert suffix not in workflow


def test_release_verifies_the_upload_zip_bundle_before_publishing() -> None:
    release = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
    verification = release.index('gh attestation verify "$zip"')
    assert release.index('cp "$ZIP_BUNDLE"') < verification < release.index("gh release create")
    assert 'signer-digest "$RELEASE_SHA"' in release


def test_server_strip_uses_only_the_explicit_build_base() -> None:
    dockerfile = Path("docker/circuit-server-strip.Dockerfile").read_text(encoding="utf-8")
    assert "\nARG BASE_IMAGE\n" in dockerfile
    assert "\nFROM ${BASE_IMAGE}\n" in dockerfile
    assert dockerfile.index("\nARG BASE_IMAGE\n") < dockerfile.index("\nFROM ${BASE_IMAGE}\n")
    workflow = Path(candidate.PUBLISHER).read_text(encoding="utf-8")
    assert '--build-arg "BASE_IMAGE=$sdk_ref"' in workflow
