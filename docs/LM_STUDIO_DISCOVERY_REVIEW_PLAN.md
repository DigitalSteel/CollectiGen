# LM Studio model-list review: connected implementation contract

AI-05G is a completed planning deliverable. AI-05G1 owns implementation of
this connected source workflow. AI-05 remains open for actual image analysis,
exact server/model qualification and packaged delivery.

Product fit: inspect the user's chosen local server and choose a declared model
without changing the current AI provider, loading a model or altering image facts.
Reuse the existing preference editor, discovery client, immutable descriptors,
canonical settings writer and ordinary Qt worker settlement.

## Source ownership and reuse

Public Organizer source `15e4e8c512a946861763a956bb0006c2a243fb33` is the
known complete preference-editor composition. Its
`qt_app/lmstudio_connection_dialog.py::LmStudioConnectionDialog` currently has
Reload/Save/Forget and a single AsyncCallTask with physical-finish delivery.
It does not call discovery. Keep existing unrelated AppSettings preservation.

That exact source includes `core/lmstudio_transport.py` blob
`f94c104815c1a6b895b0bbb477c8e88833215d79`, identical to the published C1 blob
at `6e20971f6bbba8cafe4d96f5145fea7742d9f53c`. Reuse `discover(endpoint, token=None,
cancelled=..., limits=...)`, its fixed GET and request-owned physical cleanup.
No new HTTP client, request worker type, retry engine, server scanner or SDK.

`core/lmstudio_discovery.py::ModelInventory` already separates model keys,
loaded-instance IDs and missing capability claims. Its `model` and
`loaded_instance` methods are separate selectors. Reuse these records and the
canonical `LmStudioConnectionSettings` selection writer. Do not reconstruct
identity from display labels or filenames.

[Official model-list API](https://lmstudio.ai/docs/developer/rest/list), read
November 14, documents a parameter-free GET, model keys, loaded instances and
capability declarations. Those fields are server claims, not tested inference
readiness. This is a dated observation of mutable documentation, not an exact
server/version qualification. The compatible models listing lacks the same
explicit metadata contract; retain the existing native-v1 route.

## Frozen connected outcome for AI-05G1

From the original Setup entry, open the existing connection editor. Enter a
numeric-loopback HTTP endpoint with an explicit port. Choose Refresh Models.
Show the returned model list and select a model key; Save Connection remains a
separate deliberate action using the original origin-bound snapshot. Reopen
shows the saved endpoint/key while clearly saying the server has not been
checked in this new editor session.

Refresh operates on the explicitly displayed endpoint, including an unsaved
valid edit. It does not save anything. Results belong to that submitted endpoint
and that editor generation. Editing the endpoint, Reload, Forget, another
accepted refresh, or closing revokes any previous result/selection authority.
Never silently transfer a returned list to a newly typed endpoint.

Keep the existing preferred-key text entry available for offline use. A declared
model selection copies its exact key into that field; it does not select a loaded
instance as an inference target. Loaded state and advertised Vision/Unknown are
secondary details. Do not label either Ready, Supported or Qualified.

The default layout gains one Refresh Models action and a bounded results view
inside this existing editor, rather than a new Setup page or backend chooser.
Keep Save/Forget as preference actions and Refresh as an observation. Empty
results, missing preferred key and a server with no loaded instance must remain
usable states. Compare geometry/action placement to the mature F1 editor and
existing Setup dependency refresh before changing UI code.

Reuse AsyncCallTask/start_qt_delivery_task and its physical-finish settlement.
One operation at a time: preference writes and discovery cannot overlap.
Disable endpoint editing and Save/Forget during a request. Cancel signals the
request-owned cancellation event. Close requests cancellation, suppresses late
presentation, and completes only after the original task physically settles.
No busy join on the UI thread; no detached request retained after editor exit.
Existing submitted settings writes retain their original no-abandon semantics.

Use the current fixed-GET adapter directly within that existing task. Refresh
runs only after the visible user action. Construction, entering Setup, preference
Reload and reopening must not contact a server. No timer polling, retry,
redirect/proxy fallback, management endpoint or inference request is added.

This first consumer supplies no bearer token and stores no credential. A server
requiring authentication yields a clear unavailable state explaining that this
consumer has no credential entry yet; manual endpoint/key saving remains usable.
Do not infer anonymous authorization from an error or prompt for tokens in logs.
A separate secret-custody decision is needed before adding an auth affordance.

Transport/parser errors map to concise fixed messages, with explicit Refresh
available after settlement. No raw response body, exception text, local model
path, credential, private server log or arbitrary diagnostic payload is shown or
retained. On failure, no previous observation remains current. The preferred key
remains the user's draft, and unrelated saved AI preferences are unchanged.

## Ownership and one final validation

Own the existing dialog, a small new focused consumer test module, the affected
journey contract and source inventory/notes on a clean public source branch.
Use a new core helper only if correlation/state cannot stay small in the dialog;
reusable parsing/transport stays in core and existing modules stay unchanged.
Do not adopt the shared dirty D checkout or overwrite current released Organizer
source. Source implementation may use exact F1 as its explicit branch parent;
actual release integration must reconcile that finite delta into the current
allowlisted Organizer exporter, preserving newer 0.5.8 fixes.

Write the connected implementation before one final validation campaign:

- Original Setup entry to explicit Refresh, declared-key selection, separate
  Save and fresh reopen; no implicit requests and no provider activation.
- Empty list, missing key, unloaded model, unknown capability, authentication
  refusal and malformed/unsupported reply remain distinct fixed states.
- Endpoint edit invalidates old results; no stale or foreign completion can
  update the current selection or preference snapshot.
- Cancel/Close during delayed discovery; one accepted task, no duplicate retry,
  physical settlement before close, and original preference-write protection.
- Inputs and unrelated AI preferences remain unchanged except the explicit saved
  endpoint/key. No credentials, inference or server-management calls occur.
- Affected synthetic 1080p states and ordinary visible controls receive the
  repository New User Workflow review; record unresolved states honestly.

Use injected discovery for source/UI cases. Do not repeat B's 57 parser or C1's
74 transport cases absent invalidating edits. Real socket/server behavior is a
separate finite integration result, not established by mocks. Test only after
the connected implementation is complete. Preserve initial failures and rerun
only failed or fix-invalidated criteria. No new app/Root/Reader/C3A probe is
allowed by this planning document. Existing execution boundaries still apply.

## Delivery and completion boundary

The route is the existing Media Organizer component, not a new LM Studio module.
G1 can close its frozen source boundary while product delivery remains open.
A public source commit is not an installed update. Before release, reconcile the
finite delta with current Organizer, build/sign through its existing exporter,
qualify applicable startup/saved-state/Close/recovery and updater admission, then
publish/read back assets and README links. Do not bump a version for planning,
evidence retries or an unconnected experiment.

AI-05 inference remains separate: external-runtime JIT/eviction policy, exact
model/revision/projector and image request/result review, provenance/cancellation,
secret custody when needed, hardware measurements and connected packaged
acceptance. Discovery must never be used to waive those criteria. None is a
manual-testing hold on this bounded source implementation.
