# Training and Generation completion — 2026-09-17

The user requested full implementation of both milestones, followed by a combined
bug, UI and workflow check and necessary corrections before one final testing
handoff. This continues `UI-06` / `UX-01` and the existing Training, Models,
Generation, editing and video owners in [ROADMAP.md](ROADMAP.md).

Product fit: complete the collection-to-training-to-generation cycle through
canonical collections, plans, packages, model identities, jobs, recovery and
unreviewed Ingest results. Dataset owns collection membership; Training owns its
working review; Generate owns its generation drafts. Existing explicit launch,
resource acquisition, privacy and result-verification boundaries remain intact.

Starting checkpoint: `b65ee1a3`, following Generate `fc4df518`; clean checkout.
Prior evidence remains valid only for unchanged behavior and inputs. Earlier
first-scope deferrals are being reconciled against this newer full-completion
request; they are not automatically grounds for excluding requested work.

## Post-checkpoint regression and legacy workflow audit

The user reported a development-checkout startup failure after `9f7234e0` and
requested a broad bug and obsolete-workflow audit. The original checkpoint's
passing screenshots did not cover the actual launcher interpreter. This audit
uses synthetic profiles and fixtures only; no user library, Local Only content,
installed AI runtime execution or new downloads are included.

Product fit: restore reliable startup and keep the shared Models → Generate →
Ingest workflow coherent, preserving image/video drafts, exact results and
source-preserving review. Training owns its drafts; Dataset still owns collections.
Consistency review: retain the shell's shared command ownership and Training's
retained-draft pattern; extend the existing model group's local Save/Discard
pattern to library and resize folders. No parallel registry or result authority
is introduced.

The inspection covers startup/runtime selection and shared command ownership;
the recent Generate/Training/model/video code and direct consumers; model-family
selection; image versus video draft navigation; Problems/Remix/Animate handoffs;
refinement versus faithful output summaries; and busy Ingest admission. Existing
contextual Dataset actions and image-only Resolution remain intentional: they
carry selection or describe a different transformation, rather than duplicating
the new primary workspaces. No whole-product absence-of-bugs claim is made.

Confirmed corrections are tracked as `BUG-275`–`BUG-281` and `BUG-283`:

- The source launcher previously rejected a stale bundled runtime, then selected
  a system Python instead of the project environment. That actual fallback used
  PySide 6.11.1 and reproduced the reported deleted `QAction`; project PySide
  6.11.2 did not. Source launches now prefer `.venv`; distributed packages retain
  their strict bundled-runtime validation. File/Help menus and their actions
  receive explicit durable ownership, including Exit and About. The development
  setup script also enforces the current Python 3.11 minimum before installing.
- Models with multiple role/family declarations passed their parent dialog into
  the selector's family argument, producing an empty picker. The parent is now
  explicit, preserving the exact model identity and real choices.
- The saved generative-refinement summary claimed a faithful Lanczos resize.
  It now describes the second generative pass, its effective step count and
  possible detail changes, followed by a separate faithful resize when needed.
- A busy Ingest could reject a generated-image preview after Generate closed.
  Admission is now explicit; refusal retains the result and draft with retry
  guidance. Pending duplicates and stale receipt changes are rejected.
- Selecting a video draft replaced the image workspace pointer. Image reentry
  now selects the retained image draft without discarding either media kind.
- Synchronous Ingest planner/worker launch failures now release the reserved
  activity and restore controls through the existing failure/retry path.
- Video preview shutdown now reports worker completion once even when the
  worker finishes before its polling timer receives the close event.
- The legacy global folder reload is replaced by group-local Discard Changes
  actions. Discarding library or resize settings preserves unsaved AI-model
  choices on other Setup panels.

Verification map: actual Windows fallback-binding startup/collection/menu probe;
normal themed startup and command dispatch tests; focused model/output and
busy/stale/result handoff regressions; the recent workflow test modules plus
shared shell consumers; and the full synthetic 1080p UI matrix. The complete
repository test suite, user data, live generation quality, GPU benchmarks and
distribution qualification are outside these checks. Detailed final evidence
is recorded below.

The audit also repaired synthetic-test lifecycle and stale UI expectations.
An initially aborting combined run was reduced to two Setup editor tests: each
passed alone, but teardown deleted a parentless control before its owning page
finished closing. The opt-in Qt scope now closes every owned root before
deletion and retires application owners before plain Qt controls; existing
pre-existing-window and native-child exclusions remain. Both top-level listing
orders and the causal pair pass, followed by all 159 Setup tests. The full UI
harness now checks actual Ingest scope independently of obsolete count suffixes,
rejects the retired Dataset training-plan entry, and includes the contextual
Add to Collection action. These are test corrections, not restored legacy UI.
Setup coverage now includes separate analysis, description, generation, upscale
and model-location tabs, with Help retaining support commands.

The broader same-process Qt abort remains open as `BUG-282`: fixing the causal
two-test teardown does not establish its cause. Module subprocesses are used to
complete the bounded audit without treating an aborting run as a pass. The
initial public-source determinism assertion was also invalidated by concurrent
edits between its two exports; its final frozen-source rerun passes.

