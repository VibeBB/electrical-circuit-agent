from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from urllib.parse import urlsplit

import pytest
import scripts.check_dependency_updates as dependency_updates_module
from scripts.check_dependency_updates import (
    ProjectDependency,
    Status,
    apply_deferrals,
    check_apt_packages,
    check_bundled_npm_packages,
    check_code_server_pin,
    check_docker_args,
    check_docker_base,
    check_git_clones,
    check_git_commit_pins,
    check_github_actions,
    check_kicad_download_pins,
    check_kicad_ppa,
    check_pypi_lock,
    check_python_versions,
    check_sdk_build_layout,
    check_uv_pin,
    check_workflow_downloads,
    load_deferrals,
    lock_versions,
    parse_kicad_packages,
    pypi_status,
    release_version,
    request,
    version_tuple,
)
from scripts.konnect_client import read_mcp_response
from scripts.measure_image_tools import measure
from scripts.print_locked_image import locked_image
from scripts.update_image_digest_lock import update_lock


def test_konnect_reads_response_after_notification_in_same_write() -> None:
    notification = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
    response: dict[str, object] = {"jsonrpc": "2.0", "id": 5, "result": {}}
    batch = json.dumps(notification) + "\n" + json.dumps(response) + "\n"
    with subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import os, sys; os.write(1, sys.argv[1].encode()); sys.stdin.read()",
            batch,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        assert read_mcp_response(process, 5, 2) == (response, [notification, response])


def test_update_and_read_image_lock(tmp_path: Path) -> None:
    lock = tmp_path / "image-digests.json"
    tools = {"kicad-cli": "10.99.0", "konnect": "0.13.0"}
    assert update_lock(
        lock,
        entry="circuit_tools",
        image="ghcr.io/example/circuit-tools",
        tag="abc-tools",
        digest=f"sha256:{'a' * 64}",
        published_at="2026-09-20T00:00:00Z",
        workflow_run="https://example.invalid/run/1",
        dockerfile="docker/circuit-tools.Dockerfile",
        tools=tools,
        attestation="https://example.invalid/attestation/1",
    )
    assert locked_image(lock, "circuit_tools") == f"ghcr.io/example/circuit-tools@sha256:{'a' * 64}"
    assert json.loads(lock.read_text(encoding="utf-8"))["circuit_tools"]["attestation"] == (
        "https://example.invalid/attestation/1"
    )
    assert not update_lock(
        lock,
        entry="circuit_tools",
        image="ghcr.io/example/circuit-tools",
        tag="abc-tools",
        digest=f"sha256:{'a' * 64}",
        published_at="2026-09-20T00:00:00Z",
        workflow_run="https://example.invalid/run/1",
        dockerfile="docker/circuit-tools.Dockerfile",
        tools=tools,
        attestation="https://example.invalid/attestation/1",
    )


def test_image_lock_rejects_empty_attestation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="attestation"):
        update_lock(
            tmp_path / "image-digests.json",
            entry="circuit_tools",
            image="ghcr.io/example/circuit-tools",
            tag="abc-tools",
            digest=f"sha256:{'a' * 64}",
            published_at="2026-09-20T00:00:00Z",
            workflow_run="https://example.invalid/run/1",
            dockerfile="docker/circuit-tools.Dockerfile",
            tools={"kicad-cli": "10.99.0"},
            attestation="",
        )


def test_publish_workflow_tracks_itself_and_provenance() -> None:
    publisher = Path(".github/workflows/publish-circuit-images.yml").read_text(encoding="utf-8")
    locked_check = Path(".github/workflows/locked-image-check.yml").read_text(encoding="utf-8")
    assert ".github/workflows/publish-circuit-images.yml" in publisher
    assert "actions/attest-build-provenance@" in publisher
    assert "@4d101475d8b20a2381f78447822ac1eab6504dd8 # v4.2.2" in publisher
    assert "https://vibebb.org/attestations/image-pair/v1" in publisher
    assert 'lock.get("circuit_tools")' in locked_check
    assert 'entry.get("image") != "ghcr.io/vibebb/circuit-tools"' in locked_check
    assert "digest is None and tag is None" in locked_check
    assert "attestation: ${{ steps.lock.outputs.attestation }}" in locked_check
    assert 'gh attestation verify "oci://${IMAGE}@${DIGEST}"' in locked_check
    assert 'python3 "$launcher" prewarm' in locked_check
    assert 'python3 "$launcher" author \\' in locked_check
    assert "locked-circuit-launcher-smoke" in locked_check
    assert "if: always()" in locked_check
    assert locked_check.index("gh attestation verify") < locked_check.index(
        "scripts/pull_locked_image.py"
    )


