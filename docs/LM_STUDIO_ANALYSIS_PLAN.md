# AI-05 grounded adapter plan

2026-11-05. Canonical owner: AI-05. AI-05A completes this planning boundary;
AI-05B is the next independently implementable source child. Parent support,
actual inference and product delivery remain incomplete.

Product fit: let users select their existing local server for reviewed image
description through the existing AI evidence/job workflow. Preserve confirmed
facts, source identity, external runtime ownership and recoverable decisions.

## Research and reuse decision

The current-source pins in the accompanying receipt are inspection identities,
not permission to adopt dirty or untracked source. No application was imported.

- `core/ai_interrogation.py::InterrogationBackend` already accepts image analysis;
  `InterrogationResult`, `validate_interrogation_result`, `result_to_evidence`
  and `AIInterrogationService` own typed results, provenance and evidence.
  `configured_plain_language_backend` currently selects Florence/JoyCaption;
  a new provider must not silently fall through to either local adapter.
- `core/automatic_ai_analysis.py::AutomaticAIAnalysisService` already accepts
  injected description backends. Reuse its scheduling/review/write boundaries.
  An external server must not bind to local runtime eviction/load ownership.
- `core/generation_transport.py::local_endpoint` and `strict_json` are existing
  loopback normalization and strict duplicate/nonfinite JSON primitives. Reuse
  these for the first parser. Its Swarm LocalTransport POST route/body contract
  is unsuitable for LM Studio; do not broaden it or disguise an inference POST
  as a harmless metadata read.
- `suite_core/discovery/ollama_readonly.py::LocalOllamaTransport` demonstrates
  bounded fixed GET, no proxy/redirect/retry and total deadline. It is Ollama
  protocol-specific and currently untracked; inspect as a pattern, not a dependency
  to copy wholesale into a public export.
- `core/backend_connection_settings.py` is Ollama-specific and currently
  untracked. Reuse the established AppSettings guarded save authority later;
  do not repurpose its key or introduce a second settings document.
- `suite_core/manager/model_chat_controller.py` owns admitted in-memory chat and
  request cancellation without server stop. `model_chat_binding.py` also owns
  explicit Ollama Load and cannot be reused as an external-server ownership grant.
  Both are currently untracked. No Manager actor composition is admitted here.

The unmet requirement is LM Studio-specific discovery decoding and exact external
model/capability identity. No such adapter was found in these immediate owners.
Use stdlib HTTP when an HTTP child is admitted; no SDK install, new scheduler,
model registry, updater or companion application is justified.

## Verified protocol distinctions and inference hold

