# released-changelog-wrapup-006 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="v0400-history"></a>
<!-- collectigen-history:start changelog_release:v0.40.0 -->
## v0.40.0 — 2026-07-25

- Continued `IMGK-05` with exact per-fact Training TXT projection
  explanations. Dataset now shows whether each confirmed SDXL Tag or Plain
  Language Description is emitted, combined, or omitted, together with its
  Image Knowledge source, final output, and reason. Its Training inspector
  keeps this audit compact instead of repeating the complete caption already
  available in the dedicated export preview.
- Canonical alias resolution, duplicate collapse, explicit export exclusions,
  profile inclusion settings, content-rating limits, and automatic
  training-projection rules now expose one structured decision trace while
  retaining the existing projection engine and output behavior.
- Separate Training TXT export manifests record the same decision details and
  result counts for reproducible audits. These explanations never change Image
  Knowledge, Metadata, source images, or existing TXT.


<!-- collectigen-history:end changelog_release:v0.40.0 -->

<a id="v0401-history"></a>
<!-- collectigen-history:start changelog_release:v0.40.1 -->
## v0.40.1 — 2026-07-25

- Continued `PERF-03` with cooperative cancellation and deterministic resource
  release for Ingest AI work. Plain Language generation now observes
  cancellation while producing tokens, discards interrupted partial output,
  and releases its model after both normal completion and cancellation.
- Ingest batch and one-image AI tasks share explicit cancellation predicates.
  Closing CollectiGen while Ingest AI is active now requests a safe stop and
  waits for the worker to release its resources before the window exits,
  preventing hidden work from continuing after the interface closes.
- Active AI work now leaves a process-owned recovery marker. A later start
  clears dead or PID-reused state automatically and, if the exact prior
  CollectiGen process is still alive, asks before stopping it. Executable,
  process-start, and application-root checks prevent unrelated Python
  processes from being targeted.
- Focused lifecycle tests cover interrupted evidence writes, automatic-analysis
  cleanup, JoyCaption generation cancellation, Ingest shutdown,
  close-while-working behavior, stale process IDs, and restart cleanup. Image
  Knowledge schema and System Knowledge version remain unchanged.


<!-- collectigen-history:end changelog_release:v0.40.1 -->

<a id="v0402-history"></a>
<!-- collectigen-history:start changelog_release:v0.40.2 -->
## v0.40.2 — 2026-07-25

- Continued `PERF-03` by making Dataset batch and one-image AI cooperatively
  cancellable and part of the main-window shutdown drain. Dataset Plain
  Language analysis now saves through the per-image evidence service, so
  completed images are durable resume points, matching evidence is skipped on
  rerun, interrupted output is not saved, and cancellation does not open a
  review queue or appear as a model failure.
- Focused lifecycle tests cover Dataset cancellation, shutdown draining,
  current Plain Language evidence, and cancellation-specific worker signals.
  Image Knowledge schema and System Knowledge version remain unchanged.


<!-- collectigen-history:end changelog_release:v0.40.2 -->

<a id="v0403-history"></a>
<!-- collectigen-history:start changelog_release:v0.40.3 -->
## v0.40.3 — 2026-07-25

- Continued `PERF-03` by moving Tag Encyclopedia tag and category example
  searches onto the shared CPU job coordinator. Equivalent canonical-tag,
  alias, selected-tag intersection, and category-descendant requests now
  deduplicate in flight, reuse a bounded result cache, and stop cooperatively
  when no visible surface still needs them.
- Indexed-evidence revisions invalidate cached paths after saved records
  change, while generation checks continue to reject late results from a prior
  selection. A synthetic 10,000-record regression confirms that a repeated
  equivalent request does not rescan the Dataset index.
- Focused coverage exercises matching semantics, cache invalidation,
  cancellation, shared Qt observers, the existing Tag Encyclopedia gallery
  workflows, and background-job recovery behavior. Image Knowledge schema and
  System Knowledge version remain unchanged.


<!-- collectigen-history:end changelog_release:v0.40.3 -->

<a id="v0404-history"></a>
<!-- collectigen-history:start changelog_release:v0.40.4 -->
## v0.40.4 — 2026-07-25

- Continued `PERF-03` and `UX-01` by moving Review Center question examples
  onto the shared indexed-evidence and compact-gallery path. A question with
  one saved sample now finds every active-library match for the canonical SDXL
  Tag or a reviewed alias, while saved paths remain fallback evidence.
- Multi-tag questions fairly interleave deduplicated matches and label each
  card's selected-tag coverage. The responsive gallery now uses shared status,
  content-safety, density, **Show More**, and double-click editor behavior
  without the previous redundant headings or hard height cap; hidden and stale
  requests cannot repaint the current question.


<!-- collectigen-history:end changelog_release:v0.40.4 -->

<a id="v0405-history"></a>
<!-- collectigen-history:start changelog_release:v0.40.5 -->
## v0.40.5 — 2026-07-25

- Continued `PERF-03` and `UX-01` by making unchanged Ingest **Save and
  Next** actions verified no-ops. They no longer probe Metadata, rewrite the
  image sidecar or TXT projection, or recompute the current gallery card.
- The next checked image is inspected and decoded in the background while the
  current editor remains open. Queue advancement reuses that exact prefetched
  record when its image, sidecar, and TXT fingerprints are still current, and
  falls back safely when any source changed.
- Real edits keep the existing previewed Metadata path and non-forced,
  read-back-verified record save. External sidecar or TXT changes block the
  save without discarding pending edits. Queue position, selected images, the
  active editor tab, and keyboard focus carry forward.
- A deterministic timing matrix measured unchanged saves at 0.21–0.22 ms
  median and 0.34–0.43 ms p95 without file or Metadata work. Edited synthetic
  local saves measured 0.61–0.72 ms median and 0.91–1.09 ms p95; with a
  simulated 25 ms shared-storage write delay they measured 26.31–26.34 ms
  median and 26.77–26.94 ms p95, both with and without Metadata availability.


<!-- collectigen-history:end changelog_release:v0.40.5 -->

<a id="v0410-history"></a>
<!-- collectigen-history:start changelog_release:v0.41.0 -->
## v0.41.0 — 2026-07-26

- Continued `IMGK-05` with the first explicitly configurable deterministic
  fact-expansion policy. Automation now owns an opt-in **Fact expansion**
  configuration for reviewed base/category-base, implication, modifier-value,
  and character/source/outfit relationships, with a bounded one-to-three-step
  depth.
- The universal image-data editor exposes **Add Safe Related Tags** only when
  that policy permits exact eligible suggestions. Its preview names the policy
  and version and lists every target, supporting fact, relationship path, and
  destination scope before staging all accepted additions as one undoable
  edit. Conflicts, ambiguous or unsupported destinations, rejected or absent
  facts, unreviewed relationships, and lexical resemblance remain review-only.
- The policy is disabled by default, changes Image Knowledge only after the
  editor's normal save, and never rewrites TXT, Metadata, captions, image files,
  or file locations.


<!-- collectigen-history:end changelog_release:v0.41.0 -->

<a id="v0420-history"></a>
<!-- collectigen-history:start changelog_release:v0.42.0 -->
## v0.42.0 — 2026-07-26

- Continued `IMGK-05` by completing the current authoritative fact-source
  projection audit. Built-in SDXL Tag projection profiles now include confirmed
  per-object identity and trait facts with the same emitted, combined, or
  omitted explanations used for global, character, scene, custom, general, and
  uncategorized facts.
- The Plain Language-only profile continues to omit structured object facts.
  Existing saved version-1 projection profiles retain their prior object
  omission behavior, exact serialized snapshot, and deterministic fingerprint;
  the current built-in SDXL profiles advance to profile version 2.
- Focused coverage verifies confirmed-absent and per-image export-excluded
  decisions alongside every supported authoritative fact location. Projection
  never changes Image Knowledge, Metadata, source TXT, images, or file
  locations.


<!-- collectigen-history:end changelog_release:v0.42.0 -->

<a id="v0421-history"></a>
<!-- collectigen-history:start changelog_release:v0.42.1 -->
## v0.42.1 — 2026-07-26

- Continued `IMGK-05` by making legacy rule-intent migration recovery
  restart-safe. Opening Automation now detects an interrupted migration and
  restores the exact pre-migration user rules or System Knowledge only when
  the current file still matches the journaled after-state. Files created by
  the interrupted migration are removed when their prior state was absent.
- Diverged files are never overwritten during recovery. Automation remains
  available and surfaces the recovery problem for review. The recovery path
  never changes Image Knowledge, TXT, Metadata, image files, or file
  locations.


<!-- collectigen-history:end changelog_release:v0.42.1 -->

<a id="v0430-history"></a>
<!-- collectigen-history:start changelog_release:v0.43.0 -->
## v0.43.0 — 2026-07-27

- Corrected the `IMGK-05` / `BUG-065` independent-source boundary so one SDXL
  Tag model plus one exact matching pending TXT/Metadata source family can meet
  the minimum safe two-source threshold. TXT and Metadata still contribute only
  one imported-source vote together, one model alone remains review-only, and
  manual and automatic analysis now use the same rule. Setup permits this safe
  one-model configuration and explains the required imported corroboration.
- Corrected the editor-launched AI completion path under `BUG-032` / `BUG-067`.
  Newly auto-confirmed tags now appear immediately in **Already on this image**
  and Tag Manager. The editor reconciles them with staged manual tag and
  description additions/removals, advances the save baseline for its own
  authorized AI write, and no longer reports that write as an outside change.
  Genuine unrelated stale writes retain the existing protection.
- Continued `IMGK-05` / `BUG-032` by replacing the Review Findings and Ignored
  checkbox columns with whole-row click/Ctrl-click/Shift-click selection,
  visible selected counts, and the explicit **Add Selected**, **Dismiss
  Selected**, **Ignore Selected on This Image**, and **Restore Selected**
  actions. Dismiss removes the current review candidate without marking its
  evidence incorrect or creating an ignore; a later new observation is still
  reviewable, and dismissed and ignored decisions remain visibly distinct and
  restorable. Confirmed Review Findings chips now
  open the shared Tag Details editor through double-click, Enter, or their
  context menu without exposing a remove control. Selection, focus, and scroll
  position survive refresh; every new decision and restoration remains staged
  until **Save Changes**, while **Cancel** and restore-before-save remain
  write-free. Raw evidence, TXT, Metadata, image files, and file locations are
  not rewritten by these decisions.
