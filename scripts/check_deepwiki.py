#!/usr/bin/env python3
"""Validate the repository's DeepWiki steering configuration."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
MAX_PAGES = 30
MAX_NOTES = 100
MAX_NOTE_CHARS = 10000
MIN_PAGE_NOTES = 2
MAX_PAGE_NOTES = 3
FORBIDDEN_STALE_MARKERS = ("Key module intent:", "Key source structure:")

Note = dict[str, str]


def object_fields(
    value: object, required: set[str], optional: set[str], location: str
) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{location}: missing or unknown fields, or expected object")
    candidate = cast(dict[object, object], value)
    keys: set[str] = set()
    for key in candidate:
        if not isinstance(key, str):
            raise ValueError(f"{location}: expected string object keys")
        keys.add(key)
    if not required <= keys or keys - required - optional:
        raise ValueError(f"{location}: missing or unknown fields, or expected object")
    return cast(dict[str, object], value)


def text(value: object, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{location}: expected nonempty string")
    return value


def notes(value: object, location: str) -> list[Note]:
    if not isinstance(value, list):
        raise ValueError(f"{location}: expected array")
    result: list[Note] = []
    for index, raw_item in enumerate(cast(list[object], value)):
        label = f"{location}[{index}]"
        item = object_fields(raw_item, {"content"}, {"author"}, label)
        content = text(item["content"], label + ".content")
        if len(content) > MAX_NOTE_CHARS:
            raise ValueError(f"{label}: note exceeds {MAX_NOTE_CHARS} characters")
        note = {"content": content}
        if "author" in item:
            note["author"] = text(item["author"], label + ".author")
        result.append(note)
    return result


def source_paths(content: str) -> list[str]:
    return re.findall(r"`([^`]+)`", content)


def validate(config_value: object, root: Path = ROOT) -> tuple[int, int]:
    config = object_fields(config_value, {"repo_notes", "pages"}, set(), "config")
    repo_notes = notes(config["repo_notes"], "repo_notes")
    count = len(repo_notes)

    raw_pages = config["pages"]
    if not isinstance(raw_pages, list):
        raise ValueError(f"pages: expected 1 to {MAX_PAGES} pages")
    pages = cast(list[object], raw_pages)
    if not 1 <= len(pages) <= MAX_PAGES:
        raise ValueError(f"pages: expected 1 to {MAX_PAGES} pages")

    parents: dict[str, str | None] = {}
    seen_notes: dict[str, str] = {}
    for index, raw_page in enumerate(pages):
        label = f"pages[{index}]"
        page = object_fields(raw_page, {"title", "purpose"}, {"parent", "page_notes"}, label)
        title = text(page["title"], label + ".title")
        text(page["purpose"], label + ".purpose")
        if title != title.strip() or title in parents:
            raise ValueError(f"{label}: duplicate title or surrounding whitespace")
        parent: str | None = None
        if "parent" in page:
            parent = text(page["parent"], label + ".parent")
        parents[title] = parent

        if "page_notes" not in page:
            raise ValueError(
                f"{label}.page_notes: expected {MIN_PAGE_NOTES} to {MAX_PAGE_NOTES} notes"
            )
        page_notes = notes(page["page_notes"], label + ".page_notes")
        if not MIN_PAGE_NOTES <= len(page_notes) <= MAX_PAGE_NOTES:
            raise ValueError(
                f"{label}.page_notes: expected {MIN_PAGE_NOTES} to {MAX_PAGE_NOTES} notes"
            )
        count += len(page_notes)
        first = page_notes[0]["content"]
        if not first.startswith("Primary sources:"):
            raise ValueError(f"{label}.page_notes[0]: expected Primary sources note")
        paths = source_paths(first)
        if not paths:
            raise ValueError(f"{label}.page_notes[0]: no repository source paths")
        for source in paths:
            source_path = Path(source)
            if (
                source_path.is_absolute()
                or ".." in source_path.parts
                or "<" in source
                or ">" in source
                or "*" in source
                or source.startswith(("http://", "https://"))
                or not (root / source_path).exists()
            ):
                raise ValueError(f"{label}.page_notes[0]: invalid source path {source!r}")
        for note_index, item in enumerate(page_notes):
            content = item["content"]
            note_label = f"{label}.page_notes[{note_index}]"
            for marker in FORBIDDEN_STALE_MARKERS:
                if marker in content:
                    raise ValueError(
                        f"{note_label}: stale generated source summary marker {marker!r}"
                    )
            if content in seen_notes:
                raise ValueError(f"{note_label}: duplicate note also used at {seen_notes[content]}")
            seen_notes[content] = f"{title}[{note_index}]"

    if count > MAX_NOTES:
        raise ValueError(f"notes: total exceeds {MAX_NOTES}")

    for title in parents:
        seen: set[str] = set()
        node: str | None = title
        while node is not None:
            if node not in parents:
                raise ValueError(f"{title}: unknown parent {node!r}")
            if node in seen:
                raise ValueError(f"{title}: parent cycle")
            seen.add(node)
            node = parents[node]

    roots = [title for title, parent in parents.items() if parent is None]
    if roots != ["Overview"]:
        raise ValueError(f"pages: expected the single root page 'Overview', got {roots!r}")
    return len(pages), count


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


def load_config(path: Path) -> object:
    loaded: object = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )
    return loaded


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", type=Path, default=ROOT / ".devin/wiki.json")
    args = parser.parse_args()
    try:
        config_path = args.path.resolve()
        pages, count = validate(load_config(config_path), root=config_path.parents[1])
    except (OSError, ValueError, RecursionError) as error:
        print(f"DeepWiki config: ERROR: {error}", file=sys.stderr)
        return 1
    print(f"DeepWiki config: OK ({pages}/{MAX_PAGES} pages, {count}/{MAX_NOTES} notes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
