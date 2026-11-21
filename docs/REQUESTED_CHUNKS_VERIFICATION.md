# Requested maintenance and model workflow completion

**Date:** 2026-09-15. **Starting source:** `a7acdf90`, clean checkout.
**Owners:** `AI-04`, `MOD-01`, `MOD-02`, and the requested bug records in
[ROADMAP.md](ROADMAP.md). This is a verification ledger, not a second backlog.
The user's 2026-09-15 **commit and continue** instruction authorizes the local
implementation commit and the model architecture below. New distribution,
publication, protected-data access and model downloads remain separate gates.

Product fit: improve repeated preparation and exact model selection through the
existing runtime manager, model registry, background jobs and workflow planners.
Preserve full Image Knowledge, source models, explicit adapter execution and
verified recovery. User display preferences never change model identity.

## Scope and completion boundary

| Requested ID | Current result | Remaining acceptance |
| --- | --- | --- |
| `BUG-216` | Public CI removes the private backlog checker and runs the canonical root plus tests inventory through the exported suite runner. The scanner refuses invalid inventory before content scanning. | Resolved in local commit `0e5736e5`. No hosted CI execution or publication is claimed. |
| `BUG-228` | Public README retains resolution behavior guidance without linking to a private maintainer document. Public/tester documentation checks pass. | Resolved in local commit `0e5736e5`. |
| `BUG-229` (found in this gate) | Include C10's required resolution modules and corresponding tests in the public allowlist. Corrected deterministic export and isolated application import pass. | Resolved in local commit `0e5736e5`. No new package is implied. |
| `AI-04` | Existing runtime integration is retained; 38 focused synthetic lifecycle, sharing, controls, recovery and job checks pass on current source. | Device-specific cold/warm/preload latency and peak memory, output equivalence, and the normal-app memory/preparation walkthrough. |
| `BUG-068` | Retain accepted C1 behavior and the implemented automatic-record/source-choice follow-ups. | Review only the new missing-record repair and source-choice slices. |
| `BUG-217` | Retain the implemented exact matching-path refresh and remembered-category protection. | Normal-app remembered-Tag category and bounded-refresh review. |
| `BUG-219` | Retain the implemented selected-rule editor, match explanations and shared Tag palette. | Normal-app conflict authoring review. |
| `BUG-220` | Retain policy/Prepare layout and the corrected Setup policy snapshot/save integration. | Normal-app Save/defaults and preparation entry-point review. |
| `BUG-221` | Retain compatible cross-group caption-order dragging and above/below placement. | Native mouse drag, confirmation, Undo/Redo and saved-order review. |
| `MOD-01` | Shared verified selection now covers Models, training, generation, ESRGAN and managed WD/captioner preparation packs. Explicit pack registration retains separate identities and existing Component Manager/Setup ownership. | Review mixed real inventory and installed-component choices; separately confirm one provider acquisition. Broad format/adapter coverage remains open. |
| `MOD-02` | Add typed companion slots and separate generation previews to dated offline recipes, same-fact SDXL/Anima projections, machine guidance and expert control. Retain exact selected companion evidence in training packages and generation revisions; unsupported execution holds. | Consolidated novice goal-to-plan review. Unknown companion revisions, unmeasured machine fit and unqualified adapter combinations stay explicit blockers. |

The retained private alpha at `d8cc4065` predates Models/guidance, generation,
concept groups, resolution and this selector work. It cannot demonstrate this
whole milestone. No current-source alpha qualification or package rebuild is
implied. Use the development candidate for the combined Models walkthrough.

## Change-to-check map

- Public README/CI and its regression: public-documentation, tester-documentation
  and CI local-command inventory checks. Public CI runs in the prepared public
  repository, which supplies the generated `public-source.json`; the private
  development checkout is not its input.
- New model selection service and dialog: synthetic role/family constraints,
  protected paths, exact hashes, stale preference writes, cancellation,
  favorites/recent choices, display names and companion uncertainty.
- Existing Models, training, generation and resolution consumers: focused Qt
  handoff tests, preserved source/configuration, cancellation, no implicit launch,
  and affected supported-1080p states.
