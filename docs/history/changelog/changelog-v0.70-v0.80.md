# released-changelog-wrapup-006 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="v0700-history"></a>
<!-- collectigen-history:start changelog_release:v0.70.0 -->
## v0.70.0 — 2026-08-01

- Continued `LIB-01` with **Add Images...** beside Ingest refresh. Selected
  image files or a chosen folder now receive a cancellable, no-write preview of
  exact complete-family destinations, preserved subfolders, duplicates,
  unsupported entries, collisions, combined free-space needs, storage roles,
  and any Local Only boundary confirmation before choosing **Copy to Ingest**
  or **Move to Ingest**. Copy keeps the original family; Move removes it only
  after verified destination read-back. Both reuse the shared journaled transfer
  engine, restart recovery, partial-result reporting, stale/collision guards,
  and contextual Undo. Copy Undo removes only an unchanged imported family
  while its verified original still exists. Added images return through the
  ordinary Ingest preparation path without confirming evidence or rewriting
  TXT/Metadata.


<!-- collectigen-history:end changelog_release:v0.70.0 -->

<a id="v0710-history"></a>
<!-- collectigen-history:start changelog_release:v0.71.0 -->
## v0.71.0 — 2026-08-01

- Continued `LIB-01` with one saved **Keep current filename** or **Rename using
  image hash** choice shared by Ingest and Dataset moves. Hash naming uses the
  full SHA-256 of the exact image bytes for the image and every recognized
  related file, previews the complete resulting paths, keeps exact duplicates
  at their source for review, and blocks hash-name or sidecar-family conflicts
  without overwriting. Execution rechecks the digest and retains the original
  name/path plus the resulting name in verified journal, recovery, and Undo
  provenance.


<!-- collectigen-history:end changelog_release:v0.71.0 -->

<a id="v0720-history"></a>
<!-- collectigen-history:start changelog_release:v0.72.0 -->
## v0.72.0 — 2026-08-02

- Continued `LIB-01` by presenting every named image library as a peer
  collection rather than a backup role. Dataset's **Change Library...** chooser
  now lists configured personal, shared, synchronized, and removable libraries
  with their storage consequences; switching changes the active Dataset view
  without moving or mixing files. Ingest and Dataset retain explicit
  destination selection for moving chosen image families between libraries.


<!-- collectigen-history:end changelog_release:v0.72.0 -->

<a id="v0730-history"></a>
<!-- collectigen-history:start changelog_release:v0.73.0 -->
## v0.73.0 — 2026-08-02

- Continued `LIB-01` with one federated image catalog across separately named
  libraries. The app now considers all included libraries by default, offers a
  persistent global single- or multi-library filter, keeps source-library
  identity visible on shared image cards and inspectors, and aggregates
  Dataset, Dashboard, Review Center, Automation, and Knowledge behavior without
  moving or merging files. A library marked **Default** supplies initial focus
  and older single-folder compatibility only; it no longer hides its peers.


<!-- collectigen-history:end changelog_release:v0.73.0 -->

<a id="v0740-history"></a>
<!-- collectigen-history:start changelog_release:v0.74.0 -->
## v0.74.0 — 2026-08-02

- Continued `LIB-01` with non-hydrating cloud-file availability and
  synchronization-conflict safety across the federated catalog. Online-only
  images remain visible from saved local catalog information without being
  opened for thumbnails, content classification, analysis, initialization,
  migration, or moves. Conflict-held and read-only families disclose their
  recovery state and block writes, while unaffected peer libraries remain
  usable. Refresh and the complete verified transfer path recheck local
  presence before every content read or mutation. Cloud-mounted drives such as
  Google Drive are covered alongside conventional synchronized folders; files
  kept available offline work normally, and the storage type alone never blocks
  them.


<!-- collectigen-history:end changelog_release:v0.74.0 -->

<a id="v0750-history"></a>
<!-- collectigen-history:start changelog_release:v0.75.0 -->
## v0.75.0 — 2026-08-02

- Completed the final `LIB-01` cross-role movement and recovery matrix. Named
  library moves now reserve same-volume rename for Local Only-to-Local Only
  transfers. Any Network / Shared, Cloud Drive / Synced Folder, Removable /
  Archive, or unsupported fail-closed endpoint uses verified copy, destination
  read-back, and only then source removal—even when Windows reports both paths
  on one filesystem device. Add Images uses the same role-aware policy, while
  cancellation, disconnection, restart recovery, Undo, privacy confirmation,
  collision, low-space, external-change, and availability safeguards remain in
  the single shared transfer engine.


<!-- collectigen-history:end changelog_release:v0.75.0 -->

<a id="v0760-history"></a>
<!-- collectigen-history:start changelog_release:v0.76.0 -->
## v0.76.0 — 2026-08-02

- Started the `BRAND-01` release identity integration with the user-approved
  **Facet Loop / Gallery Loom hybrid A** direction. A deterministic editable
  SVG master now drives matched light-background, dark-background, monochrome,
  transparent raster, and multi-frame Windows icon assets with recorded
  provenance and rebuild checks. The candidate gives the Qt application,
  About dialog, README, portable package, and public-source boundary one
  canonical visual identity while preserving the functional **Tag Manager**
  workspace label and the existing compatibility identity. Product-owner
  review rejected the first overly simplified production trace; the revised
  master was then rebuilt from curated Bézier contours based directly on the
  approved silhouette. Product-owner review accepted its flowing asymmetric
  ribbons, curved returns, white separations, blue tonal transitions, and
  outward-floating diamond. A subsequent live Windows About review replaced
  the washed-out pale theme variant there with the primary blue mark, enlarged
  it to 112 logical pixels, and enabled smooth aspect-preserving scaling; the
  corrected live About presentation passed product-owner review.
- Narrowed the planned local-AI and community-source expansion around
  demonstrated user needs. `AI-01` now validates the shipped WD, JoyCaption,
  and Florence baseline before adding models; `SRC-01` is an explicit Civitai
  model-evidence lookup rather than an embedded marketplace; standalone
  `SRC-02` is reviewed but not planned without a second provider; `KM-03`
  remains local and review-led; and `KM-04` retains relationship migration,
  layered authority, restoration, and safe pack precedence while deferring a
  hosted pack marketplace and official rating-tier distribution split.
- Reframed the training and generation roadmap as one closed local
  creation loop. `TRN-01` now owns explainable goal-led image selection and a
  reproducible neutral manifest; `TRN-03` decides the supported OneTrainer and
  kohya/sd-scripts boundary; new `TRN-04` owns deliberate adapter-backed
  training with progress, recovery, verified outputs, and model lineage; and a
  bounded `MOD-01` foundation bridges those outputs into generation. `GEN-05`
  now provides resource- and capability-aware preflight, `GEN-08` is a concrete
  prompt and regeneration-planning workspace, `GEN-06` submits through explicit
  local SwarmUI, ComfyUI, Forge/A1111, or SD.Next adapters, and `GEN-07` returns
  reviewed outcomes as qualified guidance. Manual export/import remains usable
  at every boundary, and an embedded inference runtime remains a later adapter
  evaluation rather than a hidden fallback.


<!-- collectigen-history:end changelog_release:v0.76.0 -->

<a id="v0761-history"></a>
<!-- collectigen-history:start changelog_release:v0.76.1 -->
## v0.76.1 — 2026-08-02

- Replaced the mutable `get-pip.py` bootstrap URL with the official versioned
  pip 26.2 wheel and its reviewed SHA-256. Clean runtime builds and startup
  repair now execute that verified wheel with package-index access disabled,
  validate the installed pip version, retain hash-locked core dependency
  installation, and record the exact wheel source and digest in the runtime
  manifest. The dependency-currentness and public-component audits now include
  the same pip version contract, resolving `BUG-093` without bypassing a trust
  check. Versioned ExifTool artifacts now use a verified SourceForge download
  mirror instead of the selector that repeatedly chose an unavailable mirror,
  while retaining the same reviewed archive and checksum.
- A disposable privacy-clean export passed its inventory/privacy scan but
  exposed the pre-existing omission of `core/confirmed_tag_identity.py` from
  the public-source allowlist. The independent release-boundary defect is
  retained as `BUG-094` rather than concealed inside this runtime fix.
- Completed `BRAND-01` after the final v0.76.1 portable package opened normally
  and product-owner review passed for its About version plus Windows title-bar,
  taskbar, Alt-Tab, and Explorer icon presentation.


<!-- collectigen-history:end changelog_release:v0.76.1 -->

<a id="v0762-history"></a>
<!-- collectigen-history:start changelog_release:v0.76.2 -->
## v0.76.2 — 2026-08-02

- Started the `DOC-01` public documentation package for the v0.76.2 pre-release
  candidate. A goal-led user guide now covers portable startup and verification,
  first run, the current workflow, data ownership, backup/recovery, updates,
  offline and optional-AI behavior, tested Windows/filesystem boundaries,
  accessibility, privacy, support/security routes, troubleshooting, and known
  limitations without presenting planned trainer or generator connections as
  shipped features. README now leads public readers to that version-matched set
  and no longer links to the private roadmap from a sanitized export.
- Added four synthetic light/dark public screenshots with alt text, captions,
  CC-BY-SA-4.0 provenance, exact dimensions and SHA-256 values, and a
  deterministic builder that rejects a failing visual report and strips PNG
  metadata. The public-source and portable-package gates now require the guide,
  media contract, versioned manifest, and all four images. A fresh 424-file
  privacy-clean export passed its privacy/component audits and 82 focused tests;
  its no-archive v0.76.2 portable package passed the bundled clean-machine gate.
- Replaced obsolete product-name release asset filenames in current public
  instructions and release tooling with `collectigen-release.json` and
  `collectigen-release.json.sig`. Update discovery and offline import still
  accept older signed bundles, while functional **Tag Manager** workspace
  wording and hidden data/update compatibility identifiers remain unchanged.
- Product-owner review passed for the final guide, four public screenshots,
  v0.76.2 About presentation, and the distinction between CollectiGen product
  identity and the functional **Tag Manager** workspace, completing `DOC-01`.
- Resolved `BUG-094` under the continuing `REL-02` public-source contract. The
  allowlist now includes six required runtime modules that were already tracked
  and imported by the private application, and a clean-export regression imports
  both the shared core and Qt application entry point without private-tree
  assistance. A 414-file privacy-clean export passed its inventory/privacy scan,
  component audit, 53 focused tests, and portable clean-machine package gate.


<!-- collectigen-history:end changelog_release:v0.76.2 -->

<a id="v0770-history"></a>
<!-- collectigen-history:start changelog_release:v0.77.0 -->
## v0.77.0 — 2026-08-03

- Started the `OFF-01` final offline-first release gate. Setup can now export
  and import a complete hash-verified optional-AI Python environment as a local
  file, separate from exact-revision model packs, with profile/runtime
  compatibility checks and staged replacement that preserves the installed
  environment on failure. The offline model-pack matrix now covers all five WD
  v3 taggers, JoyCaption, and Florence-2.
- JoyCaption and Florence-2 runtime loading now explicitly forbids hidden model
  fetches and model-supplied remote code. Online application update downloads
  have a visible safe-cancel path that retains only resumable partial state and
  never queues a cancelled update. The new offline-first audit records every
  shipped network entry point, the blocked-network/10,000-record/recovery
  matrix, and the honest future boundary for community-source caches.
- Product-owner review passed for the blocked-network portable start, ordinary
  local navigation, and the separate Model Pack and AI Components workflow,
  completing `OFF-01`.


<!-- collectigen-history:end changelog_release:v0.77.0 -->

<a id="v0771-history"></a>
<!-- collectigen-history:start changelog_release:v0.77.1 -->
## v0.77.1 — 2026-08-03

- Enriched open `BUG-014` from Dataset live review: **Prepare Selected Images**
  can read external evidence, run AI, and apply enabled safe automatic changes,
  while **Review Data...** opens the same selection sequentially for manual
  decisions without AI. The current adjacent controls do not disclose that
  distinction and visually prioritize the automated path; the existing Dataset
  action-system cleanup now explicitly owns this workflow clarity correction.
- Enriched `BUG-089` after live retesting continued to produce repeated Windows
  alert sounds across multiple ordinary workflows, not only one Tag Manager
  action, including exactly two sounds immediately on cold launch before any
  user input. The app-wide notification-severity trace must start before
  startup-managed work and correlate those events with `PERF-03`; this evidence
  remains separate from the current `BUG-032` layout and search candidate.
- Logged `BUG-095` from live review: an ordinary close and reopen can trigger
  several minutes of startup scans before the app is practically usable. This
  is a new `PERF-03` startup/orchestration regression, not the narrower resolved
  `BUG-030` interruption/migration defect; diagnosis must measure job causality,
  cache reuse, contention, and time to usable foreground work without inspecting
  private library contents. The requested direction is durable per-scan results
  keyed to exact file, authority, rule/configuration, and schema dependencies,
  with narrow change-based invalidation instead of a fresh scan every launch.
  Content-sensitivity classification is the first concrete reproduction:
  completed protective display ratings appear to be forgotten on close and
  checked again after reopening despite the existing retained-rating contract.
- Reclassified the v1 milestone as the first mostly stable, feature-complete
  beta. All currently planned features remain pre-v1, independent reproducible
  bugs take priority at task boundaries, and already-started incomplete feature
  parents must finish before new feature work or expansion. The final `QA-02`
  gate now follows that complete feature and defect boundary. Reconciled the
  defect log by moving 21 verified fixes out of the open section; 18 genuinely
  incomplete or reopened findings remain. The bounded `BUG-032` Tag Manager
  layout and exact-search correction passed its focused live review; the broader
  remaining `BUG-032` source-specific and multi-subject work stays open.
- Closed `BUG-009` with the missing exact lowercase Metadata regression. A
  punctuationless sentence in a Metadata Tag field remains exact raw evidence,
  becomes an ambiguous typed finding with a visible warning, is reclassified
  out of a stale Tag cache, and is not offered as an actionable Tag in Ingest or
  the universal editor. This records and protects the behavior already present
  in the approved `v0.13.0` implementation; no application code changed.
- Expanded the Dataset search field to match confirmed Plain Language
  Descriptions as well as filenames, folder paths, and indexed SDXL Tags. The
  rebuildable cache keeps Tags and Descriptions in separate typed fields, and
  older rows refresh once when their library is readable instead of treating
  prose as tag evidence or claiming unavailable Description coverage.
