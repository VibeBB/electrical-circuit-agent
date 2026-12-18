# OpenHands SDK v1.73.1 feature evaluation (circuit)

Scope: `openhands-sdk` and `openhands-tools` move from 1.67.0 to 1.73.1.
The complete upstream release notes for v1.68.0, v1.69.0, v1.70.0, v1.71.1,
v1.72.0, v1.73.0, and v1.73.1 were reviewed, together with the compare range
`v1.67.0..v1.73.1`. There is no v1.71.0 release; v1.71.1 is the next release
after v1.70.0 in the upstream release feed.

Primary sources:
[v1.68.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.68.0),
[v1.69.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.69.0),
[v1.70.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.70.0),
[v1.71.1](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.71.1),
[v1.72.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.72.0),
[v1.73.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.73.0),
[v1.73.1](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.73.1),
[upstream compare](https://github.com/OpenHands/software-agent-sdk/compare/v1.67.0...v1.73.1).

## SDK 1.67.0 -> 1.73.1

| Upstream change | Decision | Evaluation |
| --- | --- | --- |
| ToolShield now reads an agent's flat `mcp_config` (v1.73.1) | adopted implicitly | This directly matches the VibeBB AgentDefinition frontmatter shape. It closes the security-helper gap without requiring a plugin schema change. |
| Conversation secrets win over host environment variables in a plugin `.mcp.json` (v1.73.0) | adopted implicitly | Improves secret scoping. VibeBB `.mcp.json` files do not embed secrets, so no configuration migration is needed. |
| Plugin fetch `LookupSecrets` are redeemed with server webhook headers, and plugin fetch network failures remain retryable (v1.72.0/v1.70.0) | adopted implicitly | Server/plugin reliability hardening. No VibeBB plugin currently depends on a remote plugin-fetch secret flow. |
| `include_security_risk_prediction` and `include_action_summary` opt-outs (v1.73.1) | available, not adopted | The Python `Agent` exposes both booleans, but Markdown `AgentDefinition` does not expose a per-agent switch. Keeping the defaults is also desirable because risk metadata and action summaries support VibeBB's fail-closed review posture. |
| `sandbox_permission_level` on `AgentProfile` (v1.73.0) | available, not adopted | VibeBB task agents use `permission_mode` in AgentDefinitions plus Docker-only domain tools. A separate sandbox permission profile would duplicate policy outside the checked-in plugin contract. |
| Hashed session API keys, explicit `secret_key`, JWT acceptance on server sockets/gateways/canvas sessions, refreshable remote credentials, and init-delivered auth keys (v1.69.0/v1.72.0) | adopted implicitly / server-side | These are operator/server security improvements. They do not change plugin source or secret handling in this repository. |
| Durable trajectory capture, Cloud journal upload, ordered/streamed provider usage, journal preservation, and failed-write recovery (v1.68.0-v1.70.0) | adopted implicitly, no Cloud adoption | Local trajectory correctness improves. VibeBB evidence remains the repository/workspace VRP JSONL chain; no Cloud upload dependency or custom trajectory infrastructure is added. |
| Task tool fails closed on unhandled sub-agent confirmation and inherits the security analyzer (v1.69.0) | adopted implicitly | Directly relevant because VibeBB delegation uses `TaskToolSet`; no delegation contract change is needed. |
| MCP server startup can be retried by a conversation (v1.70.0) | adopted implicitly | Improves resilience for the Docker-backed MCP launchers. It does not relax fail-closed tool or gate behavior. |
| Stop hooks run off the event loop in `arun()`; pause/send-message no longer wait for a running step; full disk is reported as `ConversationRunError` (v1.68.0-v1.70.0) | adopted implicitly | Reliability and termination semantics improve for long-running plugin commands. No hook contract changes. |
| Stored system prompts load when a tool class has disappeared; resume without missing tool modules remains supported (v1.73.0) | adopted implicitly | Important across plugin upgrades; no migration is needed because the plugins do not persist custom tool classes outside the SDK/plugin boundary. |
| ACP transport recovery, stalled initialize retry, cost currency separation, cache/thought-token pricing, and non-duplicated error events (v1.71.1-v1.73.1) | adopted implicitly / not directly consumed | The fixes improve upstream agent-server behavior. VibeBB plugins do not implement ACP clients or cost accounting. |
| Native macOS and Windows app backends, Windows `PATHEXT` ACP resolution, and native macOS terminal fixes (v1.70.0/v1.72.0) | noted, not adopted | VibeBB domain tools are Linux/Docker pinned; no host-native backend is introduced. |
| Conversation reactions and mentions graduated; reactions are always on and react/mention tools are user-picked (v1.70.0/v1.71.1) | noted, not adopted | These are interactive upstream conversation features, not deterministic VibeBB gates or records. No plugin tool list is expanded for them. |
| Explicit conversation archiving and project usage/cost endpoints (v1.69.0/v1.72.0) | noted, not adopted | Project/GUI management is outside the plugin contract. Existing `max_iteration_per_run` and `max_budget_per_run` AgentDefinition controls remain sufficient. |
| Per-conversation default cost budget in `ConversationSettings` (v1.69.0) | available, not adopted | Budgets are already explicit on VibeBB sub-agent definitions where used. A global conversation default could hide cost policy from reviewable plugin assets. |
| Optional turn pickup signaling (v1.68.0) | noted, not adopted | This is an internal conversation/server coordination mechanism, not a plugin hook contract needed by VibeBB. |
| Project summaries/counts, worker reaction forwarding, and project creation/coordinator maintenance (v1.68.0-v1.72.0) | noted, not adopted | VibeBB does not use upstream Projects coordination as a source of engineering truth. |
| Grep searches can target one file (v1.68.0) | adopted implicitly | Useful precision improvement in the built-in tool surface; no VibeBB wrapper is required. |
| Condenser summary-only repetition fix and default max-size alignment to 240 (v1.68.0/v1.73.1) | adopted implicitly | Reduces repeated condensation and aligns defaults. VibeBB does not override condenser sizing. |
| Responses-provider stream closure, invalid token-counter handling, duplicate response-id distinction, timezone-serialized timestamps, and no-completed-event handling (v1.68.0-v1.72.0) | adopted implicitly | Provider correctness and auditability improvements; no repository code changes. |
| `LLM.log_completions`, `Telemetry.log_enabled`, and expired LLM-profile cipher arguments removed (v1.69.0/v1.70.0) | no migration needed | A source scan found no VibeBB use of the removed aliases or cipher arguments. Current fields such as `log_completions_to_file` are unaffected. |
| Cipher binding to `LLMProfileStore` and case-insensitive duplicate profile-name refusal (v1.68.0/v1.72.0) | adopted implicitly | Profile-store correctness/security hardening. VibeBB keeps operator-controlled profiles and does not relax naming checks. |
| GPT/Qwen/GLM/model-picker and OpenAI subscription model-id updates (v1.69.0/v1.70.0) | noted, not adopted | Model selection remains an operator/profile decision; the plugins do not hard-code a model catalog. |
| OpenAI gateway attribution and reasoning-effort unification/persistence (v1.70.0/v1.71.1) | adopted implicitly / noted | Provider behavior improves without changing VibeBB's author/reviewer lane separation. No automatic route switching is enabled. |
| Binary-safe TypeScript downloads, shared tag editing, schema synchronization, and TypeScript client maintenance (v1.68.0-v1.73.1) | noted, not consumed directly | The plugins consume the Python SDK/MCP boundary. TypeScript-client maintenance rides the upstream package but requires no VibeBB client code. |
| Dependency bumps in the SDK packages (`uvicorn`, `libtmux`, `sqlalchemy`, `cachetools`, `authlib`, `posthog`, `boto3`, `filelock`, `sail`, TypeScript dependencies) | adopted through exact pins and regenerated lock | These are upstream transitive/runtime maintenance. The broad VibeBB lock regeneration is verified by repository tests rather than by pinning each transitive version in source. |
| Docs, examples, CI, verification-map, runtime-api pin dispatch, and release automation maintenance | noted | No VibeBB runtime behavior or plugin contract depends on those upstream maintenance entries. |

## Shared toolchain changes in the same sweep

| Component | From -> to | Decision | Evaluation |
| --- | --- | --- | --- |
| uv | 0.13.13 -> 0.14.0 | adopted | The complete 0.14.0 release notes were reviewed. The content-addressed cache, strict ZIP validation, index download-size enforcement, stricter specifier/marker/group validation, and cache-tag validation improve reproducibility and supply-chain behavior. No VibeBB workflow uses removed `native-tls`, global `--isolated`, `uv init --virtual`, `uv venv --system/--no-system`, `--python-fetch`, script-lockfile, publish, workspace conditional-index, `pylock.toml`, or `exclude-newer` paths. `uv pip` build-policy env vars are not currently set, so honoring them is behavior-neutral. Linux remains on bundled certificates by default. Lockfiles were regenerated successfully with 0.14.0. |
| pytest-xdist | 3.8.0 -> 3.9.0 | adopted | The complete 3.9.0 changelog was reviewed. The `--dist=loadgroup` crash/reorder/deselection fixes directly affect VibeBB pytest configuration. Python 3.14/3.15 support and `PYTHON_CPU_COUNT` support are useful compatibility improvements. `--ramp` is available but not adopted because current suites do not need staggered worker starts. |
| ruff | 0.17.6 -> 0.17.8 | adopted | The complete 0.17.7 and 0.17.8 release notes were reviewed. Parser/formatter correctness and performance fixes are beneficial. Preview rule-category changes are not adopted as configuration changes because VibeBB explicitly selects stable rule families and does not enable preview mode. PEP 723 inline script metadata support is noted but not used. |
| github/codeql-action | v4.39.6 -> v4.39.7 | adopted | The complete v4.39.7 release notes were reviewed. This is a security-motivated update for GHSA-r4rr-x8p7-qv2x. SHA pins use the exact tagged commit in all workflow copies, and shared-workflow EXPECTED hashes are refreshed in the same change. |
| authlib | 1.9.10 -> 1.9.12 | adopted as an SDK-required transitive update | The complete v1.9.10..v1.9.12 compare was reviewed: JWS JSON signature count limiting, claims-option copying, mandatory authorization codes, http/https client URL schemes, and OAuth 1 signing fixes. VibeBB does not call Authlib directly; no API adoption is needed. |
| filelock | 4.3.2 -> 4.6.2 | adopted as an SDK-required transitive update | The complete 4.4.0 through 4.6.2 release notes were reviewed: stale/soft-lock correctness, fork-safety, executor/type inference, platform support, and performance fixes. VibeBB does not use the new read/write lock APIs directly. |

## MCP workspace review

The v1.73.1 plugin/MCP surface was re-checked for the stdio-MCP selected-workspace
cwd defect. `MCPServer.cwd` remains explicit configuration rather than an
automatic injection of the selected workspace working directory. The VibeBB
workspace-broker/explicit-`workspace` workaround is therefore retained unchanged.
Removal remains gated on an upstream workspace-aware cwd/injection mechanism plus
a GUI probe proving sibling directories are inaccessible while plugin tools work
without the explicit argument.

## Non-adoptions and deferrals

- No marketplace, multi-LLM router, automatic route switching, upstream Projects
  coordination, Cloud trajectory dependency, conversation archiving, native
  desktop backend, or reaction/mention plugin tool is enabled by this sweep.
- Python minor promotion remains governed by the existing per-repository checker
  and deferral policy; this sweep does not change runtime Python minors.
- Digest locks in `docker/image-digests.json` and plugin `tools-image.json`
  files are publisher outputs and are not hand-edited in this sweep.
