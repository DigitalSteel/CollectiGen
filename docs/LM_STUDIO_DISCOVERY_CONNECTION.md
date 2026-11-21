# AI-05 read-only discovery connection contract

2026-11-05. AI-05C is a completed planning deliverable. AI-05C1 owns the frozen
implementation below. AI-05B's exact public parser is complete at
`b87c88845653689bfe1a50bf7cd538b8644865c1`; none of its 57 passing cases needs
another unchanged campaign for this planning step.

Product fit: explicitly refresh the user's chosen local server's model metadata
before later reviewed AI analysis, without acquiring runtime ownership, changing
confirmed image facts or enabling model loading.

## Existing implementation and smallest gap

Use exact public b87c8884 as the implementation parent. Do not use the private
dirty/untracked checkout as a guessed application composition. Inspection pins
are retained in the accompanying receipt; they are not execution evidence.

- `core/lmstudio_discovery.py::parse_models` already decodes bounded explicit
  bytes into immutable records and exact selection. Keep this file unchanged.
- `core/generation_transport.py::local_endpoint` supplies loopback normalization;
  inspect explicit port and URI shape before using it. Its `LocalTransport`
  speaks Swarm POST routes; its `events` implements generator WebSockets.
  Neither is a correct model-list GET client. Do not broaden either API.
- The exact public `core/manager_ollama_service.py::LocalModelApi.stream_chat`
  implementation illustrates scoped socket abort, cancellation checks,
  deadline/watch ownership and terminal physical drain. Reuse the established
  stdlib pattern, not its Ollama POST/model-action routes or loading authority.
  Verify the exact class/symbol in the pinned source before implementation.
- Private `suite_core/discovery/ollama_readonly.py::LocalOllamaTransport` is an
  inspected fixed-GET pattern: total deadline, framing/content/byte limits and
  sanitized errors. It remains untracked private source and is not an export
  dependency. Its route/schema/auth policy is Ollama-specific.

The real gap is a single LM Studio fixed-route GET adapter with explicit scoped
cancellation and optional ephemeral bearer input. Stdlib `http.client`/socket/
threading plus the two existing public primitives suffice. No SDK, provider
framework, scheduler, registry, generic credential store or updater is required.

## Protocol and authority