- Continued `IMGK-05` by making legacy per-image tag edits and undo preserve
  confirmed facts, rejected evidence, confirmed-absent decisions, and
  per-image training-export exclusions as separate state. Tag replacements
  and removals now keep those decisions coherent, while pre-upgrade history
  records preserve decision fields they did not capture. This path does not
  write Metadata, image files, or file locations; its existing adjacent TXT
  projection behavior is unchanged.


<!-- collectigen-history:end changelog_release:v0.43.0 -->

<a id="v0431-history"></a>
<!-- collectigen-history:start changelog_release:v0.43.1 -->
## v0.43.1 — 2026-07-27

- Continued the remaining `BUG-032` universal-editor ingress correction. Exact
  entry, the tag palette, Review Findings acceptance, related-tag additions,
  and the known-character handoff now use one staged eligibility boundary.
  Restoring a per-image ignore requires an explicit decision, active global
  evidence-rejection rules block confirmation until reviewed in Automation,
  and diagnostic conflicts require deliberate review. Save-time validation
  catches a bypass without mutating the record, while deterministic training
  projection rules continue to leave valid confirmed Image Knowledge intact.


<!-- collectigen-history:end changelog_release:v0.43.1 -->

<a id="v0432-history"></a>
<!-- collectigen-history:start changelog_release:v0.43.2 -->
## v0.43.2 — 2026-07-27

- Continued `BUG-032` by routing object identity creation and replacement,
  object-owned SDXL Tag additions, and object-scoped related tags through the
  shared ignore, Automation, and diagnostic-conflict eligibility boundary.
  Removing or replacing the object scope now reverses an unused staged ignore
  restoration, while saving a retained association changes only that exact
  per-image decision. The object-removal confirmation now uses an explicit
  supported **Remove Object** action instead of a nonexistent Qt standard
  button.


<!-- collectigen-history:end changelog_release:v0.43.2 -->

<a id="v0433-history"></a>
<!-- collectigen-history:start changelog_release:v0.43.3 -->
## v0.43.3 — 2026-07-27

- Resolved `BUG-071` by cancelling superseded Dataset image-detail work,
  preventing cancelled or deleted-signal workers from publishing late results,
  and giving the visual runner exact background-state diagnostics plus a
  bounded teardown drain. Two consecutive full 112-view 1080p matrices now
  reach the Dataset and universal-editor states with no layout issues.


<!-- collectigen-history:end changelog_release:v0.43.3 -->

<a id="v0440-history"></a>
<!-- collectigen-history:start changelog_release:v0.44.0 -->
## v0.44.0 — 2026-07-27

- Continued `IMGK-05` / `BUG-032` by separating pending SDXL Tag chips from
  Plain Language findings, adding count-bearing pending and confirmed conflict
  filters, and keeping conflict explanations visible through the Tag Manager
  warning icon/count. Pending chips support shared selection and drag/drop;
  every add path retains the staged ignore, Automation, and diagnostic
  eligibility boundary.
- Added the shared three-choice conflict resolution flow: **Replace Conflicting
  Tags** atomically removes only the disclosed existing tags and adds the
  proposal as one undoable staged edit, **Add Both (Keep Conflict)** retains the
  persistent warning, and **Cancel** changes nothing. Undo restores exact tag
  order and any staged per-image-ignore restoration; no choice rewrites raw
  evidence, TXT, or Metadata.
- Corrected the Tag Manager vocabulary boundary. **Create New Tag...** now
  routes to the shared System Knowledge editor, **Add Unlisted Tag to This
  Image...** remains explicitly image-only, and an unlisted confirmed chip can
  use **Create Reusable Tag...** without duplicating or reordering its image
  association. The known-tag palette defaults to eligible choices, provides
  present/conflict views and hidden-match explanations, and keeps **Show More**
  outside scrolling chip content.
- Expanded the supported-1080p matrix to 116 views, including split findings,
  pending and confirmed conflicts, the three-choice conflict prompt, hidden
  palette matches, and unlisted-tag entry. All 634 automated tests, all 48
  native migration checks, and the full matrix pass with zero layout issues.
  The visual runner also keeps exact diagnostics while allowing an actively
  running Dataset detail task a bounded ten-second completion window.


<!-- collectigen-history:end changelog_release:v0.44.0 -->

<a id="v0450-history"></a>
<!-- collectigen-history:start changelog_release:v0.45.0 -->
## v0.45.0 — 2026-07-27

- Continued `IMGK-05` by separating the former composite readiness score into
  Image Knowledge completeness, profile-specific Training Export Health, and
  container-specific Metadata Backup Health. Missing, stale, unavailable, or
  unverified optional TXT/Metadata output no longer lowers Image Knowledge
  completeness; Dataset presents all three states and Ingest explains only
  authoritative-record and review-resolution deductions.
- Training Export Health verifies the exact profile ID/version/fingerprint,
  reproducible snapshot, current Image Knowledge, content, and read-back state.
  Metadata Backup Health compares only the app-owned managed tag field with the
  complete confirmed SDXL Tag set, leaving other embedded fields as evidence.
  Built-in projection profiles advance to version 3 for stable structured-group
  traversal across save/reload; saved version-1/version-2 snapshots retain their
  prior behavior and fingerprints.


<!-- collectigen-history:end changelog_release:v0.45.0 -->

<a id="v0460-history"></a>
<!-- collectigen-history:start changelog_release:v0.46.0 -->
## v0.46.0 — 2026-07-27

- Continued `IMGK-05` with user-authored, versioned Training TXT projection
  profiles. **Manage Profiles…** duplicates immutable CollectiGen profiles,
  previews exact output from the selected image, and records the target,
  objective, trigger policy, included Image Knowledge groups, reviewed
  ordering, aliases, and training-projection rules without changing image
  truth or external files.
- Added a forward-compatible local profile store with stable user IDs,
  independent profile revisions and renderer-format versions, exact stale
  guards, recovery copies, atomic replacement, semantic read-back, rollback,
  future-field preservation, and safe CollectiGen-profile fallback when user
  records are malformed or newer than the running application.


<!-- collectigen-history:end changelog_release:v0.46.0 -->

<a id="v0470-history"></a>
<!-- collectigen-history:start changelog_release:v0.47.0 -->
## v0.47.0 — 2026-07-28

- Continued `IMGK-05` with the final confirmed-fact decision audit. Confirmed
  absence, per-image rejection, global incoming-evidence rejection, diagnostic
  conflicts, and projection-only export exclusions now remain distinct across
  AI consensus, source scans, Review questions, Ingest quick save, Dataset
  batches, the shared multi-image tag workflow, and every universal-editor tag
  ingress. Reversing confirmed absence requires an explicit staged editor
  decision with safe cancel/undo; raw evidence and export exclusions remain
  intact.
- Added the representative IMGK-05 projection scale gate for broad, specific,
  component, combined, character-, object-, scene-, and style-owned facts, with
  built-in strategy differentiation, exclusion/absence checks, exhaustive
  unchanged no-op verification, and bounded incremental-write verification.
  The candidate passes all 658 automated tests, 92 focused recovery checks, the
  118-view supported-1080p matrix with zero layout issues, and a 10,000-image
  run that changed 0 unchanged projections and exactly 100 edited projections.


<!-- collectigen-history:end changelog_release:v0.47.0 -->

<a id="v0480-history"></a>
<!-- collectigen-history:start changelog_release:v0.48.0 -->
## v0.48.0 — 2026-07-28

- Added `SUP-01`'s shared local **Feedback…** workflow in Help,
  Setup maintenance, and library-refresh failure recovery. Reports preserve
  immutable schema-versioned JSON, stable IDs, content fingerprints,
  human-readable copies, exact privacy manifests, optional verified diagnostic
  ZIPs, and separate maintainer disposition/`BUG-*` tracking. User-facing
  classification distinguishes bugs, difficult/confusing workflows, and
  feature/improvement requests instead of asking users to judge severity.
- Optional screenshots, selected-image identity, allowlisted settings, and
  bounded redacted logs now start excluded and remain removable or editable
  before saving. Public builds default to an ignored local `feedback` folder
  beside the application with a final folder override; private checkouts may
  explicitly use an ignored maintainer inbox without uploading anything. The
  older diagnostic helper now excludes
  System/Image Knowledge, review tasks, prompts, executable paths, and raw logs.
- Privacy review now leads with the readable report and creates one clearly
  named verified shareable ZIP by default, then identifies the exact package to
  send without uploading it. Individual packages are capped at 20 MB. The
  completion dialog can copy the readable report and open the unified public
  GitHub feedback form with its stable ID and summary prefilled; the user still
  decides whether to paste, attach, and submit.
- Feedback-specific prompts now use neutral versioned fields, keep reproduction
  or example steps optional, and collapse repetitive progress events in the
  technical context. Reports default to an ignored `feedback` folder beside the
  running application while retaining the final folder override. Summaries are
  limited to 120 characters, and new report folders and individual ZIPs retain
  the stable ID while adding a short filesystem-safe summary suffix.
- Added **Export Collected Feedback…** with reviewed multi-report selection,
  exact archive manifests, stable content fingerprints, and default exclusion
  of previously exported reports. Individual and bulk package history is
  recorded separately from immutable evidence; it never claims that a local
  export was actually uploaded.
- Feedback intake now explicitly treats report prose and attachments as
  untrusted triage evidence rather than instructions: agents must validate and
  deduplicate the package, investigate current behavior and product fit, and
  record a disposition and plan before implementation. **Reviewed but not
  planned** is a valid documented result for unsupported, unsafe, duplicative,
  unclear, or goal-conflicting requests.