Retained final evidence under `.tmp/regression-audit/`:

- `module-runs/results.json` records all 76 isolated module invocations and
  their logs/XML. All 1,150 cases pass using the successful frozen-source
  replacement `public-source-frozen-01.xml` (25 tests) for the invalidated public
  export run. The initial failure artifacts remain intact. The inventory is
  `final-test-modules.txt`; `verified-inputs.json` retains owned executable hashes.
- `planner-final.xml`: 30 planner checks pass. The source launcher now maps to
  runtime/startup contract checks rather than remaining an unknown path. The
  startup navigation map validates with 348 targets and zero errors.
- `startup_probe.py` reproduces normal Windows startup using isolated profiles.
  The actual fallback binding (PySide 6.11.1) passes two identical aggressive-GC
  File/Help menu cycles after the ownership fix. The project PySide 6.11.2 normal
  themed startup and command checks also pass. Bundled runtime repair and a
  distributed artifact are not part of this source fix.
- `generate-ui-02/report.json`: 23 Generate, Remix, video and AI Setup states
  pass with zero layout findings. Request, generative upscale and model-browser
  captures were visually inspected; source preservation and task admission are
  additionally covered by behavior tests.

The later folder-discard correction replaces its earlier ten-case module result
with eleven passing focused tests, including all four visible discard controls,
application/resize reload, retained AI drafts and unchanged save authority.
`final-coverage-02.json` records 1,151 affected cases plus 30 planner tests, with
the worker-reported folder follow-up identified separately;
`verified-inputs-final.json` retains the final owned executable hashes.

`full-ui-07/report.json` completes all 194 full-application captures with zero
layout issues. Its final raw status remains failed solely because its obsolete
seven-page inventory omitted the captured Generate and Training pages. The
runner now shares one workspace-name list between capture and inventory.
`full-ui-07/inventory-reconciliation.json` independently validates the retained
194 unique captures against the corrected inventory, with no missing or extra
views, and records the unchanged raw report's SHA-256. No failed result or
fingerprint was rewritten. This inventory-only correction did not change
capture logic or application inputs, so the completed captures were reused.
Final full-shell Generate and Model Locations captures, plus light/dark
Generate and local folder-discard captures, were visually inspected.

The initial same-process runs are explicitly failed, not superseded by a claim
of full-suite success. `BUG-282` remains open. Normal user workflows, live model
output quality and distribution acceptance remain separate.

**Best steps for testing this audit:** Relaunch `Start_CollectiGen.bat` from the
development checkout and open File/Help, Generate and AI Setup. Choose a model
and switch between retained image/video drafts if available. With a retained
verified result, a busy Ingest should keep the Generate result available for
retry. Stage folder edits in different Setup groups, then discard one group's
edits and confirm the other draft remains. These checks require the user's
normal profile; no new generation, downloads or library changes are required.

**Training launch limitation (`BUG-284`):** During final review, the separate
Training task reported stale owned-code qualification. Static comparison here
confirms five current source files differ from the recorded execution profile;
the existing `training_execution_owned_code_changed` guard blocks launch. The
Training continuation owns the repair and fresh native qualification. This
audit does not bypass the guard or certify current local Training execution.

## Ownership and change-to-check map

| Boundary | Owner and implementation review | Selected evidence and gate |
| --- | --- | --- |
| Training collections, draft/configuration/package, run/recovery, registered-model handoff | This task; bounded independent lifecycle audit before fixes | Exact affected Training core/Qt tests, connected synthetic journey, light/dark 1080p states. |
| Generation result comparison/iteration/chaining, crop context, contextual models and companion setup, trigger prompts | Generation milestone task; disjoint internal workers | Its explicit affected source/test map and retained synthetic execution/failure evidence; final combined review follows implementation. |
| Broader model/media capabilities, presets/wildcards, outpainting and conditioning | Generation scope reconciliation against latest request and canonical adapter/design prerequisites | Implement qualified contracts without inferring execution from catalog labels; record concrete remaining authority or dependency boundaries. |
| Shared shell/commands, final connected review and index | This task; shared edits agreed before writes | Nine-page shell smoke after shared changes; actual selected-state, busy/cancel/close/reopen and exact lineage checks. |
| Intermittent activity-strip assertion and Setup teardown failures | Independent read-only investigation; fixes assigned after causal evidence | Smallest reproduced failure, affected lifecycle regression; retry alone does not resolve a failure. |
| Public-source runtime closure | This task owns explicit manifest entries and focused regression | Inspect only reviewed source/test/tool paths; no private-default read, export or publication. |
| Temporal video asset, receipt-bound Ingest copy and default playback | This task; Generation owns runtime/graph/execution/receipt | Real synthetic CFR/VFR/corrupt MP4, exact lineage and source preservation, no-clobber/journal recovery, isolated decoder limits, paged light/dark UI. |

The initial inspection found that the explicit public-source manifest omits the
new Training and Generate runtime modules. Reconcile this `BUG-246` boundary
before handoff so a future authorized source export retains the implemented
workflows. Source-manifest maintenance is not a release qualification claim.

