# Dependency sweep evaluation — 2026-12-26

Scope: all dependency surfaces reported by this repository's
`scripts/check_dependency_updates.py`. The lockfile was regenerated with the
pinned uv 0.14.0, heavyweight external artifacts were downloaded and hash
verified where applicable, and the checker was rerun after the edits with
zero non-deferred outdated rows and zero fetch failures.

## Common MCP and Python evaluation

### mcp / mcp-types 2.3.0 -> 2.4.1

The complete 2.4.0 and 2.4.1 release notes were reviewed.

2.4.0 adds a batteries-included client OAuth API, provisional Agent Skills
support, public protocol-extension points, typed middleware, richer client
and server controls, faster bounded validation, stricter Host/Origin
validation, OAuth interoperability fixes, and dedicated transport-error
subclasses. Compatibility changes include requiring Python 3.11+ (3.10 is
dropped), compact JSON serialization for non-string structured content,
changed protocol/error behavior in several HTTP paths, cancellation of
Streamable HTTP sessions when the client context closes, and new
deprecation warnings.

The plugins already require Python 3.12+ and expose deterministic local
stdio MCP tools. The OAuth client, Skills extension, custom protocol
extension API, and middleware are not adopted: authentication and skill
installation belong to the OpenHands/AgentCanvas host boundary, and adding
parallel extension machinery would conflict with the repository rule to
delegate agent infrastructure to the OpenHands SDK. Dedicated transport
error subclasses are useful but no current stdio server path retries remote
HTTP sessions, so there is no call-site to migrate. The validation,
serialization, Host/Origin, and error-handling hardening is adopted
implicitly through the runtime update. The existing explicit JSON-schema
input validation remains necessary because it is a repository invariant.

2.4.1 additionally bounds nested JSON decoding before Pydantic validation,
bounds multi-select elicitation lists, truncates formatted Rich log
messages, and disables expensive keyword highlighting. These are
denial-of-service hardening fixes and are adopted without invocation
changes.

### step-security/harden-runner v2.24.0 -> v2.24.1

The release notes were reviewed. v2.24.1 suppresses enterprise-tier
diagnostic logs in post-job output for public repositories, enables file
monitoring on supported third-party Linux runners, and updates seven
dependencies for security vulnerabilities. The repositories run audit mode
on GitHub-hosted Linux runners; no workflow egress policy or enterprise
feature changes. The security dependency refresh is adopted as a SHA and
comment pin update across the family, and the canonical shared-workflow
hashes were refreshed from each repository's actual files.

### Transitive Python maintenance updates

The remaining `uv.lock` moves were reviewed as maintenance updates from
upstream changelogs/release metadata. They are transitive support libraries
of the OpenHands SDK/MCP/tooling chain rather than direct product APIs. No
repository feature is adopted from them; adoption is limited to the tested
lock refresh.

| Package(s) | Move | Evaluation |
| --- | --- | --- |
| authlib | 1.9.12 -> 1.10.0 | Authentication-library maintenance pulled by the SDK chain; no direct use. |
| boto3 / botocore / s3transfer | 1.45.3 -> 1.45.8 / 0.19.4 -> 0.19.5 | AWS service-model and transfer fixes; no direct use. |
| cyclopts | 5.8.0 -> 5.10.0 | CLI support-library maintenance; no direct use. |
| fakeredis | 2.41.0 -> 2.42.0 | Test-support compatibility fixes; no product API. |
| fastmcp / fastmcp-slim | 4.2.10 -> 4.2.11 | MCP-stack alignment fixes consumed through OpenHands. |
| filelock | 4.6.2 -> 4.7.0 | Locking maintenance; no direct use. |
| griffelib | 2.4.1 -> 2.5.0 | Static-analysis support-library maintenance. |
| httpx2 / httpcore2 / hyperframe | 2.18.1 -> 2.18.2 / 6.1.0 -> 6.2.1 | HTTP transport/framing correctness fixes. |
| litellm | 1.108.33 -> 1.108.35 | Constraint-limited provider metadata/runtime fixes; newer PyPI lines remain outside the OpenHands SDK constraint. |
| posthog | 8.17.12 -> 8.20.1 | Telemetry dependency maintenance inside the SDK chain; no configuration change. |
| protobuf | 7.37.0 -> 7.37.1 | Binary/runtime patch. |
| pygments | 2.21.0 -> 2.21.1 | Lexer/display patch. |
| pypdf / pypdfium2 | 7.4.1 -> 7.4.2 / 5.15.2 -> 5.16.0 where present | PDF parsing/rendering maintenance. |
| python-multipart | 0.0.36 -> 0.0.37 | Multipart parser patch. |
| regex | 2026.12.10 -> 2026.12.25 | Regex engine maintenance. |
| reportlab | 5.1.3 -> 5.2.0 | PDF-generation maintenance. |
| rpds-py | 2026.9.1 -> 2026.12.2 | Persistent data-structure backend maintenance. |
| soupsieve | 4.1.5 -> 4.1.6 | CSS selector patch. |
| sse-starlette | 4.0.1 -> 4.0.2 | SSE compatibility patch. |
| starlette | 1.10.0 -> 1.11.2 | Web-framework maintenance consumed transitively. |