- Replaced separate public bug/feature issue forms with one privacy-checked
  feedback form for bugs, difficult workflows, and improvements. The form
  requires the readable report, accepts its reviewed ZIP optionally, warns that
  issues and attachments are public, permits only exact-reviewed fully blurred
  screenshots of Questionable or Explicit images, prohibits unblurred or
  original media while retaining text-only content-safety reports, and routes
  vulnerabilities privately. Current repository and update links now use
  `DigitalSteel7/CollectiGen`.
- Added a deterministic current-surface identity check and a required
  pre-private-beta `QA-02` audit. Current product, repository, package, support,
  and public-facing names must use **CollectiGen**; the functional **Tag
  Manager** workspace/record wording, documented upgrade identifiers, and
  historical records remain deliberate exceptions rather than targets for a
  blind rename.
- Logged high-severity `BUG-072`: the universal image-data editor currently
  bypasses gallery blur and can reveal protected pixels. The feedback workflow
  therefore requires review of the exact screenshot rather than treating the
  configured blur setting as proof. The editor fix remains a pre-beta
  `UX-01`/`QA-02` blocker and is not silently included in `SUP-01`.
- Added `BUG-074`'s shared visible **Feedback…** action to long-lived modal
  editors, setup, review, and management workflows whose modality disables the
  main Help menu. Modal reports preserve staged work and return focus, include
  only a sanitized workflow and active-tab label by default, and offer an
  excluded-by-default screenshot of the active dialog rather than the obscured
  main window. Embedded Setup components, the report/privacy dialogs, and
  simple confirmations remain uncluttered.
- The candidate passes all 699 automated tests and the expanded 122-view
  supported-1080p matrix with zero layout issues, including the feedback form,
  privacy review, completion dialog, archive review, and representative modal
  entry points. A disposable 304-file allowlisted public-source export with 306
  inventoried non-self files passed its privacy/inventory scan and all 224
  public tests with two intentional private-maintainer skips. It contains the
  public report workflow and complete runtime dependency set without the
  private inbox provider, inbox review helper, or any submitted report.


<!-- collectigen-history:end changelog_release:v0.48.0 -->

<a id="v0481-history"></a>
<!-- collectigen-history:start changelog_release:v0.48.1 -->
## v0.48.1 — 2026-07-28

- Fixed `BUG-072`: full-size, universal-editor, and Automation image previews
  now honor the same current content-protection policy as shared galleries.
  Protected and unknown images start blurred in each preview, with a visibly
  temporary, keyboard-accessible reveal that does not inherit or create
  gallery session-reveal state.
- Preview protection now resets when the image or window changes, when the
  content-safety policy changes, and before feedback screenshots are captured.
  The display-only state does not modify Image Knowledge, raw evidence,
  ratings, exports, Automation decisions, or saved content-safety settings.
- Revealed gallery cards now replace **Reveal Blurred Image** with **Hide Image
  Again** in the same right-click menu position. Hiding immediately restores
  blur and clears only that image's remembered session reveal.
- The candidate passes all 704 automated tests and the expanded 125-view
  supported-1080p matrix with zero layout issues. Direct inspection covered
  protected and temporarily revealed editor states, the dark/color-blind
  editor, the Automation preview, and the revealed-card hide menu.


<!-- collectigen-history:end changelog_release:v0.48.1 -->

<a id="v0482-history"></a>
<!-- collectigen-history:start changelog_release:v0.48.2 -->
## v0.48.2 — 2026-07-28

- Implemented the `UX-01` / `BUG-073` Setup leave-warning candidate. Pending
  coordinated AI Analysis values are compared with their last committed
  snapshot and listed by human-readable setting name with bounded old → new
  values; long instructions retain an expandable exact comparison.
- Navigation now offers **Save and Leave**, **Discard Changes**, and **Return to
  Setup**. Application close uses **Save and Close**, **Discard Changes**, and
  **Cancel**. Saving reuses the section validation path and proceeds only after
  the settings file is atomically written and read back; a failed write restores
  the previous file and keeps the staged controls available for correction or
  retry. Discard restores the exact committed controls without affecting
  immediate-save preferences.
- The candidate passes all 713 automated tests and the expanded 128-view
  supported-1080p matrix with zero layout issues. Direct inspection covered the
  pending navigation warning in light mode, close wording in dark/color-blind
  mode, and the expanded exact comparison in high contrast. Live review passed
  on 2026-07-28 without an in-scope `BUG-073` regression.
- Logged `BUG-075` from live review: the automatic startup Ingest refresh can
  open an oversized modal containing repeated, ambiguous invalid-sidecar parser
  failures over an unrelated workspace. The malformed records remain safely
  unchanged, but the follow-up must provide a grouped persistent non-modal
  attention state, bounded examples and hidden counts, stable repeat
  suppression, and a direct recovery handoff. This distinct finding is not
  included in the `BUG-073` implementation candidate.
- Extended the planned `ORG-01` recycle/recovery workflow with a report-first
  orphan-companion audit. JSON, TXT, and linked files whose image appears absent
  must be explained and explicitly selected before they can move to the
  app-managed Recycle Bin; ordinary scans and cleanup never delete them
  automatically. Repository inspection confirms such orphan files did not
  produce the `BUG-075` popup, because that batch starts from discovered images.


<!-- collectigen-history:end changelog_release:v0.48.2 -->

<a id="v0483-history"></a>
<!-- collectigen-history:start changelog_release:v0.48.3 -->
## v0.48.3 — 2026-07-28

- Implemented the `UX-01` / `BUG-075` startup Ingest attention candidate.
  Automatic Ingest refresh failures no longer open an acknowledgement-only
  modal over another workspace. Equivalent failures are grouped in a bounded,
  persistent non-modal state with total and hidden counts, relative context for
  duplicate basenames, and a direct **Review Issues** handoff.
- Invalid Image Knowledge remains byte-exact and the inspector now states that
  images, TXT, Metadata, raw evidence, and malformed sidecars were not rewritten.
  Repair or restore remains deliberate; **Recheck Ingest Folder** is the single
  recovery action.
- Stable path-relative fingerprints suppress repeated unchanged startup
  announcements without hiding the persistent attention control. Foreground
  refreshes, access failures, cancellation, and resolved-state clearing retain
  their distinct outcomes.
- Fixed the live-review performance regression in **Ingest Attention**.
  Immutable path, group, and duplicate-name indexes are prepared once in the
  background; the Problems handoff no longer recomputes the report per card,
  scans unrelated images, or renders twice. A 10,000-failure report prepares in
  about 0.8 seconds on the development machine and 100 published lookups take
  about 0.003 seconds.
- All 722 automated tests pass, and the renewed 131-view supported-1080p
  matrix reports zero layout issues. Light, dark/color-blind, and high-contrast
  attention states were inspected directly. Refreshed user review completed
  without another `BUG-075` failure after the performance correction; all side
  findings from that pass are recorded separately.
- Logged `BUG-076` from refreshed live review: Tag Details nests an expanding
  Character Knowledge tab editor inside its outer Character Knowledge tab,
  repeats authority prose, misaligns relationship state and actions, and leaves
  sparse sections inside a large empty frame. The existing light visual capture
  reproduces the supplied dark-theme evidence, but the gate checked clipping
  rather than density or hierarchy. This distinct `UX-01` / `KUX-02` follow-up
  is not included in the `BUG-075` candidate.
- Enriched existing `BUG-029` from the selected-tag live-review case. Tag
  Encyclopedia currently has no safe exact-duplicate tag merge: its merge
  preview applies to categories, aliases cannot absorb a name still owned by
  another record, removal does not transfer stable relationships or update
  matching images, and Automation merge rules affect training projection only.
  The planned `KUX-02` / `AUT-06` follow-up now requires a canonical-survivor
  System Knowledge preview plus a separate recoverable matching-image
  correction handoff; it is not included in the `BUG-075` candidate.
- Enriched existing `BUG-032` from a multi-character editor case. A
  `same_character` rule correctly downgrades unowned `short hair` and `long
  hair` values to a possible conflict when multiple subjects are present, but
  Tag Manager still counts it as a conflict and tells the user to assign owners
  through a Character tab that edits only the first assignment. The follow-up
  now requires distinct ownership-ambiguity status, multiple subject-slot tag
  assignment, and a reviewed valid-together outcome without deleting true
  image facts. This is not included in the `BUG-075` candidate.
- Enriched existing `BUG-022` from an alias-equivalent Review Findings case.
  The editor can offer an incoming alias as a new fact while its canonical
  stable identity is already confirmed because candidate filtering compares raw
  normalized strings before consistently resolving both sides through System
  Knowledge; cached findings can retain the same stale result. The user
  confirmed the duplicate record had already been removed and the alias saved
  before the screenshot, isolating the active case to stale alias re-resolution.
  The follow-up now requires stable-ID deduplication with exact evidence
  preservation and an explicit `BUG-029` handoff only when a separate canonical
  record actually collides with the alias. This is not included in the
  `BUG-075` candidate.
- Logged `BUG-077` from image-editor live review. Adding/removing tags and
  **Save and Next** can flash dozens of small windows and stall because the
  shared flow layout detaches every visible confirmed, pending, and palette chip
  before deferred deletion. A 48-widget probe produced 48 additional registered
  top-level widgets after one clear. The distinct `UX-01` / `PERF-03` follow-up
  must retain parentage, avoid unchanged full-surface rebuilds, preserve editor
  interaction state, and keep bounded refreshes below 0.2 seconds; it is not
  included in the `BUG-075` candidate.
- Reopened existing `BUG-059` after the confirmed-tag context menus exposed the
  old known-versus-image-only split: a stable tag offers **Open Tag Details...**
  while an unlisted confirmed value offers **Create Reusable Tag...**. The
  clarified contract requires every confirmed SDXL Tag to resolve to one
  reusable System Knowledge identity and be editable. Unknown source values
  remain unconfirmed evidence; every confirmation ingress and legacy orphan
  requires duplicate-aware, recoverable identity creation or reconciliation.
  This extra-high-risk `UX-01` / `IMGK-05` / `SYSK-01` follow-up is separate
  from the `BUG-075` candidate.