## Completion boundary

Implementation, relevant automated checks, source review, affected UI inspection
and one combined bug/workflow pass must finish before the user testing handoff.
Do not mark human comprehension, live GPU quality, unsupported adapter execution,
resource acquisition or distribution as verified by synthetic evidence.

The existing [Training ledger](TRAINING_SECTION_IMPLEMENTATION.md) and
[Generate ledger](GENERATE_SECTION_IMPLEMENTATION.md) retain earlier evidence;
this document will record the full continuation and combined final review.

## Final implementation and verification

The accepted Training/Generation source implementation is ready for the
consolidated user workflow test below. Both coordinators completed source review
and froze their changes before the local checkpoint. The app version remains
`0.99.0-alpha.1`; this is a local source milestone, not a new release or rebuilt
portable distribution.

| Completed boundary | Retained final evidence |
| --- | --- |
| Dataset collections → Training drafts/configuration/packages, reopen/recovery and exact model handoff | 265 combined affected checks, plus the later 11 shared shell/handoff checks; 23 inspected Training states. |
| Image prompts/presets, model components, repair/masks/outpainting, refinement/final sizing and result iteration | Generation's 223 integrated checks, supplemented by later exact final-size/lineage and recovery tests; 23 final inspected views in `.tmp/generate-section/visual-final-08/report.json`. |
| Native video ownership, failed-start stop recovery, OOM/disk-full/uncertain jobs and offline-pack UI | 76 final focused checks in `.tmp/generate-section/final-runtime-recovery-pack-02.xml`; this overlaps earlier Generation checks. |
| Video companion, Ingest copy/reopen and typed derivative lineage | 30 final focused checks in `.tmp/video-canonical-lineage-01.xml`; earlier isolated decoder/player/corrupt/VFR and transfer fault checks remain applicable. |
| Default playback/runtime compatibility | 67 checks in `.tmp/video-default-runtime-final-04.xml`; the Python minimum now matches PyAV's >=3.11 requirement. |
| Shared UI/workflow regression | 35 footer/header/activity checks; `.tmp/training-generation-final-shell-04/report.json` passes all nine pages with zero layout issues and unchanged activity assertions. Training/Generate captures inspected. |
| Source/test/document/navigation integration | 43 source-closure/test-map/roadmap checks, 348 navigation targets with zero errors, document/bug structural audits and diff whitespace review. |

Counts overlap and are not a full-suite claim. Failed shell runs 01–03 remain
retained. The final checker uses public item-widget header items and still
checks every visible label; the underlying intermittent PySide model-wrapper
cause was not established. The separate idle-to-active footer event defect was
causally reproduced and fixed. No assertion was relaxed to obtain the pass.

The two separately approved live Wan T2V/I2V jobs both fully decoded and the
owned runtime stopped. New conditioning/refinement combinations are covered by
synthetic adapter checks, not additional live output-quality qualification. No
private media or additional GPU jobs were used. The first video recipe remains
short, silent and constrained to qualified hardware/canvas/frame bounds; this
does not implement arbitrary video editing, audio, video training or a mixed
image/video library. One owned video runtime at a time is enforced within the
app; unrelated external GPU use remains outside that guard.

Offline packs have implemented selection, preview, hash verification, publication
and recovery, with synthetic connected verification. A complete installed-runtime
closure and independent offline execution have not been qualified; public
redistribution also retains the native-code attribution gate. Those qualification
criteria and user comprehension/output quality keep `UI-06`/`VID-03` acceptance
open. The next dependency-safe boundary is the consolidated `UI-06`/`UX-01`
walkthrough; feedback routes to the existing owners, without starting a new task.

## Training continuation and current evidence

- Add visible existing-package and interrupted-receipt entry points. Reuse
  canonical package verification, result, trainer-preview and recovery owners;
  clear unrelated prior candidate context only when the selected continuation
  begins. Receipt preview is read-only; publishing complete staging still
  requires the exact reconstructed candidate plan.
- Limit Dataset-to-Training status updates to Training-owned task transitions.
  Preserve stale-record explanations when unrelated Dataset work finishes.
  Lock catalog navigation while preparation is pending and refresh saved drafts
  when the retained review closes.
- Cooperative cancellation reaches package verification and comparison.
  Noninterruptible recovery remains visible and cannot advertise a fake cancel.
- Keep registered-model lineage open until Generation confirms its exact plan
  has opened. A real synthetic controller-to-Generation integration verifies a
  separate LoRA plan, retained prior draft and failed/stale lookup preservation.
- Make the visual harness reserve its test activity immediately after a fresh
  idle check; only admission contention is waited for. The actual strip
  visibility/progress assertion is never retried or weakened.

Initial evidence: 33 focused Training/source checks passed; the new static
creation-import check found the separately missing model browser, now added to
the explicit manifest. Two synthetic real-package reopen cases and three real
Training-to-Generation handoff cases pass; 19 controller checks and four visual
reservation checks pass. These are intermediate, overlapping results. Recovery
preview/cancellation changes and the final combined workflow/UI review are
still in progress. `.tmp/training-completion-first.xml` retains the initial
manifest failure; it is not reported as a passing run.