- Reorganized the universal editor's crowded **Tag Manager** workspace. The
  confirmed tags on the current image remain continuously visible, while
  count-bearing **Review Pending**, nonempty **Related Tags**, and **Add Known
  Tags** secondary tabs give each review/add workflow usable height without
  changing drag-to-confirm, staged save/cancel, conflict, or evidence behavior.
  Focused live review remains open after a dense 25-confirmed/8-pending state
  exposed a failed height allocation: the confirmed chip area collapses to one
  clipped row behind the secondary tabs. The in-scope follow-up must prevent
  either workspace from starving the other and preserve user-adjusted context.
  The same review found that Add Known Tags search outcomes are disconnected
  from their next actions: already-present matches should reveal the confirmed
  chip, reviewed blockers should open their canonical resolution, and a truly
  unmatched query should offer contextual reusable-tag creation without forcing
  the user to find a remote toolbar action and retype the name. Exact searches
  must also say immediately when the tag is already on this image and offer to
  reveal its confirmed chip, without requiring an Availability-filter change
  or manual inspection of the confirmed list. The post-reporting candidate now
  uses a user-resizable vertical workspace with protected minimum heights and
  places an exact-query status and next action beside the search: reveal an
  already-confirmed tag, add an eligible reusable tag, open conflict review, or
  create a genuinely unmatched tag with the query retained. The focused Tag
  Manager suites pass (102 tests), and a dense synthetic 1900x1260 capture
  keeps all 32 confirmed tags and the secondary workspace usable. The refreshed
  2026-08-03 live reporting pass completed without an in-scope regression; its
  separate startup, Dataset-action, new-tag-editor, and character-model findings
  remain tracked under their existing owners.
- Reopened `BUG-068` after live review reproduced the full edit-only New SDXL
  Tag dialog: the unavailable example message is duplicated, post-create
  controls occupy the form, and only **Close** is visible instead of persistent
  **Create Tag** and **Cancel**. Character Identity creation must also offer a
  coherent existing-character link or reviewed character-record path, with
  tag-only creation retained when identity evidence is insufficient and
  every post-create tab bound to the exact returned stable Tag even when the
  current Tag list filter hides it. Invalid unsaved Tag Details now have an
  explicit discard-and-close recovery path that preserves the last verified
  System Knowledge record.
  Post-create state must also stop presenting contradictory identities: the
  title, saved canonical name, structural category path, semantic role, example
  status, and originating image-add request must reconcile immediately. A tag
  created from Add Known Tags returns visibly staged on that image, or reports
  the exact blocker and retry path rather than silently losing the task.
- Extended open `BUG-022` after live review showed a staged Character Identity
  tag in Tag Manager while the Character tab still reported **Not set** and
  **Not assigned**. Exact reviewed identities must reconcile immediately into
  the staged typed assignment—or a named ambiguous/unlinked/conflicting review
  state—with coherent undo, cancel, save, Character Source, and outfit context.
  The final correction must remove the redundant singleton
  Type/Character/Outfit fact store in favor of a tag-rooted Character view:
  reusable identities, sources, outfits, and relationships live behind stable
  tags, while images normally confirm only those tags. Multiple characters are
  grouped directly; image-specific ownership is optional only when genuinely
  ambiguous, and legacy assignment data must migrate without loss.
- Corrected the acknowledgement-only removed-tag blockers under `BUG-059` with
  one shared **Review Removed Tag** flow. Ingest/Dataset selected-image tagging,
  Dataset Focused review, Image Editor pending/manual/reusable additions and
  legacy repair, Ingest quick-save, Category membership, and direct Tag Details
  creation can restore the same reviewed stable identity and resume the original
  action. Restoration is one verified System Knowledge transaction; image edits
  retain their separate save/preview boundary, while cancellation and
  under-evidenced recovery remain write-safe.
- Fixed the reopened `BUG-024` Tag Details example gallery so retired loading
  labels and image cards become hidden and non-interactive immediately, before
  deferred widget destruction. Rapid context changes can no longer display a
  stale card beside the current result or a completed result beside **Loading
  matching images...**. Its exact regression and 47 focused Knowledge tests
  pass, the current full 171-view supported-1080p matrix reports zero issues,
  direct capture inspection shows one current generation, and refreshed live
  review passed.
- Renamed the universal editor's unclear **Add Exact Tags...** disclosure to
  **Paste Tag List...** and made its tooltip and entry prompt state the
  comma-separated bulk purpose before it competes with known-tag search or
  deliberate reusable-tag creation.
- Corrected a `BUG-094` public-source recurrence found by the v0.77.1 release
  gate. The allowlist now includes the already-tracked removed-tag review module
  required by the image editor, so an isolated privacy-clean export can import
  the Qt application without private-tree assistance.


<!-- collectigen-history:end changelog_release:v0.77.1 -->

<a id="v0780-history"></a>
<!-- collectigen-history:start changelog_release:v0.78.0 -->
## v0.78.0 — 2026-08-05

- Reconciled the last grouped Review and editor workflow findings. Review
  Center now retires obsolete unknown/new Tag questions when their exact saved
  value resolves to a canonical Tag or alias, records the stable identity, and
  leaves unrelated or title-only questions untouched. Related Tags prints the
  reviewed path and support beside each compact group, offers **Inspect
  Paths...** and a direct **Edit Starting Tag...** repair handoff, and no longer
  reserves a large empty result area. Leaving **Add Tags** clears its transient
  typed query, and blocking Tag Details validation remains visible in a fixed
  status banner instead of being hidden below the scrolling form.
- Replaced the reusable modifier value's unbounded compatible-Base chip wall
  with an on-demand background review workspace. Ordinary Tag Details no longer
  scans every SDXL Tag before opening. The workspace shows only canonical policy
  owners, labels explicit, foundation, migrated, and missing-provenance sources,
  supports search/source filters and 200-row incremental paging, stages scoped
  additions/removals, and writes them once as a verified batch. Failed writes
  restore memory and disk, close is guarded while saving, and both staged edits
  and the last saved batch have exact undo paths. Ambiguous real policies remain
  for deliberate review instead of being silently reclassified or deleted.
- Simplified the grouped universal image editor for combined review. The visible
  workspace now goes directly to Tag Manager, Descriptions, Ignored, and
  Metadata; retained object-assignment data continues to round-trip without a
  redundant per-image authoring tab, and the retained recognized-character
  action stages its stable Tag and assignment without trying to navigate to that
  removed tab. **Add Tags** owns compact filters plus Create/Paste/Undo; Add and
  Related Tag palettes share multi-select and group drag/add; the search also
  filters confirmed Tags; and one prominent top-level **Prepare Image** menu
  replaces separate AI commands. Metadata reference sections use bounded tabs and review-bearing tabs
  receive a subtle reduced-motion-aware attention pulse. Ingest and Dataset use
  the same Quick Review inspector language. A preferred-name edit refreshes open
  image views through stable identity immediately, suppresses the old alias as a
  duplicate finding, and always offers the existing Automation **Update Matching
  Images...** audit even when cached impact is zero or unavailable. This display
  refresh never rewrites Image Knowledge, TXT, Metadata, or raw evidence.
- Bounded Tag Details example galleries so their cards no longer force a large
  empty scroll region below the final row. Current-page tab sizing now ignores
  taller hidden tabs, keeps the Basics form and its examples adjacent, and puts
  any spare height after the bounded gallery instead of manufacturing a large
  blank gap or outer-dialog scroll range. The Relationships tab now presents
  the effective Base SDXL Tag as the primary category-colored relationship with
  explicit, inherited, category-base, and unavailable states. **Reusable
  variations** is now one compact canonical policy editor: base Tags declare
  stable families such as Color and Material, modifier values expose compatible
  base Tags through those same policies, composed Tags inherit their Base Tag's
  policy, and explicit-none remains distinct from inheritance. Unknown future
  family IDs round-trip without loss. The broader reviewed **Meaning &
  Usage** definition and tooltip population remains the separately governed
  `KM-03` work rather than treating generic provenance notes as definitions.
- Made reusable modifier families category-backed System Knowledge. Any stable
  category can be designated in place as a reusable family without moving it
  beneath **Reusable Modifiers**; reviewed tags in that category and its
  descendants provide the stable values while aliases remain identity-aware
  search terms. Base tags store the accepted category IDs in deliberate order,
  and the built-in Color, Material, and Pattern compatibility names resolve to
  those same canonical category identities instead of a competing literal
  registry. Presentation-only category edits also avoid repeating the complete
  structural-health inventory, keeping the 20,000-tag interaction gate bounded.
- Prevented Prepare Image and AI reconciliation from restoring a tag that the
  current image has ignored. Suppression now compares stable tag identity across
  preferred-name changes and aliases in source, AI, cached, reconciliation, and
  safe-auto-merge paths. Starting preparation with staged editor changes first
  requires the user to save them, so an AI job cannot read an older disk state
  and reverse a newer ignore decision.
- Simplified the Colors tab's conditional-rule empty state. With no rules it
  now shows a short explanation and **Add Rule** instead of a large empty list
  plus enabled-looking condition and color controls; adding or selecting a rule
  reveals the bounded editor. Tag Details now contains only the selected tag's
  exact override and a handoff to one Tag Encyclopedia **Manage Tag Colors…**
  workspace. That shared workspace owns category defaults, global sensitivity
  rules, profile import/export, and stale-reference cleanup; Category Details
  opens it with the current category selected.
- Grouped the current Tag Encyclopedia corrections for one combined review.
  Filtered review views now identify their scope beside the category tree, keep
  a just-resolved zero-match category visible, explain what a missing semantic
  relationship means, and return to **All tags** through the canonical Review
  selector. The command hierarchy now follows the newer Ingest/Dataset pattern:
  one page search and Review selector, compact History/New/Knowledge Actions
  menus, and one category-level **Add Tag...** primary action plus a shared
  **Actions** menu. Hidden Tag Details and Caption Sequence models are deferred
  until those workflows are opened, avoiding duplicate large-vocabulary work on
  first navigation. Reusable-tag creation starts
  with a compact Basics form and persistent **Cancel** / **Create Tag** actions,
  transitions to the exact saved identity, and stages a created tag back on the
  originating image. Character categories remain tag-based and do not silently
  create per-image assignments. A unique direct canonical Tag whose normalized
  name equals its category now becomes a derived, non-persisted category anchor,
  so `belt` resolves Belt variants without dozens of false missing-relationship
  findings; explicit reviewed bases still win and ambiguous duplicate matches
  remain reviewable. Double-clicking one Category Structure row now opens the
  existing category editor; a materialized Tag row uses the existing Tag Details
  command, while multi-selection keeps its shared Actions behavior. `BUG-096`
  passed the combined live review. `BUG-096` is resolved. The remaining
  `BUG-068` Character Identity creation candidate now defaults to **Keep
  reusable Tag only** and offers explicit **Link an existing character** or
  **Create a new character record** outcomes. Existing-character search includes
  preferred names, aliases, and Character Source context; already-owned records
  are blocked, optional `{character} from {source}` aliases remain deliberate,
  and reviewed links reuse the stale-guarded, backup/read-back character bridge.
  Record creation continues into the existing focused Character editor only
  after the stable Tag is verified, while cancellation safely retains the Tag
  without a typed link. Image-originated creation now returns the stable Tag to
  its editor exactly once. The combined live creation/edit review passed, so
  `BUG-068` is resolved.
- Corrected the reported `BUG-048` modifier-value dead state in Tag Details.
  Tags without an effective Base, or whose Base has no reviewed modifier
  policy, now receive a direct explanation instead of an unusable picker and
  enabled-looking action; existing values remain visible and protected. Valid
  policies begin with no candidate implicitly selected, enable Add only after a
  deliberate reviewed choice, prevent duplicates, and use the corrected
  **Search reviewed modifier values...** wording. A unique exact-name suffix may
  be suggested as a Base for review, but is never selected or saved
  automatically. The canonical inherited/explicit reusable-family policy and
  its base/value/composed-tag editor are now implemented under `BUG-048` /
  `KM-03`; canonical typed derivation migration and the full vocabulary audit
  remain open under `KM-03` / `KM-04`.
- Grouped the universal-editor review corrections. Description replacement is
  now a top-to-bottom new/current/editable-result workflow with **Use Edited
  Result**, **Use New Only**, and **Keep Existing**, while attributed evidence
  remains unchanged and nothing writes before **Save Changes**. Accepting Tags
  or Descriptions no longer forces the editor into Tag Manager; ordinary review
  continues in place. This completes the directly reported `BUG-001` decision
  surface and implements the bounded `BUG-035` candidate, while keeping their
  broader classification/provenance and live-review gates open.
- Grouped the Dataset/Ingest clarity and continuity corrections. Unaccepted
  canonical tag conflicts now enter the shared workflow state as **Tag
  relationship needs review**; Dataset preserves the selected inspector tab
  across images; the indexed filter is named **Images with Problems**; and the
  uncached **Find Attention** action is removed. Folder audit and Problems-folder
  access share **Library Actions**. A rejected direct **Review Data...** button
  has been removed because it duplicated card double-click/Enter and the shared
  image action. Preparation remains the sole visible bulk primary, but the
  persistent Sources/AI Generation/Automatic Changes panels are removed from
  both pages. The compact action opens one shared scope-aware dialog; its
  choices remain staged until **Start Preparation**, while Cancel saves and
  starts nothing. Ingest's AI estimate is shown there and follows the staged AI
  choices. These are bounded candidates for
  `BUG-011`, `BUG-014`, `BUG-016`, and `BUG-037`, all retained for their combined
  live or broader actionability gates.
- Added the first grouped startup/dialog correction for `BUG-089` and `BUG-034`.
  A privacy-safe notification trace is installed before main-window startup and
  records severity, hashed title identity, startup phase, and modal/window class
  without paths or image names. Optional Metadata failures and retryable
  automatic-AI outcomes stay inline, while blocking image-authority startup
  failures are combined into at most one modal. Startup vocabulary rows now
  support visible, case-insensitive header sorting with numeric image counts,
  deterministic ties, and stable row decisions. The final combined live pass
  accepted sorting and ordinary notification behavior without another alert.
  Follow-up tracing identified routine `QAccessible.Event.Alert` emissions as
  the invisible sound source, including startup Dashboard updates and the exact
  right-click **Edit Tag** reproduction. Routine accessible status updates now
  use polite announcement events instead, and modal tracing records one
  top-level blocked window rather than every child control. Safety/recovery
  dialogs remain visible and modal.
- Final pre-manual verification passes all 1,196 current automated tests through
  the documented fresh-process gate: 1,012 main tests, the complete 14-test
  `BUG-092` editor stress module, and 170 standalone core, generation, and Image
  Knowledge checks. The editor-restoration regression asserts the semantic
  **Descriptions** tab rather than a removed numeric layout. The seven-page
  1080p smoke pass and complete 172-view supported-1080p matrix report zero
  layout issues, and direct inspection accepts the streamlined Tag Encyclopedia
  beside the newer Ingest/Dataset command language.