- Reopened existing `BUG-072` after an editor preview remained blurred as
  **Checking Content Rating** indefinitely. The shared classifier can complete,
  but its success/failure refresh currently reaches gallery pages only; the
  already-open protected preview retains its initial snapshot. The `UX-01`
  follow-up must publish current-path results to every live secondary preview,
  handle failure/cancellation and queue staleness, preserve deliberate local
  reveal state, and update visible/accessibility text without close/reopen. It
  is separate from the `BUG-075` candidate.
- Enriched existing `BUG-032` after Review Findings presented a tag already
  rejected by an active global Automation rule, then blocked the complete mixed
  selection only after **Add Selected**. The universal editor must reuse the
  pre-presentation suppression already applied by Ingest and workflow status,
  preserve raw evidence, avoid a redundant per-image dismissal, and keep
  unrelated eligible selections addable. This source-specific Automation/parity
  follow-up is separate from the `BUG-075` candidate.
- Enriched existing `BUG-014` after **Export Training TXT...** appeared to
  produce nothing for selected images with confirmed tags and offered only a
  separate folder. The current dialog previews an unnamed arbitrary member of
  the set, leaves an empty result unexplained, and never offers adjacent output.
  The Dataset action cleanup now requires same-stem adjacent TXT as the default,
  a separate mirrored export plus manifest as an explicit alternative,
  deterministic named and aggregate previews, and specific empty-result
  reasons through the verified backup/recovery path. This is not included in
  the `BUG-075` candidate.
- Further clarified `BUG-014` after the combined **Sync Confirmed Data...**
  preview exposed TXT and embedded Metadata as checkboxes and the submitted job
  reportedly produced no useful outcome. The generic sync entry will be removed:
  **Export Training TXT...** exclusively owns TXT, while **Back Up Tags to
  Metadata...** exclusively owns supported managed image fields and must retain
  a durable per-image verified/no-op/failure/recovery report. The reported
  execution no-op still needs synthetic end-to-end reproduction and is not part
  of the `BUG-075` candidate.


<!-- collectigen-history:end changelog_release:v0.48.3 -->

<a id="v0484-history"></a>
<!-- collectigen-history:start changelog_release:v0.48.4 -->
## v0.48.4 — 2026-07-28

- Fixed the reopened `UX-01` / `BUG-072` protected-preview lifecycle. An
  already-open editor, full-size view, or Automation preview now receives the
  completed, unavailable, failed, or cancelled content-rating state for its
  exact current image without requiring close and reopen.
- Ordinary result publication preserves an explicit preview-local temporary
  reveal. Image changes, policy/invalidation changes, window reopen, and
  feedback capture retain their existing re-protection boundaries, while stale
  results for a previous queue image are ignored.
- Visible and accessible protection text updates with the new rating and basis.
  Automation's separate sensitivity caption follows the same live state instead
  of remaining **Checking content rating** after the protected preview resolves.
- The display-only update does not promote evidence or change Image Knowledge,
  raw TXT/Metadata, export decisions, content-safety settings, or image files.
- All 726 automated tests pass. The expanded 132-view supported-1080p matrix
  reports zero layout issues; protected, temporarily revealed, checking, and
  resolved editor/Automation states were inspected directly.


<!-- collectigen-history:end changelog_release:v0.48.4 -->

<a id="v0485-history"></a>
<!-- collectigen-history:start changelog_release:v0.48.5 -->
## v0.48.5 — 2026-07-29

- Fixed `UX-01` / `PERF-03` `BUG-077`: refreshing confirmed, pending, and
  palette SDXL Tag chips no longer detaches visible Qt widgets into temporary
  top-level windows before deferred deletion.
- Shared chip surfaces now reuse unchanged widgets by stable tag identity,
  update only changed presentation and availability state, and preserve
  compatible selection, focus, scroll, accessibility, conflict, and category
  context across add, remove, undo, filter, and queue transitions.
- A representative 56-confirmed-tag, 7-finding, 80-visible-palette editor
  against more than 11,000 System Knowledge records completes add, remove, and
  undo refreshes below the 0.2-second UI-thread boundary with no additional
  top-level windows. **Save and Next** retains the same zero-window invariant.
- All 729 automated tests pass. The 132-view supported-1080p matrix reports
  zero layout issues; light and dark/color-blind confirmed, pending, and palette
  states were inspected directly. Live user review passed on 2026-07-29.


<!-- collectigen-history:end changelog_release:v0.48.5 -->

<a id="v0486-history"></a>
<!-- collectigen-history:start changelog_release:v0.48.6 -->
## v0.48.6 — 2026-07-29

- Fixed `UX-01` / `KUX-02` `BUG-076`: Tag Details now presents embedded
  Character Knowledge as content-sized, accessible sections instead of a
  second expanding tab hierarchy.
- Character Source, Character Identity, and Character Outfit editors keep
  relationship state and actions together, share one aligned wrapping form
  policy, remove repeated authority guidance, and hide empty linked-record
  framing in unlinked states.
- Switching linked records returns the bounded Tag Details scroll area to the
  top while existing typed relationships, legacy-state guidance, automatic
  saving, and data-authority boundaries remain unchanged.
- All 729 automated tests pass. The 132-view supported-1080p matrix reports
  zero layout issues, and linked character and outfit states were inspected
  directly. Live scale, theme, keyboard, and autosave review passed on
  2026-07-29.


<!-- collectigen-history:end changelog_release:v0.48.6 -->

<a id="v0490-history"></a>
<!-- collectigen-history:start changelog_release:v0.49.0 -->
## v0.49.0 — 2026-07-29

- Implemented the reopened `UX-01` / `IMGK-05` `BUG-059` stable confirmed-tag
  identity invariant. Every newly confirmed SDXL Tag now resolves to one live
  reusable System Knowledge identity before the image association is staged or
  saved; unknown TXT, Metadata, and AI values remain unconfirmed evidence.
- Replaced the confirmed image-only **Add Unlisted Tag to This Image...** path
  with **Add Exact Tags...**. Exact canonical and alias matches reuse their
  stable records, genuinely new reviewed values create one uncategorized record
  in a separate verified System Knowledge transaction, and collisions, active
  incoming-evidence ignores, tombstones, or missing identities stop for review.
- Image Knowledge schema v5 stores normalized confirmed-value-to-stable-ID
  links. Older records receive the field through the existing exact-backup
  schema migration without guessing identities; the universal editor exposes a
  bounded, recovery-backed repair review for legacy orphans.
- AI consensus, guided review, image questions, Ingest quick confirmation,
  multi-image tagging, core edit operations, and save/reload now share the same
  identity boundary. Removing facts prunes stale links while exact undo and
  rollback restore their original snapshots.
- Canonical System Knowledge renames retain prior preferred names as durable
  aliases with provenance. Tag removal checks the current indexed library and
  stops when confirmed use exists or source attribution is too old to rule it
  out safely, pending the broader `BUG-029` correction/merge lifecycle.
- All 738 automated tests pass across the complete bounded suite. The
  10,000-image identity audit remains below its one-second regression boundary,
  and the 133-view supported-1080p matrix reports zero layout issues. Exact
  entry and legacy identity-repair states were inspected directly.
- Live user review completed without another in-scope `BUG-059` regression.
  Follow-up requests for recoverable matching-image updates, retroactive
  downstream cleanup, alias-source reconciliation, and Dashboard attention were
  deduplicated into the existing `BUG-029` / `AUT-06` lifecycle instead of
  broadening this checkpoint.


<!-- collectigen-history:end changelog_release:v0.49.0 -->

<a id="v0500-history"></a>
<!-- collectigen-history:start changelog_release:v0.50.0 -->
## v0.50.0 — 2026-07-29

- Added the `BUG-029` / `KUX-02` **Merge Duplicate Tags…** System Knowledge
  operation. An explicit multi-tag selection now chooses one canonical
  survivor, previews aliases and every affected reusable reference, requires
  choices for incompatible reviewed fields, and exposes the same action through
  the Category Workspace Actions menu and tag-chip context menu.
- Duplicate consolidation now preserves donor names as aliases, unions
  compatible provenance and relationships, reassigns category bases and typed
  Character Knowledge links, tombstones donor IDs, and records durable
  donor-to-survivor redirects so existing Image Knowledge stable-ID links
  continue to resolve without rewriting images.
- The multi-file merge uses stale-file rejection, exact backups, atomic writes,
  semantic read-back verification, rollback, and restart recovery. Image, TXT,
  Metadata, and raw evidence remain unchanged; optional matching-image
  normalization remains the separate planned `AUT-06` **Correct image facts**
  job.
- All 748 automated tests pass. The 134-view full supported-1080p matrix reports
  zero layout issues, and the unresolved-conflict merge preview was inspected
  directly.
- Live user review completed without another in-scope duplicate-tag merge
  defect. The dependency-gated matching-image audit and correction, persistent
  Dashboard notice, and cross-entry alias preflight remain the planned
  `BUG-029` / `AUT-06` follow-up.


<!-- collectigen-history:end changelog_release:v0.50.0 -->

<a id="v0501-history"></a>
<!-- collectigen-history:start changelog_release:v0.50.1 -->
## v0.50.1 — 2026-07-29

- Fixed the reopened `BUG-075` Ingest-attention handoff. **Review Issues** and
  the status-bar **Ingest Attention** action still open the first currently
  reviewable affected image, but now give one visible and accessible inline
  explanation when scan/classification work is still catching up, report paths
  left the current Ingest view, content-safety presentation prevents a direct
  preview, or the report contains only a task-level failure. The retained report
  and fingerprint remain unchanged, and activating either review action starts
  no duplicate scan or data write.
- All 16 focused Ingest-attention tests pass. The 135-view full supported-1080p
  matrix reports zero layout issues, and the new unavailable-report state was
  inspected directly. Live user review completed without another in-scope
  defect.