Planner previews overselect 238–250 modules across unchanged application/release
areas; exact affected behavior and static manifest checks are used instead. The
new tests are assigned to the existing canonical domain suites. This limitation
does not waive the final shared shell gate or qualify a release/full-suite pass.

## Video integration and default playback

The user explicitly approved the 27,595,679-byte PyAV 18.1.0 Windows stable-ABI
wheel acquisition and project-environment installation. Its SHA-256 is
`ea1480b7a8d5405cb5f382b344731bf125fd2c1c6fae3964f6c48595628387ff`;
the wheel is retained at `.tmp/video-decoder-wheels/`. The normal requirements,
hash-locked runtime, runtime import/version check, dependency inventory and
portable-runtime builder now include playback. This is local implementation
and decoder qualification, not a freshly built or distributable release.
[Video runtime attribution](VIDEO_RUNTIME_ATTRIBUTION.md) records the additional
FFmpeg/codec evidence required before public redistribution; the existing
component audit now holds that release gate explicitly.

Generated MP4s have their own versioned `.mp4.video.json` companion containing
observed rational timing/PTS, raw decoder metadata, exact output receipt,
resources and immutable original source lineage. They never become image
records. Receipt review is read-only. An approved copy rechecks exact receipt,
source and companion hashes before shared journaled transfer and read-back.
Original retained outputs remain available; import is idempotent and unreviewed.
Unknown record versions remain inspectable without becoming executable.

Default decoding runs in an owned process with a hard deadline and memory cap;
native stalls cannot hold the player or global decoder slot indefinitely.
Frame duration is converted from its observed frame time base to stream ticks.
Seek uses observed PTS; pause/resume rechecks source bytes. Shared temporary
reveal and capture protection apply to video and original-source previews.

Current retained evidence (overlapping; not a summed suite count):

- Training core/reopen/recovery: 49 focused checks; Training UI/controller and
  actual registered-model handoff/source closure: 57 checks.
- Package binding, Dataset preparation, controller and command integration:
  86 passed; one suite-map failure came from newly added video modules and is
  corrected. `.tmp/training-completion-integration-03.xml` retains that failure.
- Training visual review: 23 light/dark states in
  `.tmp/training-completion-visual-01/report.json`, no layout issues.
- Video transfer/source identity, cancellation, privacy and recovery: 49
  focused checks after pinning expected hashes; 19 video Ingest UI/core checks.
- Video Ingest: 13 light/dark views in `.tmp/video-ingest-visual-a2/report.json`;
  receipt, unknown-version, empty, populated, raw and copy states inspected.
- Decoder/player: 18 focused checks including actual CFR/VFR and moov-intact
  damaged media, blocked-child termination, seek, pause/change and close.
- The protected-player continuation passed 24 focused checks and eight
  light/dark 1600×900 captures in `.tmp/video-playback-visual-a3/report.json`.
  Earlier a1/a2 diagnostics remain failed evidence; final owner-release signal
  integration then exposed a missing `finished` signal on close. A causal
  signal-spy and real Ingest close/reopen test cover the corrected exact-once
  completion after the decoder stops; the four affected modules pass 32 tests.
- Temporal derivative/scope/projection and transitive split-group contracts:
  29 direct checks, including unchanged image import and unknown-field behavior.
- Real synthetic execution receipt → decoder → Ingest → playback: three
  connected T2V/I2V tests, preserving original lineage and rejecting stale or
  corrupt output. Native execution/model loading is stubbed in these tests.
- Default runtime, removal protection and release-boundary contracts: 66
  checks pass in `.tmp/video-default-runtime-03.xml`. The preceding run's
  release assertion exposed the new unresolved codec-attribution gate; the test
  now explicitly verifies that this gate remains held, rather than claiming
  redistribution is qualified.

The user separately approved existing Comfy runtime/model inspection and two
isolated synthetic GPU qualification jobs, then approved the exact official Wan
2.2 5B/VAE/UMT5 acquisition (about 18.2 GB). The Generation task owns those
downloads and serial runtime jobs, with no private media or unrelated models.
Their live evidence and the final combined shell/bug/workflow pass are pending.

Live qualification exposed a Comfy isolation defect before acceptance: without
an explicit database URL, its legacy-database migration runs independently of
the chosen base directory. The
owned runtime attempted a rename of the existing database and received an
in-use error. The Generation task stopped only its owned process immediately;
no result was accepted and no agent inspection of the existing database or
private profile is authorized. Explicit database/user/input/output/temp and
cache isolation is being corrected and independently source-reviewed before
any replacement attempt. The failed attempt is retained as failed evidence.

The combined Training/video regression run passed all 265 selected checks in
`.tmp/training-video-combined-01.xml`, including existing-package continuation,
receipt recovery, actual Training-to-Generate handoff, temporal identity,
expected-hash transfer admission, decoder isolation, and player close/reopen.
This does not qualify native model execution, the pending Generation changes,
or the final shared shell gate.

