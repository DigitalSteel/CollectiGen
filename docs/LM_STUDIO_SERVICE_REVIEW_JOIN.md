# LM Studio original-service and review join

2026-11-15. AI-05M planning outcome; AI-05M1 implements the finite source-component
qualification below. Base: `51b33f18ef6fdd227cf0dfaef883c57747bb8de7`. L1's
preparation/backend is complete; persisted service/review integration is not yet
qualified. This planning outcome executes no profile, application or model work.

Product fit: verify that existing analysis and review services retain authority
over descriptions from the external backend, preserving confirmed facts and lineage.

## Existing connected path

Use the original public source, not the shared dirty application checkout:

1. `AIInterrogationService.analyze_batch` takes an injected backend, captures
   source/sidecar identity, performs fresh-evidence caching and routes new findings
   to `review_paths`. Use manual mode with `auto_merge=False`.
2. Its original `_consume_analysis`/`save_evidence` path persists `AIEvidence`
   through guarded `ImageRecord` sidecar writes. It does not export TXT merely
   because a description was generated.
3. `ImageRecord` reloads the actual sidecar; `accept_plain_language` performs the
   existing explicit description decision, using `ImageFindingDecisionService`
   and the original sidecar writer. Test this method, not an independently invented
   annotation editor or direct JSON acceptance write.
4. `ImageRecord.save_sidecar(force=True)` still checks loaded identity and repeats
   its stale guard before publication. Force is not a stale-write bypass. Do not
   register a defect from that parameter name without discriminating evidence.

No new persistence service, review model, history framework or provider factory
is needed to evaluate this path. L1 already supplies the backend and data contract;
its source and the J1/K1 campaigns remain unchanged and reusable.

## Profile and data isolation

The automation engine normally consults `core.paths` defaults/user authority.
Never execute this component join with the ordinary development profile or by
replacing its evaluator with a fake. Use the supported
`core.application_profile.bind_profile_root` before importing storage services.

Each component case runs in a fresh non-application Python process using the
current project interpreter and explicit public source root. The test driver
imports no product storage modules before binding. Create only a generated fixture
profile/defaults/user tree and generated images. Bind the empty defaults directory
first, then import `automation_rules.DEFAULT_RULES` and seed its canonical empty
document before the first evaluation; keep the production evaluator,
record loader, writer, decision service and evidence classes intact. No private
defaults, Local Only data, model files, real libraries or existing profiles are read.

Remove inherited test-path overrides from the child's environment, bind first,
and assert every canonical application/default/user/cache path stays in the owned
fixture scope before importing or calling the analysis service. Fail rather than
fall back to the source checkout's `data/user`. Retain raw component receipts and
failed fixture state. No Qt application, packaged launcher, Root/Reader/C3A trial,
live socket/model request, installer, GPU query or training worker is involved.

This small subprocess boundary isolates existing module-level profile binding;
it is test composition, not a new product runner or admission subsystem.

## Frozen AI-05M1 source-component outcome

Own only `tests/test_lmstudio_service_review_join.py` plus its affected public
inventory/source notes. The test may use a compact embedded child script in that
file; reuse stock subprocess/profile APIs rather than another runtime harness.
Existing backend/services/writers/factory/Qt remain unchanged. If a frozen join
criterion fails in product source, retain the exact failure and route a narrow fix
under AI-05 before claiming the join passed; do not silently stub or widen the test.

Seed fixture images and initial Image Knowledge through the original constructors
and sidecar writer. Include an existing confirmed description, valid raw-generation
evidence and unknown forward-compatible fields. Add exact TXT/embedded-image
sentinels. Use canonical generated identities if a case needs confirmed tags;
do not feed unregistered tag strings through pruning and call that data loss.

The injected dispatcher must run the unchanged codec's request/reply conversion
with synthetic text. No fabricated canonical result, fake `ImageRecord`, replaced
writer, automation evaluator or accepted-decision service may stand in for the
connected positive path. Dispatch count is explicit and no live endpoint is bound.

## Frozen final cases

- Original manual `analyze_batch` succeeds once, persists one unreviewed evidence
  record, returns the generated image in `review_paths`, and preserves the original
  confirmed description, raw generation data, unknown fields, TXT and image bytes.
- Fresh `ImageRecord` reload finds the exact provenance and undecided observation.
  Calling the original explicit acceptance method adds the chosen description,
  marks its decision and preserves prior confirmed prose. Reload again and verify
  the durable decision. This is a component decision, not visible UI acceptance.
