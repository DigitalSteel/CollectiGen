# LM Studio manual analysis consumer

2026-11-15. AI-05P planning deliverable, based on public
`500f946bce9f97b93e963f37a325f70b24c6389d`. No application, profile, server,
model or image is accessed by this plan. [Pinned ownership evidence](patches/AI-05P-manual-consumer-plan.json).

Product fit: connect a deliberate external description request to the existing
selected-image job and review workflow, retaining confirmed facts, external
runtime ownership and recoverable results.

## Reuse and actual gap

`RunAIDialog` already owns selection, history admission, long-operation ownership,
worker delivery, failed-only retry and review routing. Its `_model_ids`,
`_ensure_capabilities`, `_start`, `_set_busy` and result summary assume local
models; blindly putting an external key into `plain_language_model` would fall
through the existing factory to JoyCaption. Keep that local setting/factory intact.

Setup already opens `LmStudioConnectionSettings` at an explicit injected path or
`DEFAULT_SETTINGS_PATH`. Reuse that same service/path rule and original connection
editor; do not write another settings document or save tokens. Discovery returns
immutable declared model keys, advertised vision and loaded-instance IDs; it does
not qualify execution. The preference stores a key, not a loaded-instance grant.

`LMStudioContext` and the existing injected backend produce attributable evidence.
N retains progress and typed cancellation details; O carries them through original
`UnifiedPreparationService` results. Existing source/sidecar stale guards, review
and history remain the only persistence authority. Reuse all of them.

The missing consumer is explicit per-run provider/model choice and binding into
that original route, with an honest unavailable state before live execution is
qualified. No new provider registry, scheduler, resource lease system, settings
writer, HTTP implementation or updater is justified.

## AI-05P1 frozen source outcome

Owned application paths: `qt_app/ai_run_dialog.py`, and only the necessary helper
in `core/lmstudio_backend.py` if typed invocation validation cannot stay in its
existing context. Add focused `tests/test_lmstudio_manual_consumer_ui.py`; extend
the affected goal-led `docs/UI_JOURNEYS.json` contract and public source inventory/
notes. Change Setup copy or the existing connection editor only if it incorrectly
advertises the resulting build. Do not redesign the dependency dialog or factory.
The primary owns integration; one owner, no delegated file overlap.

Use one explicit per-run description-provider choice, defaulting to the existing
local adapter. LM Studio selection must never overwrite local model settings or
automatic-analysis behavior. The first external route is description-only: disclose
and disable tag confirmation/preferred-caption application and mixed local tag
execution for this run, restoring the prior local draft when switching back.
Keep force/cache/age and explicit image-scope choices where already supported.

Read preferences only after deliberate external-provider selection. Reuse the
original connection editor for Save/Forget/reopen and retain stale/schema/recovery
refusals. Refresh is explicit, cancellable metadata GET; opening or reopening does
not contact the server. Saved key preselection does not silently select an instance.
Show declared key, exact observed loaded-instance and advertised vision distinctly.
Reject absent/ambiguous instance selection, missing or non-LLM model, unknown/false
vision and changed endpoint/key/selection. The user chooses among multiple instances;
never take the first loaded model or infer revision/quantization from a name.

Reuse `RunAIDialog` constructor injection for the explicit preference service,
discovery callable and description dispatch callable. Resolve the normal preference
path lazily as Setup does; discovery may reuse the existing GET client after Refresh.
The default description dispatch is absent. In this source cohort, an injected
callable is a synthetic test dependency, never proof of live execution admission.
Without an admitted host binding, show a useful qualification-unavailable state
and do not start a job or POST. No boolean permission flag, token-shaped grant or
new persistent readiness registry substitutes for P2.

For the injected cohort, freeze endpoint/key/instance/context/prompt/output settings
at explicit Run. Use bounded plain description context, not local JoyCaption-only
settings or implicit confirmed-fact grounding. Preserve original scope/history
admission and task ownership; bypass local download/model readiness, local load/
unload, automatic acquisition and memory-pressure retry only for this external
request. Do not remove shared task exclusion or infer external GPU headroom.
Choose no local lifecycle hooks, dispatch once and retain original cancellation/
settlement. No automatic retry after unknown outcome, disconnect or stale selection.

Report preparation/request/checking/saving rather than model loading. No local
cold-load estimate or 'Paused safely' text may imply the external server stopped.
Use O's per-image unknown/not-sent and cleanup detail in summary/result rows and
accessible text. Close cancels only owned client work and follows existing physical
worker delivery/retirement; preserve completed evidence and the exact retry scope.
Unknown outcome warns that server work may continue. Recheck selection explicitly
before retry; retain request/result correlation and existing evidence cache guards.