Independent final review found a post-commit cancellation reporting defect:
the video family could already exist in Ingest while its final hash check raised
cancelled and hid the import refresh. `BUG-265` now finishes post-commit read-back
and reports the actual result. All 21 affected service/UI/connected checks pass
in `.tmp/video-final-cancellation-01.xml`. The 265-test earlier result remains
valid for unchanged boundaries; these counts overlap.

Current video inventory remains the separate Ingest video catalog and player.
Normal Library/Dataset discovery and Add Images exclude MP4, so video cannot
silently enter image-only records or actions. Library-wide video promotion,
indexing/search and future video editing require their explicit media capability
owners; receipt import/playback does not establish those capabilities. Default
playback currently covers the qualified silent generated MP4 recipe.

The failed live submission also exposed `BUG-267`: its retained prompt identity
was an unhyphenated UUID, while the inspected installed server rejects that
representation before queueing GPU work. The request therefore did not consume
an actual T2V execution. The two approved synthetic jobs remain subject to their
original 20-minute limits after exact prompt-ID and runtime-containment fixes;
the earlier HTTP rejection remains failed evidence, not a successful run.

The final connected source review additionally found a mismatched receipt
callback at the video-to-Ingest UI bridge (`BUG-268`) and missing application
shutdown ownership for an idle native Comfy runtime (`BUG-269`). Generation
owns the bridge and retained workspace lifecycle fixes; this coordinator owns
the main-window shutdown hook and connected tests. Final acceptance remains
held until both are exercised with synthetic real services and owned processes.

## Contextual image entry points and final review

The user's follow-up in the coordinated Generation task requests image-to-video
continuity and explicitly identifies the Problems directory as a repair queue.
**Animate This Image…** reuses the exact clicked-image Remix dispatch and creates
a separate video draft. **Repair in Generate…** reuses Problems' local recovery
controls and canonical recorded move history; it passes the recorded reason and
original location as historical context, not as a diagnosed defect or prompt
instruction. The original remains unchanged and no problem is silently cleared.
Both routes retain the shared source readability, busy and protected-preview
boundaries. This is the mature Remix/recovery pattern with a media-specific
draft destination, not a second library or file-move authority.

Focused Animate/menu/direct-consumer checks passed 27 tests; Problems checks
passed seven. The shared main-window shutdown hook and exact clicked-image
dispatch passed six checks in `.tmp/generation-shell-handoff-01.xml` (overlap
with the preceding checks). The Problems visual runner explicitly loads the
Windows Segoe UI fonts: `.tmp/problems-repair-visual-a2/report.json` passed four
light/dark dialog states at 1180×760 and 1500×900 plus two image menus with zero
layout findings. The corrected captures were inspected; the earlier capture
without working fonts is not accepted visual evidence.

The independent Training review found no additional authority/lifecycle issue.
Its one wording correction now tells a failed lazy Dataset initialization to
retry the selected Training action, covering package and recovery actions as
well as collections/drafts. The new public-source closure and roadmap/test-map
contract run passed 43 checks in `.tmp/completion-contracts-02.xml`.

The final gallery review found that shared cards in unrelated Knowledge/Review/
Training preview owners had no generation dispatcher. Generation actions now
require an explicit card capability, enabled only by Ingest, Dataset and
Problems. The focused shared-gallery/direct-consumer run passed 39 tests.
`.tmp/problems-repair-visual-a3/report.json` rechecks the final supported menu
capability in four dialog states and two menus; all pass, with the rendered menu
inspected. The latest main-window/Problems/Animate integration passes 11 tests
in `.tmp/generation-shell-handoff-02.xml`, including cancellation of app close.

Both approved native qualifications passed: T2V completed in 383.37 seconds and
I2V in 519.73 seconds. Each silent MP4 contains 49 fully decoded frames at
1280×704 and 24 fps with exact lineage. The owned runtime PID 38372 was stopped
and its absence checked. Results and resource samples belong to
`.tmp/generate-section/wan-live-20260917-120155`. Sampled whole-device peak memory
was 15,872 MiB on the 16 GiB-class device; this is neither a per-process peak nor
a guarantee against memory exhaustion. Subjective temporal quality remains part
of the final user walkthrough.

Remaining bounded implementation work is assigned explicitly: Generation owns
the supported image refinement stage and video UI integration; this task owns
an isolated faithful silent-video resize service and an explicit selected-file
offline dependency-pack service. Their synthetic tests precede integration.
No large pack assembly, runtime acquisition, extra model download or public
distribution is implied by those capabilities.

The offline selected-file pack service passed ten focused synthetic tests.
Publication and recovery default to no authorization: the caller must apply
the existing external-write policy and obtain exact destination confirmation.
The service retains full source/file/license/compatibility identities, performs
bounded hash and free-space preflight, publishes without replacing an existing
destination, and verifies or discards only its own interrupted stage. Windows
path aliases, source changes, cancellation, corrupt/unlisted files and recovery
are covered. Manifest verification explicitly distinguishes verified selected
files from declared runtime closure and independent offline qualification; it
does not clear the pending native-code attribution gate.

