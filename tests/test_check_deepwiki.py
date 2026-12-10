"""Tests for scripts/check_deepwiki.py."""

from __future__ import annotations

import copy
import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_deepwiki", ROOT / "scripts/check_deepwiki.py")
assert SPEC is not None
CHECK = importlib.util.module_from_spec(SPEC)
LOADER = SPEC.loader
assert LOADER is not None
LOADER.exec_module(CHECK)

GUIDANCE = (
    "Use these files as the factual base before summarizing; "
    "do not infer behavior from file names alone."
)
SOURCE_NOTE = f"Primary sources: `README.md`. {GUIDANCE}"


def minimal_config() -> dict[str, Any]:
    return {
        "repo_notes": [],
        "pages": [
            {
                "title": "Overview",
                "purpose": "Explain the repository.",
                "page_notes": [
                    {"content": SOURCE_NOTE},
                    {"content": "Keep the overview concise."},
                ],
            }
        ],
    }


def test_repository_config_is_valid_and_hierarchical() -> None:
    config = CHECK.load_config(ROOT / ".devin/wiki.json")
    pages, notes = CHECK.validate(config, root=ROOT)
    assert pages <= CHECK.MAX_PAGES
    assert notes <= CHECK.MAX_NOTES
    assert config["pages"][0]["title"] == "Overview"
    assert sum(1 for page in config["pages"] if page.get("parent") is None) == 1
    parents = {page["title"]: page.get("parent") for page in config["pages"]}
    depth = 0
    for title in parents:
        node = title
        current = 0
        while parents[node] is not None:
            node = parents[node]
            current += 1
        depth = max(depth, current)
    assert depth >= 2
    assert all(len(page["page_notes"]) >= 2 for page in config["pages"])


def test_minimal_config_boundary() -> None:
    assert CHECK.validate(minimal_config(), root=ROOT) == (1, 2)


@pytest.mark.parametrize(
    "note",
    [
        "bare string",
        {},
        {"content": ""},
        {"content": "valid", "typo": True},
        {"content": "valid", "author": ""},
    ],
)
def test_rejects_invalid_note_shapes(note: object) -> None:
    config = minimal_config()
    config["pages"][0]["page_notes"][1] = note
    with pytest.raises(ValueError):
        CHECK.validate(config, root=ROOT)


def test_rejects_unknown_parent_and_cycles() -> None:
    config = minimal_config()
    child = copy.deepcopy(config["pages"][0])
    child["title"] = "Child"
    child["parent"] = "Missing"
    child["page_notes"] = [
        {"content": "Primary sources: `README.md`. Child source context."},
        {"content": "Child-specific guidance."},
    ]
    config["pages"].append(child)
    with pytest.raises(ValueError, match="unknown parent"):
        CHECK.validate(config, root=ROOT)

    config = minimal_config()
    child = copy.deepcopy(config["pages"][0])
    child["title"] = "Child"
    child["parent"] = "Overview"
    child["page_notes"] = [
        {"content": "Primary sources: `README.md`. Child source context."},
        {"content": "Child-specific guidance."},
    ]
    config["pages"][0]["parent"] = "Child"
    config["pages"].append(child)
    with pytest.raises(ValueError, match="parent cycle"):
        CHECK.validate(config, root=ROOT)


def test_rejects_missing_or_placeholder_source_paths() -> None:
    for source in ["missing/file.py", "<name>.fw.json", "/absolute/path", "../outside"]:
        config = minimal_config()
        config["pages"][0]["page_notes"][0]["content"] = f"Primary sources: `{source}`. {GUIDANCE}"
        with pytest.raises(ValueError, match="invalid source path"):
            CHECK.validate(config, root=ROOT)


def test_rejects_duplicate_notes_and_stale_summary_markers() -> None:
    config = minimal_config()
    config["pages"][0]["page_notes"].append({"content": "Keep the overview concise."})
    with pytest.raises(ValueError, match="duplicate note"):
        CHECK.validate(config, root=ROOT)

    config = minimal_config()
    config["pages"][0]["page_notes"][0]["content"] += " Key module intent: copied docstring"
    with pytest.raises(ValueError, match="stale generated source summary"):
        CHECK.validate(config, root=ROOT)


def test_limits_and_duplicate_json_keys(tmp_path: Path) -> None:
    config = minimal_config()
    config["pages"] = []
    with pytest.raises(ValueError, match="1 to 30"):
        CHECK.validate(config, root=ROOT)

    config = minimal_config()
    config["repo_notes"] = [{"content": f"repo {index}"} for index in range(99)]
    with pytest.raises(ValueError, match="total exceeds 100"):
        CHECK.validate(config, root=ROOT)

    path = tmp_path / "wiki.json"
    path.write_text(
        '{"repo_notes": [], "pages": [], "pages": []}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate JSON key"):
        CHECK.load_config(path)


def test_cli_fails_closed_for_malformed_json(tmp_path: Path) -> None:
    path = tmp_path / "wiki.json"
    path.write_text("{", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_deepwiki.py"), str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "DeepWiki config: ERROR:" in result.stderr
