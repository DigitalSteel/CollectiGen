# AI-05 saved-selection source plan

2026-11-05. AI-05D completes this planning boundary. AI-05D1 is the next bounded
source implementation. It does not connect an AI provider or qualify runtime
delivery. Use exact public `38b4cf4baccef223db613115ce09bdc8aa70d38a`, including
the DATA-01S2 canonical writer guard. Published Organizer 0.4.23 remains unchanged.

Product fit: remember the user's explicit local-server/model preference while
preserving newer settings, existing AI choices, confirmed image facts and
external server ownership. Forgetting a preference never stops or unloads a model.

## Research and reuse decision

The source pins in the accompanying receipt bind the inspected public checkout.
The private `core/settings.py` has unrelated managed-settings work and is not
adopted, staged or treated as the implementation baseline.

- `core/settings.py::AppSettings._from_payload` validates the canonical settings
  document and preserves its unknown extensions. `_settings_writer` owns the
  guarded path, in-process/advisory lock and explicit publication scope.
  `_save_locked(..., _patch_payload=...)` owns exact history, readback and recovery;
  DATA-01S2 now refuses detectable late changes without entering restoration.
- The exact public `core/backend_connection_settings.py::BackendConnectionSettings`
  is an existing minimal extension of that same document. It demonstrates inert
  explicit-path construction, bounded observation, expected snapshot/digest,
  under-lock stale rejection and the canonical patch writer. This public copy is
  inspected directly; no private untracked copy is imported or adopted.
- That service is specifically bound to `ollama_metadata_connection`, its
  `_selection` decoder and `endpoint_network_allowed` policy. Its Save method
  cannot save LM Studio preferences without changing its protocol/authority.
  Do not broaden the Ollama API, copy an independent writer or add another file.
- `core/lmstudio_transport.py::_endpoint` already validates and normalizes the
  explicit loopback endpoint. Reuse that pinned internal pure helper without
  changing the client. `discover` must never be called by settings construction,
  observation, Save or Forget.
- `core/lmstudio_discovery.py::_text`/`MAX_ID` provide the exact bounded identifier
  rule. Reuse it for a declared preferred model key; it does not establish that
  a model exists, is loaded or can analyze images.

The unmet requirement is a separate typed LM Studio preference extension and
expected-snapshot edit contract over the canonical writer. A small service is
needed because the existing extension is deliberately Ollama-specific. Reuse
AppSettings and its writer/recovery unchanged; no new serializer, transaction,
registry, provider framework, credential store, updater or application is justified.

## Frozen namespace and stored meaning

Use one additive key in the existing settings JSON:

```json
{
  "lmstudio_analysis_connection": {
    "schema_version": 1,
    "endpoint": "http://127.0.0.1:1234",
    "preferred_model_key": null
  }
}
```

This is an illustrative synthetic value, not a default or discovered server.
Require an explicit loopback HTTP endpoint and port using C1's validator; do not
add LAN, TLS fallback, credentials, query or route support. Save a canonical
numeric endpoint. `preferred_model_key` is None or one exact bounded nonempty
declared key. No fuzzy/default/first-model selection. Missing preference is not
an unavailable model, and a saved key is not inference readiness.

Do not persist loaded-instance IDs, capability/loaded/readiness flags, hashes
inferred from names, authentication tokens, headers, prompts, images, evidence,
server settings or runtime management permissions. Loaded-instance identity and
actual capability must be refreshed and admitted by later callers. Retain prior
JoyCaption/Florence/WD selections and all other application settings unchanged.
Presence of this extension does not enable AI or change provider selection.

Reject unsupported schema versions, wrong types, invalid endpoints/keys and known
credential fields in this owned extension (`token`, `api_token`, `api_key`,
`authorization`, `password`, `credentials`, `headers`, case-insensitive).
This is a narrow schema guard, not universal secret detection. Preserve valid
unknown schema-1 fields and unrelated settings losslessly at the JSON-value
level; do not log or display arbitrary fields. Preserve unrelated provider
credentials without inspecting, exporting or rewriting their meaning.

## Frozen AI-05D1 service boundary

Own `core/lmstudio_connection_settings.py`,
`tests/test_lmstudio_connection_settings.py`, exact public inventory and
append-only source notes. Existing settings/writer, Ollama service, B parser,
C1 transport and their tests remain byte-identical. One primary owner.