The faithful silent-video resize service and its decoder/temporal checks passed
30 tests. It preserves each observed CFR/VFR presentation timestamp, fits and
black-pads without cropping, and retains the exact native source. A bounded
isolated encoder is followed by full output decoding. Durable sibling receipts
are written before no-clobber publication, allowing exact retry from a verified
retained stage or already-published output without repeating encoding. The byte
cap is the minimum of the decoder, request and storage bounds; fresh encoding
requires that cap plus a 512 MiB free-space reserve. These checks do not replace
the final connected generation-receipt and UI checks.

The final independent source review found no additional Training/shared-shell
defects. Its video review found `BUG-270`: unchanged video hashes did not prove
the retained resize recipe/mapping, and the Ingest companion exposed no typed
derivation despite preserving the raw mapping. Generation now revalidates the
durable resize receipt and exact native/final typed lineage before handoff.
Companions expose that same mapping through `temporal_derivations`, preserving
raw generation evidence. Thirty focused asset/Ingest/temporal/connected checks
pass in `.tmp/video-canonical-lineage-01.xml`; seventeen final-size/GPU-bound
checks include altered recipe/timeline rejection. These overlapping counts
remain separate from the earlier evidence.

Normal offline-pack selection is implemented from the reviewed runtime
and exact model resources, with advanced JSON import retained. The pack service
now preserves zero-byte Python package markers as exact hashed files; eleven
checks pass in `.tmp/video-pack-empty-files-01.xml`. Missing license provenance,
unknown runtime layouts and independent offline qualification remain explicit
gates rather than fabricated evidence.

The selection builder passes ten synthetic installed-runtime checks, including
exact pinned-byte changes, cancellation, bounded flat-directory traversal,
protected-root exclusion, required Wan configuration and legitimate nested
Python package data. No real runtime tree or large dependency pack was copied.

The first final shell pass failed before capturing a page because a borrowed
Qt header-model wrapper had the wrong type. A diagnostic run passed, so it does
not prove a global PySide cause was fixed. The inspector now resolves and
retains the owning view's model, fails closed with ownership diagnostics, and
retains clipping checks for both header orientations. Nine focused checks pass,
including deliberately wrong borrowed wrappers and actual clipped labels.
The failed `.tmp/training-generation-final-shell-01/report.json` is retained;
the corrected runner is being checked in a fresh `final-shell-02` directory.

The corrected `final-shell-02` run passed header inspection but reproduced the
activity-strip visibility failure: the synthetic job owned the strip and its
progress was 3/10, yet the label was not visible. Earlier idle/admission changes
therefore did not fully explain that failure. Causal visibility/lifecycle review
is required before the shared-shell gate can be reported as passed. Navigation
validation independently passes 348 exact targets with zero errors; current
documentation link/structure and bug-status audits also pass.

The event trace reproduced `BUG-273`: showing a child beneath the hidden global
strip emits ShowToParent, while the footer observed only Show/Hide/LayoutRequest.
It now schedules refresh for explicit parent-visibility events. The regression
proves the strip becomes visible on the first event delivery and hides again at
completion. All 33 focused footer/activity/header checks pass with unchanged
activity assertions. Final shell run 03 follows this causal correction.

Run 03 again encountered the wrong QWidgetItem wrapper, this time through the
owning QTreeWidget model. Thus the initial model-accessor workaround is not a
fix for the binding problem. The checker continues to fail closed. Review is
bounded to item-wrapper lifetimes and reading widget-owned header items directly
while retaining all geometry assertions; no passing shell claim is made yet.

## Best steps for testing

Use disposable test media and a small collection. These steps are the consolidated
user acceptance boundary for both milestones, the Generation usability follow-up,
and [Training experiments and qualification](TRAINING_EXPERIMENTS_IMPLEMENTATION.md).
Implementation and automated/native checks are complete; subjective quality and
your acceptance remain open. Launch the development checkout; no new portable
release was built.

1. **Dataset → Training:** Create/select a collection in Dataset, open Training → Prepare,
   review the goal and recommended configuration, save the draft, switch sections
   and reopen it. The collection remains Dataset-owned and exact choices persist.
   Open an existing prepared package from Training; inspect its verification and
   available run/recovery actions without needing to build another package first.
2. **Training iteration:** With a supported SDXL setup, deliberately start a short
   measured trial, inspect its measurements and export an available checkpoint.
   The trial must not register a full training result or offer ordinary resume.
   For a completed ordinary run, reopen History and verify model registration.
   Use Training → Run to search experiments and filter favorites/status.
   Name two experiments, add notes/favorites, compare settings and outcomes,
   then clone one into a new draft; the original must stay unchanged. If your
   package includes a Validation split, review and run held-out evaluation and
   reopen its report. Anima has its own exact Base/Qwen/VAE setup and explicit
   run/registration/reopening path; SDXL resume is not an Anima capability.
   Reopen Anima and validation from Run History. Import an older retained review
   once if needed. Leave a note unsaved and change selection, refresh or close
   the app: cancelling must preserve the edit; a failed save must also keep it.
