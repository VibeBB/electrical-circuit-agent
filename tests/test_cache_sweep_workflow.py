import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _delete_step_script() -> str:
    lines = (ROOT / ".github/workflows/cache-sweep.yml").read_text(encoding="utf-8").splitlines()
    name_index = next(i for i, line in enumerate(lines) if "- name: Delete stale caches" in line)
    run_index = next(i for i in range(name_index, len(lines)) if lines[i].strip() == "run: |")
    run_indent = len(lines[run_index]) - len(lines[run_index].lstrip())
    script_lines: list[str] = []
    for line in lines[run_index + 1 :]:
        indent = len(line) - len(line.lstrip())
        if line.strip() and indent <= run_indent:
            break
        script_lines.append(line[run_indent + 2 :] if line.strip() else "")
    return "\n".join(script_lines) + "\n"


def test_cache_sweep_counts_only_successful_deletions(tmp_path: Path) -> None:
    script = tmp_path / "sweep.sh"
    script.write_text(_delete_step_script(), encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(
        """#!/usr/bin/env bash
set -euo pipefail
if [[ "${1:-}" == "api" && "${2:-}" == "-X" && "${3:-}" == "DELETE" ]]; then
  if [[ "${4:-}" == */1 ]]; then
    exit 0
  fi
  exit 1
fi
if [[ "${1:-}" == "api" ]]; then
  printf '1\tcache-trivy-2026-01-01\t2026-01-01T00:00:00Z\n'
  printf '2\tcache-trivy-2026-01-02\t2026-01-02T00:00:00Z\n'
fi
""",
        encoding="utf-8",
    )
    gh.chmod(0o755)
    date = bin_dir / "date"
    date.write_text(
        """#!/usr/bin/env python3
import sys
from datetime import datetime, timedelta, timezone

args = sys.argv[1:]
now = datetime.now(timezone.utc)
if args == ["+%G-W%V"]:
    iso = now.isocalendar()
    print(f"{iso.year:04d}-W{iso.week:02d}")
elif len(args) == 4 and args[:2] == ["-u", "-d"]:
    value, fmt = args[2], args[3]
    if value == "2 days ago":
        moment = now - timedelta(days=2)
    else:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if fmt == "+%s":
        print(int(moment.timestamp()))
    else:
        raise SystemExit(f"unsupported date format: {fmt}")
else:
    raise SystemExit(f"unsupported date invocation: {args}")
""",
        encoding="utf-8",
    )
    date.chmod(0o755)
    summary = tmp_path / "summary"
    env = os.environ.copy()
    env.update(
        {
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "GITHUB_REPOSITORY": "owner/repo",
            "GITHUB_STEP_SUMMARY": str(summary),
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "X64",
        }
    )
    subprocess.run(["bash", str(script)], check=True, env=env)
    assert "deleted 1 stale cache entries" in summary.read_text(encoding="utf-8")