A successful generated response reaches the original unreviewed evidence writer,
visible Review action and original explicit description decision/Save/reopen route.
It never auto-confirms prose or exports TXT merely because a request succeeded.
Preserve existing raw generator evidence, unknown fields, confirmed prose and image
bytes. Failed stale writes preserve the newer record and pending review draft.

## Single final P1 qualification

After the whole source consumer is implemented and self-reviewed, run focused
original Qt-entry cases with generated profiles/images and injected discovery/
dispatch. Do not launch the published Manager/Organizer, control the user desktop,
contact an actual server, load a model or access any real/Local Only library.

Exercise Local default and switch-back; absent preference/dispatch; Save/reopen
without network; explicit Refresh/cancel/late-result/Close; ambiguous/stale model,
instance and vision; one generated description through visible review and saved
reopen; timeout/not-sent/unknown/cleanup failure; explicit retry without duplicate
evidence; pending Close and source/sidecar/review stale guards. Check ordinary local
factory/readiness behavior remains unchanged. Reuse N36/O7 and unchanged codec/
transport/preparation checks unless a changed dependency invalidates them.

Use the collectigen-ui-review New User Workflow Test at affected 1080p states;
compare the existing Run AI result/review hierarchy, record action clarity,
uncertainty, progress, recovery and untested states. Register the new goal-led
journey and run its reviewed-receipt gate. Injected callback success is source UI
qualification, not actual-server or packaged acceptance. Update only affected
navigation map references if entry/owner/test relationships change.

Before a source checkpoint: selected allowlisted export/inventory/privacy, exact
source identity, narrow clean public commit/push/readback and applicable CI.
No reported CI is not a pass. Keep private shared application sources untouched.

## AI-05P2 separate actual execution and delivery gate

Retain the settled [protocol policy boundary](LM_STUDIO_DESCRIPTION_PROTOCOL.md).
A fresh loaded-instance GET cannot atomically prevent JIT loading or eviction.
Before any actual POST, require exact server/version policy evidence preventing
implicit loading/eviction, or separate explicit authority for the concrete effects.
Do not inspect user settings, change the server or run a trial merely to fill this
field. Missing evidence blocks live binding only; P1 synthetic source work may proceed.

The actual cohort must bind exact vision model/revision or honest unknown,
quantization/server/runtime and effective context/output settings; approved generated
input; invocation-only credentials; bounded cold/warm timing and RAM/VRAM; ordinary
cancellation/disconnect/reconnect/stale selection and original persisted review.
No quality, tags, reconciliation, training or generation support transfers from it.

Runtime delivery remains `collectigen.media-organizer`. Organizer 0.6.0 is still
preferences/discovery only. After live/source/visible gates pass, use the existing
exporter/builder, authenticated rollback and signed updater-compatible release;
verify exact package entry/saved/Close/recovery, assets/feed/admission/CI and main/
module README download/checksum links. No source-only or retry/evidence version.
Parent AI-05 remains open until its complete workflow and delivery criteria pass.

Next action: implement P1's injected manual source consumer against these frozen
criteria. P2 stays blocked at its exact policy/cohort evidence boundary. Preserve
C3A/Root/Reader/retained fixtures and all unrelated ownership/recovery restrictions.


## P1 source result — November 15

Public `f11baee9` implements the injected manual consumer in the original Run AI
dialog without changing the local factory or automatic provider. Ten distinct
generated cases pass after retained fixture/frozen-criterion corrections. Thirteen
inspected source states pass the stock reviewed-journey gate at source_component
level,including original review decision/Save/fresh editor reload and explicit
failed-only retry without duplicate evidence. Normal dispatch remains absent.
Stock891-member source inventory/privacy,eleven unchanged dependency pins and four
anonymous GitHub blobs pass;no attached CI is not a pass. [Exact evidence](patches/AI-05P1-manual-consumer-source.json).

The fixture constructs the original source Run AI dialog and connects its Review
result to the original editor;no full main-window/published application entry,
actual model/JIT/resource/credential or native enrollment/package/recovery acceptance
is inferred. Existing OperationJournal is used;native history remains unqualified.
Shipped Organizer0.6.0 stays discovery/preferences only. P2 remains item-specifically
blocked;continue independent ready work without another held native probe.
