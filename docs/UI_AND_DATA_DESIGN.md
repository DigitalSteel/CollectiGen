# UI and data design contract

**Roadmap owners:** `UX-01`, `DATA-01`, and `PERF-03`
**Status:** Ongoing cross-application contract

This document is the canonical contract for new or substantially revised CollectiGen interfaces that present, relate, search, or edit application data. It records reusable design decisions; it is not a backlog. `ROADMAP.md` remains the only source of truth for task priority, dependencies, acceptance criteria, and completion.

Detailed feature contracts may add constraints, but they should link here and explain only the differences required by that feature. They must not create a second gallery, editor, data model, confidence vocabulary, or interaction language for the same job.

## Contents

Use these links to read only the sections relevant to the task.

- [Resource browsing views](#resource-browsing-views)
- [Design from the user's job and authority](#design-from-the-users-job-and-authority)
- [Contextual history and version restoration](#contextual-history-and-version-restoration)
- [Ribbon command placement and reuse](#ribbon-command-placement-and-reuse)
- [Readiness, confidence, and training-validity language](#readiness-confidence-and-training-validity-language)
- [Model relationships explicitly](#model-relationships-explicitly)
- [Search, scale, and continuity](#search-scale-and-continuity)
- [Selection and commands](#selection-and-commands)
- [Images and contextual examples](#images-and-contextual-examples)
- [Resolution suitability and pixel resizing](#resolution-suitability-and-pixel-resizing)
- [Preferred image formats and conversion](#preferred-image-formats-and-conversion)
- [Editing, saving, and recovery](#editing-saving-and-recovery)
- [States, accessibility, and layout](#states-accessibility-and-layout)
- [Speed, automation choice, and manual review at scale](#speed-automation-choice-and-manual-review-at-scale)
- [Shared component rule](#shared-component-rule)
- [Consistency review for new or changed workflows](#consistency-review-for-new-or-changed-workflows)
- [Required task evidence](#required-task-evidence)
- [Related contracts](#related-contracts)

## Resource browsing views

Models, LoRAs, VAEs, encoders and presets share a resource-browser interaction
pattern, inspired by the user's SwarmUI examples accepted on 2026-09-18. Reuse
CollectiGen's existing selection, preview, content-safety and asynchronous result
components; resource cards are catalog records, not a second Image Knowledge
gallery or a second model catalog. The owning Models/preset workflow remains
responsible for exact identity, compatibility, edits and apply authority.

- Offer **Cards**, **Thumbnails**, **List** and **Details List**, with a separate
  size/density control instead of many almost-identical view names. Remember the
  user's layout per resource context. Switching presentation retains the current
  query, selection, active record, meaningful scroll position and pending edits.
- Place a collapsible folder/category tree and breadcrumbs beside one attached
  search, filters, sort/direction and result-count row. Distinguish physical
  folders from logical categories. Expose descendant scope or depth only when
  it changes the visible result set, and make that scope clear.
- Cards show available previews, readable names, favorite state and the most
  useful metadata; use a stable placeholder when artwork is unavailable. Details
  List supports comparison of type, model family, version, source, size, storage
  and readiness where those facts exist. Unknown, attributed and verified values
  remain distinct. Keep full values accessible when labels are elided.
- Share discoverable item Actions and selection actions across presentations.
  Keep registration, moves, cache preparation, downloads, recovery and preset
  application in their explicit reviewed workflows. Browsing alone triggers no
  external download, filesystem organization or request-setting change.
- A failed folder registration must keep the checked files and type/family
  declarations in the same review, prevent reuse of the stale preview, and
  offer a visible recheck without requiring a saved draft. Recheck distinguishes
  changed or unavailable files as held; users explicitly uncheck or rescan
  them before submitting the remaining exact batch. Do not weaken the atomic
  registry transaction or silently register a compatible subset.
- Bound query and preview loading, cancel stale work, retain keyboard navigation
  and accessible names, and use the existing preview content controls. Verify
  both themes at supported 1080p with long names, absent artwork, empty results,
  large paged results, multiple selection and view-switch state preservation.

See the [accepted Models workflow](MODEL_RESOURCE_REGISTRY.md#accepted-scan-and-organization-workflow--2026-09-18)
for resource-specific delivery requirements. This direction does not assert that
all view modes or every preset importer is already implemented.

## Design from the user's job and authority

Start with the decision the user is making, the data authority that decision can change, and the consequence of the action. Introduce technical detail through those three things. Keep expert detail inspectable and searchable, but do not make unexplained implementation or model terminology the primary interface.

Apply the [product direction](ROADMAP.md#product-direction) across the whole
workflow: collect images, identify and describe them, organize/search by Tags
or Descriptions, build robust Image Knowledge, prepare selected training data,
set up training, and eventually generate or remix with preserved lineage.
Carry the exact selection, source identities, reviewed knowledge, and relevant
resources across handoffs. A stage's interface must describe its actual
implemented capability and provide a useful next step when a later adapter is
unavailable or still planned.

Keep ordinary work usable offline. Optional internet enrichment must explain
what information the user is requesting, its source, and whether the result is
current, cached/stale, or unavailable. Follow `OFF-01` and `PRIVACY.md` for
permitted queries and protected data; unavailable online sources must not
disable local identification, search, review, or preparation. Keep proposals
separate from confirmed Image Knowledge, and derive goal-specific training
captions without deleting valid source facts. Development-agent autonomy does
not replace application confirmation, scope, or recovery controls.

- Give one task one canonical workspace. Add a view or progressive-disclosure region when it clarifies a distinct relationship; do not duplicate the same controls, state, or editor in parallel sections.
- When a workspace contains several independent jobs or Save authorities, give
  them short, named destinations near the start of the page. Do not make users
  scroll past unrelated forms to discover a later task. Keep a task's controls,
  explanation, status, Save and recovery together; substantial details may
  scroll within that task while its action and feedback remain reachable.
  Search and contextual links must select the destination before focusing a
  field. Preserve pending drafts when switching destinations, and label shared
  versus independent Save scope. A disclosure is for meaningful optional
  detail inside a task, not a substitute for navigation or a button that hides
  only a redundant line or two.
- An explicit **View Details…** action shows its requested content immediately.
  Knowledge provenance uses a bounded, resizable, read-only viewer with scrolling
  and a direct Close action; do not hide the records behind a second disclosure.
- Place the primary **Save**, **Commit**, or **Apply** action at the bottom-right
  of the section or dialog content it commits, after the editable/review content.
  Keep it in a fixed action row outside scrolling results; secondary actions
  precede it. Keep group selection controls at the top-left of their group.
  Completing image Tag corrections automatically queues the existing read-only
  confirming audit, waits through other library work, and refreshes Dashboard
  only from the verified result. Keep remaining/held work actionable and show
  a clear all-current result plus separate recovery access when work is done.
- Rules & Automation owns rule browsing, search, and disabled history. Opening
  an existing conflict edits exactly that rule, with Save/Cancel outside a
  scrollable form. Explain each matching mode with a concrete example; disclose
  the actual editable unassigned-subject clues and blockers separately from
  exceptions that suppress a match. Use shared Tag chips and the Image Data
  palette for rule Tag lists, with staged multi-selection, direct removal,
  bounded rendering, drag/drop, and explicit include/exclude roles. Keep
  validated wildcard templates available through a labelled template view.

- Keep actions that operate on the current images, filter, or selection in
  Ingest, Dataset, or Review Center. Dashboard may host a compact **Guided
  workflows** section for genuinely library-wide wizards and guided reviews
  whose scope is chosen inside the wizard; it must not become a grid of ordinary
  page shortcuts. Rules & Automation owns reusable behavior, not those task UIs.
- Dashboard's leading library panel is **Library status**, not an unconditional
  recommendation. Name **Included libraries** as the state subject, report
  opening/checking, cached, unavailable, partial, or current state honestly,
  and place the contextual next-step button beside it when one exists. Reserve
  recommendation language for an actual optional next decision; a disabled
  **Opening Libraries…** control is activity context, not a recommendation.
- Dashboard may show one compact secondary **Setup needs attention** notice
  when a missing storage location blocks an ordinary workflow. State
  the consequence, omit configured paths, and route one **Review Setup…**
  action to the canonical Guided Setup locations step without scanning or
  changing files. Do not repeat a missing-library condition there when the
  leading **Library status** panel already owns that state and action; optional
  AI capabilities are not setup warnings.
- Guided review dialogs begin with the smallest useful setup state. Do not load
  or display image decisions, candidate tables, or large known-value lists until
  the user has built a queue and an item is active. Put a result count before
  the table it describes, and visually separate primary decisions from Undo,
  repair, editor, and navigation actions.
- When one canonical manager owns component install, repair, and uninstall,
  other inventories remain read-only and contextual shortcuts route into that
  manager with the relevant item focused. Do not retain selected-row buttons,
  double-click lifecycle actions, or unmeasured size columns in a diagnostic
  inventory after the canonical manager supersedes them.
- Use a tree when parentage, inheritance, or sibling order is the subject. Use a list or table for flat records, comparisons, rules, and settings. Use the shared gallery when the primary results are images. Use chips for compact, atomic relationships such as tags, filters, and membership.
- Prefer a stable list/detail or workspace/inspector layout. Keep scope and automation above the working set, immediate context beside it, and completion at the lower-right when that pattern applies.
- Reserve persistent buttons for primary page-wide or bulk actions. Put compatible secondary item actions in a shared **Actions** menu and right-click menu without making right-click the only discoverable path.
- Use a **Comfortable** default density. Routine buttons, fields, selectors, and
  navigation targets are normally 34–40 logical pixels high, with enough space
  to distinguish conceptual groups at a glance. **Compact** may be a remembered
  user preference and may remain the local treatment for attached gallery,
  paging, chip, and inline actions, but it must not be the default answer to a
  crowded page or make pointer and keyboard targets difficult to acquire.
- Prefer a consistent page anatomy: title plus concise current state and one
  visually dominant next action; an attached scope/search/filter/result row;
  the primary workspace with an adaptive inspector; and a contextual selection
  bar only while selection-scoped actions exist. Do not stack multiple detached
  toolbar rows or give several routine actions equal visual weight.
- Ingest and Dataset preparation stages use the shared assessed content state.
  A saved JSON record alone is not preparation progress: when both Tags and
  Descriptions have no saved or pending content and only missing-content issues
  remain, show **Unprepared**. Saved content, pending findings and diagnostics
  beyond missing Tags/Descriptions/rating stay **Partially Prepared** until ready.
  Missing useful Tags remain a blocking completeness gap, but their absence
  alone is an orange preparation need, not a red image-data problem. Reserve
  red for actual unreadable, contradictory, or other high-severity integrity
  findings. Pending source or AI facts still use Needs fact review.
  Keep unknown assessments checking, retain their background assessment route,
  and use the same classification for filters, counts and restored workflow state.
  This presentation does not change Image Knowledge or completeness authority.
  Dataset scans and selected-image inspection must project the same current
  readable TXT/Metadata findings before computing readiness. A stale saved
  candidate must not require clicking an image to retire it from the displayed
  assessment. Preserve findings from unreadable sources; never rewrite evidence
  or confirm facts to align the views. Keep source reads in the bounded worker,
  coalesce batch-triggered refreshes and reuse source/context-validated results
  after restart. Older saved-only projections require one corrective recheck.
- In Ingest, preparation remains the leading action for **Unprepared** and
  **Partially Prepared** images. Their move destinations live in the image
  keyboard-accessible image context menu, without a
  dedicated move row. The recovery row appears only when Undo is available.
  **Complete** requires an explicit selection,
  places the shared primary **Move to…** menu button at the lower-right of its
  action area, and presents **Re-run Preparation…** as an optional
  secondary refresh whose menu distinguishes reusable refreshes from deliberately
  forcing every AI scan.
- Ingest stage tabs own stage totals. Keep the exact preparation scope in the
  shared options summary, without repeating it in the Prepare button. The
  gallery summary owns the incoming total and adds a matching count when
  filters narrow the stage. Keep the selected count and **Select Page** count;
  **Select All** describes its exact cross-page scope in its tooltip and
  accessible description.
- Ingest and Dataset omit the duplicate selected-image **Actions** button.
  Their card context menus retain exact-selection editing, AI, Tag, move and
  export commands. Dataset's **Training** ribbon section owns training scope
  selection, **Resume Training Draft** and contextual **Review Caption Rules**.
  Its parallel **Generate** section offers an exact selected-image settings
  handoff or opens the canonical Generate workspace to start or resume a draft;
  a selection never implies pixel conditioning.
  Caption diagnostics are a contextual training step, not a default peer goal.
  Both entries retain the gallery, search and selection and reuse the canonical
  planners. The ribbon's Organize and Import groups own maintenance, recovery
  and evidence import; Training owns plan/draft/caption/concept support. Slim
  dividers separate planning, captions and concepts while keeping commands
  visible. Planning launchers replace their former large canvas panels;
  execution starts remain inside the existing planners. A context menu must preserve the captured
  image scope and the same readiness, preview and recovery guards.
- Complete-image Ingest summaries lead with a short completion status and next
  action. Use the shared collapsed **Readiness Details** disclosure for AI
  coverage, review basis, and separate destination/training checks; reset it
  when inspection changes. Complete requires useful confirmed Tags and at least one useful confirmed
  Description, in addition to the shared score and unresolved-issue checks.
  Missing or filler-only Descriptions remain Partially Prepared with an editor
  action; manual Move remains available through the existing Actions menu.
- In Dataset, preparation is likewise the primary stage-scoped action for
  **Unprepared** and **Partially Prepared**. Training TXT filters and
  selection-scoped export belong to **Complete**; leaving Complete resets any
  hidden projection filter so it cannot silently narrow an incomplete stage.
  A zero-result Dataset view distinguishes search/detail filtering from a
  qualified empty preparation stage. Clearing filters keeps the selected stage;
  an empty stage can offer one explicit populated-stage action based on current
  counts. Checking or unavailable libraries never imply that images are absent.
  Keep library scope, image selection and advanced filter controls intact.
- Keep common edit, review, repair, and completion actions visible in the normal
  interface. Double-click, Enter, hover, keyboard shortcuts, and right-click
  menus accelerate a visible route; they do not replace it. Use a scope-labelled
  **Actions** menu for compatible secondary commands and avoid generic **More**
  or **Extra Actions** labels when the action owner is not otherwise obvious.
- In the Descriptions tab, keep the empty pending section compact and give its
  unused space to confirmed prose. Group pending review controls in one wrapping
  action row and hide it when there are no findings. Show source-removal actions
  only for one selected finding with an exact matching live source. Apply the
  same per-source visibility to confirmed and pending Tags, hiding the empty
  pending source-action row; retain the
  existing source-only preview and Save boundaries. Keep global ignore management
  in Ignored when saved global ignores exist.
  Related Tags share the visible **Ignore Selected on This Image** action with
  incoming Tag findings, including mixed selections. Ignoring moves them out of
  Review Pending into Ignored; retain Save, Cancel, batch Undo, and Restore.
  Do not offer a cross-type Clear Confirmed Data reset in the footer. Use selected
  Tag removal and the focused character correction in their sections. Confirmed
  prose owns **Description Actions > Clear Descriptions…**, shown only with text,
  with a scope-specific confirmation and Cancel default. Use one native text Undo
  operation, expose **Undo Description Edit** when available, and preserve other
  facts, pending decisions, raw evidence and the Save boundary. Clearing tracked
  automatic identity wording follows the existing manual-edit autofill opt-out.
- In the universal image editor, retired Tags use a counted Image Knowledge
  notice and **Review Retired Tags…**. Show the recorded reason and replacement
  choices for incoming evidence as well as confirmed Tags. **Add Selected** on
  retired pending Tags opens this same review. Pending replacement also stages
  an image-local ignore of the old suggestion without erasing source evidence;
  **Ignore on This Image** is the pending-only alternative. Mixed reviewed
  additions retain one-step Undo. Unavailable sneaker choices use explicit
  create-or-select confirmation rather than silently inventing reusable Tags.
  Show these choices before restoration. **Replace Selected** and **Remove from Image**
  affect the current image on Save and support Undo; **Restore Globally…** names
  its separate immediate System Knowledge effect and confirmation. Missing
  alternatives route through the shared searchable Tag picker and explicit
  creation confirmation. Keep long reasons scrollable and choices unchecked.
  Disable identity repair during active preparation, then enable it when the
  refreshed image state is available. Preparation after staged edits still saves
  those decisions first.
- Let navigation, splitters, and inspectors adapt to the supported work area and
  remember deliberate user proportions. Navigation keeps text visible by
  default. A collapsed sidebar or inspector retains a clear expansion route,
  text-equivalent tooltip and accessible identity, current state, focus order,
  and the user's working context.
- The shared left navigation offers Expanded labels and Compact Icons across
  every top-level section. Keep its mode and expanded width machine-local and
  retain the selected section while changing modes. Legacy Hidden preferences
  open Compact Icons. Center a consistent palette-aware line icon within each
  compact row, with full section names in tooltips and accessible item text.
  Display Dashboard, Ingest, Dataset, Review Center, Tag Encyclopedia, Generate,
  Training, Rules & Automation, then Setup. Keep canonical page identities
  independent of this visual order so saved handoffs and unsaved-edit guards
  retain their destinations. Generate uses a creation wand with sparkles,
  visually distinct from Dataset's stacked image frames.
- Use one standalone icon toggle for navigation and matching right-pane toggles
  for Ingest and Dataset summaries, with keyboard access, current state and
  action tooltips. Keep the footer Libraries control as the Dataset library chooser.
- Ingest and Dataset each own a separate remembered summary visibility choice. At wide sizes, image selection updates the retained detail
  content without opening or closing the inspector, so gallery width and card
  flow change only after the explicit visibility action. At narrow sizes, keep
  gallery and detail as explicit full-width routes; selecting a card alone does
  not navigate away from the gallery. A loaded library with no images suppresses
  the inactive Dataset inspector; the remembered summary choice applies again
  once an image exists. Its empty state leads to Ingest and keeps the canonical
  library chooser secondary; checking or unavailable libraries show their own
  status and recovery action rather than claiming a confirmed empty inventory.
  Ingest without a configured incoming folder leads to the existing guarded
  folder editor, focused on image storage. Once a confirmed empty folder is
  ready, nearby file and folder actions lead to the existing Add Images preview;
  direct folder placement still needs the explicit Scan Again action.
- When a table supports row selection, a nearby bulk action defaults to the
  selected rows. Any broader current-filter or complete-result scope is an
  explicit choice with an exact count; filtering must not silently broaden a
  selected-row action into **All Visible** or **All Results**.
- Use concise Title Case names, normally one through four words. Put scope, impact, and exceptions in adjacent state, tooltips, previews, or confirmations rather than lengthening every control.
- Write the everyday interface in a calm, natural human voice. Names and buttons
  identify the action; an inline note is normally one short sentence about the
  immediate result or next step; a tooltip uses one or two sentences to explain
  what the control does or why it is unavailable. Do not expose roadmap,
  implementation, schema, transaction, authority, projection, stable-ID, or
  downstream terminology unless the person is inspecting that exact technical
  concept. Avoid sentence fragments assembled around controls, programmer
  plurals such as `image(s)`, vague alert headings when the exact problem is
  known, exhaustive lists of what will not change, and formal contract language
  that a product designer would not naturally say aloud.
- Wrap long plain-text widget tooltips to a compact 420 logical-pixel measure
  near the hover point, constrained to its screen. Preserve short native help,
  existing rich help, dismissal, duration, and the saved tooltip preference.
  Tag hover prioritizes exact Meaning & Usage and category identity; category
  descriptions remain in accessible detail and the Category workspace. Keep
  exact AI scan dates on the gallery history badge instead of repeating them
  on the whole card. Card hover states completion or a specific current finding,
  without numerical completeness boilerplate, whole-image review history,
  generic destination caveats or repeated interaction instructions. Keep actual
  safety findings and image context; retain scores in structured readiness
  detail. Normalize older cached generated copy when presenting it, without
  triggering library reads. Never shorten safety warnings or change stored knowledge.
- Use the application **Help → Help for Current Page** menu and **F1** for
  top-level workspace guidance; do not repeat Help in page headers. Retain a
  shared local Help action for dialogs and complex subsections with distinct
  guidance, especially where a modal dialog disables the main menu.
  Contextual Help starts with the user's goal and
  normal workflow, then explains states, safety, recovery, shortcuts, and
  technical detail as needed in a scrollable guide. Do not keep that complete
  guide permanently visible or duplicate it across notes and tooltips.
  Shared Help offers a topic picker when the rendered guide has multiple
  headings, plus literal in-guide search and visible match navigation. Keep the
  complete read-only text, fixed Close action, existing F1 entry and working
  selection/draft intact. Heading navigation uses rendered document positions,
  not separately authored anchors. Empty search does not reset the reading
  position; no-match feedback permits correction without dismissing the guide.
  Workspace guides live in `qt_app/help_content.py`; section owners coordinate
  changed labels, workflows, limitations and recovery with the Help owner using
  [Help maintenance](HELP_MAINTENANCE.md). Keep current scope, blockers, consent,
  save state and immediate consequences in the working screen. Move tutorials,
  examples and background explanations into the guide in the same milestone.
- The approved simplified-ribbon direction uses a slim command-tab strip and
  one compact row of commands, with consistent outline icons beside short
  labels. A bold workspace name leads the command row on the left, with a
  vertical separator before clickable commands. The ribbon identifies the
  active workspace; omit its repeated large
  page title and collapse the empty header row. Preserve contextual text,
  actions, footer feedback, accessible workspace names and Help identity. Use
  sparse semantic color and contextual image commands. Preserve stable
  group positions, visible action scope and existing confirmations. Replace
  existing command rows as workspaces adopt it; keep image search, filters and
  selection controls with their content. Primary workflow start/finish actions
  stay only on the canvas, near the top-left or lower-right as appropriate.
  The ribbon owns supporting commands/settings, with one primary home per
  command. Search, keyboard and context menus reuse original handlers or reveal
  the owning control; they do not introduce separate state or confirmation rules.
  Local fuzzy command/settings search ranks the current workspace first among
  comparable matches, shows destination paths and unavailable-state reasons,
  and tolerates conservative typos and explicit synonyms. Typing never changes
  settings, starts work, reads library content or builds an unopened workspace.
  Reveal hidden advanced controls through the same existing disclosures. Keep
  related settings together; reserve an Advanced section for a coherent group
  that benefits from separation, not an arbitrary collection of rare controls.
  `UX-01` owns implementation and the consolidated 1080p/discoverability review.
- Apply the same human-copy standard to changelogs, patch notes, and signed
  release notes. Lead each bullet with the user-visible result, use active voice,
  and keep it to the smallest useful explanation. Roadmap IDs, checkpoint
  history, test counts, implementation boundaries, and exhaustive invariants
  belong in engineering records unless they directly explain compatibility,
  safety, recovery, or a known limitation for the reader.
- Curate **What's New** as patch notes for available features and observable
  fixes, following [the release-writing rules](VERSIONING.md#writing-user-facing-patch-notes).
  Exclude internal-only work rather than merely rephrasing it in simpler words.
  Background work belongs only when its effect on the user's workflow is clear.
- Keep reusable behavior in **Rules & Automation** and machine prerequisites in
  Setup. A Setup handoff opens the exact responsible policy without starting
  work; it must not retain a second visible default. Contextual workflows may
  show and stage operation-specific choices, but bind their defaults to the same
  saved policy and qualify genuinely different triggers such as **During
  Prepare** and **After Library Checks**. Keep routine detail in tooltips and
  accessible descriptions, while authority-changing states such as one-model
  automatic confirmation remain visibly warned.
- Setup and Rules & Automation use the shared searchable section navigation.
  Keep one visible section list and at most one local detail-tab level. Search
  lists settings by their purpose and reveals the exact editor, including
  disclosed advanced controls, without rebuilding editors, clearing drafts or
  starting work. Do not retain a whole section whose only purpose is sending
  the user to another workspace. A small contextual prerequisite/policy link
  remains useful beside the setting or readiness summary it explains.
- **Setup → Libraries & Storage owns every persistent folder designation.**
  Reuse `FolderLocationsWidget` and the roles/adapters in
  `core/folder_locations.py`; contextual **Setup Folders…** actions open this
  same editor, including from modal workflows without discarding their drafts.
  Other workflows show saved locations read-only. New features must register
  their persistent folder role and Setup search target here rather than add a
  page-local folder preference. Preserve each store's validation, stale checks,
  recovery and exact identity; centralizing the UI does not merge authorities
  or move existing files. Image libraries retain their named-profile editor in
  this section. Verified training resources retain Trainer Setup's identity
  checks and are reachable here through **Training Resource Folders…**.
  Operation-specific import/export folders, model files, inspected folders and
  installation plans remain beside the explicit operation they describe.
  Backup mode stays in Rules & Automation; changing its folder does not change
  that mode. Resize thresholds/methods/permissions stay in resolution policy;
  changing an automatic destination disables that direction until reviewed
  again. Earlier version folders and recovery records remain in place.
  Model folder overrides use an editable **Model purpose / Family (optional) /
  Folder** table with Add, Browse and Remove actions. Keep one default model
  folder; resolve a matching purpose + family first, then purpose, then the
  default. An empty family means all families. Preserve exact saved role/family
  keys, reject duplicate rows and incomplete destinations, and stage edits until
  **Save Model Folders**. Do not require JSON editing. Managed analysis packs
  retain their own shared analysis-model root; a folder assignment does not
  establish compatibility or relocate installed resources.
- Setup owns libraries/storage, appearance/accessibility, installed models,
  runtime, components, startup/updates and support. Components & Downloads is
  independently discoverable from AI generation settings, with application and
  Metadata services, AI components, trainer readiness and offline transfer.
  Model memory/device choices belong beside model selection; expert text
  generation remains disclosed and benchmarks/comparisons belong in
  Performance & Quality. Training history remains in the primary Training workspace.
- Within **Rules & Automation**, distinguish reusable matching/projection
  **Rules**, **Reusable Tags**, and purpose-named policy destinations. Reviewed
  templates, Legacy Compatibility and Knowledge Packs remain separate local
  sections. Pack actions use the same reviewed import/export implementation;
  navigation never starts an import, export or template operation.
- A rule edit stays with its saved authority until a recoverable two-store
  conversion is available. Never delete the original before a replacement is
  durable. Type, match-source and result-template changes must explain a
  would-be authority move as soon as the draft implies it, with Save unavailable
  until the user returns to a same-authority draft. A held conversion leaves
  both stores and the editable draft intact; same-authority edits retain exact
  identity and verified-save recovery.
- Rules that combine or omit Tags for **Build training captions** change a
  named training projection, not the image-identification facts or reusable
  Tag identities. Any future cross-authority conversion must start from that
  user goal, show the before/after caption effect and the exact affected rule,
  and refuse missing or ambiguous reviewed Tags. Keep conflict-screening and
  evidence-rejection rules in their separate purposes; a generic type switch
  must not turn those decisions into caption rules implicitly.
- Expose AI Defaults, After Library Checks, Prepare Images and Tag Suggestions
  directly. Libraries & Evidence, Export Content, File Protection, Organization
  and Related Tags retain separate policy scopes. Export Content has an explicit
  Save; changing the independent File Protection mode saves immediately and says
  so beside the control. Cross-page handoffs select and
  focus the exact canonical control, including Prepare reuse/fingerprints,
  subfolder scope and category containers. Preserve each control's established
  immediate or staged save path; do not add a page-wide save authority.
- When an Ingest or Dataset preparation review needs a missing local AI model,
  Setup must open the existing Components choice even if no Tag model is yet
  enabled. That contextual entry leads with only the requested capability and
  its current state/action; one visible disclosure reveals the other component,
  offline-transfer and technical tools without losing the return. Ordinary
  direct Setup entry keeps the full component view. Keep a contextual Return to
  Preparation for the exact transient image scope and one-run choices. Returning
  reopens the canonical review with current
  scope/model evidence and a separate Start; changed scope holds the return.
  Before leaving Setup, check retained selected-image availability in a
  cancellable background step. If a source is unavailable, keep the return
  and one-run choices in Setup, name the restore-or-refresh route beside the
  Return action, and do not show a misleading fresh review or start image work.
  This availability check is not a substitute for the later exact source and
  evidence guards at Start.
  Neither opening Setup nor returning starts acquisition or image work.
- If an already-started Ingest or Dataset preparation hits a native AI Tag
  runtime load failure, show any partial result before a direct focused AI Tag
  Setup choice. Keep the accepted images and one-run choices only for an
  in-session guarded return to a fresh review; never auto-retry. Native Check
  Runtime and Repair use the existing component manager. If a restart is
  needed, say that the transient return will not survive it and direct the
  user to select images and review preparation again.
- AI defaults, Tag suggestions, after-check AI and Prepare retain one staged
  **Save AI / Prepare Defaults** boundary with a visible scope note and fixed
  status/Save row. Organization keeps its existing shared staged save across
  Routes & Filenames and Category Containers. Switching sections keeps drafts.
  The canonical During Prepare evidence-read default is distinct from evidence
  intake during ordinary library checks, and uses the shared Prepare setting.
- AI Defaults exposes the shared **Ignored Descriptions** manager. Its empty
  state works without opening an image; explicit restoration uses the current
  normalized global exclusions, preserves other entries and rolls back the
  in-memory policy on verified-save failure. Image-context shortcuts open the
  same manager; no image fact or raw source evidence is removed or rewritten.
- Prepare exposes reusable fingerprint and AI reuse-age defaults, with an
  explicit 30-day definition for Months. Ingest, Dataset, and the Image Data
  editor use the shared preparation form and honor its fingerprint choice for
  the exact submitted scope. Fingerprinting is independent of Ingest-only
  duplicate comparison and uses canonical library identities in Dataset.
  Cache-only completion/cancellation does not publish image-data changes.
- The shared Prepare Images review uses named Preparation Steps and Duplicates
  destinations instead of stacking the optional duplicate check below the
  preparation form. Switching retains both sets of one-run choices. A compact
  duplicate summary, Save Defaults choice, Preview Impact and Start remain
  outside either destination's scroll. Fingerprint creation applies to the
  selected images and may become a default; Ingest's cross-library comparison
  remains opt-in, run-only and requires its separate review before preparation.
- Present plain-string `{name}` lists as **Legacy wildcard compatibility**, not
  as confirmed Tags or typed modifier authority. Show their exact rule/template
  consumers and read-only identity audit beside them. Keep stable anchors,
  typed modifier values, reviewed selection, version, and policy operations in
  a separate **Reviewed reusable Tag templates** group. Until an explicit
  preview proves before/after rule parity and recovery, never silently convert,
  rename, delete, or reinterpret a compatibility list.
- A legacy compatibility preview must keep the current strings visible beside
  any proposed companion stable IDs, name every active consumer rule, show
  deterministic before/after lexical projection, and hold incomplete or bounded
  evidence. A held report offers **Close** only. A fully resolved scoped family
  may offer **Apply Stable Bindings…** as a separately confirmed transaction;
  it must rerun the current plan, reject changed rules/Tag/category authority,
  retain the exact lexical list for old readers, save only versioned companion
  metadata in one verified user-layer write, and expose durable recovery and
  exact undo without changing Tags or Image Knowledge.
- A complete unscoped family of unique live stable Tags requires a separate
  per-value meaning decision before it can become ready. Show every lexical
  value, canonical/declared-alias identity basis, stable Tag ID, and current
  consumer example; require each row to be confirmed as the same reusable Tag
  identity across those consumers. Partial confirmation, no consumers,
  collisions, tombstones, missing identities, or changed/bounded evidence stays
  held. A complete review records `stable_tag_identity` authority and the exact
  reviewed consumers before using the same companion save/recovery contract.
- A legacy list that remains lexical requires **Decide Authority…**, an all-row
  value review, the exact consumer inventory, a specific rationale, and an
  explicit confirmation. **Retain as a distinct lexical wildcard type** records
  versioned `legacy_lexical_wildcard` authority without changing its strings or
  rules. **Retire this unused legacy list** appears only with no current
  consumer and suppresses the effective default/user values without deleting
  shipped defaults. Both decisions revalidate current rules, values, Tags, and
  Categories; preserve unknown fields; use one verified user-layer transaction;
  and share durable restart recovery and exact undo. Tags and Image Knowledge
  are never changed by this decision.
- Reusable Tag-family discovery belongs beside **Reusable values** in **Rules &
  Automation**. Its report-first state runs in the background with bounded
  progress and cancellation, pages family and exact-record results, shows
  stable anchor, modifier dimension, token order, category boundary, and every
  authority hold. Only a ready row enables **Preview Ready Family…**; that
  handoff rebuilds current authority in a cancellable worker, rejects stale
  discovery state, and pages every retained reviewed-value outcome. **Approve
  Template…** is a separately confirmed configuration write: it repeats the
  current preview before saving one disabled versioned template and exposes the
  recovery backup in status. Ready rows have explicit checkboxes; the bounded
  model retains stable selections across pages, the bulk control includes
  unloaded rows up to the visible 1,000-result per-plan limit, and held rows
  remain unselectable. Approval stores this scope for later planning but adds no
  creation control. Exact names and declared
  Other Names are candidate evidence only; opening or closing either report
  without approval changes no System Knowledge, Image Knowledge, rule, TXT,
  Metadata, pixel, or location.
- **Build Reusable Tags…** uses only searchable stable Tag chips, typed reviewed
  wildcard selectors, and punctuation separators. Move, Repeat, Required,
  include/exclude, and exact-combination controls are explicit keyboard-focusable
  actions; the complete subset expansion runs in a cancellable worker and uses a
  paged result model. Saved rows expose **Edit Template…**, **Preview Organization
  Plan…**, **Create and Add Projection Rule…**, **Review Policies…**, and **Run
  Reviewed Generation…** only at their valid authority boundaries. Exact
  Category Base approval, final transaction confirmation, per-template
  generation, and per-template association suggestions are separate decisions;
  every confirmation repeats the System Knowledge, Image Knowledge, file, and
  external-write effects or non-effects. The supported 1080p dialogs scroll or
  page rather than widening or materializing the complete Cartesian product.
- Describe an optional multi-setting shortcut as a **preset**, not as the
  current saved mode or starting point. If it only updates pending controls,
  label the action **Stage** and keep the separate durable **Save** boundary
  explicit. Status summaries distinguish installed files from enabled or
  selected behavior and do not duplicate immediately adjacent canonical tabs
  as navigation buttons.
- Reuse established product terms exactly: Image Knowledge, System Knowledge,
  Metadata, Tags, Descriptions, AI Tags, AI Descriptions, evidence confidence,
  automation confidence, and Image Knowledge completeness. In visible UI,
  **Tags** and **Descriptions** name stored or reviewed image data; use **AI
  Tags** and **AI Descriptions** only when models generate it or when identifying
  generated evidence. Reserve **SDXL Tags**, **Plain Language Descriptions**,
  `sdxl_tags`, and `plain_language` for technical contracts, compatibility,
  diagnostics, or schema detail where the distinction must be explicit.
- Name adjacent-data direction explicitly: **Export Training TXT**, **Back Up
  Tags to Metadata**, and **Import External Evidence**. Do not call these
  opposite operations a generic sync. App-written TXT is selective training
  output; managed Metadata tags are a loss-aware portable backup of confirmed
  tags; external changes are evidence until reviewed. Evidence import freezes
  its exact selected/filter/folder scope plus Dataset named/all-library or
  Ingest all-incoming scope, separates TXT and Metadata sources, and previews
  missing/changed versus deliberate reread-all work before submission. An empty
  selection never silently becomes the whole inventory. Availability and
  freshness checks remain backgrounded, and the job never piggybacks unrelated
  AI work. A rebuilt exact preview exposes current durable checkpoints and
  remaining source reads, names the action **Resume External Evidence**, and
  reuses work only while selected source, image, Image Knowledge, options, and
  automation-rule fingerprints still match. Ingest and Dataset use one bounded
  completion report for reused, reread, recovered, unchanged, known Tag,
  unknown Tag, ambiguous, conflicted, Description, skipped, and failed outcomes;
  long totals belong in that report rather than an expanding page header.
- Do not combine Training TXT and image Metadata output as target checkboxes
  inside a generic outward action. Their ordinary entry points, previews,
  submissions, completion reports, retries, and recovery identities remain
  separate. A deliberately invoked guide may compose them while preserving
  those boundaries.
- When a person explicitly says one external value is wrong, distinguish
  **Not on This Image** from **Remove from Training TXT…** and **Remove from
  Metadata…**. The first changes the reviewed Image Knowledge/evidence decision;
  the latter two open an exact prefilled Dataset preview that can modify only
  the named file, field, and value through the configured backup, stale-check,
  read-back, journal, and recovery boundary. Do not let a generic Ignore action
  silently rewrite a file, and do not let a source-only correction silently
  delete a separately confirmed Image Knowledge fact or raw generator payload.
- Keep **Image Knowledge completeness**, profile-specific **Training Export
  Health**, and container-specific **Metadata Backup Health** visually and
  semantically distinct. Missing optional output is not missing image truth.
- Keep Dataset's selected-image Training inspector summary-first. Show the
  selected profile name/version, emitted/combined/omitted counts, current
  Training Export Health label, and exact export-preview direction in the
  default view. Preserve the complete per-fact projection audit behind one
  count-bearing keyboard-accessible disclosure that is collapsed by default;
  do not repeat the complete generated caption or Summary-tab image facts.
- Dataset's Summary groups the cached Image Knowledge state, confirmed Tags,
  Descriptions, Characters and source availability. Missing assessment stays
  pending; fact counts never imply completeness. Bound default previews by
  both count and text length, reveal full exact facts in scrollable disclosures,
  and collapse Source Details by default. Keep one nearby canonical edit route.
  Loading, held and error states clear prior-image content and edit actions.
- Training goal setup explicitly distinguishes Selected Images from Matching
  Results with exact counts across pages. Freeze ordered stable identities
  after the choice, validate library/query/scope before handoff and delivery,
  and preserve the search and selection. Resuming a draft uses its saved exact
  identities, without expanding a live query or creating a second scope store.
- After a saved-draft package preview is cancelled or fails before writing,
  Training offers one contextual retry beside its status. Retain the exact
  draft and destination choice only while that saved item and candidate plan
  remain selected. Retry rechecks draft identity, sources, destination and
  write policy through the canonical preview; it never silently builds. A
  replacement selection or shutdown clears this transient intent, while an
  interrupted publication remains with the separate recovery-receipt route.
- Dataset **Training** owns **Training Collections** and **Add to Collection**.
  Create a collection, add an exact right-click image selection, then **Build
  Training Data** from the collection's full membership. Creation remains
  available without selected images. Collections may overlap and support large
  training goals; each plan separately chooses its goal, model/profile and output
  kind. Existing trainer capability checks still govern executable support.
  A one-image collection can be reviewed with an advisory; it is not the primary
  training route. Internal concept IDs remain stable for existing saved data.
- Optional automatic membership uses explicitly chosen named libraries and
  confirmed tags or reviewed description words/phrases. All/any applies to each
  positive term; any exclusion overrides automatic inclusion. Preview before
  saving rules. Refresh on collection opening/reload and before building training
  data, off the UI thread. Incomplete or stale evidence retains saved membership
  and blocks training handoff until retry succeeds. Manual members stay included.
- Removing a member records a collection-local ignored identity so matching
  rules cannot re-add it. **Ignored Images** is paged, supports the shared protected
  image viewer and **Restore to Collection**, and does not delete source images
  or alter Image Knowledge or another collection. Restore verifies exact bytes
  and creates manual membership. Disabling rules retains current membership and
  ignored images. Keep writes revision-checked and recoverable, and hashing off
  the UI thread. Missing/replaced members require review, without substitutions.
  Training freezes the collection ID/fingerprint and exact source identities into
  the existing planner; later collection edits leave that plan and package unchanged.
- Training captions describe existing images for learning; generation prompts
  specify desired new images. Keep both derived requests separate from confirmed
  Image Knowledge. **Generate with this model** from a verified registered training
  result opens the shared generation planner with the exact typed resource and
  lineage. A LoRA stays a LoRA, never a checkpoint; unsupported live resources
  remain available for manual export, and training completion never submits a job.

## Contextual history and version restoration

The primary Training workspace presents **Prepare → Run → Evaluate**. Dataset
owns collection membership; Training retains selected collections, saved drafts
and open reviews across stage changes. Run History reopens exact SDXL, Anima and
held-out validation reviews through their original service and byte checks;
history entries are navigation pointers, never launch or registration authority.
Anima's exact-run dialog separates local trainer paths, reviewed package settings,
and model preparation into named tasks. The fixed readiness and run actions retain
one authority across them; a protected incomplete preparation selects its recovery
task so Retry and Discard are visible without searching below unrelated fields.
Local Setup leads with the reviewed trainer choice and the current run destination;
manual software folders are one disclosure away. A missing saved selection opens
canonical Trainer Setup with an explicit return to the unchanged Anima review,
without implicitly loading a trainer, preparing a run, or changing the run name.
Check Readiness becomes available only after the local folder request and run
name are complete; its unavailable tooltip names the saved or manual setup path.
Training Settings leads with the two adjustable run options; fixed values from
the reviewed package remain one explicit details action away, not mixed with
editable fields.
When no collection exists, the Prepare empty state places the Dataset collection
handoff beside its explanation instead of making the user find a distant action.
Older Anima/validation reviews can be imported explicitly without scanning folders.
Run metadata uses bounded search, favorites/status filters and normal extended
selection. Comparisons lead with readable settings and outcomes; raw JSON is
advanced detail. Guard unsaved names, notes, favorites and observations before
selection, reload or close, including application exit; failed saves keep edits.
Visual evaluation freezes explicitly selected Generate settings and fixed
prompts/seeds. Missing samples reopen deterministic groups of at most 32 in the
existing Generation queue, with separate readiness review and explicit start.
Evaluate's Set Up Template action opens the canonical Generate request editor
and steps its own review aside. Generate shows a contextual Return to Training
Comparison action; returning never adopts, saves or submits. Evaluation then
requires Use Reviewed Generate Settings to fork a fixed template. Closing
Generate before save instead restores Evaluation with a fresh reopen action. Before a
comparison is saved or opened, result previews and observation controls stay
hidden rather than presenting empty expert-only space.
After save or reopen, the creation-only template controls, including Set Up
Template in Generate, are hidden; a saved comparison remains frozen. Open Another
Comparison switches saved records, while Review Selected Image in Generate and
the missing-sample queue retain their separate reviewed Generate paths. A
Generate return or close after save describes those applicable actions rather
than asking the user to adopt or save through hidden controls.
Until a verified image exists, show the missing-result next step instead of two
empty preview panes or disabled personal-observation controls. Reveal comparison
previews when results become verified and observation editing for a selected
verified result. The per-image Generate action appears only after selecting a row.
Pending/uncertain work is retained rather than recreated. Measured trials,
held-out numerical validation and personal visual observations remain distinct.

Planned `HIST-01` and the `EDIT-01` image-version integration follow the
[History & Versions contract](HISTORY_AND_VERSIONS.md). Replace blind saved-
operation Undo buttons, menus and shortcuts with one contextual History &
Versions surface or an exact named restore preview; merely adding a browser
beside ambiguous Undo controls does not satisfy the change. Existing references
to saved Undo elsewhere in this contract describe recovery capability to retain
through that migration, not an exception to this planned replacement.

Open with visible workspace, library, selected-item and category scope. Changes
explain operations; Versions show recorded states. Compare historical, current
and proposed values, let users select exact valid data units/items, and explain
dependencies, later-edit conflicts, unavailable payloads and unaffected data
before Restore Selected Data or Restore Complete Version. A scope change must
not change the restore target implicitly. Distinguish pending drafts from saved
versions; retain native text and clearly scoped unsaved-editor Undo/Redo.

For image versions reuse thumbnails, content-safety controls and side-by-side
comparison with optional overlay. Show date/reason, dimensions, format and size;
offer Restore This Version or Create Separate Image from This Version. Explain
pixel, knowledge, Metadata and companion effects, including cases that cannot
be separated. Protect current state and make the restoration another version.
Setup owns storage configuration; the shared manager exposes disk use, retention,
missing backups and exact cleanup scope. Use bounded background paging/diffs and
supported-1080p keyboard/accessibility behavior. History launchers use the owning
workspace ribbon/context menu; restore decisions and recovery remain beside the
selected version/results. No second backup gallery or page-local restore engine.

## Ribbon command placement and reuse

Every new or substantially changed UI must classify its commands before adding
buttons. Reuse the shared ribbon when several distinct groups of supporting
commands compete with the workspace content. A short form, picker, staged
editor or sequential confirmation usually needs local controls or one small
context menu. Button count alone does not justify a ribbon.

| Kind of control | Required home |
| --- | --- |
| Workspace navigation, discovery, import/export previews, planning launchers, history loading and supporting tools | Named groups in the owning workspace ribbon |
| Image/model search, filters, selected identity, counts, field values and local detail tabs | Beside the content they describe |
| Preview, Save, Apply, Create, registration, provider query/consent, result acceptance and Ingest handoff | Beside the exact transaction and its scope |
| Progress, cancellation, recovery, Undo and Restore | Beside the active operation or affected results; never hidden by a ribbon section change |
| Persistent folders and settings | Their canonical editor; the ribbon may open that editor while preserving drafts |

**One navigation hierarchy.** A complex window may use its ribbon sections to
select content panes. Replace the former top-level tab strip and scattered
supporting rows; do not stack two controls for the same navigation. Local
detail tabs such as model Notes and Locations & Lineage may remain. Preserve
the selected model/images and pending edits when switching sections. Remove
empty groups or launcher-only settings sections after moving their commands.
An operation-specific result pane must describe its own results, including a
clear empty state, instead of reusing unrelated settings as its backdrop.

**Shared implementation.** `qt_app/command_bar.py` owns `CommandBar`,
`UiCommand`, `bind_source`, `CommandSearchDialog` and
`DialogCommandController`. The main shell registers through
`workspace_commands.py` / `secondary_workspace_commands.py`. Complex dialogs
use their own `DialogCommandController`, ordered groups and section callback;
they must not dispatch through the obscured main window. Reuse shared outline
icons, short labels, theme tokens, keyboard access and named overflow. Keep
the slim tab strip and one command row; omit an empty command row. Give every
moved command one visible home and retire the original row without destroying
the source control or its existing handler.

**Authority and availability.** Bind existing controls/actions; do not create
parallel settings, selection, confirmation or job state. Reparented controls
must retain their original ancestor's enabled-state gate as well as explicit
source availability. The dialog remains responsible for busy/navigation locks
and visible cancellation. Recheck availability at invocation, including from
overflow and search. Dynamically rebuilt menus must resolve current original
actions when opened; never retain stale actions or reconstruct write callbacks.

**Search.** Main-window search uses the existing command/settings registry.
Dialog search contains only that dialog's registered section/command labels
and keywords. Typing never switches sections, queries content, sends a provider
request or starts work. Activating a dialog search result reveals its section
and command; the user then explicitly invokes it with the relevant content in
view. While idle, search can reveal an unavailable command and its prerequisite;
revealing never enables or executes it. Consent, acquisition previews, execution
and recovery remain separate.

**Required UI evidence.** Record the command-to-home map and check one dispatch,
disabled/busy states, section/content agreement, selection/draft preservation,
dynamic menu freshness, local search without side effects and narrow overflow.
Review affected 1080p populated/empty/results states in light and dark or
color-blind themes. Include cancellation while viewing provider/results panes.
Use the seven-page smoke gate when shell registration or shared chrome changes;
follow the execution policy for additional gates. The current examples and
verification ledger are in [UI command surface review](UI_COMMAND_SURFACE_REVIEW.md).

## Readiness, confidence, and training-validity language

`TRN-05` Caption Review is a read-only tab in the existing frozen training
candidate review. It formats only the selected candidate, names the actual
goal/profile and declared target, and uses the package renderer for intended
caption text. Source facts and owner-scoped projection decisions remain
separate; show exact treatment, output, reason and supporting relationship.
Keep goal questions distinct from detected findings and character counts
distinct from unavailable model-token measurement. Source inspection uses
the existing canonical editor; projection omissions do not imply source
corrections. Reuse the protected image preview through Show Image. Page exact
text at 4,096 characters and facts at 50 rows; full context remains accessible.
Selection/plan changes refresh the view, and stale, busy or empty states clear
all previous-image text and actions. A cancelled plan names its processed-only
scope. No utility score, new persistence or source/apply authority is introduced.

Do not use one shared green/orange score to answer several different questions.
Cards, filters, inspectors, batch scopes, and completion reports must qualify the
state they present and preserve the following boundaries:

- **Image Knowledge completeness** answers whether the authoritative confirmed
  facts are sufficiently complete, internally consistent, and free of
  actionable unresolved review work. A saved human-review status is a stronger
  provenance claim: its absence alone does not block local organization, and
  automation-ready must never be presented as human-reviewed. Named-library
  moves, including cloud/shared destinations, do not require that marker. Do
  not offer a whole-image **Mark Reviewed** action in ordinary Ingest or Dataset
  readiness and correction flows; exact-image correction remains visible without
  claiming human review. Retain older saved review status as provenance, and
  decide any future external-sharing attestation in that explicit workflow.
  The completeness score's contextual tag and sentence targets are soft saturation points; falling one
  item short cannot independently force **Incomplete** or replace the calculated
  score with zero. Use labels such as **Image Knowledge complete**, **Needs fact
  review**, **Image Knowledge incomplete**, and **Image data problem** rather
  than unqualified **Ready / high confidence**.
  The score and workflow state must share canonical/stored Tag identities and
  source-specific finding decisions. Anonymous subject slots are valid owners
  of visible facts; clearing an identity must not require inventing a role or
  name. Dataset Summary, Issues and review rows use the same fresh source
  snapshot after selection/Save, with background work and stale guards. Keep
  unreadable/unknown-source findings pending; changed source fingerprints can
  reopen edited wording. Older card calculations cannot replace a fresh
  selected-image assessment or discard its separate output-health fields.
- **Selected-profile readiness** answers whether the current image is eligible
  under one named/versioned projection and produces a non-empty exact caption.
  This is not the same as whether a TXT has been written. **Training Export
  Health** separately reports missing, stale/different-profile,
  unreproducible/unverified, or current output.
- **Training goal/dataset readiness** answers whether this image is useful in a
  stated goal, target-model, caption-strategy, and dataset context. It must name
  blocking requirements, measurable cautions, and recommendations—including
  balance, diversity, duplicates, correlations, resolution/crop suitability,
  and supported technical-quality signals—rather than hide them in one score.
- Caption variants are named training-projection artifacts, not additional
  confirmed Descriptions. When a target adapter supports variant selection,
  preview each exact factually equivalent caption and the one-at-a-time
  selection policy, fixed trigger/class terms, tokenizer effect, seed/frequency,
  and effective image weighting. Never concatenate redundant alternatives or
  write a trainer-specific variant set back into Image Knowledge; retain one
  canonical nonredundant fallback and require `TRN-02` evidence before treating
  paraphrase rotation as a recommended default.
- **AI coverage** reports typed SDXL Tag and Plain Language runs independently,
  including Not Run, current, stale, incomplete/failed, and review-pending where
  applicable. A selected automation policy may schedule missing or stale work,
  but missing AI history does not invalidate manually confirmed facts, and a
  completed run does not prove high image, caption, or evidence quality.
- Reserve **confidence** for the exact evidence or automation estimate that owns
  it. Show its source/model, scope, calibration or threshold where known, and
  review consequence. Never derive “high confidence” from completeness,
  reviewed status, an AI run merely completing, current TXT, or pixel count.
- Combined preparation/reporting may summarize all states, but it must retain
  their names and independent filters. A direct action must say which state it
  repairs—**Review Image Knowledge**, **Run AI**, **Review Exact Training
  Projection**, **Export Training TXT**, **Review Resolution**, or a future
  **Review Technical Quality**—and what it will write or leave unchanged.

Successful single-image **Prepare** runs (completed or already current) finish
without opening the results dialog, including **Prepare Image** in the editor.
Reuse the page status and editor evidence refresh; pending findings remain
available through the existing image review surface. Batches, cancellation,
partial results, conflicts, failures, and recovery still show the bounded result
dialog. This reduces interruptions without changing evidence, review authority,
or journal recovery (AUT-05 / BUG-137).

A completed unified **Prepare** run retains its exact operation scope and
per-image outcomes rather than collapsing them into a banner. When unresolved
paths remain, one contextual **Review Remaining Images** result action opens
those exact paths in the existing universal-editor queue. Re-evaluate each image
after a saved decision, synchronize result/action/queue counts, and keep a
deliberate deferral visibly unresolved. Inventory-wide state filters do not
replace the operation result. This handoff must not restore a permanent
duplicate **Review Data...** button or create another editor. Resolved
`BUG-137` restores this completion handoff against completed `AUT-05`.

Preparation planning must distinguish a full-scope benchmark upper bound from
an exact remaining-work prediction. Name the selected AI pass types and counts,
show any already-observed Tag and Description coverage separately, and disclose
the exact image/model/revision/prompt/settings/age reuse rule plus the effect of
**Force all scans**. Prior coverage alone is not proof that a result is current;
only call a number remaining work after an exact freshness preflight.

Resolved `BUG-136` enforces this shared-state vocabulary. `TRN-01` owns the
later goal- and dataset-conditional layer; it must reuse rather than
rename the Image Knowledge, selected-profile, output-health, AI-coverage, and
resolution/quality inputs.

## Model relationships explicitly

Nested and relational interfaces must not rely on display text, row position, color, or widget identity as data authority.

- Store and operate on stable IDs. Preserve those IDs through search, filtering, reordering, refresh, undo/redo, import/export, and save.
- A verified duplicate Tag merge retains survivor and donor IDs plus cached
  pre-merge names for affected-image refresh. Reuse the adopted Category
  Workspace and preserve unrelated image status. Unavailable or stale cache
  evidence keeps conservative recovery.
- A normalized canonical Tag name or alias resolves to one live stable identity.
  When an entered alias is already claimed, show both Tags and offer explicit
  **Inspect Both**, recoverable **Merge Tags**, or atomic **Move Alias** paths;
  never silently choose, overwrite, or retain the alias on both records. State
  which stable identities, relationships, image compatibility references, and
  recovery records each action preserves or changes.
- Name each relationship by meaning. Semantic parentage, direct membership, output order, aliases, evidence, character identity, character source, and provenance are separate relationships even when one screen shows several of them.
- Treat confirmed Character Identity, Character Source, and Character Outfit
  Tags plus their reviewed reusable System Knowledge links as the ordinary
  per-image character fact authority. A `CharacterAnnotation` is retained only
  as exceptional ownership/role context or compatibility data; never require a
  second singleton identity/outfit choice, create an owner from tag order, or
  rewrite that context during an unrelated save.
- Use the concise relationship terms **Other Names**, **Allowed Details**,
  **Broader Tag**, **Also Means**, **Usually Related**, **Contrary Values**,
  **Applies To**, **Context**, and **Training Output**. Keep internal terms such
  as facet, cardinality, entailment, and graph traversal in advanced detail or
  Help. Give each visible control a one-sentence tooltip and matching accessible
  description that states its consequence.
- Distinguish direct, inherited, derived, suggested, reviewed, and confirmed values. Show why a value is present, where it came from, and what changing it affects.
- In the image editor, a confirmed character is already recognized. Show exact
  remaining suggested Tag names and roles instead of implying a second identity
  confirmation. The approved automatic source/description defaults have separate
  per-image controls, disclose their staged additions, and preserve removals,
  edited prose and Undo across save/reopen through the shared core policy.
  **Clear Character Identity** appears only inside Characters when current Tags,
  Descriptions or named associations contain identity/source data it can clear.
  Omit the redundant **Edit Character Tags** navigation button; the Image
  Knowledge tab already provides that editor. Clearing is one staged correction across Tags,
  Descriptions and named associations. Keep appearance/outfit facts and raw
  evidence, open the cleaned Descriptions for review, report whole-sentence
  removals where safe neutral wording is unavailable, and offer one combined
  Undo. Save preserves the per-image rejection and automatic-addition override.
  Do not guess generic/ambiguous name aliases or leave broken sentence fragments.
- Preserve field-level source and authority. External, AI, community, filename, folder, or gallery evidence must never silently become confirmed per-image knowledge.
- Do not confuse caption redundancy with Image Knowledge redundancy. Preserve
  every separately meaningful valid confirmed association needed for robust
  search, filtering, sorting, relationship suggestions, conflict review, and
  future projections. Exact duplicates and declared aliases may share one
  stable identity; a training profile may combine or omit valid broad, specific,
  component, and combined facts only in its derived output.
- Keep nested groups structural and chips atomic. A chip may show category color or provenance, but category membership and hierarchy live in the shared model rather than being encoded in chip nesting.
- Category membership is organization and presentation only. It must never, by
  itself, establish Tag identity, semantic implication, compatibility,
  ownership, image context, or confirmed presence. Follow only the explicit
  typed relationship when a category supplies a reviewed base or modifier
  policy.
- Inheritance is the default where the model supports it. A child may inherit order and presentation color from its parent; an explicit child override must be visible, reversible, and preserved. Derived lighter-by-depth colors are presentation, remain bounded and readable, and never replace a text label.
- Custom chip accent, border, background, and text colors are presentation only.
  They must not replace textual or accessible category, sensitivity, confidence,
  selection, focus, or workflow state. Keep user styling inside the chip and
  reserve an independent outer indicator for application state; high-contrast
  safety may override an unreadable preference visibly rather than rendering it.
- Relative ordering is a neighbor relationship presented through moving or dragging items before one another. Stored numeric priorities are a compatibility detail, not the primary interaction.
- Future Learning Library references use stable topic IDs. Prefer a contextual link over copying long explanations into each workspace, while keeping the current state and consequence visible without opening Help.

## Search, scale, and continuity

After a recovered exact Tag decision failure, Review retains the submitted
outcome/category/known-Tag choice only for the identical pending selection and
unchanged freshly loaded references. Missing or changed references require an
explicit new selection, never Uncategorized or the first known Tag. A deliberate
retry builds a fresh request and repeats Other Name preflight; restored controls
are not evidence of a saved decision or recovery completion.

Remembering discovered Tag names retains the chosen categories through the
Review Center handoff. Fresh automatic meaning suggestions cannot replace a
saved category. Reload after this bounded vocabulary save uses verified indexed
name matches plus stable dependencies; unavailable coverage or unrelated
changed authority retains the broader recovery path. Review remains explicit.

Design against realistic breadth and depth, not only small fixtures.

Dataset's normalized search view is a disposable in-memory projection of its
current saved index. Query work runs through the shared coordinator; the Qt
gallery receives only its bounded page. Bind accepted results to the exact
query, library inventory and source revision. A pending, cancelled, failed or
superseded query must not attach its new filter label to an old matching-result
action scope. Retain the existing explicit selection and action preflights.
When startup or another operation prevents a full-filter image-status check,
retain one pending request and retry after the shared coordinator is idle.
Revalidate its query, library, source and selection before reading status;
waiting must not repeatedly read the index or probe the whole deferred scope.
Keep the existing exclusive classification boundary. Empty galleries disclose
searching, waiting or retry state until a current result proves no matches;
cancellation, failure and shutdown must not leave an automatic retry running.
After inventory validation, cancelling the remaining library check preserves
only proven-readable images for browsing. All writes remain held until Resume;
unvalidated images remain held for reads too. Known filter results can remain
visible while unclassified counts say paused, and cancellation must not launch
new Ingest or derived-result scans.
Ingest reuses its ordered stage/state groups and counts until inventory,
attention or saved image state changes. Content ratings still protect previews
without removing images from search, paging or selection.
Changing an Ingest stage or detail filter joins an existing classification of
the same images; only newly missing paths queue behind it. Keep exact authority
invalidation separate from discovery, and preserve stable results before any
required followup. Review Apply exposes busy state before verified transaction
work starts off-thread and adopts its result on the GUI thread.

- Disclose exact matching, shown, selected, and total counts. A bound, page, or fetch limit must never look like the complete result set.
- Keep search and filters scoped and explain what they include. Context galleries must state whether they show direct matches, descendants, aliases, or another relationship.
- A search that spans Tags and Descriptions must retain their separate typed
  fields and authority. A prose match may select an image, but it must never
  become tag evidence or enter tag-only automation, ordering, or relationships.
- Preserve selection by stable ID when the view refreshes. If a selected record falls outside a presentation bound, keep it reachable or explain why it is not shown.
- Keep query, filter, expansion, selection, and back-navigation context stable while the user inspects related records.
- Cross-workspace handoffs use a stable destination/action ID and a typed scope,
  not tab indexes, display labels, or copied controls. Prefill the exact current
  selection/filter/rule where still valid, show the consequence before any job
  starts, preserve a return trail, and restore the originating selection and
  scroll/query context. A stale or unavailable scope must explain what changed;
  it must never broaden silently to the whole library or execute on navigation.
- Do not create one widget per record for collections that can contain thousands of images or tags. Use model/view controls, paging, bounded rendering, caching, and background work after measuring the relevant path.
- Keep rebuildable evidence indexes machine-local, normalized by stable query
  identity, and generation-keyed to the same transaction as their saved source
  rows. They may make a remembered or temporarily disconnected shared library
  searchable before validation finishes, but the interface must retain honest
  freshness state. Rollback must retain the prior generation; missing, stale,
  or damaged derived indexes must fall back or rebuild without consulting them
  as authority.
- Keep rule matches, actionable candidate ranking/queues, counts, search
  projections, diagnostics, and completion state in exact per-machine cache
  rows, never in portable Image Knowledge as current authority. A System
  Knowledge or Automation-rule change invalidates those rows without rewriting
  unchanged sidecars; an image-side authority change invalidates only its exact
  row. Missing, damaged, cancelled, or partially rebuilt cache state must retain
  the usable prior saved view where safe, disclose freshness honestly, and
  rebuild without TXT, Metadata, image, or sidecar writes. Confirmed facts,
  explicit per-image decisions, exact evidence/provenance, schema data, and
  forward-compatible fields remain portable and use their existing verified
  writer only when durable authority actually changes.
- Reject stale asynchronous results and prevent duplicate overlapping work.
  Long operations expose identity, progress, cancellation where safe, and
  recoverable state when writes are involved. If independent bounded tasks may
  overlap, the shared activity surface retains each live owner, shows an honest
  task count, restores the remaining owner's latest progress after completion
  or failure, and keeps its tooltip and cancellation target aligned with the
  owner currently displayed. Publish the exact phase and every known scope
  before entering a potentially slow call. During an indivisible wait, show a
  monotonic total-elapsed value without treating throttled progress events as
  proof of worker idleness. When no trustworthy total exists, pair that phase
  and elapsed value with a visibly moving, reduced-motion-aware activity cue
  that does not encode a percentage; switch to measured progress when a real
  total becomes available. Show a current-phase or whole-task ETA only for a
  bounded scope with enough stable smoothed-rate evidence and label it explicitly
  as an estimate. When scope or rate stability is insufficient, omit the visible
  ETA placeholder and retain the uncertainty in tooltip/accessibility detail.
  Cancellation and close must name the current
  safe stop boundary. Never replace a specific phase with generic **Working…**.
- Paint a responsive startup shell before any potentially long default-sync or
  recovery-state construction. Keep non-Qt state construction off the UI thread,
  keep visible shell copy to the current phase and progress rather than narrating
  responsiveness,
  and do not declare an update healthy until the usable main window has entered
  the event loop. CPU-heavy startup discovery and rebuildable derived refresh
  belong to the shared cancellable coordinator; they must yield to visible
  library/Ingest startup, foreground navigation, painting, and input.
- Capture genuinely-new-profile authority before migrations, default sync, or
  background application-state construction can create ordinary profile files.
  Automatically open the resumable Guided Setup from that immutable startup
  decision; later filesystem state must not suppress first-run setup.
- Guided Setup configures image storage through the same named-library profile
  records as ordinary Setup. It must allow multiple peer libraries, expose each
  name, folder, and Local Only / Network / Cloud / Removable role, and choose one
  default only for initial focus and legacy single-root compatibility. Do not
  present a separate single **Default image library** path that hides the other
  configured libraries. Keep Incoming Images, Problems, Recycle Bin, and AI
  model storage as distinct machine locations, validate their overlap with
  every library root, and scroll the Locations step before its table or actions
  compress. Recycle is a writable machine-local recovery role rather than an
  editing backup, library, or temporary working directory.
- Guided Setup may offer **Skip for Now** and **Save and Continue Later** while
  the user is still choosing or configuring values. Hide both on the final
  Review step, where the clear action set is Feedback, Back to revise, and
  Finish to complete. Returning to an earlier step restores the resumable
  actions; closing the window may still preserve recoverable progress.
- First navigation to a lazily constructed page paints a lightweight named page
  shell before its Qt-only widget tree is built. If measured first-open core
  preparation exceeds the foreground budget, keep that shell usable, run only
  the bounded non-Qt preparation through the shared coordinator with a truthful
  phase, reject stale results, and construct widgets on the Qt thread after the
  prepared result returns. Startup must not instantiate a hidden Ingest page or
  launch folder-wide preparation merely to discover its attention state.
  Opening or rechecking Ingest is read-only; explicit
  **Prepare All Images** / selected preparation owns authority writes, enabled
  AI, and safe automatic changes.
- Treat an empty configured storage value as absent, never as `Path("")` or the
  process working directory. In particular, unconfigured Ingest shows zero
  images and starts no inventory, rating, readiness, Metadata, or AI work until
  the user chooses an explicit Incoming Images folder.
- Ingest's grouped Image Knowledge view must reuse the record and current-rule
  result already produced by managed initialization. It must not follow that
  pass with another full-folder sidecar/output-health scan or synchronously
  probe every companion file while sorting or painting. App-owned writes and
  explicit folder recheck invalidate exact cached paths; later batches
  reclassify only their affected paths. A bounded fallback names **Checking
  Image Knowledge readiness**, reports determinate scope/current record, remains
  cancellable through shared job controls, and explains that it is read-only,
  does not run AI, and does not rewrite images, TXT, Metadata, or Image
  Knowledge.
- Test both breadth and depth: large flat collections, deep Unicode hierarchies, long and unbroken names, empty results, and mixed inherited/explicit state.

## Selection and commands

Selection is application state, not decoration.

- Click inspects or selects consistently; Ctrl-click and Shift-click extend selection where the component supports multiple selection. Right-click first establishes the target when necessary, then opens the same applicable commands.
- Multi-selection always shows its count and scope. Enable an action only when the complete selection is compatible; never apply it silently to a compatible subset.
- Selection and keyboard focus are independent states and must remain
  simultaneously legible. Keep an unmistakable non-color-only selected marker
  on every selected item even when it owns focus; use a distinct focus
  treatment on both selected and unselected items. Deselecting a focused item
  removes its selection marker immediately without moving focus, and accessible
  state announces both conditions rather than relying on the aggregate count.
- Drag and drop is welcome for direct mouse manipulation, but provide a visible menu, picker, or move action for precision, accessibility, and large distances. Keyboard shortcuts are optional accelerators and must not make the mouse workflow worse.
- Adding image files or a folder to Ingest uses **Import > Add Images...**
  as its single command home and one exact, paged preview. Keep Copy versus Move selectable in that
  preview; show complete-family destinations, duplicate/collision/unsupported
  outcomes, required and available space, source/destination storage roles,
  preserved-subfolder consequences, and any separate Local Only boundary
  confirmation before submission. Present destination and storage role, transfer
  readiness, and disk capacity as separate scan-friendly facts; show nonzero
  duplicate and attention counts without making zero-count outcomes dominate.
  Keep the exact destination root visible and per-file paths in the existing
  disclosure. Copy and Move share the verified transfer,
  cancellation, recovery, and contextual Undo boundary. Neither mode confirms
  evidence or rewrites TXT/Metadata merely because an image entered Ingest.
  If file-work admission is busy or Ingest has no available folder after the
  chooser closes, retain that exact selection in memory, explain that nothing
  was imported, and reveal a contextual **Retry Add Images Preview** action.
  Retry uses the normal guarded preview after the user resolves the blocker;
  a newly chosen selection replaces the pending one. Do not start the import
  automatically when the competing work finishes.
- An ordinary user-chosen Add Images selection can now keep a durable, ordered
  batch intent after the exact Copy/Move preview. **Pause After Current Image**
  finishes the reserved image family before stopping; it never interrupts a
  family mid-transfer or treats an uncertain attempt as unstarted. A pause while
  the selection is still being sealed stops before publication and clearly says
  that no batch or image was saved; the user must choose Add Images again.
  Ingest shows
  completed, not-started and recovery-needed counts beside **Review Saved
  Add…**, and blocks a different ordinary Add selection until the saved one is
  deliberately finished or its wholly unstarted remainder is discarded.
  Review Saved Add keeps exact paths behind disclosure. **Review Remaining
  Images** performs a fresh exact-path preview without rescanning a folder or
  changing the saved Copy/Move method; only **Continue Remaining Images** starts
  those unchanged, byte-pinned families. A changed source, destination, linked
  History family or uncertain child receipt holds continuation. A busy shared
  file-work slot explains why review cannot start and leaves the saved choice
  intact. Protected generation/derivative handoffs retain their separate exact
  review. No completed child is replayed, and Add still confirms no Image
  Knowledge fact.
- If a saved unstarted source intentionally changed, explain the two distinct
  choices at the refusal: restore the recorded source/destination and retry, or
  discard **all** unstarted saved families and choose the desired files again
  through a fresh Add Images preview. A held/reserved attempt is never eligible
  for this discard route; completed files and receipts remain authoritative.
- While a saved Add family is held, lead with only the applicable exact recovery
  action: **Review Interrupted Add…** before restart or **Review Add Recovery…**
  after startup. Do not also offer **Review Saved Add…** when its only possible
  choice is Close; restore that batch review when recovery makes an unstarted
  continuation or deliberate closure eligible. If no recovery action is
  available, retain saved-batch details as a fallback rather than leaving a
  dead end. Keep the next action in the result row; the empty gallery should
  state that recovery is pending without repeating the same instructions.
- After startup recovery of an interrupted Add Images family, keep one visible
  **Review Add Recovery…** action beside the affected Ingest result. Distinguish
  completed, rolled-back and still-held exact families; put recorded paths,
  hashes and operation IDs behind a disclosure. A still-held family pauses new
  file-changing Ingest work, while completed history remains exact-scoped.
  Startup readback does not imply current file bytes were rechecked or that
  unattempted batch members were resumed.
  Explicit family recovery refreshes the canonical saved-parent counts before
  restoring batch review; continuing untouched families remains a separate
  fresh preview and deliberate approval.
- Named-library movement uses one saved **Keep current filename** or **Rename
  using image hash** choice shared by Ingest and Dataset. Lead the final move
  preview with destination, count, filename behavior and any actionable safety
  warning. Keep exact destinations accessible in its family table. Technical
  transfer/routing and policy/protection explanations belong in the shared
  Help dialog, with no inline details disclosure or technical columns taking
  up preview space. Required Local Only consent and unavailable-protection
  warnings stay visible without opening Help. The exact preview must
  show every resulting family path. Hash naming uses the full image SHA-256 as
  the common stem, preserves the image extension, keeps an exact duplicate at
  its source for an explicit duplicate decision, and blocks a different image
  or conflicting related-file family from overwriting that identity. Recovery
  and Undo retain the original path/name and the previewed resulting name.
- Prohibited-content safety is a separate operational state, never a fifth
  sensitivity rating. A shared image card with a confirmed or suspected match
  shows a compact red flag overlay at the thumbnail's upper-left; tooltip,
  accessible text, and the existing editor/review action must state whether the
  evidence is confirmed or only suspected. AI and imported observations never
  become confirmed Image Knowledge through this display path. The flag must not
  resize the card, disappear behind preview blur, or rely on color alone.
- Every named-library move preview includes a hash-bound **Destination safety**
  result derived from current Image Knowledge, reviewed System Knowledge, the
  destination role and its saved rating limit. The whole-image review marker
  and its legacy saved preference do not gate library moves. Missing or
  over-limit ratings produce visible policy warnings, with exact per-image
  reasons and **Move with Warnings** as the deliberate move action; they do
  not require a review stamp or a permanent preference change. Other Image
  Knowledge, availability, and route blockers remain separate. Unreadable or
  absent Image Knowledge and suspected prohibited evidence remain held;
  confirmed prohibited signals remain blocked. Local Only destinations may
  accept held families as an inward review relocation. Apply repeats the safety and stale-file checks;
  neither the preview nor the move deletes, uploads, reports, confirms, or
  rewrites the finding.
- Named image libraries are peer collections, not backup relationships. A
  personal Local Only library and a shared or synchronized library participate
  in one federated image catalog without merging their files or authority.
  Every image-working surface defaults to **All Libraries**, offers persistent
  single- and multi-library filters with honest per-library counts, and keeps a
  visible source-library badge on every card, inspector, selection summary, and
  cross-page handoff. A preferred/default library may control initial focus or
  remaining legacy single-root behavior, but it never hides other included
  libraries. Filters only change presentation; they never move, copy, upload,
  synchronize, or reclassify images. Mixed-library actions expose source counts
  and roles, operate only when the complete selection is compatible, and apply
  privacy, freshness, availability, and write-authority checks per image.
  Ingest and Dataset movement always uses an explicit named destination and the
  shared exact preview. That preview may show a same-volume rename only when
  both named endpoints are Local Only. If either endpoint is Network / Shared,
  Cloud Drive / Synced Folder, Removable / Archive, or unsupported, it must show
  verified copy/read-back followed by source removal even when both paths share
  a filesystem device identifier.
- Cloud availability is visible per image as **Available locally**,
  **Online-only**, **Sync conflict held**, **Read-only**, or **Unavailable**.
  **Available locally** includes files deliberately kept available offline by
  the cloud provider; they retain the same ordinary read, edit, analysis, and
  movement behavior as other local files. Declaring a library as cloud-managed
  is never itself a block.
  Building a card, thumbnail, content rating, workflow score, or selection
  summary must not hydrate an online-only file. Saved catalog facts may remain
  browsable with an honest unverified label, but previews and all write-capable
  actions stay disabled until the current local family is available and the
  library refresh completes. Conflict-held families never choose one sync copy
  automatically; their current local file may remain viewable, while edits,
  AI, Automation, Image Knowledge initialization/migration, and movement stop
  for the complete selection. The recovery text points to the external sync
  provider and then **Refresh**, because CollectiGen neither downloads the file
  nor resolves the provider's conflict.
- Image-version backups use the separate `EDIT-01` backup root, never a named
  library, Ingest, Problems, or recycle location. Backups are per-image and
  deliberate: offer **Back Up Image…** from the shared context menu and before
  work that could modify original pixels, but never snapshot a complete library
  automatically. When versions exist, **Restore Image…** compares the current
  image with dated backed-up versions before a chosen-version restore. A shared
  backup manager exposes thumbnails, reason, source, size, disk use, and exact
  reviewed cleanup without deleting the current library image; silent retention
  cleanup is forbidden.
- Reuse one chip interaction grammar: click selects or inspects; double-click or Enter opens routine details; right-click and the matching visible, keyboard-focusable Actions command expose advanced editing. A drop target must state whether it will **move** membership or **link** records before accepting the drop. Dragging a selected item applies to the complete compatible selection with an exact affected count; reject incompatible scopes rather than operating on a silent subset.
- Destination pickers are searchable, show unambiguous paths, operate on stable IDs, and include top-level placement where valid.
- When a staged review discovers that its destination does not exist, create it
  through the canonical owning workspace without discarding or silently saving
  the originating review. Return only a successfully verified stable ID, keep
  the original query, filter, selection, and mixed decisions, and state which
  save boundary created the reusable record versus which later boundary applies
  the pending decisions. Cancellation or failure of either boundary must not
  imply that the other succeeded.
- A relationship **Add** action searches existing stable-ID records before it offers creation. Show the current relationship or owning path, label records already linked to the destination, preserve ambiguous matches for explicit choice, and carry a no-match query into a clearly separate create action. Exact names, declared aliases, ignored records, and deletion/tombstone history participate in duplicate prevention; failure to find a visible result is not permission to silently recreate an identity.
- A review action must match the selected row's actual state. Do not enable one
  generic **Review** command that opens an existing-only picker for a known
  missing record and leaves only a disabled confirmation. Missing records offer
  the established reviewed create path and a separately labelled search for a
  differently named existing identity; ambiguous/conflicting records compare
  existing candidates; ready records save; completed records do not advertise a
  correction. Empty results explain the valid next action and return to the
  originating selection after correction or cancellation. When creation and
  linking write different knowledge authorities, disclose and verify them as
  separate transactions: canceling or failing the link must preserve the typed
  record and clearly retain any reusable identity already saved.
- Disabled commands explain the missing prerequisite or incompatible scope. Destructive, high-impact, or authority-changing actions preview the affected records and recovery behavior before confirmation.
- An expected validation, identity, policy, or lifecycle blocker must not end an
  intentional user workflow in an acknowledgement-only dialog when CollectiGen
  knows a relevant recovery route. Show the exact blocked item and reason, offer
  the scoped corrective action directly (for example restore removed
  vocabulary, choose an existing identity, review an ignore rule, resolve a
  conflict, or open the established repair), preserve the original selection
  and pending edits, then return and re-evaluate the requested operation after
  the correction. This does not authorize a silent bypass: unavailable,
  ambiguous, stale, or unsafe repairs remain blocked with a precise reason and
  a safe cancel or decide-later outcome.
- Keep similarly worded lifecycle actions semantically distinct at the decision point. Removing a reusable System Knowledge record must say that images and Automation rules remain unchanged; creating an always-ignore rule must say that the reusable record remains and explain its future managed-scan effect. Both operate on the complete selected stable-ID set or reject the action.
- Keep Select All/Clear Selection or Check All/Uncheck All together at the top-left of the group they affect, in select/check-then-clear/uncheck order.

Pending Tag chips offer the same applicable review commands through right-click
and Menu/Shift+F10. Target an unselected chip before building the menu; retain
an existing selection when its member is targeted. Tag Details resolves the
targeted reusable identity, including owner-scoped related proposals. Review
commands retain their existing evidence, authority, Save and Undo boundaries.

Incoming evidence and image-wide related support for the same stable Tag
identity share one pending review chip and count. Retain the incoming source
and exact relationship explanation together in its tooltip. Do not collapse
different owner or structured destinations merely because their labels match.

In a mixed findings workspace, separate each semantic data type before offering
selection or actions. SDXL Tag findings use the shared selectable tag-chip
grammar and category styling; Plain Language findings use a prose-oriented list
or card surface. Moving or dragging selected pending tag chips into a confirmed
tag region must invoke the same staged add transaction as the visible
**Add Selected** command, apply to the complete compatible selection, preserve
the originating evidence, and pass the same ignore, authority, duplicate, and
diagnostic-conflict checks. Provide a keyboard-accessible command as the exact
alternative to drag and drop.

When findings can be diagnostically conflicting, provide count-bearing **All**,
**Non-conflicting**, and **Conflicts needing review** filters backed by the
canonical conflict service rather than page-local tag-name rules. Conflict
classification considers confirmed facts and the complete relevant finding set.
Keep the outstanding conflict count visible across filters, explain the
applicable rule and involved values in text, and require an explicit resolution
before accepting a conflict. Filtering must not delete, silently accept, or
misrepresent hidden evidence, and refresh must preserve compatible selection,
focus, and scroll state.

Apply deterministic evidence decisions before building a review surface. An
active global **Reject incoming evidence** rule removes its exact matching tag
from actionable findings, selection and conflict counts while retaining the raw
observation and provenance. Show a bounded suppression summary and direct
Automation-rule handoff when helpful. Do not manufacture a per-image dismissal
or ignore for a global decision; if the rule stops applying, the preserved
evidence becomes reviewable again. A stale selection or alternate ingress still
uses the shared save-time guard, and one rejected value must not block unrelated
eligible values in the same batch.

Apply that same conflict vocabulary and canonical classification to confirmed
tag workspaces. A confirmed-tag region provides the same count-bearing
**All**, **Non-conflicting**, and **Conflicts needing review** filters, while a
persistent text-and-icon status on the region and containing tab reports any
outstanding conflict even when the current filter hides its chips. In the
conflict view, group every involved selectable tag chip by the applicable rule
and explain the relationship in text. Filters are views over the complete
staged state and never alter save scope. Staged additions, removals, undo, and
restore refresh the conflict state immediately. A tag picker marks a
prospective diagnostic conflict before addition and requests a deliberate
choice without allowing an advisory rule to mutate confirmed facts by itself.

In Image Data, ambiguous subject-scoped matches are **ownership checks**, not
definite conflicts. Separate the counts on Image Knowledge and the confirmed
and pending summaries. Use a blue information marker for uncertain ownership;
retain the orange warning when the same Tag also participates in a definite
conflict. **Conflicts / Ownership** includes both review kinds; **No Review
Flags** excludes both. **Show Review Details** exposes the complete explanation
without deleting Tags, assigning owners, or recording an exception. Different
hair lengths may describe different people; subject counts alone do not assign
those facts to anyone.

## Images and contextual examples

Shared image cards use a compact split-circle badge with **T / D always
visible** for saved Tag and Description coverage. Each half independently uses
red for an attributed problem (such as a confirmed Tag conflict), and yellow
for actionable pending findings of that kind. General image problems and
unattributed review work stay on the card border and in accessible detail; they
never color both halves automatically. A thick
outline reinforces a problem; a dashed outline reinforces pending review.
Otherwise each half is green when its saved coverage looks complete, black
only when nothing is saved or pending for that kind, or gray for partial saved
content or an unavailable assessment. Legacy cached pending-kind information
stays unknown/gray during aggregate review until ordinary assessment refreshes it.
Use shared status colors, including the
color-blind palette, with contrasting letters and accessible status detail.

Keep the T/D abbreviation, color/outline legend, and general coverage/history
guidance in the page's shared Help guide, not repeated in every badge tooltip.
Keep specific gaps, problem/review explanations, and recorded AI dates in
hover/accessibility detail. Description coverage reuses useful, nonduplicate
sentence targets (2 simple images/products, 3 landscapes, 4 general/character/
multiple-subject scenes, 5 complex scenes), not entry counts or a new readiness
threshold. Tag coverage reuses canonical counts, semantic diversity,
contradictions, and diagnostic conflicts. Confirmed-value type warnings retain
the affected kind: a Tag warning makes only T yellow, a Description warning
makes only D yellow, and the dashed outline remains while review is pending.
Old aggregate warning caches require ordinary bounded reassessment; unaffected
caches remain usable. Recognized character/source titles resolve through saved
Tag identities, canonical names and aliases before applying prose heuristics.
The editor exposes each exact flagged value in **Confirmed Values Need Review**;
**Review Value** selects its confirmed Tag or Description, and staged corrections
and Undo refresh the warning without writing Image Knowledge. A zero-point
warning still blocks completion: the inspector explains this beside the score,
and labels component points **Review score**, never a count of passed checks.
The badge never claims human review, AI completion, truth,
or training quality. Saved-presence flags are optional fields in the disposable
workflow projection; old cache entries retain unknown presence until ordinary
assessment refreshes them, without forced scans or changes to image records.

Missing cached history says **history not loaded**; an assessed empty history
says **no recorded completed run**, not that a scan never happened. This
user-requested presentation supersedes BUG-079's always-visible scan-age rows.
Ingest's Unprepared cards omit the generic **Needs review** caption. Ingest and
Dataset Partially Prepared cards omit the generic **Problem** caption because
the red badge and border carry it; retain full details, accessibility, and the
underlying blockers. Other stages and contextual galleries retain their status
captions.

Whenever the useful evidence is a set of images, use the shared gallery stack rather than a local thumbnail implementation.

- Reuse its content-safety treatment, status and selection borders, density, paging, responsive reflow, context menu, large viewer, and universal image-data editor entry point.
- Keep the result count, filters, density, and selection controls in one
  attached gallery header immediately above the image cards. Preparation,
  estimates, movement, bulk actions, and unrelated status must remain outside
  that header-to-cards boundary; paging stays immediately below the cards.
- Top-pack compact gallery query or review-setup controls at their useful
  content height. They must not absorb spare vertical space from the image
  results; the gallery expands between its attached header and paging. A
  sibling full-page workflow may take the complete content area only while it
  is current, without imposing that height on compact tabs.
- Full-size, editor, Automation, and other secondary image previews use the
  same current protective display rating and **Apply Blur** policy as their
  originating gallery. A gallery reveal never silently carries raw pixels into
  another preview. Each protected preview starts blurred, labels the rating or
  checking/unknown state, offers a keyboard-accessible **Reveal Temporarily**
  action scoped only to that preview, and restores protection when its image
  changes, the window reopens, or feedback captures it. This presentation
  state must not confirm or change Image Knowledge, raw evidence, export
  ratings, Automation decisions, or the saved content-safety policy.
- A live secondary preview must subscribe to the shared classifier state for
  its exact current path. Success, no-evidence, failure, cancellation, or
  invalidation replaces **Checking Content Rating** immediately with the
  resulting rating or **No Dependable Rating Yet**, including visible and
  accessible blur explanations; close/reopen is never the refresh mechanism.
  Discard stale results after queue navigation. Preserve a deliberate
  preview-local reveal across an ordinary result update, while image change,
  reopen, policy change, and feedback capture retain their established reset
  boundaries.
- A bounded local-AI baseline review reuses that protected secondary preview
  and keeps selected paths, pixels, prompts, and raw outputs only in the active
  window. It may copy a summary only after every model/image result has a
  quality, material-unsupported-claim, and content-safety decision. The summary
  is aggregate and path-free; closing, cancellation, or failure discards the
  complete temporary session without changing settings, benchmark history,
  Image Knowledge, TXT, Metadata, or image bytes.
- A gallery card's right-click **Reveal Blurred Image** action becomes **Hide
  Image Again** after reveal. The reversal stays in the same menu position,
  immediately restores the current blur, and clears only that image's
  remembered session reveal; it does not change the rating or saved policy.
- Selection-sensitive gallery tag edits use one shared **Add Tag to Selected
  Images...** action in both the visible **Actions** menu and right-click menu.
  Its picker can choose an existing stable tag or accept one exact manually
  entered name. Exact canonical/alias matches reuse the current identity;
  genuinely new reviewed names create one verified uncategorized identity, and
  a matching removed name offers reviewed restoration of the same tombstoned
  stable ID rather than silent recreation. Disclose that independent System
  Knowledge save before opening the image preview. Cancelling before the
  identity confirmation writes nothing; cancelling the later preview changes
  no image. Resolve the resulting stable tag and any separately selected reviewed
  relationship suggestions against every image before writing. Already-present
  identities are no-op successes; preview compatible, conflicting,
  unavailable/stale, and failed counts. Conflicts offer **Add and Skip
  Conflicts**, **Review Conflicts...**, or **Cancel** rather than silently
  choosing a replacement or forcing both tags. Conflict review reuses the
  canonical image-conflict queue and retains per-image rules and involved tags.
  The final compatible batch is stale-guarded, cancellable, recoverable, and
  undoable, and changes Image Knowledge only; external TXT, Metadata, and file
  organization remain separate Automation submissions.
- Every manual route that would confirm, create, repair, or require a removed
  SDXL Tag identity reuses the same reviewed recovery decision. This includes
  selected-image tagging, Focused review, universal-editor pending/manual/save
  paths, Ingest quick-save, Category membership, and direct Tag Details
  creation. Restore the exact stable ID in its independent verified System
  Knowledge transaction, re-evaluate the original request, and resume with its
  filters, selection, page, and pending edits intact. Never conflate that
  restoration with the later Image Knowledge save; cancellation before restore
  writes nothing, and missing complete recovery evidence stays blocked with the
  exact Knowledge Pack or System Knowledge backup prerequisite.
- Removed Vocabulary is primarily a recovery workspace. Show complete restorable
  batches by default; if only legacy ID-only deletion safeguards exist, show a
  concise no-restorable-records state and a counted advanced/history disclosure
  instead of a table of repeated unknown values and disabled restore actions.
  Explain that removal prevents default resynchronization and duplicate identity
  recreation, while a global incoming-evidence ignore leaves the reusable Tag
  live. Hiding legacy history must never clear the markers or weaken an exact
  ingress collision.
- A reviewed shipped retirement appears as its exact complete historical default
  record, even though normal runtime vocabulary loading excludes it. Stable IDs
  that only redirect to that retired identity remain hidden as compatibility
  history and are never offered as separate restoration choices.
- In Knowledge Pack review, present every non-relationship record decision and
  every complete removed-vocabulary archive beside relationship decisions,
  with stable ID, type, exact Add/Override/Disable/Already present/Hold outcome,
  and reason. One hold disables whole-pack apply. Page at 200 rows, keep the
  consequence and fixed actions visible at supported 1080p, and distinguish a
  complete restorable batch from a legacy ID-only removal decision that carries
  no recovery record.
- Before Knowledge Pack export, show the exact reviewed content-rating basis
  for each distinct portable identity and the resulting minimum safe boundary.
  Unknown or unclassified content remains **Explicit**; a lower declaration is
  available only through that still-current review. Show every portable
  Knowledge rule's sources, target, scope, enabled state, review requirement,
  and Add/Override/Disable action in the same 200-row bounded review. Import
  independently recomputes the boundary, repeats those exact rule consequences,
  and holds the complete pack when its declaration understates the contents.
- System Knowledge default review calls legacy rows **preserved differences**
  unless their origin is actually known; it never claims that every migrated or
  generated difference was a deliberate manual edit. Present **Keep Current
  Value** beside **Use Shipped Value**, classify the difference in plain
  language, humanize structured values, and put exact serialized data behind
  progressive disclosure. Search plus record-type and difference-type filters
  support narrow and broad selection. Closing keeps current values; the explicit
  shipped-value actions can affect selected fields or complete records and are
  bounded, stale-guarded, backed up, read-back verified, and recoverable after
  interruption. The review never includes user-created records or removed Tags,
  and changes no Image Knowledge, image, TXT, Metadata, or raw evidence. A
  private maintainer build may add a selected-field promotion handoff that
  overlays only those fields on shipped records and reuses the private validated
  promotion transaction; that control and implementation remain absent from
  public source and packages.
- The ordinary reset task and private future-default promotion are separate
  workflows. **Restore shipped values** defaults to meaningful reset candidates
  and uses plain **Reset setting** / **Reset entire record** consequences;
  current-only records are not routine reset-to-blank choices. Legacy or
  unclassified differences remain a counted advanced audit and never appear as
  thousands of required decisions. Private **Propose local changes as future
  defaults** has its own eligible-candidate context and validated transaction,
  not another action inside the reset button row.
- Treat Character Source, Character Identity, and Character Outfit category
  roles as the automatic type boundary for every direct member and compatible
  descendant Tag. Tag Details immediately offers the matching source,
  character-collection, or outfit-collection create/link path. The stable role
  anchors are protected from disablement, deletion, merge-away, and reparenting;
  presentation labels may change without changing meaning. A descendant with an
  explicit `ordinary` role stops inheritance. The protected **Alternate**
  category uses that barrier because its members describe a significantly
  nonstandard character or outfit; they are not names.
- In the Character Source picker, keep **Use Selected Source** with the result
  selection and **Create New Source** beside the exact typed-name preview.
  Show the selected name and disclose when using it also saves a reusable source;
  internal source-record creation is not a separate competing primary choice.
  Keep new-source creation discoverable before typing and retain Source Tag Link
  review, removed-Tag recovery and the independent image Save Changes boundary.
- Present known characters and outfits consistently as reusable tag
  collections behind an optional reviewed representative Tag. Label component
  SDXL Tags as collection contents, never aliases; reject a representative name
  newly added as a component while preserving an existing local legacy duplicate
  until deliberate review. A character's **Potential
  outfits** control edits canonical Associated Character authority plus its
  typed old-reader projection and explicitly says it does not assign an outfit
  to an image. Character Source and Version Of use the same atomic authority;
  Version Of selects one reviewed broader Character Identity Tag without
  merging identities. Disabled, conflicting, or otherwise unresolved canonical
  relationships remain visible and preserved until that relationship is
  explicitly edited. Other Appearance and Species / Trait remain canonical-
  only reviewed relationships and cannot be inferred from observed tendencies.
  Official and original records use the same create/edit controls; provenance
  and Character Source distinguish
  their origin. Current-library co-occurrence suggestions show observation and
  sample counts, rate, baseline rate, lift, conservative confidence, source
  libraries, and examples. They remain review-only, consume confirmed Image
  Knowledge from the included cached index, and keep character-wide appearance
  candidates separate from outfit-specific apparel/appearance candidates.
  Approval uses the canonical Character Knowledge collection transaction;
  exact rejection is durable. Neither outcome rewrites per-image facts.
- Planned `KM-07` source/identity presentation distinguishes the character,
  exact representative Tag spelling and Other Names, reviewed Original Source,
  and Also Appears In. Reuse Other Appearance and the shared identity writer;
  parentheses are visible vocabulary qualifiers, not source authority. Source
  Details will expose source kind and reviewed Part Of, Sequel To and
  Adaptation Of links with a visible Add Relationship action. Source-only and
  related-source search must disclose scope and relationship paths separately
  from exact image matches. Selecting a character cannot silently choose a
  depicted installment; unspecified work and explicitly confirmed crossovers
  remain valid. This is planned behavior, not a claim about current editors.
  See [the assessment](CHARACTER_SOURCE_RELATIONSHIPS.md); implementation and
  one consolidated 1080p review are owned by `KM-07`.
- Current-library Character Source discovery uses only cached confirmed Image
  Knowledge and requires exactly one reviewed Character Identity plus one
  reviewed Character Source stable-record bridge. Show the exact pair, evidence
  count, source libraries, and examples; keep incomplete, ambiguous, AI-only,
  invalid, already-authoritative, or colliding cases out. Present the source
  association and optional canonical **{character} from {source}** Other Name as
  separate Review questions, and disable alias approval until the matching
  association is current. Approval uses the existing recoverable Character or
  Other Name authority writer; exact rejection is durable, completed authority
  decisions cannot be generically reopened as if that reversed the saved
  change, and no outcome rewrites Image Knowledge or generated files.
- Relationship-aware add previews keep the selected tag distinct from each
  proposed related fact. Show the exact reviewed base, implication, Character
  Source, outfit, version, additional appearance, species/trait, or typed-
  modifier-derived base-preserving compound path and its image/owner scope; do
  not offer a detached modifier value merely because it composes the supporting
  Tag, and do not infer
  validity from words alone or assume that a reusable character/outfit
  association is visible in every selected image. Deduplicate stable identities
  and cycles, suppress already-present facts, honor confirmed absence/rejection,
  and route every prospective conflict through the same batch partition.
- The universal editor keeps missing-association work inside **Review Pending**
  rather than giving **Related Tags** a separate secondary workspace, subsection,
  viewport, or action rail. Present pending findings and related suggestions in
  one **Tags to Review** chip widget and selection range. Explain incoming
  evidence, relationships, scope, and blocked reasons in tooltips; do not split
  the list or add relationship arrow markers. Keep same-name owner proposals
  independently selectable with exact typed row identities; the shared
  **Add Selected** action dispatches
  each selected value through its exact evidence or owner-scoped relationship
  ingress and one shared undo step. Hide pending-only filters, **Decide Later**,
  ignore, and source-correction controls when no pending evidence supports them.
  Keep the combined result count visible, top-pack a small result instead of
  reserving empty space. Bound and scroll the findings region for a larger
  result while keeping the actions for the current selection visible in a
  fixed footer outside that scroll region.
- Ordinary related-Tag hover help leads with the shared reviewed **Meaning &
  Usage** and Category context, then adds only **Suggested because:** with the
  exact path and relationship kind, a non-default owner scope, and any blocked
  reason. Do not repeat the Tag name or path components, print generic source or
  image-wide scope, or expose stable IDs and consumer-policy resolution traces
  in ordinary tooltips. A contextual **Why Suggested...** inspector preserves
  the exact starting Tag, source, support kind, owner scope, effective policy,
  blocked reason, and a deliberate **Show Technical Details...** disclosure; it
  must still open the exact starting System Knowledge Tag so an incorrect
  suggestion can be repaired at its source. **Add Safe Related Tags** remains an
  overflow action only when an explicitly enabled deterministic fact-expansion
  policy has eligible results, and must preview its exact additions. Likely,
  lexical, ambiguous-owner, conflicting, rejected, or unreviewed relationships
  stay in review. Related-tag changes remain staged until the editor's normal
  save and refresh incrementally without disturbing the user's current editing
  context.
  Configure that policy only in Automation with a stable policy identity,
  reviewed relationship families, and bounded depth. Keep it disabled by
  default, name the active policy and version in the exact-addition preview,
  and use the existing editor undo/save boundary rather than introducing a
  background write or a second save authority.
- Accepted owner-scoped relationship suggestions must return to the exact
  `CharacterAnnotation` assignment and semantic group named by the reviewed
  path. Character Identity and Character Source facts use that assignment's
  `other` group; named outfit facts use `clothing`; reviewed Species / Trait
  suggestions use `appearance`. A base, category-base,
  implication, or reviewed attribute path starting from a tag already in
  `appearance`, `clothing`, `pose`, `expression`, `actions`, or `other` returns
  to the same group on the same assignment. Never flatten those facts into
  image-wide `sdxl_tags` merely because the editor also presents one combined
  tag list. If two assignments can each receive the same stable tag, show two
  separately scoped review choices and retain both destinations. Conflict
  evaluation includes image-wide facts and the affected assignment only.
- Accepted image-scoped relationship suggestions preserve an existing typed
  image destination. A path beginning in one Global group, Scene group, the
  Visual Style tag list, or a named custom group returns to that same
  container in the universal editor and shared multi-image add workflow.
  Generic `sdxl_tags` and `uncategorized` inputs remain image-wide and generic
  additions continue to use `sdxl_tags`. Do not flatten typed image facts into
  that generic list merely because the UI shows one combined chip collection.
  A target already confirmed anywhere on the image is not proposed again. If
  multiple typed groups support the same missing image-wide target, present
  one deterministically ranked exact destination rather than duplicate choices.
  Conflict evaluation still includes every image-wide confirmed fact. Do not
  imply a distinct object owner unless the data model has an exact owner
  identity and destination for it.
- Exact object ownership remains a forward-compatible Image Knowledge structure:
  one per-image assignment uses a stable owner ID, display slot, an existing
  reviewed SDXL Tag as its identity, and stable tag IDs for facts about that
  object. Preserve and round-trip those records, and let relationship/conflict
  services retain their exact scope. The ordinary universal editor does not
  expose a separate Objects authoring tab until a concrete training or export
  consumer justifies the additional per-image workflow. Do not delete existing
  assignments, create a reusable object record, infer an owner from words, or
  flatten object-owned facts into generic `sdxl_tags` merely because the current
  UI omits that advanced authoring surface.
- Hide empty conflict and related-tag sections instead of leaving blank
  containers. Nonempty sections show exact, separately named counts and add an
  aggregate count badge to their owning tab. A newly nonzero count may receive
  one brief accent transition, but it must not pulse continuously, steal focus,
  or encode meaning through color/motion alone. Retain persistent text, icon,
  count, accessible-name/live-announcement, reduced-motion, and
  light/dark/color-blind support, and remove the badge as soon as the final
  staged item is resolved.
- In a contextual gallery, double-click or Enter opens the universal image-data editor in place and preserves the originating page, query, selection, active image, paging, and scroll state. Navigation to Dataset requires an explicit **Open in Dataset…** action; an editor request and a navigation request are different signals even when Dataset currently coordinates the shared editor implementation.
- After a verified Ingest Move to Library, the completion row may offer **Open in Dataset** for the exact completed destination(s), beside the existing Move History recovery action. It must not infer a destination from the latest scan, silently change included-library scope, treat a held move as complete, or confirm image facts. If Dataset is still checking or does not include that exact image, explain the retry/scope correction instead of navigating to an unverified result.
- Filter examples from the active context and label the relationship honestly.
  Per-image rejected and confirmed-absent stable Tag identities do not qualify
  as positive contextual evidence, even when preserved TXT, Metadata, or AI
  observations use a reviewed alias. Keep those raw observations intact and
  rerun only the active evidence query after its verified cache row changes.
  Empty, loading, no-library, error, stale-result, bounded-result, and show-more
  states are first-class states.
- When a contextual gallery changes generation, hide and disable every retired
  card or state label before deferred widget destruction. At every observable
  point the visible children, count/status, and card mapping must describe one
  current generation; stale cards and **Loading** text may never overlap a
  completed or newer result.
- A saved example path is a fallback hint, not the complete evidence set. When
  the active Dataset index is available, contextual tag evidence searches the
  complete cached index using the canonical SDXL Tag plus reviewed aliases,
  deduplicates saved and indexed paths, and exposes a bounded initial page with
  **Show More**. Multi-tag contexts fairly interleave matches and label which
  selected tags each card supports instead of allowing the first tag to consume
  the visible page.
- When selectable chips define that active context, no selection may retain the
  parent collection's examples, one selection must show that exact relationship,
  and a multi-selection must name and apply its **all** or **any** match rule
  explicitly. Never leave broader collection evidence visible as if it described
  the highlighted records, and reject results produced for an older selection.
- A contextual example is evidence for the current decision, not confirmation that a category, tag, character, character source, or other relation is true for that image.
- Keep character identity and character source separately attributable. Any automated or evidence-based mapping must enter the established review path before becoming confirmed Image Knowledge or reusable System Knowledge.

## Resolution suitability and pixel resizing

The [C10 implementation and evidence](RESOLUTION_WORKFLOW.md) tracks the current
Unreleased candidate, bounded AI-model evidence and consolidated review gate.
The requirements below remain authoritative; supported resampling is not a claim
of universal AI-model support or completion of the broader editing/version manager.

`AI-02` treats preferred resolution as a reusable user policy over the current
image pixels, not as Image Knowledge or an intrinsic statement that one image is
good or bad. Keep this boundary visible in labels, filters, cards, issue summaries,
and automation previews.

Always show resolution and quality as orthogonal fields. A useful compact card or
inspector presentation is, for example, **Resolution: Below Preferred • 1024 ×
1024 • 1.05 MP** beside a separate **Technical Quality: Not Assessed**, **No
supported issue found**, or an explainable issue summary. Do not offer generic
**Low Quality**/**High Quality** states until a supported assessor can name the
exact signals, evidence, uncertainty, and review route behind them.

- The policy belongs with reusable behavior in **Rules & Automation**. Setup owns
  only resizing-adapter/model readiness, hardware, privacy/network prerequisites,
  and the protected backup location shared with `EDIT-01`. A missing adapter must
  not disable dimension inspection, preferred-range notifications, or filtering.
- Let users independently enable a lower megapixel cutoff and upscale target and
  an upper cutoff and downscale target. Explain that megapixels preserve an
  orientation-neutral area preference; every resize preview must show the exact
  calculated width, height, scale factor, and aspect-ratio behavior. Reject an
  incoherent enabled range or target instead of silently repairing it.
- Measure actual decoded pixel width and height in bounded background work. Do
  not substitute file byte size, a generator's requested width/height, stale
  Metadata, thumbnail dimensions, or gallery-card dimensions. Store the result
  only in a rebuildable machine-local index keyed to the exact current file
  identity; preserve generator dimensions separately as raw provenance.
- Use the explicit derived states **Below Preferred**, **Within Preferred**,
  **Above Preferred**, and **Dimensions Unavailable**. Provide one combinable
  **Resolution** filter in Ingest and Dataset, counted issue summaries, and a
  direct handoff to the applicable manual action when it exists. Do not fold
  these states into Image Knowledge completeness, evidence/review confidence,
  content-safety rating, training readiness, or the existing **Problems** state.
  An unreadable image may independently be a Problem; a readable out-of-range
  image is only outside the user's current preference.
  Ingest and Dataset share a **Search & Filters** section above their gallery:
  preparation stage, search, applicable Image Knowledge/Training TXT detail,
  and Resolution selectors live together. Removable active-filter chips reflect
  the original controls; **Clear All Filters** clears query/detail/resolution
  within the current stage and preserves selection. Hidden stage-specific
  filters reset to their neutral value. Ingest search matches filenames without
  new file reads; Dataset retains indexed knowledge search. Matching counts stay
  beside the results. **Review Resolution…** remains a single ribbon action
  under **Resolution**, with selected images taking precedence over filtered
  results. **All resolutions** clears only resolution. Policy, confirmation,
  execution and recovery retain their existing authority.
- Keep measurable resolution evidence, such as the distinct `low resolution`
  / `lowres` Tag identity, separate from the subjective `low quality` Tag and
  from the rebuildable preferred-range state. A confirmed source/user Tag does
  not replace actual decoded dimensions, and the derived dimension policy does
  not confirm or remove either Tag.
- Treat technical quality as a set of explainable observations rather than an
  aesthetic rank. Supported signals may include focus/blur, compression or
  resampling artifacts, noise/banding, clipping, crop/occlusion, watermark or
  unwanted text, and format/color/alpha damage. Each signal must identify its
  source and uncertainty and remain goal-aware; composition, beauty, style
  preference, and training utility are not objective consequences of pixel
  count. A high-resolution image can have poor technical quality, and a clean
  low-resolution image can remain suitable for a compatible training target.
- Ship observation and filtering before pixel mutation. That first slice is
  offline, works without a resize model, and changes no image, Image Knowledge,
  TXT, Metadata, sidecar, organization, or review decision. Changing the policy
  reclassifies the rebuildable view and does not rewrite per-image authority.
  Opening selected-image resolution review loads the report automatically from
  the shared freshness-checked dimension cache. Show loading, completed and
  failed/retry states in the report and summary; **Refresh Dimensions** repeats
  inspection. Dimension-only reporting does not reveal blurred pixels or grant
  resizing permission. Accept the explicitly configured absolute Ingest folder
  as well as named libraries; Local Only still wins inside that folder. Reject
  unknown paths outside those roots and redirected Ingest paths, with distinct
  unknown-location and Local Only errors. Keep protected version destinations
  separate from Ingest as well as library roots. Preserve
  the stronger content-safety checks for resize preview and execution. Clear
  completed background scan activity without clearing another operation's status.
  Review Resolution opens a compact dimension-only window with one footer
  **Continue to Resize…** action. It opens a separate manual resize window with
  Saved Versions; Back to Dimensions and reopening retain the resize draft.
  Rules & Automation owns a separate policy/automation settings window. Keep
  scope, method, destination, consequences and actions beside their forms;
  omit duplicate summaries and focus-only next-step buttons. Preview, creation,
  saved-version recovery and automatic permissions remain explicit actions.
  Manual resizing presents three explicit choices: Simple Resize (Lanczos CPU),
  AI Upscale (ESRGAN model), and Generative upscale (redraw at a larger size).
  The last choice opens a separate exact-source-bound Generate draft for one image;
  it hides Resize-only target, destination field, preview and creation controls. It
  cannot dispatch a Resize job or claim quality improvement. Generate owns its
  model, strength, target, readiness, saved draft and guarded execution; close
  returns to the same Resize choices without publishing a version. The
  inspected-image Image Actions menu now offers a four-goal choice before
  these existing reviews: faithful enlargement, model-based detail enlargement,
  close variation, or substantial change. The detail route means ESRGAN
  enlargement only; it does not claim general blur/noise/damage restoration.
  The two variation goals apply editable low/high change starting strengths to
  separate source-bound Generate drafts, not quality guarantees or launch
  authority. Direct Resize and Remix remain expert shortcuts. The broader
  `EDIT-02` restoration/transformation comparison and output qualification
  remain open. Place model
  selection, Models acquisition access and model/runtime checking beside the
  selected model. Keep exact local-file selection in a nearby optional disclosure,
  not in the novice default view; Preview itself checks the selected model and
  runtime, so a separate Check action is optional. Distinguish selected,
  compatible and runtime-ready states; declared role or a catalog listing does
  not prove execution readiness.
  Get Upscaler Models has one shared implementation reached from manual/automatic
  resizing, Setup AI Models, the upscaler picker and Models. Show task guidance,
  source/license restrictions, download size/destination, explicit download-and-add,
  installed versus runtime-ready states and offline existing-file registration.
  Identify this catalog as local ESRGAN AI Upscale rather than the separate
  generative-upscale method, and point curious users back to one-image Resize
  selection for the source-bound Generate route and its own readiness review.
  Do not imply that installing an ESRGAN model enables generative execution.
  Reuse the canonical registry/acquisition services. Setup and Models install only;
  Use Model explicitly applies a verified choice in a selection workflow. Catalog
  close refreshes the picker while preserving the previous selection on cancel.
  When exact model selection finds that a registered file is missing or changed,
  keep the current request and pending declaration unchanged and place Locate
  Exact Copy beside a plain-language explanation. The existing guarded copy
  review starts in an available recorded folder, adds only a verified matching
  location after approval, and returns to the same pending model. Cancel remains
  inert; the user must choose Use Model again to recheck and apply it. Registry,
  protection, declaration and managed-pack failures must not be mislabeled as
  this file-location recovery.
- Manual resize is one shared image-context/selection workflow, not separate
  Ingest and Dataset implementations. Preview exact scope, source and target
  dimensions, method/adapter/model and revision, quality/format/color/alpha and
  Metadata consequences, output destination, derivative/original relationship,
  collisions, estimated time/GPU/storage, cancellation boundary, and recovery
  before execution.
- Automatic upscale and downscale are separate, off-by-default permissions.
  Enable either only after its manual path and recovery contract pass and the
  user chooses an explicit derivative or verified-backup policy. Crossing a
  threshold never authorizes replacement of an original by itself. A finished
  derivative returns through normal inventory and resolution classification;
  do not recursively resize it merely because another enabled threshold matches.
- Preserve originals by default and reuse `EDIT-01` version/derivative identity,
  `PERF-03` coordination, `DATA-01` stale guards and recovery, content-safety
  controls, and the shared gallery/issues surfaces. Adapter absence, damaged
  components, unsupported formats, read-only/unavailable files, cancellation,
  restart, and partial failure must preserve browsing and the read-only policy
  report while clearly withholding unsafe resize actions.

The current Ingest preparation and manual-review workflow intentionally excludes
this planned policy until `AI-02` completes. Its existing Image Knowledge states
must not imply that preferred-resolution inspection already ran.

## Preferred image formats and conversion

Planned under `EDIT-01` / C11; the
[format conversion contract](IMAGE_FORMAT_CONVERSION.md) defines preservation,
codec qualification, Prepare sequencing, automation and completion evidence.
The current resolution candidate's PNG output does not complete this workflow.

- **Rules & Automation → Image Format** owns a preferred format and independent
  trigger permissions; Setup owns codecs/storage readiness. Default to **Keep
  original format** with automated conversion off. Context actions support
  **Convert Image… / Convert Selected Images…**, including already-prepared
  images, with visible per-job override and exact scope.
- Present format/variant choices with concise pros/cons, lossless/lossy settings,
  alpha/color/precision, Metadata and intended-tool compatibility. Distinguish
  installed/qualified support from unavailable catalog entries. Provide
  **Recommend for my goal…** for preserving, editing, training, sharing, storage
  or transparency, explain constraints and alternatives, and separate **Use for
  this job** from **Save as my preference**. Unknown or conflicting requirements
  produce conditional guidance or **No compatible recommendation**, not a guess.
- Keep manual actions, read-only suggestions, **During Prepare Images**, and
  **Automatically after library checks** distinct. A preference or recommendation
  grants no automatic write permission. Preview effective settings, source/result,
  dimensions, quality effects, destination, estimated total space and recovery.
- Show **Embedded and verified**, **Preserved in linked records/original**,
  **Updated for this derivative**, and **Cannot preserve** separately. Full-family
  preservation is not a promise about a standalone raster. Hold unsupported
  consequences; keep advanced detail and explicit loss/alpha choices accessible.
- Keep format preference status separate from resolution, quality, knowledge
  completeness and training readiness. Prepare reports knowledge and conversion
  outcomes separately, retains useful completed work, and offers scoped recovery.
  Reuse the shared gallery, derivative preview, job/results and normal Ingest
  handoff; preserve source memberships and make the selected output identity clear.

## Editing, saving, and recovery

The temporary **Tag Details** dialog groups related field edits into **Save
Tag**; closing also completes a valid pending edit, while failures keep the
draft and offer explicit discard. Native close and Escape use that same guard.
An existing Tag Details dialog also offers **Discard Tag Draft**
without closing: it restores the last loaded saved Tag fields, while a completed
save becomes the new baseline. This is not an undo of saved Tag, Character
Knowledge, or Category Workspace changes; those remain separate authorities.
This scoped dialog completion supersedes per-field autosave there; Category
Workspace and typed Character Knowledge retain automatic saves. Character
category saves bring Character Knowledge into view. Preserving the same Tag's
former preferred name during rename is compatibility, not a new alias-owner
decision; genuinely new aliases keep the reviewed identity path.

Keep a direct Character Knowledge record action beside a designated Tag's
category, including after its record is linked. Under the requested automatic
setup policy, saving an individual Character Identity/Source designation or
opening its Character Knowledge editor reuses an existing reviewed link,
attaches one unambiguous exact preferred-name/declared-alias match, or creates
a minimal record using the exact Tag spelling. Source, identity subtype and
descriptive facts remain unset/unknown unless already known; parentheses never
establish source authority. Perform one bounded background setup through the
canonical bridge/record writers, with detached authority, saved-Tag and category
freshness checks, backups and verified persistence. Uncertain matches, reviewed
exclusions, role conflicts and occupied links require the existing exact-Tag
review; no automatic competitor exclusions or bulk library sweep is allowed.
New Character Identity creation defaults to automatic setup while retaining
**Keep reusable Tag only** and explicit link/create choices. Preserve pending
Tag edits, failed-setup retry, and separate image Save Changes. The linked
inline editor replaces the missing-record state after setup; Outfit creation
retains its existing explicit workflow. **Character Source** means a series,
world, or other origin; evidence citations belong under **Notes & References**.

Native Character–Tag bridge/setup admission stays outside the Character Knowledge
transaction lock and spans validation, detached loading, delegated creation,
write/rollback, verified reload, terminal receipt and return. Background requests
retain the exact native binding; changed or foreign profiles are held before
work. The saved Tag stays saved when linked-record setup is held, with visible
retry guidance and an enabled editor after worker completion. This does not
qualify standalone Character writers, legacy receipts or cross-phase retirement.

A complete single-Tag dependency change updates page presentation without a
global workflow-cache clear or synchronous reload of the same verified Tag
authority. Derived completion rechecks exact Ingest/Dataset members; indexed
new-name evidence includes images that did not previously know that identity.
Unknown/stale coverage retains conservative checks and recovery. Actual global
rule changes continue to invalidate their dependent results.

Reusable storage, parsing, reconciliation, and automation belong in `core/`. Qt pages coordinate services and present decisions; they do not define competing schemas.

Image-save refusals must state their actual cause visibly and retain pending
edits. A long failure uses a bounded summary with keyboard-accessible full
details. An identity blocker names affected values and brings the existing
reviewed repair action into view; it must never be described as lost write
access unless that is the actual cause.

- Make the persistence model obvious. Reusable System Knowledge uses automatic
  save at the end of each validated user action. Consequential actions still
  preview impact or use a temporary arrangement window, but confirmation or
  completion is the transaction boundary rather than a persistent manual
  **Save Changes** queue. When embedded Metadata review precedes an image save,
  use **Continue Save** / **Return to Editor**, explaining that returning keeps
  image edits pending. An optional Metadata-only update after saved image data
  instead uses **Update Metadata** / **Skip Metadata**; skipping does not undo
  saved Image Knowledge or TXT. Retain exact preview details and existing
  backup/verification guards; do not imply atomicity across separate writes.
  Operational jobs that touch many user files retain one
  visible submit boundary with preview, progress, cancellation, and recovery.
- In a private development build, the automatic-save working layer is also the
  release-candidate authority. Every saved reusable difference must remain
  visible to the private promotion workflow until it is promoted or explicitly
  excluded. Distribution gates fail closed while that difference exists; public
  builds retain ordinary user overrides and contain no promotion controls.
- A deliberate bounded action such as a completed drop, confirmed destination
  picker, accepted structural preview, closed arrangement tool, or committed
  valid relationship is its own automatic-save boundary. Validate the complete
  operation first, write it as one atomic recoverable transaction, and show
  **Saving**, **Saved**, or a recovery error. Undo and Redo may remain available
  for convenient correction and persist the complete inverse/forward
  transaction; they must not create hidden unsaved state. A failed automatic
  save reloads the verified live authority instead of leaving a stale manual
  retry loop.
- Tag Details sends an immutable single-record/relationship request to background
  work through the existing verified storage services. Show Saving immediately,
  hold conflicting edits/close until the receipt is delivered, and stage a new
  image Tag only after verified creation. Recheck exact saved authority before
  publishing; a failed or stale save reloads authority off-thread while retaining
  the draft. A durable save remains saved if later UI refresh fails. Prepare
  vocabulary palettes outside the UI thread or through bounded owner-thread
  preparation; keep cached-image impact outside the UI thread. Stale impact
  means unavailable coverage, not zero affected images. Closing an unchanged Tag
  editor checks saved inputs without rebuilding the Category Workspace.
- Native Other Names, Base & Composition, Constraints, Broader Tag and Also Means,
  and Allowed Details writes retain their exact Knowledge-profile recovery
  admission through rollback, verified reload, terminal receipt and return.
  Direct recovery checks admission before enumerating records. A supplied
  compatibility snapshot cannot downgrade a bound workspace or authorize a
  different profile's Relationships destination. Batch apply/Undo retains that
  same protection through facade reload. These boundaries do not by themselves
  qualify rule conversion, legacy recovery records or other writer families.
- Private Future Defaults promotion derives recovery admission from its actual
  application profile, before validation, and holds it through rollback,
  terminal recovery status, final promotion manifest and return. A refused
  operation preserves checked proposals for review. Manifest publication failure
  is unconfirmed completion, not an unconditional participant rollback promise.
- A verified plain Tag creation may adopt only its new record while retaining
  unchanged live records. No live records cross the save-worker boundary.
  Prepare private maps and canonical services before publication, checking exact
  source receipts and live map/generation again after queued preparation. Only
  the new record receives inherited ordering; unchanged records are read-only
  throughout preparation. A clean staged workspace uses a separate single-use
  prepared/active/retired ownership transfer, never shared mutable live records.
  Stale sources, staged edits and unsupported projections retain full reload
  and draft/recovery paths. Dispose queued preparation on shutdown.
- Do not label an image-local free-text value **Create New Tag**. **Create New
  Tag...** means creating one reusable stable System Knowledge identity through
  the shared tag editor, with duplicate/tombstone checks and initial details
  completed before the explicit create transaction. When launched from an
  image, successful reusable creation may then stage that known tag on the
  image, but the UI must disclose the independent System Knowledge save and
  image-save boundaries. Cancellation creates neither record nor association.
  Unknown source values may remain exact unconfirmed evidence, but there is no
  separate confirmed image-only or **Add Unlisted Tag to This Image...** path.
- Every confirmed SDXL Tag on an image resolves to exactly one reusable stable
  System Knowledge identity and therefore offers **Open Tag Details...** from
  its context and keyboard actions. Accepting a previously unknown finding or
  manually entered value must create or resolve that identity through the
  shared canonical-name, alias, ignored-record, and tombstone checks before
  staging the image association. Existing confirmed values without a resolvable
  record enter a bounded, recoverable reconciliation instead of remaining
  uneditable; ambiguity stops for review. System Knowledge lifecycle actions
  must not orphan confirmed image facts. Preserve the exact source spelling and
  provenance as evidence, and keep the independently saved System Knowledge
  transaction distinct from the staged image association.
- In the universal image-data editor, give each Image Knowledge type one
  canonical review-and-edit workspace. **Tag Manager** contains confirmed and
  pending Tags, tag conflicts, AI Tag actions, and tag additions;
  **Descriptions** contains confirmed and pending Descriptions,
  description AI actions, and prose-specific ignores. Keep cross-type incoming
  and suppression status visible above those typed workspaces and keep each
  outstanding-work count on the tab that owns its decision; do not retain a
  hidden or visible duplicate review-summary component. A routed batch Tag
  conflict belongs inside Tag Manager's visible **Review Pending** workspace.
  Keep focus handoff, staged save/cancel behavior, and raw evidence intact.
- A review decision and an external-source correction are different actions.
  Accepting selected description findings into an editable result records which
  exact attributed findings were **Used as edited**, so save/reopen does not
  offer their original wording again; it still preserves their raw TXT,
  Metadata, or AI evidence. **Ignore on this image** durably rejects that exact
  evidence for this image without rewriting its source. Actual **Remove from
  Training TXT...** or **Remove from Metadata...** actions are separately named,
  source-specific Automation handoffs with exact-value preview, stale guards,
  backup, verification, and recovery. Combined-provenance rows keep each source
  independently selectable, and removing a separately confirmed Image Knowledge
  value requires an explicit paired correction.
- Within **Tag Manager**, keep confirmed tags continuously visible as the
  current-image context and shared drop destination. At the normal 1180×760
  editor size and wider workspace widths,
  place **Review Pending** / **Add Tags** on the left and confirmed Tags on the
  right, with a draggable divider and independent scrolling. Stack confirmed
  Tags above the source pane only when either column would be too narrow for
  its wrapping controls and readable chips; preserve
  deliberate proportions for each layout and the existing preview divider.
  Put search, root category, subcategory, conflict view, and Favorites/Recent
  together above both panes. Every displayed Tag surface uses those same filters,
  including pending findings, related suggestions and the Add Tags results;
  category scope includes descendants. Retain filters across source-tab changes,
  and clear selections hidden by filtering before enabling selection actions.
  Keep unresolved-category findings available under **All Categories** without
  guessing their category. Show filtered review counts against the full total.
  The Review Pending count combines raw Tag findings and related suggestions,
  which share the review chip flow and **Add Selected** action. Under compression,
  scroll the Review Pending findings region
  independently while its selection actions remain visible in a fixed footer;
  do not allow either review type's chips, state, or actions to overlap.
  Keep the confirmed-conflict notice compact; **Show Conflicts** reveals the
  full explanation and involved Tags, clearing narrower filters as needed.
  Switching secondary tabs preserves compatible selection and staged edits.
  The outer Tag Manager tab
  still aggregates pending, conflict, and related attention, and no secondary
  tab introduces a separate save boundary.
- Label the secondary comma-separated entry action **Paste Tag List...**
  so its distinct bulk purpose is visible before disclosure. Existing-tag
  discovery remains in **Add Tags**, while deliberate one-record creation
  remains **Create New Tag...**; all three paths retain the same reusable stable
  identity and staged image-save boundaries.
- A bulk preferred-captioner upgrade must preview separate **Fill empty**,
  **Upgrade prior model output**, and **Needs review** groups before submission.
  State the configured old and preferred model identities and the exact
  authority rule; never imply that longer, newer, or more hardware-intensive
  prose is inherently better. Automatic replacement is eligible only for one
  unchanged confirmed value exactly attributable to the prior model on the same
  image, while multiple, edited, mixed-source, stale, or unmatched values remain
  reviewable. Keep the prior output and decision history, mark automatic results
  as provisionally prepared, and expose cancellation, per-image explanations,
  recovery, and whole-batch undo.
  The first bounded implementation uses one shared, screen-bounded dialog from
  the Ingest and Dataset selected-image **Actions** menus. It also shows
  **Already preferred**, names the current and preferred captioner sources per
  row, and keeps every held case visible instead of silently skipping it.
- Use one shared **Run AI...** dialog for an active image or explicit image
  selection from every Dataset, Ingest, editor, and gallery entry point. Keep
  AI work discoverable through a contextual **Run AI… (N Selected Images)** action beside
  the selected-image preparation controls in Ingest and Dataset; retain the
  card menu as an expert shortcut, not the only visible route. Hide this action
  without an explicit selection, and distinguish its AI-only review from
  Prepare's TXT/Metadata intake without duplicating the dialog or executor.
  Keep a failed-only retry review open with a durable no-work-started explanation
  when another task temporarily owns job admission; clear that hold on success.
  Keep AI Tags, AI Descriptions, freshness reuse, force-rerun, safe-consensus, estimate,
  progress, cancellation, and typed review-workspace handoff identical. Its
  durable completion view reports completed, partial, already-current,
  conflicted, and failed counts with per-image explanations through a bounded
  model/view table; cancellation retains exact completed outcomes and explains
  unfinished work. When a complete result contains exact failed image outcomes,
  offer a separate failed-only review that carries the submitted choices but
  starts no work on open. Keep the original report and saved history available;
  exclude partial, conflicted, cancelled and history-interrupted outcomes from
  this shortcut. Recheck current storage and job admission before a deliberate
  new run, give that run its own history, and return only its reviewed findings
  after the dialogs close. The table must identify prior outcomes after a retry.
  For the initial run too, a missing AI model may open Setup, but returning
  never launches the retained request automatically. Keep its selected images
  and expert options visible, identify whether setup is still needed, and ask
  for a fresh explicit **Run AI**. Read-only saved-history admission happens
  before setup is offered; its provisional operation is discarded on return or
  changed scope. A later Run rechecks current image/storage scope and
  capability before retaining an operation or admitting a job. Cancellation
  or changed scope writes no history and starts no task.
  If an image disappears during Setup, show a complete no-run-started explanation
  in the retained review and direct the user to close it, refresh the source
  workspace, reselect current images and reopen Run AI. An expert who restores
  the exact source may deliberately retry the same review. Do not describe an
  initial Run as a failed-image retry or trust a stale Dataset availability
  snapshot when the selected file is no longer present.
  If Setup closes while models are still missing, retain the selected images
  and advanced choices, say that no work started, and explain that another
  deliberate Run AI opens Setup again; after readiness, a separate Run remains
  necessary. Closing the review writes no history or AI evidence.
- Keep one canonical identity-grounding rule in every shipped editable
  JoyCaption preset. A known character and franchise or series may be named
  only when distinctive visual evidence makes the match highly confident;
  otherwise describe visible traits and leave identity unspecified. Never infer
  identity from art style alone. Generated names remain attributed AI evidence,
  not confirmed Character Identity or Character Source authority. Upgrade only
  an exact saved copy of a superseded default; preserve every customized prompt.
- `AI-03` vision-language reconciliation extends that shared AI/preparation
  workflow rather than creating another page. Present batch outcomes as
  **Strong agreement**, **Safe additions**, **Likely corrections**, and
  **Complex or uncertain**, with exact counts, impact-first reasons, cited
  source evidence, and one direct protected-image/editor handoff. Strong
  agreement may lower attention but must say **Provisionally reconciled**, not
  reviewed or confirmed. Compatible low-risk outcomes may use a previewed batch
  decision; identity, subject count/ownership, mixed consequences, and uncertain
  cases remain focused per-image review. Within Description review, classify
  each exact finding as **Already covered / alternate wording**, **Adds a visible
  fact**, **Contradicts**, or **Uncertain**, cite both the compared text spans and
  independent visual observations, and seed one editable canonical result that
  states every supported fact once. Keep paraphrases as attributed evidence
  rather than extra confirmed prose. Preserve the clear
  new/current/editable-result direction, staged save/cancel, and content reveal,
  and report decisions avoided plus accepted useful results per review minute in
  evaluation rather than celebrating raw suggestion count.
- Treat downstream coherence as part of every validated System Knowledge
  action, not as a special case for deletion. Before saving, classify each
  affected consumer by authority: block stable-ID orphaning or ambiguity; update
  rebuildable indexes and presentation caches automatically; offer a reviewed
  Image Knowledge correction when confirmed facts need to change; and mark
  derived TXT, Metadata, or organization projections stale with direct,
  separately submitted update jobs. The completion state names what remains
  current, what was refreshed automatically, and what optional work is waiting.
  Dashboard keeps a persistent **Review Related Updates...** summary.
  Related Updates opens a persistent checklist even for one saved step, with
  saved changes, count uncertainty and a direct scope-preserving check beside
  each step. Optional recovery uses a separate compact **Review Last Tag
  Update…** link; recovery alone never keeps the pending banner visible.
  Each optional caption, Metadata or organization step offers **Dismiss
  Reminder**: explicitly skip that unchanged saved reminder without claiming
  files are current, changing files, or removing recovery. Later Tag changes
  may create new reminders, and Dataset retains the original jobs. Identity
  correction and interrupted recovery are not dismissible projection steps.
  Refresh the list
  after completion; a fully verified current preview may retire only its own
  unchanged target revision without asking for a no-op write. Partial, blocked,
  cancelled, interrupted-recovery and newer results retain the step.
  Each exact waiting job remains with its owning contextual workflow without
  merging their distinct authorities.
  For example, changing category or tag output order does not reorder
  user-reviewed Image Knowledge facts: it shows the affected image count and
  offers **Update Captions...**, **Update Metadata...**, and **Review
  Organization...** as applicable. A category membership or presentation
  change refreshes derived search and display state automatically; a change to
  the truth or stable identity of an image fact uses **Update Matching
  Images...** instead.
- Keep **Update Matching Images...** persistently discoverable in Dataset's
  image-maintenance workflow. With no selected tag, it audits the current
  working library for confirmed values whose stored spelling or stable identity
  no longer agrees with current System Knowledge; a Tag Details or lifecycle
  action opens the same job prefilled to the affected stable IDs. Before a
  canonical rename, alias removal or reassignment, duplicate merge, or record
  removal can leave image values stale or orphaned, show a brief impact overview
  with the exact System Knowledge change, matching-image count, safe automatic
  replacements, and unresolved, stale, read-only, or ambiguous counts. Offer
  the previewed matching-image correction directly; allow unchanged image
  spellings only when their stable identities remain valid, and block a removal
  that would orphan confirmed facts until they are explicitly corrected.
  Library-wide correction remains a separate submitted job with exact image
  changes, progress, cancellation, stale guards, recovery, and separately
  chosen TXT/Metadata projections. A System Knowledge save must never silently
  rewrite the library.
- Treat adding an alias as an identity lifecycle action regardless of whether
  it begins in Tag Details, startup vocabulary intake, an image finding, TXT,
  or Metadata evidence. Before saving, resolve the proposed spelling across
  canonical names, aliases, tombstones, and the current indexed source map. If
  another live System Knowledge record already owns it, do not steal or
  duplicate the name: show both stable identities and hand off to **Merge
  Duplicate Tags...** with an explicit canonical survivor. If the spelling is
  unowned, show how many images contain it as confirmed Image Knowledge and how
  many current TXT, Metadata, or AI observations use it before attaching it to
  the selected canonical identity.

- Present one effective relationship authority across Tag Details, focused
  typed-record editors, and **Manage Relationships**. Tag Details owns an
  individual Tag's relationship changes; the appropriate Character/focused
  record editor owns a non-Tag endpoint's individual changes. **Manage
  Relationships** is the many-record batch and audit workbench, not a parallel
  individual editor. One selected result opens the exact owning section in one
  action. All surfaces resolve the same canonical service and never maintain
  parallel editors. If a legacy record has not yet been retired,
  show it with a visible compatibility/migration state in the universal list;
  do not leave an enabled per-Tag control writing an inline field that the
  universal workspace omits. Symmetric constraints show the same members from
  every endpoint and save/disable atomically. A compatibility adapter is
  read-only and cannot masquerade as the current editor.

- Keep attributed **Meaning & Usage** discovery report-first. **Find New
  Knowledge…** may count a bounded local evidence inbox, but it creates Review
  questions only when the person chooses **Queue Attributed Meanings…**. Review
  Center shows the current reviewed summary beside one selectable proposal and
  lists up to 50 supporting source identities, versions/pages, retrieval times,
  freshness states, and ranking confidence per proposal, followed by the count
  of any additional observations retained in the bounded inbox. Conflicting summaries remain
  separate choices; approval and rejection are explicit. Tag Details keeps the
  current autosaved summary on Basics and shows **Review Proposed Updates…**
  only as an exact-task handoff when its stable Tag has pending evidence. Long
  source labels and URLs must wrap or elide rather than expanding the supported
  1080p layout.

- Keep local **Broader Tag** repair report-first as well. **Find New
  Knowledge…** opens **Review Broader Tags…**, a bounded ready/held report over
  exact reusable-pattern findings. It shows source and target Category paths,
  proposed Category impact, pattern source, evidence, confidence, before/after
  authority, and downstream effects. Only one explicitly selected ready or held
  row can create a Review Center question. Review Center
  compares the empty/current canonical relationship with the proposed source
  and target, both category paths, pattern source, evidence, confidence, and
  downstream effects. A target outside the saved source Category path or a
  candidate coupled to Category repair requires a second confirmation naming
  the exact effect. Category repair and canonical specificity save atomically;
  cross-Category specificity leaves the source Category unchanged. Tag Details
  shows an
  exact **Review Broader Tag Proposal…** handoff only while its stable Tag has a
  pending question. Long paths and evidence wrap within supported 1080p.

- Include exact legacy Modifier Role evidence in the same local discovery
  summary without creating another queue. **Review Modifier Roles…** opens
  **Manage Relationships → Migration & History → Review Migration** directly,
  where the existing bounded table owns source fingerprints, ambiguity,
  current authority, and the explicit retain/change-family/ordinary preview.
  Discovery reports the current review-required count only; it never chooses a
  family from a name or alias, and the handoff must remain within supported
  1080p.

- Keep Category Base discovery in a dedicated non-writing preview before the
  existing autosaving Category editor. **Review Category Bases…** lists every
  exact candidate, with Category path, proposed Base Tag, exact identity
  evidence, affected direct members, retained Tag-specific Broader Tags,
  before/after semantics, and any new-target or descendant hold reason. Opening
  one candidate selects the exact Category and shows that context above the
  editor without prefilling the Base picker. **Apply Proposed Base Tag…** is a
  distinct confirmation: it must revalidate exact identity, direct membership,
  current authority, selected direct-or-descendant scope, retained overrides,
  and the complete branch Base-result comparison, then use the existing
  recoverable autosave and Undo/Redo path. Stale candidates disable or fail
  closed. New-target or descendant findings enter this broader explicit path
  only from their held report row. Category Details owns the explicit scope
  control: new Base selections and held candidates default to
  **Direct members only**, while **Direct and descendant members** is a
  deliberate reviewed choice. Existing unscoped personal authority retains
  legacy descendant behavior and is labelled as such until edited; shipped
  defaults carry explicit scope. Scope changes reuse the ordinary recoverable
  Category autosave and Undo/Redo path. The preview and handoff must fit
  supported 1080p.

  Organize that workbench into stable task sections for **Names & Meaning**,
  **Reusable Details**, **Compatibility**, **Characters**, and **Migration &
  History**. A section scopes its results, filters, explanations, and commands
  to one understandable job; do not put every type, review state, lifecycle
  state, editor, and handoff into one generic form. The inventory defaults to
  active relationships and treats disabled records as explicit history,
  independent from migration/review state. Present each result in one repeatable
  structure: endpoints, relationship type, authority/source, review state, and
  active/history state, with exact shown and matching counts. Sort by visible
  meaning and endpoint rather than opaque ID. Hide unavailable save/reset
  actions on source-owned rows and expose the correctly named owner handoff. A
  destructive-looking direct-policy reset must first name the current authority
  and the exact default, foundation, inherited, or unset result, then reuse the
  relationship kind's existing recoverable transaction rather than creating a
  second writer.

  Workbench batch actions default to the exact selected Tags or typed records.
  Offer explicitly counted visible/all scopes only when the relationship kind
  can apply one coherent decision across that scope. Preview every canonical
  addition/update/disable, compatibility projection, hold, exception, and
  unchanged item before one atomic recoverable transaction. Reject unsafe
  mixed endpoint kinds or meanings with a specific explanation. Never simulate
  a batch through repeated one-record saves; validate the combined graph, stale-
  guard every authority, write and read back the complete batch, and restore the
  exact before-state on failure. Keep selection, search, paging, Undo, keyboard,
  and accessible-count behavior bounded at 20,000 records.

  Migration reporting and the universal list must use the same canonical
  representative matching. Keep the complete report-only inventory distinct
  from records whose writer is implemented, and let the report open a bounded
  migration-state filter rather than implying every legacy row can be applied.
  A reviewed record leaves that queue only after its complete authority and
  compatibility transaction succeeds; never infer shared semantic decisions
  merely to offer a bulk migration.

  Character Source, Associated Character, and Version Of are owned by the
  focused typed-record editor in Tag Details, which writes canonical authority
  and the typed projection together. Their universal rows are read-only and
  hand the exact representative Tag back to that editor, or to Character Tag
  review when no representative exists. Other Appearance and Species / Trait
  require an exact focused individual-editor home before the universal
  workspace's generic editor is retired; the batch workbench may not remain
  their accidental one-record editor. No unrelated typed-record autosave may
  revise or clear a relationship merely because it is displayed.

  Startup character-name proposals must reuse the same tag-rooted stable-ID
  resolver. An exact typed alias or a short name unique within one exact
  Character Source may disclose one compatible canonical Character Identity
  target, but the row remains **Decide Later** until the person chooses **Use
  Existing Tag**. Preserve composite names for outfit/variant review instead of
  aliasing them to the base identity. Parentheses alone, ambiguous sources,
  conflicting owners, and missing reviewed links must leave the target unset.

  After the reviewed alias transaction, offer **Update Matching Images...** for
  confirmed facts that still display the alias. Its unambiguous automatic
  correction replaces the displayed value in place with the canonical name,
  retains the same stable ID, owner/group, user order, decisions, and
  provenance, and collapses only a duplicate occurrence of that same identity.
  Exact raw observations remain unchanged. App-managed TXT and Metadata updates
  remain separate previewed jobs, while external source values remain evidence
  unless the person explicitly submits their exact correction. Publish the
  cached unresolved count to Dashboard as **Alias cleanup available**, with a
  direct **Review Alias Cleanup...** action that opens the saved scope and
  starts its read-only matching-image audit. Merely opening Dashboard must not
  rescan files. Clear or reduce the notice as verified jobs complete, and keep
  stale, read-only, ambiguous, or conflicting images visible rather than
  reporting false completion.
  Image Tag identity maintenance opens in one separate shared window; do not
  present **Correct image facts** as a routine Dataset tab or retain a permanent
  matching-image menu command. Dashboard shows the entry only for saved pending
  work, or labels it **Review Last Tag Update…** when only recovery remains.
  Completing maintenance clears its attention state without losing the recovery
  route. Opening recovery starts no scan, and the operation journal remains the
  authority for whether restoration can proceed. Contextual Knowledge lifecycle
  handoffs retain their exact scope and the same preview and confirmation.
- A tag-add palette defaults to candidates currently **Eligible to add**.
  Evaluate eligibility against the complete staged state before paging or
  rendering: omit already-present identities and candidates that would create a
  canonical diagnostic conflict from the ordinary view. Report exact hidden
  counts and provide deliberate **Already on this image** and **Conflicts**
  inspection views rather than silently losing those results. An exact search
  that matches only hidden candidates states why and offers the corresponding
  view. Already-present identities are never duplicated; conflict candidates
  explain the rule and involved values before any resolution choice.
- Treat a known-tag palette as a browsing and selection surface, not a
  one-click mutation surface. Ordinary left click and keyboard focus may select
  or inspect a choice but must not stage an image edit. Require either drag/drop
  to the confirmed-tag region or an explicit **Add to This Image** context
  action, reachable by right click and Menu/Shift+F10. Both deliberate paths
  must share the same eligibility, identity, ignore-restoration,
  conflict-resolution, undo, accessibility, and staged-save boundary.
- Apply category, child-category, alias-aware search, favorites, recent, bounds,
  and paging to the eligible result set consistently. Recompute eligibility
  after staged add, remove, undo, ignore, restore, or conflict resolution while
  preserving the active scope, focus, and scroll position.
- Route every prospective diagnostic conflict through the same resolution
  prompt regardless of whether it came from a palette, visible add command,
  context action, keyboard action, or drag/drop. Name the rule, proposed tag,
  and all existing involved tags, with **Replace Conflicting Tags**, **Add Both
  (Keep Conflict)**, and **Cancel** choices. Cancel is the safe default.
  Replacing stages the exact disclosed removals and addition as one undoable
  image edit while preserving evidence and external files. Adding both keeps
  the visible conflict active and does not silently create a lasting exception.
  Multi-selection must disclose and resolve every distinct conflict group or
  reject the operation; never apply a compatible subset silently.
- Dataset selection Actions place **Plan Training Dataset…** before direct
  **Export Training TXT…**. Planning begins from exactly the visible ordered
  selection, requires a plain-language goal, reuses a named caption/target
  profile, and runs actual source inspection through the shared cancellable
  Dataset operation lane. Its first review keeps Image Knowledge completeness,
  selected-profile readiness, source-file preflight, and goal/dataset
  observations separately named; it never presents one quality/confidence
  score. Candidate rows are bounded and progressively disclosed, oversized
  manifest views retain exact selection/profile fingerprints and counts, and a
  changed selection holds the result. This action does not write captions,
  Metadata, images, trainer files, or Image Knowledge. The review may record an
  explicit include/exclude and
  training/validation/holdout override only with a non-empty reason, and must
  allow returning to the current recommendation without rereading every source.
  **Save Draft…** is a distinct user-authorized coordination-state write: the
  complete source-neutral plan is saved atomically with verified read-back,
  stale-writer refusal, and a recovery copy under user data. **Resume Training
  Dataset Draft…** resolves only the saved stable library identities and
  re-inspects their current bytes. Unresolved opaque/local selections block the
  resume; the UI never substitutes the current selection or a compatible subset.
  **Dataset Evidence** is a separate read-only tab. It shows the versioned split
  rule and seed, recommended versus overridden roles, exact group integrity,
  and count/denominator findings for caption diversity, repeated-caption
  balance, caption-term co-occurrence, resolution/aspect buckets, literal goal
  coverage, and filename leakage. These remain named observations rather than a
  quality/confidence score. Byte-identical candidates share one recommended
  role; a reasoned override may split them only with a visible leakage caution.
  Missing authoritative derivative or perceptual evidence is displayed as a
  limitation and never as a passed check. Activating or double-clicking a
  finding may focus an affected candidate, but stable identities—not filenames
  or paths—route it.
  **Similar Images** keeps cached byte equality, decoded-pixel equality and
  perceptual observations separate. Bind every covered row to the exact
  inspected source hash and mapped library identity; disclose cache gaps,
  comparison range, bounded coverage and reviewed-distinct status. Pair rows
  page at 100 and route either exact candidate into the existing inspector.
  The frozen-scope **Compare Similar Images…** handoff reuses the protected
  Duplicate Review and its exact Keep Both/Undo boundary. It cannot broaden the
  scope, edit image data, organize or recycle files. Return revalidates sources
  in the background and preserves draft identity, overrides and valid permission
  decisions; cancelled refresh or drift keeps the prior review held for retry.
  Cancelling comparison setup leaves the unchanged plan usable.
  Only byte-equality drives automatic split groups in this bounded integration.
  Candidate review renders at most 100 rows and one shared protected preview.
  Filename/caption search and decision filters change only the view of the
  frozen plan. Previous/Next and a directly addressable page control replace
  cumulative row creation. An affected-image jump loads its page directly;
  when a view filter hides that image, clear the filter visibly without
  broadening the plan. Refreshing an override retains that stable image and
  its page when it still matches. The next-action summary navigates to evidence
  or the existing package preview; it never supplies permission, changes roles
  or starts a write. Candidate overrides belong beside the candidate list;
  permission and setup actions belong in their respective tabs. Detailed
  limitations remain readily available in Manifest Preview.
  The retained review uses a bounded host, not a whole-dialog scroller. Keep its
  goal, source and frozen/inspected counts, current next step, task navigation,
  status and completion actions visible. Training Setup scrolls its substantial
  details independently while Configure Handoff stays reachable. Preserve exact
  task objects, candidate selection and scroll position. Put repeated full
  workflow context and detailed saved-draft differences in Manifest Preview;
  retain concise changed-evidence and failed-save notices in the default view.
  Save Draft remains secondary beside Continue/Close; only Continue is the ready
  package action, not a duplicate button in the header. Preview, package creation
  and starting training retain distinct explicit confirmations.
  Typed finding actions open the matching canonical Image Knowledge,
  Descriptions, Characters
  or Metadata tab, or navigate to the applicable permission/profile/setup
  review. Layer headers select a finding before acting. Search and page Enter
  complete that input without activating a dialog default action.
  The editor opens in the background over the retained training review. This
  route saves only Image Knowledge; source bytes, embedded Metadata and
  Training TXT remain separate. Return refreshes the changed candidates through
  the shared operation lane, recomputes whole-plan observations, and restores
  the exact stable image, draft identity, overrides and configuration. Clear a
  view filter visibly when its corrected image no longer matches. A shared
  assessment-context change reassesses the same complete frozen scope. Stale,
  cancelled or failed refresh retains the prior snapshot and holds draft/package
  actions until retry; closing that unfinished review requires an explicit
  discard decision and invalidates the runtime plan. Saved image corrections
  and the prior durable draft remain available. Permission survives only when
  its exact included source/evidence scope still matches. Large draft return
  uses the bounded summary without serializing a full manifest on the UI thread.
  **Source & Permission** is another separate read-only tab. It reports
  creator, source, license, consent or use restrictions, and real-person/privacy
  evidence as either explicitly reported or unknown for the exact included
  scope. Only the versioned `training_permission_evidence` source contract may
  supply reported values; raw Metadata, generator records, content sensitivity,
  and Image Knowledge completeness never imply permission. The user records a
  required-reason **Needs review** or **Proceed for this exact planned use**
  disposition for the complete included scope. Proceed requires an explicit
  acknowledgement while any evidence is unknown. The disposition is bound to
  the exact stable identities, source hashes, and evidence fingerprint, is reset
  when an inclusion or evidence change invalidates that scope, and remains a user
  decision rather than a CollectiGen legal judgment. Per-image removal stays in
  the existing candidate override workflow. Saving this decision updates only
  the source-neutral draft/manifest; it does not modify images, Metadata, Image
  Knowledge, content ratings, captions, or training files.
  **Training Setup** carries a versioned trainer-neutral configuration inside
  that same draft. It explains the declared target family/version and portable
  base-model identity, resolution/bucket/crop consequences, canonical caption
  plus deliberate trigger/class prefix behavior, tokenizer availability,
  repeats and effective exposures, regularization/class-image limits,
  validation roles, expected output/lineage, and broad time/disk/VRAM planning
  ranges. Every recommended default records its exact selection/goal/target
  scope and reason; changing a recommended value requires an override reason.
  Advanced requests remain visible with safe ranges, but the current
  `collectigen.manual-training-package` adapter claims no Kohya_ss, OneTrainer,
  tokenizer, hardware, or base-model compatibility and emits no named trainer
  configuration. That translation remains `TRN-03`; execution remains
  `TRN-04`. A missing portable base-model identity, profile/target mismatch, or
  invalid trigger/class policy keeps future package creation on hold without
  invalidating the separately reported candidate-selection readiness.
  **Continue to Package…** is enabled only after candidate, permission, and
  configuration gates pass. Destination Cancel returns to the same pending
  review, preserving unsaved candidate overrides, configuration and selection.
  Service/setup or background-start refusal shows the error beside that review
  and releases reserved work without saving or building. Only successful preview
  submission retires the review; preview and Build keep their separate approvals.
  Destination selection names one new immutable
  folder outside every configured image library; an existing exact package is
  verification-only, while a collision is held. The preview lists every stable
  image and adjacent canonical caption path, role, effective exposure count,
  loss-aware technical transform, exclusion, split index, manual adapter
  configuration, README, manifest, destination, and conservative staging
  reserve. It distinguishes actual source-preserving normalization from crop or
  bucket requests that only a future compatible trainer may apply.
  Publication writes a durable sibling recovery receipt, creates a private
  marker-owned sibling stage, writes the manifest last, fully rereads its exact
  schema, hashes, decoded image properties, captions, counts, roles, exclusions,
  configuration, and lineage, rechecks source/Image Knowledge/plan state, then
  atomically renames without replacement. Parent identity, reparse points,
  named-library overlap, pending recovery, policy/privacy state, collisions,
  free space, and cancellation are rechecked at their mutable boundaries.
  Incomplete marker-owned staging can be rolled back safely; a verified
  commit-ready stage cannot publish after restart until the same live candidate
  plan is resolved and revalidated. Completion exposes reverify, deterministic
  comparison with named differences, and recovery guidance while stating that
  no trainer, model, download, upload, or training run occurred.
  From Training, an interrupted package is found by the explicitly chosen
  output parent folder, with validated active receipts named by package and
  saved phase; exact receipt-file browsing remains available for experienced
  users. Listing never approves recovery, and opening one performs the normal
  read-only guarded preview. A search refused before launch must stop its
  checking state, restore location and exact-receipt choices, and explain a
  deliberate retry; it must not imply that any package was recovered.
  A commit-ready stage opened without its exact
  saved plan offers **Find Related Saved Drafts**: proposal-only rows with the
  same ordered portable image selection, goal, profile, configuration, explicit
  overrides and permission intent. Derived captions and analysis are rechecked,
  not treated as matching proof. The user explicitly chooses a draft, reviews
  its current plan and a fresh preview for the held destination, then recovers
  only through the exact selected receipt. A changed plan or receipt holds the
  stage; no sibling receipt is substituted. Rollback/finalization phases
  that do not require a plan retain their deliberate recovery action. Exact
  local paths and receipt details stay one disclosure away in the result.
- **Review Trainer Settings…** from a verified package result opens the
  [SDXL LoRA review](TRAINING_ADAPTER_PREVIEW.md). Lead with the goal, exact
  roles/counts and separate package/base/training states. The default Overview
  names the image/caption review action and any unresolved user decisions;
  the full technical readiness list is one explicit disclosure away. Readiness
  rows must expose their full reason and currently available next action on
  selection; hover alone is insufficient. Keep bounded recipe choices, every
  neutral-field disposition, paged exact captions and private configuration
  detail accessible in the same dialog. Recipe edits clear stale views;
  Update Preview rechecks the package and model in coordinated cancellable I/O. Only training images
  enter the proposed subset. The preview itself remains in memory. The separate
  **Prepare Local Training** action requires background validation of installed
  execution-profile assets; missing qualification leaves the manual package
  available. The first **Open Trainer Setup** visit from a pending run must
  create the lazy Setup section and return to the same run without saving or
  replacing its fields. When managed installation is unavailable, the guided
  welcome names **Choose Existing Trainer** directly; expert Setup tasks and
  manual package export remain available behind that route. Preparation and
  run reviews are nonmodal, reuse shared jobs, and
  keep explicit preparation, Start, checkpoint resume and changed-registry
  registration decisions separate. Loading a saved trainer fills missing run
  defaults without replacing an already-entered run name or output folder;
  software locations still come from the deliberately selected Setup. Once
  preparation succeeds, **Review Training Run** is the one primary next action;
  changing any run field invalidates the prepared review and restores the
  separate preparation step;
  cancellation and shutdown wait for confirmed process death. The installed
  qualification covers the exact official SDXL 1.0 base, rank-32 UNet LoRA,
  BF16 training, FP16 output and gradient checkpointing through the pinned
  Windows runtime. Other recipes or bases retain an honest unavailable state
  and manual export; a known catalog model is not automatically executable.
  **Training History…** in Setup's Components and Downloads section uses the
  same shell-owned controller as Dataset. Page saved runs in groups of 100;
  open only the selected retained review and exact package in background work.
  Saved phase labels grant no execution or registration authority. Retained
  runs hide Start and offer explicit recovery, then verified result or checkpoint
  actions. Removing a history entry leaves its saved files available. Keep
  process recovery available from an exact indexed review even when the package
  has changed or disappeared; that partial context cannot verify output, resume
  or start training. Restore the exact package before reopening those actions.
  Keep
  software paths under Advanced during new preparation; loading saved Setup
  must preserve intervening edits and remain cancellable.
- **Trainer Setup…** in Setup's Components and Downloads section loads reviewed
  profile/catalog metadata in background work. Default to **Guided setup** with
  **Set this up for me** when a reviewed managed plan is supported. Show plan
  review, installation/checking, and verified trainer selection as explicit
  stages; do not imply opening a plan has already checked the machine or installed
  software. The review shows download size, installed size, storage allowance,
  destination, cost consequences, and unavailable estimates before confirmation.
  **Advanced setup** offers named Existing Software, Offline Transfer, Recovery,
  and Software Details tasks instead of mixing those decisions in one scroller.
  Manual export stays with the existing-software alternative. Export and
  rollback each show the same bounded exact-generation choice directly beside
  their own review action; task switching preserves it and the pending guided
  plan/result. A failed review offers a direct Recovery route. Show confirmation
  and selection only beside their reviewed context. Full license
  fields can contain legal notices: keep them complete in the bounded, scrollable
  software details viewer, paging long evidence without dropping it, rather than
  expanding ordinary labels. Keep long selected filesystem paths in one-click
  exact plan details; the default review names the retained generation and
  destination filename without a JSON/path wall. Offer managed preparation,
  compatible existing software and manual export with explicit versions,
  source/hash/license evidence and costs. Missing qualified profiles leave only
  manual export available. Confirmation places exact reviewed work in the shared
  Setup queue; monitoring must not block a worker while waiting for that queued
  operation. Closing the chooser leaves confirmed queue work running; cancellation
  remains explicit and waits for the process/copy boundary. The main panel shows
  current queued, running, cancelling, failed or verified state without stale
  failure text after success. New generations require a separate activation
  review. Saving the selected trainer and tokenizer/output folders re-verifies
  final-location native health and uses the shared stale-guarded Setup selection
  service; staging health alone cannot authorize the saved active choice.
  When Setup was opened from a pending SDXL or Anima training run, a verified
  resource save returns to that same review with the entered run choices
  intact. It names **Use Saved Training Setup** as the separate next step;
  neither saving Setup nor returning implicitly loads, prepares, or launches a
  run. Cancelling the resource choice returns without claiming a save.
- **Choose Local Model…** in Training Setup's configuration handoff uses the
  shared [model resource registry](MODEL_RESOURCE_REGISTRY.md). Inspect only an
  explicitly selected safe-format file in coordinated background work, then
  require **Register and Use Model** to record its identity and local location.
  Existing identities are searchable with 100-row pages; **Verify and Use
  Model** rechecks the actual bytes. Keep manual portable IDs editable, preserve
  source files, and apply only the full hash and user-declared family to the
  handoff. Cached identity, current availability, readable container, declared
  family and adapter compatibility remain distinct. Missing/changed files,
  unsupported formats, stale previews and interrupted writes need visible
  retry/reinspection or explicit registry recovery. Cancel/close waits for the
  worker's safe boundary; no hidden model load or training launch follows.
- **Export Training TXT** must name and version its projection profile,
  summarize its target and strategy, and default to a same-stem `.txt` beside
  each selected image. A separate mirrored output set plus manifest remains an
  explicit destination alternative. Before submission, preserve visible
  selection order; name the previewed file and position; summarize the complete
  selected scope; and show whether each adjacent TXT will be created, changed,
  left current, blocked, or rejected as stale. An empty result must explain no
  saved Image Knowledge, profile/rating exclusion, policy omission, unsaved
  editor state, or load failure rather than leaving its explanation blank.
  Adjacent writes use the shared stale guard, backup, read-back, rollback, and
  recovery path and do not change Image Knowledge, Metadata, or source images.
  Separate-set export leaves existing TXT unchanged and must carry enough
  profile and content provenance to reproduce and audit the derived files;
  switching profiles changes only the preview/output. For current profiles,
  **Outfit identity and reviewed component SDXL Tags** means that one reviewed
  reusable Outfit emits its representative Tag for whichever explicit image
  wearer received the assignment, followed by its separately reviewed
  components. Users define/review that Outfit once and do not recreate it as
  per-character Tags. A missing representative is a visible held decision, not
  an invented display-name Tag. Mark older saved projection formats as legacy
  and offer **Duplicate to Current Format…** directly; do not silently alter a
  historical profile or let its reproducibility become an unexplained omission.
- **Move to Library...** and **Reorganize Image...** are relocation workflows,
  not generic external-content writes. They choose a named destination and then
  present one exact organization preview with source and destination roles,
  final family names, ready/pending/fallback/duplicate outcomes, transfer space,
  and any Local Only crossing. Same-volume no-replace rename or cross-volume
  copy/read-back verification, stale guards, rollback, journaling, and Undo
  protect every complete family without making a second durable backup or
  opening a separate protection decision. Ingest and Dataset share this plan
  and mover. Move previews do not offer TXT or Metadata synchronization;
  preparation and sync own those distinct content-write transactions.
  The preview separates action-required outcomes from saved preferences already
  applied automatically. Skipped organization levels are explicitly eligible,
  the exact safety basis and preference owner are visible without hover, and a
  zero-ready preview leads back to the held images' matching action without
  requesting an inapplicable Local Only confirmation. The exact crossing
  confirmation is never remembered and appears again on an eligible re-preview.
  External-write protection applies to actual replacement workflows, not to
  the surrounding relocation. Problems-folder recovery
  remains a separate workflow rather than another organization action.
  Dataset exposes the same reorganization preview for the active image and an
  exact selected batch from one named library. It reapplies both current folder
  levels and the saved filename policy; a same-folder hash rename is a real
  complete-family transfer, while a family already matching both is a no-op.
- Organization follows the saved level order. Its missing-value fallback is
  optional and Off by default: an absent value contributes no folder, and the
  route continues with the next configured level or ends at the nearest
  resolved parent (including the named library root). When explicitly enabled,
  the configured fallback folder remains a previewed, non-ready route requiring
  deliberate approval. Multiple confirmed values at one level produce one
  normalized, deduplicated, alphabetically ordered composite folder; tag order
  never selects a hidden primary value or creates duplicate image families.
- Shared Dataset and Ingest gallery context menus may expose **Move to Recycle
  Bin…** with exact active-image versus selected-batch wording; Dataset may also
  expose **Move to Ingest…**. Move the complete recognized family through the
  existing verified transfer journal and refresh a source index only after
  success. One paged Recycle review owns restore-to-origin, routing to Ingest or
  a named library, and permanent deletion. Permanent deletion must revalidate
  and preview every current file, default to Cancel, and remain disabled for
  uncertain identity, path ownership, or recovery state. The adjacent orphan
  audit is bounded, cancellable, and report-only until explicitly selected
  verified companions are moved through that same journal; ordinary scans never
  delete, rewrite, or quarantine. Recycle is Local Only: a restore or route that
  crosses a non-local named-library role requires the shared exact-boundary
  confirmation and forced copy/read-back/remove path. The complete authority and recovery contract
  is [Recycle Bin and orphan recovery](RECYCLE_AND_ORPHAN_RECOVERY.md).
- Keep authority-changing projections out of reusable-knowledge editors. A
  Knowledge save may update System Knowledge only; writing or regenerating TXT,
  embedded Metadata, or filesystem organization belongs to Dataset as a
  separately previewed, explicitly submitted, recoverable job. Knowledge may
  report that such projections could be stale or link to the exact Dataset action, but must not
  execute or silently queue them as a side effect of saving a tag or category.
- Dataset's Summary omits the generic **Image Knowledge complete** status block
  for a ready image while the Complete stage already supplies that context.
  Incomplete, warning, loading, held, and issue-specific guidance remains
  visible; confirmed facts, sources, and the edit action do not move.
- If that verified write can exceed the interaction budget, run it away from the
  UI thread, prevent conflicting edits until it finishes, restore prior focus,
  and invalidate only consumers whose data meaning changed. A record-local save
  must not rebuild unrelated pages, galleries, image cards, or derived safety
  state merely because they share a broad historical change signal.
- Before any confirmed or submitted transaction, validate the complete
  relationship graph and disclose the affected records and authority. Never
  present a partial or ambiguous save as complete.
- User-data writes use stale-file guards, atomic replacement, verified backup, read-back comparison, and exact rollback appropriate to the data contract. Preserve unknown forward-compatible fields and local corrections.
- Derived indexes and caches are rebuildable. Exact raw generator metadata and reviewed facts are not caches and must not be discarded or rewritten as normalized guesses.
- Recovery messages state what remained unchanged, what was restored, and the next safe action.

## States, accessibility, and layout

- Every pending task needs visible feedback: name the work and current phase,
  show measured progress only when a real total exists, and otherwise keep an
  activity indicator and elapsed time visible. Include verification, staging,
  recovery and final cleanup after the initiating window closes. The original
  task owner keeps that feedback visible until completion or an explicit recovery
  handoff; explain when cancellation or Close must wait, without abandoning work.
- Empty, loading, unavailable, read-only, error, partial, success, and recovery states must be explicit and must not leave stale content looking current.
- Use inline status for routine state and validation. Use a dialog when the user must make a consequential decision or when continuing would be unsafe.
- Put blocking save or validation status in the fixed action/status region of a
  scrolling editor. The exact problem and next action must remain visible
  without scrolling to the end of a long form.
- Give controls, rows, chips, findings, and dynamic results useful accessible names and descriptions. Announce selection, move, inheritance, save, error, undo, and redo outcomes when visual change alone is insufficient.
- Color is reinforcement only. Pair it with text, shape, border, count, or tooltip; retain meaning in high-contrast and color-blind modes.
- Maintain a logical focus path and visible focus. Pointer targets must remain usable; context menus, drag/drop, and hover information need keyboard or accessible alternatives, even when the mouse interaction remains primary.
- Design for supported 1080p first. Verify resizing, splitter behavior, collapsed and expanded states, deep indentation, long localized text, high scaling, and the light/dark/color-blind states relevant to the change.
- In the standalone dependency workflow, keep each capability card and its
  inline action cluster in one compact minimum-height row. When the complete capability,
  queue, offline, and technical-detail body cannot fit, scroll that body before
  compressing a row and keep the global status and close actions fixed. The
  embedded Setup version continues to use its parent page's scrolling.
- Keep the working set stable while loading or reporting status so routine updates do not cause disruptive layout jumps.
- Optional local-AI management uses a capability-specific component list, not
  a package dump. Give every supported model and one dependency-safe shared
  runtime an explicit state and one applicable Install, Repair, or Uninstall
  action. Keep interdependent packages grouped, put exact package names,
  revisions, and paths behind technical disclosure, and preserve Image
  Knowledge when components are removed. Opening the list must remain
  lightweight during other work; reserve coordinated background inventory only
  after the user chooses a specific uninstall.
- In every combined local-AI Tag setup path, offer bounded shortcuts for the
  lowest expected model/processing cost, the reviewed balanced ensemble, the
  two included models with the highest published validation F1, and the
  broadest strict-majority ensemble, plus an exact Custom model/vote selection.
  Show the exact model checkboxes, installed/download state, and matching-vote
  threshold before the final acquisition review. Presets
  are conveniences over the canonical enabled-model list and consensus
  threshold, not another settings store. Qualify relative speed with model-size
  evidence and the optional local benchmark; never promise that a preset is
  fastest on every computer. Explicitly state that one model cannot provide
  independent multi-model consensus, and disclose model count, vote threshold,
  download/storage breadth, and the exact selected identities before setup.
  Merely selecting a preset performs no download, installation, or settings
  write. Cancelling the final acquisition review preserves the prior saved
  selection; confirming it saves that exact plan before setup is queued.
- Derive first-run component actions from the exact selected installed state.
  Once every selected component is ready, replace the combined setup offer with
  a labelled non-actionable ready state. A ready capability's Review action
  opens its AI Tags or AI Descriptions component manager directly; use the
  generic dependency overview only when prerequisites still need coordinated
  setup or recovery.
- When a missing capability opens a standalone Setup dialog from a task, lead
  with that capability's named status and setup/Manage actions. Keep the full
  component, upscaler and offline-transfer workspace behind one visible
  disclosure in the same dialog; do not change the embedded Setup page or hide
  active setup queue/recovery and Close. Readiness refresh retains an opened
  disclosure, and closing Setup never resumes the caller's task automatically.
- In a mixed capability summary, visually and textually separate protected
  application services from optional user-managed capabilities. Keep each name
  left, then keep its state and applicable setup/management controls together at
  the right edge inside the same bounded status card. Preserve row alignment
  when actions are hidden, avoid a separate empty action rail, and use color only
  as reinforcement for the labeled and bordered structure. An operation history
  with no active work is **Recent setup results**, uses result-tense item labels,
  hides Cancel/Retry, and sizes its table to the visible rows up to a bounded
  scrolling maximum.
- Reuse the same bounded status-card plus adjacent action-rail structure for a
  prominent next action whose current state and consequence must remain readable
  at a glance. Keep actions outside the state card so names and states align
  independently of button width. Present a workspace with no current result in
  the shared bordered empty-state panel rather than as unbounded floating text;
  give the state one heading and one next-step explanation instead of repeating
  equivalent messages above and inside the panel.
- Treat the shared bottom bar as one ordered activity strip, not as independent
  permanent widgets. Keep library scope, a concise task summary, fixed-width
  progress, and safe cancellation adjacent with stable spacing; transient
  notices must not duplicate active work or steal the strip's required width.
  Preserve the exact phase, current library, counts, timing, concurrent-owner,
  and stop-boundary detail in tooltips and accessible descriptions when the
  visible one-line summary must stay concise.
  Operational progress, waiting-task notifications and passive information,
  warning or error messages have one home: a distinct bottom status area in their owning
  window. Main-window scans and queued application tasks use its shared footer;
  editor/dialog work, including Prepare Image, uses that open window's footer.
  The main footer starts with **Overall work**, based on finished task count
  within the current busy period, then at most two compact concurrent active
  task rows. Progress and phase updates retain live-owner order; only task
  arrival or completion changes which owners occupy the rows. Align their
  bounded progress bars in one column. Count each task
  once across waiting/running transitions, including confirmed Setup work;
  label this task-count basis rather than claiming duration-weighted progress.
  Finished includes completed, cancelled and failed work; new work updates the
  total and an empty-to-busy transition starts a fresh count. **Tasks** retains
  the complete running/waiting list and each waiting reason. Waiting tasks do
  not create active progress bars. Additional passive status rows collapse
  into **Show Details**, with the latest supporting message available in one
  concise line; do not repeat the selected dialog phase there. Keep explicit
  decision queues and cancellation controls available. Main and dialog status
  rows reuse the same text/progress/action order, wrapping only when narrow;
  footer actions and comparable compact menu buttons use matching heights,
  filled surfaces, hover/pressed states and visible keyboard focus.
  All footer buttons align to the right. Keep measured progress or honest
  unknown-duration activity visible when navigating; retire finished owners
  without concealing other work. Long notices show a short authored outcome or
  their supplied first line in the visible row, while retaining the complete
  message in **More Status**, the tooltip, accessible description and status-bar
  notifications. A short, fully visible notice needs no redundant More Status
  control; reveal it when distinct detail or elided text needs access. Do not
  infer recovery advice by clipping arbitrary sentences.
  Review results, editable task queues and explicit
  confirmation/recovery decisions remain with their decision controls.
  Field validation, actual result counts and resource/readiness facts remain
  beside the content they describe; do not replace them with transient scan,
  save or loading notifications.

## Speed, automation choice, and manual review at scale

A refresh notification's size must never enlarge its semantic scope. Retain
existing workflow status after a no-op check only with matching exact source
signatures, current workflow context and current value; never replace newer or
missing view state with an older worker snapshot. Keep detail-cache refresh
separate. Sensitivity can affect readiness through rating conflicts: the
[rescan audit](PERFORMANCE_ARCHITECTURE.md#2026-09-09-avoidable-rescan-audit)
requires exact affected-image workflow invalidation as well as protective
preview refresh; it does not authorize blanket readiness reuse for rating edits.

Repeated binding of the same Dataset scope and workflow context preserves
selection and valid in-flight work; changed file families invalidate only their
own status. Ingest Recheck uses validated saved results and queues only misses.
A recognized older status format may be adapted from complete cached findings
when all other inputs match; this never confirms image facts or marks an
unperformed preparation step complete.

Sensitivity-only Tag edits use the shared indexed content-rating dependency
path. They must not enqueue a generic derived refresh, rebuild unrelated
gallery/name lookups, or invalidate unrelated readiness solely for sensitivity.
Repeated unchanged save notifications perform no new durable transaction.
Refresh the clean Category Workspace snapshot through its existing background
preparation/read-back path so later category edits retain current stale guards.
Identity edits preserve the separate reviewed image-update decision; derived
refresh targeting includes stable-ID dependencies and indexed old/new names,
with conservative recovery when coverage cannot be established.

Image selection keeps only the latest pending inspection, rejects stale
results/errors and prepares heavy editor context and preview work in the
background. Initial chip rendering includes its final state once. Nested
Tag creation returns to the originating image after the reusable Tag saves
and its image addition is staged; hidden form/example work must not delay
that return. A derived Category Workspace refresh may run in the background
with its editing controls held and an explicit retry on failure. Never use
that refresh to publish worker-owned authority or bypass the Tag's verified
save, character decisions, or the image's Save/Cancel boundary.

Dataset status checks explain missing, changed-context or unavailable saved
status with aggregate reasons. Ordinary unchanged restart restores the shared
workflow projection; real source/dependency changes trigger only required
checks. Persist completed read-only checks in bounded batches through the
disposable index so cancellation/failure retains progress. Ingest display
status and successful configured automatic-preparation completion are distinct:
a read-only check must never certify unperformed Metadata or AI work. Cache
failures keep usable in-memory results and disclose the retry limitation.

Ordinary app updates must preserve compatible completed results on all of these
surfaces. Git revision, app version, and implementation-only changes are not
cache invalidation reasons. Adding an explicit default with unchanged behavior
requires semantic compatibility with existing receipts; a new field must not
implicitly force a library rebuild. Actual evaluator/source changes retain
dependency checks, conservative recovery for missing proof, and an honest
explanation of the affected work.

Prepare's optional **Preview Impact…** uses the same exact ordered image scope
and draft options as the submitted Ingest/Dataset operation. Report selected
steps separately from current Description eligibility, review, unchanged and
unavailable outcomes; future AI output and Tag-confirmation counts are unknown.
The shared preferred-caption assessment owns eligibility. The check performs
no AI, import, save, journal or recovery action. It is cancellable background
work with at most 100 visible image rows and outcome filters that never alter
the submitted scope. Reject late scope/configuration changes; execution still
checks its current inputs. Full Prepare exposes a checked **Save these choices
as defaults for future preparation** option next to Start. Start saves shared
defaults before run preflights only when checked; clearing it makes the reviewed
choices one-run. Focused actions remain transient. Cancel, Preview Impact and
a cancelled duplicate preflight save nothing. A failed opted-in save restores
in-memory defaults and does not start preparation. Force-all and duplicate
comparison choices are always run-only.

For model-guided training and generation, follow the planned
[model/workflow contract](MODEL_WORKFLOW_KNOWLEDGE.md). Lead with the user's
goal, compatible target and next requirement; explain recommended data,
captions and settings using the applicable model/method/adapter evidence.
Distinguish catalog knowledge, verified adapter support and local readiness.
Keep expert changes easy, preserve exact selection and lineage, and route
missing capabilities to their canonical setup or manual-export path. Video
guidance must identify its actual supported stage; image support does not
imply clip preparation, video training or video generation support.

Machine-aware guidance should lead with **Recommended for your goal and this
machine**, a concise reason, expected turnaround/resource tradeoffs, and the
next useful action. Show a small number of meaningful alternatives when needed;
keep the exact settings and full supported expert controls one clear disclosure
away. Reuse the same configuration and canonical Setup/Rules & Automation
owners in both modes. Preserve custom choices, offer a before/after comparison
and restore path, and identify estimates versus applicable measured evidence.
Use the [machine-aware recommendation contract](MODEL_WORKFLOW_KNOWLEDGE.md#machine-aware-recommendations)
for freshness, calibration, unknown hardware, unavailable capabilities and
recoverable resource limits. A speed measurement must not become a quality
claim, and changing machines must not silently reset the user's choices.

### Integrated generation and concept-training experience

**Generation exploration and finishing — 2026-09-17.** Generate owns a retained
Alternatives and Compare surface. Candidate groups freeze distinct plan identities
and seeds; comparisons hold other settings steady. A group displays scope and
exact changes before explicit local submission, runs one candidate at a time
through the shared coordinator and preserves pause, cancellation and uncertain
outcomes. Create New Group and Review Saved Group are separate named tasks. The
former retains its unsaved form choices; the latter summarizes the opened saved
group from its own record and keeps candidate readiness, results and actions
together. Opening a saved group must not populate or imply authority for the
creation form. Saved row labels never authorize a retry; current retained job
evidence must establish a failed/cancelled outcome. Draft-first groups defer final
resize/detail stages, then selected winners enter one finishing chooser. Faithful
resize creates a separate version; generative refinement opens a native-canvas
Remix draft with the retained final-size goal and requires its ordinary output
plan review. Favorites are choices, not confirmed image facts. Result comparisons
reuse protected previews and selected Ingest copies retain originals.
Before candidate results exist, the group leads with its comparison choices and
pending list rather than an empty result preview. Missing generator or model
readiness has a visible handoff to the owning Request's Readiness page and a
return to the same saved group; parent readiness never approves candidates or
submits them. Exact request details and candidate actions remain available.

Reusable setups preview resource, sampling and finishing changes. Scene prompts
are independently optional; source evidence is not exported as a reusable setup.
Generate > Saved Setups offers a separate guided **Create from SwarmUI Preset**
route for one user-chosen local JSON export. Lead with one source preset choice,
literal supported text/settings and a count of held fields; disclose exact
source omissions for experts before the shared setup editor. An optional
**Combine Presets** disclosure lets an advanced user order up to eight selected
blocks from that file. Their qualified literal positive prompts are joined in
that order; unequal present negative, size-pair or scalar settings require an
explicit contributing preset choice, with an explicit blank negative distinct
from an absent one. This is a reviewed CollectiGen combination, not a claim to
reproduce SwarmUI's overlay semantics. The user copies the reviewed result into
the same editable setup composer; changing a combination requires another
explicit copy, and source refresh keeps authored text pending a fresh review.
Source resource
names, dynamic syntax, preview artwork and task-specific fields stay inert,
never becoming registered resources or executable setup settings. Recheck the
exact source before save, preserve authored edits on refresh, and publish a
bounded local record for only the chosen source preset or ordered selected blocks,
their conflict choices, translator decisions and held fields, bound to the exact
saved setup bytes. A partial save reuses its
operation ID; a newly accepted source review gets a new operation ID. The full
saved-setup browser and focused Use Saved Setup chooser disclose **Review Import
Details** only for selected imported setups. The default shows a short summary;
exact recorded source values are optional. Missing or changed local details do
not block ordinary setup use, but cannot be presented as current evidence.
Native setup export excludes these local details and says so. Offer reviewed
application to a separate draft only after canonical save. This partial route
does not match source resource names to registered resources, carry task-specific
controls, translate a SwarmUI export, or qualify live-account import yet.
Manual Save This Setup lets the user retain only chosen supported parts of the
current request. Generate's direct Create Generation Setup entry first offers
manual authoring or reviewed Character/Outfit suggestions. The exact canonical
identity is an explicit searchable choice; no identity is silently selected,
and a missing identity points to Tag Encyclopedia instead of inventing one.
Cancel opens nothing. The manual route needs no image, model, generator or
incidental request draft. It composes optional
character, scene, pose/action, style and other prompt parts in a versioned
source-free setup. One disclosure contains exact registered checkpoint, LoRA
and VAE choices, individual LoRA strengths and selected size/sampling/negative
settings. Only checked parts are saved; applying a structured setup merges
selected exact components while retaining unrelated request components for a
fresh compatibility/readiness review. The advanced manual route does not yet
author finishing settings; request-based Save This Setup remains available.
A Character/Outfit route from either Generate or Tag Encyclopedia lets a selected
canonical Character or Outfit suggest a setup from current reviewed Image
Knowledge in checked included libraries. The default review shows candidate
details, distinct-image support and eligible-image count; a visible Source
coverage disclosure gives the stale, unavailable and ownership-ambiguous counts
without crowding the first choice. Incomplete evidence remains signaled in the
default summary. Evidence and Customize may show up to three exact example
copies by library and filename, with a protected read-only source-image preview.
When at least two distinct eligible images co-assign a bounded set of appearance
details to the chosen Character or clothing to the chosen Outfit, offer one
checkable **Suggested appearance/outfit starter** above the individual evidence.
Its joint support count is not a marginal tag-frequency claim or a confirmed
identity fact. Do not pick a starter across reviewed conflicting looks until the
user focuses one; absent sufficient co-assigned evidence, keep individual/manual
composition available. **Use Suggested Setup** copies checked text into the
existing editable composer without replacing authored parts or saving anything.
Keep individual details and exact source examples one optional disclosure away;
the canonical Review and Save and separate request-apply decisions remain.
Admit that preview only while its captured library identity and image/sidecar
fingerprints still match; changed or unavailable sources get a visible refresh
path without losing authored setup text. Example images are a subset of support,
may contain other people or outfits, and do not add saved source provenance or
confirm an image-wide detail for the selected owner. Per-character assignments
are distinguished from
image-wide co-occurrence and descriptions; outfit clothing is attributed only
when its per-image link is unambiguous, regardless of who wears it. When both
recurring and one-image details exist, the default list leads with recurring
evidence; one-image details remain one visible choice away, and checked choices
stay visible when the list is condensed. A single-image or no-recurrence scope
does not hide every candidate. This changes no count or owner claim. Users can
also choose optional recurring clothing details before selecting individual
details. An **Exact set** repeats at least two clothing tags together without
other assigned clothing; **Shared details** repeat as a subset when other tags
vary. Both require the same owner occurrence in at least two distinct eligible
images. Ambiguous Outfit links, divergent duplicate copies, and mixed owner
occurrences do not establish support. Shared pairs are bounded to the 48 most
observed clothing details in the selected scope; the optional coverage view
discloses this limit. The explicit Use action copies each member into the
editable Outfit prompt part, retaining authored text and the same source-save
guard. It does not infer a complete or canonical Outfit, and incomplete or
uneven tagging may still keep a real-world look out of the choices. Users can
optionally narrow details to an observed named Outfit or exact
owner-assigned appearance/clothing detail through a disclosed **Focus on a
look** control, with its explanation on demand. All observed details remain the default; focus applies to the
same owner occurrence, not merely the image, and missing tags do not imply an
opposite look. Changing focus clears suggestion choices but retains authored
setup text, and reuses the captured source review without another sidecar scan.
When reviewed, unconditional same-owner relationship rules support two or more
different positively assigned branches, show those looks as optional choices with
distinct supporting-image counts. All observed details stays the default; an
unresolved or accepted-exception occurrence does not establish a clean branch.
This is a bounded reviewed-rule classifier, not a claim that merely absent tags
are opposites or that focused image-wide context belongs to the owner. Changed
relationship/rule files hold Save until refresh without discarding authored text.
Selected details open and copy into editable Character/Outfit
and optional scene/pose/style parts. The prompt-part destination selector stays
out of fixed owner-assigned rows; it appears for image-wide text that the user
may deliberately place in another part. The review keeps the setup name visible
but initially discloses the optional prompt-part editor;
manual authors can open it at any time, and hiding it preserves their text;
exact resources and settings remain behind the shared disclosure. The source
is rechecked before saving the same canonical setup, and Generate applies it
to a separate request with fresh model/readiness review. This does not edit
Character, Outfit or Image Knowledge, infer generator identity or start a job.
After a successful Character/Outfit setup save, offer one explicit choice to
review that exact saved setup in a new image draft or keep it for later in the
shared setup browser. If Tag Details is still open, its normal save/close guard
completes first. Neither choice silently applies a setup or runs a generator.
Generate's image landing also offers **Use Saved Setup** beside starting or
resuming a request. This opens the existing named setup browser in a focused
selection mode: cancellation creates no draft, an empty list offers Create
Setup, and an unreadable selection is held before opening a request. Selection
opens a separate new image request and its existing explicit application
review; it never applies a setup or generates an image by itself. Advanced
merging into an existing request remains available through **Apply Saved
Setup** inside that request. Import/export stay in the full setup browser,
outside this first-use choice.

The recurring-image review and a Character or Outfit's own saved details are
distinct suggestion sources. A selected owner can first choose
individual authored Tags or plain-language details, labeled Saved Character
Details or Saved Outfit Details, even when no image library is available.
These are not counted as image-supported occurrences or silently classified
as universal appearance facts; long entries have a full-text inspection.
Find More Details in Images remains an optional
scoped, cancellable step for separately labeled owner-assigned recurrence,
image-wide context and exact clothing groups. Both sources copy only chosen
text into editable prompt parts in the same canonical Generation Setup. Keep
exact resources, settings and evidence inspection in disclosures; a changed
owner or relationship record holds Save while retaining authored text for
refresh. Saving a setup does not change source Knowledge or apply a request.
When no owner-assigned recurring starter is available, a compact optional
**Recurring image ideas** list may offer up to six repeated image-wide tags or
literal description phrases. Each unchecked idea shows its own supporting-image
count and is copied only by an explicit Use action. Other prompt text is the
safe default; the user may explicitly place checked ideas into editable Character
traits or Outfit details instead. This is a prompt choice, not owner attribution;
ideas need not occur together and may describe another person or the scene.
Known multi-person images and duplicate-copy identities do not establish its
support, but unknown ownership is still unknown. The full individual evidence
and per-detail prompt-part placement remain one disclosure away. A highlighted
compact idea can also open its own on-demand original wording and up to three
protected example sources from exactly that filtered supporter set; a changed
copy refuses preview and points back to Find Suggested Details without changing
selection or authored text. This fallback neither
creates Character/Outfit facts nor skips fresh source review before save.

From one selected Ingest or Dataset image, Create Generation Setup from Image
instead separates recorded generator settings from reviewed saved Tags and
Descriptions. Lead with the protected selected image and saved appearance text;
optional prompt-part editing/suggestions follow, while recorded model and
sampling choices remain lower in the same review. Selecting a record alone
never includes its settings. Multiple generation records require an explicit
choice; none is silently treated as authoritative. Each exact recorded
component must be individually includable; a model or LoRA cannot be identified from appearance
alone. The proposed reusable setup must be named and reviewed before saving,
with exact identities, weights and unsupported fields available through
disclosure.
Within that disclosure, a user may explicitly replace one selected exact
LoRA's image or text-encoder strength without changing the recorded source.
Simply opening the editor or disclosure preserves untouched precision and
missing values. Review shows each recorded-to-authored strength change; invalid
recorded values need correction or omission before the setup can be saved.
The same image-based editor offers one optional exact-component disclosure.
It can omit an individual recorded checkpoint or VAE, or choose a registered
checkpoint, LoRA or VAE through the shared Models picker even when no generator
record exists. Deliberately customized resources form a structured selected-
component merge: omitted source model/hash/VAE fields are not copied, and an
unselected component in the destination request remains until separately
reviewed. The ordinary recorded route and legacy flat setups remain readable.

The user may also edit a copy of one highlighted saved Tag or Description,
trim it to the desired reusable detail, and assign character, scene, pose/action,
style or unclassified purpose. Using the copy unchecks that original whole-text
choice to prevent duplicate prompt text; cancelling or declining replacement
leaves both the saved source and the draft unchanged. This is authored prompt
guidance, not a correction to Image Knowledge or automatic fact extraction.

An optional, explicit **Suggest from Image** step may propose character traits,
scene elements, pose/action and style after checking that a local analyzer is
available. These are uncertain, source-attributed candidates, not recorded
generator settings or confirmed Image Knowledge. Let the user select, correct,
reassign or reject each candidate and edit manual prompt parts in the same
review; do not auto-select suggestions, write confirmed image facts, or analyze
pixels simply because the setup dialog opened. Keep unavailable analysis
non-blocking for manual and recorded-evidence routes. Any admitted remote
analysis requires its own previewed sharing authority; ordinary local analysis
does not imply a network request. If optional local description analysis is
unavailable, keep the image-based setup editor and authored choices alive while
a visible action opens canonical AI Description Setup. A contextual return
honors Setup's pending Save/Discard/Cancel decision, rechecks the selected
image, and requires an explicit fresh Suggest attempt; navigation never
launches analysis or a download. Only deliberately selected prompt text and
supported settings enter the canonical setup. Source pixels, source-bound
masks, raw metadata, inference evidence, and execution readiness never transfer.
Applying a setup to a separate new draft uses the existing deliberate diff and
fresh resource/readiness checks. From Generate's Use Saved Setup entry, a
cancelled or failed review must release its untouched temporary request and
return to the Generate landing; an in-request review cancellation keeps the
existing edited request. Preserve existing version-2 flat saved setups
on read without parsing their prompts into presumed parts; the manual version-3
structured prompt schema is separate and deterministic. Caption-only Florence
yields one unclassified editable candidate. Instruction-capable JoyCaption may
answer separate character, scene, pose/action and style questions, but the
question asked is not verified classification or proof of extraction quality.
Each answer stays an uncertain, source-attributed, editable and rejectable
candidate outside the setup until a user deliberately uses it. Existing authored
parts survive retry and cancellation. Image-assisted structured application
uses version 3 while flat image setups retain their compatible read path.
Real-image relevance remains open. The optional review identifies the
suggestion as local and uncertain;
an on-demand disclosure names the analysis model, explicitly not the model
that generated the selected image.
Keep the manual and image-derived setup editor open through the confirmed
local save result. A failed write retains its name, choices and reviewed
proposal beside a visible retry; an uncertain completion retries the same
operation identity so it cannot silently create a duplicate setup. A changed
source image invalidates publication of the old image-derived proposal.
An exact registered checkpoint may have a hash and resource declaration without
a generator-executable model name. Preserve that deliberate empty name in the
setup and clear a stale executable name on apply; never derive one from a display
label. Keep the verified resource family and path-free display label tied to its
exact identity across save/reopen. Lead the review with changed choices, keep
resource IDs and hashes behind a disclosure, and require a deliberate Apply;
readiness and binding are checked again before any execution.
Masks and reference configurations stay bound to their exact source identities.
One to four visual references mean combined visual guidance, not a claim of
independent subject identity/style control. Painted masks gain rectangle/ellipse
tools and explicit mask file import/export without claiming semantic segmentation.
Verified video finishing offers observed-frame extraction and constant-cadence
trim; exact frame lineage follows Remix or a new image-to-video request.
An image-to-video request from the last frame is not qualified clip continuation.
`VID-11` owns the future guided path: choose a verified end frame, generate a
separate short segment, review the seam, and explicitly join verified clips
without implying native temporal continuation or discarding source lineage.
See the [scope and evidence ledger](GENERATION_EXPLORATION_IMPLEMENTATION.md).

**Usability integration — 2026-09-17.** Image drafts expose Results & Queue for
retained jobs, protected result previews, alternatives and finishing. Readiness
holds generator/model/request checks; Setup remains the connection settings home.
Named local group/setup browsing is bounded, cancellable and read-only until an
explicit Open or Import/Export action. Applying setups still previews exact
changes and resource readiness. Reference additions preserve earlier images;
individual Replace/Remove actions operate on the exact selected reference.

First-run continuity uses canonical saved image plans for local draft recovery.
New drafts without a supported recorded seed, including image-origin Remix,
retain one concrete random seed; loading a saved draft or reproducing a
supported source seed preserves the exact saved value. Valid edits autosave
while the draft is visible and save before closing; incomplete edits or failed
saves keep the draft open unless explicitly discarded. Resume Image Draft
chooses a managed saved request before adding a
workspace; an empty list offers Start New Image, while cancel or a changed file
leaves current work untouched. The chosen plan must match the validated bytes
shown by the browser. Open Draft inside a request handles an explicit file.
Drafts resume a request, setups reuse reviewed settings, and groups
compare alternatives. Saved-work search is bounded to each folder page and Next
continues through older entries. Output-size blockers focus the final-size controls.
The managed draft list presents the saved exact checkpoint's path-free label when
available, without a registry lookup or new file verification. An unmatched
exact-resource reference is shown as needing review, never as a verified choice.
Recovered Remix drafts offer exact-source reconnection and reject changed pixels
or Image Knowledge. Derived video frames reconnect through their verified video
result so a filename cannot substitute for frame provenance.
Ingest and Dataset place edit, resize, Remix, Animate and reusable-setup
commands in a compact inspected-image **Image Actions** menu. This is distinct
from checked batch preparation: opening an action passes only the currently
inspected image to the existing source-bound owner, rechecks availability and
busy state, and never runs a generator. The old Ingest Source overview setup
button is retired so there is one visible action home. Exact model, prompt,
strength, video and setup customization remain in their owning drafts rather
than expanding the inspector. The card context menu remains an expert shortcut.
Unknown companion compatibility remains visible after indexing without becoming a
compatibility claim. Video setup offers guided local path selection and reusable
runtime preferences separate from draft/model authority; dirty video replacement
and app exit offer Save, Discard and Cancel.
The Video request puts its three registered model choices before local runtime
configuration. Its ordinary form shows a path-free registry name for each exact
selection, as Image Generate does; Inspect Exact Model IDs exposes the same
copyable hashes without changing the typed request. A name is presentation,
not a fresh file, compatibility or runtime verification. If its registry record
is unavailable on reopen, keep the saved exact ID and say the name is
unavailable instead of inventing a substitute.

Single results and alternatives reuse one finishing chooser with per-winner
dimensions, exact aspect lock, scale presets and verified saved versions.
Video sliders mirror observed frame/trim values. Reopened finishes recheck their
source and receipts. Keep Extracted Frame in Ingest creates an unreviewed image
sidecar with the exact frame reference, preserves the PNG/video, and uses normal
Ingest admission; it does not project clip-level facts onto the frame.

**Primary Generate workspace — 2026-09-17.** Generate owns persistent creation
drafts; Dashboard does not repeat its navigation action. The clicked image's
Remix action carries source bytes and generation evidence into one draft. Prompt
Tag suggestions reuse the shared vocabulary and append only to the selected
prompt. Source controls distinguish whole-image Remix, painted editing and
generative upscale; model/probe readiness is checked separately. Mask drafts
survive task switching and save/reopen. Verified images return through Ingest
with exact lineage and an unreviewed state.

AI Tools & Models in Setup owns analysis settings, generation runtime, dedicated
upscalers and model destinations/indexing. Image storage and backups stay in
Libraries & Storage. Existing indexed files remain where they are. Image/video
family roots and role folders organize future acquisitions; a folder name is a
labeled fallback hint, never proof of compatibility or an exact variant recipe.
Model Locations separates **New model folders**, **Fast storage**, and the
independent **Analysis model folder** with one visible task selector; Browse or
Index Models stays visible beside the heading. The model-folder and Fast-storage
tasks share one retained draft and fixed Save Model Settings action, while the
analysis folder keeps its independent Save. Switching tasks never saves or
discards either draft. A failed model save keeps the responsible task visible
with its correction, and Setup search opens the exact task and disclosure.
New model folders shows a role/family placement example before the optional
destination editor, including Main models, LoRAs, VAEs and Text encoders. An
initial Archive + Fast Storage choice starts with a positive cap and SSD free
reserve; expert no-fixed-cap remains behind Advanced Storage Options and still
honors the free-space reserve and cleanup review. A failed folder save must name
its correction before navigation; no invalid draft silently masquerades as a
completed save. Disclosures should earn their space with genuinely additional
information; show one or two distinct connection facts inline without repeating
the headline or timestamp.
Fast-copy Recovery names recorded models, a unique
short reference and state before secondary history metadata. Keep interrupted
work first and older operations in bounded pages; hide paging controls when
unnecessary. Read identification off the UI thread without inspecting models.
Names are not safe-recovery authority: exact review precedes explicit Resume.
Missing receipts remain visibly unavailable, and exact paths stay disclosed.
Fast-copy preparation completion identifies each model by its user display name
or selected Archive filename, not the new hash-named Fast copy. Show the original
filename with custom display names so duplicates remain distinguishable. Lead
with copy counts, Archive preservation, manual-pin consequence and the existing adapter
qualification limit. Keep exact resource/entry/operation/pin IDs and paths under
**Show Exact Preparation Details**; reloading or starting a new review clears
that result. A completed copy does not itself authorize model execution.
Hide the consumed Prepare action after completion, and show result Recovery
only while work remains unfinished. Keep Back to Models reachable.
Model Usage and Placement separates **Placement and Retention** from
**Successful-use History**. The default placement view keeps exact paths and
reasons behind Show Selected Model Details. Each reviewed change exposes its
confirmation only while its owning task is selected; switching tasks keeps an
unrelated pending choice and shows where a review is waiting. A successful
write refreshes the current registry without presenting the other task's draft as saved. Placement
suggestions never copy models, and successful-use observations never include
prompts, images or outputs. Prepare for Use remains a separate reviewed action.
Provider claims retain source/date/hash matching separately from local overrides.
Video uses a separate typed draft and the qualified first Wan2.2 native recipe,
with exact source/crop, temporal, runtime and resource review. Unqualified video
capabilities remain unavailable. Larger final sizes use a separately verified
faithful resize while retaining the native clip and typed frame mapping. See the
[implementation and evidence ledger](GENERATE_SECTION_IMPLEMENTATION.md).
Each Video model slot narrows the shared picker to the exact qualified resource
identity, supported role and Wan2.2 declaration for this first recipe. A
different registered model, even another Wan-family file, is not offered as a
usable substitute. The picker explains an empty match and opens the usual
Models registration path; expert browsing and exact identities remain available
without weakening the final protected-runtime verification. Older drafts with
an inapplicable identity stay inspectable and receive an early Preview Setup
blocker rather than being silently rewritten.
The exact transformer can use a reviewed UNet or Checkpoint declaration in the
same picker. That selected declaration is shown to companion choices without
changing machine-wide runtime preferences; the former registry-role form field
is not an extra novice decision for this pinned recipe.
Generate's Video landing offers **Open Video Draft** beside Start New Video,
using an explicitly chosen saved file rather than image-style managed autosaves.
The file is read before adding a separate retained workspace; cancel or
an invalid file leaves current image/video drafts untouched. Supported fields
restore for fresh readiness review. Unknown or future fields remain inspectable
and saveable without claiming that the current controls can execute them.
Saving an unfinished Video workspace retains prompt, task, source lineage when
chosen, selected exact models and supported timing/output controls in a separate
bounded authoring draft. Empty source/model slots are honest incomplete choices,
not fabricated identities. Reopening requires fresh source attachment and
readiness review; only a complete typed request can enter preparation/execution.
When draft work is unsaved, the existing Save Draft action joins the fixed
footer beside the current stage action; Load/New remain optional lower-form
actions, and the expert stage disclosure is unchanged.

The video workspace keeps the currently actionable next step and Close in the
default footer. A single **More Video Actions** disclosure exposes the same
stage buttons and existing availability gates for expert inspection; it does
not initiate work. Active cancellation, uncertain-runtime Stop, failed-job
recovery and verified-result actions surface without expanding the footer.
Its Request and Output, Model Components and Local Video Setup destinations
keep unrelated tasks out of one long scroll. Save Draft covers the first two;
Save Local Setup covers only local runtime paths and limits. Switching tasks
never saves or changes execution authority, and contextual setup or correction
actions select the relevant destination before focusing a field.
Submit remains visible but unavailable until a required review acknowledgment.
A retained model-preparation owner changes the visible setup shortcut to
**Review Model Recovery**, which focuses the existing recovery control.
The default Video request leads with task, prompt and a concise native
size/timing/seed summary. **Customize Video Request** retains exact native
dimensions, frames, frame rate, seed, negative prompt and optional motion/camera
wording without changing the typed draft. A separate **Customize Final Output**
keeps final-size, faithful/generative preference and storage limits accessible
under a visible output summary. Image-to-video source and unsupported-draft
notice rows appear only when applicable, including their labels. Registered
model identities remain exact, read-only and copyable within bounded rows;
long hashes cannot force the whole request into sideways scrolling. Collapsing
either disclosure never saves, prepares or starts a job.
Local video setup shows how many required paths and registered components have
been entered while stating that only **Preview Setup** verifies current files.
The visible **Set Up Local Video** shortcut opens **Configure Local Video** and
focuses the first missing path; an existing saved local setup restores only
paths, role and limits, not prompts or model identities. The required fields
stay in that same workspace, while exact manifest paths and an optional offline
pack sit under **Inspect Runtime Details**. Model-storage actions sit under
**Model Storage Options** until needed; a retained preparation automatically
reveals its recovery action, and a verified Fast-storage requirement reveals
preparation. GPU-fit cautions and current memory status remain visible. Neither
entered nor saved paths imply runtime readiness or start an isolated process.

**Primary Training workspace — 2026-09-17.** Dataset remains the home for
collection creation, membership and automatic-membership rules. Training browses
existing collections and saved training drafts in bounded pages, rechecks a
selected record, then uses the existing frozen candidate/configuration/package
workflow. Collections with automatic rules return to their selected Dataset
collection for the existing refresh and Build Training Data handoff. Saved
drafts keep their exact original scope; they never adopt later membership edits.

The candidate review is retained in Training when the user switches sections,
opens Models or opens canonical Trainer Setup. Its existing Save Draft action
persists the reviewed plan across application restarts; merely leaving the
section retains the in-memory review without creating another saved authority.
Only one candidate review is active at a time. Training's Resources and History
ribbon actions reuse Models, Setup and the shell-owned training controller;
open run reviews, recovery and registration keep their original nonmodal owners.
Explicit preparation, launch, checkpoint resume, registration and Generate
handoff gates remain separate. Training readiness is not inferred from a model's
generation compatibility or configured family folder. See the
[implementation and verification ledger](TRAINING_SECTION_IMPLEMENTATION.md).

Training also exposes **Open Training Package…** and **Recover Interrupted
Package…**. Existing packages are verified without rebuilding; a recovery
receipt is inspected before any recovery write. Publication of staged data
still requires the exact reconstructed candidate plan. An unrelated Dataset
job cannot replace Training's status. Verification and comparison support
safe cancellation; a recovery write that must finish safely says so and
disables cancellation. Registered-model lineage remains open until its
separate Generate plan has actually opened.

**Video results and default playback — 2026-09-17.** Ingest and Dataset's **Review Media…**
action opens bounded mixed-media inspection with type/attention filters and
library/subfolder scope. Registered videos offer a readable timing/lineage
summary, optional raw record and in-app player. Unexpected files remain in place;
still intake requires valid, matching, nonanimated image content. Clips use a separate temporal companion,
not image sidecars or inferred image facts. Generate's verified-result handoff
previews the exact source-preserving MP4/companion copy, rechecks receipt and
content identities, and retains the unreviewed state. Playback is part of the
normal runtime. Decoding is isolated with cancellation, a hard deadline and a
memory cap; seek follows observed presentation timestamps. Pausing and resuming
rechecks the file before displaying it again. See the
[combined completion ledger](TRAINING_GENERATION_COMPLETION.md).

Selected-image generation planning accepts local files regardless of their
library's Local Only role or thumbnail blur. Unclassified local paths also
remain usable. Local Only restricts sharing and uploads, not local processing
or local application-data storage; follow [Privacy](../PRIVACY.md). Reuse the
existing generation workspace, local execution adapter, source identity checks
and explicit Ingest transfer review. Do not ask users to reveal thumbnails or
change library roles merely to plan a local generation.

Training Collections follows the same direction as Ingest preparation and move:
**Create Collection…** starts at the top left; **Build Training Data…** continues
at the bottom right once a saved collection is selected and ready. Use shared
primary button styling for these related actions. Keep details creation/save,
selected-image changes and rule saving at the bottom right of their own scope;
rule saving stays outside the scroll area. **Cancel Changes** restores saved
details or the prior collection without writing. Before a collection exists,
show the shared empty state and one next instruction instead of an inactive
editor and empty membership table. Preserve exact Dataset selection counts,
dirty-state guards and the existing read-only training-plan handoff.

The 2026-09-15 approved `UX-01` clarity pass presents **Using**, **Model / method**,
**Result**, **Status** and **Next** from existing dialog state. The shared
`WorkflowContextSummary` is presentation only: it does not load files, select
resources, copy a plan or run jobs. Pending model selection stays separate from
the current choice until **Use Model** verifies and applies it. Generation expert
disclosure retains the same exact request. **Show Next Step…** reveals the
existing decision control or tab without activating it. Training plans name
Training Drafts/package preparation; generated and resized image results retain
the explicit Ingest handoff and unreviewed state. Preserve these distinctions
through busy, stale, empty, blocked and completed states.

Generation retains a checked connection when only local model details change;
binding and preparation must be refreshed separately. Pending checks and active
generation hold the reviewed draft stable while progress and cancellation remain
available. Starting a new request from retained history keeps request guidance;
Show Next Step never changes that intent simply by opening Local Connection.
The generated-result handoff uses the existing Ingest preview with Copy to Ingest
so the original remains available for recovery. Outcome review requires the
completed normal Ingest transfer record plus exact image bytes and lineage;
selecting the retained output or an arbitrary copy cannot establish that authority.
If Ingest lacks its Incoming Images folder, keep the exact verified result in
Generate with a contextual folder correction. The focused editor saves only
that setting; it neither imports the result nor substitutes for a fresh Send
and receipt recheck. Other storage settings remain reachable in Setup.

Generation exposes **Same Seed**, **Specific Seed**, and **Random Seed** in the
normal Request view. Same Seed refers to the loaded plan's immutable source and
is unavailable without a supported recorded seed; zero is valid. Specific Seed
accepts an explicit nonnegative whole number. Random Seed resolves to a visible
concrete number on selection, saved with the request; **New Random Seed** makes
another deliberate choice. Editing prompts, switching views, saving/reloading,
preflight and retry do not reroll it. The saved choice is presentation context;
the exact neutral request seed remains execution authority. Matching single-seed
stage references follow the explicit revision, while distinct/multiple stage
seeds remain intact for adapter review. Original generator evidence is unchanged.

Configure Training Handoff offers **Restore Saved Recommendation…** over the
existing configuration's versioned recommendation snapshot. Preview every changed
setting, its exact current and saved values, scope and reason before restoring the
local settings draft. Keep the full selected-row detail keyboard accessible.
**Use These Settings** still owns applying that draft to the plan; Cancel at
either decision preserves its parent state. Restore only fields owned by the
snapshot and clear their override reason. Preserve model identity, output name,
trigger/class terms, seed, image membership, permissions and guidance evidence.
Missing or invalid snapshots disable restoration with a visible explanation;
never invent a replacement baseline. Distinguish saved advice from new
machine/model guidance through the existing training goal's **Models & Guidance**
route. Unedited values retain their exact saved representation beyond a simple
control's display precision; expose that limitation instead of rounding on save.

`UI-06` evaluates how the implemented generation and concept-training
capabilities should read as one continuous CollectiGen workflow. Its starting
point is the existing Dataset selection and `TRN-07` concept, `TRN-01` plan,
`TRN-04` package/run, `MOD-01` resource, `MOD-02` recommendation, `GEN-05`
readiness, `GEN-08` request, `GEN-06` job, `GEN-07` outcome, Ingest return, and
shared progress/recovery state. A proposed interface must compose those records
and services; it may not mirror them into a new project, preset, prompt,
resource, job, or result authority.

The Models workspace owns one reusable role-aware picker for every training,
generation, editing and preparation consumer. It must make a mixed collection
of checkpoints/base models, LoRAs, encoders, VAEs, embeddings, ControlNets,
upscalers and other companions easy to search and select across SDXL, Anima,
Flux and future families. Family, role, installed location, exact identity,
declared or tested compatibility, recommendation, readiness and quality evidence
remain separate facets. A friendly default may assemble a compatible resource
set; expert detail shows and permits deliberate changes to every exact member.
Neither mode silently substitutes a model or treats same-family resources as
interchangeable.
From Models Start, Choose Models for a Task leads to a focused image-generation
recommendation or training guidance. A reviewed generation recommendation stays
unapplied until Continue Reviewed Setup in Generate is chosen. That continuation
must resolve pending Models notes and Setup changes, recheck registry and
guidance evidence, close the Models review, and open one new canonical Generate
draft; it must not overwrite an existing request or imply adapter readiness.
The exact registered model is optional while exploring a goal, but an explicit
Browse Registered Models selection carries its verified identity into the new
draft. A refused transition retains the recommendation for correction or fresh
review. Choosing Return to Setup at its pending-change guard leaves Setup
editable and shows a contextual return to that same reviewed Models state;
resuming never saves pending settings or opens Generate by itself.
The populated Local Models browser keeps search, model choices and selected
details in the ordinary view. View ordering, density and folder navigation are
available through one Customize Browse View action; opening or closing it does
not save a preference or discard a selection or pending notes. If the user
closes it while a folder is selected, name that active scope beside a direct
Show All Folders recovery action. Planning's existing Browse or Change
Registered Model route shows those controls directly rather than nesting two
disclosures. Empty registration keeps its single first action instead of
showing customization controls.
When inspecting one existing model file, keep that file, its family/type
declarations, and Register Model together in a focused review. The registered
collection browser, search, paging, and selected-model Notes are separate
expert context, reachable with Browse Registered Models and a visible return
to the pending file. Exact file identity is disclosed on demand. A stale file
must keep the pending decision and point to Recheck This File; registration
still performs its existing exact-byte guard and does not move or load it.
Generate may persist a path-free presentation label for an explicitly selected
registered resource, keyed to its exact identity, role and family, so Request
and reopened drafts remain understandable. The label does not replace the
generator's executable model name, verified identity, declaration or preflight;
Review retains exact resource detail and the advanced route remains available.
When a recommendation opens Required Model Resources, its contextual return
action copies only deliberately chosen registered identities into the pending
recommendation after current registry/profile checks. Ordinary close discards
those pending choices; neither return nor catalog advice marks files verified,
prepares resources, or authorizes generation. A model selected in Generate but
without a chosen file location for companion recheck is not described as missing.
The locked Generate recommendation starts with the result goal, saved model
label, target and review action. Exact identity, manual companion bindings and
technical evidence/settings remain one visible customization control away over
the same draft; Required Resources stays direct when requirements exist. The
initial footer names the generation action but cannot apply before review.
Generate Request keeps the prompt, readable main-model choice, model guidance,
desired output and readiness path in the ordinary flow. Exact output pixels and
finishing, optional LoRA/VAE controls, and reusable-setup/comparison tools use
named local disclosures; selected additions and exact saved output remain
summarized when those editors are closed. Choosing Custom final size opens its
pixel controls. Disclosure changes neither the saved request nor model or
adapter readiness, and a reopened draft need not expose every advanced field
to communicate the settings that will be used.
Advanced JSON is an optional full-plan editor, not a second request authority.
Advanced offers two named tasks over the same request: **Reusable Prompt Text**
for reviewed image/Outfit fragments and **Full Request JSON** for complete
manual editing. Each task keeps its explanation, pending state and Apply or
Discard actions together. Switching tasks changes neither the plan nor pending
text; source-free drafts with no available fragments open the JSON task first.
Unapplied text stays visible when ordinary Request fields, knowledge fragments,
or model guidance change; the user must apply or discard it deliberately.
If the saved request changed after editing began, applying that older full-plan
text requires an explicit replacement confirmation rather than silently
merging or overwriting newer choices. Invalid text remains available to fix or
discard and never enters a saved draft or generation payload.
Ordinary Request fields have the same visible-versus-saved authority boundary:
an incomplete or invalid expert value stays visible for correction but does
not replace the last valid plan value. While one is unapplied, Check Reviewed
Request, Submit Reviewed Request, Save This Setup, draft Save/Export and the
Setup handoff cannot use the older value as if it were the visible one. Show
Next Step identifies and reveals the exact field, including a collapsed expert
or output disclosure, before a fresh readiness check. Pending Advanced JSON
remains a distinct explicit apply/discard choice, not a silent Request edit.
When an image supplies reviewed Tags or Descriptions as optional prompt
fragments, Advanced shows their recognizable text and kind, with the full text
available on demand. Synthetic fragment IDs remain provenance, never the only
selection label. Checking a fragment does not edit the prompt; Apply appends
only new reviewed text and cannot claim a change when nothing applicable is
selected. With no fragments, the optional JSON editor remains available but
fragment controls yield to a short empty explanation. Outfit browsing controls
appear only when outfit choices exist.
When Outfit choices exist, Advanced offers a browse-only Character and Show
selector for that Character's associated outfits, other-associated outfits,
and generic outfits. This is not a request-wearer or compatibility choice.
Changing either selector leaves the canonical plan, pending full JSON, prompt,
and prepared state untouched. An Outfit's authored prompt text wins over its
display name; an already selected plan fragment wins over a later catalog row.
Checking a new row adds that exact reviewed candidate to the plan without
changing the prompt. A checked row hidden in another browse group remains
selected, is counted near Apply, and is included only by deliberate Apply.
The ordinary Request stays free of this expert browsing surface.
The Image prompt is the first editable description and is sent to the generator.
An optional planning note is explicitly not sent; it and negative-prompt text
stay in one nearby disclosure with an entered-content indicator. A request with
no Image prompt points Show Next Step back to that editor before model/runtime
readiness; neither disclosure nor focus movement copies planning text, submits
work, or changes the saved request.

Use dated official documentation and, where safely available, disposable
current builds of [SwarmUI](https://github.com/mcmonkeyprojects/SwarmUI),
[OneTrainer](https://github.com/Nerogar/OneTrainer), and
[kohya_ss](https://github.com/bmaltais/kohya_ss) as comparative evidence. Study
how their generation parameters, presets, inline help, simple/advanced views,
model browsing, experiment comparison, workspaces, concepts, caption sources,
dataset configuration, training settings, launch, progress, samples, and saved
configuration reduce or increase user work. Record the exact source/version and
the consequence of each pattern. Do not infer that a familiar control, dense
option panel, or engine-specific project format fits CollectiGen merely because
another tool exposes it.

Prototype one goal-led beginner route and one direct expert route over the same
saved plan. The beginner route leads with desired outcome, exact image/concept
scope, a compatible recommendation, blockers, consequences, resource/time
expectations, and one next action. The expert route keeps all supported settings,
exact adapter/config export, provenance and loss detail one disclosure away,
shows overrides as a diff, and can restore the recommendation without erasing a
draft. Both routes preserve return context, cancellation/recovery, lineage,
content-safety choices, offline/manual export, and explicit launch authority.
The investigation must compare complete journeys rather than isolated screens,
measure navigation and meaningful decisions, and finish with reviewed follow-up
scope rather than placing experimental UI in the production workflow.

Generation controls stay in CollectiGen even when SwarmUI performs the work.
The saved generator-neutral request owns prompts, negative prompts, the exact
role-aware model/resource set, seeds, sampling, dimensions, image/mask/control
inputs, transformation strength and every other admitted setting. The selected
adapter translates that request, exposes the exact outgoing payload and any
loss, submits it only after deliberate launch, streams progress/previews, and
returns verified outputs to Ingest. Users must not have to copy a prompt,
reselect a model, repeat settings, find an output folder, or operate SwarmUI's
web interface during the ordinary path. **Open SwarmUI** remains an optional
expert troubleshooting or graph-workflow escape hatch; changes made there do
not silently replace the saved CollectiGen request.

For a new user, CollectiGen is the opinionated workflow layer over that backend.
Lead with repeatable outcome recipes such as a first compatible image, faithful
upscale, restoration, close variation, substantial transformation, or an
admitted video goal rather than exposing SwarmUI's complete parameter surface
up front. Each versioned recipe uses `MOD-02` guidance plus Setup's detected
hardware and applicable measurements to select a compatible model/resource set,
resolution, batch, attention/offload behavior and bounded settings. Explain why
the recommendation fits, expected VRAM/RAM/storage/time, likely quality or
change tradeoffs, and any missing component. **Recommended** means supported
and feasible for this goal and machine; it does not promise the best visual
result without applicable reviewed outcome evidence. Saving, rerunning, cloning
and comparing a recipe preserves the exact request and adapter/runtime/model
versions. Advanced disclosure exposes every submitted field and provenance,
allows deliberate overrides, and can restore the recommendation without
maintaining a second plan format.

Treat machine safety as part of the beginner workflow, not as an error message
after SwarmUI fails. Before launch, combine the exact base model and companions,
precision/offload mode, resolution, batch, video frame count, currently loaded
resources, backend state and competing GPU work into an explainable
VRAM/RAM/disk/time preflight. Default recipes stay within a measured safe
envelope and show remaining headroom. If a request is risky, offer **Use safer
settings** with an exact before/after diff and consequence; do not silently
change models, dimensions, frames, batch, quality or other work. Advanced users
may deliberately override graduated warnings, but known unsupported or likely
machine-destabilizing combinations remain blocked with a concrete recovery
path. An out-of-memory or backend crash retains the exact request and logs,
reconciles partial/unknown outputs, returns the managed runtime to a healthy
idle state where possible, and proposes—not automatically runs—a lower-memory
retry.

If no compatible generator is available, keep the interrupted request and show
one **Set up local generation…** recovery action. Its Setup destination offers
**Use an existing SwarmUI** and **Install SwarmUI for me** through the canonical
component manager. Either path can make CollectiGen the ordinary manager for
compatible configuration, backend and model-path integration, start/stop,
health, updates, repair and logs after an explicit scope preview. Existing
installs are inventoried and backed up where supported before adoption; local
changes, extensions, models, outputs, credentials and unknown files remain
user-owned. Disconnecting one never uninstalls it. A fresh deployment records
an exact ownership manifest, and removal may delete only proven runtime-owned
files while preserving user/shared data by default.

The beginner setup route explains hardware fit, required storage/downloads,
licenses, expected capabilities and one next action. Advanced disclosure adds
the pinned version/revision, prerequisites, install/data/model/output locations,
loopback endpoint/port, backend choice, component inventory, adopted settings,
logs and exact capability probe. Network downloads, prerequisite changes,
server launch, update, repair and removal remain separate explicit actions with
previews. Both origins reuse Models workspace identities and configured folders
rather than copying resources or presenting a second catalog. A verified
offline deployment/import route and neutral request export keep the workflow
useful when downloads, prerequisites, hardware, or a compatible runtime are
unavailable. Successful setup returns to the saved request and reruns readiness
instead of dropping the user on a generic Setup or third-party home screen.
`GEN-09` owns enrollment and ordinary control of an existing runtime; `GEN-10`
owns fresh deployment, updates, repair/rollback, offline packs and owned-file
removal; `GEN-11` owns hardware-safe recipes and admission. `GEN-06` retains
request translation, job execution and verified output return. Later
image/video adapters may reuse the runtime only after their exact media
capabilities and lineage contracts qualify.

### Dashboard local-generation status

The Dashboard includes one compact **SwarmUI connection** card backed by the
canonical `GEN-09` runtime/component record, with update state/actions supplied
by `GEN-10`. This describes SwarmUI image generation only; Training and video
keep their own setup and readiness checks. Saved observations retain their
check time or an explicit unavailable time; they do not prove that the current
model/request can run. **Connection Details…** uses the shared disclosure for
saved diagnostic facts without starting a connection check. Keep repair,
compatibility, check and update actions visible beside the connection; ordinary
Generate navigation remains in the sidebar. Dashboard Help (F1) owns the
explanatory workflow guide connecting Ingest, Dataset collections, Training
and Generate, including the unreviewed Ingest return; it is not a canvas panel.
Optional Tag-name review and saved Tag-update recovery share the existing
status/action panel layout, with visible causes and consistent action widths.
Show each only while its corresponding saved state exists. A recovery record
does not imply a new pending update; retain its separate read-only entry.
Actionable storage and review notices precede optional guidance and diagnostics.
See the [dashboard evidence](DASHBOARD_WORKFLOW_REVIEW.md).

The card is a glanceable control surface, not another settings owner. Show whether the runtime was enrolled or installed
by CollectiGen, the SwarmUI and active backend versions, last health check, and
one clear state: **Ready**, **Starting**, **Busy**, **Offline**, **Needs
attention**, **Incompatible**, or **Update available**. While work is active,
show the current media job and bounded GPU/VRAM pressure without exposing a
second job queue. The primary action follows the state—**Set up**, **Start**,
**View job**, **Reconnect**, **Repair**, **Review compatibility**, or **Update
SwarmUI**—with secondary links to full management and logs.

An available compatible update must be easy to act on without becoming a
silent background mutation. **Update SwarmUI** opens a concise prefilled preview
of current and target versions, release notes, download size/source, license or
dependency changes, locally modified files/configuration, active-job impact,
backup and rollback. A clean managed or explicitly enrolled installation may
update after one confirmation, display phase progress in the same card, verify
runtime/backend/API health, and return to **Ready**. Active work is never
interrupted; local changes, an incompatible adapter/backend, insufficient disk,
or uncertain rollback expand into the detailed Components & Downloads review.
Failure leaves the prior version recoverable and the Dashboard names the next
action. Update discovery may use cached metadata and must show unavailable or
stale status honestly when offline.

Local Generation Setup also exposes confirmed **Stop SwarmUI** and **Restart
SwarmUI**, plus **View Local Logs**. Lifecycle and maintenance occupy separate
short action rows beside the runtime state. Unknown or busy server-wide work and
pending outcomes disable lifecycle writes; Check Connection reconciles an action
without automatically repeating it. Local logs use a bounded plain-text viewer
with a fixed Close action and no upload/export side effect. See the
[lifecycle evidence](GENERATION_ADAPTER_AUDIT.md#runtime-lifecycle-and-diagnostics--2026-09-16).

**Review Installation…** sits beside the local diagnostics and explicitly reads
the enrolled runtime. Its scrolling plain-text report labels live, saved
and unavailable values separately; defaults never stand in for verified
configured paths. Offline enrollment remains reviewable, concurrent UI work
disables another read, and closing the report changes nothing. The shared viewer
keeps Close visible and performs no save, upload or settings write. See the
[installation review evidence](GENERATION_ADAPTER_AUDIT.md#read-only-installation-review--2026-09-16).

An explicit **Check Connection** projects one canonical compatibility result
into Setup and the Dashboard. Missing required API parameters or malformed
responses from the enrolled server offer **Review Compatibility…**; a reachable
backend with an unavailable compatibility check offers **Review Connection
Check…**. Both open the existing read-only report pattern without starting or
updating the runtime. Rechecking can recover to Ready; returning to a saved plan
still requires fresh connection, exact-model binding and preparation there.
Startup polling stops at an actionable compatibility result. Dashboard also
offers Check Connection through the existing Setup route.

Show bounded RAM and GPU memory use, including observation time and unavailable
fields, in both surfaces. These are measurements from an explicit check, not
capacity estimates, streaming telemetry or permission to generate. Rechecks
replace prior observations; disconnect, endpoint change, offline and changed
identity cannot present an old observation as newly measured. In-flight health
results must preserve a newer connection record or a user's disconnect. See the
[health review evidence](GENERATION_ADAPTER_AUDIT.md#health-compatibility-and-memory-observations--2026-09-16).

**Model Folders…** opens one scoped editor beside installation review. Display
the exact current role folders and read-only model roots; adding a folder
preserves existing entries. **Review Changes** presents exact before/after
values without writing. **Apply Changes** saves a local baseline of only the
managed folder settings, checks identity, idle work and stale values, and verifies
the server response. Explain that SwarmUI may create missing directories and
refresh model lists. **Check Recovery** reconciles an uncertain result without
retrying; **Review Restore…** previews selective restoration while preserving
later unrelated settings. Keep recovery and final actions outside scrolling
content. The editor is modal to its Setup window while open, and in-flight
operations retain it until their bounded worker finishes. Closing an idle editor
discards its unapplied draft. Return to the saved generation plan remains explicit
and requires fresh connection, exact-resource and preparation checks. See the
[model-folder evidence](GENERATION_ADAPTER_AUDIT.md#model-folder-setup-and-recovery--2026-09-16).

**Configuration Backups…** lives in Setup's maintenance row. Its Create
Backup tab requires two explicitly selected files and an exact size/fingerprint
preview before **Create Backup**; never infer actual startup paths from defaults.
Explain that the local copies can contain credentials and cover only those files.
Saved Backups supports refresh, verification, comparison and opening a freshly
verified folder. An enrollment is needed to create/compare; disconnected users
can still verify retained copies. Use the shared cancellable worker, fixed
progress/Cancel/Close controls and retained incomplete copies. Do not offer raw
restore or call this a full installation backup. Installation review labels
resource units and unsupported startup/version facts as unavailable. See the
[configuration backup evidence](GENERATION_ADAPTER_AUDIT.md#selected-configuration-backups-and-resource-review--2026-09-16).

The initial implemented surface follows this layout with a permanent Dashboard
card and a dedicated **Setup > Components & Downloads > Local Generation** tab.
The tab keeps folder and loopback endpoint settings, **Use Existing SwarmUI**,
**Install SwarmUI for Me**, health, start, expert open, update and non-destructive
disconnect actions together. Existing-install adoption names CollectiGen-managed
versus user-owned scope before saving. Its source summary distinguishes clean
tracked files, local modifications and an unavailable check. Modified or
unverified source blocks updates, with another check immediately before the
update request. This summary excludes untracked files and does not imply a
configuration inventory or backup. Adoption freshness checks run in the existing
background task so the confirmation does not freeze Setup.
An unconnected **Import Models from SwarmUI** route opens these same Setup
controls and presents an explicit **Return to Model Import** action. Keep the
unsaved import choices, but require a new source read and combined-plan review
after returning; opening or leaving Setup never enrolls a source or registers
files on the user's behalf. A saved import instead uses its recorded recovery
route, not this unsaved handoff.
Fresh preparation names and verifies a
pinned source revision before enrollment; its first launch remains separate and
does not silently acquire a model. Starting is a bounded visible transition:
CollectiGen repeatedly checks the loopback control plane and compatible backend
for up to one minute, reports an early launcher exit, and does not call a live
server Offline merely because its backend is still loading. A live server with
a missing, disabled, or failed backend offers **Open SwarmUI Setup…** rather
than launching a competing server process. The shared record supplies Not
configured, Ready, Starting, Busy, Offline or Needs attention plus version,
backend, last-check and update information to both surfaces. Remaining `GEN-09`/`GEN-10` states and
recovery controls are tracked in the roadmap rather than being implied complete
by this first control-plane checkpoint.

Backend values displayed here are explicitly labeled **Backend ID** or
**Backend IDs**; `0` is a valid SwarmUI backend identifier, not a count. An
explicit update check reads the current nested server, extension and backend
update response while retaining the earlier flat server-response compatibility.
Only core SwarmUI server changes enable CollectiGen's reviewed **Update
SwarmUI…** action; extension and backend updates are named as requiring expert
review in SwarmUI and are not silently included.

When the starting point is an image, offer intents rather than unexplained model
classes: faithful resize/upscale, restoration or detail enhancement, close
variation, and substantial transformation. `AI-02`, `EDIT-01`, `EDIT-02`, and
`GEN-05` through `GEN-08` retain their separate authority and execution
contracts behind that route. Preview expected visual and semantic change,
invention risk, model/resource set, strength, dimensions, cost, destination,
knowledge consequences and recovery before launch. A larger model is never
labelled higher fidelity without applicable reviewed output evidence, and a
generative result never silently inherits confirmed facts from its source.
Every completed generated or transformed image returns to the existing Ingest
review flow with exact lineage and an unreviewed state. Only normal Ingest
decisions may then admit it to a library, Image Knowledge, Dataset or concept,
preserving the collect → understand → prepare → create → collect loop.

The interface target is fast, modern, clean, consistent, and easy to follow
while managing tens of thousands of images. Modern means responsive feedback,
stable layouts and focus, clear hierarchy, readable controls, and a short route
to the next useful action. Extra motion, more dashboards, or hiding expert
controls do not establish that outcome.

- Users choose the degree of automation for each supported workflow. Keep
  manual editing and review first-class; local AI or internet enrichment must
  not become compulsory. Make the effective saved policy and any current-run
  override understandable beside the action, with a direct route to its
  canonical editor in Rules & Automation.
- Distinguish work that may run automatically, proposals waiting for review,
  and work deliberately held or disabled. A policy choice may authorize its
  documented eligible actions; confidence alone never grants authority. Keep
  exact scope, stale guards, recovery, content-safety preferences, and separate
  Local Only/external-action consent boundaries intact. Never turn an automatic
  result into a claim that a human reviewed it.
- Optimize the number of meaningful decisions a user must make. Reuse compatible
  grouped decisions, batch previews, deterministic rules, and exact remaining-
  review queues. Do not ask users to confirm every already-eligible image as a
  ceremony. Grouping does not authorize applying one image's facts to others;
  expose exceptions and preserve each image's evidence and recorded decision.
- Keep quick correction, skip/defer, undo, and return-to-work paths visible and
  keyboard-accessible. Preserve query, selection, queue position, inspector
  context, and deliberate disclosure state after an edit, retry, or handoff.
  Expert evidence, raw paths, identifiers, and advanced options stay available
  through nearby accessible detail; concise summaries lead ordinary use.
- Keep knowledge completeness, the selected caption profile, and training
  dataset readiness distinct. Show the actual next blocker and its direct fix;
  unrelated cautions must not look like several new required tasks. Preserve
  the ability to improve full Image Knowledge after preparing a goal-specific
  dataset.
- Evaluate a coherent journey's input-to-feedback, time-to-usable-result,
  event-loop gaps, repeated work, navigation/confirmation count, and remaining
  human decisions. Use synthetic cold/warm and interrupted/repeated scenarios
  at 10,000/20,000 records. Do not infer decision throughput from a core no-op
  microbenchmark or usability from a zero-clipping screenshot report. Set
  tighter interaction budgets from measured baselines; retain the existing
  [performance limits](PERFORMANCE_ARCHITECTURE.md#required-regression-gates).

The dated [workflow efficiency audit](WORKFLOW_EFFICIENCY_AUDIT.md) records
evidence and proposed applications of this contract. Its roadmap dispositions
preserve completed foundations and identify remaining work without claiming
that these interface refinements are already implemented.

## Shared component rule

Parent child controls before calling show/setVisible, including during hidden
editor construction. Retired previews, chips and issue groups remain hidden,
disabled and owned until deferred deletion; do not detach them into temporary
windows. Regression checks must observe synchronous window Show events during
construction as well as the final top-level inventory. Explicit Tag navigation
updates selection once and binds one requested record, preserving the existing
pending-edit and exact-identity guards. Footer rows retain an owner before
queued attachment and tolerate their separate action host ending first.

Before creating a page-local control, inspect the existing universal image-data editor, shared gallery, tag chips and pickers, confidence and status language, content-safety controls, activity/progress surfaces, and dependency-recovery flows. Extend the shared component when the interaction is the same. A local variant is justified only by a different user decision or data contract, and that difference must be stated in the feature contract and tested.

## Consistency review for new or changed workflows

Before designing a new section or substantially changing a workflow, name the
closest mature workflow and the shared components it uses. Ingest and Dataset
are useful references for selection, preparation and completion; choose another
canonical workspace when it fits the user's decision better. Current contracts
take precedence over an existing screen's defects. Record any necessary
departure and its user-facing reason in the task's evidence.

Apply these checks to the affected states during implementation and self-review:

- **Action ownership:** Apply the existing start-left/finish-right and ribbon
  rules within each working set. A different table or section must not separate
  a selection from its actions. Keep field-local choices beside their fields.
- **One clear next step:** A first-time user can identify what this section does,
  what it acts on and how to begin or continue. Avoid repeating the same heading,
  empty message or action across summary, table and footer. Reuse shared empty
  states; distinguish no records, no filter matches, unavailable data and loading,
  and name the appropriate create, filter, retry or recovery route.
- **Scannable sections, not a long mixed scroll:** Group controls and results by
  the user's distinct jobs, with visible section names or direct section
  navigation when a page is long. Keep the current job's state, choices and
  action together; do not bury an unrelated task below a lengthy table or
  explanation. Break dense status prose into scope, outcome and next action.
  Disclose substantial optional detail, but do not add a toggle merely to hide
  one or two repeated lines.
- **Visible scope matches execution:** Button labels and previews describe the
  complete save or apply scope, including settings on other panes. Changing the
  displayed selection or inputs invalidates any preview or prepared action that
  no longer matches them. Preserve deliberate choices in unaffected roles.
- **Ordinary correction is discoverable:** Supported add, edit, remove, cancel
  and return paths are visible in the ordinary workflow where applicable.
  Technical JSON is not the only way to perform an already-supported decision.
- **Natural wording and honest state:** Apply the existing plain-language rules
  to dynamic messages, confirmations and empty states as well as static labels.
  Reviewed, completed and ready are distinct from evidence confidence; never
  manufacture a confidence value from a workflow status.
- **Evidence matches the implementation:** Inspect affected synthetic captures
  for hierarchy and clarity, not only geometry. Verify the requested theme is
  applied. Capture actual widget text or obtain it from the real action instead
  of maintaining a separate copy of product wording in a visual fixture.

Record the comparison and any remaining comprehension risk in the existing
change-to-check map or handoff. This is a focused review of changed workflows,
not a requirement to repeat the full UI audit or add tests for harmless wording.

### Goal-led journey evidence

Apply the affected `UI_JOURNEYS.json` goal during every UI change and normal UI
inspection. Check novice clarity and advanced access even when the current test
targets another detail. Compare the nearest mature section for hierarchy,
spacing, responsive structure, action/component/status/recovery placement and
language. Record drift, unclear scope/state/next action, hidden correction,
duplicated actions, or overwhelming advanced controls as an in-scope fix,
existing owner, proposed stable ID, or reviewed/not-planned finding. A departure
needs a user-facing reason; do not ignore it or silently expand the task.

Before implementing a new workflow or material route change, record its user
goal, real application entry, visible actions, visible and saved completion, and
cancellation/correction/failure/recovery behavior in `UI_JOURNEYS.json`. Name
the closest mature workflow and justify each new top-level action, dialog, or
page-local interaction that cannot reuse it.
Define both a first-time-user route and an advanced customization route over the
same canonical draft and authority. The default route leads with purpose, scope,
readiness, consequences and one next action. Advanced options stay discoverable
and one disclosure away, but do not crowd the default surface; they expose every
supported deliberate choice, show overrides, restore the recommendation, and
return without losing context.

Journey evidence starts from that real entry and operates visible controls. A
test that calls a private handler, injects a completion callback, directly changes
a tab/index/selection, or constructs a downstream dialog may prove a component
invariant but does not prove discoverability or continuity. Keep component,
supported-1080p geometry, ordered journey, and subjective/manual evidence
separate. `tools/ui_journey_contract.py` validates the manifest and refuses a
`passing` state without named tests, a visual runner, ordered captures, and the
visible-control-only declaration. Passing automation still does not replace a
manual comprehension or hardware gate named by the owning roadmap criterion.

## Required task evidence

The dated [UX-01 cross-application workflow and layout matrix](UX01_WORKFLOW_LAYOUT_MATRIX.md)
is the consolidated handoff from the three pre-`QA-02` polish sweeps. It maps
page ownership, typed handoffs, adaptive geometry, dialog behavior, and state/
recovery placement across all seven workspaces while keeping the remaining
clean-machine and direct accessibility checks explicitly open for `QA-02`.

Every affected task brief or handoff should answer these questions:

1. What is the user's primary decision, and which authority can it change?
2. Which relationships and stable IDs are involved, including direct, inherited, derived, suggested, reviewed, or confirmed state?
3. Which shared workspace, gallery, editor, chips, pickers, menus, status language, and recovery paths are reused or extended?
4. What are the single- and multi-selection rules, mouse paths, accessible alternatives, and disabled-action reasons?
5. How are exact counts, bounds, stale results, breadth, depth, long text, and continuity handled?
6. What do save, failure, recovery, and forward compatibility guarantee?
7. Which focused tests, scale fixtures, accessibility checks, and relevant 1080p visual states provide evidence?
8. Which roadmap item, feature contract, bug entry, and changelog note were reconciled?
9. For a new or substantially changed workflow, which goal-led journey ID proves the real entry-to-result path, and is its automation state honestly planned, partial, or passing?

Automated tests should cover affected invariants and state transitions. User-visible UI work also requires inspection of the actual affected 1080p screenshots or states. Run the seven-page smoke matrix when shared shell/components, navigation, theme/layout foundations, or multiple pages could regress; reserve the full matrix for cross-application UI/lifecycle changes and final gates. Direct screen-reader, high-contrast, or user review remains open only when the acceptance criteria or affected risk requires it. Do not check a roadmap task while any applicable review gate remains incomplete, and do not add unrelated visual or manual gates to non-UI work.

## Related contracts

- [Roadmap](ROADMAP.md)
- [Qt migration and interaction parity](QT_MIGRATION_PARITY.md)
- [Knowledge architecture](KNOWLEDGE_ARCHITECTURE.md)
- [Confidence visual language](CONFIDENCE_VISUAL_LANGUAGE.md)
- [Category Workspace contract](CATEGORY_WORKSPACE.md)
- [Bug backlog](BUG_BACKLOG.md)
- [Codex task brief and handoff template](CODEX_TASK_TEMPLATE.md)
