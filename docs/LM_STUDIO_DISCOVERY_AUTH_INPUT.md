# Invocation-only authentication for model discovery

2026-11-15. AI-05Q planning deliverable on public
`f11baee96be44b886bbd2480c5803ec7ad052479`. No credential,profile,application,
server or model is read or executed by this plan. [Source pins and selection](patches/AI-05Q-discovery-auth-plan.json).

Product fit: let a user deliberately inspect an authenticated local model list
without saving a secret,changing AI defaults or granting image/model execution.

## Existing owners and smallest gap

`core/lmstudio_transport.py::discover` already accepts an optional invocation-only
bearer token and emits Authorization only when supplied. Its current grammar is
None or 1–4096 printable ASCII characters (33–126),with no whitespace. It retains
fixed numeric-loopback HTTP GET,one connection,no proxy/redirect/retry and bounded
cancellation/cleanup. Keep that protocol;do not add an HTTP or credential client.
Existing C1/C2 source/generated-loopback evidence is reusable,not an actual server
or authentication-custody qualification. No API-document decision is reopened.

Both `LmStudioConnectionDialog._refresh_models` and
`RunAIDialog._refresh_external` currently invoke this discovery seam without a token.
The canonical preference service saves endpoint/model key only. Neither consumer
has a credential store or password field. Preserve the service and its writer.

Use stock masked QLineEdit,existing disclosures and original worker/settlement.
`FeedbackEnabledDialog._request_feedback` already calls a child
`prepare_for_privacy_capture` hook. Reuse that hook rather than changing shared
Feedback. The support redactor primarily handles diagnostic context/paths;do not
assume it can sanitize an arbitrary raw credential. Unknown callback exceptions
must be reduced to content-free outcomes before any Qt signal/worker error storage.

The missing behavior is a one-refresh credential draft and safe handoff/lifetime
in the two existing consumers. No persistent credential store,provider registry,
login workflow,new process owner,scheduler or updater is justified.

## Frozen AI-05Q1 source boundary

Own only `core/lmstudio_transport.py`,`core/lmstudio_discovery.py`,
`qt_app/lmstudio_connection_dialog.py`,`qt_app/ai_run_dialog.py`,focused new
`tests/test_lmstudio_discovery_auth.py` and
`tests/test_lmstudio_discovery_auth_ui.py`,plus public inventory/notes and affected
canonical journey/evidence. Keep settings/writers,POST/backend/context,shared
workers/Feedback and local model factory unchanged. One implementation owner.
Update affected source/test navigation only where a map actually exists;do not
export private navigation/configuration or modify the unrelated private app.

Add an optional collapsed authentication disclosure adjacent to model Refresh.
Label the masked field **Token for next refresh (not saved)** and explain that it
is used for one explicit model-list read. Keep the existing anonymous route and
one Refresh action prominent. No automatic connect/login/refresh on opening,
editing,Save,Forget,reopen or disclosure. Do not read files,environment,keyrings,
clipboard contents or another application's credentials. User typing/paste into
the control is the only product input;agent tests use generated non-secret markers.
Use no reveal/copy/report action for the value. Standard Clear is sufficient.

Extract/reuse C1's exact optional-token validator in its existing transport module
if needed,without changing accepted wire grammar. Empty UI text maps to None and
omits the new keyword for legacy injected anonymous callables. Do not trim,
normalize or silently accept a truncated token. A widget cap of4097 may reject
over-limit pastes;never cap to4096 and accidentally send a valid-looking prefix.
Reject invalid endpoint/token before worker dispatch,with a content-free message.

At explicit Refresh,clear the widget immediately and transfer only that invocation's
value into the original worker. Avoid token-bearing long-lived dialog/task labels,
repr,outcome/error objects or settings snapshots. A small local capsule/closure
may own the handoff;clear its retained references in finally,on dispatch failure
and when queued/cancelled work settles even if its callable never ran. Preserve
physical settlement before release/Close. Immutable Python strings/HTTP buffers
cannot promise secure heap zeroization;claim reference/lifecycle control only.

An address/provider change,Cancel,Close,Save/Forget/reload and privacy-capture hook
clear the unsubmitted draft. Save/Forget and analysis Run never read or pass it.
Pending original request retains only its captured endpoint/token until owned
cleanup;it cannot migrate to an edited endpoint. Repeat Refresh after success,
failure or cancel requires a new explicit token entry. Do not retain an auth cache,
auto-retry on401,refresh tokens,create/rotate a token or modify server settings.

Catch/sanitize discovery errors before AsyncCallTask stores or emits an exception
string. Preserve existing useful fixed status codes only through a finite known-code
mapping;unknown DiscoveryError/other exception text becomes a generic safe outcome.
Never carry a traceback/exception/raw response or token into Qt outcomes,Feedback,
logs,history,evidence,timing/settings or saved preferences.

