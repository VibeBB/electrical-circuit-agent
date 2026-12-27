"""Tests for PyPI yank diagnostic fallback in check_dependency_updates."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from scripts import check_dependency_updates as cdu


def test_check_pypi_lock_reports_yanked_package(tmp_path: Path) -> None:
    def failing_uv(command: list[str], cwd: Path) -> str:
        raise subprocess.CalledProcessError(
            1,
            command,
            stderr="Because foo-pkg==1.0.0 was yanked, resolution failed",
        )

    def fake_fetch(url: str) -> dict[str, object]:
        assert url.endswith("/pypi/foo-pkg/json")
        return {"info": {"version": "1.0.1"}}

    rows = cdu.check_pypi_lock(
        tmp_path,
        set(),
        run_uv=failing_uv,
        fetch_json=fake_fetch,
    )
    assert len(rows) == 1
    assert rows[0].current == "1.0.0"
    assert rows[0].latest == "1.0.1"
    assert rows[0].outdated is True
    assert "yanked" in rows[0].note


def test_check_pypi_lock_reraises_non_yank_error(tmp_path: Path) -> None:
    def failing_uv(command: list[str], cwd: Path) -> str:
        raise subprocess.CalledProcessError(1, command, stderr="network timeout")

    with pytest.raises(subprocess.CalledProcessError):
        cdu.check_pypi_lock(tmp_path, set(), run_uv=failing_uv)


def test_yanked_range_and_no_replacement_cases(tmp_path: Path) -> None:
    def failing_range(command: list[str], cwd: Path) -> str:
        raise subprocess.CalledProcessError(
            1,
            command,
            stderr="error: example-pkg>=1.0.0,<=1.0.2 were yanked (reason: broken)",
        )

    rows = cdu.check_pypi_lock(
        tmp_path,
        set(),
        run_uv=failing_range,
        fetch_json=lambda _url: {"info": {"version": "1.0.3", "yanked": False}},
    )
    assert len(rows) == 1
    assert rows[0].current == ">=1.0.0,<=1.0.2"
    assert rows[0].latest == "1.0.3"
    assert rows[0].outdated is True

    def failing_same(command: list[str], cwd: Path) -> str:
        raise subprocess.CalledProcessError(
            1,
            command,
            stderr="error: solo-pkg==2.0.0 was yanked",
        )

    rows_same = cdu.check_pypi_lock(
        tmp_path,
        set(),
        run_uv=failing_same,
        fetch_json=lambda _url: {"info": {"version": "2.0.0", "yanked": True}},
    )
    assert len(rows_same) == 1
    assert rows_same[0].latest == "?"
    assert rows_same[0].outdated is False
    assert rows_same[0].fetch_failed is True