- Implemented the `BUG-095` remembered-startup performance candidate under
  `PERF-03`. Startup no longer reserves the coordinator's exclusive slot while
  validating a saved library; exact storage inventory makes that library
  browsable and editable before later initialization, AI, analysis, and
  migration phases finish. One shared image/TXT/JSON signature pass now
  publishes unchanged rows to managed initialization, Dataset analysis, and
  protective content ratings, while a changed synthetic image invalidates only
  itself. Dataset, Ingest, and Problems request ratings only for the visible
  page instead of the complete collection, and validated saved rating rows no
  longer trigger a second filesystem or sidecar check. Directory enumeration
  also supplies existence, provider-attribute, and mode facts once per current
  image family rather than repeating missing-companion and mode stats. A
  synthetic 10,000-image unchanged restore reused all rows, left zero pending
  Dataset analysis, and measured 0.666 seconds for availability inventory plus
  0.986 seconds for exact validation on local storage. Focused restart,
  one-change, cancellation, unavailable-storage, rating, and coordinator checks
  pass. The broad suite passes 1,160 tests with the independently passing
  `BUG-092` editor stress test deselected; that test's complete 14-test module
  passes separately, while the known accumulated-Qt-state monolithic hang
  remains owned by `BUG-092`. The final live unchanged-reopen pass accepted
  practical foreground availability, resolving `BUG-095` while retaining the
  ongoing `PERF-03` scale contract.
- Reopened a bounded `BUG-032` secondary-tab regression after v0.77.1 live
  review showed Related Tags painting over the active Review Pending workspace.
  The related-tag refresh explicitly shows its managed tab page even when that
  page is not current; the correction must restore exclusive tab-owned
  visibility and preserve the active workspace through suggestion refresh,
  staging/undo, and resize. A second live screenshot reproduces overlapping
  content with **Add Known Tags** current and all three secondary workspaces
  populated, confirming this is a complete tab-stack lifecycle issue rather
  than one undersized Review Pending state. The correction removes the related
  page's explicit visibility calls and leaves insertion/removal and current-page
  visibility to the tab stack. All three populated current-page permutations
  remain isolated across suggestion removal/restoration; 103 affected tests and
  three bounded synthetic 1900x1260 captures pass. Provisional live review also
  passed; the exact regression will be repeated after the broader bug-fix pass.
- Extended open `BUG-001` after v0.77.1 live review showed the new selected
  Description in a secondary right-hand panel and offered only wholesale
  replacement or keeping the current prose. The completion gate now requires a
  clear new-finding-to-result flow with an editable combined draft, so useful
  new sentences can be incorporated into existing confirmed Descriptions before
  staging without discarding attributed source/AI evidence or writing before
  **Save Changes**.


<!-- collectigen-history:end changelog_release:v0.78.0 -->

<a id="v0790-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.0 -->
## v0.79.0 — 2026-08-10

- Replaced the `KM-04` / `BUG-048` generic **Manage Relationships** form with
  one task-focused batch and audit workbench. **Names & Meaning**, **Reusable
  Details**, **Compatibility**, **Characters**, and **Migration & History**
  separate ordinary jobs instead of mixing 26,000-plus records with a
  type-changing one-record editor. Batch actions default to the exact selected
  Tags; **All filtered Tags** is an explicit counted scope. Broader Tag, Also
  Means, broad/narrow reusable-value policies, Category-branch rules, policy
  removal/reset, and mutually contrary sets show exact change/unchanged/hold
  previews and save through their existing atomic recovery writers rather than
  repeated row saves. The reusable section also shows and filters current
  effective policy state directly. One session Undo restores the complete prior
  batch, unsafe self/redundant links are held or normalized, and a constraint
  selection that would expand beyond 100 members is rejected with its exact
  pair count. Individual Tag and typed Character records open their focused
  editors; aliases and mixed character meanings are not flattened into unsafe
  bulk actions. Tables render 200 of 20,000 tested rows initially. Caching the
  exact Category-anchor map once per stale-guarded policy session reduced the
  synthetic full-workbench gate from about 25 seconds to 2.14 seconds. A
  bounded confirmed-identity lookup now queries the maintained stable-name
  index for only the requested image Tags instead of rebuilding the complete
  vocabulary map on every selection; a conservative scan remains for requested
  unresolved names after direct in-memory edits. Its 20,000-Tag regression stays
  below the 200 ms interaction ceiling. A dedicated four-view 1080p visual gate
  covers the batch sections and transaction preview, and the final 175-view
  release matrix reports zero layout issues.
- Fixed `BUG-111` in **New SDXL Tag names found**. Bulk decisions now target
  **Selected Tags** by default and show the exact selected count. Applying to
  **All Visible Tags** requires an explicit filter-aware scope choice and shows
  that exact count; clearing the selection disables the selected-scope action
  instead of silently falling back to the current row or every visible row.
- Fixed the reopened `BUG-009` Metadata description fragments that still reached
  startup Tag intake. Clear subject-verb descriptions such as `background
  includes ...`, counted-subject fragments such as `two fantasy characters
  with ...`, and concise clauses such as `she looks surprised` now remain
  attributed ambiguous Metadata evidence. Conservative Tag-shaped phrases
  such as `holding gun with both hands` remain available for review, and exact
  raw Metadata is unchanged.
- Reopened and corrected `BUG-008` under `KM-04`. **Compare Local and Shipped
  System Knowledge** no longer claims that every legacy difference was a
  deliberate edit: it presents preserved differences as **Keep Current Value**
  versus **Use Shipped Value**, classifies current-only, current-blank,
  different, and hidden-local states, humanizes structured representative and
  relationship data, and adds bounded search plus record/difference filters.
  Closing keeps current values; selected-field and complete-record shipped-value
  actions retain the existing stale guard, exact backup, read-back, rollback,
  and startup recovery boundary. Private checkouts additionally expose **Review
  Selected for Future Defaults…**, which overlays only selected local fields on
  the shipped record before reusing the existing sanitizer, complete-reference
  validation, backup, and promotion transaction. Unselected local fields remain
  local; public source and packages still omit the promotion control and
  implementation, and no Git action is automatic.
- Added one shared `BUG-029` / `AUT-06` **Review Other Names** preflight for
  Tag Details, startup **Use Existing Tag**, and Review Center alias decisions.
  It resolves each spelling across live preferred names, canonical Other Names,
  ambiguous ownership, and removed-vocabulary history before any writer starts,
  then shows cached confirmed-image, TXT, Metadata, and AI counts in separate
  columns without reading source files. Live ownership collisions cannot be
  reassigned through an ordinary alias edit: the review opens the existing
  recoverable **Merge Duplicate Tags…** workflow, while removed identities open
  their exact recovery view. Removing an Other Name is blocked when confirmed
  image uses remain or the cached impact is unavailable and hands the exact
  stable-ID/name scope to **Review Matching Images…**; the alias stays intact
  until that reviewed correction is complete. All save services repeat the
  identity/tombstone check so a stale or non-UI caller cannot bypass it.
- Added the `BUG-029` / `AUT-06` cached **Alias cleanup available** Dashboard
  handoff. A canonical Tag rename now records only its stable identity, prior
  reusable name, and aggregate saved-index count in a rebuildable downstream-
  update cache; no image paths or evidence are persisted there. Dashboard reads
  that cache without scanning and opens the exact saved scope through **Review
  Downstream Updates…**. An explicit Automation audit publishes distinct
  indexed-image, checked-candidate, correctable, held, and overlapping-warning
  counts; applied or restored work keeps a confirming review visible, and only
  a completed audit with no remaining work clears the notice. System Knowledge
  edits still never rewrite Image Knowledge, TXT, Metadata, source images, or
  raw observations automatically. The shared correction workspace now leads
  with **Link confirmed image Tags to System Knowledge**, names the existing and
  preferred Tags in each row, distinguishes visible-name changes from internal
  links, keeps stable IDs as secondary detail, and reports checked candidates,
  exact corrections, overlapping review notes, and separately held images as
  related counts. Its split action rows stay in-window at supported 1080p, and
  the apply confirmation states that no facts are added and names **Restore
  Last Correction**. The reopened `BUG-101` correction restores the intended
  ellipsis consistently in the Dashboard action, its regression assertion, and
  the linked changelog/backlog/roadmap text.
- Added a deliberate, read-only **Review Allowed Details Policies** workflow for
  the remaining `KM-04` / `BUG-048` real-policy review. It lists one row per
  direct Base Tag/family decision, defaults to missing/invalid/compatibility
  scopes that need review, and can filter all-value, narrow, no-details, and
  compatibility policies. Each row exposes stable IDs, source, layer,
  provenance, relationship IDs, and the exact All/Only/All-except rule counts;
  inherited Tags are represented once by their editable source owner. The
  selected owner opens directly on Tag Details' Relationships tab, which
  remains the sole writer. The inventory does not infer semantic fit or inspect
  or rewrite private System Knowledge. **Manage Relationships** now defaults to
  active records, separates disabled history and review state, sorts rows by
  relationship type and endpoint, and gives each row a consistent endpoint,
  type, authority, review, and lifecycle summary with exact shown/total counts.
  Read-only authority no longer leaves a misleading disabled save action. Tag
  Details can preview and **Reset Direct Policy…** for either personal or legacy
  compatibility Allowed Details; the confirmation names the current policy and
  exact reviewed-default, foundation, inherited, or unset result before the
  existing stale-guarded, backed-up, verified, rollback-safe transaction clears
  the direct authority and old-reader projection. Image Knowledge, captions,
  TXT, Metadata, raw evidence, and images remain unchanged.
- Retired the remaining ordinary modifier-projection reads in the bounded
  `KM-04` / `BUG-048` consumer path. **Related Tags** now traverses the layered
  canonical `modifier_value` result, including only unrepresented exceptional
  compatibility values, and a damaged relationship store fails closed instead
  of reviving stale inline `attributes`. The reusable-policy restore action now
  derives its state from direct canonical user `allowed_dimension` authority
  rather than `allowed_modifier_groups`. One cached relationship snapshot and
  composition index serve a suggestion pass, keeping the stable-ID traversal
  bounded. The inline fields remain preserved old-reader, lifecycle, migration,
  and exceptional-value compatibility data; this does not yet delete projection
  storage.
- Corrected the `KM-04` / `BUG-048` foundation-policy authority exposed by the
  live `striped` review. A Tag's reusable `concept_id` classification no longer
  turns that Tag into a reviewed owner of the concept's **Allowed Details**;
  only an exact foundation concept name/declared alias, canonical relationship,
  disclosed inline compatibility policy, or Base Tag inheritance can supply
  that authority. This removes classification-derived rows such as `6 arms`,
  `abs`, and `alcohol` from the reviewed Pattern inventory while retaining exact
  identities such as `pants`. The reverse workspace's **Add Base Tag…** picker
  can also create a genuinely missing exact Tag, clearly states that the family
  remains staged until **Review and Save**, and changes no Image Knowledge,
  TXT, Metadata, or image files during identity creation.
- Reworked the same Allowed Details candidate so a reusable Category supplies a
  value collection without implying compatibility. Each Base Tag/family policy
  can now record **All values**, **Only selected values**, or **All except
  selected values** with stable Tag endpoints. Legacy family-only policies are
  visibly unreviewed and cannot offer new composition values. Tag Details adds
  a bounded searched scope editor with one-click broad scope and Select/Clear
  Matching operations; composition slots contain only applicable values. The
  modifier reverse workspace now allows or excludes the exact selected value
  without removing its entire family or changing sibling values.
- Extended those value scopes to reusable collections with child Categories.
  A Base Tag can now apply searched bulk allow/exclude rules to dynamic
  descendant branches and layer exact Tag overrides without turning every child
  Category into another collection. Exact Tags override branch rules, the
  deepest nested branch wins, and composition, reverse compatibility,
  inheritance, persistence, Knowledge Pack import, read-back verification, and
  Undo share the same stable-ID policy.
- Clarified reusable-category authority in Category Workspace without breaking
  its hierarchy. Branches anchored by protected system categories remain
  visually separate, built-in collections such as Patterns state **Built-in
  reusable value collection — always enabled**, and only the locked rows are
  labelled **Protected**. Editable descendants such as Print and Size now remain
  visibly nested beneath their real Patterns or Reusable Modifiers parent
  instead of being flattened into the editable section.
- Rebuilt the focused **Edit Category** workflow around Basics, Reusable values,
  Base meaning, Content sensitivity, and Appearance. The visible structural
  relationship is now **Parent category**; dependent Base Tag, rating, and own-
  color controls appear only when applicable; protected roles use read-only
  status instead of greyed inputs; and effective results stay beside the policy
  they explain. The existing previewed member Broader Tag reset now lives under
  **Advanced maintenance**, and the complete form uses a supported-1080p
  vertical scroll boundary without changing automatic-save or recovery rules.

- Fixed `BUG-110` so **Manage Relationships** no longer rebuilds complete
  stable-Tag selectors on every search keystroke. Free-text filtering is
  debounced, unchanged relationship authority stays cached, stable selections
  do not reload their editor, and repeated endpoint controls share native
  searchable models while preserving optional and compatibility endpoints.

- Fixed `BUG-109` so typing in Tag Details **Notes** no longer runs a full
  verified System Knowledge save after every half-second pause. Notes remain
  pending while the editor has focus and save automatically when editing
  finishes, the selected Tag changes, or Tag Details/Knowledge closes; existing
  short-field debounce behavior is unchanged.

- Fixed `BUG-107` in Category Details. Removing a selected Base SDXL Tag now
  clears its stable-ID reference, automatically returns a child category to
  parent inheritance or a top-level category to no-base behavior, and saves
  through the existing recoverable Category Workspace transaction. A new
  **Reset Member Broader Tags…** preview can deliberately return direct members,
  or explicitly included descendant members, to dynamic category inheritance.
  It discloses exact reset, ambiguous, cyclic, unavailable, and no-op rows,
  preserves held and out-of-scope overrides, and writes canonical relationships
  plus old-reader projections atomically without changing Image Knowledge, TXT,
  Metadata, raw evidence, Automation rules, or image files.
- Fixed `BUG-108` by separating routine public-source verification from the
  private maintainer completeness audit. `build_public_source()` now requires
  an explicit completeness callback, and routine tests supply only a synthetic
  authority covering clean, changed, and interrupted checks. Pytest refuses to
  open the repository's live private System Knowledge through either the
  public-source builder or the private portable-package preflight. The real
  public-source CLI and maintainer preflight retain the fail-closed completeness
  gate outside pytest, before any export directory is created.
- Added `KM-04` secondary image contexts to the universal image editor. Selected
  confirmed facts can move, with Undo, between **Main Scene**, **Seen Through**,
  **Reflected In**, **Shown On Screen**, and **Depicted In Picture** without
  being copied or changing TXT/Metadata during the edit. Image Knowledge schema
  v6 stores stable contexts and optional owning Tag/object references; search
  still finds every fact, while conflicts and related-Tag additions stay inside
  the exact context. Disposable cache schema v6 retains those stable scopes so
  a 20,000-image conflict query does not reopen sidecars. Explicit training
  projection format v5 includes audited contextual output, and historical
  formats v1-v4 remain unchanged. Existing sidecars use the checkpointed,
  backup/read-back-verified one-time migration.