[Official model-list documentation](https://lmstudio.ai/docs/developer/rest/list)
specifies `GET /api/v1/models` without request parameters. Use only that route.
[Official authentication documentation](https://lmstudio.ai/docs/developer/core/authentication)
describes bearer tokens when authentication is enabled. The client must not
create a token, change server authentication or infer permission from discovery.

Constructor/configuration is inert. Every refresh is one explicit call with an
explicit endpoint; there is no default discovery, retry, polling or fallback.
Accept HTTP loopback only: numeric 127.0.0.1 or ::1, and localhost normalized by
the existing helper to a numeric address without a DNS lookup. Require an
explicit port in 1..65535. Refuse user-info, paths beyond empty/slash, query,
fragment, whitespace/control characters, non-loopback hosts and HTTPS in this
first contract. Do not silently downgrade TLS or accept LAN authorization.
Future remote/TLS support needs its own OFF-01 and exact connection contract.

Use one relative origin-form route, GET, no request body. Set JSON Accept and
Connection: close. Never use URL openers, environment proxies, redirects,
CLI/server-management commands, load/download/unload endpoints or inference.
No connection means no model/capability readiness; success means a current
metadata observation only. Preserve separate model keys and loaded-instance IDs.

An optional token is passed for that invocation only, never loaded from files,
environment, clipboard or settings. Validate a nonempty bounded (4096 maximum)
printable ASCII token without whitespace/control characters before submission.
Emit Authorization only when explicitly supplied; no dummy token, auth retry or
credential guessing. Do not retain token/header/body in a client field, repr,
error, callback or receipt. Normal request-local references may exist until
physical settlement; no secure-erasure claim. Saved secret custody stays open.

## Frozen AI-05C1 source implementation

Own `core/lmstudio_transport.py`, `tests/test_lmstudio_transport.py`, affected
public source inventory and append-only source notes. Keep B's parser/tests and
all other application/default files exact. Implement one discovery operation
returning `ModelInventory` through `parse_models`; no UI or saved configuration.
An injected connection factory is a test seam, not a new pluggable transport
framework. Production uses stdlib HTTPConnection with numeric loopback only.

Define immutable validated limits: default connect and per-I/O bounds 2 seconds,
default total deadline 10 seconds, maximum total 15 seconds, and response at most
the parser's 4 MiB cap. Require finite positive values, reject booleans and
invalid combinations; connect/I/O limits cannot exceed total. Check cancellation
before connection, before GET, during response waiting/reading and before return.
A failing cancellation callback stops conservatively with a content-free code.
No stale or partially parsed inventory may be returned on cancellation/failure.

Use a per-call monotonic deadline plus the existing scoped watchdog/abort pattern;
renewed small receives must not renew the total budget. Bound connect itself.
Retain only this operation's sockets, close/abort only them, and settle/join its
watcher/timer before returning. Do not stop a shared server, detach an active
worker, mark cancellation as server acknowledgement or claim immediate abort of
every platform call. A connect/OS delay may remain bounded by its timeout; exact
native responsiveness remains separately unqualified until exercised.

Admit status 200 only. Redirects are refused without following Location; 401/403
give authentication-required/rejected guidance without response content; 404/405
mean unsupported route, not a trigger for v0/OpenAI fallback. Other status codes
and HTTP/socket errors produce stable sanitized unavailable/timeout codes.

Validate headers before reading payload: application/json media type, identity
content encoding only, bounded valid Content-Length, supported empty/chunked
transfer encoding and no ambiguous length/transfer combination. Refuse duplicate
framing/content headers rather than relying on a collapsed getheader value.
Read incrementally with a 4 MiB plus one sentinel cap and remaining deadline;
reject truncation/oversize before parser invocation. Parser errors remain stable
content-free codes. Never log response text, endpoint paths or authorization.

## Frozen final source checks

Use synthetic payloads and injected bounded connection/socket adapters; no actual
LM Studio, provider, user endpoint, image, profile, token or model is accessed.
The final validation phase must cover:

- Exact GET route/body/headers and one-call cardinality; model-list result passes
  through B, with no automatic model or loaded-instance selection.
- Loopback/explicit-port normalization and all refused URI forms, control/header
  injection, oversized/empty token, repr/error/traceback redaction and no secret
  persistence or proxy/DNS/redirect/fallback/process-management path.
- Every status/content/framing refusal, duplicate headers, declared/streamed byte
  limits, truncation, chunked input, malformed JSON and no partial result.
- Pre-connect/pre-submit/during-header/during-body/late cancellation, callback
  failure, total deadline under repeated small receives, per-I/O timeout, and
  cleanup after connect/request/read/parser/cleanup errors.
- Each generated operation physically settles owned watchdog/timer/socket state;
  no request after cancellation, replay, reused stale result or background poll.

Mocks establish source behavior only. Do not claim real socket/Windows delivery,
server interoperability or header/body cancellation responsiveness from them.
Retain failures, exact source/test identities, owned diff/privacy/inventory review,
narrow public commit/push/readback and applicable CI. Run only these new focused
tests; repeat B cases only for a demonstrated invalidating dependency change.

## Remaining acceptance and packaged route

C1 may close its frozen source boundary while actual connection qualification
remains open. A later explicitly admitted synthetic-server/interoperability scope
must establish real socket phases/drain before actual endpoint use. The no-probe/
Root/Reader/C3A boundary and all retained fixtures remain unchanged; no new native
trial is approved by this contract. Live discovery still needs explicit endpoint
and scope authority, not an automatic app-start request.

After connection qualification, freeze the actual Organizer settings/model/UI
consumer and secret-storage source ownership. Existing AppSettings/jobs/review
remain the owners. Inference retains AI-05A's JIT/eviction policy and exact vision
model/cancellation/evidence requirements; metadata does not lift those gates.
Runtime release goes through `collectigen.media-organizer`'s existing exporter,
builder and signed update/rollback transaction after a real consumer is admitted.
No standalone LM Studio module, source-only version bump or binary is invented.

Next action: implement C1 only from b87c8884; keep no server contact, credential
storage, UI, inference, native/package or C3A expansion inside this source child.