- AI runtime integration: unchanged direct implementation/tests relative to
  `d8cc4065`; reuse previous evidence and add the current 38-case integration run.
  No unrelated complete-suite replay or native model workload is justified by
  the selector changes.
- Documentation/allowlist/routing: targeted documentation audit, suite inventory,
  bug-status validation and whitespace check.

The planner's shared-page rules conservatively selected 213 modules. The reviewed
boundary is the new selector and its direct consumers; unrelated image writing,
training execution, recovery, scale and package suites are not implied by those
coarse rules. No full-suite result is claimed.

The pre-commit checkpoint command used `--knowledge-only` with all new paths
explicitly named; `.tmp/test-checkpoints/a26f9ef08266/report.json` passed the
knowledge/whitespace portion. The focused application evidence below is the
separate check ledger because the planner cannot express this bounded reuse.
This is an implementation commit, not a versioned runnable release checkpoint;
application version `0.99.0-alpha.1` and Unreleased notes are retained.

## Evidence

### Approved continuation after `0e5736e5`

Change-to-check map: managed pack identity/registry changes require synthetic
WD, JoyCaption and Florence file manifests, exact-file replacement/removal,
protected-path refusal, cancellation, schema-1 preservation/schema-2 recovery
and unchanged single-file registry tests. Selector and Setup handoffs require
focused Qt choices, staged settings, unchanged runtime ownership and affected
1080p views. Guidance core/catalog/UI require typed slot validation, complete
resource sets, unavailable-adapter blocking, generation-only previews, expert
overrides and overlay preservation. Existing unrelated AI-runtime, public-source
and maintenance evidence remains reusable unless its inputs change.

The preview for the registry/selector/Setup paths selects 253 modules because
`pages.py` is shared. The actual change is two preparation-choice actions and
their existing Save controls; the selected checks below cover that boundary.
No image processing, runtime loading or install/removal behavior is changed.

Final consumer reconciliation extends the map to optional portable guidance
evidence in `training_configuration.py` and the existing single-checkpoint
trainer preview/admission/preparation/worker boundaries. Packages retain exact
companion selections; unsupported executable companion sets hold before
translation or launch. Selected checks are configuration/package round trips,
admission fault cases, synthetic preparation/runtime and continuation/readiness
code guards. This extension was triggered by a demonstrated loss of selected
companion IDs at the training handoff, not by coarse planner scope.

Fresh receipts are under `.tmp/requested-chunks-20260915/`.

#### Continuation verification

- Commit preflight found the checkpoint tool did not admit the exact versioned
  `data/model_workflow_baseline.json` source catalog. Its source and fingerprint
  allowlists now include only that file; working guidance overlays and other
  user-data paths remain refused. All 20 checkpoint-tool checks pass
  (`checkpoint-catalog.xml`), including catalog-change invalidation and protected
  path refusal. This fixes the test harness without broadening data access.
- Managed identity/registry/selector: 52 passed (`managed-final.xml`). Synthetic
  cases cover WD/captioner completeness, changed files, protected roots, exact
  location selection, unknown-field preservation, cancellation and recoverable
  schema-2 registration. Related workspace/consumer runs retain 58 and 30 passing
  checks (`managed-consumers.xml`, `managed-neighbors.xml`); these overlap and
  must not be summed as distinct coverage.
- Guidance worker: 21 core and 14 configuration checks passed; final scrollable
  dialog check run passed all eight UI cases. The shared footer stays reachable
  within the requested 960×850 view. Generation expert settings point to the
  existing Generation Request editor.
- Training configuration/preview/admission/preparation/runtime initially produced
  76 passes and ten admission holds because the existing continuation source pins
  detected the reviewed registry/configuration changes. After adding only their
  reviewed exact LF/CRLF identities and the new transitive helper, all 27 admission
  cases passed (`training-admission-corrected.xml`). The other boundary evidence
  remains valid; this is not a threshold relaxation or new GPU qualification.
  All 98 continuation/readiness checks then passed in 55 seconds
  (`continuation-guidance.xml`), and all 18 saved training-draft checks passed
  (`training-guidance-drafts.xml`). Existing saved admissions must pass the normal
  changed-profile checks; they are not silently resealed.