- Added a bounded `KM-04` relationship-migration queue. The full migration
  report now uses the same canonical representative matching as the universal
  workspace, so an inline compatibility record already covered by a broader
  typed relationship is not reported as a new addition. The report separately
  states how many additions have an implemented workspace review path and can
  open the exact **Needs migration** view; report-only authorities remain
  disclosed without pretending they can be applied. **Manage Relationships**
  can also filter canonical, active compatibility, and migration-required
  records directly. A reviewed inline constraint leaves that queue only after
  its explicit scope and recoverable canonical-plus-projection transaction
  succeeds. No bulk semantic decision is inferred. The two canonical-rename
  handoff tests now accept and assert the intentional old-name review before
  checking the matching-image update offer.
- Reopened and corrected the bounded `BUG-068` Tag Details recovery regression.
  A duplicate canonical name encountered during automatic save now stays in the
  fixed validation status instead of opening a nested identity-review dialog,
  so **Close** can offer the existing discard choice, reload the exact last
  verified stable Tag across every editor tab, clear pending state, and close
  without changing either identity. Explicit create/save still retains the
  richer stable-identity collision review. The refreshed live recovery pass
  completed on 2026-08-08.
- Extended `KM-04` canonical authority to Character Source, Associated
  Character, Version Of, Other Appearance, and Species / Trait relationships.
  `CharacterDatabase` now builds one layered cross-entity index and every
  ordinary runtime consumer resolves through it; canonical presence suppresses
  stale `series_id`, `character_ids`, and `base_character_id` fallback even
  when disabled or unreviewed, while conflicting single-target authority fails
  closed. The focused character/outfit editor saves changed source,
  association, and version records with their old-reader projections in one
  stale-guarded, backed-up, read-back-verified transaction, preserves unresolved
  canonical decisions during unrelated autosaves, and exposes Version Of as a
  reviewed Character Identity Tag relationship. The universal workspace is a
  read-only handoff for projected Character relationships while Other
  Appearance and Species / Trait remain canonical-only reviewed relationships.
  Those canonical relationships can offer owner-scoped related-Tag suggestions
  but never confirm an image fact; observed character tendencies are not
  promoted to Species / Trait authority. The retired folder-question writer no
  longer creates unlinked typed characters or sources.
- Extended `KM-04` canonical authority to representative Character Source,
  character, and outfit Tags. One cached layered `entity_tag` resolver now
  drives Character Tag review, Tag Details and focused record editing,
  character-aware Image Knowledge and related suggestions, Category/ordering
  tools, and duplicate-Tag lifecycle decisions. Canonical presence suppresses
  stale `knowledge_tag` fallback even when disabled or unreviewed, and multiple
  active targets fail closed. **Review Character Tag Links** and linked typed-
  record creation save `relationships.json` plus the old-reader
  `knowledge_tag` projection through one stale-guarded, backed-up, semantic
  read-back-verified transaction with exact rollback and interrupted-startup
  recovery. The cached index remains linear across 20,000 records. Typed
  collection contents, source/association/version/trait links, historical
  payloads, and Image Knowledge remain unchanged by this authority migration.
- Closed the `KM-04` Knowledge Pack content/rule review row. Setup now reviews
  every distinct portable content-rating identity and exact Knowledge-rule
  consequence before export. Reviewed Tag/Category sensitivity may author the
  lowest safe General, Sensitive, Questionable, or Explicit boundary; unknown
  content remains Explicit, and direct exports without the accepted plan stay
  conservative. Import independently recomputes the boundary and holds an
  understatement. Rule preview names sources, target, scope, enabled state,
  review requirement, and Add/Override/Disable action. Export plans are
  invalidated by any intervening System Knowledge change; no preview writes
  System Knowledge, Image Knowledge, images, Metadata, or projections.
- Retired active `TagRecord.parent_id` / `TagRecord.implies` reads from the
  remaining `KM-04` Broader Tag and Also Means consumers. One cached semantic
  authority now drives effective Base Tag resolution and cycle validation,
  Allowed Details inheritance, Tag Encyclopedia search and missing-relationship
  health, duplicate-merge decisions and previews, and explicit Tag-removal
  impact counts. Canonical values absent from the inline projection remain
  active, while disabled canonical history suppresses stale inline values and
  multiple active Broader Tags fail closed without inheriting a Category base.
  Bulk lookup and removal preview remain linear across 20,000 Tags. The inline
  fields remain atomic old-reader projections plus explicit archive, pack,
  migration, and historical-output data; this reader migration rewrites no
  Image Knowledge, TXT, Metadata, raw evidence, image, or source file.
- Retired active `TagRecord.aliases` reads from `KM-04` Other Names consumers.
  One cached effective-name index now supplies canonical labels and ownership to
  Tag/Category search, bounded pickers and palettes, galleries, caption-order
  impact lookup, Review Center, Automation rule choices, the universal image
  editor, matching-image correction, content-sensitivity invalidation,
  duplicate merge, relationship resolution, and Character Knowledge bridges.
  A canonical alias absent from the inline projection remains searchable, while
  disabled or ambiguous canonical history suppresses stale inline ownership.
  The index is rebuilt with normal Tag lookup and remains linear across 20,000
  Tags. `TagRecord.aliases` is retained only as an atomic old-reader projection
  and as explicit historical/archive, pack, and report-only migration payload;
  no Image Knowledge, TXT, Metadata, raw evidence, image, or source file is
  rewritten by this reader migration.
- Extended `KM-04` canonical authority to **Other Names**. Tag Details now
  resolves layered `identity_alias` records, previews cached confirmed/TXT/
  Metadata/AI uses before an identity change, and saves canonical ownership
  plus the legacy `TagRecord.aliases` projection in one stale-guarded,
  backed-up, read-back-verified transaction with exact rollback and startup
  recovery. An existing owner opens a stable-record comparison with explicit
  inspect, recoverable duplicate merge, or atomic **Move Other Name** choices;
  ambiguous ownership never resolves by file order. Review Center (single and
  shared decisions), startup vocabulary intake, and duplicate identity merge
  use the same canonical staging boundary. Application-wide Tag lookup and
  confirmed Image Knowledge resolution honor canonical disabled/moved records,
  while untouched shipped aliases remain disclosed compatibility data. The
  universal relationship workspace is read-only for Other Names and hands the
  exact Tag back to Tag Details, so it cannot become a second writer. These
  System Knowledge decisions do not rewrite Image Knowledge, TXT, Metadata, or
  image files; downstream matching-image cleanup remains under `BUG-029` /
  `AUT-06`.
- Extended `KM-04` canonical authority to the ordinary **Broader Tag** and
  **Also Means** workflow. Tag Details now resolves layered typed records first
  and saves `relationships.json` plus the legacy `parent_id` / `implies`
  old-reader projection in one stale-guarded, backed-up, read-back-verified
  transaction with exact rollback and startup recovery. A disabled canonical
  source suppresses stale inline values instead of reviving them. Review Center
  parent suggestions use the same staged relationship authority, and related-
  Tag traversal reads that authority with the shared visible terminology.
  **Manage Relationships** discloses canonical and inline semantic records as a
  read-only view with an exact Tag Details handoff, preventing it from becoming
  a second projection writer. Existing merge/removal transactions remain the
  bounded lifecycle writers, and historical profile projections are unchanged.
- Extended `KM-04` layered-default and Knowledge Pack authority to every
  non-relationship System Knowledge record. Default sync now tracks local
  override fields independently for Tags, Categories, reusable patterns,
  Character Sources, characters, outfits, and knowledge rules, so later
  shipped revisions continue to update untouched fields without replacing a
  person's reviewed values. **Knowledge Actions > Review Default Overrides…**
  provides a bounded field comparison and can restore selected fields or
  complete records to the current shipped revision through one stale-guarded,
  backed-up, read-back-verified transaction with rollback and startup recovery;
  removed Tags remain owned by the complete Removed Vocabulary workflow.
  Schema-v8 Knowledge Packs now give every non-relationship addition, reviewed
  default override, and disabled-default decision an exact Add/Override/Disable/
  Already present/Hold preview, per-record base fingerprint, dependency-ordered
  cross-install identity remap, unknown-field retention, and the existing
  all-store recovery boundary. Local conflicts, ambiguous or missing
  dependencies, changed defaults, duplicate actions, and malformed lifecycle
  ownership hold the complete pack. Version-4 through version-7 packs remain
  readable, and 20,000 non-relationship decisions remain bounded behind the
  shared 200-row preview.
- Extended `KM-04` Knowledge Pack portability from the three modifier kinds to
  every canonical relationship kind. Schema-v7 packs now carry Other Names,
  Broader Tag, Also Means, Usually Related, Modifier Role/Value, Allowed
  Details, Category Base, Contrary Values, Entity Tag, Character Source,
  Associated Characters, Other Appearances, Version Of, and Species / Traits
  additions, reviewed default overrides, and disabled-default decisions.
  Import remaps Tag, Category/modifier-dimension, Character Source, character,
  and outfit endpoints in dependency order through exact stable or reviewed
  semantic identity; alias ownership collisions, ambiguous dependencies,
  duplicate typed endpoints, differing reviewed content, malformed shapes,
  missing dependencies, and default drift hold the whole pack. Exact local
  semantic matches deduplicate without replacing the local stable ID. The
  20,000-relationship bound, 200-row canonical preview, stale guard, one
  multi-file backup/read-back/rollback boundary, and interrupted-startup
  recovery remain shared with removed vocabulary. Version-4 through version-6
  packs remain readable.
- Fixed `BUG-106` so remembered-library scans no longer repeat and hard-clip
  the same live phase, record count, and heartbeat across three bottom-bar
  regions. The shared activity label now presents one deliberately elided task
  and phase summary; the progress bar owns compact numeric progress and elapsed
  time; and ongoing scan updates leave the transient notification area free for
  separate short notices. Complete phase, progress, heartbeat, and concurrent-
  owner context remain in tooltips and accessible descriptions, while library
  scope and correctly targeted safe cancellation retain their existing roles.
- Fixed `BUG-105` so remembered-library startup no longer replaces exact
  phases with an unexplained **Working…** or appears frozen during a slow
  library/Metadata step. Known Image Knowledge scope is published before each
  bounded batch, and the shared activity strip adds a changing elapsed-time or
  last-progress heartbeat without advancing completed work. **Cancel Safely**
  and close now name the active filesystem, Metadata-batch, or image-checkpoint
  boundary. Persistent and one-shot ExifTool reads both have whole-batch
  timeouts, and cancellation after a persistent wait skips recovery. Ordinary
  unchanged startup still performs zero ExifTool reads; only first-time Image
  Knowledge creation or deliberate **Refresh Metadata** schedules extraction.
- Fixed `BUG-104` so overlapping remembered-library validation and bounded
  content-rating checks no longer leave a completed rating task masking the
  active startup scan. The global activity strip now retains every live owner,
  reports the truthful task count, restores the remaining owner's latest label
  and progress immediately after either operation ends, and routes **Cancel
  Safely** to the operation currently displayed. Completion and failure no
  longer hide another operation's status; the presentation change writes no
  content rating, Image Knowledge, raw evidence, or library data.
- Extended the `KM-04` removed-vocabulary lifecycle through portable Knowledge
  Packs. Schema-v6 packs carry fingerprinted complete removal batches, exact
  recovery kinds, and removal-owned related Tag, Category Base Tag, and
  canonical-relationship transitions. Preview gives each batch an exact
  Add/Already present/Hold decision and blocks the whole pack on archive-ID or
  live identity collisions, changed lifecycle fields, missing dependencies,
  malformed state, or invalid combined relationships. Accepted archives are
  rebuilt around destination-local unrelated fields; shipped Tags restore from
  that installation's current verified default. Removal-owned relationships
  are excluded from the ordinary modifier patch, and Tags, Categories, and
  relationships still commit or roll back together. Explicitly labelled legacy
  ID-only decisions remain portable without pretending missing recovery data
  exists. Version-4 and version-5 packs remain importable, and 20,000 removal
  batches validate and page within the 10-second bound.
- Added the local `KM-04` removed-vocabulary lifecycle. Tag-store schema 7 now
  archives the complete removed Tag batch, aliases, Category and related-Tag
  state, canonical user-relationship state, reason, provenance, timestamps,
  forward-compatible fields, and exact post-removal fingerprints. **Review
  Removed Vocabulary…** provides stable-ID/alias/category/reason search,
  bounded paging, recovery-source details, and one previewed restore for the
  complete original batch. Shipped records restore from the current verified
  default; locally changed records restore their archived payload. Drift,
  identity collisions, missing dependencies, invalid relationship graphs, or
  stale defaults block without partial writes, while Tags, Categories, and
  user relationships share backup, semantic read-back, rollback, and startup
  recovery. Exact Tag entry, Category membership, pending Image Knowledge
  identity repair, and Automation reconciliation now hand removed identities
  to that same recovery authority. Restoration changes no Image Knowledge,
  TXT, Metadata, images, or raw evidence. The schema-v6 transfer above now
  carries these archives; remaining relationship/record-type lifecycle gates
  stay open under `KM-04`.
- Extended the `KM-04` / `BUG-048` modifier authority through shared defaults
  and Knowledge Packs. Schema-v5 packs now carry canonical `modifier_role`,
  `modifier_value`, and `allowed_dimension` additions, reviewed default
  overrides, and disabled-default decisions with typed endpoints, provenance,
  unknown-field retention, per-record base fingerprints, and a conservative
  content-rating declaration; version-4 packs remain importable. Setup replaces
  the summary-only confirmation with a bounded 200-row exact relationship
  preview. Local user conflicts, changed or missing defaults, missing or
  ambiguous dependencies, duplicate identity remaps, and invalid combined
  graphs become holds that block the entire pack. Exact cross-install Tag
  identities remap endpoints and deterministic relationship IDs without fuzzy
  inference. Pack and local/default fingerprints reject stale apply, while all
  changed stores stage first and share one verified backup, rollback, and
  interrupted-startup recovery transaction. Direct default reads, reviewed
  promotion, user overrides, and clear-to-current-default restoration are
  covered for all three relationship kinds. Other relationship/record types,
  lower content-boundary authoring, exact non-relationship rule consequences,
  compatibility retirement, and the final release-scale gate remain open.
- Added a report-first evidence decision to the `KM-04` / `BUG-048` reverse
  **Allowed Details** audit. Each compatible Base Tag now states whether the
  exact displayed family has reviewed canonical or foundation authority, or
  remains an inline, migrated, unreviewed, or family-scope finding. **Retain as
  Reviewed** records one deliberate exact-family decision; **Remove Selected**
  removes that family. A visible selected-policy panel names the stable Base Tag
  ID, Category, current families, source, provenance, exact evidence reason, and
  staged outcome. **Review and Save** then shows every affected stable ID and
  its current/resulting family set in a bounded exact preview before the
  existing one-transaction save and exact batch undo. Reverse reviews persist
  the reviewed family ID, so other families merely preserved on the same Base
  Tag remain findings instead of being silently promoted as reviewed. A Base
  Tag that becomes unavailable during review blocks the whole preview/save
  rather than being omitted from a partial batch. The audit never infers
  compatibility from category, anatomy, count, action, identity, rating,
  lexical, or semantic resemblance and changes no Image Knowledge, captions,
  TXT, Metadata, or files.
