# OpenHands SDK v1.67.0 feature evaluation (circuit)

Scope: `openhands-sdk` and `openhands-tools` move from 1.66.0 to 1.67.0
(upstream release `v1.67.0`). The complete upstream release notes and compare
range `v1.66.0..v1.67.0` were reviewed: 54 commits, including dependency,
documentation, TypeScript-client, CI, and verification-map maintenance entries.
The Python lockfile is regenerated without a broad transitive upgrade, so its
only common Python package moves are the two exact sdk-check pins.

Primary sources:
[v1.67.0 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.67.0),
[upstream compare](https://github.com/OpenHands/software-agent-sdk/compare/v1.66.0...v1.67.0),
[codeql-action v4.39.6](https://github.com/github/codeql-action/releases/tag/v4.39.6).

## SDK 1.66.0 -> 1.67.0

| Upstream change | Decision | Evaluation |
| --- | --- | --- |
| Multi-LLM routes, `available_llm_profile_refs`, RouterLLM launch materialization, and route switching (#7385) | available, not adopted | VibeBB intentionally keeps separate `vibebb-author` and `vibebb-review` lanes with deterministic role separation. Automatic or model-selected route switching would weaken that boundary and the existing classify/switch lane is deliberately off. No profile or hook configuration changes. |
| Marketplace parsing/combination and `/api/marketplaces` trusted installs (#7224, #7225, #7308) | noted, not adopted | VibeBB plugins are installed from pinned VibeBB repositories and digest-locked images, not a marketplace index. No new install source or experimental marketplace flag is enabled. |
| Hide editor AI chat by default (#7262) | adopted implicitly | This reduces unexpected editor-side AI behavior in upstream server images and needs no plugin configuration. |
| Conversation-scoped authentication consolidation, in-memory internal credential, and HTTP JWT verification (#7352, #7378, #7381) | adopted implicitly | Server-side credential handling becomes more consistent and least-privilege friendly. VibeBB does not expose or change runtime secrets. |
| Keep conversations with running scoped bash commands loaded (#5850) | adopted implicitly | Improves resilience for long-running Docker/tool commands used by the plugins. |
| Binary-safe RemoteWorkspace downloads in the TypeScript client (#5762) | noted, not consumed | The VibeBB plugins consume the Python SDK/MCP boundary, not the TypeScript client directly. |
| Preserve completed tool outcomes on interrupt, deploy outcome readers before writers, and bind native tool errors to action events (#7292, #7296, #7290) | adopted implicitly | These are correctness fixes for long-running/interrupted plugin sessions and require no repository code changes. |
| Preserve provider cost precedence and valid usage logs (#7291) | adopted implicitly | Improves observability only; no budget or usage policy changes. |
| Stop `run()` when a step ends in ERROR without raising (#6665) | adopted implicitly | Fail-closed conversation termination matches VibeBB's gate philosophy. |
| Keep parent prompt-cache key when resuming a task (#6675) | adopted implicitly | Reduces cost/latency regressions in `TaskToolSet` delegation without changing delegation semantics. |
| Keep terminal type and shell on reset (#6673) | adopted implicitly | Preserves tool execution behavior across terminal resets; no launcher change. |
| Report `deferred_init` correctly from initialized deferred pods (#5949) | noted, not consumed | Relevant to remote/deferred deployments rather than the current plugin verification path. |
| Gateway attribution for native Anthropic Messages (#7295) | adopted implicitly | Provider observability only; no model routing change. |
| Resume without tools whose module can no longer be imported (#6754) | adopted implicitly | Makes resume after plugin upgrades fail closed instead of loading missing tool modules. |
| Treat a Responses stream without a completed event as no response (#6677) | adopted implicitly | Avoids promoting incomplete provider output. |
| Forward configured reasoning effort for ChatGPT subscriptions and match dotted Claude versions in OpenRouter ids (#7287, #7400) | adopted implicitly | Provider-routing correctness only; VibeBB profiles remain operator-controlled. |
| Mask rotated/overlapping secrets and full overlapping occurrences (#7339, #7340) | adopted implicitly | Security hardening in SDK redaction. VibeBB still never writes secrets to artifacts. |
| Remove expired secret deprecation helpers (#7387) | adopted | No VibeBB source imports the removed helpers. |
| Isolate conversation title generation from server workers and clean dead tmux sockets (#7293, #7131) | adopted implicitly | Server reliability/performance maintenance with no plugin contract effect. |
| Advance the Debian snapshot and code-server dependency; retry Dockerfile release downloads (#7383, #7388) | adopted | Server-image supply-chain and build reliability improve. The code-server update was independently inspected where it affects VibeBB server-image Trivy deferrals. |
| Projects from existing conversations (#7337) | noted, not adopted | This is an upstream GUI/project-management feature, not a VibeBB plugin contract or workflow change. |
| Prompt maintenance for stale PR titles/descriptions (#7264) | noted, not adopted | Useful upstream behavior but not a VibeBB plugin feature surface. |
| Dependency, TypeScript-client, docs, CI and verification-map maintenance | adopted through lock / noted | Maintenance rides the exact SDK packages. The TypeScript client and upstream verification assets are not consumed directly by this repository. |

## GitHub Actions

| Component | From -> to | Decision | Evaluation |
| --- | --- | --- | --- |
| github/codeql-action | v4.39.5 -> v4.39.6 | adopted | The complete v4.39.6 release notes say there are no user-facing changes. The SHA pin is updated to the exact tagged commit in all workflow copies; shared-workflow EXPECTED hashes are refreshed in the same change. No workflow inputs or analysis behavior change. |

## MCP workspace review

The v1.67.0 plugin/MCP diff was re-checked for the stdio-MCP selected-workspace
cwd defect. `MCPServer.cwd` remains only explicit configuration and there is no
automatic injection of the selected workspace working directory into stdio MCP
processes. The VibeBB workspace-broker/explicit-`workspace` workaround is
therefore retained unchanged. Removal remains gated on an upstream workspace-aware
cwd/injection mechanism plus a GUI probe proving sibling directories are
inaccessible while plugin tools work without the explicit argument.

## Repository-specific updates

| Component | From -> to | Decision | Evaluation |
| --- | --- | --- | --- |
| KiCad nightly | 202612051136+27bc615206 -> 202612080411+3092c2044b | adopted | The complete GitLab compare was reviewed (41 commits). Relevant fixes include zone-fill deadlock avoidance, solid PADS copper connections, Altium junction/net-label import fixes, unreadable-footprint crash prevention, mirrored-symbol text alignment, thermal-violation rule naming, DXF contour text options, net-sorted saved tracks, full-precision DSN export, broken rule-expression rejection, and library field-table fixes. These improve the existing deterministic ERC/DRC/export path without new plugin options. GUI-only importer, infobar, focus, Gerbview and interactive editor changes are not separately adopted. |
| KiCad symbols | 202612060337+e4491249c -> 202612070328+63659d974 | adopted | Both intervening commits were reviewed: an MSPS003FxSPW20 symbol addition and manufacturer-keyword cleanup. They are library data only and require no search-path or contract change. |
| KiCad footprints | unchanged at 202612031745+eccfd9e53 | already current | The PPA still publishes this as the newest footprint package. |
| CERN KiCad libraries | b216eac5 -> f228c7d4 | adopted | All three upstream regeneration commits were reviewed. The diff updates the generated SQLite/checksums and several symbol/footprint libraries and adds a Phoenix THD footprint. These are data updates consumed through the existing pinned submodule; no library resolution behavior changes. |
| OpenHands server-image bundled cross-spawn deferral | CVE-2026-137199 ignore -> removed | adopted | SDK 1.67.0 advances the server editor payload to code-server 4.149.0. The verified Linux x64 archive contains cross-spawn 7.1.2, so this specific deferral is retired. tar 7.5.x and ws 8.21.0 remain upstream-owned findings and their dated deferrals stay. |
| Ubuntu base | 26.04 -> 27.04 candidate | deferred | Ubuntu 27.04 is still the future/non-LTS line as of 2026-12-10. The checker deferral records re-check by 2027-05-01 after release and KiCad toolchain validation. |
## Non-adoptions and deferrals

- RouterLLM/multi-route selection, marketplace installation, and project-creation
  UI behavior are not wired into VibeBB plugin defaults.
- Python 3.15 remains a canary/deferred promotion decision under the existing
  per-repository policy; this sweep does not change runtime Python minors.
- Digest locks in `docker/image-digests.json` and plugin `tools-image.json`
  files are publisher outputs and are not hand-edited in this sweep.
