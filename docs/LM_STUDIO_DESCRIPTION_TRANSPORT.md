# LM Studio description transport contract

2026-11-15. AI-05K planning deliverable. AI-05K1 owns implementation and its one
final validation phase. This continues the completed J/J1 protocol and codec;
it does not reopen their passing campaigns or authorize a live model request.

Product fit: one attributable description request through the existing AI review
workflow, with honest cancellation and no duplicate inference after uncertain IO.

## Reuse decision and unmet requirements

Current clean public source is `7643f8e`. Inspect these owners, not the shared
dirty application checkout:

- `core/lmstudio_description.py` constructs the bounded native-v1 body and decodes
  unreviewed text with exact instance correlation. Reuse it without changing J1.
- `core/lmstudio_transport.py::_endpoint` normalizes an explicit local endpoint to
  a numeric loopback origin; `_framing` admits bounded JSON response framing.
  Reuse these narrowly and translate their content-free errors. The fixed GET
  operation itself stays unchanged and is not expanded into a generic POST client.
- C1 owns a request socket/duplicate, monotonic deadline, cancellation watcher,
  timer and cleanup; reuse that established lifecycle pattern. C2 tests demonstrate
  stock loopback fixtures, not qualification transferable from GET to POST.
- `core/generation_transport.py::LocalTransport.post` targets Swarm `/API/` routes
  and does not supply the required cancellation/non-replay contract. Do not widen
  it or route LM Studio traffic through the generation service.