- Repeating the same ordinary analysis uses original cache matching without
  dispatching or creating duplicate evidence. Assert the actual count and saved
  evidence identities, not only a skipped status flag.
- An uncertain transport failure invokes the dispatcher once, saves no evidence
  and preserves all pre-existing authority. A later explicit test invocation is a
  separate user-decision simulation, never an automatic retry inside the client.
- Cancellation with the ordinary exception path preserves the backend cancellation
  type and submission disposition; no evidence is saved. With partial-return mode,
  assert cancellation/no write and record the existing structured-uncertainty
  presentation gap separately. Do not label that gap resolved by a boolean flag.
- A sidecar change during dispatch wins; the original service's stale guard refuses
  evidence publication and retains the newer sidecar exactly. A source-byte change
  after backend completion is similarly refused by the service's source guard.
- A loaded review record made stale by another canonical writer cannot overwrite
  the newer sidecar during explicit acceptance. Retain the newer bytes and the
  failed in-memory draft; do not silently reload and replay it.

After implementation/self-review, run this one focused test file once. Every
child must report normal exit or an exact expected refusal, isolated path binding,
actual dispatch count and saved/reloaded file identities. Read back saved JSON
through the original record loader; keep recovery artifacts and failed receipts.
No arbitrary full suite, source UI capture or repeated L1/J1/K1 campaign.

Run stock selected-export inventory/privacy, owned diff review, clean narrow
public commit/push, exact anonymous readback and applicable CI. No runtime code,
software version or binary is expected for this qualification-only source child.

## Remaining production and delivery boundary

The generic Loading phase and partial-cancel presentation remain source integration
requirements under AI-05. Tests must record those existing limits without claiming
that the external model was loaded/stopped or that the UI presents uncertainty.
Opt-in provider routing, configuration/save/reopen, real entry/visible review,
failure/retry controls and fresh actual-server/JIT/model admission remain open.

M1 may close the finite original-service component evidence boundary while those
workflow requirements remain open. Keep the existing `collectigen.media-organizer`
builder/signing/updater route. Shipped Organizer 0.6.0 remains discovery/preferences
only. Source tests and pushes do not deliver an update; no standalone module ID,
evidence-only version bump or new manual-testing gate is introduced. Preserve all
C3A, Root/Reader, retained-fixture and unrelated owner/recovery restrictions.


## AI-05M1 source-component result — November 15

Public `da1381c3` qualifies this original-service path in eight fresh generated
profiles;all cases pass first run. Product code is unchanged. Original persistence,
reload,explicit acceptance/cache and stale-write/cancel/failure guards are exercised.
Stock890-member source inventory/privacy and three anonymous GitHub blob readbacks
pass;no attached CI is not a CI pass. [Exact receipts and limits](patches/AI-05M1-service-review-source.json).
Generic Loading and partial-cancel uncertainty are now observed component gaps,
owned by ready AI-05N;no visible UI or actual-server support is inferred.


## AI-05N source follow-through — November 15

Public `2c02668d` resolves the observed generic Loading and lost partial-cancel
source gaps through the existing callbacks and per-image results. All 36 affected
cases pass first run, including 13 generated original-service profiles and local
compatibility. Default typed cancellation remains intact. Five anonymous blobs
match; no attached CI is not a pass. [Exact receipts](patches/AI-05N-external-progress-cancel-source.json).
This qualifies callback/result data only; visible presentation, provider activation,
actual-server admission and signed Organizer delivery remain open. Shipped 0.6.0
remains discovery/preferences only. No model, user library or held native trial ran.


## AI-05O unified preparation result — November 15

Public `500f946b` retains N's immutable per-image external request disposition
through the original unified preparation description projection, result detail
and optional page-result field. Unknown means server work may continue; not-sent
and client cleanup failure remain distinct. Local outcomes omit the optional
serialized field. Seven fresh generated-profile cases pass first run, including
original cancellation, persistence and explicit retry without duplicate evidence.
Stock890-member inventory/privacy, six unchanged dependency pins and four anonymous
source blobs pass; no attached CI is not a pass. [Exact evidence](patches/AI-05O-preparation-disposition-source.json).
No provider or Qt workflow is activated. Manual consumer planning, visible saved
review, exact-server/JIT resource qualification and signed Organizer delivery remain
open; current0.6.0 stays discovery/preferences only. No held native trial ran.
