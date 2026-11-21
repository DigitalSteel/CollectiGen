# AI-05 Organizer preference consumer boundary

2026-11-05. AI-05E completes source ownership and integration planning. It
does not implement UI or qualify an existing server. Exact public source is
`75b76baaa9aa9b8a277c892d7a856df82503ed25`, including DATA-01S2's writer guard.
Private managed-settings and Learning/UI changes remain separately owned.

Product fit: keep the user's explicit server/model preference across ordinary
Organizer saves, then expose it through existing Setup tasks, preserving current
AI choices, confirmed image facts, external runtime ownership and recovery.

## Actual owners and reuse decision

Static source inspection, not a UI execution or novice acceptance review:

- `qt_app/pages.py::SetupPage` owns Setup > AI Tools & Models, its Describe
  Images task, description model/device controls, pending changes and
  `save_ai`. Its `_save_preferences` and `save_ai` use the same long-lived
  settings object. Existing search/navigation and preparation/Rules return
  routes stay with that owner; no new top-level workspace or dependency panel.
- `core/settings.py::AppSettings._from_payload` retains unknown JSON extensions
  in `_extra`. Ordinary `_save_locked` starts from that in-memory snapshot,
  preserving selected separately owned extensions from the current locked file.
  It explicitly protects Ollama's extension, but currently lacks LM Studio's key.
- `core/lmstudio_connection_settings.py::LmStudioConnectionSettings` owns the
  separate typed preference snapshot and explicit Save/Forget transaction.
  Construction/Observe never refresh a server or select an inference provider.
- `core/ai_interrogation.py::PLAIN_LANGUAGE_MODELS` offers JoyCaption and Florence;
  `configured_plain_language_backend` branches to Florence, otherwise JoyCaption.
  `qt_app/ai_run_dialog.py::RunAIDialog._model_ids` reads that current selection.
  Therefore adding an LM Studio string to the existing combo would incorrectly
  enter a local-model path. Preferences must remain inert until a separately
  admitted provider/adapter integration exists. Do not insert an unsupported ID.

Reuse the existing Setup task and preference service after its writer composition
is safe. No new settings file, generalized provider framework, credential store,
updater, process manager, model installer or standalone module is justified.

## Newly discriminated integrity gap: BUG-336

Three disposable actual-source cases use explicit paths and isolated cache/user
roots. One fresh-load control preserves the saved selection. Two cases reproduce
failure: AppSettings loaded before service Save subsequently erases the new key;
AppSettings loaded before service Forget subsequently resurrects the old key.
Both ordinary saves report success. This is preexisting in-memory snapshot
composition, distinct from BUG-335's target change after temporary preparation.
No thread race, server or UI execution is needed. These are retained failing
product expectations, not three passing product checks or a user-data incident.

AI-05D1's frozen independent service boundary remains complete. Its source is
not yet wired to an actual Organizer consumer or shipped. The published 0.4.23
does not include this new preference service; do not claim an observed installed
LM Studio preference-loss incident or advertise source-only support.

## Frozen AI-05E1 source fix

One observable outcome: ordinary AppSettings saves preserve the current locked
`lmstudio_analysis_connection` value or absence regardless of stale `_extra`.
Depend on exact public75b76baa and DATA-01S2; one primary owner.

Own only `core/settings.py`, one focused regression module, public inventory
and append-only source notes in a clean public child. Add the narrow current-file
extension-preservation rule alongside the existing Ollama rule. If present, copy
the entire JSON value; if absent, remove a stale in-memory value. Ordinary saves
must not decode, normalize, clear, print or silently repair an unknown/future
owned extension. The explicit preference service still refuses such edits.
Preserve the existing explicitly authorized recovery-replacement behavior;
do not broaden it or use it for normal Save/Forget. Keep serializer, lock,
history, late currentness guard, readback and rollback unchanged. No generic
unknown-field merge, private managed-settings adoption or UI/provider work.

Final checks after implementation: turn the two retained counterexamples into
regressions; retain the fresh-load control; exercise stale changed preference,
present future/unknown extension, absent preference and recovery-replacement
semantics. Verify ordinary unrelated choice saves, service Save/Forget/reopen,
and relevant late refusal/readback recovery through this caller. Reuse valid
D1 46-case and writer 15-case evidence; rerun only affected cases. Review exact
source inverse, inventory/privacy, narrow push/readback and applicable CI.
No server, real settings, Qt/native/Root/Reader/C3A trial or package is required
for this bounded source prerequisite. Source success cannot close runtime delivery.

## UI and connected workflow gates

After E1, freeze a concrete UI implementation child against the then-current
clean public Setup owner. Its inert preference panel must show endpoint and
declared preferred key, explicit Save Connection/Forget Connection and saved,
pending, stale/reload, malformed/recovery-required and unavailable states.
Keep Save AI Configuration's existing local-model choices distinct. Saving a
connection never enables AI, runs analysis, confirms facts or manages a server.
Opening Setup and reopening saved configuration perform no automatic request.

Closest mature contracts are `setup-configure-ai-descriptions`,
`setup-select-ai-tag-models` and `rules-ai-preset-setup-return` in UI_JOURNEYS.json.
Retain their task hierarchy, advanced disclosure, explicit save and return
semantics. The UI child must update the affected journey, inspect actual visible
states at synthetic 1080p and exercise original entry > edit > Save > unrelated
save > reopen > Forget > reopen, stale/recovery refusal and pending Close.
Retain New User Workflow Test findings and required review receipt. Existing
Setup tests and navigation/return tests are consumers, not permission to rerun
the whole suite or treat injected/private handlers as visible qualification.

Actual refresh waits for exact socket/Windows/server and cancellation/drain
admission from AI-05C. Durable token custody remains unresolved; offer honest
authentication-unavailable guidance rather than persistence or fallback.
Inference separately needs exact provider routing, model/capability/settings,
JIT/eviction policy, job/evidence/review and image-scope qualification from A.
Do not combine these into the preference panel or infer readiness from discovery.

## Delivery and next action

AI-05E is a private planning/evidence deliverable, no runtime version or binary.
E1 is a source prerequisite routed to actual `collectigen.media-organizer`;
actual consumer adoption, qualified startup/Close/UI/saved state/recovery,
export/build/signed update/feed/assets/README/CI remain open. Existing 0.4.23
assets and immutable releases stay unchanged. No new module or updater.

Next action: implement E1's exact writer-preservation fix and focused synthetic
regressions from public75b76baa. Keep unrelated ownership and all retained
C3A/Root/Reader/native/probe restrictions intact.


## BUG-336 delivered verification — November 15

The original E1 next-action paragraph above records its planning checkpoint.
Organizer0.6.0/source43a66a2 now ships the byte-identical qualified writer and
preference service. Existing visible bundled preference Save/normal Close/fresh
reopen and signed delivery evidence remain valid. Two new headless stale-object
Create/Forget-to-ordinary-Save cases pass with the shipped Python and classes;
all81 loaded file-backed modules match the qualified archive. The original13
regressions are reused;the two overlapping principal cases are not additive.
[Exact acceptance and limits](patches/BUG-336-060-DELIVERY-VERIFICATION.json).

BUG-336 is resolved in that shipped scope. No new full GUI ordinary-save button
sequence,user study,installed update/rollback,private-source adoption or native
application/Root/Reader/C3A execution was performed. No duplicate package/version
is needed. Parent AI-05 actual image execution and P2 policy/cohort gates stay open.