<!-- collectigen-history:end changelog_release:v0.50.1 -->

<a id="v0510-history"></a>
<!-- collectigen-history:start changelog_release:v0.51.0 -->
## v0.51.0 — 2026-07-29

- Added the dependency-ready `AUT-06` **Correct image facts** workbench with one
  persistent **Update Matching Images…** audit. An unscoped launch uses the
  current library index, while a completed **Merge Duplicate Tags…** operation
  offers the same destination prefilled with the exact survivor, donor IDs, and
  source names without starting work automatically.
- The new read-only preview reopens each indexed candidate's authoritative Image
  Knowledge and shows exact canonical-spelling, missing-identity, stable-ID
  redirect, and same-identity duplicate corrections. Applying checked rows runs
  in the background with stale rejection, cooperative cancellation, an
  append-only operation journal, exact restart recovery, read-back verification,
  and all-or-nothing restore of the verified changed subset. Owner/group
  placement, order, decisions, provenance, separately meaningful facts, raw
  evidence, TXT, Metadata, source images, and file locations remain unchanged.
- All 772 automated tests pass. The complete 136-view supported-1080p matrix
  reports zero layout issues, and the new exact-correction preview was inspected
  directly. Live user review completed without another in-scope matching-image
  correction defect.
- Triaged feedback report `CBR-C464135FBF1D46FB` as a reopened `BUG-030` /
  `PERF-03` startup-migration gap rather than an `AUT-06` correction defect.
  The verified screenshot shows the saved 9,538-image view already available
  while a 9,537-image legacy Image Knowledge upgrade is at 5,718. The current
  migration safely upgrades and backs up individual records, but records
  completion only after the whole batch and does not honor cooperative
  cancellation during that phase; an interrupted restart therefore rechecks
  every sidecar header before skipping those already upgraded. No application
  code changed for this out-of-scope report.
- Triaged feedback report `CBR-767BB9E5B4AF4DB8` as a reopened `BUG-059` /
  completed-`IMGK-05` selected-image recovery defect. The verified dialog
  correctly keeps 23 compatible additions actionable and blocks one image whose
  existing confirmed tag lacks a reusable System Knowledge identity, but calls
  that outcome only **Failed**, truncates the reason, and offers no handoff to
  the existing per-image identity repair before retrying the batch. This is
  outside the active `AUT-06` correction candidate; no application code changed
  for this out-of-scope report.
- Triaged feedback report `CBR-E509D4191DA04BD6` as `BUG-080` under the existing
  `PERF-03` job-orchestration boundary. The verified two-tagger, 24-image run
  reached its displayed 52 of 52 when model work finished, then remained active
  for about 72 seconds while uncounted consensus application and final
  review-path discovery continued. The later screenshot confirms completion
  with 20 images needing review and 834 SDXL Tags applied, so the evidence
  supports premature 100% progress rather than an endless active job. No
  application code changed for this out-of-scope report.


<!-- collectigen-history:end changelog_release:v0.51.0 -->

<a id="v0511-history"></a>
<!-- collectigen-history:start changelog_release:v0.51.1 -->
## v0.51.1 — 2026-07-29

- Fixed the reopened `BUG-029` duplicate-tag merge presentation edge. The
  survivor picker now shows tag names without making raw stable IDs look like
  appended name text and states that the survivor's displayed name does not
  change. A verified asynchronous merge reloads the Category Workspace in its
  existing category/search context, removes donor chips, selects only the
  survivor, and reports a saved-but-refresh-failed state explicitly if the live
  presentation cannot reproduce the verified transaction. The merge now
  rewrites and validates only the survivor and records that actually reference
  a donor, so unrelated pre-existing dangling relationships remain exact and
  no longer block the transaction. A rejected merge now explains that both
  selected identities remain unchanged instead of misclassifying every
  validation failure as a storage problem. All 47 focused
  Category Workspace and identity-merge tests pass, and the 136-view
  supported-1080p matrix reports zero layout issues.


<!-- collectigen-history:end changelog_release:v0.51.1 -->

<a id="v0512-history"></a>
<!-- collectigen-history:start changelog_release:v0.51.2 -->
## v0.51.2 — 2026-07-29

- Continued `BUG-022` / `IMGK-05` by making the universal image editor's
  related-tag calculation include its current staged character selection. One
  unambiguous confirmed, reviewed Character Identity tag now reconciles the
  matching typed character assignment immediately, so a reviewed Character
  Source can be suggested and saved without a save-and-reopen cycle. Multiple
  identity matches remain unresolved instead of guessing an owner. Twenty-three
  focused relationship tests and 122 neighboring editor regression tests pass.


<!-- collectigen-history:end changelog_release:v0.51.2 -->

<a id="v0513-history"></a>
<!-- collectigen-history:start changelog_release:v0.51.3 -->
## v0.51.3 — 2026-07-29

- Fixed `BUG-078` / `BUG-079` in one Ingest presentation checkpoint. The
  attached gallery header now visibly labels its **State** filter and exposes
  distinct accessible roles for count, state, size, and selection controls.
  Shared Ingest/Dataset cards show SDXL Tag and Plain Language AI coverage
  separately, including explicit not-run states, rather than hiding the
  distinction behind a generic **AI** badge.
- Clarified that **Ready / high confidence** means no blocking Image Knowledge
  issue was found, not that optional analysis or description work is complete.
  A ready image with no confirmed Plain Language Description keeps that gap
  non-blocking and offers a direct editor action. The presentation performs no
  scan or data write and changes no readiness threshold or evidence decision.


<!-- collectigen-history:end changelog_release:v0.51.3 -->

<a id="v0514-history"></a>
<!-- collectigen-history:start changelog_release:v0.51.4 -->
## v0.51.4 — 2026-07-29

- Simplified Guided Setup's optional-AI step: it now asks whether local AI is
  wanted before showing the SDXL Tag and Plain Language Description choices,
  then opens the existing confirmed installer focused on the selected
  capability instead of displaying the full technical component inventory.


<!-- collectigen-history:end changelog_release:v0.51.4 -->

<a id="v0515-history"></a>
<!-- collectigen-history:start changelog_release:v0.51.5 -->
## v0.51.5 — 2026-07-29

- Fixed `BUG-082` so application-only updates no longer classify an unchanged
  core runtime as damaged. Optional local-AI Python profiles now live in a
  durable, payload-excluded environment that is rebuilt transactionally from
  exact local distributions before acquiring any missing locked wheel, so a
  genuine core-runtime repair does not remove installed capabilities, models,
  or configured storage locations. Staged package verification now rewrites
  only each distribution's top-level inventory, preserving nested vendored
  inventories such as the one carried by setuptools. Setup publishes named
  local rebuild, acquisition, verification, activation, and model phases;
  loaded old binaries become explicit restart cleanup instead of triggering a
  redundant multi-gigabyte verification behind a perpetual **Starting** state.
- Made gallery AI history explicit at a glance: cards now show compact relative
  completion ages for AI Tags and AI Description while keeping exact timestamps
  and full terminology available to assistive descriptions and tooltips.


<!-- collectigen-history:end changelog_release:v0.51.5 -->

<a id="v0520-history"></a>
<!-- collectigen-history:start changelog_release:v0.52.0 -->
## v0.52.0 — 2026-07-30

- Fixed a combined local-AI CUDA conflict exposed by Ingest **Recheck Data**.
  The SDXL Tag runtime now follows ONNX Runtime's PyTorch-compatible DLL search
  order instead of forcing a separately packaged cuDNN build ahead of
  JoyCaption's bundled CUDA libraries. A systemic cuDNN load failure stops
  retrying the same broken model for every selected image, gives restart and
  component-update recovery guidance, and groups identical batch failures into
  one readable explanation while retaining the affected-image count. A live
  post-restart Recheck Data retry verified the corrected combined WD and
  JoyCaption path on the installed NVIDIA runtime.
- Clarified Ingest **Recheck Data** progress by labelling its aggregate count as
  work steps, retaining the selected-image count beside it, and identifying the
  file-check, SDXL Tag, and Plain Language Description phases. Processing,
  cancellation, and AI-skip behavior are unchanged.
- Improved WD speed benchmarking with up to eight local representative images,
  repeated median CPU/CUDA measurements through batch 16, one recommendation
  for the complete enabled tagger pipeline, and versioned model/configuration/
  runtime identity. Stale results are excluded from estimates and link directly
  to re-benchmarking; no image path is retained and no threshold, model choice,
  or accuracy claim is inferred from throughput. A preflight confirmation warns
  that the complete CPU/CUDA matrix may take several minutes or longer, explains
  local-only image handling and safe cancellation, and starts nothing when
  declined.
- Added a separate visible Plain Language speed benchmark for the current saved
  JoyCaption configuration. It warns that the run may take many minutes or
  longer, measures cold-start and repeated warm generation over at most four
  local images, reports seconds per image and generated-token throughput, and
  improves whole-pipeline estimates. It now verifies and names the model's
  actual CUDA placement and native BF16 precision instead of inferring GPU use
  from CUDA availability; a CPU or mixed-device benchmark is rejected rather
  than saved with a misleading NVIDIA label, while ordinary analysis retains
  its recoverable CPU fallback. Setup now calls the shared generation control
  **Number of beams** rather than implying that beam search creates separately
  completed alternative captions, and exposes the measured beam count,
  output-token limit, memory mode, and warm range so costly generation settings
  are visible. Advanced Generation preserves full BF16 as the default and adds
  an explicit 4-bit NF4 option using the reviewed hash-locked BitsAndBytes
  Windows wheel. NF4 remains a user choice, keeps BF16 usable when the optional
  component is absent, and fails clearly if its component, NVIDIA hardware, or
  actual loaded quantization does not match. The JoyCaption-specific vision
  attention output projection remains BF16 after loading, matching TagGUI's
  adapter and preventing PyTorch functional attention from interpreting its
  packed 4-bit storage as a normal matrix. A live RTX 5060 Ti retry at four
  beams and up to 256 generated tokens measured about 14.4 seconds per image
  and 6.5 generated tokens per second in NF4, versus about 122.7 seconds per
  image for the preceding full-BF16 configuration. This verifies NF4
  throughput, not caption quality, so full BF16 remains the preserved default
  pending a separate quality decision. Long optional-component rebuild and
  verification phases now remain visible in both the Components progress bar
  and global activity strip instead of collapsing to only **Working**. Earlier
  unverifiable records become outdated. Results also
  become outdated when the model, prompt, generation settings, configured GPU,
  or runtime changes; saved records retain no image name, path, pixels, or
  generated caption. The benchmark measures speed only and does not tune
  settings or claim caption accuracy.