def test_image_lock_read_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing"):
        locked_image(tmp_path / "missing.json", "circuit_tools")
    (tmp_path / "image-digests.json").write_text(
        json.dumps({"circuit_tools": {"image": "x", "digest": "latest"}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="digest-pinned"):
        locked_image(tmp_path / "image-digests.json", "circuit_tools")
    with pytest.raises(ValueError, match="digest"):
        update_lock(
            tmp_path / "image-digests.json",
            entry="circuit_server",
            image="ghcr.io/example/circuit-server",
            tag="abc-server",
            digest=f"sha256:{'0' * 64}",
            published_at="2026-09-20T00:00:00Z",
            workflow_run="https://example.invalid/run/1",
            dockerfile="docker/circuit-tools.Dockerfile",
            tools={"python": "3.14"},
        )


def test_dependency_version_parsing() -> None:
    assert version_tuple("202609190245+6d837080a5") > version_tuple("202609190000")


def test_release_version_strips_tag_prefix() -> None:
    assert release_version("v2.4.1", "v") == "2.4.1"
    assert release_version("jdk-27.0.0.0", "jdk-") == "27.0.0.0"
    with pytest.raises(ValueError, match="does not start with"):
        release_version("2.4.1", "v")


def test_dependency_checker_reads_resolved_versions_from_lock(tmp_path: Path) -> None:
    (tmp_path / "uv.lock").write_text(
        '[[package]]\nname = "mcp"\nversion = "1.30.0"\n',
        encoding="utf-8",
    )
    assert lock_versions(tmp_path)["mcp"] == "1.30.0"


def test_dependency_checker_uses_latest_version_within_specifier() -> None:
    status = pypi_status(
        "mcp",
        ProjectDependency(">=1.29,<2", "1.29"),
        "1.30.0",
        {
            "info": {"version": "2.2.0"},
            "releases": {"1.29.0": [], "1.30.0": [], "2.2.0": []},
        },
        [],
    )
    assert status.latest == "1.30.0"
    assert not status.outdated
    assert status.note == "上限外: 2.2.0"


def test_project_pins_include_dependency_groups(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\ndependencies = ["mcp>=2"]\n'
        '[dependency-groups]\ndev = ["pytest-xdist>=3", "ruff>=0.16"]\n',
        encoding="utf-8",
    )

    pins = dependency_updates_module.project_pins(tmp_path)

    assert pins["mcp"].specifier == ">=2"
    assert pins["pytest-xdist"].specifier == ">=3"
    assert pins["ruff"].specifier == ">=0.16"


def test_exact_pypi_pin_compares_against_external_latest() -> None:
    status = pypi_status(
        "openhands-sdk",
        ProjectDependency("==1.67.0", "1.67.0"),
        "1.67.0",
        {
            "info": {"version": "1.73.1"},
            "releases": {"1.67.0": [], "1.73.1": []},
        },
        [],
    )

    assert status.latest == "1.73.1"
    assert status.outdated


def test_dependency_checker_deferral_suppresses_until_expiry(tmp_path: Path) -> None:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    deferral = {
        "deferrals": [
            {
                "target": "mcp",
                "version": "2.x",
                "reason": "SDK constraint",
                "recheck_by": "2099-12-31",
            }
        ]
    }
    (scripts / "dependency_update_deferrals.json").write_text(
        json.dumps(deferral),
        encoding="utf-8",
    )
    loaded = load_deferrals(tmp_path)
    deferred = pypi_status(
        "mcp",
        ProjectDependency(">=1.29,<2", "1.29"),
        "1.30.0",
        {"info": {"version": "2.2.0"}, "releases": {"1.30.0": [], "2.2.0": []}},
        loaded,
    )
    assert deferred.decision == "保留\uff08記録済み\uff09"
    assert not deferred.outdated
    expired = pypi_status(
        "mcp",
        ProjectDependency(">=1.29,<2", "1.29"),
        "1.30.0",
        {"info": {"version": "2.2.0"}, "releases": {"1.30.0": [], "2.2.0": []}},
        [{**loaded[0], "recheck_by": "2000-01-01"}],
    )
    assert expired.outdated
    assert "保留期限切れ" in expired.note


def test_dependency_checker_rejects_invalid_deferrals(tmp_path: Path) -> None:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "dependency_update_deferrals.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid shape"):
        load_deferrals(tmp_path)


def test_dependency_request_uses_github_token_only_for_github_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GH_TOKEN", "test-token")
    github_request = request("https://api.github.com/repos/example/project")
    other_request = request("https://pypi.org/pypi/example/json")

    assert github_request.get_header("Authorization") == "Bearer test-token"
    assert github_request.get_header("X-github-api-version") == "2022-11-28"
    assert other_request.get_header("Authorization") is None
    assert other_request.get_header("X-github-api-version") is None


def test_parse_kicad_packages() -> None:
    import gzip

    payload = gzip.compress(
        b"Package: kicad-nightly\nVersion: 1\n\n"
        b"Package: kicad-nightly\nVersion: 2\n\n"
        b"Package: kicad-nightly-footprints\nVersion: 3\n\n"
        b"Package: kicad-nightly-symbols\nVersion: 4\n"
    )
    assert parse_kicad_packages(payload) == {
        "kicad-nightly": "2",
        "kicad-nightly-footprints": "3",
        "kicad-nightly-symbols": "4",
    }


def test_check_docker_args_reads_release_tags(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "circuit-tools.Dockerfile").write_text(
        "ARG KONNECT_VERSION=0.12.1\n"
        "ARG FREEROUTING_VERSION=2.4.1\n"
        "ARG SEMERU_JRE_VERSION=27.0.0.0\n",
        encoding="utf-8",
    )
    tags = {
        "mixelpixx/Konnect": "v0.13.0",
        "freerouting/freerouting": "v2.4.1",
        "ibmruntimes/semeru27-binaries": "jdk-27.0.1.0",
    }

    def list_remote_tags(url: str) -> list[str]:
        repo = url.removeprefix("https://github.com/")
        return [tags[repo]]

    statuses = check_docker_args(tmp_path, list_remote_tags=list_remote_tags)
    assert [status.name for status in statuses] == [
        "Konnect",
        "FreeRouting",
        "Semeru JRE (OpenJ9)",
    ]
    assert [status.latest for status in statuses] == ["0.13.0", "2.4.1", "27.0.1.0"]
    assert [status.outdated for status in statuses] == [True, False, True]


def test_check_bundled_npm_packages_tracks_compatible_major(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "circuit-server-strip.Dockerfile").write_text(
        "ARG TAR_VERSION=7.5.23\nARG HTTP_CACHE_SEMANTICS_VERSION=4.2.0\n",
        encoding="utf-8",
    )

    def fetch_json(url: str) -> Any:
        versions: dict[str, dict[str, dict[str, Any]]] = {
            "tar": {"7.5.23": {}, "7.5.24": {}, "8.0.2": {}},
            "http-cache-semantics": {"4.2.0": {}, "4.3.0": {}, "5.0.0": {}},
        }
        return {"versions": versions[url.rsplit("/", 1)[1]]}

    statuses = check_bundled_npm_packages(tmp_path, fetch_json=fetch_json)
    assert [
        (status.name, status.current, status.latest, status.outdated) for status in statuses
    ] == [
        ("npm-vendored tar", "7.5.23", "7.5.24", True),
        ("npm-vendored http-cache-semantics", "4.2.0", "4.3.0", True),
    ]


def test_check_code_server_pin_reads_workflow_replacement(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "publish-circuit-images.yml").write_text(
        "          replacements = {\n"
        "              'ARG CODE_SERVER_VERSION=\"4.149.0\"': "
        "'ARG CODE_SERVER_VERSION=\"4.150.0\"',\n"
        "          }\n",
        encoding="utf-8",
    )
    statuses = check_code_server_pin(
        tmp_path,
        list_remote_tags=lambda url: ["v4.149.0", "v4.151.0"],
    )
    assert len(statuses) == 1
    assert statuses[0].current == "4.150.0"
    assert statuses[0].latest == "4.151.0"
    assert statuses[0].outdated is True


def test_check_git_commit_pins_tracks_klc_commit(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "circuit-tools.Dockerfile").write_text(
        "ARG KICAD_LIBRARY_UTILS_COMMIT=90b0af91eaffcd91552027c3bfd166896f78c7de\n",
        encoding="utf-8",
    )
    calls: list[list[str]] = []

    def fake_run(args: list[str], **kwargs: Any) -> SimpleNamespace:
        calls.append(args)
        return SimpleNamespace(stdout=f"{'b' * 40}\tHEAD\n")

    monkeypatch.setattr(dependency_updates_module.subprocess, "run", fake_run)

    statuses = check_git_commit_pins(tmp_path)

    assert calls == [
        [
            "git",
            "ls-remote",
            "https://gitlab.com/kicad/libraries/kicad-library-utils.git",
            "HEAD",
        ]
    ]
    assert statuses == [
        Status(
            "KiCad Library Utils",
            "90b0af91eaffcd91552027c3bfd166896f78c7de",
            "b" * 40,
            "GitLab HEAD",
            True,
        )
    ]


def test_klc_docker_acquisition_uses_verified_git_commit() -> None:
    dockerfile = Path("docker/circuit-tools.Dockerfile").read_text(encoding="utf-8")
    dockerfile = " ".join(dockerfile.replace("\\", " ").split())

    assert "ARG KICAD_LIBRARY_UTILS_COMMIT=90b0af91eaffcd91552027c3bfd166896f78c7de" in dockerfile
    assert "KICAD_LIBRARY_UTILS_SHA256" not in dockerfile
    assert "git -C /opt/kicad-library-utils init" in dockerfile
    assert (
        "git -C /opt/kicad-library-utils fetch --depth 1 "
        "https://gitlab.com/kicad/libraries/kicad-library-utils.git" in dockerfile
    )
    assert "git -C /opt/kicad-library-utils checkout FETCH_HEAD" in dockerfile
    assert (
        'git -C /opt/kicad-library-utils rev-parse HEAD)" '
        '= "${KICAD_LIBRARY_UTILS_COMMIT}"' in dockerfile
    )
    assert "rm -rf /opt/kicad-library-utils/.git" in dockerfile
    assert "kicad-library-utils-${KICAD_LIBRARY_UTILS_COMMIT}.tar.gz" not in dockerfile


def test_kicad_pins_survive_apt_security_refresh() -> None:
    dockerfile = Path("docker/circuit-tools.Dockerfile").read_text(encoding="utf-8")

    assert "apt-mark hold" in dockerfile
    assert "kicad-nightly-symbols" in dockerfile
    assert "kicad-nightly-footprints" in dockerfile
    assert (
        "dpkg-query -W -f='${Version}' kicad-nightly | grep -Fx \"${KICAD_NIGHTLY_VERSION}\""
        in dockerfile
    )
    assert "dpkg-query -W -f='${Version}' kicad-nightly-symbols" in dockerfile
    assert 'grep -Fx "${KICAD_NIGHTLY_SYMBOLS_VERSION}"' in dockerfile
    assert "dpkg-query -W -f='${Version}' kicad-nightly-footprints" in dockerfile
    assert 'grep -Fx "${KICAD_NIGHTLY_FOOTPRINTS_VERSION}"' in dockerfile


def test_check_apt_packages_are_unpinned_rows() -> None:
    statuses = check_apt_packages()
    assert [status.name for status in statuses] == ["poppler-utils", "librsvg2-bin"]
    assert all(status.current == "unpinned" and not status.outdated for status in statuses)


def test_check_kicad_ppa_compares_docker_args(tmp_path: Path) -> None:
    import gzip

    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "circuit-tools.Dockerfile").write_text(
        "ARG KICAD_NIGHTLY_VERSION=1\n"
        "ARG KICAD_NIGHTLY_FOOTPRINTS_VERSION=3\n"
        "ARG KICAD_NIGHTLY_SYMBOLS_VERSION=4\n",
        encoding="utf-8",
    )
    payload = gzip.compress(
        b"Package: kicad-nightly\nVersion: 2\n\n"
        b"Package: kicad-nightly-footprints\nVersion: 3\n\n"
        b"Package: kicad-nightly-symbols\nVersion: 5\n"
    )
    statuses = check_kicad_ppa(tmp_path, fetch=lambda url: payload)
    assert [status.name for status in statuses] == [
        "kicad-nightly",
        "kicad-nightly-footprints",
        "kicad-nightly-symbols",
    ]
    assert [status.latest for status in statuses] == ["2", "3", "5"]
    assert [status.outdated for status in statuses] == [True, False, True]
    assert all(status.source == "KiCad PPA resolute" for status in statuses)