A returned metadata observation that echoes the submitted credential in its
textual model/instance fields must be rejected before Qt delivery or model-key
selection. Put this small bounded validation beside existing typed discovery
validation,not in a new redaction framework. Do not rewrite or mask an identifier
into a different selected model. Conservative matching may refuse a coincidental
short-token collision;report an unusable observation without exposing the value.
The parser and anonymous discovery behavior stay unchanged. No previously saved
model preference or confirmed Image Knowledge is removed by this refusal.

Metadata authentication never supplies the image-analysis dispatch,provider
settings,LMStudioContext,evidence identity or a live execution grant. P1's normal
POST binding remains absent. Opening the preference modal from Run AI does not
share its unsubmitted token in either direction.

## Single final source validation

Implement the whole connected outcome and self-review before one final phase.
Use explicit fresh generated profiles/images/tokens and injected discovery responses.
No real credentials,existing profiles,actual LM Studio/model or published app probe.

Cover anonymous compatibility;valid one-use bearer handoff;invalid/control/space/
over-limit tokens;immediate clearing;Save/Forget/reopen never persisting a token;
endpoint/provider changes;one explicit retry requiring re-entry;queued cancellation,
dispatch refusal and physical Close;unknown exception/credential-echo responses;
Feedback capture through the existing hook;and no credential transfer to POST or
local AI. Validate original writers/settings history against generated marker leaks.
Inspect raw synthetic output/error/storage targets,not merely visible masking.
Report marker hashes/booleans rather than logging the generated token as product data.

Run the original C1 token-grammar subset if its validator is extracted,plus the
focused new typed/UI cases. Reuse unchanged parser/C2/POST/P1/S2/E1 campaigns unless
a touched dependency invalidates them. Do not repeat the entire suite or the old
passing package campaigns. Preserve failures and rerun only failed/invalidated checks.

Use the affected setup discovery and manual description source journey contracts.
Retain light/dark supported1080p default,auth disclosure,pending,held/cancelled,
success/reopen and privacy-capture states. Apply the New User Workflow Test,
compare the existing preference/Run AI hierarchy,and run the reviewed source-level
receipt gate. Scripted clicks are not a novice study or packaged acceptance.

Before source completion,perform selected allowlisted inventory/privacy,exact
source/runner/artifact pins,self-review,narrow public commit/push/anonymous readback
and applicable CI. No attached CI is not a pass. Reconcile affected delivery rows.

## Delivery and independent gates

Route only through `collectigen.media-organizer`. Organizer0.6.0 remains its
qualified preferences/anonymous-discovery release;Q1 is not implemented or shipped
by this plan. Create no binary/version for planning or evidence alone.

Read-only authenticated-discovery source work and eventual metadata-only delivery
are independent of P2's image-inference/JIT/model gate. They still need their own
applicable source,visible/package,startup/Close,saved-state,recovery,signing,
assets/feed/admission/CI and main/module README checks through existing builders.
Respect applicable original execution/owner holds;do not invent another updater,
unattended restart or model management operation. Missing actual credential/server
or an application-check authority blocks only that exact gate,not unrelated work.
No qualified discovery result establishes model loading,vision inference or memory fit.

Next action: implement Q1's two invocation-only discovery input consumers from
these frozen criteria. Keep durable token custody and actual image execution
outside this source step;retain all C3A/Root/Reader/fixture/private boundaries.

## Source implementation result

AI-05Q1 completed its bounded source implementation and evaluation on public
`81837b5d22519cbfb03fe76525f461bb71338b4c` (`codex/lmstudio-discovery-auth-source`).
Both original discovery consumers now have the masked one-refresh input. The
existing transport grammar and anonymous call remain unchanged. A small invocation
owner drops retained token references, sanitizes errors before worker delivery and
rejects credential-echo observations. Run AI also refuses a token if another writer
changes the saved address before Refresh. The preference writer and default absent
image POST binding remain unchanged.

96 distinct focused source cases pass across retained valid evidence, including
48 new generated UI cases and the original Setup save/reopen and manual generated
image/review routes. Nineteen light/dark source captures were inspected; both
source-component journey receipt gates pass. Initial collection/layout/progress
failures and their corrections remain retained. This is coordinator heuristic
review, not user acceptance or a novice study. All nine public changed files were
anonymously read back at their exact hashes. GitHub reports zero workflow runs,
checks or statuses for this commit; that is not a CI pass.

[Exact source/test/review/delivery evidence](patches/AI-05Q1-discovery-auth-source.json).
Organizer0.6.0 remains the shipped package. No real credential/server/model or
application entry was exercised; no binary/version/deployment was created.
Metadata-only package delivery is still open under its original applicable
application/owner, startup/Close, saved-state, recovery, signing and publication
gates. P2 and C3A remain separate.
