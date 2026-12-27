# Operations

## AgentCanvas MCP workspace binding

Every MCP tool call requires the absolute path of a workspace registered in
`$HOME/.openhands/workspaces.json` by default. Custom deployments can set
`OH_PERSISTENCE_DIR` in the broker process through operator-controlled
configuration; the bundled MCP configuration does not expand it from
conversation secrets. The registry includes registered projects within the
state's `agent-canvas/workspaces` directory.
The launcher rejects missing, unregistered,
parent and symlink paths. The Docker worker binds only that workspace.
This binding is not authenticated per conversation: the model can name any
registered workspace. Do not register workspaces that this agent must not access.

Direct Konnect tools are listed from an unmounted discovery worker. The first
valid tool call fixes the workspace for that stdio session, and one Docker
worker retains loaded toolsets until the session closes. Every call must still
send the workspace; switching workspaces returns `WorkspaceError` and requires
a new session. Start the board with `circuit_api_server_start` in the same
workspace. The Circuit API lifecycle and Konnect workers share only a private,
workspace-specific KiCad socket directory, not the host-wide socket. The API
server stays alive until `circuit_api_server_stop` or the Circuit session ends.
Status does not reserve the API lifecycle. One Circuit session at a time can
start KiCad; it retains ownership until stop or disconnect. Other sessions
can use Konnect, but cannot replace or stop the owner's server.
Terminal commands keep their existing socket configuration.

## 2026-12-26 bundled Node dependency re-evaluation

The server build now replaces the SDK's default code-server 4.149.0 pin with
code-server 4.151.0 and sha256-verified Linux archives. The verified 4.151.0
payload carries ws 8.23.1/8.23.0, tar 7.5.24, undici 7.30.5, and Node 24.22.3,
clearing the former ws deferral and the tar advisory fixed in the 7.x line.
The server repackage layer also patches every npm-vendored tar copy to 7.5.24
and http-cache-semantics to 4.3.0 from sha256-verified registry tarballs.

tar 7.5.24 is the latest compatible 7.x release. tar 8 is not an in-place
replacement for npm because it removes the callback and Node-stream APIs that
npm and pacote still use. The remaining v8-only tar advisories therefore stay
waived until **2027-01-23** and require an upstream npm/nodejs-wheel migration.
The SDK lock re-resolution now includes docutils; the cloned lock reaches
docutils 0.23.x before the server image build.

code-server 4.150.0 was only the Code 1.150.0 runtime refresh. code-server
4.151.0 additionally treats malformed session cookies as invalid, rejects
argon2 parameter mismatches for plain-text password login, and derives the
cookie `Secure` flag from forwarding headers. Those behavior changes are
adopted automatically; this publish path does not operate a reverse-proxy
login configuration that needs a repo-local migration.

Re-scan on an SDK/code-server/npm/nodejs-wheel release or by the expiration
date, whichever comes first, and remove the remaining entries once a
compatible bundle clears the findings.

## 2026-12-06 tooling update

- KiCad nightly advances from `54914b100d` to `27bc615206`.
  Adopt ERC traversal, deterministic connectivity, DRC rule lifetime,
  solder-mask and zone refill fixes through the existing CLI and exports.
  Interactive router, plotting, GUI and third-party board-import changes
  do not require plugin options. The symbols (`e4491249c`) and footprints
  (`eccfd9e53`) update parts without changing the library search path.
- CERN KiCad libraries advance from `0cc9c655` to `b216eac5`. The six
  intervening regenerations change library definitions and conversion logs;
  adopt them as data through the existing pinned submodule.