3. **Training → Generate:** Open an exact registered result or exported checkpoint
   in Training → Evaluate. Set up Generate, choose **Use Reviewed Generate Settings**,
   then save a fixed prompt/seed/LoRA-strength comparison. Later Generate edits
   must not change the saved comparison. Use **Queue Missing Samples…** and review
   the retained batch in Generate before explicitly starting it. Reopening the
   same batch must retain pending/uncertain work, without submitting duplicates.
   Save and reopen the comparison,
   review verified outputs and retain personal observations. Confirm the exact
   model/LoRA and lineage are shown and the prior generation draft is preserved.
   Compare Generation alternatives, mark favorites, save/reopen a reusable setup,
   and finish a winner. Returned results must appear in Ingest unreviewed.
   Edit and close an image draft, resume it through paged saved-work search and
   reconnect its exact original Remix source when needed. A failed save or
   cancelled close must preserve the draft.
4. **Image creation and repair:** Create an image draft, review model/companions,
   prompts, seed, final size and processing stages. From a test image in Problems,
   use **Repair in Generate…**, choose a repair approach, and inspect any painted
   area/crop or canvas expansion. Saving/cancelling must leave the original and
   Problems recovery record intact. A submitted verified result returns to Ingest
   unreviewed; compare it before choosing another iteration.
5. **Video:** Use **Animate This Image…** on an Ingest/Dataset/Problems test image,
   or create a text-to-video draft in Generate. Inspect the exact source/crop,
   motion, frame count, selected resources and separate final size. Reopen the
   saved draft, then deliberately run a supported short clip. Preview/play/pause/
   seek, return it to **Ingest → Videos…**, and reopen it there. Review motion and
   visual quality; native and resized outputs must retain their exact lineage.
   Reopen a saved finish, try trim/frame controls, and send an extracted frame
   to Ingest or a new Remix/Animate draft while preserving the original clip.
6. **Recovery and resources:** Try cancelling preparation and closing an idle
   video workspace with its owned runtime started. The app should remain
   responsive, stop only its runtime, and explain recovery for uncertain work.
   In **Offline Pack**, build the selection from the reviewed runtime/models,
   inspect its file scope and unresolved qualification/license information, and
   cancel the preview without copying. Actual large-pack export is optional and
   requires choosing and confirming its destination.
   Use **Show Next Step** for an incomplete size, inspect a newly indexed model
   with Unknown compatibility, and save/reload video setup. Guidance should reach
   the relevant control without treating stored resources as executable support.

Report the entry point, chosen goal and last visible status for any failure.
Screenshots or recordings can help assess clarity and output quality, but avoid
including private media unless separately intended for review.

### Training guardrail follow-up — 2026-09-17

1. In a test Training plan, open its configuration and preview **Local adapter
   starting point**, then Cancel. Confirm the existing settings remain. Preview
   again and Apply; inspect **Workload & Readiness** before saving to the plan.
2. Compare **Lower memory**: SDXL retains its supported 1024px target and lowers
   batch; Anima stays within its supported resolution/batch choices. Already-low
   settings should clearly say nothing changes. An incompatible external plan
   must be labeled for external training, with a visible local preset alternative.
3. Confirm held-out images do not inflate training workload. In an optional
   ordinary short SDXL trial, memory may show a sampled lower bound or Unknown;
   reopening must preserve the exact trial evidence. Neither state promises fit
   or quality. There is no need to deliberately provoke OOM for this check.