[LM Studio model-list documentation](https://lmstudio.ai/docs/developer/rest/list)
defines `GET /api/v1/models`, a `models` array, model `key`, `type`, optional
capabilities and separate `loaded_instances[].id`/configuration. Preserve the
distinction between an available model key and a loaded instance. An advertised
vision flag is a claim, not proof of a working projector or successful image run.

[Authentication documentation](https://lmstudio.ai/docs/developer/core/authentication)
describes bearer API tokens when authentication is enabled. Never put a token in
an endpoint, exception, repr, saved evidence or exported settings. A durable secret
owner is not established by the existing Ollama settings helper; authenticated
saved connections need a separately frozen storage/custody decision.

[Chat Completions documentation](https://lmstudio.ai/docs/developer/openai-compat/chat-completions)
describes the OpenAI-compatible chat endpoint and model/message parameters.
[Native chat documentation](https://lmstudio.ai/docs/developer/rest/chat) separately
defines `/api/v1/chat`, image data URLs, stateful requests and integrations.
Do not mix payload schemas or expose server plugins/MCP tools as CollectiGen tools.
The eventual inference child must choose exactly one qualified protocol; this
plan does not invent an automatic native/compatibility fallback.

[JIT/eviction documentation](https://lmstudio.ai/docs/developer/core/ttl-and-auto-evict)
states inference can load a model on demand and evict prior JIT-loaded models.
[Native streaming documentation](https://lmstudio.ai/docs/developer/rest/streaming-events)
includes model-load events as well as response events. Consequently, avoiding
explicit load/unload endpoints is insufficient to prove no runtime mutation.
Inference remains held until the exact server/version/request policy either
prevents implicit loading or separately admits its consequences. A fresh loaded
instance check alone cannot eliminate the check-to-request race. Do not change
server settings, invoke CLI management or grant this authority by connection.

## Frozen AI-05B implementation boundary

One pure parser and immutable descriptor contract, owned by one primary agent:
`core/lmstudio_discovery.py`, `tests/test_lmstudio_discovery.py`, affected source
inventory/notes and this plan's implementation receipt. Start from exact clean
public Organizer source `77524c1f187e66b8ec02001592a706cd3955cf27`; bind the existing
JSON primitive to that source before implementing. Do not copy private working
AI, settings, Manager or provider source to satisfy an import.

Input is explicit bytes supplied by a caller, initially synthetic fixtures only.
Decode with existing strict JSON. Bounds: 4 MiB, 256 model records and 128 loaded
instances per model. These are defensive response limits, not model capacity
claims. Return declared key/type/display label, advertised vision/tool capability,
loaded instance ID and supplied context configuration. Keep missing capability
unknown; never turn absence into ready. Preserve model key and instance separately;
do not infer hash, revision, license, hardware fit or readiness from a name.
Unknown fields must not reject otherwise valid forward-compatible records; retain
no arbitrary raw payload or private path in diagnostic strings. Exact ID selection
is required; no fuzzy matching or automatic first-model choice.

Reject malformed/duplicate JSON, nonfinite numbers, wrong root/array types,
duplicate model keys or loaded IDs, booleans where numeric counts are expected,
negative sizes and invalid supplied context lengths. Report stable content-free
codes. Limit text/ID lengths before constructing displayable descriptors. Unknown
model types remain explicitly unsupported instead of being coerced to vision LLMs.

Acceptance: deterministic tests for valid loaded/unloaded/multiple instances,
missing/false vision, unknown type/fields, malformed/duplicate/oversize input,
duplicate IDs, bounds, immutable detached results and sanitized failures. Tests
must prove no network, filesystem/profile, process, inference, load/unload or
settings operation. Review exact changed public files and inventory, narrow
commit/push/readback and applicable CI. No Qt capture or actual inference is
required to close this pure-source boundary; it cannot close AI-05.

## Remaining connected phases and delivery route

After B, freeze one bounded read-only HTTP connection child: explicit loopback
endpoint/port, fixed GET only, total deadlines/byte caps/cancellation, no DNS
fallback/proxy/redirect/retry, opt-in ephemeral auth with redacted failures.
Parser tests alone do not qualify that client. An unavailable API must lead to
explicit unsupported-server guidance, not a silent older-API fallback.

Next freeze guarded saved configuration/model selection in the actual Organizer
Setup/AI consumer using existing AppSettings, stock jobs/footer and reviewed model
selection. Preserve prior local adapters and AI-03 additive policy. Dirty source
ownership and secret persistence are independent gates; no takeover is implied.
No new Trainer, Manager or LM Studio component ID is created.

Only then qualify one selected vision inference protocol under the JIT/server
policy gate, external cancellation and no replay. Adapt to InterrogationResult
and existing reviewed AIEvidence; confirmed facts are never overwritten directly.
Retain timeout/cancel/disconnect/stale-capability/restart cases and no duplicate
evidence; cancellation does not claim a server worker has stopped.

Runtime delivery ultimately belongs to `collectigen.media-organizer` through its
existing manifest/export/builder/signed-update transaction, after an actual source
consumer is integrated and qualified. B is a source prerequisite, not a separately
versioned module or delivered feature. Full visible Setup/save/reopen/result review,
actual exact-model inference and cold/warm hardware measurements, package/update/
rollback, privacy and novice acceptance remain required by AI-05. Network workers
remain separately gated by OFF-01; no actual resource/data access is authorized here.

AI-05's ordering after SUITE-10 is a scheduling preference for this pure parser;
it is not an undocumented dependency on Manager process adoption or C3A execution.
Those holds remain unchanged. Next action: implement AI-05B only; do not grow it
into HTTP/UI/inference, and do not repeat existing Learning or native campaigns.
