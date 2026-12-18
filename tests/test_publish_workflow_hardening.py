import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _step_blocks(text: str, uses_fragment: str) -> list[str]:
    lines = text.splitlines()
    blocks: list[str] = []
    for index, line in enumerate(lines):
        if uses_fragment not in line:
            continue
        indent = len(line) - len(line.lstrip())
        uses_indent = indent + (2 if line.lstrip().startswith("- ") else 0)
        end = len(lines)
        for cursor in range(index + 1, len(lines)):
            stripped = lines[cursor].strip()
            indent = len(lines[cursor]) - len(lines[cursor].lstrip())
            if stripped.startswith("- ") and indent < uses_indent:
                end = cursor
                break
        blocks.append("\n".join(lines[index:end]))
    return blocks


def _inputs(block: str) -> dict[str, str]:
    lines = block.splitlines()
    try:
        with_index = next(i for i, line in enumerate(lines) if line.strip() == "with:")
    except StopIteration:
        return {}
    with_indent = len(lines[with_index]) - len(lines[with_index].lstrip())
    result: dict[str, str] = {}
    for line in lines[with_index + 1 :]:
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if stripped and indent <= with_indent:
            break
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"([A-Za-z0-9_-]+):\s*(.*)", stripped)
        if match:
            result[match.group(1)] = match.group(2)
    return result


def _publishers() -> list[tuple[str, str]]:
    workflows = sorted((ROOT / ".github/workflows").glob("publish*.yml"))
    assert workflows
    return [(workflow.name, workflow.read_text(encoding="utf-8")) for workflow in workflows]


def test_trivy_publish_scans_reuse_cached_binary_and_prewarmed_dbs() -> None:
    for name, text in _publishers():
        setup_blocks = _step_blocks(text, "uses: aquasecurity/setup-trivy@")
        assert setup_blocks, name
        assert any(_inputs(block).get("cache") == "true" for block in setup_blocks), name

        scan_blocks = _step_blocks(text, "uses: aquasecurity/trivy-action@")
        assert scan_blocks, name
        assert text.index("uses: aquasecurity/setup-trivy@") < text.index(
            "uses: aquasecurity/trivy-action@"
        ), name
        warm_start = text.index("- name: Warm Trivy DB caches")
        warm_end = text.find("\n      - parallel:", warm_start)
        if warm_end < 0:
            warm_end = text.find("\n      - name:", warm_start + 10)
        warm = text[warm_start : warm_end if warm_end >= 0 else len(text)]
        for block in scan_blocks:
            inputs = _inputs(block)
            assert inputs.get("cache") == "false", name
            assert inputs.get("skip-setup-trivy") == "true", name
            cache_dir = inputs.get("cache-dir", "")
            assert cache_dir, name
            assert cache_dir.startswith("${{ runner.temp }}/"), (name, cache_dir)
            dirname = cache_dir.rsplit("/", 1)[-1]
            assert re.search(r"for dir in [^;]*\b" + re.escape(dirname) + r"\b", warm), (
                name,
                cache_dir,
            )


def test_oci_attestations_skip_unresolvable_storage_records() -> None:
    for name, text in _publishers():
        blocks = _step_blocks(text, "uses: actions/attest@") + _step_blocks(
            text, "uses: actions/attest-build-provenance@"
        )
        assert blocks, name
        pushing = 0
        for block in blocks:
            inputs = _inputs(block)
            if inputs.get("push-to-registry") == "true":
                pushing += 1
                assert inputs.get("create-storage-record") == "false", name
        assert pushing > 0, name


def test_tools_image_busts_stale_apt_security_cache() -> None:
    for name, text in _publishers():
        blocks = _step_blocks(text, "uses: docker/build-push-action@")
        tools_blocks = [
            block for block in blocks if re.search(r"file:\s*docker/\S*tools\.Dockerfile", block)
        ]
        assert tools_blocks, name
        assert any(
            "SECURITY_UPDATE_CACHE_BUSTER=${{ github.run_id }}-${{ github.run_attempt }}" in block
            for block in tools_blocks
        ), name
        for block in tools_blocks:
            match = re.search(r"file:\s*(docker/\S*tools\.Dockerfile)", block)
            assert match is not None, name
            dockerfile = (ROOT / match.group(1)).read_text(encoding="utf-8")
            assert "ARG SECURITY_UPDATE_CACHE_BUSTER=local" in dockerfile, name
            assert 'RUN : "${SECURITY_UPDATE_CACHE_BUSTER}"' in dockerfile, name