- Migrated Tag Details' reusable **Allowed Details** policy to layered canonical
  `allowed_dimension` relationships under `KM-04` / `BUG-048`. Explicit family
  sets, explicit no-details decisions, reviewed defaults, foundation fallback,
  and Base Tag inheritance now resolve through one service; deterministic
  relationship IDs retain source, per-family order, prior decisions, disabled
  default overrides, unknown future families, and exact policy fingerprints.
  Direct Tag Details edits and the modifier-value reverse compatibility batch
  update that authority plus the old-reader `allowed_modifier_groups`
  projection under one stale-guarded two-file transaction with semantic
  read-back, exact rollback, startup recovery, and stale-checked batch undo.
  The reverse inventory remains on-demand and 200-row bounded, excludes
  inherited/composed duplicates, and labels canonical, inline compatibility,
  foundation, migration, and missing-provenance sources. **Manage
  Relationships** discloses canonical and projected Allowed Details read-only
  with a direct Tag Details handoff, preventing another writer. This bounded
  slice changes no Image Knowledge, captions, Metadata, or images; semantic
  review of demonstrably overbroad real policies plus lifecycle, default-sync,
  promotion, pack/import, and projection-retirement gates remain open.
- Migrated Tag Details' reviewed modifier composition writer to canonical
  `modifier_value` relationships under `KM-04` / `BUG-048`. Each Tag/family
  slot reuses one stable relationship ID and records its reviewed value or an
  explicit **Not set** outcome, so accepting, rejecting, choosing, or clearing
  a named slot no longer makes inline `attributes` the authority. Effective
  composition resolves default-plus-user relationship layers first, suppresses
  represented inline values, and preserves unresolved exceptional, unknown,
  or out-of-policy values without guessing their family. The canonical record
  and old-reader `attributes` projection save under one stale-guarded two-file
  transaction with unknown-field/history retention, semantic read-back, exact
  rollback, and startup recovery. A damaged relationship store leaves values
  visible but blocks modifier edits instead of reviving the inline writer.
  **Manage Relationships** now lists modifier compatibility records but keeps
  both canonical and legacy composition read-only there with a direct Tag
  Details handoff, preventing a second unsynchronized writer. This bounded
  migration does not change Image Knowledge, captions, Metadata, images, Base
  Tag authority, or reusable-policy authority; pack/default restoration and
  the remaining relationship lifecycle/retirement gates stay open.
- Replaced Tag Details' flat additive modifier-value picker with named,
  priority-ordered composition slots under `KM-03` / `BUG-048`. Every allowed
  family now shows **Not set** or one reviewed stable value, reports conflicting
  legacy values for explicit resolution, preserves unknown future values, and
  updates a separate exact-composition preview immediately. Exact canonical or
  declared-alias decomposition can propose values such as `Color: blue` for
  `blue fire` with Base Tag `fire`, but suggestions remain visibly unapplied
  until accepted and ambiguous or contradictory parses stay review findings.
  Accept, reject, manual choice, and clear decisions autosave with per-family
  provenance; a rejection is scoped to the current normalized tag name and
  Base Tag so changed evidence is reviewed again. The subsequent `KM-04`
  checkpoint moves reviewed slot authority into canonical typed composition;
  this original UI slice changes no Image Knowledge, captions, Metadata, or
  files.
- Corrected a `BUG-094` public-source recurrence exposed by the combined
  modifier gate. The reviewed allowlist now includes the already-tracked
  `modifier_role_decisions` runtime module introduced by the preceding KM-04
  slice, so an isolated privacy-clean export can import `core` and the Qt
  application without private-tree assistance.
- Extended the report-first `KM-04` / `BUG-048` legacy modifier inventory with
  the reviewed decision transaction in **Manage Relationships → Review
  Migration**. A selected fingerprinted candidate can now **Retain Modifier
  Role**, **Change Family**, or **Keep Ordinary** after a separate consequence
  preview. Applying writes one deterministic per-Tag `modifier_role`
  relationship to a reusable-family Category or the explicit Ordinary state;
  it does not move the Tag, change its Category, or edit Image Knowledge,
  captions, Metadata, or files. Source and destination fingerprints reject
  stale work, and the canonical relationship save preserves unknown fields,
  records prior decisions in audit history, creates a recovery copy, verifies
  semantic read-back, and restores the prior file and live store on failure.
  Tag Details resolves an explicit reviewed decision before Category
  inheritance and fails lexical candidates closed as ordinary when relationship
  authority is damaged. Canonical typed-composition writer migration,
  restore/default-sync/import, and the full migration gates remain open.
- Retired the `KM-04` / `BUG-048` legacy literal-name fallback from stable Tag
  modifier classification. Tag Details now treats an ordinary Tag such as
  `dirty` as ordinary unless its stable category supplies a reviewed reusable-
  modifier-family role; canonical names and aliases that happen to match
  `modifiers.json` cannot replace that authority or hide the reusable-policy
  editor. Category-backed values such as `striped` retain their role. The
  shipped literal registry remains available only for attributed parsing,
  migration candidates, and exceptional non-Tag values while canonical typed-
  composition migration and the complete authority audit remain open.
- Migrated the final three untyped `KM-04` conflict-rule families to canonical
  relationship authority without changing their diagnostic rule IDs, labels,
  severity, or accepted per-image exceptions. `solo` versus `multiple
  characters` is image-scoped, animal-ear species remain same-character scoped,
  and content ratings remain image-scoped. The already-recognized `multiple
  characters` term now has a shipped stable subject-count identity. All 14
  shipped conflict rules resolve canonical endpoints and current names; their
  flat `tags` arrays remain compatibility descriptions only, and damaged or
  disabled typed authority fails closed instead of reviving them.
- Retired the remaining direct `TagRecord.conflicts` decisions from related-Tag
  suggestions and Image Knowledge tag batches under `KM-04` / `BUG-048`. One
  effective constraint resolver now evaluates canonical owner scope, suppresses
  represented inline projections even when typed authority is disabled, and
  exposes unrepresented one-sided legacy pairs only through a symmetric
  compatibility adapter. Canonical relationship IDs now explain batch holds;
  existing diagnostic-rule exceptions remain authoritative, and a damaged
  canonical store cannot silently reactivate stale inline behavior. The inline
  field remains only for old-reader projection, migration display/search, and
  recoverable lifecycle transactions pending its final retirement gate.
- Migrated the canonical subject-count families into the active `KM-04`
  conflict-rule consumer without changing their stable diagnostic rule IDs or
  per-image accepted-exception history. Image-wide conflict evaluation, Dataset
  batch review, Rules & Automation diagnostics, AI confirmation, and shared
  Automation consumers now resolve those rule shims through the effective
  typed relationship layer. Relationship edits invalidate cached evaluators,
  refresh loaded pages, and fail closed when a typed record is disabled,
  unavailable, or damaged instead of reviving its stale flat tag list. Untyped
  conflict families and direct inline-pair consumers remain open under
  `KM-04` / `BUG-048`.
- Retired the remaining `KM-04` Knowledge-curator and Automation safe-fix
  conflict writer. Reviewed exact female and male subject-count families plus
  `solo` versus supported multiple-subject values now ship as canonical,
  symmetric, image-scoped relationships. The typed evaluator consumes those
  defaults without a maintenance write, existing inline links remain visible
  as compatibility projections in the universal workspace, and deterministic
  curation continues to record subject semantics without appending new
  directional `TagRecord.conflicts` data. Direct legacy consumers and
  conflict-rule family migration remain open under `KM-04` / `BUG-048`.
- Extended the open `KM-04` canonical relationship lifecycle through explicit
  Tag removal. The existing removal preview now names every affected canonical
  relationship ID and the records that will become disabled history before any
  image or System Knowledge write. Effective default/user records lose only a
  removable target endpoint when a valid relationship remains; collapsed
  records and directed relationships whose source is removed retain their
  stable ID, prior endpoints, unknown fields, and audit history as disabled
  `removed_tag` tombstones. Exact semantic duplicates retire explicitly, while
  overlapping records with different reviewed details or conditions block for
  relationship review. Canonical constraint compatibility projections are
  rebuilt reciprocally. Tags, Categories, Patterns, and user relationships now
  share the Category Workspace stale guard, exact-byte backup/rollback,
  semantic read-back, persisted Undo, and startup recovery boundary. Character
  Knowledge stable-ID/exclusion links and reviewed name associations block
  removal until handled by their own authority; Image Knowledge and immutable
  defaults remain unchanged.
- Advanced the open `KM-04` relationship-lifecycle migration through duplicate
  Tag identity merges. The reviewed preview now names every canonical
  relationship in scope and discloses records that will be retired. One
  stale-guarded transaction remaps effective default/user Tag endpoints to the
  survivor, materializes shipped changes as user overrides, preserves unknown
  fields and audit history, deduplicates valid multi-member relationships, and
  keeps symmetric constraint compatibility projections reciprocal. A relation
  that would collapse to self or exactly duplicate another canonical record is
  retained as an explicit disabled merge tombstone instead of becoming a live
  invalid link; overlap with different reviewed details or conditions blocks
  for relationship review. Tags, typed relationships, Categories, and Character
  Knowledge now
  share the merge backup, semantic read-back, exact rollback, and startup
  recovery boundary; Image Knowledge and external projections remain unchanged.
- Began the remaining `KM-04` constraint-authority migration at the reproduced
  `BUG-048` `dull` / `iridescent` boundary. Tag Details now shows **Contrary
  values** as one reciprocal read-only effective relationship and opens the
  selected Tag in **Manage Relationships** instead of writing another
  directional inline conflict. The canonical workspace discloses inline and
  conflict-rule compatibility records, requires a reviewed context to migrate
  an inline pair, and saves typed authority plus its symmetric legacy projection
  in one stale-guarded, backed-up, read-back-verified transaction. Failure rolls
  both files back, startup restores interrupted pending work, disabling removes
  the projection from both members, and reset restores the exact prior
  directional payload. Remaining legacy relationship writers and consumers stay
  open under `KM-04` / `BUG-048`.
- Closed the release-distribution gap tracked by `BUG-008`. Private development
  edits to Tags, Categories, category lifecycle, merge rules, patterns, typed
  relationships, character/source/outfit collections, automation defaults, and
  Tag appearance now participate in one reviewed, backed-up bulk promotion.
  Deliberate edits to existing shipped semantics remain selected by default;
  ambiguous discoveries require an exact hash-only exclusion. Public-source
  export and private portable packaging now refuse to proceed while any saved
  development System Knowledge differs from the reviewed shipped baseline.
  Shipped Tag removals/redirects and appearance defaults synchronize into new or
  untouched profiles while preserving explicit user restorations and color
  changes. Public-default validation covers those lifecycle records plus typed
  relationships and appearance stable-ID references. Category-role
  reconciliation removed 29 legacy records whose collection type contradicted
  their protected category and materialized 25 category-designated named
  outfits. The final effective audit reports 461 Character Sources, 2,628
  Character Identities, 127 Character Outfits, all 3,216 role bridges ready or
  linked, and no remaining development/default difference. A follow-up
  effective-layer audit fixed a second distribution failure: 87 reviewed Tag
  semantics could be present in `promoted_tags.json` yet lose to an earlier
  community record with the same canonical name. Exact canonical duplicates now
  retain the earlier stable ID while the later reviewed record supplies the
  effective semantics and stable references are canonicalized. Fresh-profile
  verification loads 11,680 Tags with no alias collisions or structural
  category findings. Alias ownership is now unique across normalized canonical
  names and aliases; ambiguous alias-only overlap blocks promotion, public
  export, and packaging instead of silently choosing a Tag. The reviewed repair
  separates `1980s` / `1990s` decade Tags from their style Tags, assigns `anthro`
  only to `anthropomorphic`, retains `furry` as a distinct Tag that implies it,
  and repairs the One-piece category's canonical base reference. The effective
  role audit also corrected four Tag-category mistakes against already reviewed
  typed collections: Artoria Lancer remains a Character Identity, while Le
  Malin's Listless Lapin, Mash's Dangerous Beast, and St. Louis's Luxurious
  Wheels remain Character Outfits. All 3,216 collection bridges are again ready
  or explicitly linked.
- Fixed the `BUG-032` per-image-ignore bypass in contextual examples. The
  shared typed-evidence boundary now excludes rejected and confirmed-absent Tag
  identities from confirmed, TXT, Metadata, and AI-derived positive evidence,
  resolving reviewed aliases to the same negative decision while preserving
  exact raw observations. The disposable Dataset search index advances to
  version 5 so older rows are rematerialized rather than retaining false
  matches. A verified universal-editor save publishes its corrected cache row
  and reruns only the open Tag Encyclopedia evidence context, allowing a newly
  ignored image to leave tag/category examples without navigation or a
  whole-library scan.
- Extended the `BUG-060` category filter in **Add Known SDXL Tags** to list
  every descendant beneath the selected main category, using readable relative
  paths such as **Body → Skin**. Deep categories promoted from the development
  taxonomy can now be selected directly without broadening the visible scope.
- Advanced the remaining `BUG-022` startup/default-vocabulary phase. Startup
  intake now uses one no-write character resolver shared with the established
  tag-rooted bridge: an exact typed character name/alias or a short name unique
  inside one exact Character Source can propose the canonical Character Identity
  Tag and category without saving the decision. Composite names keep their exact
  spelling and remain Uncategorized relationship review instead of preselecting
  Character Outfit or being aliased to the base identity; ambiguous names,
  source conflicts, missing links, and parenthetical non-character tags receive
  no automatic target. Every row
  still begins at **Decide Later**, while a compatible target is disclosed as
  **Suggested: ...** for explicit **Use Existing Tag** review. Shipped defaults
  add the reviewed `BNA`, `Michiru`, and `michiru (bna)` mappings. A new
  report-first audit verifies all 3,216 role bridges. Its reviewed 26-row
  manifest preserves every exact Tag and broader relationship while classifying
  8 outfit collections; 8 ascensions, 8 class variants, and 2 forms remain
  Character Identity variations. Shipped totals are 461 sources, 2,653
  identities, and 102 outfits at that review stage; final category-role
  reconciliation in this candidate yields 461 sources, 2,628 identities, and
  127 outfits without changing the 3,216 total role bridges. Characters and
  outfits now have one explicit
  collection contract: component Tags are separate from an optional named
  representative, and characters edit potential outfits through the inverse
  typed relation. Protected role categories automatically type member and
  compatible descendant Tags; the protected **Alternate** child remains
  ordinary descriptive vocabulary. Outfit component Tags no longer act as
  representative aliases; shipped self-representative components are removed,
  new linked collections reject that duplicate, and an existing local duplicate
  remains untouched until reviewed. The future evidence-ranked collection suggestion
  workflow is recorded under `KM-03`. The earlier 1,286-test startup candidate
  passed;
  a targeted 1200×700 dark/color-blind capture shows the suggested, composite,
  ambiguous, and ordinary parenthetical states without clipping. The completed
  collection/default candidate and distribution reconciliation pass all 1,303
  automated tests; three bounded
  900×680 dark/color-blind Character Knowledge captures cover potential outfits,
  a class variation, and an outfit collection with no observed clipping.
