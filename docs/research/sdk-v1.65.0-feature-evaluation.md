# OpenHands SDK v1.65.0 feature evaluation (circuit)

Scope: `openhands-sdk` and `openhands-tools` move from 1.64.1 to 1.65.0
(upstream release `v1.65.0`). The complete upstream release notes and compare
range `v1.64.1..v1.65.0` were reviewed: 31 commits, including the dependency,
documentation, TypeScript-client, and verification-map maintenance entries. In
the same dependency sweep the Python lockfile is regenerated with current
compatible transitive versions. No GitHub Actions, uv, zizmor, or workflow pin
moves in this round.

Primary sources:
[v1.65.0 release](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.65.0),
[upstream compare](https://github.com/OpenHands/software-agent-sdk/compare/v1.64.1...v1.65.0),
[pydantic v2.14.4](https://github.com/pydantic/pydantic/releases/tag/v2.14.4),
[Hypothesis v6.170.25](https://github.com/HypothesisWorks/hypothesis/releases/tag/v6.170.25),
[Hypothesis v6.170.26](https://github.com/HypothesisWorks/hypothesis/releases/tag/v6.170.26),
[boto3 changelog](https://github.com/boto/boto3/blob/develop/CHANGELOG.rst),
[botocore changelog](https://github.com/boto/botocore/blob/develop/CHANGELOG.rst),
[cachetools changelog](https://github.com/tkem/cachetools/blob/master/CHANGELOG.rst),
[coverage 7.18.0](https://github.com/coveragepy/coveragepy/releases/tag/7.18.0),
[gRPC v1.86.0](https://github.com/grpc/grpc/releases/tag/v1.86.0),
[lxml changelog](https://github.com/lxml/lxml/blob/master/CHANGES.txt),
[posthog-python changelog](https://github.com/posthog/posthog-python/blob/master/posthog/CHANGELOG.md),
[regex changelog](https://github.com/mrabarnett/mrab-regex/blob/master/changelog.txt),
[uncalled-for 0.6.3](https://github.com/chrisguidry/uncalled-for/releases/tag/0.6.3),
[websockets changelog](https://websockets.readthedocs.io/en/stable/project/changelog.html).

## SDK 1.64.1 -> 1.65.0

| Upstream change | Decision | Evaluation |
| --- | --- | --- |
| Attribute model names on sub-agent usage rollups (#7108) | adopted implicitly | Usage accounting now keeps a single-model name instead of reporting `default`; mixed-model usage remains unattributed rather than misattributed. This is upstream observability correctness for task sub-agents and needs no plugin configuration. |
| Preserve tool-call batches across validation errors (#7092) | adopted implicitly | Validation-error events no longer split parallel tool-call batches when saved conversations are rebuilt or condensed. This protects long-running plugin sessions and provider replay; no VibeBB event infrastructure is added. |
| Allow conversation-scoped secret grants (#7191) | adopted implicitly, no profile change | Explicit mid-conversation secret grants now extend only the launched conversation snapshot, not the saved/global profile. VibeBB profiles keep `secret_refs=[]` least-privilege defaults; this fix affects only an explicit user grant and does not broaden plugin hooks or static profile permissions. |
| Resolve hyphenated DeepSeek V4.1 Flash ids as vision-capable (#7184) | adopted implicitly | Provider-specific model-capability correction. It can only make image-capable deployments use vision correctly; VibeBB model profiles remain operator-configured. |
| Add nemotron-3.5-bolt-e4b to verified models (#7186) | available, not adopted as a default | The model is now known upstream, but no VibeBB default profile or routing decision changes. |
| Remove expired `DelegateExecutor` (#7195) | adopted | This is the scheduled removal of deprecated executor infrastructure. VibeBB already delegates only through `TaskToolSet`/`task`; source and plugin docs do not import `DelegateExecutor`. Legacy action/observation models remain upstream for reading stored events. |
| Python dependency floor updates in the SDK (`pydantic>=2.14.4`, authlib/filelock/boto3/posthog/google-cloud-aiplatform maintenance) | adopted implicitly | Security, packaging, and provider-client maintenance arrives through the SDK dependency graph. No new direct repository import or optional extra is enabled. |
| TypeScript client dependency bumps and verification-map/docs maintenance | noted, not adopted | The VibeBB plugins consume the Python SDK/plugin contract, not the TypeScript client or upstream verification skills. |

## Other updated components

| Component | From -> to | Decision | Evaluation |
| --- | --- | --- | --- |
| pydantic / pydantic-core | 2.14.3/2.50.4 -> 2.14.4/2.50.5 where applicable | adopted | Patch release. Reviewed the complete v2.14.4 notes: jiter memory fix, JSON Schema corrections for deprecated subclasses, InitVar and Decimal constraints, GC tracking fixes, strict complex validation, type-alias defaults, signature/type representation fixes, and performance caching/deduplication. VibeBB's frozen strict contracts benefit from correctness fixes; no new API or schema feature is adopted. |
| hypothesis | 6.170.24 -> 6.170.26 where applicable | adopted | v6.170.25 fixes falsy `shared()` keys and v6.170.26 fixes shrinking nearby integers toward non-zero targets. The property tests do not depend on the old incorrect behavior. |
| boto3 / botocore | 1.44.13 -> 1.44.15 | adopted through lock | AWS service API additions and endpoint-rule maintenance only; no repository code calls these new service APIs. |
| cachetools | 8.0.3 -> 8.0.4 | adopted through lock | Minor `@cachedmethod` error-handling plus docs/tests; no direct repository use. |
| coverage | 7.17.5 -> 7.18.0 | adopted through lock | Adds source globs and plugin introspection, plus lcov/XML/context/branch tracer fixes. Source globs are unnecessary because each repo names one package root directly; correctness fixes ride the test dependency. |
| grpcio | 1.85.4 -> 1.86.0 | adopted through lock | Python GIL deadlock, credential-validation, typing, and core security/networking fixes. VibeBB does not configure gRPC directly; this remains SDK/provider-chain maintenance. |
| lxml | 6.2.0 -> 6.2.1 | adopted through lock | Regression and security-edge-case fixes for iterparse/pull parsers and entity handling. No direct repository XML feature changes. |
| posthog | 8.4.0 -> 8.4.3 | adopted through lock | Packaging fix, prompt-key documentation, trace sampling metadata, and MCP analytics redaction/bounding improvements. VibeBB does not enable extra telemetry configuration. |
| regex | 2026.11.25 -> 2026.11.30 | adopted through lock | Unicode documentation links, warning cleanup, and matching fixes for uncased characters/whitespace. No repository regex behavior is intentionally dependent on the bugs. |
| uncalled-for | 0.6.2 -> 0.6.3 | adopted through lock | Stores each function's cached values on the function itself; upstream CI/dependency cleanup does not affect runtime. No direct repository use. |
| websockets | 15.0.1 -> 16.1.1 only in the realigned mech resolution | adopted through lock | Reviewed 16.0, 16.1, and 16.1.1. Python >=3.10 is satisfied (these repos require >=3.12); redirect credential stripping, invalid-header rejection, compressed-fragment rejection, close/proxy/fragment fixes, and the 16.1.1 header-decoding regression revert are compatible maintenance. No direct websocket server/client feature is adopted. |

## Python transitive lock review

`uv lock --upgrade` intentionally refreshes compatible transitive packages.
Apart from the rows above, the lock moves are patch-level SDK/provider-chain
maintenance and do not add a direct import, feature flag, or behavior-dependent
repository call. The lock remains the authoritative artifact; no transitive
feature is promoted into plugin code without a separate scoped change and tests.

## Non-adoptions and deferrals

- Python 3.15 remains deferred: `openhands-sdk` 1.65.0 still constrains
  `litellm>=1.108.3,<1.109`; the resolved litellm 1.108.21 metadata declares
  `Requires-Python: <3.15` and unconditionally requires fastuuid, whose current
  release is not a cp315-capable resolution path. The canary leg remains the
  promotion detector.
- The new verified Nemotron model and upstream TypeScript-client changes are
  not wired into VibeBB defaults.
- Agent/profile least-privilege settings are unchanged; conversation-scoped
  secret grants remain explicit runtime user actions.
- Digest locks in `docker/image-digests.json` and plugin `tools-image.json`
  files are publisher outputs and are not hand-edited in this sweep.
