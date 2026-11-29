from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _blocks(text: str, needle: str) -> list[str]:
    blocks: list[str] = []
    start = 0
    while True:
        try:
            index = text.index(needle, start)
        except ValueError:
            return blocks
        blocks.append(text[index : index + 1800])
        start = index + len(needle)


def test_trivy_publish_scans_do_not_restore_over_prewarmed_dbs() -> None:
    publishers = sorted((ROOT / ".github/workflows").glob("publish*.yml"))
    assert publishers
    for workflow in publishers:
        text = workflow.read_text(encoding="utf-8")
        blocks = _blocks(text, "uses: aquasecurity/trivy-action@")
        assert blocks
        for block in blocks:
            assert "cache: false" in block, workflow.name


def test_oci_attestations_skip_unresolvable_storage_records() -> None:
    publishers = sorted((ROOT / ".github/workflows").glob("publish*.yml"))
    assert publishers
    for workflow in publishers:
        text = workflow.read_text(encoding="utf-8")
        blocks = _blocks(text, "uses: actions/attest@") + _blocks(
            text, "uses: actions/attest-build-provenance@"
        )
        assert blocks
        for block in blocks:
            if "push-to-registry: true" in block:
                assert "create-storage-record: false" in block, workflow.name