- Final generation/Models consumer run: 29 passed
  (`final-guidance-consumers.xml`). A subsequent read-only review found the
  no-registry model-binding error path; all three affected generation guidance
  checks pass after its explicit hold (`generation-guidance-final.xml`). Source
  prompts/evidence and the training draft survive the appropriate handoffs.
- Setup's four affected model/default/save regressions passed. The final visual
  check exposed the caption selector sharing a grid row with memory mode; moving
  the selector below memory guidance fixes the overlap. The same four regressions
  pass with an added intersection assertion (`setup-guidance-final.xml`). Both
  synthetic 1920×1040 Setup captures show the selector and Save fully visible
  (`setup-managed-visual-02/receipt.json`); component probes and background
  inventory were disabled. Selection stages existing controls without changing
  install, load, removal or Save authority.
- Final Models/guidance captures: 15 passed (`models-guidance-final-03/report.json`).
  The earlier capture exposed an oversized guidance dialog and a capture-tool
  tab-name mismatch; both were corrected. Direct inspection confirms the
  generation configuration preview and fixed Use/Cancel footer are readable.
  The existing five generation workspace views remain valid.
- The prepared continuation source fixture contains 1,494 explicitly allowlisted
  source files and 1,496 inventoried non-self files; inventory and content scan
  pass with zero findings. The scans ran only inside prepared fixtures.
  All 25 affected public documentation/tester/scanner/CI and deterministic export
  plus isolated application-import checks passed in 70.27 seconds
  (`public-continuation.xml`). This fixture is not a production distribution.
  After the final Setup row correction and its test, fixture 05 refreshes exact
  source inventory/content verification; the 25 unaffected fixture-04 checks are
  retained rather than repeating export/import for a grid-position change.
- Eight scoped documentation files have zero broken local links; explicit bug
  status validation passes (227 entries, 212 resolved, 15 open). Suite routing
  covers 392 canonical modules across 16 suites; no complete-suite run is claimed.

The continuation remains an Unreleased development candidate pending the single
combined manual review below. No production source-completeness, clean-Windows,
new alpha, actual component acquisition, live model output or hardware claim is
implied by these synthetic checks. The first milestone is committed in
`0e5736e5`. The user's subsequent **commit and continue with the next chunk**
instruction authorizes the local continuation checkpoint. This is commit
authorization, not an assertion that the outstanding manual/hardware gates have
passed. Concurrent generation-roadmap edits remain outside this implementation's
ownership.

#### First committed milestone evidence (retained)

- `ai-integration.xml`: 38 passed.
- Initial consumer run: 70 passed, two new training fixtures failed because
  their synthetic plans omitted profile metadata. The corrected five-case
  consumer module passes; the unaffected 67 existing consumer cases retain
  their passing result. This fixture correction changes no training behavior.
- Public documentation/tester checks: 22 passed; focused public-CI command
  regression: one passed. The README structural audit and scoped diff check pass.
- Selector service: six passed; selector UI: four passed; unchanged registry and
  workspace neighbors: 60 passed. Destination validation now rejects unknown
  roles, empty/invalid families and non-mappings before writing; seven affected
  destination checks pass, including six added cases.
- Final affected captures: 11 Models/guidance/selector, five generation and five
  resizing views pass geometry checks. Direct image inspection confirms readable
  selection, exact identities, companion uncertainty and fixed actions. Reports:
  `models-visual-02/report.json`, `generation-visual-02/report.json` and
  `resolution-visual-01/report.json`.
- Explicit allowlist fixture scan: 1,492 source files and 1,494 inventoried
  non-self files, zero findings. Its first public suite had 43 passes, one
  private-only skip and the missing-resolution-module import failure. The failed
  deterministic export/import test then passes after the allowlist correction
  (`public-fixture-corrected.xml`, 69.33 seconds). This is local source-boundary
  verification, not the private completeness, release or hosted-CI gate.