- Advanced the tag-rooted `BUG-022` character-authority phase. The universal
  image editor now groups confirmed Character Identity, Character Source, and
  Character Outfit Tags for zero, one, or many identities, shows reviewed
  reusable links and unresolved Character findings, and reports **Ownership not
  specified** instead of guessing in multi-identity images. Reviewed stable Tags
  supported by an identity or retained legacy context can be staged through the
  shared undo/cancel/save transaction. The obsolete singleton Type / Known
  character / Known outfit form and its save-time assignment mutation are
  removed. Existing `CharacterAnnotation` records, stable owner IDs, roles,
  outfits, owner-scoped facts, and unknown future fields remain exact on
  unrelated ordinary saves and are removed only by the explicit confirmed-data
  clear action. All 1,280 automated tests and 48 native migration checks pass;
  targeted multiple-identity, shared-source, and retained-context 1180×760
  captures report no layout issues in light and dark/color-blind themes. The
  public-source manifest includes both this new runtime service and the earlier
  evidence-freshness dependency, so the isolated public tree imports cleanly.
- Resolved `BUG-013`. Ingest Quick
  Review and the universal editor now share one exact current-source test for
  cached TXT and Metadata Tag and Description findings. A successful source
  read drops values no longer present and narrows mixed provenance to the
  sources that still contain the value; an unreadable source keeps its cached
  evidence reviewable. Exact per-image decisions and global incoming-evidence
  rejections are suppressed consistently, while valid broad and specific Image
  Knowledge such as `shirt` and `white shirt` remain separate facts. Generator
  Prompt, Parameters, Workflow, and related provenance fields remain raw and
  never become typed findings. All 257 affected/neighboring tests pass, and
  bounded dark-theme Ingest and universal-editor captures fit the supported
  1080p layouts without clipping or horizontal scrolling. Raw evidence and
  external TXT/Metadata remain unchanged; deliberate source correction remains
  future `AUT-06` work. Final live review approved the corrected parity and
  broad/specific behavior.
- Completed the remaining `UX-01` / `BUG-033` shared-selector migration.
  Startup vocabulary categories and existing Tags, Automation matching/result
  Tags, universal-editor characters/outfits, Review Center style sources, and
  character-reference filters now use one bounded 12-row contains-search
  control. Display names, full paths, aliases, Character Sources, and outfit
  Tags are searchable while the canonical stable identity remains selected;
  unmatched text is rejected. Automation alone retains validated reusable
  templates such as `{color} striped`, which remain rule definitions rather
  than Image Knowledge. Short fixed enumerations remain compact dropdowns.
  All 185 affected/neighboring and source-encoding tests pass; bounded light,
  dark/color-blind, Automation, Character Reference, and universal-editor
  captures fit without clipping. Final live review approved the selector
  workflows.
- Resolved the remaining `UX-01` / `BUG-039` AI Configuration Overview
  defect. The Overview now explains saved behavior and capability readiness;
  selecting any starting point is a no-write preview with grouped exact
  before/after values and named unavailable models. **Apply Starting Point**
  stages the complete proposal, while the coordinated **Save AI Configuration**
  action remains the sole persistence boundary. Discard, leave warnings, write
  failure recovery, and direct Tags, Descriptions, and Components handoffs keep
  pending work intact. All 109 Setup/source-encoding tests and 13 neighboring
  Setup responsiveness/operation tests pass, and bounded
  light, dark/color-blind, and high-contrast 1080p captures report no layout
  issues. Final live review approved the workflow.
- Resolved `BUG-067`, the universal-editor stale-save dead end. When
  Image Knowledge changes after an editor opens, CollectiGen now preserves the
  staged edits, combines non-overlapping current changes automatically, and
  presents every overlap with exact **Keep Current** and **Use My Change**
  choices. A confirmed apply-all shortcut affects only displayed conflicts.
  Recovery verifies and backs up the newest sidecar, checks it again before an
  atomic replacement, reads back the semantic result, and restores the exact
  prior bytes after failure or interruption. **Keep Editing** and deliberate
  reload/discard remain available; a separately changed Training TXT is
  reported but never rewritten, and Metadata and image bytes remain untouched.
  The final focused recovery/editor gate passes all 36 tests, the complete
  suite's sole public-export manifest failure was corrected and rerun green,
  and the bounded native 1080p conflict dialog fits without clipping. Final
  live review approved the recovery workflow.
- Closed the remaining `BUG-066` evidence gap against the already-shipped
  multi-model Image Knowledge implementation. Exact regressions now prove a
  shared below-threshold Tag survives sidecar reload under every contributing
  model, appears once in the universal editor with both model sources and both
  evidence IDs, and retains each model's unique findings independently. The
  existing v0.31.0 evidence boundary and shared Run AI workflow required no
  production change; all 191 focused authority, decision, preparation, and
  editor tests pass.
- Resolved test-harness `BUG-102`. The startup vocabulary callback test now
  owns and retains its required offscreen Qt application, continues to prove
  the Dashboard notice updates without opening a dialog, and verifies the
  temporary notification phase returns to ordinary. Production startup code is
  unchanged; all 17 onboarding tests and the 30-test neighboring onboarding/
  editor gate pass.
- Resolved `BUG-103`, the accumulated-suite Category Workspace scale failure.
  Refreshing the 200 visible direct-membership chips no longer clears an inner
  stylesheet that the shared chip never sets before applying the authoritative
  parent appearance stylesheet. Category color changes therefore avoid 200
  redundant Qt stylesheet reparses while preserving the exact visible and
  accessible appearance. Both established 10,050- and 20,000-Tag staging gates
  remain below 0.200 seconds, and all 1,239 automated tests pass together.
- Resolved the reopened `BUG-092` accumulated-suite editor performance failure.
  Confirmed Tag identity resolution now reuses its canonical-and-alias name
  index while a cheap content signature keeps direct display and alias edits
  current. Large-editor add, remove, and undo actions retain the strict
  0.200-second boundary without rebuilding the same 11,050-Tag index four times
  per action. The 403-test accumulated reproducer and 1,237-test remaining
  monolithic suite pass; two separately logged Category Workspace timing cases
  are excluded under `BUG-103`.
- Resolved the reopened `BUG-072` protected-preview save/reopen defect.
  A successful image edit now publishes the exact saved image's current
  protective rating immediately, while a per-image revision guard rejects
  background work started before that save. Add, remove, and change rating
  edits resolve in the current editor and after reopen; a no-op edit preserves
  the fresh cached result. Dataset, Ingest, Problems, Automation, Knowledge
  examples, and other shared previews continue to use the same display-only
  policy without changing Image Knowledge, raw evidence, exports, or safety
  settings. The final live review passed the saved-rating reopen workflow.
- Resolved `BUG-035`, the Review Findings continuity defect.
  Adding selected pending Tags or Descriptions now keeps the active typed
  workspace in place and focuses the next remaining finding at the accepted
  selection's prior position. The final finding retains the same workspace and
  existing empty state, and acceptance remains staged until **Save Changes**.
  All 102 editor-polish tests and 14 editor queue/performance tests pass, and
  the bounded 1600 x 900 Tag, Description, and final-empty states fit without
  clipping. Final live review approved Tag and Description successor focus,
  final-empty continuity, cancel-without-write, and Save/reopen persistence.
- Resolved `BUG-036`, the unresolved-template containment defect.
  One shared Automation placeholder grammar now keeps recognized templates as
  exact ambiguous evidence while excluding them from ordinary confirmation,
  cached/searchable Tags, conflicts, and Training TXT or Metadata projections.
  Existing confirmed occurrences remain unchanged for explicit review. Runtime
  rules fail closed when a result variable is not bound, while valid bindings
  still emit concrete Tags; existing reconciliation previews can remove a
  contaminated projected value without deleting Image Knowledge or raw source
  evidence. The 188-test affected/neighboring gate, 7-test public-source export
  gate, complete 1,231-test suite, and bounded synthetic 1600 x 900 editor
  layout/text inspection pass. The final live review confirmed that wildcard
  templates remain rule-only definitions and only concrete values reach images.
- Resolved `BUG-101`, the cross-workflow source-encoding defect. Ingest,
  Setup summaries, universal-editor confirmations, Tag ordering, the affected
  visual fixture, and contract documentation now store the intended Unicode
  ellipsis, bullet, arrow, em dash, and curly apostrophe. Description review
  also normalizes straight and curly apostrophes consistently. A deterministic
  source audit now rejects known mojibake signatures and replacement characters,
  with any deliberate malformed-input exception restricted to test fixtures.
  The bounded live glyph review passed.
- Resolved `BUG-016`, the Dataset filter-clarity defect. Browse
  now labels Image Knowledge status separately from Training TXT projection
  health, keeps **Images with Problems** distinct from the **Open Problems
  Folder…** recovery action under **Library Actions**, and fully retires the
  former unbounded full-library attention-ranking route. Warm 10,000-image
  status filtering remains an in-memory cached operation, and the combined live
  large-library review passed.
- Resolved `BUG-014`, the Ingest/Dataset preparation-action clarity defect.
  Both pages keep preparation compact until invoked, then use the same reviewed
  dialog to disclose the exact scope, Sources, AI Generation, Automatic Changes,
  and deliberate **Start Preparation** consequence. Cancelling saves and starts
  nothing; accepting remembers the reviewed defaults and submits only the
  disclosed scope. Ordinary image editing remains on the established
  double-click/Enter/action route without a duplicate persistent **Review
  Data...** control. The combined live preparation review passed.
- Resolved `BUG-037`, the Dataset Issues actionability and comparison-continuity
  defect. The inspector now
  groups actionable findings by Image Knowledge, Training Export, Metadata
  Backup, and folder/source authority, gives every row a canonical scoped
  handoff, and offers **Review All Issues…** in consequence order. Assessment
  failures lead with safe user-facing recovery plus **Retry Assessment** while
  retaining technical detail. Cancelling or completing a handoff reassesses the
  current image, and new-image content scroll resets without changing the
  selected Summary, Quick Review, Training, or Issues tab. The combined live
  comparison/action pass passed.
- Resolved `BUG-011`, the workflow-state mismatch for canonical Tag
  conflicts. Ingest and Dataset cards, filters, inspectors, and Move to Library
  consume the same conflict-aware state; an open rule is **Tag relationship
  needs review**, blocks moving, and names its involved values. Exact saved
  exceptions clear only their matching rule. Shared gallery accessibility now
  retains that rule/value detail even while the separate blue active-selection
  outline is present. The combined live card/filter/inspector/move review passed.
- Completed the automated `BUG-001` description-review candidate. Pending
  descriptions now distinguish conservative lexical **Alternative wording**
  from new descriptions without semantic auto-merge. Saving an edited or
  replacement result records **Used as edited** against each exact selected TXT,
  Metadata, or AI attribution; unchanged originals stay resolved after later
  prose edits, while a changed source fingerprint or new AI evidence identity
  returns for review. Combined equivalent rows retain source-specific decision
  identities and exact raw evidence. The final live alternative-wording and
  combined-provenance review passed; `BUG-001` is resolved.
- Resolved `BUG-092`, the intermittent single-process test-suite stall. The
  large-editor performance test now simulates the complete successful-save
  state transition and tears down its already-completed dialog without
  re-entering an invisible discard confirmation. Tag add, remove, and undo also
  avoid rebuilding Related Tags twice before the canonical findings refresh.
  The strict 0.2-second editor-action ceiling remains unchanged; the accumulated
  403-test reproducer and all 1,196 repository tests pass in one process.


<!-- collectigen-history:end changelog_release:v0.79.0 -->

<a id="v0791-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.1 -->
## v0.79.1 — 2026-08-10

- Corrected `BUG-113` in **Removed Vocabulary**. The ordinary view now lists
  only complete records that can actually be restored. Legacy ID-only removal
  markers remain active but move behind a counted **Legacy History** disclosure
  with a clear no-restorable-records state, an explanation of why removal is
  different from ignoring future evidence, and no misleading Restore action.
  An exact blocked identity opens that history directly, while a matching
  recovery Knowledge Pack can be imported through one reviewed handoff to
  Setup. Missing or stale recovery details remain safely blocked and the legacy
  markers are never cleared or recreated as new identities.


<!-- collectigen-history:end changelog_release:v0.79.1 -->

<a id="v07910-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.10 -->
## v0.79.10 — 2026-08-11

- Completed the contextual-review portion of the remaining `KM-04` / `BUG-048`
  inline constraint migration. Nine valid shipped pairs now have canonical
  layered Contrary Values authority: six reusable size, length, and visual-style
  pairs apply only to the same object, while three censoring pairs apply to the
  whole image. The compiler requires exact source/target, scope, label, reason,
  source, and review-time provenance, reuses the stable legacy pair IDs so
  existing personal overrides retain precedence, and leaves the nine inline
  pairs as old-reader projections. The tenth legacy record was semantically
  wrong: `two-tone` is now a reviewed Broader Tag child of `multicolored`, not a
  contradiction, and its incorrect inline conflict was removed. The complete
  20,608-record inventory now has 20,525 represented records and 83 additions:
  three Allowed Details carryovers and 80 Category Base organization records.


<!-- collectigen-history:end changelog_release:v0.79.10 -->

<a id="v0792-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.2 -->
## v0.79.2 — 2026-08-10

- Fixed `BUG-112` in **Review Character Tag Links…**. The selected row now
  determines the action: missing records offer **Create and Link Tag…** plus a
  separate **Choose Differently Named Existing Tag…** route; ambiguous and
  conflicting records offer bounded comparison; ready records save directly;
  linked records expose no correction action. Exact creation reuses the shared
  stable-identity, tombstone, duplicate, and wrong-role collision checks and
  saves the Tag in its semantic-role Category. That System Knowledge save stays
  separate from the recoverable Character Knowledge link transaction, so
  cancellation or link failure preserves the typed record and clearly retains
  any already saved reusable Tag. Search, filter, selected row, and scroll
  context survive the return, and no Image Knowledge, captions, TXT, Metadata,
  raw evidence, or images change.


<!-- collectigen-history:end changelog_release:v0.79.2 -->

<a id="v0793-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.3 -->
## v0.79.3 — 2026-08-10

- Resolved the renewed `BUG-008` workflow overlap under `KM-04`. **Restore
  Shipped Values…** now opens on meaningful settings that have a concrete
  shipped value, uses direct **Reset Selected Settings** and **Reset Entire
  Selected Records** actions, and discloses the complete record-wide field
  count before writing. Current-only preserved differences have no ordinary
  reset-to-blank action; they remain inspectable through a counted advanced
  audit with **No shipped value** shown explicitly. Search, filters, stable
  selection, 200-row bounded rendering, exact technical disclosure, stale
  guards, backup, read-back, rollback, and startup recovery remain intact.
  Private maintainer checkouts now expose the independent **Propose Local
  Changes as Future Defaults…** workflow in Knowledge Actions rather than
  embedding promotion inside the reset window. It retains eligible-candidate
  selection, portability cleanup, complete-reference validation, reviewed
  exclusions, backup, and verified default writes; public source and packages
  still omit that control and its implementation.