- Fixed `BUG-085` so JoyCaption's runtime-only cancellation helper is no longer
  copied into durable AI evidence. Reviewed Plain Language Descriptions now
  retain the complete JSON-safe generation settings—including the output-token
  limit—and can pass Metadata preview and atomic Image Knowledge saving, while
  cooperative cancellation continues to stop and discard partial generation.
- Extended the unresolved alternative-wording workflow in `BUG-001`. When an
  image already has confirmed Plain Language, its selected-description action
  now becomes **Use Selected…** and compares the exact current and new text.
  **Use New Description** stages replacement of confirmed prose only and opens
  the ordinary Descriptions editor for correction; **Keep Existing** retains
  the current prose and dismisses the selected finding from active review.
  Neither choice writes before **Save Changes**, removes SDXL Tags, discards raw
  source/AI evidence, or relies on semantic similarity, and the primary workflow
  no longer encourages duplicated prose with an add-both choice.
- Fixed `BUG-083` so opening Setup uses bounded component-readiness checks
  instead of importing optional AI runtimes, recursively measuring every model
  and installed package, and constructing removal previews on the interface
  thread. Exact disk-use measurement remains part of deliberate removal/export
  work, while an explicit runtime-probe failure no longer prevents Setup from
  opening.


<!-- collectigen-history:end changelog_release:v0.52.0 -->

<a id="v0521-history"></a>
<!-- collectigen-history:start changelog_release:v0.52.1 -->
## v0.52.1 — 2026-07-30

- Reopened `BUG-082` after a development-checkout restart exposed four blank
  saved storage locations and reset preferences. Repository-wide pytest startup
  now redirects user data and caches to a per-process synthetic profile before
  any application module can resolve its default paths, then removes only that
  verified synthetic root. Normal settings saves also archive and read back the
  prior file before replacement and retain the ten newest local recovery
  copies, while continuing to preserve unknown future fields.
- Fixed `BUG-087` so Related Tags no longer offers an already-confirmed
  character identity, source, or outfit as another tag to add merely because
  the existing stable identity is stored image-wide. Canonical and alias
  spellings deduplicate by stable ID, while the same missing fact can still be
  reviewed independently for two genuinely different owners.
- Fixed `BUG-088` so successful, partial, cancelled, and failed AI batches
  invalidate only their selected images' derived workflow state. Dataset and
  already-open Tag Encyclopedia or Category Workspace example cards refresh
  completed AI timestamps from durable Image Knowledge without a full-library
  scan; unrelated cached cards, confirmed facts, paging, and selection remain
  unchanged. Single-image AI launched from a contextual editor publishes the
  same bounded refresh, and standard 136-pixel contextual cards use the compact
  **AI Desc.** label so the refreshed state is not clipped.


<!-- collectigen-history:end changelog_release:v0.52.1 -->

<a id="v0530-history"></a>
<!-- collectigen-history:start changelog_release:v0.53.0 -->
## v0.53.0 — 2026-07-30

- Added the approved `AI-01` hardware-aware JoyCaption memory recommendation.
  New or genuinely unset profiles use stable total dedicated NVIDIA memory:
  below 24 GiB, Setup stages 4-bit NF4 when its reviewed component is ready;
  at 24 GiB or above, and on unknown or non-NVIDIA hardware, Full BF16 remains
  the starting mode and recoverable CPU path. A durable explicit-choice marker
  preserves existing BF16 or NF4 selections through upgrades and ordinary
  settings saves. Setup explains the detected total memory and component
  recovery without installing anything silently, and selecting Full BF16 on a
  lower-memory GPU first warns that the model alone needs roughly 17 GB, that
  upstream recommends a 24-GB-class GPU, and that BF16 may be substantially
  slower or may not fit without claiming a universal benchmark multiplier.


<!-- collectigen-history:end changelog_release:v0.53.0 -->

<a id="v0540-history"></a>
<!-- collectigen-history:start changelog_release:v0.54.0 -->
## v0.54.0 — 2026-07-30

- Added an `AI-01` controlled JoyCaption caption-quality comparison. Setup can
  temporarily run Full BF16 and 4-bit NF4 over up to four deliberately selected
  local images with every other saved deterministic generation control held
  fixed. It verifies actual all-CUDA placement and memory mode, releases each
  model before loading the next, supports safe cancellation, and presents
  randomized Caption A/B pairs beside the shared protected image preview.
  Modes are revealed only on request, and closing or cancelling saves no image
  path, generated caption, score, benchmark record, setting, or Image
  Knowledge. In the completed four-image, four-beam, 256-token live review,
  BF16 won three blinded comparisons—slight, moderate, and clear—while NF4 won
  one slightly; the clearest BF16 result avoided a fruit-classification error.
  This supports BF16's highest-fidelity label without overturning NF4's
  hardware-aware default below 24 GiB.


<!-- collectigen-history:end changelog_release:v0.54.0 -->

<a id="v0550-history"></a>
<!-- collectigen-history:start changelog_release:v0.55.0 -->
## v0.55.0 — 2026-07-30

- Added the next controlled `AI-01` JoyCaption quality check. Setup can now
  compare the saved longer description ceiling with TagGUI's 100-token ceiling
  while holding 4-bit NF4, the model, prompt, beams, penalties, GPU, and
  deterministic wording fixed. It runs up to four deliberately selected local
  images through one verified all-CUDA NF4 load, supports safe cancellation,
  and reuses the protected randomized Caption A/B review with length labels
  hidden until requested. Invalid settings or actual placement fail clearly,
  and closing or cancelling saves no selected path, caption, preference,
  benchmark record, setting, Image Knowledge, TXT, or Metadata. In the
  completed live review, both inspected comparisons matched closely until the
  100-token result stopped mid-sentence while the 256-token result completed
  useful scene detail. CollectiGen therefore retains 256 as its default maximum
  and does not recommend 100 as a faster general setting.


<!-- collectigen-history:end changelog_release:v0.55.0 -->

<a id="v0560-history"></a>
<!-- collectigen-history:start changelog_release:v0.56.0 -->
## v0.56.0 — 2026-07-30

- Added the first additional `AI-01` Plain Language adapter: the pinned
  native-Transformers `florence-community/Florence-2-base-ft` checkpoint.
  Setup now lets the user explicitly select JoyCaption or Florence-2 and routes
  setup/recovery, manual and automatic analysis, estimates, speed benchmarks,
  offline model packs, cancellation, and durable per-model evidence through
  that choice. Florence uses its fixed More Detailed Caption task in BF16, so
  JoyCaption-only instructions, NF4 selection, and controlled quality checks
  are disabled with an explanation. Its exact model revision, fixed task,
  generation controls, parsed output, and unsupported confirmed-fact grounding
  are retained in evidence; generated descriptions remain review-only.
- Updated the shared reviewed caption runtime to Transformers 4.56.2,
  Hugging Face Hub 0.34.4, Tokenizers 0.22.0, and hf-xet 1.5.2 with exact wheel
  hashes. The pinned Florence checkpoint loads from verified local files
  without model-supplied Python code or a runtime network fetch. Live testing on
  the reviewed RTX 5060 Ti passed the existing pinned JoyCaption NF4 path and
  pinned Florence BF16 download, offline-only inference, and output parsing
  under the shared runtime. Models remain unbundled and downloads still require
  confirmation.


<!-- collectigen-history:end changelog_release:v0.56.0 -->

<a id="v0570-history"></a>
<!-- collectigen-history:start changelog_release:v0.57.0 -->
## v0.57.0 — 2026-07-30

- Reorganized Setup as the bounded `UX-01` information-architecture slice.
  Four stable roots—**General**, **Library & Storage**, **AI Configuration**,
  and **Maintenance**—now lead to concise secondary tabs instead of placing
  unrelated settings in five increasingly dense flat pages. Startup,
  appearance/content protection, scanning/Metadata import, locations, folder
  organization, AI overview, SDXL Tags, Plain Language Descriptions,
  components/downloads, application updates, Knowledge Packs, and
  Metadata/support each have one predictable home.
- Split AI behavior and configuration by output. SDXL Tag enablement,
  automatic analysis/application, consensus, model choices, benchmarks, and
  suggestion thresholds now stay together; Plain Language enablement, caption
  model, benchmarks, description style/length, and advanced generation stay
  together. Components and model downloads remain embedded in Setup beside
  those destinations, with the existing exact capability recovery and no new
  installer or settings authority.
- Preserved immediate preference saves, coordinated **Save Model Settings**,
  pending-change warnings, model-specific recovery, guided-setup handoffs,
  scrolling, and offline behavior. Setup navigation now uses stable section
  names rather than fragile tab indexes. The future `AUT-06` workbench still
  owns moving automation behavior out of Setup.


<!-- collectigen-history:end changelog_release:v0.57.0 -->

<a id="v0580-history"></a>
<!-- collectigen-history:start changelog_release:v0.58.0 -->
## v0.58.0 — 2026-07-30

- Added the `TAGUI-02` layered SDXL Tag chip appearance profile. The shared chip
  now resolves its left semantic accent, complete inner border, background, and
  text independently through theme/System Knowledge fallback, category
  preference, exact reviewed-sensitivity rules, and an optional stable-ID tag
  override. Selection, keyboard focus, workflow state, and confidence remain
  separate outer indicators, while tooltips identify each effective source.