- The public scanner's fail-before-content guard and CI regression both pass.
  The final fixture's scanner passes, and its affected public documentation,
  tester documentation and two CI/scanner regressions pass all 24 cases
  (`public-final-focused.xml`). The fixture is retained separately from the
  earlier failed and corrected-import evidence.
  Documentation/link and bug-status checks pass; canonical routing covers all
  391 modules without claiming they all ran.
- Earlier maintenance evidence remains in each requested bug record. Model and
  guidance evidence remains in [C6/C7 verification](C6_C7_VERIFICATION.md).
  These receipts are scoped evidence, not automatic user acceptance.

**Verification incident:** a worker incorrectly invoked the public-tree scanner
against the development checkout. The scanner can traverse private directory
structures and read eligible text. The processes were stopped; no resulting
names or content were included in the worker report. Do not repeat this call.
Only explicit source allowlists and synthetic/prepared export fixtures are
permitted for the remaining inventory checks. This incident is not a passing
privacy or export check.

The scanner now rejects missing/invalid export inventory before content scanning;
the regression proves an unprepared synthetic directory never reaches that scan.

## Approved model architecture

The audit found that broad `MOD-01`/`MOD-02` completion requires more than the
safe-tensor selection candidate. The user approved this next integrated
implementation on 2026-09-15 with **commit and continue**:

1. Keep existing single-file `sha256:` identities unchanged. Add a separately
   typed composite resource identity for managed model packs, derived from the
   immutable model/revision and an ordered manifest of required-file hashes.
   Do not make a directory path, family label or provider short hash an identity.
2. Project those packs into the same selector through an installed-component
   source adapter. Component Manager remains the sole install/remove/readiness
   owner; existing preparation settings and on-demand/warm runtime ownership
   remain authoritative. Registration never loads or downloads model content.
3. Version recipe companion requirements as role/family/version constraints,
   retain their current descriptive evidence, and select a complete exact set.
   Unsupported/unpinned requirements remain blockers. Preserve unknown fields
   and existing overlays with preview, stale guards and verified recovery.
4. Add generation-specific recommendation/configuration previews for explicitly
   admitted adapter versions, preserving neutral export for unsupported targets.
   Training recipes must not be presented as generation configurations.
5. Qualify migration/non-regression with synthetic multi-file WD/captioner packs,
   missing/replaced files, wrong-role/family/version companions, cancellation,
   component updates/removal and exact preflight. Keep live model loading,
   download and output-quality qualification at separate explicit gates.

This approved resource-schema/adapter direction is now implemented and
synthetically verified. Approval and focused verification do not close the broad
parents, user walkthrough, live component/provider or hardware gates.

## Best steps for testing

Use a small ordinary test library and model-only folders. This list does not ask
for Local Only content, private images or general application logs.

1. **AI memory:** with installed models, choose Keep warm and repeat the same
   preparation across Dataset/Ingest/Image Data. Confirm memory status, unchanged
   results, usable cancellation and Free AI Memory. Also check on-demand and
   preload behavior. Record cold/warm timing and peak process/GPU memory for the
   tested device; a faster second run alone does not prove the whole hardware gate.
2. **Character setup:** save a new Character Identity/Source designation and open
   its editable record. In Source choice, distinguish the selected existing name
   from Create New Source. Cancellation must preserve staged image decisions.
3. **Remembered Tags:** choose a category, remember the Tag, and reopen review.
   The saved category must remain; refresh should concern matching images.
4. **Rules and Prepare:** edit a conflict with its match examples and exceptions;
   save AI/Prepare defaults, including reuse age and fingerprints. Check visible
   Save/Start controls and matching defaults in Dataset, Ingest and Image Data.
5. **Caption order:** drag compatible rows above and below rows in another output
   group, confirm/cancel, use Undo/Redo, save and reopen. Invalid moves should
   explain why they are refused.
6. **Models:** index an ordinary model-only folder, inspect duplicate locations,
   filter the shared picker by role/family, save a display name/favorite, and use
   a verified choice in training, generation and resizing. Review full hashes,
   resource-set/companion warnings and adapter blockers. No choice should start
   inference or replace model files. In Setup, use Choose Verified Tag Model or
   Choose Verified Caption Model with an already installed pack: verify, review,
   register, choose, then use the existing Save action. Cancellation must leave
   settings unchanged. Changed/missing pack files must hold the old identity.
