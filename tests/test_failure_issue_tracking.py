from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/main-ci-failure-issue.yml"
STUB = r"""
gh() {
  printf '%s\n' "$*" >> "$CALLS"
  case "$1 $2" in
    'api repos/VibeBB/example/git/matching-refs/heads/v1.'*) echo "$HEADS" ;;
    'api repos/VibeBB/example/commits/refs%2Ftags%2Fv1.'*) echo abc ;;
    'run view') echo "release-validation" ;;
    'run list')
      case "$*" in
        *'--branch v1.0.0 --event push --commit abc'*) echo success ;;
        *'--branch v1.1.0 --event push --commit abc'*) echo failure ;;
        *) return 1 ;;
      esac ;;
    'issue list')
      case "$*:$MODE" in
        *'--label ci-release-failure'*:reconcile)
          printf '17\tRelease failure: v1.0.0\n18\tRelease failure: v1.1.0\n' ;;
        *'--label ci-release-failure'*:issue)
          echo '[{"number":17,"title":"Release failure: v1.0.0"}]' ;;
        *'--jq'*) : ;;
        *) echo '[]' ;;
      esac ;;
    'label create'|'issue create'|'issue close'|'issue comment') : ;;
    *) return 1 ;;
  esac
}
sleep() { :; }
"""


def _run(tmp_path: Path, job: str, **overrides: str) -> str:
    calls = tmp_path / "calls"
    text = WORKFLOW.read_text(encoding="utf-8")
    block = re.search(rf"(?ms)^  {job}:\n(.*?)(?=^  \w+:|\Z)", text)
    assert block is not None
    script = dedent(block[1].split("        run: |\n", 1)[1])
    env = {
        **os.environ,
        "CALLS": str(calls),
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_REPOSITORY": "VibeBB/example",
        "CONCLUSION": "failure",
        "MODE": "",
        "HEAD_REF": "v1.0.0",
        "HEAD_SHA": "abc",
        "HEADS": "[]",
        "RUN_PATH": ".github/workflows/release.yml",
        "RUN_URL": "https://github.com/VibeBB/example/actions/runs/23",
        "RUN_ID": "23",
        "WORKFLOW_NAME": "Release",
        **overrides,
    }
    env.pop("BASH_ENV", None)
    subprocess.run(
        ["bash", "-c", STUB + script],
        check=True,
        env=env,
        capture_output=True,
        encoding="utf-8",
    )
    return calls.read_text(encoding="utf-8")


def test_tag_release_failure_creates_tag_issue(tmp_path: Path) -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    trigger = workflow.split("  workflow_run:\n", 1)[1].split("  #", 1)[0]
    assert re.search(r"^\s*(?:- )?[\"']?Release[\"']?,?$", trigger, re.MULTILINE)
    assert "branches:" not in trigger
    assert "types: [completed]" in trigger
    assert "head_repository.full_name == github.repository" in workflow
    calls = _run(tmp_path, "report")
    assert "issue create --repo VibeBB/example --title Release failure: v1.0.0" in calls
    assert "--label ci-release-failure" in calls


def test_repeated_tag_failure_comments_on_existing_issue(tmp_path: Path) -> None:
    calls = _run(tmp_path, "report", MODE="issue")
    assert "issue comment 17" in calls
    assert "issue create" not in calls


def test_branch_named_like_a_tag_does_not_open_issue(tmp_path: Path) -> None:
    calls = _run(tmp_path, "report", HEADS='[{"ref":"refs/heads/v1.0.0"}]')
    assert "issue create" not in calls


def test_main_success_does_not_close_tag_failure(tmp_path: Path) -> None:
    scope = {"HEAD_REF": "main", "CONCLUSION": "success", "MODE": "issue"}
    calls = _run(tmp_path, "report", **scope)
    assert "issue close" not in calls
    assert "--label ci-release-failure" not in calls


def test_reconciliation_closes_green_tag_without_backfill(tmp_path: Path) -> None:
    calls = _run(tmp_path, "reconcile", MODE="reconcile")
    assert "issue close 17" in calls
    assert "issue close 18" not in calls
    assert calls.count("run list") == 2
    assert "issue create" not in calls