- Stock `http.client.HTTPConnection` accepts bytes without a new SDK. Its documented
  request and connection behavior is described in the
  [Python HTTP client reference](https://docs.python.org/3.13/library/http.client.html).

The missing component is a fixed native description POST client. A POST can reach
the server before a write or response error is observed. Unlike a metadata GET,
that failure cannot imply safe automatic retry. In addition, J1 DTOs are ordinary
data, not sealed capabilities: accepting an arbitrary constructed body would let
a caller bypass the codec's restricted fields. These are the reasons for a small
separate client; no new scheduler, updater, model manager or admission framework.

The installed project interpreter is Python 3.13.15. Its distribution did not
provide inspectable stdlib source through `inspect.getsource`; do not claim an
exact-source audit from the current 3.13 documentation. K1 must prove actual stock
connection behavior through its isolated tests instead of guessing private flags.

## Frozen AI-05K1 implementation

Base: exact public `7643f8efdc57bca12a452cabf51b2f275a27074f`.
Owned paths: `core/lmstudio_description_transport.py`,
`tests/test_lmstudio_description_transport.py`,
`tests/test_lmstudio_description_transport_loopback.py`, plus only their public
inventory and source-note declarations. Existing J1, GET, settings, provider, Qt,
job and evidence source remains unchanged. No binary/version for this source child.

One synchronous entry accepts explicit endpoint and codec input fields, optional
request-local token, bounded cancellation callback and typed limits. It constructs
the J1 request internally. Do not accept a raw body, user headers, arbitrary route,
URL image, file handle or caller-created request DTO as an executable payload.
Return the existing J1 result only after successful local cleanup. The function
has no automatic caller, polling, persistence or provider activation.

Use exactly one fresh stock connection and one `POST /api/v1/chat`. Explicit
numeric-loopback connect precedes submission. Prevent any implicit second connect
or request; a narrow subclass guarding the public `connect` method is acceptable
if stock-runtime tests prove it. No undocumented flag assumption, redirect,
proxy/tunnel, DNS fallback, alternate protocol, reconnect, retry or batch replay.
Keep debug output disabled. Headers are fixed JSON Accept/Content-Type, explicit
byte Content-Length and Connection close, plus optional Bearer token. Tokens stay
request-local and never enter URLs, settings, exception text, repr or receipts.

Keep the codec's 12 MiB request and 4 MiB response ceilings. Proposed typed limits:
connect default 2 seconds, per-IO default 5 seconds, whole invocation default
120 seconds; positive finite configured values, IO/connect no greater than total,
total at most 300 seconds. Synthetic checks use short budgets. These limits bound
client waiting, not model completion or hardware responsiveness. The monotonic
budget begins before request encoding; check cancellation before and after encoding
and at every connect/write/read/parse/publication boundary.

Reuse owned socket shutdown to interrupt pending write/read when cancellation or
deadline is observed. A numeric connect still depends on its socket timeout and
OS scheduling before the socket is exposed; do not claim instantaneous connect
cancellation. The supplied cancellation callback must be bounded/thread-safe;
exceptions mean stop. No callback may run model-management operations.

Admit only successful JSON responses through the existing framing rules. Refuse
redirect, auth failure, unsupported route, wrong status, duplicate/ambiguous
framing, compression, oversized or truncated content. All such outcomes terminate
this one operation. Decode through J1, preserving its correlation and refusal
rules. Never follow a server URL, invoke a tool or expose response/credential text
in an error. Do not change unrelated discovery error behavior to add this client.

## Submission and failure semantics

Transport failures have a stable content-free code and conservative submission
disposition. Keep a simple typed result/error contract; do not create a persistent
queue or ledger in this child.

| Disposition | Meaning |
| --- | --- |
| `not_sent` | Validation, cancellation or connect failed before beginning the POST call. No POST attempt was made. |
| `outcome_unknown` | Mark this before beginning the POST call. Any later cancellation, deadline, write/read/status/parse/correlation failure may follow a received request. It is not permission to retry. |

Connection success, HTTP status or parsed text alone never establishes model
resource ownership. On success return the decoded result, not a no-JIT or
server-stopped flag. On failure preserve the submission disposition even if cleanup
also fails; retain only safe codes, not the original exception or response object.
A cleanup failure must prevent successful return and be distinguishable from the
primary failure. A later visible retry requires an explicit user decision under
the consuming workflow; this client performs no retry itself.

Always retire the timer/watcher and close the response, connection and duplicate
socket. Do not return success while an owned worker retains the request or token.
No process stop, model unload, server cancellation endpoint or original external
job ownership is acquired. Physically closed client resources do not prove that
the server stopped generation or released its GPU memory.

## One final K1 acceptance phase

After implementation and self-review, run the two focused test files once.
Injected tests cover exact body/headers, bad endpoint/token/limits, preflight and
mid-write cancellation, deadline during write/read, auth/route/redirect/status,
framing/truncation/byte caps, decoder refusal, cleanup failure and safe errors.
Prove one connect/POST at most and correct submission disposition, including
exceptions before any response and after a partial write. Verify all client-owned
workers and handles settle; no token/body text is logged or retained in failures.

Generated ephemeral loopback servers exercise the unchanged stock HTTP/socket
path: exact POST/body and matching reply; server disconnect after receiving the
body without a second submission; slow/trickled response deadline; cancellation
of pending IO; owned shutdown. Bind only numeric localhost and fixture-owned
ports, never the user's LM Studio endpoint. Retain each fixture's actual connection
and request counts. IPv6 unavailability is an explicit untested branch, not a pass.
No application launch, GPU/model execution or real-library/image/profile access.

J1's 57 passing cases remain reusable when its bytes are unchanged. Do not rerun
GET/Organizer package/UI campaigns. Run stock selected-export inventory/privacy,
review the owned diff, narrow public commit/push, exact anonymous readback and
applicable CI. Fix only frozen-criterion failures; route independent findings.

## Execution and product-delivery boundary

This source client supplies no actual-server/JIT admission decision. Neither its
constructor nor a stored preference or DTO grants permission to run inference.
The future provider consumer must enforce the exact-server policy or separately
admitted loading/eviction consequences specified in the
[description protocol contract](LM_STUDIO_DESCRIPTION_PROTOCOL.md). K1 tests may
send only to generated fixture servers. Native/model qualification remains open.

After this source child, the existing InterrogationResult/job/evidence review
consumer and exact image preparation need their own bounded integration and
acceptance. Runtime delivery stays with `collectigen.media-organizer` through its
existing builder, approved signing and updater route. Shipped Organizer 0.6.0
still provides discovery/preferences only. Source pushes are not delivered updates.
C3A, Root/Reader, Local Only, retained fixtures and recovery holds are unchanged.


## AI-05K1 source result — November 15

Public `12acc83b` implements this client. All53cases pass first run:46injected
and7actual generated IPv4/IPv6loopback cases. Source pins retain unchanged
J1/GET/Swarm owners;stock885-member export inventory/privacy and five anonymous
GitHub blob readbacks pass. No attached CI is not a CI pass. See the
[source result and limits](patches/AI-05K1-description-transport-source.json).
No real LM Studio,model,provider or application was run. Existing Organizer0.6.0
and the actual-server/JIT,consumer/review and signed package gates remain unchanged.