<!-- collectigen-history:end changelog_release:v0.79.3 -->

<a id="v0794-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.4 -->
## v0.79.4 — 2026-08-11

- Completed the missing-category intake slice of `BUG-007`. **New SDXL Tag
  names found** now offers **New Category…** beside its searchable Category
  choice. The compact create dialog chooses a name and searchable semantic
  parent, then saves through the existing stale-guarded, backup/read-back-
  verified Category Workspace transaction rather than a dialog-local writer.
  Only a successfully verified Category returns its stable ID to the unchanged
  intake review and assigns it to the selected rows; filtering, selection, and
  mixed decisions remain intact, and **Save Decisions** still separately
  controls whether those Tags are remembered. Cancellation, duplicate sibling
  names, and failed Category saves leave the intake decisions and saved
  categories unchanged; a failed save reloads clean live System Knowledge for
  retry. No Image Knowledge, captions, TXT, Metadata, raw evidence, or images
  change during Category creation.


<!-- collectigen-history:end changelog_release:v0.79.4 -->

<a id="v0795-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.5 -->
## v0.79.5 — 2026-08-11

- Applied the next bounded `KM-04` / `BUG-048` compatibility migration without
  inferring new relationships. Every explicit shipped Tag parent and
  implication now has canonical default authority: 85 reviewed **Broader Tag**
  and 61 grouped **Also Means** records represent all 208 semantic compatibility
  edges. Exact stable IDs and unambiguous exact names or declared aliases are
  the only automatic resolutions; unresolved, ambiguous, self-referential,
  colliding, drifted, or invalid graphs fail closed. The old `parent_id` and
  `implies` fields remain unchanged for old readers, lifecycle transactions,
  Knowledge Packs, and historical output. A deterministic checked build tool
  preserves the 19 independently managed relationship defaults, writes through
  the existing backup/read-back/rollback boundary, and leaves aliases, modifier
  policies/values, inline constraints, and Category Base organization visible
  for their own reviewed migrations rather than guessing their meaning.


<!-- collectigen-history:end changelog_release:v0.79.5 -->

<a id="v0796-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.6 -->
## v0.79.6 — 2026-08-11

- Applied the exact-identity portion of the remaining `KM-04` / `BUG-048`
  compatibility migration without inferring names or meanings. A deterministic
  defaults-only audit found 20,255 attributable, normalized-owner-unique
  shipped aliases with no canonical-name or stable-ID collision; one additional
  self-alias is omitted as a no-op. Each meaningful alias now has one layered
  canonical **Other Name** default record while its inline value remains
  unchanged for old readers, lifecycle operations, Knowledge Packs, and
  historical output. Canonical user disable/move decisions still override each
  alias independently. The checked compiler rejects empty, duplicate-owner,
  canonical-name, stable-ID, and combined-store collisions and preserves the 19
  independently managed defaults plus the 146 compiled semantic records.
  Migration review now has only 111 Tag/Category compatibility additions left:
  17 Allowed Details, four modifier values, ten inline constraints, and 80
  Category Base organization records. Cached owner indexing keeps the 20,420-
  record store bounded: it loads in 0.41 seconds, initializes alias authority in
  0.69 seconds, resolves all 20,255 aliases in 0.05 seconds, and returns all
  11,681 per-Tag summaries in 0.11 seconds on the development scale gate. An
  small bounded exact-content parsed-default cache shares immutable default records and their
  loaded bytes across services while user stores remain independently loaded;
  repeated default-store construction falls to about 0.02 seconds without
  weakening stale-file verification. The image-data editor also reuses its
  current related-Tag service, and automation invalidation now fingerprints the
  exact inline Broader Tag compatibility inputs instead of every unrelated Tag
  file save; the existing edited-save and 11,050-Tag chip-action latency gates
  remain within budget.


<!-- collectigen-history:end changelog_release:v0.79.6 -->

<a id="v0797-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.7 -->
## v0.79.7 — 2026-08-11

- Applied only the complete reviewed portion of the remaining `KM-04` /
  `BUG-048` Allowed Details compatibility inventory. Five shipped Tags with an
  explicit empty family list and direct review provenance now have canonical
  layered **allows no details** defaults; their inline fields remain unchanged
  for old readers. The compiler deliberately leaves all 12 non-empty family
  rows in review because those projections do not record whether a family
  allows every value, only selected values, or all values except selected
  values. The complete migration inventory remains 20,608 records: 20,502 are
  represented and 106 remain—12 Allowed Details family policies, four modifier
  values, ten inline constraints, and 80 Category Base organization records.
  The compiler leaves the shipped compatibility projection unchanged. User
  overrides still take precedence, and resetting one clears its override
  projection and reveals the shipped no-details default.


<!-- collectigen-history:end changelog_release:v0.79.7 -->

<a id="v0798-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.8 -->
## v0.79.8 — 2026-08-11

- Applied the directly reviewed family-membership portion of the remaining
  `KM-04` / `BUG-048` Allowed Details migration without inventing value scope.
  Nine family rows across seven shipped Tags now have canonical layered
  defaults because their direct Tag-editor provenance proves that the family
  was deliberately selected. Each remains **Value scope needs review** and
  fails closed for every modifier value until a person chooses All, Only, or
  All-except. The three Color, Size, and State rows on `4_toes` remain
  compatibility findings because they were merely preserved while a reverse
  `striped` review changed another family. The complete 20,608-record migration
  inventory now has 20,511 represented records and 97 additions: three Allowed
  Details carryovers, four modifier values, ten inline constraints, and 80
  Category Base organization records. User-scoped policies still override the
  defaults, and reset returns to the canonical unreviewed membership.


<!-- collectigen-history:end changelog_release:v0.79.8 -->

<a id="v0799-history"></a>
<!-- collectigen-history:start changelog_release:v0.79.9 -->
## v0.79.9 — 2026-08-11

- Completed the reviewed shipped modifier-composition portion of `KM-04` /
  `BUG-048`. Four existing inline values—Color on `blue shirt`, Pattern on
  `striped shirt`, and both slots on `blue striped shirt`—now have canonical
  layered `modifier_value` defaults backed by exact field-level value, family,
  Base Tag, composed-name, source, and review-time provenance. The compiler
  leaves inline attributes unchanged for old readers and skips unsupported,
  ambiguous, stale, or duplicate-family evidence. Exact canonical literals no
  longer appear as unresolved compatibility values, while unrelated exceptional
  or future values remain preserved. The complete 20,608-record inventory now
  has 20,515 represented records and 93 additions: three Allowed Details
  carryovers, ten inline constraints, and 80 Category Base organization
  records.


<!-- collectigen-history:end changelog_release:v0.79.9 -->

<a id="v0800-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.0 -->
## v0.80.0 — 2026-08-11

- Began the evidence-backed `KM-04` shipped-vocabulary semantic audit with two
  deterministic reviewed cohorts. The first covers the 50 highest-observation
  effectively Uncategorized Tags that have exact records in the licensed
  2026-04-28 Danbooru wiki export plus six required family anchors; the second
  corrects the historical collision between subject occupations and the
  Apparel > Uniform category. Seventy-eight Tags now have concise reviewed
  Meaning & Usage notes, 73 receive evidence-backed Category corrections, and
  the effective Uncategorized count falls from 2,710 to 2,660. A new
  **Occupation / Role** Category holds roles independently of garments, while
  true uniform Tags remain under Apparel > Uniform and the broader `police`
  concept moves to Theme. Eighteen reviewed Broader Tag decisions, six
  value-scoped Allowed Details policies, and five exact modifier compositions
  now support related-Tag suggestions and future training projections without
  confirming image facts or copying wiki bodies into shipped data. A checked
  compiler validates exact identities, useful non-boilerplate notes,
  Categories, relationship endpoints, value-specific compound vocabulary,
  source hashes, and default drift.


<!-- collectigen-history:end changelog_release:v0.80.0 -->

<a id="v0801-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.1 -->
## v0.80.1 — 2026-08-11

- Moved the existing SDXL Tag notes editor out of **Relationships** and into a
  prominent **Meaning & Usage** group on **Basics**. The same autosaved field
  and recovery path are retained, while relationship controls now contain only
  identity, derivation, reusable-detail, and semantic-link decisions. Eighty-six
  neighboring Knowledge/editor checks and a bounded supported-1080p Summary
  capture pass without added clipping or overflow; the complete 175-view
  v0.80.1 synthetic matrix also reports zero layout findings.
- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 25 immediate color/pattern/apron family companions, and ten reviewed
  anchors. Eighty-five additional Tags now have useful Meaning & Usage notes and
  75 receive reviewed Categories, reducing the effective Uncategorized count to
  2,585 and missing/boilerplate notes to 11,054. Forty-nine safe Broader Tag
  decisions, two narrowly value-scoped scrunchie Allowed Details policies, and
  26 exact modifier compositions improve related-Tag and training/prompt
  projection paths. Ten machine-checked holds prevent misleading links such as
  `mouth hold` to the hand-only `holding`, generic knives or staffs to
  unconditional weapon use, and contextual genre/source Tags to appearance-only
  triggers. Ten exact/near identity comparisons found no justified Tag merges
  and preserve visually meaningful generic/specific, count, state, color, and
  placement distinctions. The 212-test focused semantic/default gate and all
  1,686 repository tests pass.


<!-- collectigen-history:end changelog_release:v0.80.1 -->

<a id="v08010-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.10 -->
## v0.80.10 — 2026-08-12

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 70 immediate semantic-family companions, and 24 reviewed graph
  anchors. One hundred fifty-nine additional Tags now have concise Meaning &
  Usage notes and 124 receive reviewed Category assignments or changes,
  bringing cumulative semantic coverage to 1,242 Tags. Thirty-nine collision-
  free missing Tags grow the live vocabulary from 11,797 to 11,836 while
  effective Uncategorized falls from 2,002 to 1,927 and blank or boilerplate
  notes fall to 10,130. Fifty-eight new Broader Tag decisions and 16 safe Also
  Means groups improve image identification, related-Tag suggestions, target-
  specific training projection, and reversible generation prompts. One
  narrowly scoped Allowed Details policy and three exact modifier compositions
  cover black, brown, and white corsets without inventing unsupported color
  compounds. Thirty-nine new holds and 48 identity comparisons preserve
  object/action, role/outfit, species/trait, event/outcome, cause/state,
  cultural, franchise, and production-style distinctions; none justify a
  merge. Franchise species such as `draph` and `miqo'te` require trusted
  identity context rather than generic horns, ears, tails, or facial markings;
  `jaggy lines`, `aliasing`, `pixel art`, and `oekaki` retain different prompt
  and training meanings. All 1,242 audited source pages and 500 ranked Tags
  pass pinned-source validation; deterministic Tag and relationship defaults
  are current; and all 33 focused semantic, relationship, inline-constraint,
  and alias tests pass. All 31 release, public-documentation/media, public-
  source, brand, and encoding checks pass, and the complete 175-view supported-
  1080p synthetic matrix reports zero layout findings. The complete repository
  run passes 1,688 tests and reports three unrelated load-sensitive bridge,
  background-job contention, and alias-initialization misses; all three exact
  cases pass together in a fresh isolated process. All four sanitized v0.80.10
  public images pass direct inspection.


<!-- collectigen-history:end changelog_release:v0.80.10 -->

<a id="v08011-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.11 -->
## v0.80.11 — 2026-08-12

- Reopened the `BUG-029` Tag Details alias-removal interaction after a live
  default-alias report showed the chip could pause and then return unchanged.
  **Remove** now completes the consequence review before changing the visible
  chip; an approved removal saves once, while a blocked removal stays visibly
  authoritative and opens the matching-image review without a remove/restore
  flicker. An explicit removal also overrides canonical-rename history instead
  of silently reconstructing that former preferred name during the same save.
  Dashboard's alias notice now uses **Review Alias Cleanup...** and starts its
  scoped read-only audit directly instead of opening an empty two-step
  workspace; Automation labels the non-writing action **Check Matching Images**.


<!-- collectigen-history:end changelog_release:v0.80.11 -->

<a id="v08012-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.12 -->
## v0.80.12 — 2026-08-12

- Fixed `BUG-115`: Related Tags and deterministic fact expansion no longer
  treat a detached modifier value as an independently meaningful image fact.
  A composition such as `white flower = flower + white` still supports Tag
  editing, projection, and generation, but it offers the reviewed broader Tag
  `flower` rather than the context-free fragment `white`. Existing saved
  expansion settings drop the retired modifier relationship through their
  normal fail-closed cleaner; the policy identity advances to version 2.


<!-- collectigen-history:end changelog_release:v0.80.12 -->

<a id="v08013-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.13 -->
## v0.80.13 — 2026-08-12

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 45 immediate semantic-family companions, and 30 reviewed graph
  anchors. One hundred thirty-four additional Tags now have concise Meaning &
  Usage notes and 113 receive reviewed Category assignments or changes,
  bringing cumulative semantic coverage to 1,376 Tags. Thirty-nine collision-
  free missing Tags grow the live vocabulary from 11,836 to 11,875 while
  effective Uncategorized falls from 1,927 to 1,860 and blank or boilerplate
  notes fall to 10,035. Seventy-four new Broader Tag decisions and ten safe
  Also Means groups improve image identification and related-Tag paths without
  turning materials, causes, costumes, role cues, or narrative associations
  into automatic facts.
- Added four narrowly value-scoped Allowed Details policies and 24 exact typed
  modifier compositions for reviewed armband, buruma, and overalls color or
  material compounds. Every compound retains a reviewed broader base path, but
  its modifier value remains composition-only under `BUG-115`: `blue overalls`
  can suggest `overalls`, while detached `blue` is not an independently safe
  image-fact suggestion. Lower-evidence palette completion remains outside this
  bounded audit and belongs to reviewed template generation under `AUT-07`.
- Added 39 explicit relationship holds and 51 identity comparisons, with no
  merge candidate. The audit keeps Iron Cross separate from swastika, kariginu
  separate from kimono, singular and plural eye/hair/armor states distinct,
  poster object versus poster medium separate, realistic tears apart from the
  comedic teardrop symbol, and slime material apart from creature or species
  identity. Franchise species and lesions continue to require trusted identity
  or source context when pixels alone cannot establish them.