- [FreeRouting 2.6.0](https://github.com/freerouting/freerouting/releases/tag/v2.6.0):
  adopt DSN/SES round-trip, clearance, copper plane, net-tie and headless
  engine fixes through the existing Konnect integration. Do not enable
  optional fanout or change the routing defaults or Konnect's CLI arguments.

- [Ubuntu 26.04](https://hub.docker.com/_/ubuntu): refresh the Resolute
  LTS image from the October 24 base to the November 23 base. Keep the
  supported LTS release and its package baseline; the official 27.04 tag
  is the `devel` image, not a stable release.

- [uv 0.13.11](https://github.com/astral-sh/uv/releases/tag/0.13.11),
  [0.13.12](https://github.com/astral-sh/uv/releases/tag/0.13.12), and
  [0.13.13](https://github.com/astral-sh/uv/releases/tag/0.13.13): adopt
  credential selection/redaction, archive extraction, and resolver fixes
  through the existing required version. Keep preview indexes and lockfile
  features disabled; no package-index migration or Pyodide build is needed.
  The managed Python refresh does not change the selected Python minor.
- [Harden-Runner v2.24.0](https://github.com/step-security/harden-runner/releases/tag/v2.24.0):
  adopt the network attribution, DNS, and cache-mode fixes without changing
  network policy or enabling the enterprise Secure Registry.
- [setup-uv v10.4.1](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.1)
  and [v10.4.2](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.2):
  adopt the checksum refresh and version-manifest mirror fix. Keep the current
  mirror policy and resolve the version from the project pin where configured.

- [Trivy 0.77.0](https://github.com/aquasecurity/trivy/compare/v0.76.2...v0.77.0):
  adopt containerd image export, Node lockfile parsing, and secret detection
  fixes through the binary update. Keep existing scanners, severities, and
  exception handling; the new crypto scanner is not enabled.
- [OpenHands SDK and tools 1.67.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.67.0):
  adopt the pause and condensation fixes for SDK conversations, URL-safe
  Fernet derivation, and fail-closed settings reads in server builds. Existing
  encrypted tokens retain the same key bytes. Keep the configured models and
  gateway metadata behavior; this update does not deploy the remote server.

## SBOM attestations

`publish-circuit-images.yml` generates and attests a package-level SPDX-2.3
SBOM for both images and uploads each full Syft SBOM as a 90-day workflow-run
artifact. It stores the returned URL as
`sbom_attestation`, which `locked-image-check.yml` verifies when present;
an absent URL warns and continues. SBOM steps for the tools image are skipped
when `skip_tools` is active.
The attested SBOM omits file entries and relationships involving files to
stay below the 16 MiB limit.
## 2026-10-12 dependency sweep (sdk 1.54.0, uv 0.13.0)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.53.0 -> 1.54.0 | See `docs/research/sdk-v1.54.0-feature-evaluation.md`. |
| uv | 0.12.23 -> 0.13.0 | Breaking-change review in the same document; `[tool.uv] required-version` and Dockerfile ARG updated. |
| python-version (all surfaces) | deferred | 3.15 blocked solely by `openhands-sdk->litellm->fastuuid 0.14.0` (sdist-only, bundled PyO3 fails to build on 3.15; pydantic-core 2.50.1 already ships cp315 wheels). Wildcard deferral `python-version/*`, review_by 2027-01-08. |
| KiCad nightly / FreeRouting / CERN submodule | unchanged | Checker-verified pins still match upstream (PPA index, release feed, submodule HEAD). |


## Launcher-side verification

`CIRCUIT_VERIFY_ATTESTATION` accepts `auto` (the default), `require`, or
`off`. Before pulling a lock-provided image, and on every `prewarm`, the
launcher uses `gh attestation verify` with the lock entry and publisher
workflow. `auto` prints one note and skips for an image override, missing
attestation, missing `gh`, or failed `gh auth status`; once verification
starts, failure or timeout prevents the pull. `require` makes skip conditions
errors, while `off` never verifies. Ordinary invocations do not re-verify a
locally present image, and `--warn` doctor paths never verify.

## Development environment

```bash
uv sync
uv run python scripts/verify_all.py --stage docs
uv run python scripts/verify_all.py --stage fast
python3 -m circuit.doctor
```

`verify_all.py --list` dumps each stage's commands as JSON; `--group`
(`lint`, `unit`, `docker`), `--match <substr>`, and `--shard K/N` select a
subset of a stage for a faster local check — CI uses the same flags for its
matrix legs, so a local partial run reproduces a failing check exactly. Run
the full `fast` stage before submitting.

Local `circuit-tools` builds can reuse the CI-warmed registry buildcache; it
is a public `buildcache` tag, so no GHCR login is needed:

```bash
docker buildx build --load \
  -f docker/circuit-tools.Dockerfile -t circuit-tools:local \
  --build-arg "CERN_COMMIT=$(git -C libraries/cern-kicad-libs rev-parse HEAD)" \
  --cache-from type=registry,ref=ghcr.io/vibebb/circuit-tools:buildcache \
  .
```

`pdfplumber==0.11.10` supplies the datasheet lane's word geometry, table
extraction, and vector-object counts. Poppler remains an independent text lane
for deterministic comparison. `pillow==12.3.0` is pinned for checking that
mechanically supporting words have visible ink in the fresh page render;
transitively available Pillow was made explicit because visibility is part of
the PartSpec acceptance boundary. Tesseract remains available for extraction,
but OCR-only text cannot mechanically satisfy PartSpec checks.

PartSpec verification re-derives cited pages from PDF bytes for every check.
Stored extraction JSON is limited to artifact-integrity and vision-evidence
checks; mechanical readings require matching Poppler and pdfplumber support in
a tight bbox or bound table cell and visible pixels in the re-derived PNG.
Dimension and pin-table values bind to individual cells, orderable rows bind
exact MPN/package-designator/pin-count triples, and package drawing pages bind
to a drawing ID and optional revision. Project-library verification is
recomputed from recorded inputs by the project gate; a stored passing verdict
is not authoritative. See [ADR-0025](adr/ADR-0025-part-library-evidence-authority.md).

Datasheet acquisition failures use a hash-bound HumanRequest. A provided
datasheet must be attached to the same user message as the response and is
checked for target MPN, requested revision, and required sections in both
Poppler and pdfplumber lanes before it can proceed. Confidential datasheets,
extractions, review crops, and review packets belong under
`<project>/.confidential/`; the generated `.gitignore` and tool guard are
policy safeguards, not a security boundary. Verification rejects a
confidential datasheet or extraction path outside that store. See
[ADR-0033](adr/ADR-0033-human-requests-and-confidential-datasheets.md).

Project-owned library parts are orchestrated by the `circuit-library` agent
using the ordered `circuit-library-authoring` skill. The flow searches official
manufacturer sources and reusable candidates, authors independent PartSpecs
through lanes A and B, verifies generated symbol/footprint/model artifacts
against source evidence and the export oracle, and waits for approval bound to
the current hashes. Unavailable or mismatched datasheets, required substitute
or alternative evidence, `model_terminals_unseparable`, and unresolved lane
disagreement stop the flow for a HumanRequest; neither that response nor review
approval can override deterministic contradictions.

Pinout geometry is freshly derived for the four supported leaded and no-lead
quad/dual families, then compared with footprint pad order and symbol names.
Package pin-1 corners always use top-view coordinates; per-pin view metadata
is recorded without changing pin interpretation. Review packets show a
pinout-view question and name-at-position comparison; see
[ADR-0027](adr/ADR-0027-pinout-orientation-oracles.md).

Datasheet visual reads must use `circuit_vision_read` crops tied to the source
PDF hash, page, bbox, and rasterizer. Record an answer and a multi-sentence
impression for every image, including the control image; failed submissions
write no answers. The fixed table prompt returns normalized rows of cell
strings, which PartSpec checks compare with the cited pin and orderable cells.
Pinout labels are also checked against freshly derived geometry when available.
Set-of-Mark reads use `kind: "som_tokens"` to number words extracted by both
mechanical lanes; answers reference those token IDs, which are resolved to the
bound lane text. The ID-to-text map is stored in a hash-bound
`.vision-token-map/` sidecar outside the batch and authoring lanes. Ambiguous
glyphs are rendered at 1200 dpi in both rasterizer lanes and compared with
same-size glyphs from the PDF's embedded font using 32×48 zero-mean
normalized cross-correlation. A best-match margin below 0.03 is ambiguous.
Glyph findings are kept in the same private sidecar so they do not disclose
extracted characters to the vision reader. If the embedded font or a required
template is unavailable, the check fails closed rather than substituting a
system font. Impressions must contain at least 240 characters and two
sentences.
Control identity, token text, and glyph findings are stored in exclusive,
hash-bound `.vision-control/` and `.vision-token-map/` sidecars outside
batches and authoring lanes, so later processes can re-derive reads. Agent
pre-tool guards deny references to those sidecars as context isolation, not as
a security boundary; see
[ADR-0028](adr/ADR-0028-tool-managed-vision-and-blind-authoring.md).
Image reads and author commits are recorded by their post-tool hooks when
observation logging is enabled. Configure
`vibebb-part-author-a` and `vibebb-part-author-b` independently for model
diversity; provisioning clones the active model profile, so identical models
are reported as such rather than treated as independent. The lanes use
Poppler and pdfium respectively, seal their PartSpecs with overall
impressions, and are compared only after both commits. Library verification
requires a valid authoring comparison; review packets bind sealed hashes and
show per-image and author impressions as human context, not as scores. See
[ADR-0028](adr/ADR-0028-tool-managed-vision-and-blind-authoring.md).

Land-pattern and library-verification MCP calls accept an optional
`rule_profile`, resolved from `<library_dir>/rules/<profile_id>.json`; for
land-pattern calls without an explicit library directory, the default is
`<part-spec directory>/library`. The Python API accepts an already-resolved
`EffectiveRules`. Built-in profiles are `builtin:ipc7351b` and
`builtin:kicad-generator`. User profiles form a parent-hash-bound chain and
must keep evidence paths project-relative. Organization and product profiles
need both a non-empty rationale and hash-verified evidence. Change a profile
by writing a new profile file with the parent's current SHA-256 rather than
editing an existing parent in place.

A tuned footprint uses a sibling
`<footprint>.kicad_mod.lineage.json` file. Bind the current footprint and base
hashes, name each changed pad field, give a reason, and include project-relative
evidence references with SHA-256 values. The verifier recomputes the changes
and keeps pinout, pin-1, lead-containment, clearance, courtyard, and silk
checks active. Review packets show lineage evidence and intentional deviations;
editing the lineage or effective rule chain invalidates the packet.

Library verification can run the pinned KLC checker as a GPL subprocess and
the KiCad test-board oracles. KLC findings are read from JUnit XML only;
functional groups are errors and naming/metadata findings are warnings.
Unavailable tools or unusable reports fail closed. Test-board DRC filters only
the expected `unconnected_items` finding; assembly and geometry oracles remain
authoritative. Footprint and symbol vision comparison results are advisory,
but mismatches require a blind human yes/no answer. Every packet-listed overlay
or comparison image must have a current hash-bound `vision_review` record with
a valid impression before approval. These review records are stored next to
their images at the `review_record_path` listed in `review.json`.
The image fetches KLC with a depth-one Git fetch of the pinned commit, verifies
the checked-out `HEAD` against that commit, and removes the checkout metadata.

## 3D model generation and inspection

`cadquery-ocp-novtk==8.0.1.0.0` supplies the Open Cascade STEP operations; no
additional system package is needed beyond `uv sync`. OCP imports are confined
to `src/circuit/occt.py`. The tools image installs this dependency through the
project's exported requirements and checks `import OCP` during its self-check.
The wheel bundles OCCT `libTK*.so` shared libraries; its OCP package metadata
and upstream OCCT LGPL-2.1-with-exception reference are recorded in
`THIRD_PARTY_NOTICES.md`.

Generated models use PartSpec nominal dimensions and emit separate body,
terminal, and exposed-pad solids with a deterministic STEP header and a
hash-bound generation manifest. Only `.step` and `.stp` are accepted, and
footprint model transforms must be identity. Supplied manufacturer/user STEP
files are imported through the existing provenance/license gate; the workflow
does not fetch models from manufacturers or aggregators.

Model verification checks units, solid closure and validity, positive volume,
round-trip geometry, body dimensions, terminal-to-pad bijection, courtyard,
and pin-1 marker evidence. Terminal geometry is measured in the `z=[0, 0.02]`
mm slab; terminal bboxes must fit their pads within `0.025 mm`, and row pitch
must match the PartSpec within `0.01 mm`. The KiCad export oracle independently
checks placement at 0 and 90 degrees by matching exported terminal regions to
the referenced STEP terminal regions, with relative volume tolerance `1e-4`
and center tolerance `0.02 mm`. It does not assume copper-pad centers equal
physical terminal centers because land pads can extend beyond the terminals.
Generated and imported models are also cross-checked for body extents,
terminal centers, and pin-1 quadrant.

The 3D vision comparison reuses the tool-managed vision batch and answer path.
It binds the PartSpec, footprint, STEP, and render hashes, and compares the
datasheet drawing with a same-scale KiCad render plus mirrored control.
Every image requires an answer and valid impression. Missing, stale, or
failed-control evidence is an error; a mismatch is advisory but requires a
human question and cannot override deterministic findings. See
[ADR-0031](adr/ADR-0031-step-model-generation-and-inspection.md).

Every project-library part also requires a human review bound to the current
PDF, PartSpec, symbol, footprint, 3D-model hashes, and verification settings.
Build a packet with `circuit_library_review_packet` or
`python -m circuit library-review packet`; open `01-blind.html` first and
answer its questions from the supplied evidence before consulting
`02-review.html`. Submit a user event beginning with
`CIRCUIT-LIBRARY-REVIEW <packet_id>` and the decision grammar shown in the
packet. `circuit_library_review_status` or
`python -m circuit library-review status` recomputes the current packet ID and
reports whether a valid user-event approval applies. Any relevant byte change
invalidates approval. `circuit_library_review_apply` applies corrections from
a validated reject only when the old values still match; corrections are
validated and recorded for regression checks.

The user-event hook stores a hash-bound pointer, and the write-protection hook
blocks normal agent writes to the event store. This is a policy barrier, not a
cryptographic identity mechanism: arbitrary code execution under the same
account can forge event files. Deterministic verification failures cannot be
overridden by human approval. Three-dimensional visual review is not included.
Human review remains mandatory unless the metrics-backed relaxation gate
described in [ADR-0032](adr/ADR-0032-library-release-evidence.md) explicitly
supports it. Configure `--review-scope relaxed` or the corresponding MCP
`review_scope` only after `circuit_library_metrics` has written a fresh,
hash-bound `library/library-metrics.json`; otherwise the review gate returns
`review_relaxation_not_supported_by_metrics`. The current default scope is
`full`.

## Golden corpus, mutation gate, and escape metrics

The sealed golden corpus lives at `library/corpus/corpus.json`; a project-local
`<project>/library/corpus/corpus.json` takes precedence when present. Truth
files and approvals are separately hash-bound. New entries start unconfirmed,
and corpus truth is not available to authoring lanes. Score with
`circuit_corpus_score`; a missing PDF or unconfirmed truth is not a pass.
For isolated scoring, run `scripts/score_corpus_isolated.py` with an entry ID,
the candidate library root, and relative PartSpec, footprint, symbol, and STEP
paths. It uses the digest-locked `circuit-tools` image by default (or a
preloaded `circuit-tools:ci` image supplied with `--image`), refuses to run
inside an authoring lane, and fails if Docker or the image is unavailable.
The container has no network, a read-only root filesystem, and read-only
corpus, source, and candidate mounts; only its `/tmp` tmpfs and the output
directory are writable. The JSON report binds the score to the image digest,
manifest SHA-256, and every truth-file SHA-256.

Seeded critical mutations exercise symbols, footprints, PartSpecs, and STEP
models against the deterministic verification stack. A critical mutation is
detected only when at least two independent counting oracle families report
it: evidence, pin bijection, orientation, land geometry, export, model geometry,
or rule profile. Vision and integrity families are reported but do not count.
The `counting_family_count` field reports only those counting families.
Integrity findings identify hash, seal, manifest, approval, lineage, and stale
record problems; they do not show that consistently bound content agrees with
its evidence. A `single_oracle` or undetected critical mutation fails the
mutation gate; neither review approval nor metrics may waive that result.
Metamorphic checks cover PDF DPI, rotation, bottom-view mirroring, and export
invariants. The
PartSpec unit-conversion relation is explicitly skipped because PartSpec has no
unit field to transform. Pin validation compares Class A (cell-bound PartSpec)
with Class B (an independent machine-readable pin source such as IBIS or BSDL);
the two sources are not interchangeable or merged.

`circuit_library_metrics` computes the accepted human-confirmed sample size,
critical correction escapes, the exact one-sided 95% Clopper–Pearson upper
bound, family detection rates, and per-operator mutation outcomes.
`circuit_mutation_report` reads and validates the latest seeded mutation
report. The metrics snapshot binds the corpus manifest and mutation report
SHA-256 values and is recomputed against current inputs at the review gate.
Human review may be relaxed only when at least 299 accepted parts have an
upper bound below 0.01, the bound report has no critical `single_oracle`
mutation, and the metrics snapshot remains bound to the current corpus and
mutation report. Until all conditions hold, the review gate fails closed with
`review_relaxation_not_supported_by_metrics`.

See [ADR-0032](adr/ADR-0032-library-release-evidence.md) for the evidence and
release policy.

## Command line

`python -m circuit` is the unified dispatcher matching the sibling repos'
`python -m wire` / `python -m mech` convention; every subcommand prints a JSON
verdict to stdout and the verdict is fail-closed:

```text
python -m circuit doctor [--warn]
python -m circuit intake --brief BRIEF --intake INTAKE
python -m circuit sch-lint SCHEMATIC [--output PATH]
python -m circuit connectivity --brief BRIEF --out PATH [--netlist NETLIST]
python -m circuit board-geometry --pcb PCB --out PATH [--part-spec REF=SPEC ...] \
  [--step BOARD_STEP] [--idf]
python -m circuit assembly --pcb PCB --out PATH
python -m circuit sim-request --brief BRIEF [--out-dir DIR]
python -m circuit sim-check --brief BRIEF
python -m circuit handling --brief BRIEF [--out PATH]
python -m circuit fabrication --brief BRIEF --pcb PCB [--out PATH]
python -m circuit dft --brief BRIEF [--out PATH]
python -m circuit enclosure --brief BRIEF --geometry BOARD_GEOMETRY [--out PATH]
python -m circuit alternates --brief BRIEF [--out PATH]
python -m circuit derating --brief BRIEF [--out PATH]
python -m circuit author --brief BRIEF --workdir DIR [--intake INTAKE]
python -m circuit library-review packet --part-spec SPEC --symbol-lib LIB \
  --symbol-name SYMBOL --footprint FOOTPRINT --library-dir LIBRARY
python -m circuit library-review status --part-spec SPEC --symbol-lib LIB \
  --symbol-name SYMBOL --footprint FOOTPRINT --library-dir LIBRARY
```

`author` execs `scripts/e2e_authoring.py` and reports a JSON verdict; the e2e
script itself also fails closed — a bad brief, an intake block, or any step
error writes `{"verdict": "fail", "stage", "detail"}` to
`e2e-authoring.json` and stdout instead of a traceback. On success the run
also writes `workdir/provenance.json` (schema_version 1, license, generator
version, brief/intake SHA-256, tool versions) — the same provenance record
shape the sibling repos emit. `circuit_launcher.py` forwards `author`,
`intake`, and `sch-lint` to the dispatcher inside the tools image; other
first arguments still exec `python3 -m circuit.<arg>`.

## Docker image

```bash
docker build -f docker/circuit-tools.Dockerfile -t circuit-tools:dev .
docker image inspect circuit-tools:dev --format '{{.Size}}'
docker run --rm \
  --user circuit \
  -v "$PWD/fixtures/smoke-board:/work:ro" \
  circuit-tools:dev \
  python3 /opt/circuit/bin/smoke_kicad11_konnect.py
```

The image contains the KiCad nightly PPA, the Konnect release, the IBM Semeru
Open JRE (Eclipse OpenJ9), the FreeRouting JAR, and the CERN submodule. The
JRE is extracted to `/opt/jre` and resolved via `JAVA_HOME`/`PATH`; the JAR is
placed at `/opt/freerouting/freerouting.jar`, which Konnect v0.12.1 discovers
via its built-in search roots (see ADR-0021). The CERN commit is recorded in
`/opt/circuit/libraries/cern-kicad-libs.commit` and the OCI label
`circuit.cern.commit`. Because the SDK v1.50.1 server image build requires
root-privileged apt/useradd on the base image, the tools image's default user is
root. For standalone runs specify `--user circuit`; in the server image use the
`openhands` user created by the SDK. Docker itself does not guarantee
determinism, so published digests are locked.

## CI/CD and releases

| Workflow | Role |
|---|---|
| `ci.yml` | fast verification plus tools image/smoke/standard verification depending on change scope |
| `publish-circuit-images.yml` | GHCR tools/server candidates and digest-pair provenance |
| `locked-image-check.yml` | Digest-pinned image and launcher smoke verification on main push and weekly |
| `main-ci-failure-issue.yml` | Filing CI/image failure Issues on main and closing them on green |
| `check-dependency-updates.yml` | Weekly PPA/PyPI/GitHub/CERN/action update report |
| `workflow-lint.yml` | actionlint workflow validation and zizmor static analysis, uploaded to code scanning |

The only required secret is `GITHUB_TOKEN`. Require `fast`, `fast (3.13)`,
`docker-smoke`, `plugin-load`, and `zizmor` in branch protection.

A human maintainer creates an unsigned `vX.Y.Z` tag on main after the
version PR merges. The tag must match the version files. Release reruns
refuse to change an existing GitHub Release, including a draft.

Set up the `production` environment with at least one required reviewer,
administrator bypass disabled, and exactly one deployment policy: tag
`v*` (no branch policies). Wait for the main publisher to pass the image
gates and attest the pair before creating the tag.

The publisher builds the tools image and the server from that exact tools
digest. After their gates pass, the publisher attests the pairing against
the final server digest. A run with `skip_tools` never attests a release
candidate. The protected `production` job revalidates both digests and
publishes `circuit-image-pair.json` with its signed bundle in the GitHub Release.
Registry tag updates are separate operations, so only the verified Release
manifest—not an individual registry tag—establishes a matched pair.

The server strip Dockerfile is included in dependency scanning but has no
external `BASE_IMAGE` version pin. The publisher supplies the just-built
server digest for a registry build (or its local tag in a dry run).

For a versioned install, resolve the Release metadata and use the two
returned digest references. From a trusted checkout of the version tag
(with GitHub CLI installed), run:

```bash
PYTHONPATH=plugins/circuit/scripts python3 - <<'PY'
import subprocess
from pathlib import Path

from circuit_release_image import resolve

pair = resolve(Path("plugins/circuit/.plugin/plugin.json"))
head = subprocess.check_output(["git", "rev-parse", "HEAD"], encoding="utf-8").strip()
if pair.commit != head:
    raise SystemExit("release metadata does not match this checkout")
print(pair.tools)
print(pair.server)
PY
```

Use this same read-only command if post-publication verification fails;
never modify an existing Release to retry. Installed launchers verify the
signed manifest before obtaining the tools image. Without release assets,
default-branch and legacy installs can use the checked-in lock when the
version tag has no verifier or GitHub reports no public Release yet.
Exact tag checkouts can use the checked-in lock while publication is pending;
once published, their signed source commit must match local HEAD.

Run the plugin launcher's `prewarm` command with Docker, network access, and
a GitHub CLI that provides `gh attestation trusted-root`. It verifies the Release
assets and pulls the immutable digest. Later commands can verify the cached
signed assets with the cached GitHub trust roots and use the local image offline.
Keep `gh` installed. To fetch and verify fresh metadata, remove the version's
archive under `~/.cache/vibebb/verified-releases/VibeBB/electrical-circuit-agent/` and run `prewarm` online. A bad cache fails closed.

Once a public Release exists for a tag carrying the verifier, both assets
are required. Partial assets, signature failures, and other lookup or
verification errors still stop resolution. Repository checkouts retain
their development locks.

The image publish workflow supports a `dry_run` dispatch: it builds and
checks local images without registry writes, attestations or SARIF uploads.

The scheduled dependency check writes Markdown and JSON reports under the
runner's temporary directory, adds the run URL to the Markdown and step
summary, and exposes the JSON `outdated_count` as the workflow's `outdated`
output and `unknown_count`. Fetch failures remain unknown rather than
outdated, and the report Issue stays open until both counts are zero.
The report can be checked locally as follows. `--dry-run` prints it to stdout
without changing GitHub Issues.

```bash
uv run python scripts/check_dependency_updates.py --dry-run
```

`verify_all.py --stage standard` requires `CIRCUIT_TOOLS_IMAGE` only for the
`docker` command group and runs Docker integration in addition to the fast
checks. Within a stage, barrier-marked commands (currently `uv sync --locked`)
run alone and consecutive non-barrier commands run in parallel up to `--jobs`
workers; `--jobs 1` restores the previous sequential order and `--list` dumps
the command table with barrier flags and group tags. `--group` selects the
`lint`, `unit`, or `docker` command set, `--match` narrows by substring, and
`--shard K/N` partitions the selection — CI runs the standard stage as
`standard-lint`, `standard-unit`, `standard-smoke`, and a four-way
`standard-docker` shard matrix under the `docker-smoke` aggregator, and the
real-part mutation matrix as three `--shard-index`/`--num-shards` legs under
the `real-part-mutation` aggregator.

For direct PyPI dependencies, the resolved version in `uv.lock` is reported as
the current value rather than the specifier in `pyproject.toml`. For specifiers
with an upper bound, the latest release within the range is compared and the
latest release outside the range is noted. Transitive drift is reported from
`uv lock --upgrade --dry-run` (`Update`/`Add`/`Remove` lines for packages that
are not direct dependencies). Candidates deferred due to constraints such as
the SDK are recorded with a reason and a re-check deadline
in `scripts/dependency_update_deferrals.json`, and until the deadline they are
counted as `保留（記録済み）` (deferred, recorded) rather than as updates.
Candidates past their deadline return to the update candidates as
`保留期限切れ` (deferral expired). Malformed JSON is fail-closed and reported as
FAIL. The script keeps the repo-specific targets in a constants block at the
top, and the shared check functions mirror the sibling repositories' checker
so fixes port 1:1.

The check also covers the `[tool.uv] required-version` pin (compared to the
latest `uv` release on PyPI), Python minor pins (`requires-python`, any
`PYTHON_VERSION` ARG or `uv python install` lines in the Dockerfile, and
`python-version:` entries in workflows — all compared to the latest stable
CPython minor from `git ls-remote --tags`), and the Dockerfile `FROM` images:
`ubuntu` tags from the Docker Hub tags API and the `ghcr.io/astral-sh/uv`
image tag against the latest `uv` release. `@sha256:` digest suffixes on
`FROM` references are ignored for tag comparison.

Workflow `git clone --branch <ref>` pins are also tracked against the
upstream repo's highest semver tag — the pinned `CISOfy/lynis` checkout in
`container-audit.yml` is the current example, so a new Lynis release shows
up as an update candidate. The clone additionally verifies the checkout
matches the recorded commit for the tag (3.1.7 resolves to
`2e99f92265760b73fd6b139868eb8d4116624030`), so a re-pointed tag fails the
step instead of silently auditing different code. Refs resolved from shell
variables (e.g. the `"v${SDK_VERSION}"` SDK checkout) are not literal pins
and are skipped.

Subpath `uses:` entries (`owner/repo/sub/path@sha`, e.g.
`github/codeql-action/upload-sarif`) are tracked against the `owner/repo`
remote while keeping the full path in the report. Direct-download pins
inside workflows are checked the same way: the actionlint tarball and
zizmor wheel fetched by `workflow-lint.yml` (against the latest upstream
release/PyPI version), and the Trivy binary `version:` inputs on
`trivy-action`/`setup-trivy` steps — an aquasecurity step without an
explicit `version:` is reported as implicit rather than silently
untracked. The checker also fetches the pinned SDK's agent-server
`build.py` and reports when the `cache_tags` expression that
`publish-circuit-images.yml` patches is no longer present, so upstream
layout drift shows up as an update candidate instead of a silent cold
build.

## Updating pins

1. Check the KiCad versions in the resolute Packages index of the PPA; the
   core, symbols, and footprints packages are fetched from the current PPA
   pool when available, falling back to the persistent Launchpad librarian
   URL, and pinned by SHA-256, so refresh the librarian URLs and hashes
   together.
2. Update the `KICAD_NIGHTLY_VERSION`, footprints, and symbols pins together
   with `THIRD_PARTY_NOTICES.md` and ADR-0002 in the same change.
3. Verify the Konnect release asset, commit, SHA-256, and LICENSE against
   primary sources.
4. For the Semeru JRE and FreeRouting, check the latest releases of
   `ibmruntimes/semeru<major>-binaries` and `freerouting/freerouting`, refresh
   the version and SHA-256 ARGs together with `THIRD_PARTY_NOTICES.md` in the
   same change, and re-verify the LICENSE asset for FreeRouting. A Semeru
   major-series migration (a new `semeru<N>-binaries` repository) is a manual
   decision and is not flagged by the weekly check.
5. Update the CERN submodule and record the commit and fetch date in
   `libraries/README.md` and `THIRD_PARTY_NOTICES.md`.
6. To change the `openhands-sdk` or `openhands-tools` PyPI pins, update
   `pyproject.toml`, `uv.lock`, and this document.
7. Run docs, fast, image build, and smoke, and record the results in the
   handoff.

### FreeRouting v2.4.1 + Semeru JRE 27.0.0.0 adoption record

- Checked on: 2026-09-23
- Update: new adoption (previously deferred in `docs/konnect-tools.md`)
- Primary sources:
  - [FreeRouting v2.4.1 release](https://github.com/freerouting/freerouting/releases/tag/v2.4.1)
  - [Semeru 27 binaries jdk-27.0.0.0 release](https://github.com/ibmruntimes/semeru27-binaries/releases/tag/jdk-27.0.0.0)
- Reason for adoption: Konnect v0.12.1's Specctra/FreeRouting tool family
  (`check_freerouting`, `export_specctra_dsn`, `route_specctra_dsn`,
  `plan_specctra_ses_import`, `apply_specctra_ses`) requires a Java runtime
  and the FreeRouting JAR, both previously absent from the image. The
  deferral was lifted to enable the autorouting path.
- Verification: container PoC confirmed `check_freerouting` reports
  `engine_found`, `java_available`, and `native_mcp_available` against
  `/opt/freerouting/freerouting.jar` on Semeru OpenJ9 27.0.0.0.
- Known upstream limitation (ADR-0021): `export_specctra_dsn` fails on
  boards saved by KiCad 11 nightly because Konnect v0.12.1 parses footprint
  positions as `(at x y)` while KiCad 11 serializes `(transform (translate
  ...) (rotate ...) (scale ...))`. DSN export, SES routing, and SES import
  remain unusable until upstream parses `transform`; `check_freerouting`
  itself is green.

### Konnect v0.12.1 adoption record

- Checked on: 2026-09-20
- Update: v0.11.0 → v0.12.1
- Primary source: [v0.12.1 release notes](https://github.com/mixelpixx/Konnect/releases/tag/v0.12.1)
- Release notes summary:
  - v0.11.1 improved KiCad CLI discovery and MCP tool catalogue client compatibility.
  - v0.12.0 added board-targeted IPC, live-board verification, and stale-file fallback suppression.
  - v0.12.1 added connectivity/no-connect/junction preservation, fail-closed placement,
    real-connection verification in netlists, and native footprint flipping.
- Reason for adoption: safety of schematic-to-PCB authoring, identity of the
  target board, and fail-closed behavior based on observed results are useful
  for the current conversational design path.
- Note: the release notes do not claim explicit KiCad 11 support. KiCad 11
  nightly compatibility in this project continues to be verified by image
  smoke and direct `kicad-cli` checks.

### OpenHands SDK v1.49.3 adoption record

- Checked on: 2026-09-22
- Update: v1.49.2 → v1.49.3
- Primary source: [v1.49.3 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.49.3)
- Release notes summary:
  - `AgentContext.resolve_auto_skills()` was added and
    `RemoteWorkspace.load_skills_from_agent_server()` now accepts
    `base_context=` so remote skill sync preserves the caller's context,
    including `disabled_skills`.
  - Responses stream deltas now stamp the output `item_id`.
  - `deepseek-v4.1-flash` and `nemotron-3-nano-omni-30b-a3b-reasoning` were
    added to the verified-model list.
  - Agent-server side: the Docker host gateway is exposed, and MCP OAuth
    credentials can be passed inline on the agent.
- Reason for adoption: pin alignment to the latest patch; no public API
  surface used by this repository changed (no module added or removed in
  `openhands-sdk`/`openhands-tools`/`openhands-workspace`).
- Feature evaluation (checked against the plugin boundary):
  - `inspect_image_with_vision` (VisionInspectTool) inspects only images
    attached to the latest user message via a saved vision-capable LLM
    profile; it is adopted for user-attached images only, while workspace
    renders go through the MCP `ImageContent` / `file_editor view` path
    (ADR-0013).
  - `resolve_auto_skills`/`disabled_skills` and
    `load_skills_from_agent_server` serve remote-workspace skill sync;
    this repo loads plugin skills locally, so they are not adopted.
  - Agent Plugins `mcp.json` portable format (root `plugin.json` +
    `dev.openhands/` layout) would require restructuring the plugin; the
    Claude Code format remains supported, so migration is deferred.
  - `switch_llm` lets the agent switch LLM profiles mid-run; sub-agents
    keep `model: inherit`, so it is not adopted.
  - `PlanningFileEditorTool` restricts edits to `.agents_tmp/PLAN.md`;
    circuit-brief writes the real brief file, so it is not adopted.
  - The agent-server changes arrive via the next `circuit-server` image
    publish, which derives `sdk_version` from the installed pin and
    rebuilds on the SDK tag; `docker/image-digests.json` is updated by
    that bot flow, not by hand.
  - mcp 2.x remains deferred: v1.49.3 keeps the `fastmcp<4`
    (`fastmcp-slim: mcp<2.0`) constraint; see
    `scripts/dependency_update_deferrals.json`.

### OpenHands SDK v1.49.4 adoption record

- Checked on: 2026-09-23
- Update: v1.49.3 → v1.49.4
- Primary source: [v1.49.4 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.49.4)
- Release notes summary:
  - `openhands-sdk` now resolves this server's own `LookupSecret` URLs
    in-process (#5026), and deleting the active ACP profile resets
    `agent_settings` (#5205).
  - Dependency bumps: `agent-client-protocol` to `>=0.12.1,<0.13.0` and
    `joserfc` to `>=1.7.5`.
- Reason for adoption: pin alignment to the latest patch; no public API
  surface used by this repository changed (no module added or removed in
  `openhands-sdk`/`openhands-tools`/`openhands-workspace`).
- Feature evaluation (checked against the plugin boundary):
  - The `LookupSecret` in-process resolution and the ACP profile reset are
    agent-server side fixes; they arrive via the next `circuit-server` image
    publish, which derives `sdk_version` from the installed pin and rebuilds
    on the SDK tag; `docker/image-digests.json` is updated by that bot flow,
    not by hand.
  - mcp 2.x remains deferred: v1.49.4 keeps the `fastmcp<4`
    (`fastmcp-slim: mcp<2.0`) constraint; see
    `scripts/dependency_update_deferrals.json`.

### OpenHands SDK v1.49.5 adoption record

- Checked on: 2026-09-23
- Update: v1.49.4 → v1.49.5
- Primary source: [v1.49.5 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.49.5)
- Release delta:
  - `openhands/sdk/utils/masking.py` adds `PreserveDataUrls` /
    `SkipSecretMasking`; `message.py` `image_urls` and `openhands-tools`
    `browser_use` `screenshot_data` now keep image `data:` URLs intact
    under secret masking — beneficial for the render/vision path.
  - `mcp/tool.py` normalizes mcp 2.x snake_case ↔ camelCase wire keys
    (forward-compat only; `fastmcp<4` still caps `mcp<2.0`).
  - `model_features.py` adds the `gpt-6` family and `gpt-5.2-codex`;
    `telemetry.py` adds `UsageSnapshot`; extensions metadata utf-8 fix.
- Reason for adoption: pin alignment to the latest patch; the plugin
  boundary (AgentDefinition, skills, hooks, `.mcp.json`) is unchanged.
- Feature evaluation (checked against the plugin boundary):
  - MCP `ToolAnnotations` adopted: every `circuit_*` tool now declares
    `annotations.title` plus `readOnlyHint`/`destructiveHint`/
    `idempotentHint`/`openWorldHint` so MCP clients (including
    AgentCanvas) can gate calls on honest write semantics.
    `circuit_konnect_call` is the only `destructiveHint: true` tool
    (arbitrary Konnect ops mutate the live board).
  - MCP tool `outputSchema`/`structuredContent` not adopted: tools return
    a `CallToolResult` JSON text envelope; a typed output schema
    duplicates contracts already documented in the input schemas.
  - `prompt`/`agent` hook types not adopted: hooks stay stdlib `command`
    only (deterministic/fail-closed invariant).
  - plugin.json `$schema` not adopted: tolerated-but-unenforced by the
    SDK loader (`extra="allow"`).
  - mcp 2.x remains deferred: v1.49.5 keeps the `fastmcp<4`
    (`fastmcp-slim: mcp<2.0`) constraint; see
    `scripts/dependency_update_deferrals.json`.
- Named feature review (checked 2026-09-24 against `openhands-sdk` /
  `openhands-tools` 1.49.5 sources plus upstream `main` —
  `sdk/subagent/schema.py`, `sdk/subagent/registry.py`,
  `sdk/conversation/impl/local_conversation.py`,
  `sdk/conversation/secret_registry.py`, `sdk/security/`,
  `sdk/llm/llm_profile_store.py`, `tools/task/manager.py`, agent-server
  `conversation_service.py`/`conversation_router.py`):
  - `EnsembleSecurityAnalyzer` / `LLMSecurityAnalyzer` /
    `ToolShieldLLMSecurityAnalyzer` / `GraySwanAnalyzer` not adoptable at
    plugin boundary: `AgentDefinition` has no `security_analyzer` field;
    analyzers attach via `Conversation.state` or the agent-server
    `POST /conversations/{id}/security_analyzer` route — server-side only.
    Plugin-side substitute adopted: the `safety-rail` `pre_tool_use` hook.
  - `permission_mode: confirm_risky` **switched to `never_confirm`**:
    `task/manager.py` never calls `set_security_analyzer` on the child
    `LocalConversation`, so every sub-agent action was `UNKNOWN` and
    `ConfirmRisky(confirm_unknown=True)` auto-resumed — zero gating plus
    status churn. All circuit sub-agents now declare `never_confirm`;
    revisit if the SDK propagates the parent's analyzer.
  - `SecretRegistry` adoptable via contract docs: `${VAR}` /
    `${VAR:-default}` in `mcp_config` resolves through
    `secret_registry.get_secret_value` before env, and the launcher
    inherits the process env for the stdio MCP servers, so a
    canvas-registered `CIRCUIT_*` secret reaches `circuit_*` tool code
    end-to-end. Registry values also reach bash commands that name the
    key.
  - `StuckDetector` already effective: `stuck_detection=True` is the
    `LocalConversation` default, including task sub-agents; thresholds
    are Conversation init params (not plugin-settable), and
    `max_iteration_per_run` remains the repo-side bound.
  - Persistent memory (`AgentContext(load_memory=True)`) not adoptable
    per sub-agent (the factory builds `AgentContext` without it);
    top-level conversation only — seeded via `.openhands/memory/MEMORY.md`
    for hosts that enable Canvas "Settings > Agent Context".
  - Model routing adopted via profile convention: `Router` itself is
    server-side; authoring sub-agents declare `model: vibebb-author`,
    circuit-review `model: vibebb-review` (profiles resolved from
    `~/.openhands/profiles/` via `LLMProfileStore`; a missing profile
    hard-fails the `task` spawn). The session_start
    `ensure-llm-profiles` hook clones the conversation's
    `active_profile` into `vibebb-author.json`/`vibebb-review.json` when
    they are absent, so `task` delegation works out of the box and
    operators can re-point each lane afterwards; `model: inherit`
    remains the local fallback. `profile_store_dir` stays discouraged
    (splits provider-connections resolution).
  - `SwitchLLMTool` / agent profiles (`mcp_server_refs`, `secret_refs`) /
    critic not adoptable at plugin boundary — server-side scoping;
    circuit-review already plays the critic role at L2.
  - `condenser:` frontmatter not adopted: sub-agents get a summarizing
    condenser by default at factory time (`default_condenser`).

### OpenHands SDK v1.49.6 adoption record

- Checked on: 2026-09-25
- Update: v1.49.5 → v1.49.6
- Primary source: [v1.49.6 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.49.6)
- Release delta:
  - Meta-profile routing: `llm/meta_profile_store.py`,
    `tool/builtins/classify_and_switch_llm.py`, agent-server
    `meta_profiles_router.py`, example `59_route_task_to_model.py` — a
    `ClassifyAndSwitchLLMTool` builtin routes task classes to saved LLM
    profiles via `~/.openhands/meta-profiles/` (or
    `$OH_PERSISTENCE_DIR/meta-profiles`); a classifier miss fails loudly.
  - `verified_models.py`: adds `gpt-6-sol`, `gpt-6-luna`,
    `claude-opus-5-5`; drops `claude-opus-4-8`.
  - `hooks/executor.py`: a non-string `decision` in hook JSON is treated
    as no decision.
  - `llm.py`: friendly error on an invalid API key; refresh the key and
    retry once on a 401.
  - `mcp/oauth.py`, `mcp/utils.py`, agent-server `mcp_oauth_store.py` /
    `mcp_router.py`: OAuth token refresh fixes; agent-server Windows
    crash fix.
- Reason for adoption: pin alignment to the latest patch; the plugin
  boundary (AgentDefinition, skills, hooks, `.mcp.json`) is unchanged.
- Feature evaluation (checked against the plugin boundary):
  - Meta-profile routing not adoptable at plugin boundary: routing is a
    conversation-level builtin plus operator-side config; AgentDefinition
    frontmatter cannot pin a meta-profile per sub-agent. An operator may
    define a meta-profile whose classes resolve to the existing
    `vibebb-author` / `vibebb-review` profiles; no repo change.
  - New verified models: no action — `model:` resolves named profiles
    through `LLMProfileStore`, never raw model strings, so the
    `claude-opus-4-8` removal only surfaces as a Canvas warning on
    operator profiles that still point at it.
  - Non-string hook `decision` hardening: inherent — all circuit hooks
    emit `decision` as a string; malformed hook JSON now records no
    decision instead of crashing the decision parse, matching the
    fail-closed posture.
  - LLM 401 refresh-and-retry / friendly invalid-key error: inherent —
    runtime resilience, no repo change.
  - MCP OAuth refresh fixes: n/a — `circuit_*`/`konnect_*` servers are
    stdio subprocesses with no OAuth surface.
  - `permission_mode` stays `never_confirm`: the v1.49.5 finding stands
    (sub-agent conversations still get no security analyzer from
    `task/manager.py`).
  - mcp 2.x remains deferred: v1.49.6 keeps the `fastmcp<4`
    (`fastmcp-slim: mcp<2.0`) constraint; see
    `scripts/dependency_update_deferrals.json`.
- AgentCanvas 1.23.0 → 1.24.0 (verification host): the canvas now calls
  the agent-server runtime directly instead of `/api/cloud-proxy` (fixes
  405 on verification confirm and compact-context), keeps MCP OAuth
  credentials on saves, skips consent when tokens still work, and warns
  on unavailable models in saved LLM profiles. Runtime-surface only —
  no repo change.

### OpenHands SDK v1.50.0 adoption review

- Checked on: 2026-09-30
- Update: v1.49.6 → v1.50.0
- Primary source: [v1.50.0 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.50.0)
- Release delta: reviewed all 25 commits from v1.49.6 through v1.50.0.
- Feature evaluation (checked against the plugin boundary):
  - MCP startup failures now keep the conversation alive and report absent
    plugin tools; inherent in the SDK. The doctor hook already reports image
    availability and circuit agents remain fail-closed.
  - Managed-proxy budget denials stop without retry backoff; inherent.
  - The refresh-on-401 hook applies to agent-server images built from this
    pin; the publish workflow builds the server image.
  - Optional Canvas app backends, the client-owned browser event stream,
    goal mode, TypeScript-only changes, and internal refactors are not
    applicable to this plugin.
  - anyio 4.14.2 is picked up by the lock refresh. Async secret resolution,
    null cache-token handling, profile pre-flight system ordering, condenser
    prompt preservation, provider-gated prompt cache keys, and aiosqlite
    0.22.1 arrive with the SDK; no plugin code change is needed.
  - MCP input schemas are hand-written without `anyOf`; the schema fix does
    not affect them. Vision helper documentation confirms the existing review
    boundary; no vision routing change is adopted.
  - OpenAPI tool-metadata exemptions and documentation, CI, and release
    changes are n/a; the helper refactor is internal.
  - The SDK still requires `fastmcp>=3.2.0,<4`, which requires `mcp<2`;
    MCP 2.x remains deferred in
    `scripts/dependency_update_deferrals.json`.
- KiCad and library update review:
  - KiCad core moved from `202609250241+83b5faf3d5~189~ubuntu26.04.1` to
    `202609290253+1dd7ad3604~189~ubuntu26.04.1`; the compare includes 255
    commits. Reviewed changes cover schematic editing, symbol/reference
    handling, PCB routing and DRC, Gerber parsing, import/export, and 3D
    viewing. No plugin API or fixture format change is required; schematic
    ERC was checked against the existing fixture.
  - Footprints moved to
    `202609270717+b5e7a752f~14~ubuntu26.04.1`; its change sets the fiducial
    property in the fiducial generator. Symbols moved to
    `202609271717+716edc43f~12~ubuntu26.04.1`; its change adds the
    ISL28291FRUZ operational amplifier symbol. These are additive library
    updates and do not alter the fixture's existing library references.
  - The CERN library submodule moved from
    `4fc6742b43f7b8d59f48c80de7c424fe7841b40b` to
    `7618368c1cc70478024ed84882d54c0dade7dc86` (2026-09-30). Three
    synchronization commits carry the same upstream conversion source
    `6b6a01e0`; the library files and generated checksums are refreshed while
    the upstream license files remain unchanged.
  - All three KiCad Debian assets were fetched from Launchpad and their
    SHA-256 values recomputed for the Dockerfile. The existing schematic ERC
    and Docker integration smoke passed on the updated image. The build
    verified all three asset checksums; `kicad-cli sch erc
    --exit-code-violations --format json` returned zero violations for
    `fixtures/smoke-board/board.kicad_sch` (`kicad_version` 10.99.0), with
    no `_cvpcb.kiface` undefined-symbol failure. The Konnect integration
    smoke passed.
- AgentCanvas v1.24.0 (2026-09-25) remains the latest release and was
  evaluated with the v1.49.6 update. OpenHands/OpenHands#17822 (inline
  artifact previews) remains deferred until release. SDK #5360/#5367
  (DeepSeek vision serialization) remains deferred until #5367 ships;
  circuit-review must not use DeepSeek vision before then. SDK #5351 is n/a
  because plugin agents do not disable default tools. SDK #5381 is closed,
  not planned; circuit sub-agents launch only this plugin's own fail-closed
  MCP server.
- Vision path: vision-capable `vibebb-review` / `vibebb-author` profiles
  receive images opened by `file_editor view` and MCP `ImageContent` directly.
  `inspect_image_with_vision` covers only images in the latest user message,
  not rendered workspace files; no repo change.
- uv 0.12.19 → 0.12.21:
  - 0.12.20 lockfile reuse for semantically equivalent declarations,
    repeated-requirement `--require-hashes`, failed-upgrade restoration,
    XDG_CONFIG_DIRS fix, and panic fixes are inherent.
  - 0.12.20 lockfile-normalization, pylock.toml group/path fixes, and
    tool-install-locks dedupe are preview-only and n/a.
  - 0.12.21 OpenSSL 3.5.9, omitted empty `[manifest]` tables,
    post-/pre-release compatibility fix, and `uv python pin --rm` global-file
    fix are inherent; preview `resolution-inputs` is n/a.
- Reason for adoption: pin alignment to the requested SDK/tool versions and
  the latest dependency-checker KiCad/CERN candidates; the plugin's fail-closed
  authoring boundary remains unchanged.
- Verification: `uv sync --locked --all-groups`, Ruff check/format, Pyright,
  `pytest -q`, `scripts/verify_all.py --stage fast`, plugin load, and docs
  verification passed (311 tests passed, 4 skipped). The dependency checker
  was rerun with `GH_TOKEN` from `gh auth token` after the unauthenticated
  request returned HTTP 403; it reported only deferred items and no update
  candidates. AnyIO resolves to 4.15.1. See
  `/home/ubuntu/work/verify/electrical-circuit-agent-deps.log` for full output.

### KiCad nightly, CERN library, and sbom-action update review

- Checked on: 2026-10-03
- KiCad core moved from `202609290253+1dd7ad3604~189~ubuntu26.04.1` to
  `202609302019+55110814ee~189~ubuntu26.04.1`; the compare includes 100
  commits. Reviewed changes cover the KiCad IPC/API surface (footprint
  plugin actions, symbol editor action handling, document validation
  ordering), new arc construction modes across schematic/symbol/board
  editors, staggered via-stack trace sizing, Altium no-connect import, and
  a large set of nullptr safety, variant-aware field resolution, and exact
  integer geometry fixes. The API additions are consumed only through
  `kicad-cli` subprocess calls here, so no plugin or fixture change is
  required.
- Footprints moved to `202609302018+9326b9efd~14~ubuntu26.04.1`; its single
  change fixes the Schaffner RN112-04 choke courtyard — an additive
  library correction that does not alter existing library references.
- The CERN library submodule moved from
  `7618368c1cc70478024ed84882d54c0dade7dc86` to
  `eec34374e810d4253b6a2764687efbfbb8ad29a5` (2026-10-03, three
  synchronization commits past the checker-reported `06b9dc02`). Upstream
  library regeneration continues; license files remain unchanged.
- `anchore/sbom-action` moved from v0.24.2 (`3ad72834`) to v0.24.3
  (`66cbf4bc`); the release carries only internal development-tooling
  bumps, so no workflow behavior change is expected.
- `ossf/scorecard-action` was reported as having an update candidate, but
  the candidate resolves to the annotated tag object SHA rather than a
  commit: the current pin `2d114668` is already the v2.4.4 commit and is
  up to date. No change.
- All KiCad Debian assets were fetched from Launchpad and their SHA-256
  values recomputed for the Dockerfile.

### GitHub Actions latest state, Python 3.14, and 3.15 canary (2026-10-04)

- Checked on: 2026-10-04
- uv `0.12.22` → `0.12.23` (`[tool.uv] required-version`, Dockerfile
  `ARG UV_VERSION`/`UV_DIGEST`, THIRD_PARTY_NOTICES).
- Python pins move to 3.14: `uv python install`/`uv venv`/`python3.x`
  inside circuit-tools, `.python-version`, scalar workflow
  `python-version:` pins, and a new ci.yml matrix leg.
- A 3.15 experimental matrix leg runs with step-level
  `continue-on-error` and a `::warning::` report step — a
  forward-compat canary ahead of the 2026-10-09 stable release, kept
  out of the required-check set. Deferred as the default interpreter:
  `openhands-sdk` → `fastuuid==0.14.0` → PyO3 0.26 caps supported
  interpreters at 3.14, so `uv sync` fails on 3.15 today; the canary
  leg detects when upstream wheels land.
- The stale `python minor` deferral (3.14 adoption) is removed from
  `scripts/dependency_update_deferrals.json` — the adoption now
  happened, so a deferral would only shadow the report.

### OpenHands SDK v1.51.0, uv 0.12.22, and Konnect v0.13.0 update review

- Checked on: 2026-10-03
- `openhands-sdk`/`openhands-tools` `==1.50.1` → `==1.51.0` (main
  dependencies). The complete `v1.50.1..v1.51.0` release was reviewed:
  - Agent-profiles additions (tools as the only tool control from one
    server catalog, profile persona replacement, tool-supplied system-prompt
    guidance, sub-agent tool/MCP scoping, resolve-and-finalize launch) are
    not adopted: the plugin's delegation boundary is `AgentDefinition` +
    `TaskToolSet` frontmatter, and its "profiles" are host-side
    `~/.openhands/profiles/*.json` LLM profiles provisioned by the
    `ensure_llm_profiles` hook — a different mechanism. The sub-agent
    tool/MCP scoping fix is a transparent hardening consistent with the
    existing boundary; no change needed.
  - LLM fixes (prompt_cache_key via real provider for proxied models,
    OpenRouter as verified provider, `/switch_llm` provider resolution,
    direct-routing classifier messages) and the `ACPAgentSettings.llm`
    deprecation are inherent or n/a — the repo neither proxies models nor
    uses ACP.
  - The SDK's own pydantic 2.12.5 → 2.13.5 bump arrives transitively via
    `uv lock --upgrade`; the SDK still requires `fastmcp>=3.2.0,<4`, so the
    MCP 2.x deferral stays and its reason now cites 1.51.0 (latest 2.3.0).
- uv `0.12.21` → `0.12.22` (`[tool.uv] required-version` and the
  digest-pinned `FROM ghcr.io/astral-sh/uv:0.12.22` stage). The release
  carries CPython patch additions, lockfile-recording fixes for
  workspace-member default groups and dependency-group Python requirements,
  `UV_PYTHON_ARCH`, wheel platform-tag suffix tolerance, and relock hash
  verification — all inherent tooling improvements; this is a
  single-project (non-workspace) repo so the workspace items are n/a.
- Konnect `0.12.1` → `0.13.0` (`KONNECT_VERSION`, `KONNECT_SHA256`
  `9c9d28e7…`, `KONNECT_COMMIT` `6bbe3e4f890ba1d37c0e5d5f38ccd03d90958c9e`
  — the annotated tag's dereferenced merge commit). The minor-bump
  changelog ("Live truth, bounded recovery, complete boards") was reviewed
  in full:
  - **Toolset reshuffle (adopted, required).** The MCP surface is now
    gated behind 21 toolsets plus an always-on core: `project`, `library`,
    `editor_navigation`, `sch_components`, `sch_wiring`, `sch_bus`,
    `sch_analysis`, `sch_batch`, `sch_export`, `sch_hierarchy`, `pcb_board`,
    `pcb_components`, `pcb_routing`, `placement`, `pcb_export`,
    `verification`, `integration`, `config`, `design_review`,
    `manufacturing`, `templates`. `create_schematic`/`edit_sheet`/
    `add_hierarchical_sheet` moved to `sch_hierarchy`, bus ops to `sch_bus`,
    Specctra/JLCPCB calls to `integration`, and editor state ops to
    `editor_navigation`. `scripts/e2e_authoring.py` `TOOLSETS` now loads
    all 21; `scripts/smoke_kicad11_konnect.py` selects toolsets
    dynamically and needs no change; `circuit_konnect_call` requires callers
    to pass `load_toolset` ops, so the coverage matrix
    (`konnect-tools.json`, rendered `docs/konnect-tools.md`) gained a
    `toolset` column naming each tool's set (`core` = always available),
    and `circuit-konnect` SKILL.md documents the new names.
  - **New tools (adopted into the matrix).** `get_board_stackup`
    (advisory, live-IPC-only board stackup readback) and
    `set_placed_footprint_models` (authoring, live-IPC 3D-model edit with
    `models_revision` readback) are recorded with `ipc: required`.
  - **Live-truth/readback and bounded-recovery semantics** (explicit board
    source, uncertain-mutation distinction, bounded IPC retries, chunked
    schematic-to-PCB sync) are transparent quality improvements aligned
    with the advisory-never-verdict and single-writer conventions; no code
    change.
  - **Schematic/PCB fixes** (ERC coordinate scaling and structured report
    shape, power-symbol designator, hierarchical pin placement and
    geometry validation, bus connectivity evidence, batch fields, pad
    zone-connect modes, netclass unmatched-pattern exposure, outline
    classification, placement evidence disclosure, unsafe autonomous
    placement guidance replaced by bounded moves) are inherent upstream
    fixes; `auto_place_from_schematic` usage is unchanged.
  - **Not adopted:** installed Claude/Codex guidance drift reporting —
    the repo runs Konnect as an unmodified binary and does not use
    `konnect init` integration.
  - Verified against the release binary (v0.13.0): `tools/list` after
    loading all toolsets returns 236 tools vs 234 in v0.12.1 — a strict
    superset; the fixture moved to `tests/data/konnect_tools_v0.13.0.json`.
  - **`export_manufacturing_package` now requires live IPC** (runtime-verified
    in the image): the JLCPCB assembly portion needs "native midpoint
    geometry from the exact board open in KiCad" and returns
    `editor_unavailable` without `KICAD_API_SOCKET`. The e2e manufacturing
    stage now reuses the still-running board IPC session instead of
    restarting Konnect without it, and the matrix entry moved to
    `ipc: required`.
- `scripts/check_dependency_updates.py` now resolves github-actions pin
  comments through `git ls-remote --tags` peeled `^{}` entries instead of
  the GitHub `git/ref` object's SHA, so annotated tags (e.g.
  `ossf/scorecard-action` v2.4.4) compare the pinned commit to the
  dereferenced commit; fetch failures report `unknown` like the other
  remote checks. Unit tests cover the deref and fetch-failure paths.
- ruff was already locked at 0.16.10 — no change. KiCad nightly core/
  symbols/footprints ARGs were already at the newest PPA builds (the
  apparent mixed state is per-package index skew). The CERN submodule
  gitlink was already at `eec34374e810d4253b6a2764687efbfbb8ad29a5`; only
  `libraries/README.md` and `THIRD_PARTY_NOTICES.md` records were stale
  and are now synced. `anchore/sbom-action` already pins the v0.24.3
  commit. The `openhands-sdk` 1.51.0 deferral entry was removed now that
  the bump landed; the `.trivyignore` follow-up (drop cleared waivers once
  the circuit-server image republishes on 1.51.0) stays open.
- Reason for adoption: scheduled dependency alignment; the plugin's
  fail-closed authoring boundary is unchanged.
- Verification: see the PR for `verify_all --stage fast`, plugin load,
  and shared-workflow results.

### OpenHands SDK v1.52.0 update review

- Checked on: 2026-10-05
- `openhands-sdk`/`openhands-tools` `==1.51.0` → `==1.52.0` (main
  dependencies). The complete `v1.51.0..v1.52.0` release (19 commits) was
  reviewed:
  - Bug fixes adopted implicitly by the bump: `ask_agent` in-flight
    tool-call context (#4630), client create-retry dedupe (#5363),
    server-side conversation create/fork dedupe (#5362), terminal tmux
    socket isolation (#5485), and agent-server terminal run-permit release
    (#5403). No plugin-side change is required; `check_plugin_load.py`
    passes unchanged.
  - `feat`: automation observability propagation (#5462) and agent-server
    single-BashCommand stop (#5348) are not adopted — the plugin runs
    under user/AgentCanvas sessions, not automations, and does not call
    agent-server REST.
  - `fix(workspace)`: loopback-only Docker port publishing (#5209)
    hardens SDK-managed remote workspaces; the `circuit-server` image is
    built from the upstream `openhands-agent-server` Dockerfile by the
    publish workflow, so the change arrives with the next image republish
    rather than through this repo.
  - `uvicorn` 0.52.4 → 0.54.0, `posthog` 6.7.7 → 7.60.0, and
    `python-frontmatter` 1.1.0 → 1.3.0 bumps are `openhands-agent-server`
    dependencies, absent from this repo's `uv.lock`; the remaining
    TypeScript-client/CI/example commits are n/a.
  - The SDK still requires `fastmcp>=3.2.0,<4`, so the MCP 2.x deferral
    stays and its reason now cites 1.52.0 (latest 2.3.0). The
    `.trivyignore` SDK-borne waivers stay (upstream's 1.52.0 lock resolves
    the same urllib3/pypdf/virtualenv/wheel versions); the
    `sdk:openhands-agent-server/1.52.0` comment was refreshed. The
    publish workflow derives `SDK_VERSION` from the lock pin and builds
    the `v1.52.0` server image on the next publish — the digest lock is
    left for the pin-PR machinery.
- Reason for adoption: scheduled dependency alignment; the plugin's
  fail-closed authoring boundary is unchanged.
- Verification: see the PR for `verify_all --stage fast`, plugin load,
  and shared-workflow results.

### KiCad nightly 2026-11-16 and CERN library update review

- Checked on: 2026-11-17
- KiCad nightly `202611131137+711550ba60~190` →
  `202611161144+2f8847e57d~190` (deb sha256 re-verified by download);
  footprints and symbols ARGs still match the latest PPA index, so they
  are unchanged. CERN KiCad libs `c62d9bd1` → `f5445d61` (submodule;
  four upstream "Update KiCad libraries" commits adding, among others,
  `SchLib/PCB Modules.kicad_sym` and
  `SchLib/Operational Amplifiers.kicad_sym`).
- Upstream KiCad `711550ba60..2f8847e57d` (88 commits) reviewed:
  `kicad-cli` gains library-conversion commands, compatibility-report
  file output, and older-version export options. None change our gate
  surface — ERC/DRC verdicts still consume only `sch erc`/`pcb drc`
  JSON — so adoption is the pin bump itself; the new CLI features are
  noted for future tooling work but not wired in.
- Verification: `circuit-tools:dev` rebuilt with the new pin; the
  recorded `_cvpcb.kiface` ERC failure is fixed upstream —
  `kicad-cli sch erc --exit-code-violations --format json` on
  `fixtures/smoke-board/board.kicad_sch` exits 0 with 0 violations and
  no crash — and the `smoke_kicad11_konnect.py` check passes
  (kicad-cli 10.99.0, konnect 0.13.0, CERN libs, all checks ok).
- Deferrals unchanged: Python minor still deferred (3.15 canary only;
  `fastuuid` 0.14.0 still ships no cp315 wheels).

### OpenHands SDK v1.62.0 and mcp 2.x update review

- Checked on: 2026-11-14
- `openhands-sdk`/`openhands-tools` `==1.59.0` → `==1.62.0`; `mcp`
  `>=1.29,<2` → `>=2` (forced — SDK 1.62.0 requires `fastmcp>=4`, whose
  slim client extra pins `mcp>=2`); uv `0.13.6` → `0.13.8`; ruff →
  `0.17.5`; pydantic → `2.14.3`; zizmor `1.32.0`, trivy `0.76.2`;
  harden-runner v2.22.4; docker/login-action v4.8.0; codeql-action
  v4.39.3. Full changelog review:
  `docs/research/sdk-v1.62.0-feature-evaluation.md`.
- `src/circuit/mcp_server.py` (and `mcp_collect.py`, `mcp_konnect.py`)
  migrated to the mcp 2.x lowlevel API: `Server(name, on_list_tools=…,
  on_call_tool=…)`, `PaginatedRequestParams`/`CallToolRequestParams`.
  mcp 2.x dropped the mcp 1.x request-layer jsonschema argument
  validation, so `call_tool` now validates `arguments` against each
  tool's `input_schema` with `jsonschema.Draft202012Validator` and
  returns an `Input validation error` `CallToolResult` on failure.
- `.trivyignore` 2026-11-14 additions (exp 2027-02-14): pyasn1 0.6.4
  (CVE-2026-119194/119195/119196/119197) and soupsieve 2.8.4
  (CVE-2026-126190/126191) inside the upstream agent-server `.venv`,
  plus golang.org/x/net CVE-2026-78661 in upstream's bundled Go tools.
  Same upstream-owned deferral as the existing .venv/vendored classes;
  they clear when upstream rebuilds with the fixed versions.
  parameters, `ListToolsResult`/`CallToolResult` returns, snake_case
  `input_schema`/`is_error`/`mime_type` fields. The mcp deferral entry
  was consumed and removed.
- KiCad nightly `202610142039+ccb19070e9~190` → `202611131137+711550ba60~190`,
  symbols `202610290319+45efbd93b~12` → `202611121241+9fa442824~12`,
  footprints `202610272317+a337146e0~14` → `202611021521+a0dcd398e~14`
  (deb sha256 re-verified by download); Semeru JRE `27.0.0.0` → `27.0.1.0`;
  CERN KiCad libs `0b41c59f` → `c62d9bd1` (submodule). Re-test the
  `_cvpcb.kiface` ERC failure after the tools image republishes.
- Upstream SDK v1.62.0 moved the litellm constraint to `==1.105.1` in
  `constraint-dependencies` and dropped the `exclude-newer-package`
  cap; the publish Re-resolve sed needles were updated to match.
- Deferrals unchanged: Python minor still deferred (3.12/3.13 floor,
  3.14 required leg, 3.15 canary only).

### OpenHands SDK v1.59.0 and KiCad nightly update review

- Checked on: 2026-10-29
- `openhands-sdk`/`openhands-tools` `==1.55.1` → `==1.59.0`; uv `0.13.1` →
  `0.13.6`; pytest `9.1.1` → `9.2.0`, ruff `0.17.0` → `0.17.3` (lock);
  trivy `v0.76.0` → `v0.76.1`; codeql-action v4.39.0 → v4.39.1;
  harden-runner v2.22.1 → v2.22.3; setup-uv v10.3.0 → v10.3.3;
  docker/login-action v4.6.0 → v4.7.0. Full changelog review:
  `docs/research/sdk-v1.59.0-feature-evaluation.md`.
- KiCad nightly footprints `202610112010+f8440fa61~14` →
  `202610272317+a337146e0~14`, symbols `202610151017+9280a9379~12` →
  `202610290319+45efbd93b~12` (deb sha256 re-verified by download);
  CERN KiCad libs `fe4025fa` → `0b41c59f` (submodule).
- uv base image `0.13.1` → `0.13.6` (digest re-pinned); `ubuntu:26.04`
  digest re-pinned.
- Deferrals unchanged (mcp 2.x, Python 3.15 default); the Python-minor
  deferral now covers every `Python minor (*)` surface and the mcp reason
  cites SDK 1.59.0.

### OpenHands SDK v1.55.1 and KiCad nightly update review

- Checked on: 2026-10-18
- `openhands-sdk`/`openhands-tools` `==1.54.0` → `==1.55.1`; uv `0.13.0` →
  `0.13.1`; zizmor `1.30.1` → `1.31.1`; trivy `v0.75.0` → `v0.76.0`;
  codeql-action v4.38.3 → v4.39.0. Full changelog review:
  `docs/research/sdk-v1.55.1-feature-evaluation.md`.
- KiCad nightly `202610142039+ccb19070e9~190`, symbols
  `202610151017+9280a9379~12`, footprints `202610112010+f8440fa61~14`
  (deb sha256 re-verified); CERN KiCad libs `fe4025fa`.
- Deferrals unchanged (mcp 2.x, Python 3.15 default); reasons refreshed.

### OpenHands SDK v1.53.0 update review

- Checked on: 2026-10-07
- `openhands-sdk`/`openhands-tools` `==1.52.0` → `==1.53.0` (main
  dependencies). The complete `v1.52.0..v1.53.0` release (6 commits) was
  reviewed:
  - `fix(skills)`: installed packages are excluded from the user skills
    scan (#5024) — an SDK-internal fix in `openhands/sdk/skills/skill.py`;
    skills inside the managed installed-packages dir no longer leak into
    the user-skill merge. Adopted implicitly by the bump; plugin skills
    and `Plugin.load` are unaffected, and `check_plugin_load.py` passes
    unchanged.
  - `feat(agent-server)`: a manifest-declared SVG icon is served for
    canvas extensions (#5479) — a new optional `icon` field on
    `CanvasExtensionManifest` (package-root-relative `.svg` path,
    containment-checked), served at
    `GET /canvas_extensions/installed/{name}/icon`. Not adopted: the
    `circuit` plugin is an AgentCanvas plugin (`.plugin/plugin.json`),
    not a canvas extension, so nothing declares a canvas-extension
    entrypoint manifest. Revisit only if this repo ships one.
  - `fix(ci)`: pin the TypeScript client's Agent Server in the release
    PR (#5476) and read the unreleased Agent Server contract from source
    on release PRs (#5512) — upstream release CI only, n/a.
  - `docs`: AGENTS.md guidance refresh (#5513) and `chore`: weekly test
    sweep removing low-value coverage (#4782) — upstream docs/tests
    only, n/a.
  - Dependency constraint surface is unchanged: `openhands-sdk`,
    `openhands-tools`, and `openhands-agent-server` `pyproject.toml`s
    differ from v1.52.0 only in `version` (`fastmcp>=3.2.0,<4`,
    `pydantic>=2.13.5`, `pillow>=12.3.0`, `requires-python>=3.12` all
    identical). The MCP 2.x deferral therefore stays and its reason now
    cites 1.53.0 (latest 2.3.0). The `.trivyignore` SDK-borne waivers
    stay; upstream's 1.53.0 root `uv.lock` still pins fsspec 2025.9.0,
    so the publish workflow's "Bump SDK fsspec for CVE-2026-104851"
    step is still required, and the agent-server `build.py` registry
    cache-tag needle is unchanged, so the stabilize-cache patch still
    applies. The `sdk:openhands-agent-server/1.53.0` comment was
    refreshed. The publish workflow derives `SDK_VERSION` from the lock
    pin and builds the `v1.53.0` server image on the next publish — the
    digest lock is left for the pin-PR machinery.
- Reason for adoption: scheduled dependency alignment; the plugin's
  fail-closed authoring boundary is unchanged.
- Verification: see the PR for `verify_all --stage fast`, plugin load,
  and shared-workflow results.

### KiCad nightly, FreeRouting, and CERN library update review

- Checked on: 2026-10-08
- KiCad core moved from `202609302019+55110814ee~189~ubuntu26.04.1` to
  `202610072102+dc102b0059~189~ubuntu26.04.1` (281 upstream commits, the
  majority Weblate translations). Reviewed changes cover a `LIB_SYMBOL`
  cache-architecture overhaul and related cache-invalidation fixes, the
  new `API: Implement SaveDocumentAs` call, pcb design-block placement
  and rule-area replacement fixes, a schematic move/drag mode-switching
  fix, embedded-font checks on SCH_TEXTBOX/SCH_TABLECELL/SCH_FIELD, and
  twisted-pair transmission-line loss corrections, plus the usual
  nullptr/out-of-bounds/divide-by-zero hardening. The API surface is
  consumed only through `kicad-cli` subprocess calls here, so no plugin
  or fixture change is required.
- Symbols moved to `202610052347+e1bb0a65c~12~ubuntu26.04.1` (6 commits:
  CAT5171 digital potentiometer, an SN76489 NC pin-position fix, generic
  light-pipe, SAMA7D65-4HB, CC1190 RF front-end, and a VINT power
  symbol — additive entries plus one pin-position correction).
- Footprints moved to `202610052315+51f8a59ed~14~ubuntu26.04.1` (2
  commits: TE M.2 connectors, and a revert of the Schaffner RN112-04
  choke courtyard fix adopted in the previous bump — upstream decided
  the courtyard change was wrong, so our library returns to the prior
  land pattern).
- FreeRouting moved from `2.4.1` to `2.5.0` (221 commits). The release
  unifies `BatchOptimizer` into a single canonical multi-threaded
  deterministic routing engine, adds versioned router scoring and
  telemetry, composite one-turn autorouting with multi-file I/O and a
  diagnostic DRC summary on the API/MCP surface, dual-user analytics,
  and a search-tree query/removal race fix. It is consumed only as an
  unmodified `java -jar freerouting.jar` subprocess driven by Konnect's
  Specctra tools; the fat-jar entry point and the `Freerouting v2.5.0`
  banner are unchanged, so the Dockerfile version probe still applies.
  The jar still bundles jackson 2.22.1, so the `.trivyignore` jackson
  waivers stay in force with refreshed comments; the v2.5.0 LICENSE
  asset was re-verified (GPL-3.0).
- The CERN library submodule moved from
  `eec34374e810d4253b6a2764687efbfbb8ad29a5` to
  `5debc1bef23be0066d893e3ddabe0393d48cd679` (2026-10-08, two sync
  commits past the checker-reported `e9d9c931`): upstream library
  regeneration adding TRACO THN15N, WAGO 832-3623, and SAMTEC
  ADF6/UCC8/UEC5 footprints plus Optocouplers and Standard Logic
  symbols. LICENSE and LICENSES/ are unchanged.
- `Python minor (pyproject.toml)` stays at the 3.12 floor: a deferral
  was recorded in `scripts/dependency_update_deferrals.json` (target
  `Python minor (pyproject.toml)`, version `3.x`, recheck 2027-01-08).
  3.12/3.13 remain the supported floor while 3.14 runs in required CI
  legs and 3.15 as the advisory canary per the promotion policy below.
- The Trivy binary `unknown` rows were a transient fetch failure; the
  pinned 0.75.0 is the latest release. `openhands-sdk`/`openhands-tools`
  rows in the report snapshot predate the 1.53.0 bump and were already
  current.
- The report's `up to date` Action rows were stale in the same way:
  `step-security/harden-runner` moved `e14015d5` (v2.21.1) to `ccd8616d`
  (v2.22.1 — v2.22.0 adds Linux ARM64 community-tier, GHES self-hosted VM,
  and macOS/Windows deny-list support, none applicable to the
  GitHub-hosted linux runners here; v2.22.1 fixes GHES rule
  initialization/connectivity), `actions/upload-artifact` `043fb46d`
  (v7.0.1) to `cf430e03` (v7.0.2 — HTTP 429 retry honoring Retry-After,
  `@actions/artifact` 6.3.1), and `actions/download-artifact` `3e5f45b2`
  (v8.0.1) to `9000827c` (v8.0.2 — same 429-retry fix). All 47 pin pairs
  across 15 workflows were updated as minimal sha+comment edits and the
  six canon `EXPECTED` hashes in `scripts/check_shared_workflows.py`
  refreshed in the same change.
- Reason for adoption: scheduled dependency alignment; the `_cvpcb.kiface`
  ERC failure was re-tested on the rebuilt image (see the PR body).
- Verification: see the PR for `verify_all --stage docs`/`--stage fast`,
  plugin load, image build, and the ERC re-test results.

### OpenHands runtime surfaces

Runtime policy surfaces the plugin declares but the host executes:

- `permission_mode: never_confirm` on every circuit sub-agent (see the
  v1.49.5 record above for the `confirm_risky` finding).
- `model:` resolves through `LLMProfileStore` (`~/.openhands/profiles/`):
  `vibebb-author` for circuit-brief/schematic/layout, `vibebb-review`
  for circuit-review. Create the profiles (canvas LLM settings or
  `LLMProfileStore.save`) before invoking the agents — a missing profile
  raises `ValueError` at task spawn. Fall back with `model: inherit`.
- Secrets: `${VAR}` / `${VAR:-default}` in `mcp_config` expands through
  the conversation `SecretRegistry` before env; the launcher passes the
  process env through to the stdio MCP servers, so a canvas-registered
  `CIRCUIT_*` secret reaches `circuit_*`/`konnect_*` tool code
  end-to-end.
- The `safety-rail` `pre_tool_use` hook (`hooks/scripts/safety_rail.py`)
  denies a deterministic denylist on terminal commands: root/home `rm
  -rf`, block-device writes, power commands, and the git operations the
  working agreement bans. Advisory depth, not a security analyzer — it
  passes everything it does not positively recognize.
- `.openhands/memory/MEMORY.md` seeds the project-tier persistent
  memory loaded when the host enables `AgentContext(load_memory)`; the
  agent maintains the index, keep the seed to durable facts only.
- `StuckDetector` is on by default for every conversation including
  task sub-agents.

## Plugin and tests

Locally, `python3 -m circuit.mcp_server` can be started as a stdio MCP server.
`circuit_api_server_start` accepts only one `.kicad_pcb`; call
`circuit_api_server_stop` first when switching. Docker integration tests can be
run optionally with
`CIRCUIT_TOOLS_IMAGE=circuit-tools:dev uv run pytest tests/integration -m docker`
and are skipped in environments without the image.

### Runtime package resolution

The normative host procedure is: run the digest-pinned `circuit-server` image
(see "Docker image") and install the plugin. Nothing else is required — the
image supplies KiCad/konnect/libraries, and the plugin supplies the assets and
the launcher described below.

Installing plugin assets does not reinstall the `circuit` Python package, and
the host interpreter is not guaranteed to carry KiCad or the package
dependencies, so every entry point — `.mcp.json`, each sub-agent's
`mcp_config`, and the session_start doctor hook — runs through
`plugins/circuit/scripts/circuit_launcher.py`, which execs the module inside
docker (`docker run --rm -i --network none --user uid:gid`, workspace mounted
at its own path). The launcher resolves the tools image in order:

1. `$CIRCUIT_TOOLS_IMAGE` (a full ref, optionally digest-pinned)
2. The verified tools digest from the signed Release pair for an installed
   version; invalid release metadata stops resolution.
3. For development or eligible legacy installs, `plugins/circuit/tools-image.json`,
   `plugins/circuit/skills/*/tools-image.json`, or the repo cache's
   `docker/image-digests.json` (`circuit_tools` entry)
4. none resolvable, or the pinned ref cannot be pulled -> error
   (docker-only: the launcher never falls back to a local build)

and mounts the first matching source tree read-only at `/plugin-src`
(`PYTHONPATH`):

1. `$CIRCUIT_SRC`
2. newest `~/.openhands/cache/extensions/electrical-circuit-agent-*/src`
   (the vendored snapshot matching the installed plugin)
3. `/opt/circuit/src` (the circuit-tools image layout)
4. `<repo>/src` in a repository checkout
5. otherwise the image's own baked package is used

Cache candidates are searched under both `$HOME` and the account's real
home, so a `HOME` override applied to the container cannot blind the
launcher. Inside the container `HOME`/`TMPDIR`/`XDG_*` are pinned to `/tmp`:
the image runs as the host uid, whose passwd entry and home do not exist
there, and a forwarded host home left fontconfig/KiCad without writable
directories. In `--warn` doctor mode (the SessionStart hook) the launcher
reports a missing local image instead of pulling it inside the 60s hook
timeout — run `circuit_launcher.py prewarm` to fetch it.

The KiCad API socket (`KICAD_API_SOCKET`, default `/tmp/circuit-kicad.sock`) is
bind-mounted into the container when it exists on the host; `konnect` runs
inside the image as an unmodified AGPL binary spawned by `circuit.mcp_server`.

`circuit.doctor` reports the resolved package path under `circuit-import` and
fails `package-features` when expected capabilities (`circuit.sch_lint`,
`kicad_cli.src_sha256` caching) are absent — run
`python3 plugins/circuit/scripts/circuit_launcher.py doctor` after install to
verify. Missing tools fail closed inside the container rather than falling
back to the host.

The doctor `cern-libraries` check searches the following locations in order
and reports the first populated library (a directory containing `SchLib` and
`PcbLib`), so non-image hosts that install the libraries under `$HOME` still
pass:

1. `$CIRCUIT_CERN_LIBS`
2. `/opt/circuit/libraries/cern-kicad-libs` (image layout)
3. `~/opt/circuit/libraries/cern-kicad-libs`
4. `~/.openhands/cache/extensions/electrical-circuit-agent-*/libraries/cern-kicad-libs`
   (vendored snapshot, when the submodule content is present)

When none match, the check reports every searched path instead of failing
silently on a single fixed path.

### Plugin hardening

Each sub-agent's frontmatter records the library-protection hook and
`max_budget_per_run: 3.0`. The plugin-level Stop hook reads
`circuit-reports/design-report.json` under the working directory (up to depth
4) and presents each verdict as additional context at the end. KiCad/CERN
libraries covered by the `circuit-library-guard` skill are read-only; use
`register_*_library` instead of editing. Slash command `argument-hint`s specify
input files and export types.

### Plugin isolation on shared hosts

On an agent-server where several plugins are installed, ambient plugin hooks
from other products fire inside every conversation (their PreToolUse,
PostToolUse, and Stop hooks have no workspace scoping), which can deny tool
calls and inject foreign context mid-verification. `plugins: []` in the
conversation request does not suppress installed plugins. Before running an
end-to-end design verification on such a host, disable every installed plugin
except `circuit` (and re-enable them afterwards):

```bash
curl -X PATCH -H 'Content-Type: application/json' \
  -d '{"enabled": false}' \
  "$BASE/api/plugins/installed/<plugin-name>"
```

List installed plugins with `GET /api/plugins/installed` and verify isolation
by confirming that hook executions in the conversation events only reference
the circuit plugin root.

### Advisory visual review

`circuit_render` returns the PNG both as a JSON path and as an MCP
`ImageContent` block, so a vision-capable model sees the render directly in
the tool result (`file_editor view` on a PNG works the same way). The SDK
converts `mcp.types.ImageContent` to `data:` URLs and drops image blocks when
the model is not vision-capable, so the text result still carries alone.
`inspect_image_with_vision` (auto-attached when the model is non-vision and a
vision-capable saved profile exists) only inspects images in the latest user
message — the path for user-attached board photos or screenshots, not
workspace renders. A plugin `post_tool_use` hook records each
`inspect_image_with_vision` call's profile, model, question, and response hash
to `observations/circuit/vision-tool-events.jsonl` for cross-checking. All
visual evidence is advisory for human judgement (ADR-0012): it must never be
promoted to an ERC/DRC verdict, and when no vision path is available the
review records `advisory visual review skipped` and continues.

`circuit_render` covers three kinds (ADR-0016): `board3d` (`pcb render`
camera — six orthographic `side` views, `rotate`/`pan`/`pivot`, `zoom`,
`perspective`, `floor`, `background`, `quality`), `schematic` (`sch export
png`, per-page PNGs), and `layers` (`pcb export png`, per-layer PNGs); up to
four images per call are attached as `ImageContent`. `circuit_diff` accepts
`format: png|svg` for a visual diff. `circuit_export` kind `fp_svg` plots
each `.kicad_mod` in a footprint library directory to SVG. Base64 image
payloads inside `circuit_konnect_call` results are written to
`$CIRCUIT_KONNECT_IMAGE_DIR` (default `circuit-reports/konnect-images/`) and
replaced by `{"image_path", "sha256"}` provenance records — the Konnect
binary itself stays unmodified.

### Intake attachments and evidence binding

User-attached images are materialized to `<workspace>/intake/attachments/`
by the `intake-attachments` hook (session_start, user_prompt_submit, stop;
ADR-0017). The hook scans the agent-canvas event store
`~/.openhands/agent-canvas/dev_conversations/<session_id>/events/` —
override with `$CIRCUIT_AGENT_EVENTS_DIR` — decodes each `data:` image to
`<sha256[:12]>.<ext>`, and appends provenance to `manifest.jsonl`; the
output dir is overridable via `$CIRCUIT_INTAKE_ATTACHMENTS_DIR`. When the
events directory is unreachable (remote runtimes) the hook exits quietly
and the fallback is dropping files into `intake/` manually. `Assumption`
and `OpenQuestion` records may bind such a file with an `evidence` field
(`kind`, `path`, `sha256`, `note`); `check_intake` verifies existence and
hash — fail-closed.

### Visual review records and image observation provenance

A vision-capable review writes `circuit-reports/review-visual-<slug>.advisory.json`
per inspected image: `tool: "vision_review"`, `stage: "review"`, and `detail`
following `VisualReviewDetail` (`image_path`, `image_sha256`, `model`,
`checklist`, `findings[]` with a fixed category vocabulary and optional
normalized `bbox`; ADR-0018). Records are advisory and aggregate into the
design report like any advisory file. Separately, the `record-image-observation`
hook logs every image the model saw — `circuit_render`, `circuit_diff`, and
`file_editor view` calls — to `observations/circuit/image-observations.jsonl`
(path + sha256; override `$CIRCUIT_IMAGE_OBSERVATIONS`), complementing the
`vision-tool-events.jsonl` log of delegated `inspect_image_with_vision` calls.

### Existing-drawings ingestion and rasterizers

`circuit_import` wraps `kicad-cli sch import`/`pcb import` for foreign CAD
sources (Altium/Eagle/CADSTAR/EasyEDA(+Pro)/LTspice/PADS/DipTrace/PCAD/OrCAD
schematics; PADS/Altium/Eagle/CADSTAR/Fabmaster/PCAD/SolidWorks boards); the
importer's JSON report is written next to the output as
`<output>.import.json`. `circuit_rasterize` turns `.pdf` (pdftoppm, per-page
PNG) and `.svg` (rsvg-convert) into PNGs for the vision lane — the tools
image installs `poppler-utils` + `librsvg2-bin` (unpinned Ubuntu 26.04 apt;
override binaries via `$CIRCUIT_PDFTOPPM`/`$CIRCUIT_RSVG_CONVERT`;
ADR-0019). `circuit_stackup` writes `<stem>-stackup.json` plus a
deterministic section-diagram `<stem>-stackup.svg` (stdlib generator) — the
cross-section approximation of record; rasterize it for the vision lane.

### Schematic readability lint

`circuit_sch_lint` is a deterministic gate on the authored `.kicad_sch`:
it flags Reference/Value properties placed more than 30 mm from their symbol
(`property_far_from_symbol`), positioned items outside the sheet bounds
(`item_out_of_bounds`), missing property positions, and unparsable files as
fail-closed errors. Warning-severity findings cover readability defects ERC
cannot see: hidden or on-symbol Reference/Value properties (`property_hidden`,
`property_on_symbol`), empty title-block fields (`title_block_incomplete`),
placement using less than 30% of the sheet (`sheet_underutilized`),
label-only connectivity with no wires (`label_only_connectivity`), and
power flags stacked within 15 mm of each other (`power_flag_crowded`). Because
symbol property `at` values are absolute sheet coordinates, schematics written
by hand or by generated scripts tend to place every label at the sheet origin
— ERC and connectivity cannot detect that defect, this gate can. Run it after
schematic authoring and before ERC (`python3 -m circuit.sch_lint file.kicad_sch`);
the design flow treats an error verdict as a stop, and the authoring prompts
instruct the agent to repair warning findings through Konnect ops (field
position resets, label moves, `edit_sheet`, component moves) and re-lint.
`inject_title_block` also wraps over-long comments into consecutive
`(comment N ...)` fields so no printed line overruns the frame, and e2e
authoring picks the smallest `paper` size that fits the placement grid
(`titleblock.paper_for_part_count`). Host-side schematic edits
(`inject_title_block`, `set_paper_size`, `fit_sheet`) re-parse the result
as a complete root s-expression and write it atomically (temp file +
rename), so a crash or a concurrent reader can never observe a truncated
file; keep them out of the way of a live Konnect authoring session —
single-writer discipline. For `item_out_of_bounds` findings on labels,
`python -m circuit fit-sheet` (`circuit.fit_sheet.clamp_labels`) moves
each offending label to the nearest in-sheet point — labels alone,
because a label outside the sheet cannot be attached to anything, while
symbol or wire positions are electrical and must be re-placed through
Konnect ops. e2e authoring runs the clamp between title-block injection
and the lint gate.

e2e authoring escalates four lint findings to verdict failures even though
sch_lint reports them at warning severity: `property_on_symbol`,
`sheet_underutilized`, `item_out_of_bounds`, and `label_only_connectivity`
(`_readability_failures` in `scripts/e2e_authoring.py`). An unreadable
sheet fails — never relaxes. To satisfy the gate the deterministic flow
places symbols on a schematic-only layout: `_schematic_part_order` walks
the net list (connectors first, then net adjacency in brief order) and
`_schematic_layout` waves that chain across the usable sheet area — board
`placements` are PCB coordinates and are never reused as schematic
positions. After placement, `edit_schematic_component` `field_placements`
moves Reference/Value text above the topmost and below the bottom-most pin
of each symbol (Konnect's canonical field positions can sit on the symbol
body), `_wire_schematic_nets` draws real wires along each net's pin chain
via `batch_connect_pins` (per-connection `connect_pins` retry, labels kept
as the naming/fallback path via `batch_connect_to_net`), so connectivity
is drawn, not just labelled.

### Canvas profile scoping

Agent Canvas v1.19+ supports `mcp_server_refs` (an agent profile can restrict
the MCP servers it exposes) and v1.20 adds profile secret scoping
(`profile_secret_scope_v1`). These are Canvas-side profile features — useful
to scope the `circuit` or `konnect` MCP servers to the layout/schematic
profiles that need them and to give a dedicated vision profile its own API
key — but they change Canvas profile configuration, not this repository, so
they are recorded here as configuration options only.

### Brief intake and library gate

When generating a design brief from conversation, first validate the brief and
intake sidecar produced by `circuit-brief`. `circuit_brief_intake_check`
inspects the brief's SHA-256, the R/A/Q source mapping, and open questions, and
does not pass anything other than `ready` to authoring.
`circuit_brief_library_check` directly parses the installed libraries and
inspects the pins referenced by every symbol, footprint, and net.

The KiCad/CERN library search roots can be overridden with:

```text
CIRCUIT_KICAD_SHARE=/usr/share/kicad-nightly
CIRCUIT_CERN_LIBS=/opt/circuit/libraries/cern-kicad-libs
```

To pass an intake sidecar to E2E authoring, specify `--intake PATH`.

### Design brief authoring

The KiCad 11 nightly E2E runs a jobset in addition to direct ERC/DRC and checks
report consistency. The top/bottom PNGs under `circuit-reports/render/` and the
diff JSON are auxiliary evidence for human review and do not change verdicts.

To run Konnect authoring, the netlist connectivity gate, ERC, PCB update, DRC,
and export from a design brief, run the following inside the tools image or in
an environment with the same PATH:

```bash
docker run --rm --user circuit \
  -v "$PWD:$PWD" -w "$PWD" circuit-tools:dev \
  python3 scripts/e2e_authoring.py \
  --brief tests/data/brief_led_loop.json \
  --workdir /tmp/circuit-led-loop
```

Each Konnect call and kicad-cli gate is saved to `authoring.jsonl`, and the
final decision is saved to `circuit-reports/design-report.json` as UTF-8 JSON.
Connectivity compares the output of `kicad-cli sch export netlist --format
kicadsexpr` against the design brief; Konnect's analysis results are treated as
advisory evidence, including short detection.

Before ERC, `e2e_authoring.py` injects the schematic title block (`title`,
`rev` from `brief.drawing.revision`, `company` from `legal_owner`, and
`date` only once `date_of_issue` is set) with
`circuit.titleblock.inject_title_block`, then
`circuit.drawing_sheet.apply` writes `<name>.kicad_wks` (ISO 7200 title
block, ADR-0035) beside the project and sets
`schematic.page_layout_descr_file` plus the `VIBEBB_*` text variables in
`<name>.kicad_pro`. The sheet is re-applied right before the exports so a
KiCad session that saved the project cannot drop it. `title_block_incomplete`
fires when `title` or `rev` is empty; an empty date is the expected state
of an unapproved drawing. The sch_lint gate verdict, warning count, and full
findings are also recorded under the `sch_lint` key in
`e2e-authoring.json` so warnings stay visible in the run summary.

Two similarly named JSON artifacts are easy to confuse:
`<name>.connectivity.json` is the netlist-vs-brief **gate report**
(`ConnectivityReport`, written under `circuit-reports/` by e2e authoring),
while `<name>.connectivity-source.json` is the wire-agent **`ConnectivitySource`
import contract** emitted by `circuit_connectivity_export` /
`python -m circuit connectivity`. The gate report is a verdict; the export is
a data contract — they share no schema. New exports should keep the
`-source` suffix so readers and glob rules can tell them apart.

All 234 Konnect v0.12.1 tools are managed in `docs/konnect-tools.md` and
`plugins/circuit/skills/circuit-konnect/references/konnect-tools.json`.
Advisory failures during authoring are recorded but do not stop the E2E; the
`design-report.json` verdict is determined only from the kicad-cli
connectivity/ERC/DRC JSON.

`kicad-cli pcb drc` on the nightly toolchain can report
`lib_footprint_mismatch` violations when a footprint stored in the board
differs from the installed library source (observed with CERN-library
footprints under 2026-09 nightly packages). These are library-skew warnings
inherent to the moving nightly libraries, not design errors; they count as
DRC warnings and do not by themselves change a passing verdict.

As of 2026-09-20, the resolute package
`202609200244+21f1f53428~189~ubuntu26.04.1` failed with
`kicad-cli sch erc` on `_cvpcb.kiface` with
`undefined symbol: _ZN18PCB_TUNING_PATTERN10SetNetCodeEi`.
Upstream commit `21f1f53428` moved `PCB_TUNING_PATTERN::SetNetCode` out-of-line,
and the immediately following `7e4fac2d` reverted it as a build failure fix, but
the 09-20 package still has an inconsistency between `_cvpcb.kiface` and the
runtime library.

Because no fixed core package remains in the PPA index, we use the
[Launchpad librarian 09-19 build](https://launchpad.net/~kicad/+archive/ubuntu/kicad-dev-nightly/+files/kicad-nightly_202609190245+6d837080a5~189~ubuntu26.04.1_amd64.deb)
`202609190245+6d837080a5~189~ubuntu26.04.1` pinned by SHA-256. On this build ERC
and netlist export succeed, and the ERC integration test was returned to a
normal passing test.

The PPA drops package versions once newer builds publish, which removed the
pinned `kicad-nightly-symbols` version and broke the image build on
2026-09-22. The symbols and footprints packages are therefore also fetched
from the librarian and pinned by SHA-256
(`202609181937+a82391d3d~12~ubuntu26.04.1` and
`202609171319+1df46f29b~14~ubuntu26.04.1`), keeping the same verified set while
making the build independent of PPA retention.

On 2026-09-22 the pins moved to the fixed 09-21 core
`202609210241+6e93fd642e~189~ubuntu26.04.1` and symbols
`202609211218+422f3fe0e~12~ubuntu26.04.1` (footprints unchanged). The 09-21
build contains the `7e4fac2d` revert; `kicad-cli sch erc` and the docker
integration tests were verified passing on the built image before the update.
The librarian + SHA-256 mechanism stays in place so the build does not depend
on PPA retention.

On 2026-09-23 the pins moved to the 09-23 core
`202609230242+3f88267300~189~ubuntu26.04.1`, symbols
`202609221218+1565b6644~12~ubuntu26.04.1`, and footprints
`202609222017+55d9dd1a3~14~ubuntu26.04.1`. The `_cvpcb.kiface` ERC failure was
re-tested on the built image: `kicad-cli sch erc` and the docker integration
tests pass, so the update was adopted. The librarian + SHA-256 mechanism stays
in place.

Later on 2026-09-23 the symbols pin moved to the 09-23 symbols build
`202609231218+2ad44fc37~12~ubuntu26.04.1` (core and footprints unchanged;
the PPA dropped the previous symbols build once the newer one published).
The `_cvpcb.kiface` ERC failure was re-tested on a minimal image built with
the updated symbol set: `kicad-cli sch erc` on
`fixtures/smoke-board/board.kicad_sch` returns a clean report
(`kicad_version 10.99.0`, no violations), so the update was adopted. The
librarian + SHA-256 mechanism stays in place.

On 2026-09-25 the pins moved to the 09-25 core
`202609250241+83b5faf3d5~189~ubuntu26.04.1` and symbols
`202609251227+151fb6a8c~12~ubuntu26.04.1` (footprints unchanged), and the
CERN submodule moved to `4fc6742b43f7b8d59f48c80de7c424fe7841b40b`
("Update KiCad libraries", 2026-09-25 01:14 UTC). The `_cvpcb.kiface` ERC
failure was re-tested on a minimal image built with the new core and
symbol set: `kicad-cli sch erc` on `fixtures/smoke-board/board.kicad_sch`
returns a clean report (`kicad_version 10.99.0`, no violations, no
`undefined symbol` crash), so the update was adopted. The librarian +
SHA-256 mechanism stays in place.

## Sockets and permissions

Pass a filesystem path such as `/tmp/circuit-smoke.sock` to the server's
`--socket`. Pass `ipc:///tmp/circuit-smoke.sock` to the client. Run the image as
non-root and make `$HOME` and `$HOME/.config/kicad` writable.

## Vision lane diagnostics

`python3 -m circuit.doctor` reports the best available vision lane as
`vision=<lane>`: `model` (vision-capable conversation model configured),
`profile` (a dedicated vision agent profile), `materialize-only`
(intake images can be materialized but no vision reader is set up), or
`none`. The check is warn-level: `none` emits `status: "warn"` and never
fails the diagnostic; vision stays advisory (ADR-0020). Available
rasterizers (`pdftoppm`, `rsvg-convert` — poppler-utils / librsvg2-bin,
ADR-0019) are listed in the detail line.

Model capability matrix observed on the deployment environment:

| Agent profile | Model | Vision |
| --- | --- | --- |
| `default` | kimi-k2.6 | no |
| `kimi-k3-vision` | kimi-k3 | yes |

Canvas guidance: for image-heavy sessions (sketch/photo intake, render
review) prefer starting the conversation on the `kimi-k3-vision` agent
profile; for a mid-session lane, use the `switch_llm` pattern from
ADR-0017 (`subagent_vision` model parameter). Per-profile API keys are
scoped via the provider-backed secrets mechanism documented in
"Canvas profile scoping" — the same profile selection keeps the
session-scoped key bound to the right provider lane.

With P5 the phased vision-deepening plan is fully implemented; ADR-0016
through ADR-0020 are the normative records (the research plan document
was removed).

## Container hardening

Three layers were adopted after a comparative evaluation of Lynis,
`docker build --check`, Trivy, Grype, Dockle, and hadolint:

- **Dockerfile lint** (`dockerfile-lint` job in `ci.yml`): hadolint
  v2.15.1 via `hadolint-action` v3.5.0 plus `docker build --check`
  (BuildKit built-in). `.hadolint.yaml` allows only docker.io and
  ghcr.io registries and waives DL3008 (exact deb pins rot when archives
  drop them; downloaded tools are already version+sha256 pinned). The
  `circuit` account needs no DL3066 waiver — the Dockerfile declares no
  `USER`, callers pass `--user circuit` at run time.
- **Image scan on publish** (`publish-circuit-images.yml`): Trivy
  v0.75.0 via `trivy-action` v0.36.0 scans each pushed digest —
  `circuit-tools` and `circuit-server` — for CRITICAL/HIGH fixable
  vulnerabilities, secrets, and misconfiguration, gated (`exit-code 1`),
  with SARIF uploaded to code scanning (`category:
  trivy-circuit-tools` / `trivy-circuit-server`) and a full JSON report
  as an artifact per image. The action is SHA-pinned and `version:` is
  explicit — the March 2026 Trivy supply-chain compromise made both
  non-negotiable.
- **Weekly audit** (`container-audit.yml`, Mondays 03:22 UTC): pulls the
  pinned digests from `docker/image-digests.json`, re-scans with a fresh
  vulnerability DB (new CVEs against the frozen images), runs the Docker
  CIS compliance report on both images, runs an informational in-image
  Lynis 3.1.7 audit against the tools image, aggregates
  `container-hardening.json` (artifact), and edits/creates a "Container
  hardening report" issue. The issue closes automatically when fixable
  HIGH/CRITICAL findings reach zero. The Lynis Hardening Index is
  recorded as a trend metric only — its denominator shifts with
  container-skipped tests, so it never gates. The Lynis clone pins tag
  3.1.7 and verifies the resolved commit
  (`2e99f92265760b73fd6b139868eb8d4116624030`).

Not adopted, with reasons: `lynis audit dockerfile` (~6 greps, frozen
since 2018, subset of hadolint, hardening index always 1);
Dockle (v0.4.15 stale; its CIS-derived checks are covered by Trivy's
`--compliance docker-cis` report); Grype (equivalent for the SBOM path,
kept as fallback); checkov (redundant third linter); `cisofy/lynis`
Docker image (does not exist — Lynis runs from a pinned git clone);
non-root USER enforcement and HEALTHCHECK enforcement (CI tools images —
deferred policy decisions).

Changelog evaluation for the adopted pins is in the introducing PR.
Suppressions: `.hadolint.yaml` waivers above; `.trivyignore` holds
time-boxed finding IDs — entries must carry an `exp:` date and a
rationale line here when added.

The weekly audit runs Lynis as container root (`--user 0`) with the
committed `docker/lynis-container.prf` profile, which skips tests that
are inapplicable inside a container (kernel/systemd/mounts/storage/
network/PAM/accounting are governed by the runtime flags below, not the
image fs). The profile turns the Hardening Index into an image-actionable
trend metric; remaining suggestions are fixed in the Dockerfile
(`UMASK 027` in login.defs, Lynis AUTH-9328 — `circuit-server` inherits
it because it layers on `circuit-tools`) or silenced only with a
documented reason. Because the tightened umask makes Lynis write its
report and log 0640 root-owned, the audit step `chmod 644`s both files
so the runner-side grep can read the index.

`circuit_launcher.py` applies the runtime-hardening flags the container
profile defers to: `--network none`, `--user uid:gid`,
`--cap-drop ALL`, `--security-opt no-new-privileges`. A `--read-only`
root filesystem stays an optional hardening for callers that supply
tmpfs for tools that need scratch space.

### Publish-gate findings and server repackage

Enumerating the first gate run against the published digests
(2026-10-03) surfaced three classes of findings:

- `circuit-tools` carries **no pip payload** (system apt python3 +
  `uv pip install --system`; verified `python3 -m pip` fails, no
  ensurepip wheel, no pip dpkg package) and its only fixable HIGHs are
  five jackson CVEs inside the sha256-pinned `freerouting-2.4.1.jar`
  fat jar. 2.4.1 is the latest upstream release — no fixed jar exists,
  so those five IDs are `.trivyignore` waivers expiring 2027-01-03.
- `circuit-server` is assembled by the upstream
  `sdk:openhands-agent-server/1.50.1` build on top of the tools image.
  It shipped an unused pip payload in two places — the uv-managed
  CPython's `site-packages/pip` + `ensurepip` bundle, and the
  `.venv`'s own `pip` — whose vendored copies produced the
  msgpack/setuptools/urllib3-vendored findings (the same class sim
  hit). A repackage layer (`docker/circuit-server-strip.Dockerfile`,
  run as a buildx step between "Build and publish server" and the
  digest resolution) removes pip from both trees plus the dead
  `/root/.cache/uv`; the locked digest then binds to the stripped
  image. `python3 -m pip` fails and `openhands.agent_server` still
  imports in the repackaged image.
- The remaining ~95 circuit-server findings are upstream-borne and not
  fixable in-repo: SDK-`.venv` packages resolved against upstream's
  lock (our `uv.lock` already pins the fixed urllib3 2.8.0 /
  pypdf 6.19.0 / jaraco-context 6.1.2), the `nodejs_wheel` vendored
  `node_modules` tree, and the bundled Docker CLI plugins. They carry
  `.trivyignore` waivers expiring 2027-01-03; the real fix is the
  `openhands-sdk` 1.51.0 bump tracked in
  `scripts/dependency_update_deferrals.json` — after it lands, re-scan
  and drop the cleared waivers. Waivers are per-CVE, so any *new*
  finding still fails the gate.
- 2026-10-29: the refreshed Trivy DB flagged newly fixable SDK `.venv`
  packages on `circuit-server` — litellm 1.93.0 (CVE-2026-114612),
  pillow 12.3.0, pypdf 6.14.2, aiohttp 3.14.3, Authlib 1.6.12, oauthlib
  3.3.1, dnspython 2.8.0, virtualenv 20.36.1 and filelock 3.20.3. The
  publish workflow now re-resolves each in the cloned SDK `uv.lock`
  before the `uv sync --frozen` server build (extending the fsspec
  patch pattern); litellm needed the SDK's `==1.93.0` workspace pin and
  its `exclude-newer-package` cutoff relaxed to `>=1.104,<1.106` —
  still below the documented mcp-2 boundary. On the tools side the
  circuit lock moves pillow to 13.0.0 and filelock to 4.2.4 via
  `override-dependencies` (litellm>=1.104 caps `filelock<4.0`).
  Unfixable vendored copies — undici inside the nodejs_wheel/acp-node/
  openvscode-server npm trees (CVE-2026-109383/109829/109869/87018; npm
  12.2.1 still vendors 6.29.0) and msgpack 1.1.2 inside the managed
  CPython's ensurepip wheel (CVE-2026-114613) — join `.trivyignore`
  with `exp:2027-01-28` and re-verify on the next SDK bump.
- The first publish after that fix surfaced six `DS-0029`
  misconfigurations (`apt-get` without `--no-install-recommends`) on
  the Dockerfiles shipped as package resources inside the upstream
  agent-server build
  (`/agent-server/.venv/.../openhands/agent_server/docker/` and
  `/agent-server/openhands-agent-server/`). They are upstream's
  nested-workspace build templates — not the recipe of the published
  image — and agent-server reads them at runtime, so they cannot be
  stripped; the ID is waived through 2027-01-03 and re-evaluated on the
  same SDK bump.

### CIS baseline

The Trivy CIS compliance scan reports `DS-0002` (image runs as root) and
`DS-0026` (no `HEALTHCHECK`) on every tools image. Both are waived with
`exp:` entries in `.trivyignore`: these are CI build/tool containers, not
deployed services — workflows that need a non-root UID already run the
image with `docker run --user`, and batch tooling has no health endpoint
to probe. The waivers renew or get re-fixed by Dockerfile changes when
they lapse.

## CI runner network auditing

CI and image-publishing jobs use `step-security/harden-runner` in audit-only mode. It observes network egress without blocking requests; per-run insights are available in the GitHub Actions job summary.


## Python canary promotion policy

The `3.15` canary leg in `ci.yml` is advisory: step-level
`continue-on-error` converts its failure into a `::warning::` signal so a
forward-incompatible interpreter never blocks the gate chain. Promote it
to a required matrix leg only when all of these hold:

1. The interpreter is a stable release — release candidates and earlier
   pre-releases stay advisory.
2. Every required dependency publishes wheels carrying the new ABI tag.
   The blockers seen so far are `cadquery-ocp-novtk` (no `cp315` wheels)
   and PyO3-based transitive pins such as `fastuuid` via the OpenHands
   SDK. The leg detects the landing itself: it goes green once wheels
   exist.
3. Three consecutive green runs on main — weekly or push-triggered runs
   with no canary `::warning::` in their logs.

Promotion moves `3.15` into the required version list and drops the
`continue-on-error`/`::warning::` reporting step; record the adoption in
`docs/dependency-updates.md` where that file exists, otherwise in this
section. A regression after promotion is handled like any main CI
failure — the leg does not silently revert to advisory.

## Settings-level posture (recorded decisions)

Configure the following in repository Settings rather than in workflows:

- Require code-owner review in the `main` ruleset. A PR that changes paths
  covered by `.github/CODEOWNERS`, including workflows and their release
  validators, waits for approval from `@uist1idrju3i`. Auto-merge waits
  for required checks and any required review. The owner's ruleset bypass
  applies only to pull requests; bots have no bypass.
- The Dependency graph must stay enabled for `dependency-review.yml` to
  evaluate pull requests.
- `release.yml` runs only on a human-created stable tag. To rehearse the
  image gates without publishing, dispatch `publish-circuit-images.yml`
  with `dry_run=true`; this does not create a release candidate.


- 2026-11-21: Dependency sweep. sdk/tools `==1.62.0` -> `==1.63.1`, uv `==0.13.8`
  -> `==0.13.9`, harden-runner v2.23.0, setup-uv v10.4.0, codeql-action
  v4.39.4, dependency-review-action v5.0.1, scorecard-action v2.6.0, kicad-nightly 202611201144 + symbols 202611200121, CERN libs f793f03a, publish litellm needle `==1.108.3`.
  Full changelog review:
  [SDK v1.63.1 feature evaluation](research/sdk-v1.63.1-feature-evaluation.md).

## Dependency update sweep procedure

When sweeping dependencies to latest releases:

1. Refresh `EXPECTED` hashes from the repo's actual canonical files
   (`sha256sum`); never copy a value from another repo.
2. Regenerate every lockfile (`uv.lock` plus language-specific locks).
3. Grep the whole repo for the previous version literals to catch a
   second hardcoded copy outside the checker's covered files.
4. Verify heavyweight pins end-to-end (download the artifact and run it);
   "latest" is not always adoptable.
5. Newly fixable Debian CVEs can land between PR CI and the publish
   gate; done means post-merge publish and CI runs are green.

- 2026-10-29: Added a `pull_request`
  dry-run rehearsal to `publish-circuit-images.yml` and
  `scripts/trivy_gate_triage.py`. Extended the dependency checker with
  SDK lock checks: `sdk-litellm-pin` detects a changed upstream litellm
  constraint shape (the publish Re-resolve needles may be stale) and
  `sdk-lock-resolution` flags when the upstream uv.lock already fixes
  every floored package so the step can be reduced or dropped.
- 2026-10-29: Added `scripts/lint_workflows_local.sh`, which runs
  the same pinned actionlint + zizmor checks as workflow-lint.yml locally
  before pushing workflow edits.
- 2026-10-29: Added a `CVE-2026-102554` waiver (exp 2027-01-28) for guava
  33.6.0-jre shaded inside `freerouting-2.5.0.jar`; upstream has no fixed
  release (verified `freerouting/freerouting` latest = v2.5.0), so the
  finding is unfixable-vendored like the existing jackson waivers.

- 2026-11-29: Dependency sweep. sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9`
  -> `==0.13.10`, zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.5,
  anchore/sbom-action v0.24.4 where used. Repo-specific updates: KiCad nightly 202611201144+4f26951493 -> 202611281141+54914b100d; footprints 202611021521+a0dcd398e -> 202611280822+359d578ab; symbols 202611200121+2f6414dda -> 202611250806+eaf473e70; CERN libraries f793f03a -> 0cc9c655.
  Full changelog review:
  [SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).

- 2026-11-30: Dependency sweep. sdk/tools `==1.64.1` -> `==1.65.0`;
  Python lockfiles regenerated with current compatible transitive versions.
  Full changelog review:
  [SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

- 2026-12-10: Dependency sweep. sdk/tools `==1.66.0` -> `==1.67.0`,
  codeql-action v4.39.5 -> v4.39.6; Python lockfiles regenerated without a
  broad transitive upgrade. Repo-specific updates: KiCad nightly 202612051136+27bc615206 -> 202612080411+3092c2044b; symbols 202612060337+e4491249c -> 202612070328+63659d974; CERN libraries b216eac5 -> f228c7d4; Ubuntu 27.04 deferred; the fixed cross-spawn Trivy deferral was retired.
  Full changelog review:
  [SDK v1.67.0 feature evaluation](research/sdk-v1.67.0-feature-evaluation.md).

- 2026-12-27: Dependency sweep. `cadquery-ocp-novtk` `8.0.1.1.0` -> `8.0.1.2.0` (unblocks resolution after `cadquery-ocp-proxy==8.0.1.1.0` was yanked on PyPI for license fixes), KiCad nightly `202612252254+f1071ac573` -> `202612261626+1ed62b5336` (30 commits: IPC API `CheckItemCollisions` messages/handler, DRC exclusion restoration fix, microvia stack cleanup, PADS importer fixes; no `kicad-cli` JSON verdict schema change, and IPC collision API is not adopted because deterministic DRC remains `kicad-cli`-only), CERN KiCad libraries `00dd6458` -> `8c717fcf` (1 commit: routine library refresh, license/provenance unchanged), and `uv.lock` transitive maintenance updates (`caio` `1.0.0` -> `1.0.1` riscv64 wheels, `json-repair` `0.64.10` -> `0.64.11` regex/parser bugfixes, `pypdfium2` `5.16.0` -> `5.16.1` portable-build fix, `python-dotenv` `1.2.4` -> `1.2.5` Python 3.15 support & `.env` error-handling fixes, `regex` `2026.12.25` -> `2026.12.28` wheel build & partial-group-repeat fix, `sse-starlette` `4.0.2` -> `4.0.3` docs/CI maintenance; no new runtime APIs adopted). The dependency checker reports zero non-deferred outdated or unknown rows.

- 2026-12-26: Dependency sweep. mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
  Repo-specific updates: KiCad nightly `202612170639+57cae348e7` -> `202612241626+984d9ebb91`, footprints `202612031745+eccfd9e53` -> `202612230713+a2aff25252`, symbols `202612070328+63659d974` -> `202612250021+376356ea0`, and CERN libraries `784193a8` -> `0bcf4896`.

- 2026-12-18: Dependency sweep. sdk/tools `==1.67.0` -> `==1.73.1`,
  uv `==0.13.13` -> `==0.14.0`, pytest-xdist `3.8.0` -> `3.9.0`,
  ruff `0.17.6` -> `0.17.8`, and codeql-action v4.39.6 -> v4.39.7.
  Python lockfiles were regenerated with uv 0.14.0, including checker-visible
  transitive maintenance updates; cadquery-ocp-proxy follows cadquery-ocp-novtk
  as a version-tracking shim with no independent API.
  The dependency checker now parses uv dry-run update lines from stderr as well
  as stdout because uv 0.14.0 emits those lines on stderr; this keeps the
  transitive-drift surface exhaustive.
  GitHub release lookups for Docker ARG and workflow-download pins now enumerate
  stable git tags instead of calling the rate-limited release API.
  Full shared changelog review:
  [SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).
  Repo-specific updates: KiCad nightly `202612080411+3092c2044b` ->
  `202612170639+57cae348e7`, Semeru JRE `27.0.1.0` -> `27.0.1.10`, CERN
  libraries `f228c7d4` -> `784193a8`, pdfplumber `0.11.10` -> `0.11.11`, and
  cadquery-ocp-novtk `8.0.1.0.0` -> `8.0.1.1.0` (with cadquery-ocp-proxy
  tracking the same version). Datasheet extraction provenance coverage now
  reads the installed pdfplumber version instead of repeating a literal pin.
  The new nightly reports `kicad-cli` `11.0.0`; build, doctor, metadata, and
  image integration probes now validate the semantic version shape rather than
  repeating a second hard-coded major/minor expectation. The KiCad GitLab compare
  (466 commits, 821 files) was reviewed; relevant changes include creepage
  correctness/performance, zone ordering/fill fixes, faster XML netlist
  export, BOM whitespace normalization, importer/exporter fixes, schematic
  stability fixes, and editor/API maintenance. No `kicad-cli` JSON verdict
  contract change is adopted; ERC/DRC remain based solely on `kicad-cli`
  JSON. The new platform-specific KiCad action entrypoints are editor plugin
  metadata and are not used. CERN library review covered nine update commits
  and 63 changed files: added fuse/fastener/QFN/Samtec footprints, fuse and
  logic symbols, corrections to existing footprints/symbols, and regenerated
  conversion logs; provenance and licensing are unchanged. pdfplumber 0.11.11
  improves AcroForm rendering through PDFium and wrapped exception messages
  and raises Pillow/pypdfium2 floors; the visual-debugging word extractor
  arguments are not needed. cadquery-ocp-novtk 8.0.1.1.0 is the newest
  published wheel and fixes the OCP 7.9.3 regression; upstream OCP 8.0.1.2
  has no corresponding `cadquery-ocp-novtk` wheel, so it is not adoptable yet.
  Semeru remains a runtime-only hash-pinned update with no flag changes.

2026-12-18 publish-gate follow-up: the refreshed Trivy DB reports
CVE-2026-97044/97047/97048/97049/97050/97053 in Ubuntu's `/usr/bin/pebble`
binary (stdlib v1.27.3; fixed upstream in Go 1.27.5). The Ubuntu archive has
not rebuilt pebble with the fixed toolchain, so the IDs are waived to
2027-03-18 and re-verified on the next ubuntu:26.04 base-digest bump.

2026-12-18 publish-cache hardening: the tools-image publish build now passes a
per-run `SECURITY_UPDATE_CACHE_BUSTER` build argument and the Dockerfile uses it
in the final apt security-refresh layer. This preserves cache reuse for heavy
toolchain/dependency layers while preventing a stale cached apt layer from
hiding security fixes that were published after the pinned base digest. Local
builds keep the deterministic `local` default. KiCad nightly packages are held
and their exact Debian versions are re-verified after that refresh so archive
upgrades cannot replace the sha256-verified nightly pin.
