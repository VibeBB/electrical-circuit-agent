from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_cache_sweep_delete_count_survives_iteration() -> None:
    workflow = (ROOT / ".github/workflows/cache-sweep.yml").read_text(encoding="utf-8")
    assert "cache_list=$(mktemp)" in workflow
    assert '> "$cache_list"' in workflow
    assert 'done < "$cache_list"' in workflow
    assert (
        "--jq '.actions_caches[] | [.id, .key, .created_at] | @tsv' |" not in workflow
    )