- All 1,376 audited source pages and 550 ranked Tags pass the pinned-source hash
  and page checks. Deterministic Tag and relationship defaults are current at
  21,452 compiled relationships: 20,334 Other Names, 743 Broader Tags, 128 Also
  Means groups, 48 Allowed Details policies, 190 Modifier Values, and nine
  Contrary Values. `KM-04` and `BUG-007` remain open for the remaining 1,786
  exact unresolved candidates, 1,860 effectively Uncategorized Tags, complete
  note coverage, and final whole-graph reconciliation. The 33-test focused
  semantic boundary, all 31 release/source/media checks, and the complete
  175-view supported-1080p matrix pass with zero layout findings. The complete
  repository run passes 1,692 tests and reports one unrelated load-sensitive
  20,000-Tag Character bridge timing miss; that exact benchmark passes in a
  fresh isolated process. The public-source allowlist now includes all 12
  semantic audit cohorts, with a completeness assertion to prevent later cohort
  evidence from being omitted.


<!-- collectigen-history:end changelog_release:v0.80.13 -->

<a id="v08014-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.14 -->
## v0.80.14 — 2026-08-12

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags and 72 directly encountered family companions. One hundred twenty-two
  additional Tags now have concise Meaning & Usage notes and 95 receive
  reviewed Category assignments or changes, bringing cumulative semantic
  coverage to 1,498 Tags. Sixteen collision-free missing Tags grow the live
  vocabulary from 11,875 to 11,891 while effective Uncategorized falls from
  1,860 to 1,786 and blank or boilerplate notes fall to 9,929.
- Added 45 reviewed Broader Tag decisions and three necessary-fact Also Means
  groups for sandwich compositions, phone types, robots, censoring forms,
  sculptures, low tables, colored skies, hand fans, and other exact semantic
  families. Two narrowly value-scoped Allowed Details policies and ten typed
  compositions cover gold-material bracelets and nine colored skies. Detached
  modifiers remain excluded from fact suggestions under `BUG-115`: `gold
  bracelet` offers `bracelet`, not standalone `gold`, and `orange sky` offers
  `sky`, not standalone `orange`.
- Recorded 32 additional relationship holds and 68 pairwise identity reviews.
  The holds keep device mode, narrative cause, emotion, franchise, gender,
  medium, time, and component shape from becoming unsupported image facts.
  `machinery` is the first evidence-backed merge candidate: its source defines
  it as an ambiguous legacy label while `machine` carries the useful generic
  identity. The candidate remains review-only pending the existing recoverable
  merge workflow; no stable identity or Image Knowledge was rewritten.
- All 1,498 audited source pages and 600 ranked Tags pass the pinned-source hash
  and page checks. Deterministic Tag and relationship defaults are current at
  21,512 compiled relationships: 20,334 Other Names, 788 Broader Tags, 131 Also
  Means groups, 50 Allowed Details policies, 200 Modifier Values, and nine
  Contrary Values. `KM-04` and `BUG-007` remain open for the remaining 1,712
  exact unresolved candidates, 1,786 effectively Uncategorized Tags, complete
  note coverage, merge review, and final whole-graph reconciliation. All 64
  focused semantic, relationship, source, version, documentation, and media
  checks pass; the four sanitized v0.80.14 public images pass direct inspection.


<!-- collectigen-history:end changelog_release:v0.80.14 -->

<a id="v0802-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.2 -->
## v0.80.2 — 2026-08-11

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with a deterministic ranker, the next 50 highest-observation effectively
  Uncategorized exact-source Tags, 34 immediate family companions, and nine
  graph anchors. Ninety-three additional Tags now have useful Meaning & Usage
  notes and 80 receive corrected Categories, reducing effective Uncategorized
  Tags to 2,508 and blank/boilerplate notes to 10,961. Forty-six safe Broader
  Tag decisions, four new explicit Allowed Details policies, one corrected
  halo policy, and 23 exact modifier compositions improve generic/specific
  round trips for pectoral size, eyelash
  length, and shipped halo, rose, and outline colors. Twenty-four checked holds
  prevent appearance-only inference of identity, source-event, emotion,
  holiday, or non-consent context. Thirty-three exact, count, subtype, homonym,
  and near-name comparisons preserve useful training and generation-prompt
  distinctions; none currently justify a merge. The reviewed `sex` anchor also
  moves from the erroneous Body Category to Sex Acts. All 256 audited source
  pages and 150 ranked Tags pass pinned-source validation, and the final
  179-test focused boundary passes. The complete repository run passes 1,686
  tests; its sole unrelated load-sensitive alias-initialization timing miss
  passes three consecutive isolated reruns.


<!-- collectigen-history:end changelog_release:v0.80.2 -->

<a id="v0803-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.3 -->
## v0.80.3 — 2026-08-11

- Fixed **Remove** on an Other Name opened through the detached Tag Details
  dialog. The consequence review now stays above that modal; a blocked removal
  restores the still-authoritative alias without leaving a phantom pending
  save, closes Tag Details before opening **Review Matching Images**, and then
  hands off the exact stable Tag and source spelling instead of navigating
  invisibly behind the editor.


<!-- collectigen-history:end changelog_release:v0.80.3 -->

<a id="v0804-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.4 -->
## v0.80.4 — 2026-08-11

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 17 immediate family companions, and 11 graph anchors. Seventy-eight
  additional Tags now have useful Meaning & Usage notes and 65 receive reviewed
  Category changes, bringing cumulative semantic coverage to 334 Tags and
  reducing effective Uncategorized Tags to 2,445. Thirty-three safe Broader Tag
  decisions, one seven-value serafuku color policy, and seven exact modifier
  compositions improve identification, related-Tag suggestions, training
  projections, and later generation prompts. Twelve explicit holds prevent
  object, body-shape, viewpoint, style, and context boundaries from becoming
  unsafe implications. Twenty additional exact, count, subtype, state, and
  near-name comparisons preserve separately identifiable and promptable
  meanings; none currently justify a merge. The existing serafuku family moves
  from Uncategorized or the erroneous Neckwear placement to Sailor Uniform,
  while `maid` moves to Occupation / Role and the source-relative `enmaided`
  remains a Character Outfit concept. All 334 audited source pages and 200
  ranked Tags pass pinned-source validation, and the 181-test focused semantic,
  suggestion, Knowledge Pack, and training/export boundary passes.


<!-- collectigen-history:end changelog_release:v0.80.4 -->

<a id="v0805-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.5 -->
## v0.80.5 — 2026-08-11

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 35 immediate family companions, seven graph anchors, and eight
  collision-free missing Tags. One hundred additional Tags now have useful
  Meaning & Usage notes and 83 receive reviewed Category assignments or
  changes, bringing cumulative semantic coverage to 434 Tags while the live
  vocabulary grows from 11,681 to 11,689 and effective Uncategorized falls from
  2,445 to 2,373. Thirty-eight safe Broader Tag decisions improve beverage,
  eye-symbol, two-sided-fabric, plant, action, object, anatomy, notation, and
  viewpoint suggestion paths. Thirty explicit holds preserve source conventions
  that distinguish spaghetti straps from shoulder straps, goatees from beards,
  still from video cameras, children from content-sensitive age Tags, page
  numbers from numbered sets, cables from wires, and generated electricity from
  atmospheric lightning. Thirty-five additional identity comparisons found no
  justified merge. No Allowed Details or modifier value was added because this
  cohort contains no exact reviewed composition family that can be enabled
  without invention. The checked compiler now supports provenance-bearing,
  stable-ID missing-Tag additions and rejects canonical, alias, or stable-ID
  collisions. All 434 audited source pages and 250 ranked Tags pass pinned-source
  validation; 268 affected semantic, relationship, Knowledge Pack, export, and
  neighboring tests pass, as do 27 release/source/media checks and the complete
  175-view supported-1080p visual matrix. The complete repository run passes
  1,689 tests and reports one unrelated load-sensitive Character Tag bridge
  timing miss at 0.590 seconds versus 0.500; that synthetic benchmark replaces
  all shipped Tags and passes five consecutive fresh-process reruns.


<!-- collectigen-history:end changelog_release:v0.80.5 -->

<a id="v0806-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.6 -->
## v0.80.6 — 2026-08-11

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 51 immediate semantic-family companions, and 12 reviewed graph
  anchors. One hundred eleven additional Tags now have concise Meaning & Usage
  notes and 80 receive reviewed Category assignments or changes, bringing
  cumulative semantic coverage to 545 Tags. Ten collision-free missing Tags
  grow the live vocabulary from 11,689 to 11,699 while effective Uncategorized
  falls from 2,373 to 2,305 and blank or boilerplate notes fall to 10,690.
  Fifty-three safe Broader Tag decisions improve suggestion, identification,
  training-projection, and generation-prompt paths. Four narrowly scoped
  Allowed Details policies and 17 exact modifier compositions cover bowtie
  color/pattern, white wrist cuffs, and glass bottles without enabling invented
  compounds. Thirty-nine holds preserve source distinctions including skin
  scales versus weighing scales, supernatural magic versus stage magic,
  silhouettes versus shadows, incest versus non-blood family relations, and
  imminent versus active penetration. Thirty-seven identity comparisons retain
  separately useful prompt meanings and add no merge candidate. All 545 audited
  source pages and 300 ranked Tags pass pinned-source validation; deterministic
  semantic and relationship defaults are current. All 268 affected semantic,
  relationship, Knowledge Pack, export, documentation, and neighboring tests
  pass, including 27 release/source/media checks. The complete repository gate
  passes all 1,690 tests, and the complete 175-view supported-1080p synthetic
  visual matrix reports zero layout findings. All four versioned public images
  pass visual inspection.


<!-- collectigen-history:end changelog_release:v0.80.6 -->

<a id="v0807-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.7 -->
## v0.80.7 — 2026-08-11

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 93 immediate semantic-family companions, and 18 reviewed graph
  anchors. One hundred forty-three additional Tags now have concise Meaning &
  Usage notes and 122 receive reviewed Category assignments or changes,
  bringing cumulative semantic coverage to 688 Tags. Eleven collision-free
  missing Tags grow the live vocabulary from 11,699 to 11,710 while effective
  Uncategorized falls from 2,305 to 2,203 and blank or boilerplate notes fall
  to 10,558. Seventy-eight new Broader Tag decisions and 11 safe Also Means
  groups improve image identification, related-Tag suggestions, target-specific
  training projection, and reversible generation prompts. Four narrowly scoped
  Allowed Details policies and 28 exact modifier compositions cover reviewed
  hakama, suit, bodysuit, and camisole colors without inventing unsupported
  compounds. Forty-six new holds and 54 identity comparisons preserve object
  versus medium, visually similar vessel, garment-neckline, season, franchise,
  homonym, participant-composition, and contextual distinctions; none justify
  a merge. The reviewed semantic compiler now supports grouped, non-parent
  entailments and rejects empty or repeated targets. All 688 audited source
  pages and 350 ranked Tags pass pinned-source validation, and deterministic Tag
  and relationship defaults are current. All 214 affected semantic,
  relationship, Knowledge Pack, export, release-documentation, public-source,
  and neighboring tests pass. The full repository run passes 1,688 tests and
  exposes two stale inventory totals plus one unrelated load-sensitive
  20,000-Tag alias benchmark miss at 2.109 seconds versus 2.0; the corrected
  24-test inventory/alias boundary passes, and the benchmark passes twice in
  fresh isolated runs. The complete 175-view supported-1080p synthetic matrix
  reports zero layout findings, and all four versioned public images pass visual
  inspection.


<!-- collectigen-history:end changelog_release:v0.80.7 -->

<a id="v0808-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.8 -->
## v0.80.8 — 2026-08-12

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 130 immediate semantic-family companions, and 17 reviewed graph
  anchors. One hundred eighty additional Tags now have concise Meaning & Usage
  notes and 147 receive reviewed Category assignments or changes, bringing
  cumulative semantic coverage to 868 Tags. Twenty-three collision-free missing
  Tags grow the live vocabulary from 11,710 to 11,733 while effective
  Uncategorized falls from 2,203 to 2,106 and blank or boilerplate notes fall
  to 10,401. Ninety-seven new Broader Tag decisions and 11 safe Also Means
  groups improve image identification, related-Tag suggestions, target-specific
  training projection, and reversible generation prompts. Four narrowly scoped
  Allowed Details policies and 19 exact modifier compositions cover reviewed
  sash color/pattern, veil color, and bag color without inventing unsupported
  compounds. Forty-seven new holds and 79 identity comparisons preserve animal,
  food, relationship, pose, architecture, sexual-context, object/action,
  material/content, display-function, and garment distinctions; none justify a
  merge. Video-only audible-speech and audible-music Tags remain excluded from
  this still-image cohort. All 868 audited source pages and 400 ranked Tags pass
  pinned-source validation, deterministic Tag and relationship defaults are
  current, and all 33 focused semantic, relationship, inline-constraint, and
  alias tests pass. The complete repository gate passes all 1,691 tests in
  618.62 seconds; all 31 versioning, public-documentation/media, public-source,
  brand, and encoding checks pass; and the complete 175-view supported-1080p
  synthetic matrix reports zero layout findings. The full-matrix fixture now
  selects an explicit ambiguous Character Tag Link instead of depending on row
  order after vocabulary growth. All four v0.80.8 public images pass direct
  visual inspection.


<!-- collectigen-history:end changelog_release:v0.80.8 -->

<a id="v0809-history"></a>
<!-- collectigen-history:start changelog_release:v0.80.9 -->
## v0.80.9 — 2026-08-12

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags, 101 immediate semantic-family companions, and 20 reviewed graph
  anchors. Two hundred fifteen additional Tags now have concise Meaning & Usage
  notes and 188 receive reviewed Category assignments or changes, bringing
  cumulative semantic coverage to 1,083 Tags. Sixty-four collision-free missing
  Tags grow the live vocabulary from 11,733 to 11,797 while effective
  Uncategorized falls from 2,106 to 2,002 and blank or boilerplate notes fall
  to 10,250. One hundred thirteen new Broader Tag decisions and 19 safe Also
  Means groups improve image identification, related-Tag suggestions,
  target-specific training projection, and reversible generation prompts.
  Four narrowly scoped Allowed Details policies and 34 exact modifier
  compositions cover reviewed robe, mask, and butterfly colors plus large
  syringes without inventing unsupported compounds. Forty-nine new holds and 77
  identity comparisons preserve visual, contextual, phase, subtype, and
  evidence-authority distinctions; none justify a merge. Generic `dripping`
  remains as a documented deprecated routing label rather than being merged
  into any one fluid process, and connection/canon/franchise Tags require
  trusted identity or source context instead of pixel-only inference. All 1,083
  audited source pages and 450 ranked Tags pass pinned-source validation;
  deterministic Tag and relationship defaults are current; and all 33 focused
  semantic, relationship, inline-constraint, and alias tests pass. The complete
  1,691-test repository boundary passes, with the six versioned-public-media
  checks rerun after asset generation; all 31 versioning, public-documentation/
  media, public-source, brand, and encoding checks pass. The complete 175-view
  supported-1080p synthetic matrix reports zero layout findings, and all four
  sanitized v0.80.9 public images pass direct inspection.


<!-- collectigen-history:end changelog_release:v0.80.9 -->

