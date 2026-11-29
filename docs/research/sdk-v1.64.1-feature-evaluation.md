# OpenHands SDK v1.64.1 feature evaluation (circuit)

Scope: `openhands-sdk` and `openhands-tools` move from 1.63.1 to 1.64.1
(upstream releases `v1.64.0` and `v1.64.1`). The complete upstream release
notes and compare ranges `v1.63.1..v1.64.1` were reviewed. In the same
dependency sweep uv moves 0.13.9 to 0.13.10, zizmor 1.32.0 to 1.33.1,
github/codeql-action v4.39.4 to v4.39.5, anchore/sbom-action v0.24.3 to
v0.24.4 where used, and the Python lockfile is regenerated with current
transitive versions. Repo-specific candidates: KiCad nightly 202611201144+4f26951493 -> 202611281141+54914b100d; footprints 202611021521+a0dcd398e -> 202611280822+359d578ab; symbols 202611200121+2f6414dda -> 202611250806+eaf473e70; CERN libraries f793f03a -> 0cc9c655.

Primary sources:
[v1.64.0 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.64.0),
[v1.64.1 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.64.1),
[upstream compare](https://github.com/OpenHands/software-agent-sdk/compare/v1.63.1...v1.64.1),
[uv 0.13.10 release](https://github.com/astral-sh/uv/releases/tag/0.13.10),
[zizmor v1.33.0](https://github.com/zizmorcore/zizmor/releases/tag/v1.33.0),
[zizmor v1.33.1](https://github.com/zizmorcore/zizmor/releases/tag/v1.33.1),
[codeql-action v4.39.5](https://github.com/github/codeql-action/releases/tag/v4.39.5),
[sbom-action v0.24.4](https://github.com/anchore/sbom-action/releases/tag/v0.24.4),
[packaging 26.4](https://github.com/pypa/packaging/releases/tag/26.4),
[pydantic v2.14.4](https://github.com/pydantic/pydantic/releases/tag/v2.14.4),
[ruff 0.17.6](https://github.com/astral-sh/ruff/releases/tag/0.17.6),
[Hypothesis changelog](https://hypothesis.readthedocs.io/en/latest/changelog.html).

## SDK 1.63.1 -> 1.64.0

| Upstream change | Decision | Evaluation |
| --- | --- | --- |
| Route task classifier through RouterLLM routes (#6943) | adopted implicitly | Improves model routing in the shared task/classifier path used by delegated plugin agents; no plugin configuration key is required. |
| agent-server projects API, coordinator tools, board groups and artifacts (#6602), project board judge/user flow (#7038), project PR recording (#6922) | available, not adopted | These are agent-server project-management surfaces. VibeBB plugins do not self-host or configure the agent-server projects API; no plugin workflow references project boards. |
| fastmcp 4.1.8 -> 4.2.0 and routine dependency churn | adopted implicitly | Transitive compatibility updates arrive through the SDK lock; the repo's stdio MCP boundary is covered by plugin-load smoke. |
| Verified-model list additions | noted | Model profiles remain user-configured; no VibeBB default changes. |
| Honor explicit turn continuation in Chat Completions and Responses (#7067) and clarify continuation of authorized work (#7068) | adopted implicitly | Improves long-running agent continuation behavior upstream of plugin sessions. |
| Opt-in native Google Antigravity ACP provider (#6633) | available, not adopted | It is opt-in ACP infrastructure, not an OpenHands plugin dependency; VibeBB does not configure that provider. |
| ACP resume/process-group fixes (#5095, #4909) | adopted implicitly | Lifecycle correctness fixes in the shared layer. |
| Isolate unreadable conversations in history (#7080), durable event-file renames (#7081), state-lock waiter fix (#6933) | adopted implicitly | Resume/history robustness fixes relevant to long-running plugin sessions; no code change needed. |
| Terminal tmux prompt-after-clear fix (#7096) and browser/tool stability fixes | adopted implicitly | Tool-layer reliability fixes. |
| Prompt cleanup for stale project-worker troubleshooting edit (#7095) | adopted implicitly | Prompt-only upstream correction. |

## SDK 1.64.0 -> 1.64.1

| Upstream change | Decision | Evaluation |
| --- | --- | --- |
| agent-server Debian snapshot advance for chromium, krb5 and linux-libc-dev security fixes (#7078) | adopted implicitly | Security maintenance in the upstream server image build inputs. |
| Keep the agent-server idle timer fresh during active runs and cover cancellation heartbeat (#7105, #7123) | adopted implicitly | Prevents active plugin sessions from looking idle. |
| Post full webhook batches off the event publish path (#5972) | adopted implicitly | Server event-delivery correctness; no plugin action. |
| Accept a `Path` working_dir for remote workspaces (#6674) | adopted implicitly | SDK ergonomics fix; no call-site change required here. |
| Declare authlib as a dependency (#7140) | adopted | The missing dependency declaration is fixed upstream. In the upstream SDK 1.64.1 `uv.lock` (not necessarily this repository's resolved application lock), authlib 1.9.5, pillow 13.0.0, virtualenv 21.15.6, and filelock 4.2.11 are already above the publish-gate fix floors. In circuit/mech publish workflows the SDK re-resolve step is therefore reduced to the still-vulnerable fsspec, pypdf, aiohttp, oauthlib, and dnspython pins; the floor assertion still checks all ten packages. |
| boto3/posthog/filelock dependency churn | adopted implicitly | Transitive fixes arrive through the SDK lock. |

## Other family-wide components

| Component | From -> to | Decision | Evaluation |
| --- | --- | --- | --- |
| uv | 0.13.9 -> 0.13.10 | adopted | Security release for GHSA-vjvj-3m3f-fgmm. Lockfile consistency validation and managed CPython updates are compatible with the repos' exact-pin workflow; `uv lock --upgrade` and `--locked` verification are used. |
| zizmor | 1.32.0 -> 1.33.1 | adopted | Adds the dangerous-checkout audit and workflow-lockfile awareness; 1.33.1 fixes expression-valued services parsing. Workflow lint is rerun with the pinned wheel. |
| github/codeql-action | v4.39.4 -> v4.39.5 | adopted | Pin-only update to CodeQL bundle 2.27.6. |
| anchore/sbom-action | v0.24.3 -> v0.24.4 | adopted where used | Syft 1.57.2 and vendored dependency vulnerability remediation; no input change. |
| packaging | 26.3 -> 26.4 | adopted through lock | Drops EOL Python 3.9 and adds marker/version APIs. The dependency checker does not need those APIs; behavior/stricter parsing fixes are accepted. |
| pydantic | lock drift -> 2.14.4 | adopted through lock | jiter memory fix plus JSON Schema/validation fixes; no model change. |
| ruff | 0.17.5/lock -> 0.17.6 | adopted | Lint bug fixes and performance improvements; no configuration change. |
| hypothesis | 6.170.17 -> 6.170.24 | adopted through lock where used | Performance improvements and correct debugger-exit behavior; no test change. |

## Repo-specific evaluation

the complete 226-commit KiCad compare was reviewed at commit-title level (`dependency-research/kicad-commit-titles.txt` in the working notes). Relevant upstream work includes stable ordering/UUID selection for DRC report items, API/internal schematic netlisting factoring, schematic loader ownership and parity fixes, symbol-library parent/derived-symbol handling, workspace/team-library features, zone-island connectivity fixes, and many GUI/import stability fixes. The repository consumes ERC/DRC only through pinned `kicad-cli` JSON output; none of the upstream GUI, team-library, or internal API features is a plugin input, so no new feature is adopted in this sweep. CERN is one library-content commit (`0cc9c655 Update KiCad libraries`) whose diff is data-only symbol/footprint regeneration and additions across Analog & Interface, Logic, Resistors, Switches, Transistors, and connector footprint libraries; it remains referenced as a pinned submodule rather than copied or imported.

## Python transitive lock review

`uv lock --upgrade` intentionally refreshed compatible transitive packages rather
than freezing last week's drift. The repository does not import these packages
directly beyond the dependencies already declared in `pyproject.toml`; the SDK
and tool chain own their public integration surface. The significant lock moves
were reviewed as follows:

| Component | From -> to | Decision | Evaluation |
| --- | --- | --- | --- |
| httpx | 0.28.1 -> 0.29.0 | adopted through lock | HTTP transport maintenance under the SDK/litellm boundary; no direct call-site or new client feature is used here. |
| libtmux | 0.62.0 -> 0.70.0 | adopted through lock | Reviewed the 0.63-0.70 changelog entries, including the tmux 3.3a minimum and terminal timeout/error-handling changes. Plugin sessions run through the upstream SDK terminal integration rather than direct tmux configuration. Plugin-load smoke does not start an SDK terminal, so the tmux 3.3a minimum is not a runtime compatibility precondition for these repositories; if an OpenHands runtime enables terminal execution, its host/image provisioning remains responsible for tmux. |
| tree-sitter | 0.26.1 -> 0.27.0 | adopted through lock | Parser runtime maintenance for SDK editing/indexing paths; this repository does not add grammars or parser calls. |
| fastmcp / fastmcp-slim | 4.2.3 -> 4.2.6 | adopted through lock | Reviewed the 4.2.4-4.2.6 patch-line MCP compatibility fixes after the SDK 4.2.0 baseline; plugin-load smoke remains the integration gate. |
| uvicorn / sse-starlette | current lock drift | adopted through lock where resolved | These are HTTP/server transport dependencies of the MCP/SDK dependency graph. VibeBB MCP servers use stdio, so no HTTP transport feature is adopted; patch/security fixes ride the lock. |
| litellm | 1.108.14 -> 1.108.21 | adopted through lock | Patch-line provider/security maintenance; no model profile or router configuration changes. |
| filelock | 4.2.12 -> 4.3.2 | adopted through lock | Locking behavior fixes; no direct repository use. |
| posthog | 8.1.0 -> 8.4.0 | adopted through lock where present | Telemetry dependency of the SDK chain; no VibeBB telemetry feature is enabled or configured. |
| lxml | 6.1.3 -> 6.2.0 | adopted through lock where present | XML parser maintenance; no direct repository use. |
| boto3 / botocore | 1.44.8 -> 1.44.13 | adopted through lock | AWS client patch updates in the SDK chain; no direct repository use. |
| pyobjc family | 13.0 -> 13.1 | adopted through lock | macOS-only locked entries updated as a family; they do not execute in the Ubuntu CI/runtime path. |
| remaining patch/minor drift | various | adopted through lock | Compatible maintenance updates with no new direct imports, feature flags, or behavior-dependent repository code. |

No additional dependency is introduced, and no transitive feature is promoted
into repository code. If upstream later requires an explicit integration, that
must be a separate scoped change with its own tests.

## Non-adoptions and deferrals

- Python 3.15 remains a recorded deferral because the OpenHands SDK dependency chain is not Python-3.15-ready: fastuuid still lacks a cp315-capable release and the resolved litellm 1.108.21 metadata also declares `Requires-Python: <3.15`. The canary leg remains the promotion detector.
- Agent-server projects/board APIs and the Antigravity ACP provider are upstream capabilities but are not wired into this plugin because the plugin distribution does not configure those server-side surfaces.
- The digest locks in `docker/image-digests.json` and plugin `tools-image.json` files are publisher outputs and are not hand-edited in this sweep.