## Repository-specific evaluation: KiCad nightly and CERN libraries

The KiCad GitLab compare `57cae348e7..984d9ebb91` (247 commits, 722 files)
was reviewed. Relevant changes include schematic drag/group and variant or
bus-alias fixes, board expression/property-unit correctness, zone ordering
and nested-fill DRC fixes, router crash and differential-pair fixes,
drill/backdrill output improvements, importer robustness fixes, template
handling fixes, and editor/UI maintenance. `bom: undo deprecation of
--include-excluded-from-bom` was evaluated but not adopted because this
repository's gates consume `kicad-cli` JSON output rather than BOM command
flags. No change is made to the invariant that ERC/DRC verdicts come only
from `kicad-cli` JSON. The exact Ubuntu 26.04 `.deb` artifacts were
downloaded and SHA-256 verified before pinning.

The CERN KiCad library range `784193a8..0bcf4896` covers seven upstream
update commits. The diff adds or corrects fuse, QFN, Siemens, Samtec,
Phoenix, connector, DC/DC-converter and switch symbols/footprints and
regenerates the SQLite index/conversion logs. Provenance, license, and the
submodule boundary are unchanged; no local library file is copied or edited.

## Follow-up server-image dependency evaluation: code-server, npm bundles, and docutils

The expired bundled-Node waivers were re-evaluated against the complete
code-server 4.150.0 and 4.151.0 release notes and the actual Linux archives.
code-server 4.150.0 is only the Code 1.150.0 refresh. code-server 4.151.0
updates to Code 1.151.0, treats malformed session cookies as invalid instead
of failing requests, rejects argon2 parameter mismatches for plain-text
password login, and derives the cookie `Secure` attribute from forwarding
headers. These behavior changes are adopted automatically; the publish path
does not operate a reverse-proxy login configuration requiring a repo-local
migration.

The sha256-verified code-server 4.151.0 archive carries ws 8.23.1 in the VS
Code payload and 8.23.0 in the outer payload, tar 7.5.24, undici 7.30.5, and
Node 24.22.3. That clears the former ws 8.21.0 deferral and the tar advisory
fixed in the 7.x line. The workflow replaces SDK v1.73.1's default
code-server 4.149.0 pin with 4.151.0 and verifies both Linux archive hashes.

The nodejs-wheel npm copy still vendors tar 7.5.16 and
http-cache-semantics 4.2.0. tar 8 was evaluated and rejected as an in-place
replacement because it removes the callback and Node-stream APIs used by npm
and pacote. The repackage layer therefore adopts tar 7.5.24, the latest
compatible 7.x release, and http-cache-semantics 4.3.0 from sha256-verified
npm registry tarballs. Only the v8-only tar residue remains waived through
2027-01-23.

The SDK lock re-resolution was tested against a clean v1.73.1 clone. Adding
docutils resolves docutils 0.22.2 to 0.23.2 while also resolving fsspec
2026.9.0, pypdf 7.4.1, aiohttp 3.14.5, oauthlib 4.0.1, and dnspython 2.9.2
without changing the repository's own runtime lock. The dependency checker
now tracks the npm repatch pins, the workflow code-server replacement pin,
and the docutils floor.

## Follow-up evaluation: KiCad nightly 202612252254 and CERN libraries 00dd6458

The KiCad GitLab compare `984d9ebb91..f1071ac573` (67 commits, 168 files)
was reviewed. The largest upstream feature thread is support for file-less
hierarchical sheets across the schematic editor, connectivity, copy/paste,
sheet properties, hierarchy listings, pin editing, and the new ERC engine;
the ERC change deliberately skips file-less child sheets in hierarchical
label checks rather than weakening existing file-backed checks. Other
adopted correctness fixes include UTF-8 decoding for DRC rule files and the
DRC rule lexer, closed-polygon normalization without dropping collapsed
polygons, schematic hierarchy scanning/path-key hardening, crash fixes for
Select All and zero-sized rounded rectangles, preservation of pad/pin and
pre-edit state, stackup total-thickness and complete custom-pad shape API
fields, live-document job handling, and raytrace/material-boundary fixes.
No repository migration is required: this repository consumes ERC/DRC through
`kicad-cli` JSON and does not implement the new GUI file-less-sheet workflow
or the additive board API fields. The exact Ubuntu 26.04 `.deb` artifact was
downloaded and SHA-256 verified as
`bf6ae312609c7447f51202322602b61449604d8d904ff590f52493a006afac17` before
pinning.

The CERN KiCad library update `0bcf4896..00dd6458` is one automated library
bot regeneration. Its `CHECKSUMS` entries are exactly the same 9,533 lines
after sorting; the conversion logs are reordered and gain one upstream
lock-file warning. No symbol, footprint, 3D model, license, or provenance
content changed, so adoption is pin currency only.