Automated integration, recovery, boundary and synthetic visual checks are in the
[Training guardrail ledger](TRAINING_EXPERIMENTS_IMPLEMENTATION.md#training-preset-and-resource-guardrails--2026-09-17).

## BUG-282 combined-process reduction — 2026-09-17

The roadmap coordinator assigned this internal verification defect to Training
at `394d4387`, with no user walkthrough, installed-runtime execution or live
library access. Product fit: make collection/training/generation lifecycle
verification reliable through existing Qt ownership, preserving real native
failures and existing recovery behavior. The shared helper is
`tools/qt_test_support.py`; its opt-in fixture is in root `conftest.py`.

Change-to-check map: inspect the retained audit inventory and helper; reconstruct
the historical prefix; reduce Qt producers before changing lifecycle semantics;
add a focused causal regression only if justified; then run the affected sequence
in one process. Existing owner/window exclusions must remain intact. Generation
owns its test corrections; Training owns this evidence and any justified shared
helper change. The planner preview `.tmp/bug282-planner-01.json` selected 68 tooling
modules, so the diagnostic commands use explicit historical subsets instead.

The named integration/final inventories, source hashes and isolated module results
under `.tmp/regression-audit/` exist. A standalone log of the historical native
abort was not among its retained top-level artifacts. Fresh reconstruction and
reduction evidence lives in `.tmp/bug282/`; `.tmp/bug282_runner.py` records exact
arguments, native exit codes, tracked source hashes before/after and raw logs.
Its bounded process-tree timeout remains a failure, never passing coverage.

| Diagnostic | Result and limit |
| --- | --- |
| `baseline-01` | Reconstructed integration prefix stopped after 291 passes on an obsolete Generation Remix text assertion. Exit 1; unchanged source inputs; historical Setup target not reached. |
| `baseline-02` | Same prefix without fail-fast hit native exit `3221225477` (`0xC0000005`) at Remix result-reuse teardown: `dialog.close()` entered `confirm_draft_loss` and an uncontrolled `QMessageBox`. The text assertion failure is also retained. Unchanged inputs; historical Setup target not reached. |
| `remix-01` | The Remix module alone stalled at that same close prompt and was interrupted. Raw log retained; no completed XML/result receipt. A process query confirmed no task-owned pytest child remained. |
| `late-prefix-01` | Model-through-Setup prefix reached 89% before the 180-second bound, with source-export work dominating duration. Historical target not reached; a concurrent `core/generation_resource_guard.py` change is recorded. This is incomplete, stale diagnostic evidence. |
| `late-qt-target-01` | Model selector/workspace UI, Problems handoff, visual inspection and the exact historical Setup test ran in one process: 53 passed in 8.87 seconds, unchanged inputs. This is useful negative evidence, not closure of the earlier order-sensitive abort. |

The uncontrolled Remix modal was a distinct test-lifecycle defect. Generation
corrected its stale assertion and explicit expected discard handling, with the
patch remaining installed through scoped cleanup. All nine Remix cases passed
before the historical Setup abort reappeared, so that repair did not mask or
explain the original failure.

### Minimal historical trigger and scoped correction

`ui-prefix-setup-02` reproduced the original native `0xC0000005` at Setup's
`test_image_editor_displays_friendly_category_paths`, line 3962 (`QTest.qWait`),
after 267 passing cases in the 15-module Qt-producing prefix. Source inputs were
unchanged. `ui-prefix-target-01` also aborted after dropping all preceding Setup
cases, but its three concurrent Generation source edits remain explicit drift.
Subsequent first-half, quarter and page-module reductions used matching inputs;
the passing complementary subsets remain recorded alongside the failures.

The minimal stable trigger is `.tmp/bug282-embedded-target.txt`, in this order:

1. `tests/test_generation_page.py::test_embedded_canonical_dialog_closes_without_closing_page`
2. `tests/test_setup_polish.py::test_image_editor_displays_friendly_category_paths`

`embedded-target-01` passed the first case, then aborted natively in the second
after 3.1 seconds (exit 3; no input drift). The first case let
`GenerationPage.remove_workspace()` queue its embedded dialog's `deleteLater()`
without completing owned teardown before returning. Its ordinary
`processEvents()` call did not retire deferred deletion. The later test's event
loop therefore encountered retirement left by an earlier test.

The coordinator granted only that exact Generation page test for correction.
It now wraps its original single-event-pump flow in the existing `QtTestScope`,
checks the containing page remains valid and empty after embedded close, then
asserts both dialog and page are retired when the owned scope exits. It changes
no application behavior, global cleanup rule, native-failure handling, shared
helper or root fixture. Existing pre-existing-window and child-owner exclusions
remain intact.

The first corrected pair passed (`embedded-target-fixed-01`, two cases).
`page-target-fixed-01` passed all ten cases in the page module plus historical
target, but a resource-guard source edit and a disclosed possible concurrent Qt
test run make that larger result provisional. Neither is presented as the final
serialized integration gate.

Final focused evidence is `page-target-final-02`: the full nine-case Generation
page module and the historical Setup target passed together, **10 passed in
15.56 seconds**, exit 0, with no changed source inputs. Generation explicitly
reserved this Qt window and froze source/tests; no concurrent Qt run was active.
This check uses the final minimal correction, retaining the original single
`processEvents()` call within the owned scope. Raw log, XML and source receipt
are retained. The Qt slot was released immediately afterward.

The coordinator completed the previously failing **15-module combined
integration gate** after Generation's resource/UI changes stabilized. Its exact
inventory is `.tmp/bug282-ui-prefix-setup.txt`; it includes the full Setup module.
The final source-only coordinator runner was:

```powershell
& .\.venv\Scripts\python.exe -B .tmp/bug282_coordinator_runner.py
```

The `integrated-final-coordinator-01` log/XML/JSON receipt in `.tmp/bug282/`
records **308 passed in 127.286 seconds**, native exit 0 and no changed source
inputs. The run was serialized with both source owners frozen; Settings began
its next implementation only after completion. This closes the reproduced
`BUG-282` verification defect and covers the separate Remix fixture correction.
It does not certify the entire suite, a live model run or product acceptance.
Earlier native failures and incomplete diagnostics remain retained above.
Shared roadmap/backlog/changelog and Git integration remain coordinator-owned.

Runtime identity is retained in `.tmp/bug282/runtime.json`: project Python
3.14.5 and PySide6/Shiboken/Qt 6.11.2. `ui-prefix-setup-01` ran no tests because an
optional harness metadata lookup initially assumed distribution metadata that
the managed runtime does not ship; the collector was adapted without changing
dependencies or test behavior.