Construction requires an explicit absolute settings path without `..` traversal;
no default profile/AppState/path discovery, directory/lock creation or file read.
Explicit Observe reuses the canonical redirect guard, settings byte bound,
strict JSON and AppSettings payload validation; it performs no write or recovery
replay. Absent file/key produces an explicit empty selection. A present null,
malformed or future-version extension is held, not silently treated as absent.

Return a frozen origin-bound snapshot with digest, immutable raw bytes/absence
and immutable typed selection. Hide raw bytes, endpoint, preferred key and origin
from repr; never expose a mutable payload dictionary. Copies remain detached.
The snapshot is local edit custody, not a portable artifact or server proof.

Expose explicit Save Selection and Forget Selection operations requiring the
expected snapshot. Bind snapshot origin to this exact explicit destination;
cross-file snapshots are refused even for equal bytes. Acquire the existing
`_settings_writer`, observe again under lock and compare exact bytes/digest with
the expected state before editing. Older/future/malformed/recovery-required state
stops for reload/review; no last-writer-wins, merge guessing or implicit retry.

Save updates only the three owned fields in a valid schema-1 extension, retaining
valid unknown extension fields. Forget removes only this key; it does not reset
other AI options, revoke a token, abort work or unload/stop a server/model.
Unknown/future schema is not cleared as a workaround. No credential argument or
network method is part of this API.

Prepare exact candidate JSON using the canonical writer's encoding/indent/newline
and `allow_nan=False` validation, then enforce MAX_SETTINGS_BYTES before history
or publication. This also holds nonfinite values in unknown fields instead of
silently emitting invalid JSON. Invoke the existing AppSettings patch writer
under the same lock; do not duplicate temp replacement, backups or rollback.
The original writer owns transactional readback. Return the exact accepted
snapshot after it succeeds without an additional fallible read outside that
transaction. Typed recovery refusal remains typed and content-free; never echo
raw file content, endpoint, key, secrets or filesystem exception details.

DATA-01S2's final observation is not atomic CAS against arbitrary later writers.
Keep that limitation explicit; this service does not manufacture a stronger lock.
Private managed-settings composition remains independently held and unchanged.

## Frozen final source verification

Use explicit disposable settings targets only. Isolate all settings/cache/history
roots before importing the public source. No real user settings/default profile,
Local Only, model, provider endpoint, OS credential store or native UI is read.

- Inert construction and explicit absent/existing Observe; bounded immutable
  origin/selection/raw snapshots, no writes or default-profile access.
- Save/Observe/Forget/reopen through the actual canonical writer, exact unrelated
  and unknown-field preservation, model-key None versus explicit key, normalized
  endpoint and unchanged existing AI selections.
- Cross-origin, stale, externally created/deleted, malformed/future schema,
  credential-field, invalid endpoint/key, duplicate/nonfinite JSON and size guards.
- No backup/publication on preflight refusal; late injected target change is held
  by DATA-01S2, newer bytes/history/prepared evidence remain, typed recovery and
  content-free errors survive the service boundary. Exercise relevant canonical
  readback/restore refusal through this new caller without repeating all 15
  unchanged writer tests.
- Network/client invocation, process, environment-secret lookup and credential
  persistence traps; actual files touched stay in the named synthetic root.

Review the four public paths/inventory/privacy, exact unchanged dependencies,
narrow commit/push/readback and applicable CI. Source success closes D1 only.
No UI capture, real socket/server request, model run, version/build or release
is required or implied by this isolated preference-service boundary.

## Remaining connected workflow and delivery

Real-socket/server qualification is a prerequisite to actual refresh, not to this
independent no-network source service. No synthetic server/native probe is
launched here, and C3A/Root/Reader/retained-fixture boundaries stay unchanged.

Later freeze the actual Organizer Setup/provider/model controls against current
source ownership. New settings can remain an inert preference until that consumer
is admitted. Visible Save/Forget/reopen, pending-refresh/stale-result rejection,
auth-unavailable guidance and distinct connection-versus-inference readiness need
their own actual UI evidence. Durable token custody is still unresolved; a saved
endpoint is not a remembered credential.

Keep AI-05A's JIT/eviction server-policy and exact vision inference/evidence
requirements. Hardware, cancellation, confirmed facts and native/package/novice
criteria remain incomplete. Runtime delivery belongs to the actual
`collectigen.media-organizer` consumer through existing export/build/signed update
and recovery owners; published 0.4.23 remains affected by BUG-335 until an exact
qualified update ships. No new LM Studio module or source-only version is created.

Next action: implement D1 only from public38b4cf4b, using the guarded canonical
writer and synthetic targets. Do not contact a server, store secrets, edit private
managed settings or enable AI/UI/inference inside that child.