- Added one **Colors** tab to Tag Details and the same category-scope control
  from **Edit Category Details…**. It provides a live ordinary/selected/focused/
  workflow/confidence preview, inherited choices, exact `#RRGGBB` fields, native
  color pickers, swatches, contrast warnings, safe automatic text, affected
  counts, ordered enabled/disabled sensitivity rules, duplicate prevention,
  automatic saving, Undo/Redo, retry, stale-reference cleanup, and deliberate
  profile import/export.
- Stored appearance in a separate versioned user-owned profile keyed by stable
  tag/category IDs. Writes reject stale state, preserve unknown future fields,
  create recovery backups, replace atomically, verify read-back, roll back
  exactly on failure, and recover interrupted transactions without changing
  System Knowledge, Image Knowledge, captions, Metadata, images, or raw
  evidence. Resolution is revision-cached and covered at 20,000 synthetic tags;
  high-contrast mode visibly substitutes safe text when a preference would be
  unreadable.


<!-- collectigen-history:end changelog_release:v0.58.0 -->

<a id="v0581-history"></a>
<!-- collectigen-history:start changelog_release:v0.58.1 -->
## v0.58.1 — 2026-07-31

- Fixed the reopened `PERF-03` / `BUG-030` legacy Image Knowledge migration
  resume path. Every verified old-to-current sidecar upgrade now refreshes its
  rebuildable Dataset row and managed-scan identity, records exact current
  image/sidecar signatures plus the target schema, and commits that checkpoint
  before progress advances.
- **Cancel Safely** now stops both format checking and schema writes after the
  current image. Verified successes remain available when another record is
  read-only or fails, while the affected record restores its exact backup and
  remains visible for a later retry. Changed or corrupt checkpoints fail closed.
- Restart reports retained upgrades first and excludes them from repeated
  header inspection. A disposable 10,000-record migration stopped at 5,000,
  validated the retained half in 0.426 seconds, completed only the remaining
  half, and then validated all 10,000 unchanged records in 0.797 seconds with no
  sidecar reopen or persistent rewrite. The complete automated suite passes
  891 tests.
- Investigated frequent Windows alert sounds and recorded `BUG-089` under the
  ongoing `UX-01` notification contract. The app has no explicit audio engine;
  the evidence points to routine outcomes using alert-severity modal dialogs.
  This patch does not mute safety or recovery errors.


<!-- collectigen-history:end changelog_release:v0.58.1 -->

<a id="v0582-history"></a>
<!-- collectigen-history:start changelog_release:v0.58.2 -->
## v0.58.2 — 2026-07-31

- Continued `BUG-022` by resolving confirmed and incoming Review Findings
  spellings through the same stable System Knowledge identity. Metadata, TXT,
  cached, and AI aliases now display only the canonical SDXL Tag when it is
  still reviewable and are not offered at all when that identity is already
  confirmed; exact source evidence remains unchanged.
- Fixed `UX-01` / `BUG-090`: the universal image-data editor now bounds its
  preferred size to the current monitor's usable work area, and its dense
  Review Findings page scrolls internally so lower actions remain reachable at
  high display scaling.
- Continued `UX-01` / `BUG-032` editor clarity. Confirmed and pending conflict
  chips now retain a warning marker and accessible conflict state independent
  of category, selection, and keyboard focus, with a visible **Show Conflicts**
  action that isolates every involved confirmed tag.
- Known-tag palette browsing no longer mutates the image on an ordinary click.
  A tag is staged only by dragging it to confirmed tags or choosing the
  pointer- and keyboard-accessible **Add to This Image** action; both paths use
  the existing eligibility, conflict, ignore-restoration, undo, and staged-save
  boundary.
- Selectable tag chips now retain an explicit check marker while selected, so
  Ctrl-click deselection remains unmistakable even when the chip keeps its
  dashed keyboard-focus ring.
- Split findings into their canonical workspaces: pending SDXL Tags and tag AI
  actions now live in **Tag Manager**, while pending Plain Language findings and
  description AI/ignore actions live in **Descriptions**. **Review Summary**
  retains only count-bearing navigation and the explicit cross-type clear
  action.


<!-- collectigen-history:end changelog_release:v0.58.2 -->

<a id="v0590-history"></a>
<!-- collectigen-history:start changelog_release:v0.59.0 -->
## v0.59.0 — 2026-07-31

- Began `AUT-05` with a shared, opt-in **Prepare Preferred Descriptions...**
  batch for selected Ingest or Dataset images. The preview separates empty
  fills, exact prior-captioner upgrades, already-current results, and held
  review cases; only unchanged attributable prose is eligible. Submission
  marks JSON Image Knowledge provisionally prepared while preserving both
  captioners' raw evidence and decisions, and adds stale guards, safe
  cancellation, interrupted-operation recovery, read-back verification, and
  whole-batch undo without rewriting TXT, Metadata, or image files.


<!-- collectigen-history:end changelog_release:v0.59.0 -->

<a id="v0600-history"></a>
<!-- collectigen-history:start changelog_release:v0.60.0 -->
## v0.60.0 — 2026-07-31

- Continued `AUT-05` with one shared inline **Prepare Images** workflow on
  Ingest and Dataset. Ingest now prepares all available incoming images only
  when no cards are explicitly selected; Dataset accepts selected images or
  the current **Incomplete** result. The shared job visibly controls inward
  TXT/Metadata evidence, local SDXL Tag and Plain Language suggestions, safe
  agreed facts, a persisted Hours/Days AI freshness window, and force-all
  rescans. Exact image/model/revision/prompt/settings changes always invalidate
  reuse. Raw evidence and conflicts remain reviewable, safe preferred-caption
  fills/upgrades retain whole-batch undo, and the overlapping visible Ingest
  recheck, refresh, separate suggestion, and temporary preferred-description
  commands are removed in favor of **Prepare Images** and **Run AI...**. Ingest
  and Dataset now keep selection-only work in one contextual **Actions** menu
  instead of separate AI and hidden bulk-action button rows. Ingest also
  replaces its duplicate movement controls with one **Move to...** menu for
  Library, Problems, or a selected library folder; **Undo Move** appears only
  after a move is available to restore.


<!-- collectigen-history:end changelog_release:v0.60.0 -->

<a id="v0610-history"></a>
<!-- collectigen-history:start changelog_release:v0.61.0 -->
## v0.61.0 — 2026-07-31

- Continued `AUT-05` with shared Conservative, Balanced, and visibly warned
  Permissive preparation-confidence shortcuts plus editable Custom controls.
  Users can set the exact minimum independent Tag votes, decide whether matching
  TXT/Metadata contributes one corroborating vote, enable safe Tag confirmation
  independently from Description fill/upgrade, and see Custom whenever the
  values no longer match a preset. One-vote operation remains visibly warned;
  known identity, type, conflict, ignore/rejection, stale-source, availability,
  and write-safety checks remain mandatory.
- Standardized the affected generation and preparation UI on **Tags** and
  **Descriptions** for image data, and **AI Tags** and **AI Descriptions** when
  local models generate it. Internal schema and evidence kinds retain their
  exact `sdxl_tags` and `plain_language` technical identities.
- Condensed shared preparation controls into responsive **Sources**, **AI
  Generation**, and **Automatic Changes** sections. Detailed policy and reuse
  explanations now live on the relevant tooltips and accessible descriptions;
  the visible summary is one compact scope/reuse/confidence line, while the
  one-model confirmation warning remains visible. Ingest and Dataset now place
  their count/filter/size/selection gallery headers directly above the cards,
  with preparation and other actions kept outside that attached gallery stack.
- Aligned **Setup > AI Configuration** with those preparation controls. The
  **Tags** and **Descriptions** tabs now separate concise **AI Generation** and
  **Automatic Changes** sections, expose the same saved preparation confidence,
  Tag-vote, TXT/Metadata-vote, safe-confirmation, and Description fill/upgrade
  defaults, and distinguish **During Prepare** from **After Library Checks**.
  Model and threshold explanations move to tooltips and accessibility text;
  one-model confirmation remains visibly warned. A successful Setup save
  refreshes already-open Ingest and Dataset preparation controls immediately.
- Unified preparation now journals every inward-evidence, AI-evidence,
  safely-agreed-tag, and preferred-description Image Knowledge mutation under
  one batch operation. A matching paused or interrupted scope resumes the same
  transaction, completed current AI evidence is reused, and **Undo
  Preparation** restores the whole batch only while every affected record still
  matches an exact journal state. TXT, Metadata, and image files are never
  rewritten; stale inward evidence and later user edits block automatic writes
  or undo instead of being overwritten.


<!-- collectigen-history:end changelog_release:v0.61.0 -->

<a id="v0620-history"></a>
<!-- collectigen-history:start changelog_release:v0.62.0 -->
## v0.62.0 — 2026-07-31

- Added the first `KM-04` / `AUT-06` typed relationship foundation. Tag
  Encyclopedia now has one searchable **Manage Relationships** workspace for
  names, allowed details, broader/entailed/advisory meaning, scoped contrary
  values, and category/character/source/outfit links. Reviewed defaults and
  personal overrides use a versioned stable-ID store with validation,
  stale-write guards, recovery copies, reset, exact unknown-field round trips,
  and a report-only legacy migration inventory.
- Added the reviewed Hair Length pilot. Long, Very Long, and Absurdly Long are
  one compatible specificity branch; Short, Medium, and Long branches are
  contrary only for the same character. The existing diagnostic conflict
  consumer now follows these branches without crossing character ownership.
- Advanced new training profiles to projection format 4 with **Keep Most
  Specific**, **Include Broader Tags**, and **As Confirmed** policies. Exports
  apply hierarchy only to known owners, hold contrary branches for review,
  retain unowned ambiguity, record per-fact relationship paths and the exact
  relationship fingerprint, and preserve format-v3 snapshot output and
  fingerprints.


<!-- collectigen-history:end changelog_release:v0.62.0 -->

<a id="v0630-history"></a>
<!-- collectigen-history:start changelog_release:v0.63.0 -->
## v0.63.0 — 2026-07-31