7. **Guidance and acquisition:** compare SDXL and Anima training plans from the
   same confirmed facts, change/restore an expert setting, and apply the intended
   profile/configuration. Check exact companion slots and honest missing/version
   blockers. In Generation, apply Model Guidance and confirm sampling changes
   while the original prompts/source remain intact; preflight must still be
   required. The scrollable guidance body must keep Use/Cancel reachable. Inspect
   provider evidence/cache. The live download gate
   requires a separately chosen exact provider file, destination, size and terms
   before confirmation; it remains open until that explicit review occurs.

Report the failing step, expected/actual result and approximate delay. Acceptance
closes only the tested boundary; unsupported adapters, downloads, hardware
qualification and releases retain their separately recorded gates.

## Model browser and configured discovery — 2026-09-17

**Product fit:** improve finding and choosing existing model resources for
generation/training using the same registry, Models preview/registration,
background jobs and exact Use boundary. Preserve role/family declarations,
user preferences, cancellation and recoverable registry writes.

The user selected a SwarmUI-inspired first milestone for Models, LoRAs and VAEs:
category tabs, folders, cards/list, sorting and readable details. Presets and
wildcards are the subsequent scope. The supplied screenshots informed an original
Qt presentation; no SwarmUI code, model files or artwork were copied. Existing
ImageCard widgets belong to image-library workflows and load image/knowledge
data, so the new registry-only presentation deliberately uses role icons.
Like Ingest/Dataset, it keeps browsing and selected details together, with an
explicit apply action. Model artwork import is not implemented by this pass.

`BUG-253` fixes Generation's missing settings forwarding and adds **Find Existing
Models…** to the empty picker. The chooser prefers configured model destinations
and uses the AI model location only as a fallback hint. The user chooses a folder,
reviews its preview and explicitly declares a shared role/family before
registration. No opening-time scan, download, inference or file movement occurs.
Both browser views retain one exact pending declaration. Stored embedded
ModelSpec details remain labelled claims; compatibility requires adapter preflight.

Verification:

- 133 affected browser, selector, workspace, Generation and core model checks
  passed. Tests cover configured-folder preview/register/return/Use, no-write
  cancellation, invalid/protected hints, category constraints, plain-text claims,
  lexical folder prefix boundaries, duplicate locations, keyboard choice,
  sorting/reload, Cards/List selection preservation and incomplete stored metadata.
- 39 registry, resource-dialog and upscaler entry-point checks passed, including
  exact training handoff and 20,000-resource legacy list coverage. An existing
  training test still patched the retired resource dialog and opened a modal
  selector; that interrupted run is not completion evidence. Its fixture now
  patches the shared selector and the rerun passes.
- 44 test-planner/navigation tests passed; navigation validation reported zero
  errors. New browser paths map to the existing model-workflows suite. The
  conservative planner selected 153 modules and its broad core fallback marked
  full-at-checkpoint; this isolated metadata projection and selector change uses
  the affected boundary above, not a full-suite or release claim.
- `.tmp/model-browser-20260917/visual-04/report.json`: 23 synthetic captures,
  no geometry findings. Inspected actual dark/light cards, empty recovery,
  folder-filtered cards, list/exact details and missing-location recovery. Earlier low-contrast card text and
  transient first-row selection on list rebuild were corrected and rechecked.
  No real model inventory, library, Local Only content or live generator was read.

**Consolidated user check:** restart the development app; from Generation choose
a model, use Find Existing Models for a model-only subfolder of the configured
location, review role/family and register, then close Models to return. Browse
folders/cards/list and use the intended checkpoint. Check LoRA/VAE categories in
Models' shared picker, and confirm Cancel leaves the prior workflow choice intact.
Real inventory usability remains user acceptance; broad `MOD-01`, extra formats,
provider acquisition, preview artwork and presets/wildcards remain open.