def test_check_kicad_download_pins_validate_url_version_and_hash(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    version = "202611281141+54914b100d~190~ubuntu26.04.1"
    (docker / "circuit-tools.Dockerfile").write_text(
        f"ARG KICAD_NIGHTLY_VERSION={version}\n"
        "ARG KICAD_NIGHTLY_DEB_URL=https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/"
        f"kicad-nightly_{version}_amd64.deb\n"
        f"ARG KICAD_NIGHTLY_DEB_SHA256={'a' * 64}\n"
        "ARG KICAD_NIGHTLY_FOOTPRINTS_VERSION=2\n"
        "ARG KICAD_NIGHTLY_FOOTPRINTS_DEB_URL=https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/"
        "kicad-nightly-footprints_2_all.deb\n"
        f"ARG KICAD_NIGHTLY_FOOTPRINTS_DEB_SHA256={'b' * 64}\n"
        "ARG KICAD_NIGHTLY_SYMBOLS_VERSION=3\n"
        "ARG KICAD_NIGHTLY_SYMBOLS_DEB_URL=https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/"
        "kicad-nightly-symbols_2_all.deb\n"
        "ARG KICAD_NIGHTLY_SYMBOLS_DEB_SHA256=not-a-hash\n",
        encoding="utf-8",
    )
    statuses = check_kicad_download_pins(tmp_path)
    assert [status.name for status in statuses] == [
        "kicad-nightly download pin",
        "kicad-nightly-footprints download pin",
        "kicad-nightly-symbols download pin",
    ]
    assert [status.outdated for status in statuses] == [False, False, True]
    assert "kicad-nightly-symbols_3_all.deb" in statuses[2].note
    assert "SHA-256" in statuses[2].note


def test_check_kicad_download_pins_reject_malformed_and_wrong_archive(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    version = "1"
    (docker / "circuit-tools.Dockerfile").write_text(
        f"ARG KICAD_NIGHTLY_VERSION={version}\n"
        "ARG KICAD_NIGHTLY_DEB_URL=https://launchpad.net/~other/+archive/ubuntu/kicad-dev-nightly/+files/"
        f"kicad-nightly_{version}_amd64.deb\n"
        f"ARG KICAD_NIGHTLY_DEB_SHA256={'a' * 64}\n"
        "ARG KICAD_NIGHTLY_FOOTPRINTS_VERSION=2\n"
        "ARG KICAD_NIGHTLY_FOOTPRINTS_DEB_URL=https://[broken/+files/kicad-nightly-footprints_2_all.deb\n"
        f"ARG KICAD_NIGHTLY_FOOTPRINTS_DEB_SHA256={'b' * 64}\n"
        "ARG KICAD_NIGHTLY_SYMBOLS_VERSION=3\n"
        "ARG KICAD_NIGHTLY_SYMBOLS_DEB_URL=https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/"
        "kicad-nightly-symbols_3_all.deb\n"
        f"ARG KICAD_NIGHTLY_SYMBOLS_DEB_SHA256={'c' * 64}\n",
        encoding="utf-8",
    )
    statuses = check_kicad_download_pins(tmp_path)
    assert [status.outdated for status in statuses] == [True, True, False]
    assert "outside the KiCad nightly Launchpad files endpoint" in statuses[0].note
    assert "URL is malformed" in statuses[1].note


def test_measure_image_tools_reads_cern_commit_file(monkeypatch: pytest.MonkeyPatch) -> None:
    output = "\n".join(
        [
            "10.99.0",
            "konnect 0.13.0",
            "Python 3.14.4",
            "circuit=0.0.1",
            "semeru_jre=27.0.0.0",
            "freerouting=2.4.1",
            "9dba1850616da7fb1a4834531a3a1f0fff7c8666",
            "kicad-nightly=202609190245+6d837080a5~189~ubuntu26.04.1",
            "kicad-nightly-footprints=202609171319+1df46f29b~14~ubuntu26.04.1",
            "kicad-nightly-symbols=202609181937+a82391d3d~12~ubuntu26.04.1",
        ]
    )

    def fake_run(*args: Any, **kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    monkeypatch.setattr("scripts.measure_image_tools.subprocess.run", fake_run)
    result = measure("circuit-tools:dev")
    assert result["cern_commit"] == "9dba1850616da7fb1a4834531a3a1f0fff7c8666"


def test_measure_image_tools_rejects_unknown_cern_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = "\n".join(
        [
            "10.99.0",
            "konnect 0.13.0",
            "Python 3.14.4",
            "circuit=0.0.1",
            "semeru_jre=27.0.0.0",
            "freerouting=2.4.1",
            "unknown",
            "kicad-nightly=202609190245+6d837080a5~189~ubuntu26.04.1",
            "kicad-nightly-footprints=202609171319+1df46f29b~14~ubuntu26.04.1",
            "kicad-nightly-symbols=202609181937+a82391d3d~12~ubuntu26.04.1",
        ]
    )

    def fake_run(*args: Any, **kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    monkeypatch.setattr("scripts.measure_image_tools.subprocess.run", fake_run)
    with pytest.raises(ValueError, match="metadata probe omitted"):
        measure("ghcr.io/example/circuit-tools@sha256:" + "a" * 64)


def test_measure_image_tools_fails_closed_on_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def hanging_run(args: list[str], **kwargs: Any) -> SimpleNamespace:
        assert kwargs["timeout"] > 0
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr("scripts.measure_image_tools.subprocess.run", hanging_run)
    with pytest.raises(RuntimeError, match="timed out"):
        measure("circuit-tools:dev")


def test_check_pypi_lock_reports_transitive_drift(tmp_path: Path) -> None:
    output = (
        "Resolved 42 packages in 1.23s\n"
        "Update transitive-dep v1.0.0 -> v1.1.0\n"
        "Add new-dep v2.0.0\n"
        "Remove old-dep v3.0.0\n"
        "Update pydantic v2.0.0 -> v2.1.0\n"
    )
    statuses = check_pypi_lock(
        tmp_path,
        {"pydantic"},
        run_uv=lambda command, cwd: output,
    )
    by_name = {status.name: status for status in statuses}
    assert set(by_name) == {
        "transitive-dep (transitive)",
        "new-dep (transitive)",
        "old-dep (transitive)",
    }
    assert by_name["transitive-dep (transitive)"].current == "1.0.0"
    assert by_name["transitive-dep (transitive)"].latest == "1.1.0"
    assert by_name["new-dep (transitive)"].latest == "2.0.0"
    assert by_name["new-dep (transitive)"].note == "would be added"
    assert by_name["old-dep (transitive)"].current == "3.0.0"
    assert by_name["old-dep (transitive)"].latest == "-"
    assert all(status.outdated for status in statuses)


def test_check_uv_pin_compares_required_version(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.12"\n[tool.uv]\nrequired-version = "==0.12.18"\n',
        encoding="utf-8",
    )
    statuses = check_uv_pin(
        tmp_path,
        fetch_json=lambda url: {"info": {"version": "0.12.18"}},
    )
    assert len(statuses) == 1
    assert statuses[0].current == "0.12.18"
    assert not statuses[0].outdated
    statuses = check_uv_pin(
        tmp_path,
        fetch_json=lambda url: {"info": {"version": "0.13.0"}},
    )
    assert statuses[0].outdated


def test_fetch_failures_are_unknown_and_counted(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def failed_json(url: str) -> Any:
        raise OSError(url)

    statuses = [
        *check_uv_pin(dependency_updates_module.ROOT, fetch_json=failed_json),
        *check_docker_base(dependency_updates_module.ROOT, fetch_json=failed_json),
    ]
    unknown = [status for status in statuses if status.fetch_failed]

    assert unknown
    assert all(not status.outdated for status in unknown)
    assert {"Docker Hub", "PyPI"} <= {status.source for status in unknown}

    def failed_report(_root: Path, **_kwargs: Any) -> list[Status]:
        return unknown

    monkeypatch.setattr(dependency_updates_module, "check_dependency_updates", failed_report)
    report_json = tmp_path / "report.json"
    report_markdown = tmp_path / "report.md"
    assert (
        dependency_updates_module.main(
            [
                "--repo-root",
                str(dependency_updates_module.ROOT),
                "--json",
                str(report_json),
                "--markdown",
                str(report_markdown),
            ]
        )
        == 0
    )
    report = json.loads(report_json.read_text(encoding="utf-8"))
    assert report["unknown_count"] == len(unknown)
    assert report["outdated_count"] == 0
    assert "| unknown |" in report_markdown.read_text(encoding="utf-8")


def test_git_clones_parse_workflow_pins() -> None:
    statuses = check_git_clones(
        dependency_updates_module.ROOT, list_remote_tags=lambda url: ["3.1.7"]
    )
    lynis = next(status for status in statuses if status.name == "CISOfy/lynis")
    assert lynis.current == "3.1.7"
    assert lynis.latest == "3.1.7"
    assert lynis.source == "git clone (container-audit.yml)"
    assert lynis.outdated is False
    # The SDK checkout pins "v${SDK_VERSION}" — a variable, not a literal pin.
    assert {status.name for status in statuses} == {"CISOfy/lynis"}


def test_git_clones_report_outdated_and_fetch_failed(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "audit.yml").write_text(
        "      - run: |\n"
        "          git clone --depth 1 --branch 3.1.7 \\\n"
        '            https://github.com/CISOfy/lynis "$RUNNER_TEMP/lynis"\n',
        encoding="utf-8",
    )
    statuses = check_git_clones(tmp_path, list_remote_tags=lambda url: ["3.1.7", "3.2.0"])
    lynis = next(status for status in statuses if status.name == "CISOfy/lynis")
    assert lynis.latest == "3.2.0"
    assert lynis.outdated is True

    def failed_tags(url: str) -> list[str]:
        raise OSError(url)

    statuses = check_git_clones(tmp_path, list_remote_tags=failed_tags)
    lynis = next(status for status in statuses if status.name == "CISOfy/lynis")
    assert lynis.latest == "?"
    assert lynis.fetch_failed is True
    assert lynis.outdated is False


def test_check_github_actions_compares_dereferenced_tag_commits(
    tmp_path: Path,
) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    # scorecard-action v2.4.4 is an annotated tag: its tag-object SHA differs
    # from the dereferenced commit the pin records.
    (workflows / "security.yml").write_text(
        "      - uses: ossf/scorecard-action@" + "a" * 40 + " # v2.4.4\n"
        "      - uses: anchore/sbom-action@" + "b" * 40 + " # v0.24.3\n",
        encoding="utf-8",
    )
    commits = {
        "https://github.com/ossf/scorecard-action": {"v2.4.4": "a" * 40},
        "https://github.com/anchore/sbom-action": {"v0.24.3": "c" * 40},
    }

    statuses = check_github_actions(tmp_path, list_remote_tag_commits=lambda url: commits[url])
    by_name = {status.name: status for status in statuses}
    scorecard = by_name["Action ossf/scorecard-action"]
    assert scorecard.latest == "a" * 40
    assert scorecard.outdated is False
    sbom = by_name["Action anchore/sbom-action"]
    assert sbom.latest == "c" * 40
    assert sbom.outdated is True


def test_check_github_actions_fetch_failure_is_unknown(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "security.yml").write_text(
        "      - uses: ossf/scorecard-action@" + "a" * 40 + " # v2.4.4\n",
        encoding="utf-8",
    )

    def failed(url: str) -> dict[str, str]:
        raise OSError(url)

    statuses = check_github_actions(tmp_path, list_remote_tag_commits=failed)
    assert statuses[0].latest == "?"
    assert statuses[0].fetch_failed is True
    assert statuses[0].outdated is False


def test_check_github_actions_parses_subpath_actions(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    # Subpath actions (github/codeql-action/upload-sarif) resolve remote tags
    # against the owner/repo prefix but keep their full path in the report.
    (workflows / "scan.yml").write_text(
        "      - uses: github/codeql-action/upload-sarif@" + "a" * 40 + " # v4.0.0\n",
        encoding="utf-8",
    )
    commits = {"https://github.com/github/codeql-action": {"v4.0.0": "a" * 40}}

    statuses = check_github_actions(tmp_path, list_remote_tag_commits=lambda url: commits[url])
    assert len(statuses) == 1
    status = statuses[0]
    assert status.name == "Action github/codeql-action/upload-sarif"
    assert status.latest == "a" * 40
    assert status.outdated is False


def test_check_github_actions_uses_newest_stable_tag(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "scan.yml").write_text(
        "      - uses: github/codeql-action/init@" + "a" * 40 + " # v4.39.6\n",
        encoding="utf-8",
    )
    commits = {
        "https://github.com/github/codeql-action": {
            "v4.39.6": "a" * 40,
            "v4.39.7": "b" * 40,
        }
    }

    statuses = check_github_actions(tmp_path, list_remote_tag_commits=lambda url: commits[url])

    assert statuses[0].latest == "b" * 40
    assert statuses[0].outdated is True
    assert statuses[0].note == "latest tag v4.39.7"


def test_check_workflow_downloads_parses_direct_pins(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "workflow-lint.yml").write_text(
        "run: curl -fLO https://github.com/rhysd/actionlint/releases/download/"
        "v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz\n"
        "run: pip install /tmp/zizmor-1.30.1-py3-none-manylinux_2_28_x86_64.whl\n",
        encoding="utf-8",
    )
    (workflows / "publish.yml").write_text(
        "      - uses: aquasecurity/trivy-action@" + "b" * 40 + "\n"
        "        with:\n"
        "          version: v0.75.0\n"
        "          scan-type: image\n"
        "      - name: next step\n",
        encoding="utf-8",
    )

    def fetch_json(url: str) -> Any:
        return {
            "https://pypi.org/pypi/zizmor/json": {"info": {"version": "1.30.1"}},
            "https://api.github.com/repos/rhysd/actionlint/releases/latest": {
                "tag_name": "v1.7.12"
            },
            "https://api.github.com/repos/aquasecurity/trivy/releases/latest": {
                "tag_name": "v0.76.0"
            },
        }[url]

    statuses = check_workflow_downloads(
        tmp_path,
        fetch_json=fetch_json,
        list_remote_tags=lambda url: ["v1.7.12"] if "actionlint" in url else ["v0.75.0", "v0.76.0"],
    )
    by_name = {status.name: status for status in statuses}
    assert by_name["Actionlint (workflow-lint.yml)"].latest == "1.7.12"
    assert by_name["Zizmor (workflow-lint.yml)"].latest == "1.30.1"
    trivy = by_name["Trivy binary (publish.yml)"]
    assert trivy.current == "0.75.0"
    assert trivy.latest == "0.76.0"
    assert trivy.outdated is True


def test_check_workflow_downloads_flags_unpinned_trivy(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "scan.yml").write_text(
        "      - uses: aquasecurity/trivy-action@" + "c" * 40 + "\n"
        "        with:\n"
        "          scan-type: image\n"
        "      - name: next step\n",
        encoding="utf-8",
    )

    statuses = check_workflow_downloads(tmp_path, fetch_json=lambda url: {})
    assert len(statuses) == 1
    status = statuses[0]
    assert status.name == "Trivy binary (scan.yml)"
    assert status.current == "implicit"
    assert status.outdated is False
    assert "implicit" in status.note


def test_check_sdk_build_layout_reports_layout_drift(tmp_path: Path) -> None:
    (tmp_path / "uv.lock").write_text(
        '[[package]]\nname = "openhands-sdk"\nversion = "1.53.0"\n',
        encoding="utf-8",
    )
    needle = dependency_updates_module.SDK_CACHE_NEEDLE.encode()

    intact = check_sdk_build_layout(tmp_path, fetch=lambda url: needle)
    assert intact[0].current == "v1.53.0"
    assert intact[0].latest == "intact"
    assert intact[0].outdated is False

    changed = check_sdk_build_layout(tmp_path, fetch=lambda url: b"cache_tags = []")
    assert changed[0].latest == "changed"
    assert changed[0].outdated is True


def test_trivy_report_utils_cis_totals_and_blocking_table(tmp_path: Path) -> None:
    from scripts.trivy_report_utils import (
        blocking_cve_rows,
        cis_summary_totals,
        main,
        render_blocking_table,
    )

    report = {
        "Results": [
            {
                "Target": "image",
                "Vulnerabilities": [
                    {
                        "VulnerabilityID": "CVE-1",
                        "PkgName": "openssl",
                        "Severity": "CRITICAL",
                        "InstalledVersion": "1.0",
                        "FixedVersion": "1.1",
                    },
                    {
                        "VulnerabilityID": "CVE-2",
                        "PkgName": "curl",
                        "Severity": "LOW",
                        "InstalledVersion": "1.0",
                        "FixedVersion": "2.0",
                    },
                ],
                "MisconfSummary": {"Successes": 9, "Failures": 2},
            }
        ]
    }
    assert cis_summary_totals(report) == {"passed": 9, "failed": 2}
    rows = blocking_cve_rows(report)
    assert [row[0] for row in rows] == ["CVE-1"]
    table = render_blocking_table("circuit-tools", rows)
    assert "## Blocking circuit-tools findings" in table
    assert "1 fixable HIGH/CRITICAL finding(s)" in table

    report_path = tmp_path / "trivy.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")
    assert main(["cis-nonempty", str(report_path)]) == 0
    report_path.write_text(json.dumps({"Results": []}), encoding="utf-8")
    assert main(["cis-nonempty", str(report_path)]) == 1


def test_check_python_versions_flags_older_minors(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.12"\n',
        encoding="utf-8",
    )
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(
        "jobs:\n  test:\n    steps:\n      - uses: actions/setup-python@x\n"
        '        with:\n          python-version: "3.12"\n',
        encoding="utf-8",
    )
    statuses = check_python_versions(
        tmp_path,
        list_remote_tags=lambda url: ["v3.11.9", "v3.12.1", "v3.13.0", "v3.14.0"],
    )
    assert statuses
    assert all(status.latest == "3.14" for status in statuses)
    assert all(status.outdated for status in statuses)
    assert {status.source for status in statuses} == {"pyproject.toml", "ci.yml"}


def test_check_python_versions_skips_older_legs_when_source_covers_latest(
    tmp_path: Path,
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.12"\n',
        encoding="utf-8",
    )
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(
        "jobs:\n  verify:\n    strategy:\n      matrix:\n"
        '        python-version: ["3.12", "3.13", "3.14", "3.15"]\n',
        encoding="utf-8",
    )
    statuses = check_python_versions(
        tmp_path,
        list_remote_tags=lambda url: ["v3.12.0", "v3.13.0", "v3.14.0", "v3.15.0"],
    )
    ci_statuses = [status for status in statuses if status.source.endswith("ci.yml")]
    assert ci_statuses
    assert all(not status.outdated for status in ci_statuses)


def test_check_docker_base_tracks_ubuntu_and_uv_images(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "circuit-tools.Dockerfile").write_text(
        "FROM ghcr.io/astral-sh/uv:0.12.18 AS uv\nFROM ubuntu:26.04\nFROM debian:13\n",
        encoding="utf-8",
    )

    def fetch_json(url: str) -> Any:
        host = urlsplit(url).hostname
        if host == "hub.docker.com":
            return {"results": [{"name": "26.04"}, {"name": "24.10"}], "next": None}
        if host == "pypi.org":
            return {"info": {"version": "0.13.0"}}
        raise ValueError(url)

    statuses = check_docker_base(tmp_path, fetch_json=fetch_json)
    by_name = {status.name: status for status in statuses}
    assert by_name["Docker base ubuntu"].latest == "26.04"
    assert not by_name["Docker base ubuntu"].outdated
    assert by_name["uv base image"].latest == "0.13.0"
    assert by_name["uv base image"].outdated
    assert by_name["Docker base debian"].note == "unhandled image"


def test_check_docker_base_strips_digest_pins(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "circuit-tools.Dockerfile").write_text(
        "FROM ghcr.io/astral-sh/uv:0.12.22@sha256:aaa AS uv\nFROM ubuntu:26.04@sha256:bbb\n",
        encoding="utf-8",
    )

    def fetch_json(url: str) -> Any:
        host = urlsplit(url).hostname
        if host == "hub.docker.com":
            return {"results": [{"name": "26.04"}], "next": None}
        if host == "pypi.org":
            return {"info": {"version": "0.12.22"}}
        raise ValueError(url)

    statuses = check_docker_base(tmp_path, fetch_json=fetch_json)
    by_name = {status.name: status for status in statuses}
    assert by_name["Docker base ubuntu"].current == "26.04"
    assert not by_name["Docker base ubuntu"].outdated
    assert by_name["uv base image"].current == "0.12.22"
    assert not by_name["uv base image"].outdated


def test_check_python_versions_fails_closed_without_stable_tags(
    tmp_path: Path,
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.12"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="no stable CPython"):
        check_python_versions(tmp_path, list_remote_tags=lambda url: [])


def test_apply_deferrals_suppresses_matching_statuses(tmp_path: Path) -> None:
    statuses = [
        Status("Python minor (ci.yml)", "3.12", "3.14", "ci.yml", True),
        Status("uv", "0.12.18", "0.13.0", "pyproject", True),
        Status("Konnect", "0.13.0", "0.13.0", "GitHub", False),
    ]
    deferrals = [
        {
            "target": "python minor",
            "version": "3.x",
            "reason": "pending SDK verification",
            "recheck_by": "2099-12-31",
        }
    ]
    applied = apply_deferrals(statuses, deferrals)
    assert applied[0].decision == "保留\uff08記録済み\uff09"
    assert not applied[0].outdated
    assert "pending SDK verification" in applied[0].note
    assert applied[1].outdated
    assert applied[1].decision == ""
    expired = apply_deferrals(
        statuses,
        [{**deferrals[0], "recheck_by": "2000-01-01"}],
    )
    assert expired[0].outdated
    assert "保留期限切れ" in expired[0].note


def test_apply_deferrals_skips_version_mismatch(tmp_path: Path) -> None:
    statuses = [Status("Python minor (ci.yml)", "3.12", "4.0", "ci.yml", True)]
    deferrals = [
        {
            "target": "python minor",
            "version": "3.x",
            "reason": "pending",
            "recheck_by": "2099-12-31",
        }
    ]
    applied = apply_deferrals(statuses, deferrals)
    assert applied[0].outdated
    assert applied[0].decision == ""


def test_e2e_authoring_fails_closed_on_bad_brief(tmp_path: Path) -> None:
    import subprocess
    import sys

    repo = Path(__file__).parents[1]
    bad = tmp_path / "bad.json"
    bad.write_text('{"bad": 1', encoding="utf-8")
    workdir = tmp_path / "work"
    proc = subprocess.run(
        [
            sys.executable,
            str(repo / "scripts" / "e2e_authoring.py"),
            "--brief",
            str(bad),
            "--workdir",
            str(workdir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    out = json.loads(proc.stdout)
    assert out["verdict"] == "fail"
    assert out["stage"] == "load"
    written = json.loads((workdir / "e2e-authoring.json").read_text(encoding="utf-8"))
    assert written["verdict"] == "fail"
    assert written["error"]["step"] == "load"


def _e2e_authoring_module():
    """Load e2e_authoring with the scripts dir on sys.path (sibling imports)."""
    import importlib
    import sys

    scripts_dir = str(Path(__file__).parents[1] / "scripts")
    sys.path.insert(0, scripts_dir)
    try:
        return importlib.import_module("e2e_authoring")
    finally:
        sys.path.remove(scripts_dir)


def test_e2e_authoring_record_unifies_step() -> None:
    """Every authoring.jsonl line names its pipeline step."""
    import io

    module = _e2e_authoring_module()
    _record = module._record

    log = io.StringIO()
    _record(log, {"tool": "circuit_render", "payload": {}, "result": {"ok": True}})
    _record(log, {"method": "initialize", "payload": {}})
    lines = log.getvalue().splitlines()
    assert len(lines) == 2
    first, second = (json.loads(line) for line in lines)
    assert first["step"] == "circuit_render"
    assert second["step"] == "initialize"


def test_e2e_authoring_session_advances_message_id_per_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each tool call and each advisory (even a failed one) consumes one JSON-RPC id."""
    import io

    module = _e2e_authoring_module()
    calls: list[tuple[int, str]] = []

    def fake_call_tool(
        _process: object, next_id: int, name: str, _arguments: object, _timeout: float
    ) -> tuple[object, int]:
        calls.append((next_id, name))
        if name == "broken":
            raise RuntimeError("boom")
        return {"status": "ok"}, next_id + 1

    monkeypatch.setattr(module, "call_tool", fake_call_tool)
    session = module.KonnectSession(cast(Any, object()), 7, io.StringIO())
    results: list[Any] = []

    assert session.call("first", {}) == {"status": "ok"}
    assert session.advise("broken", {}, "intake", results) is None
    assert session.advise("second", {}, "intake", results) == {"status": "ok"}

    assert calls == [(7, "first"), (8, "broken"), (9, "second")]
    assert session.next_id == 10
    assert [item.status for item in results] == ["error", "ok"]


def test_e2e_authoring_prunes_empty_export_dirs(tmp_path: Path) -> None:
    """Export dirs left empty by timed-out ops are removed."""
    _prune_empty_dirs = _e2e_authoring_module()._prune_empty_dirs

    root = tmp_path / "konnect-exports"
    (root / "export_bom").mkdir(parents=True)
    (root / "render" / "nested").mkdir(parents=True)
    (root / "kept").mkdir()
    (root / "kept" / "out.json").write_text("{}", encoding="utf-8")

    _prune_empty_dirs(root)

    assert root.is_dir()
    assert [child.name for child in root.iterdir()] == ["kept"]

    _prune_empty_dirs(tmp_path / "missing")


def test_default_run_uv_reads_update_lines_from_stderr(tmp_path: Path) -> None:
    fake_uv = tmp_path / "fake-uv"
    fake_uv.write_text(
        "#!/bin/sh\necho 'Update transitive-dep v1.0.0 -> v1.1.0' >&2\n",
        encoding="utf-8",
    )
    fake_uv.chmod(0o755)
    output = dependency_updates_module._default_run_uv(  # pyright: ignore[reportPrivateUsage]
        [str(fake_uv)], tmp_path
    )
    assert "Update transitive-dep v1.0.0 -> v1.1.0" in output