- Completed the final `AUT-05` shared-run candidate. Dataset, Ingest, the
  universal editor, and gallery context menus now use one screen-bounded **Run
  AI...** dialog for an active image or explicit selection, with common AI Tag,
  AI Description, freshness, force-rerun, safe-consensus, estimate, progress,
  cancellation, evidence, and Review Findings behavior. Page-local runners are
  removed. Each run persists completed, partial, already-current, conflicted,
  and failed per-image explanations in a content-addressed journal snapshot and
  browses large results through a 200-row incremental table. Cancellation keeps
  exact completed passes for reuse.
- Corrected `BUG-080` progress accounting so multi-model AI work reserves
  explicit steps for safe Tag consensus/application and final Review Findings
  discovery. The job no longer displays 100% while those phases remain, and
  automatic/background analysis uses the same complete work-unit accounting.


<!-- collectigen-history:end changelog_release:v0.63.0 -->

<a id="v0640-history"></a>
<!-- collectigen-history:start changelog_release:v0.64.0 -->
## v0.64.0 — 2026-07-31

- Added a durable confirmed-component Setup queue under `PERF-03`. Separately
  approved AI Tag, AI Description, application-repair, and ExifTool setup now
  waits in deterministic order behind existing work, shows running/waiting and
  per-operation results in **Components & Downloads**, supports independent
  waiting cancellation and failed-item retry, resumes incomplete confirmed work
  after restart, and rechecks exact profiles, settings, hardware, destinations,
  staging space, and current installation state before execution. Duplicate,
  already-current, incompatible, and unsafe requests are rejected without
  repeating downloads or weakening the original confirmation boundary.


<!-- collectigen-history:end changelog_release:v0.64.0 -->

<a id="v0650-history"></a>
<!-- collectigen-history:start changelog_release:v0.65.0 -->
## v0.65.0 — 2026-07-31

- Added one shared, typed per-image decision service under `PERF-03` for
  accepting findings, marking them **Not on This Image**, choosing **Decide
  Later**, and restoring either reversible decision. Ingest, Dataset review,
  Review Center questions, guided review, direct AI actions, preferred
  Description preparation, workflow/completeness state, and the universal
  editor now observe the same Tag and Description decision boundary.
- Fixed `BUG-091`: Ingest no longer treats unchecked or unchosen AI findings as
  durable rejections and no longer exposes a parallel **Import All** writer.
  Its selected-image panel now opens **Review Findings** in the universal
  editor, where each outcome is explicit and staged until save.
- Renamed the neutral review action to **Decide Later**. It retains exact raw
  source and AI evidence, distinguishes repeated runs from the same model,
  preserves later evidence as reviewable, supports partial multi-sentence
  Description decisions, reconciles Tag aliases, and remains compatible with
  existing rejected/dismissed records without a schema migration.


<!-- collectigen-history:end changelog_release:v0.65.0 -->

<a id="v0660-history"></a>
<!-- collectigen-history:start changelog_release:v0.66.0 -->
## v0.66.0 — 2026-07-31

- Reopened `BUG-049` under `KUX-02`: removing a reusable SDXL Tag that is still
  confirmed on indexed images now offers one explicit **Remove from All
  Images…** path instead of stopping at an acknowledgement. The reviewed batch
  shows every affected image, removes only the selected confirmed facts through
  stale checks, an operation journal, exact read-back, and undo, and deletes the
  System Knowledge record only after every affected image finishes safely. Raw
  evidence, TXT, Metadata, source images, file locations, and Automation rules
  remain unchanged; no background removal is started.
- Renaming a reusable SDXL Tag now offers **Update All Images…** when the current
  library index contains matching confirmed facts. The opt-in handoff reuses the
  existing stable-identity correction workflow to update canonical display
  snapshots without changing fact scope, order, decisions, provenance, or raw
  evidence; declining keeps current image spellings and nothing runs silently.


<!-- collectigen-history:end changelog_release:v0.66.0 -->

<a id="v0661-history"></a>
<!-- collectigen-history:start changelog_release:v0.66.1 -->
## v0.66.1 — 2026-07-31

- Continued `PERF-03` with one application-close lifecycle for coordinator-owned
  work. Final window shutdown now stops new CPU/I/O/GPU submissions, requests
  cooperative cancellation for queued and running ordinary jobs, and performs
  a bounded drain. Confirmed Setup operations keep their durable recovery state
  instead of being rewritten as user cancellations, so interrupted component
  transactions can resume safely on the next launch. Focused coverage includes
  queued/running shutdown, late-submission rejection, recoverable Setup restart,
  matching GPU-request deduplication, and CPU/GPU contention.


<!-- collectigen-history:end changelog_release:v0.66.1 -->

<a id="v0662-history"></a>
<!-- collectigen-history:start changelog_release:v0.66.2 -->
## v0.66.2 — 2026-08-01

- Continued `PERF-03` with a durable normalized SDXL Tag evidence index inside
  the rebuildable machine-local Dataset cache. Tag Encyclopedia, Category
  Workspace, and Review Center evidence queries now reuse indexed saved rows
  across application restart instead of reparsing every cached image record on
  the first selection. Existing cache-v2 rows migrate locally without touching
  images, sidecars, TXT, or Metadata; committed updates and removals advance one
  durable generation, while rollback leaves the prior query snapshot intact.
  Missing or damaged evidence-index tables fall back safely and rebuild from
  saved disposable rows. Focused coverage includes a 10,000-record migration
  and query while its simulated shared-library root is disconnected.


<!-- collectigen-history:end changelog_release:v0.66.2 -->

<a id="v0663-history"></a>
<!-- collectigen-history:start changelog_release:v0.66.3 -->
## v0.66.3 — 2026-08-01

- Fixed `PERF-03` / `BUG-069`: ordinary Tag Encyclopedia and Automation
  knowledge edits no longer clear the complete gallery content-rating cache or
  enqueue a full-library rating pass. Name, description, color, caption-order,
  unrelated relationship, rule-metadata, and sensitivity-neutral category
  structure changes enqueue zero rating work.
- Direct sensitivity, alias, tag-membership, duplicate-merge,
  and removal changes now carry stable affected identities. Category
  sensitivity and reparent/merge/delete/restore operations persist the exact
  tags whose effective inherited rating changed so Undo and Redo retain the
  same scoped invalidation boundary.
- A coalesced, cancellable shared-coordinator query uses the durable normalized
  evidence index, then keeps only exact confirmed Image Knowledge sources.
  Only matching images are invalidated and reclassified; current unrelated
  cache entries remain reusable, and a lookup failure protects visible images
  for lazy recovery instead of starting an automatic full-library scan.


<!-- collectigen-history:end changelog_release:v0.66.3 -->

<a id="v0664-history"></a>
<!-- collectigen-history:start changelog_release:v0.66.4 -->
## v0.66.4 — 2026-08-01

- Completed the final `PERF-03` non-AI coordination candidate. Ingest folder
  inventory and all-image workflow-state classification now run as shared,
  coordinator-owned I/O jobs instead of untracked page-local pool work.
- Matching observers receive the same live progress from one deduplicated job.
  Superseded Ingest classification requests cancel cooperatively and restart
  only after the prior job stops, while final application shutdown cancels and
  drains these scans through the existing coordinator lifecycle.
- The final orchestration matrix retains immediate machine-local cached views
  for temporarily disconnected shared libraries, exact checkpoint/rule
  invalidation, interrupted-job resume, rapid stale-result rejection,
  serialized GPU work beside independent CPU work, bounded shutdown, and the
  measured 10,000-image/gallery paths.


<!-- collectigen-history:end changelog_release:v0.66.4 -->

<a id="v0670-history"></a>
<!-- collectigen-history:start changelog_release:v0.67.0 -->
## v0.67.0 — 2026-08-01

- Started `LIB-01` with versioned named image-library profiles for Local Only,
  network/shared, desktop-synchronized cloud, and removable/archive storage.
  Setup can add, edit, activate, and remove definitions without moving or
  scanning files; the active profile remains compatible with existing Dataset
  and Ingest paths. Legacy working folders become stable Local Only profiles,
  duplicate or nested roots are rejected, role-specific offline/availability
  consequences are visible, and a central fail-closed policy denies Local Only
  content to hosted/network adapters until a separately previewed boundary
  action is confirmed. Verified multi-library transfer, private backup roles,
  Add Images, collision/hash naming, and restart recovery remain open.


<!-- collectigen-history:end changelog_release:v0.67.0 -->

<a id="v0680-history"></a>
<!-- collectigen-history:start changelog_release:v0.68.0 -->
## v0.68.0 — 2026-08-01

- Continued `LIB-01` by making Ingest's **Move to Library...** choose an exact
  named destination and show its role, routed family paths, collision/space
  result, transfer method, and Local Only boundary before submission. Crossing
  that boundary keeps every move action disabled until the user separately
  confirms the displayed scope. The shared move-history service now rejects
  stale previews and concurrent collisions, uses no-replace rename on one
  volume, and uses fsynced copy/hash/read-back verification before source
  removal across volumes. Cancellation and recoverable failures preserve the
  source; durable journal evidence completes or rolls back interrupted work on
  restart, and undo verifies that moved files have not changed before restoring
  them. Dataset multi-library moves, Add Images, private-backup roles, hash
  naming, and cloud placeholder/sync-conflict specialization remain open.


<!-- collectigen-history:end changelog_release:v0.68.0 -->

<a id="v0690-history"></a>
<!-- collectigen-history:start changelog_release:v0.69.0 -->
## v0.69.0 — 2026-08-01

- Continued `LIB-01` by adding **Move to Library...** to Dataset's selected-image
  **Actions** menu. Dataset and Ingest now share one exact named-destination
  preview for source paths, readiness, routes, collisions, copy space, transfer
  method, and Local Only boundary confirmation. Dataset preflight and application
  run in the background with safe cancellation, stale-plan rejection, verified
  complete-family transfer, partial-result reporting, refresh, and the existing
  journaled Undo; confirmed-data projection remains a separate Dataset action.


<!-- collectigen-history:end changelog_release:v0.69.0 -->

