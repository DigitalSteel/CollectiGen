# released-changelog-wrapup-006 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="v0100-history"></a>
<!-- collectigen-history:start changelog_release:v0.10.0 -->
## v0.10.0 — 2026-07-18

- Added first-managed-scan Image Knowledge authority: every writable image without JSON receives an atomic minimal `.tags.json`; optional first-scan TXT and embedded Metadata become unconfirmed findings alongside dedicated generator records, exact raw payloads, standard facts, and fingerprints. Existing current JSON is the normal reuse boundary, so routine scans do not reread external Metadata; Setup provides an explicit **Refresh Metadata** action. Automatic merge and global-ignore rules now run unattended with journaled confirmed-data changes, while conflict rules only flag retained values for review and per-image ignores continue to suppress rejected findings. Separately configured automatic SDXL Tag and Plain Language Description models store exact completed-run identities, skip current work, and support forced one-image or selected-image reruns from shared gallery context menus. Background library/Ingest work reports bounded progress, cancellation, resume, and partial failures without overwriting existing, read-only, unavailable, or concurrently changed data. User-facing image-data terminology is standardized as Metadata, SDXL Tags, and Plain Language Descriptions.
- Removed whole-library file probes from the normal Dataset-page click path: the default filters now reuse the in-memory inventory, and an empty hidden-rating policy no longer opens every JSON sidecar merely to establish that no image is excluded. This keeps Dataset navigation responsive while first-scan authority materialization is using the same drive.
- Fixed first-scan Metadata batches containing UTF-8 text on Windows: ExifTool output is captured as bytes and decoded explicitly as UTF-8, preventing the legacy system code page from discarding every record in a successful 64-image batch. ExifTool's normal batch-count summary is no longer presented as a per-image failure. The observed post-100% pause was separately traced to the already-fixed synchronous Dataset refresh in the running pre-fix build.
- Established `OFF-01` as a pre-v1.0 offline-first release gate: all local workflows and installed-model AI must work with the network blocked; internet sources remain optional, explicit acquisition paths whose dated cached results stay usable offline; verified model/component packs support online installation and offline import without hidden runtime downloads.
- Formalized the product north star as an offline-first unifying architecture for AI image generation: neutral Image/System Knowledge and versioned adapters connect fragmented generators, models, resources, sources, datasets, and exports while progressive disclosure serves newcomers without removing expert provenance and control.
- Added `TRN-01` for a future plain-language dataset-to-training handoff and strengthened the ongoing UX contract: training preparation must begin with the user's goal, explain readiness and recommendations, preview exact outputs and resource implications, produce a reproducible neutral manifest, and retain advanced trainer detail without requiring newcomers to understand unexplained jargon.
- Defined the continuous product lifecycle from image intake through understanding, tagging, search, organization, dataset preparation, training handoff, non-destructive editing, local generation, and managed result learning. Added `EDIT-01` for a shared provenance-preserving derivative workflow so raster tools and later AI edit adapters return verified results to the same library instead of becoming another isolated utility.
- Added `MOD-01` for a unified local model/resource workspace: hash-based identity and compatibility, cross-tool installed locations, usage and evaluation links, safe metadata inspection, and verifiable parent/derived lineage allow users to work with existing models and preserve fine-tuned, merged, converted, or newly created versions without separate feature-specific catalogs.
- Added `LRN-01` for a large offline Learning Library: fast local search, goal-led guides, concepts, examples, version-aware compatibility and troubleshooting, contextual Help, verified offline-importable Learning Packs, and any future locally grounded answers remain cited instructional guidance rather than image, system, or automation authority.
- Added `COLLAB-01` and strengthened the pre-v1 data-integrity baseline for shared team libraries: portable sidecar authority stays beside images, per-machine caches stay local, and concurrent/offline/reconnected work uses exact stale checks and explicit three-way conflict review rather than shared SQLite or last-writer-wins.
- Fixed the shared Ingest and Dataset galleries so opening, closing, or resizing the selected-image sidebar immediately reflows existing cards to the available width without reloading thumbnails, losing selection, clipping the last column, or adding a horizontal scrollbar.
- Removed redundant “selected” wording from selection-aware action rows across Ingest, Dataset, Automation, Review Center, and AI confirmation dialogs. The visible selection count or checked-list context now establishes scope once; explicit wording remains where users must distinguish one image from all selected images.
- Routed ordinary pytest temporary files and cache state through ignored repository-local `data/user` roots. Collision-safe numbered runs no longer depend on mutable Windows temp permissions, and a stale legacy `.pytest_cache` can no longer block collection; explicit `--basetemp` overrides remain supported.

- Fixed Ingest evidence handling so new TXT captions, metadata tags/descriptions, and automatic AI results are cached together as source-attributed findings inside the authoritative `.tags.json` record instead of being confirmed during import or auto-prepare. Every import or AI run compares findings with confirmed Image Knowledge, the existing review cache, per-image rejections, and active automation/conflict restrictions before caching only novel allowed findings; duplicate TXT/metadata observations retain all source labels and multi-model consensus retains its current-run votes without creating duplicate review entries. Parsed SwarmUI/A1111/SD.Next/ComfyUI generation records, exact raw generator payloads, and standard image facts such as resolution remain separate JSON reference data rather than training tags. JoyCaption results remove the formatted chat prompt and model control tokens before becoming reviewable prose, while retaining the exact raw model output separately; legacy cached JoyCaption evidence is cleaned when loaded.

- Refined the unified Qt workflows around automation-first, gallery-first review: Dataset now separates browse and focused-review setup while showing visible-page Image Knowledge completeness; Ingest presents a compact prepare/review/organize path with state-grouped cards and optional AI/recovery tools on demand; the universal editor is quieter during sustained queues; and active versus selected states remain simultaneously visible on shared image cards.
- Modernized gallery interaction across Ingest, Dataset, and Problems: clicking selects one image, Ctrl-click toggles, Shift-click selects a range, right-click exposes contextual selection/edit/view actions, compact selection and density controls live in an attached gallery toolbar, and a remembered thumbnail-size slider reflows 12–96 images per page without losing the selected set. Selected cards receive a visible blue outer outline, the active card is stronger, the nested red/orange/yellow/green Image Knowledge border remains visible, and fixed thumbnail slots prevent loading or selection from resizing cards.
- Made the shared single-image view responsive: the universal editor refits its original-resolution preview whenever its window or splitter pane changes size, gallery double-click previews use the same viewer, the mouse wheel zooms around the pointer, and double-click returns to fit-to-window with bounded dimensions for large images.
- Reorganized dense workspaces with progressive disclosure: Ingest uses one Image data summary instead of redundant Identity and Finish tabs; character type, known-character, and outfit assignment now live in the universal image-data editor. The gallery-level completion action is the normal path into the library, with a compact manual folder override under optional recovery actions. The summary combines confirmed data with a source-attributed, read-only list of additional information and offers only Import all or the universal editor for selective changes and per-image ignores. Dataset consolidates status, comma-separated tags, descriptions, and sources into one Summary beside Training and Issues, with secondary image actions collapsed; Review separates decisions from example images and uses bounded 100-item pages; and Knowledge reduces its primary list to Tag, Category, and Status while moving details into Basics, Relationships, Safety & sources, and References tabs.
- Removed blocking work from image selection: Ingest no longer decodes a hidden full-resolution preview or starts a per-click destination calculation; Dataset calculates readiness/issues in a cached background task and no longer re-reads every visible image's safety record merely to update selection counts. Real mouse-input regression checks keep Ingest and Dataset click handlers under 200 ms, and Windows ExifTool reads/writes suppress transient console windows.
- Added independent per-rule Automation choices and an in-page guided Yes/No review that presents one image and one proposed tag change at a time, supports Y/N shortcuts, keeps manual image-data editing one action away, and composes only accepted changes through the existing stale guards and recoverable apply path. The unified Merge Rule editor now covers exact, specificity, combination, and reusable-wildcard replacements through searchable System Knowledge selectors and a visible wildcard picker; the only separate rule action is Always ignore tag. The rule list explains origin as Built in, My rules, or System Knowledge. An on-demand Suggested merges scan ranks repeated, uncovered broad/specific tag pairs from confirmed library data and opens a prefilled rule for review without creating anything automatically. Automation preview holds newly introduced semantic conflicts unchecked, explains them before application, and requires deliberate selection; reversible ignore rules remove unwanted existing tags while suppressing the same future AI/source suggestions without deleting raw evidence.
- Added smart Ingest preparation for missing and contextually weak tag sets, leaving strong sets unchanged and keeping generated tags as reviewable evidence after automatic merge/ignore transforms and diagnostic conflict flagging. Incoming scans, state classification, and batches now run in the background with progress and conflicting controls locked. A shared bounded long-work gate prevents duplicate or competing Dataset, Ingest, Review Center, and Automation jobs while leaving manual review available; matching prior AI work is skipped using durable image/model/prompt/settings evidence unless the user explicitly confirms reprocessing.
- Reorganized Setup into General, Libraries & folders, AI analysis, Components, and Knowledge & maintenance sections, retained immediate accessibility/theme behavior and dependency recovery, embedded component/model setup in the Components tab instead of opening a separate window, replaced the disjointed capability-button grid with a clear Ready/Setup needed list whose actions appear only when needed, and expanded the 1080p visual matrix across every new section and focused-review state.
- Expanded local structured tagging to five compatible WD v3 models with downloadable per-model components, ordered enablement, minimum-agreement consensus, optional rule-aware auto-merge, new-conflict holds, and persistent per-image tag ignores. Compact model cards explain each model's best-fit quality/size/architecture role, link to the official source, and distinguish published validation F1/model size from the speed measured on this computer. The same batch path is available for incoming and existing Dataset images, while auto-prepare can pair the structured baseline with JoyCaption for missing or thin descriptions.
- Added a background hardware benchmark that compares CPU and CUDA cold/warm throughput and supported multi-image calls, stores per-model seconds-per-image estimates, and recommends—but does not silently apply—a device and batch size. CUDA dependencies can now be installed from Setup, Windows packaged DLLs are loaded explicitly, TensorRT compilation is avoided, and CPU remains a recoverable fallback.
- Removed the large Ingest preview, reserved the lower-right for completion actions, enlarged the primary galleries, and added a remembered 12–96 image thumbnail-size slider shared by Ingest, Dataset, and Problems. Routine batch success now stays inline, while errors retain explicit dialogs; repeated unchanged preparation no longer rewrites sidecars whose regenerated evidence differs only by transient generation-record IDs.
- Completed a cross-application 1080p UI attention pass: empty workspaces now show one concise next step; contextual guidance is available from compact page Help actions and the Help menu instead of persistent legends or tutorials; actions use shorter verb-and-object labels and content-sized geometry instead of expanding across sparse rows; active-image emphasis preserves red/orange/yellow/green status borders; Problems uses the shared safety-aware gallery, background scanning, and universal manual editor; Automation opens on its cleanup job with specialist filters on demand; Review Center defaults to meaningful decisions; Knowledge replaces raw provenance and health text walls with summaries and drill-down details; and dependency internals are collapsed until requested. Routine successful saves and scans report inline so review work is interrupted only for decisions or errors.
- Made the normal Windows launcher hand off to `pythonw.exe` after validating the bundled runtime, so the command prompt no longer remains open with the application; startup failures still use native visible error and repair prompts.
- Fixed windowless AI-model setup by supplying safe output sinks to progress-oriented download libraries, suppressing transient installer and ExifTool consoles, and labeling failed dependency tasks as failures instead of displaying a misleading success title. Setup now reuses one dependency snapshot instead of launching an ExifTool verification for every displayed row. JoyCaption uses CUDA when the installed PyTorch build supports it and falls back cleanly to CPU instead of requesting an unavailable GPU.
- Consolidated every AI model installation into one capability action: choosing a WD tagger or JoyCaption now installs its complete runtime bundle before downloading the model, including from technical model rows. Individual Python packages remain visible only as collapsed diagnostics and are no longer presented as separate setup tasks.
- Added a compact app-wide activity strip that keeps the bounded background task and its progress visible across page changes, while retaining detailed status and cancellation beside the affected workflow. Known totals now show an explicit percentage and item count; unknown startup/download phases use a labelled empty bar instead of Windows' misleading permanently full busy bar. Empty Image Knowledge records also remain valid active selections, so images with no confirmed tags can still expose AI suggestions, per-image ignores, and manual editing.
- Fixed Auto-prepare's misleading 100% stall by budgeting model load, inference, and release phases before the image assessment reaches completion; the active phase now names the model being prepared or released. Sequential taggers release GPU/CPU sessions between models, JoyCaption releases its pipeline after a batch, ONNX CPU fallback is limited to two worker threads, and Ingest preparation runs at lower background priority so the desktop remains usable. A visible Cancel safely action stops between model/image units while preserving completed work. AI confirmation dialogs and the selected-image Ingest actions now show a hardware-benchmark estimate for the current image count, enabled models, provider, and batch size, clearly noting cold-start or unbenchmarked-model uncertainty.

- Made Find image questions explainable, fingerprinted, cached, incremental, determinate, and cancellable while preserving resolved decisions and invalidating only changed image/evidence inputs.
- Indexed character/series/trait evidence and existing question source keys, eliminated unchanged-scan task replay and persistent rewrites, throttled progress events, and made Review Center filtering debounced and memory-only. The synthetic 10,000-image gate now completes a first question scan in about 21.05 seconds and an unchanged scan in about 3.97 seconds.
- Added Review Center queue-health triage for punctuation, caption fragments, duplicates, and invalid candidates, with search, quality grouping, paging, and safe bulk disposition.
- Added a shared append-only operation journal with content-addressed snapshots, compact per-image operation references, legacy automation-checkpoint import, retention cleanup, restart-safe automation resume, cancellation, and undo.
- Unified active redundancy semantics across suggestions, the universal editor, automation preview/application, normal captions, and separate exports; deterministic high-confidence rules may simplify projections while judgment-dependent rules remain review-only.
- Strengthened character review automation with series-aware alias disambiguation and explicit single-subject identity-mismatch questions, and added representative merge/wildcard/combination/conflict safety audits and candidate discovery.

- Added sanitized Forge/A1111, SD.Next, SwarmUI, and ComfyUI API/workflow contract fixtures containing no private prompts or images.
- Added forward-compatible typed generation resources for checkpoints, UNets, text encoders, VAEs, LoRAs, embeddings, ControlNet models, upscalers, and extension resources, including hashes, source/version IDs, compatibility, weights, triggers, and provenance.
- Added neutral first-pass, hires, refiner, control, and post-processing stages with multiple seeds, batch coordinates, durable init/mask/control references, generator extras, and unchanged exact raw payloads inside Image Knowledge schema v3.
- Added graph-aware ComfyUI parsing and loss-aware Forge/A1111, SD.Next, SwarmUI, and ComfyUI translation previews that distinguish supported, translated, approximated, untranslated, and unsupported settings.
- Added contextual conflict rules that distinguish image-wide conflicts from same-character conflicts.
- Added subject-count, rating, and hair-length conflict knowledge.
- Added a fast visual conflict-review workflow with keep-one, remove-both, valid-exception, and advanced-edit choices.
- Added conservative knowledge enrichment for obvious categories, reusable subjects, and subject-count relationships.
- Added grounded WD EVA02 and JoyCaption batch-analysis workflows and model settings.

- Added category-owned deterministic tag ordering with inherited Rating 900 → Other 100 baselines, reviewed per-tag overrides, canonical alias collapse, coherent multi-subject ordering, schema-v4 migration, and strict separation from content sensitivity.
- Applied the shared priority renderer—with automatic alphabetical ordering after priority—to every normal caption-writing workflow; stale TXT order now has a small explainable Projection Health deduction and selected Dataset images can be repaired through a backed-up, verified batch action.
- Expanded the Knowledge workspace with category ordering/inheritance controls, priority and provenance inspection, collision prevention, collection evidence, health review, ordering-group filters, and bounded large-result materialization.
- Reduced the full 28-view visual matrix from exceeding two minutes to about 20 seconds by lazily loading the 10,000-tag alias selector and using pattern-only related-question matching; the runner now records phase timings and fails on missing captures, save failures, or layout issues.
- Added conservative source-grounded Occupation / Role and Subject Relationship categories, 69 reviewed shipped-category improvements, reproducible default-building provenance, and explicit review policy for the remaining mixed uncategorized vocabulary.
- Added ownership-aware animal-ear species conflicts, clearer definite/ambiguous conflict explanations, common page-level conflict resolutions, and a recoverable quick-confirm batch for deterministic merge rules.
- Removed obsolete hidden Dataset edit controls in favor of the universal image-data editor, adopted current automation service names with compatibility aliases, hardened Knowledge Pack extraction against unsafe archives, and reconciled the roadmap/architecture/migration documentation with a concrete final release gate.
- Reduced warm pre-window startup from roughly 3.8 seconds to about 0.38 seconds by fingerprinting unchanged default-knowledge inputs, creating heavy workflow pages on first use, and eliminating redundant initial page reloads; 10,000-image remembered-cache restoration measures about 0.20 seconds.
- Remembered shared/network libraries now show cached data without first probing an unavailable root, warn clearly when background validation cannot reach the files, and checkpoint successful Image Knowledge schema discovery so later starts inspect only new or changed sidecars while retaining migration backup, stale-file, read-back, and recovery safeguards.
- Made the seven-page 1080p visual smoke pass the fast default; the deliberately slow dialog/state matrix now requires `--full`, and multi-resolution release coverage requires `--full --extended`.
- The main window now opens before a remembered library is restored. Library cache loading and validation run in the background with visible status and progress, so slow shared drives no longer make startup appear hung.
- Startup now detects older per-image `.tags.json` schemas and automatically upgrades valid records in a background batch with backups, stale-file guards, semantic read-back verification, per-file recovery, and an end-user summary; invalid or ambiguous JSON is left untouched.
- The image-data editor now labels its source-attributed decision tab Review findings, places consistently named Suggest tags/descriptions with AI actions beside those findings, keeps the editor open while either model runs, and refreshes newly generated evidence in place. An explicit single-image scan runs immediately instead of asking whether matching evidence should be processed again; repeated tagger results merge new predictions into the matching model cache while preserving accepted/ignored decisions. Metadata and AI output remain source-labelled unconfirmed findings until added or ignored; long descriptions wrap as readable multi-line evidence; compact mixed Add checked and Ignore checked decisions persist; and confirmed data plus active automation rules filter redundant findings. JoyCaption now uses its required string chat template with a separate image input, fixes the prior list-processing error, defaults to a grounded 3–6-sentence visual paragraph, and imports confirmed prose as sentence-level plain-language Image Knowledge while preserving the original generated paragraph as evidence.
- Fixed embedded-tag saves for PNG/XMP files whose existing Subject list was retained by ExifTool's same-command clear/append behavior. Tag Manager now clears that list in a separately verified step inside the existing full-file backup transaction, writes only the confirmed replacement tags, verifies the description and exact generator fields, and describes this projection to users as an embedded recovery copy instead of exposing the ambiguous term “backup tags.”
- Added authoritative Image Knowledge schema v3 with distinct confirmed-present, confirmed-absent, and export-excluded tags; standard metadata, file identity, verified projection state, and forward-compatible unknown-field preservation.
- Added previewed JSON-to-TXT/XMP reconciliation with stale-preview rejection, exact discrepancy lists, atomic text writes, per-image recovery manifests, cancellation, automatic rollback, read-back verification, and unchanged raw generator-payload checks.
- Replaced the flat readiness penalty with an explainable four-component Image Knowledge completeness score, contextual representative baselines, explicit deductions and repair actions, and no conflation with AI or automation confidence.
- Added an attributed compiled community-knowledge layer with 10,865 known tags, 2,661 canonical characters, 461 series, 95 alternate outfits, collision-safe aliases, and aggregate character-tag tendencies that contain no machine-local image data.
- Added conservative character-identity review suggestions from exact tags, explicit plain-language mentions, and distinctive multi-tag trait bundles; one canonical character is retained per identity and uncertain wording is never silently merged.
- Added reviewed local-to-default knowledge promotion with safe candidate selection, reference validation, backups, upgrade-aware synchronization, and exclusion of private observation data.
- Added hash-only reviewed promotion exclusions so rejected caption fragments and ambiguous local records do not recur, while later corrected versions return for review without leaking their text into defaults.
- Expanded reviewed content-sensitivity defaults to 279 unambiguous tags with conservative general, sensitive, questionable, and explicit thresholds, semantic-category separation, and overmatch protection.
- Completed rating controls with pre-pagination gallery hiding, hidden-safe batch selection, protected secondary previews, neutral badges, optional session reveal memory, and non-destructive rating-aware caption export.
- Expanded Knowledge Health with full-default sensitivity comparisons, omissions, conflicts, low-confidence evidence, selective reviewed bulk decisions, intentional-unclassified preservation, backups, and promotion eligibility.
- Added third-party source notices and complete Apache-2.0/WTFPL license copies for the compiled WD and 2026 wiki-derived factual vocabulary.
- Store generator-neutral regeneration references as structured per-image data while preserving the exact raw metadata.
- Parse common SwarmUI, Forge/Automatic1111, SD.Next, and JSON metadata into prompts, models, samplers, seeds, sizes, LoRAs, and extensible generator-specific settings.
- Added faster checked-image review in Ingest with Previous, Skip, Save & Next, keyboard shortcuts, and unsaved-change protection in the universal image-data editor.
- Separated parsed generation settings from read-only exact raw metadata so provenance remains clear during ordinary tag and description editing.
- Expanded the Qt migration contract to cover previously omitted less-used workflows, report whether migration is actually complete, and run without importing the Qt runtime.
- Added native Dataset folder-audit results, explicit per-image conflict outcomes, and selective management of remembered tag and conflict exceptions, subsequently completed through Qt visual verification.
- Added a native Qt dependency and model manager for application packages, WD EVA02, JoyCaption, and ExifTool, with automatic setup offers when users request tasks whose local components are missing.
- Added first-run core-component checks: the launcher can bootstrap PySide6 before Qt starts, and the running app offers its native installer when other required components are missing.
- Added a portable Windows runtime builder pinned to Python 3.13.14 with pip, PySide6, Pillow, and ExifTool 13.59 included; the Qt launcher prefers it, while startup installation remains a repair fallback.
- Added launch recovery for damaged private Python runtimes, pip, and broken Qt/image imports, including dependency-free native Windows repair prompts, a confirmed forced package repair, and one clean startup retry.
- Added an official-source core dependency update check and exact resolved-version manifest for release validation without silently changing user installations.
- Completed the native Problems workflow without redesigning Ingest: single or checked incoming images can be routed while preserving subfolders, and Dataset now provides a dedicated browser for exact recorded restoration or reorganization into the library.
- Clarified that legacy UI code is migration reference material only; it will not receive new features or be bundled into the finished Qt application.
- Consolidated Dataset onto the shared Qt thumbnail and image-card components used by Ingest and Knowledge, and documented unity rules for all remaining migration work.
- Completed native Review Center image questions: scan the open library, apply or reject proposed image changes, classify visual-style relationships, preserve resolved decisions, and inspect examples through the shared thumbnail gallery.
- Completed native merge-rule cleanup review: scan the open library for deduplicated proposals, preview current and proposed tags, apply or reject per image, regenerate TXT captions when requested, or disable a rule without changing image data.
- Made the migration audit account for every legacy user-facing entry point so an old workflow cannot silently disappear from the native, partial, planned, or retired contract.
- Fixed large vocabulary intake so thousands of accepted tag names are indexed efficiently, saved in durable checkpoints, shown with progress, and retained across restarts; recovered 4,861 previously interrupted names into the local Knowledge store.
- Removed an all-to-all fuzzy comparison from automatic Knowledge health scans so the native Knowledge and Review pages remain responsive with more than 5,000 tags and questions, and made shared reference galleries tolerate missing or inaccessible image paths.
- Changed knowledge packs to contain portable user additions only, including outfits and plain-language collection descriptions, while excluding shipped defaults, discovery evidence, usage history, and machine-local provenance.
- Added semantic duplicate detection during knowledge-pack import using normalized names, aliases, and collection context instead of relying only on installation-specific IDs.
- Added reviewed tag-level content-sensitivity knowledge, conservative category repairs, stale-discovery reconciliation, and editable sensitivity fields in the native Knowledge page.
- Added an ignored `.venv` development bootstrap with a separate test dependency list while keeping packaged users on the bundled private Python runtime.
- Added a unified confidence and issue language across shared image cards, Knowledge, and Review Center: red/orange/yellow/green status indicators with text labels and tooltips, plus a blue selection override.
- Added shared right-click context menus for image cards, Knowledge tags, and Review questions while retaining visible controls for bulk and keyboard-accessible workflows.
- Added a persistent color-blind accessibility toggle that composes with every existing theme and distinguishes confidence states with both a color-vision-safe palette and patterned borders.
- Completed native Dataset parity for conflict decisions, remembered exceptions, folder audit/reorganization, selected multi-image AI review, exact training-caption preview, and detailed readiness/issues inspection; removed the legacy advanced-cleanup fallback button.
- Unified primary and reference image collections on the shared asynchronous card gallery, with one consistent interaction model: single-click activates, double-click opens the built-in larger view, and right-click offers universal data editing, an external viewer, and path copying.
- Separated the blue active-item border from batch membership: checked images retain their confidence border while the visible checkbox communicates batch selection.
- Moved multi-image AI analysis into the shared core service so Dataset and Ingest use the same evidence persistence, reconciliation, progress, and per-image recovery behavior.
- Completed native Knowledge identity/reference parity with searchable character, series, outfit, visual-style, tag, description, folder, and filename filters plus shared gallery editing.
- Completed native Setup parity with caption presets, advanced JoyCaption generation controls, startup dependency-repair preferences, and an immediately applied tooltip toggle.
- Visually verified the unified dependency manager and task-time recovery contract while keeping large AI model downloads explicit and optional.
- Added native Rules & Automation with current and preserved rule editing, reusable template values, background impact previews, confidence filtering, per-image selection, and universal image inspection/editing.
- Added stale-preview protection and an incremental restart-safe automation checkpoint so large applied batches remain undoable after an interruption or application restart.
- Retargeted visual regression coverage to the supported 1080p minimum, 1440p/scaled-4K, and native-4K workspaces; the expanded 40-view pass reports no layout issues.
- Removed the unreachable Qt bridge that could open the old interface now that every navigation page is native, and documented a guarded legacy cleanup audit that protects reusable automation knowledge.
- Made the unified Qt application the primary `Start_Tag_Manager.bat` target, removed Preview labeling and Tkinter bootstrap fallbacks, and retained the old preview launcher name only as a compatibility alias.
- Migrated legacy automation intent into layered versioned defaults and private user additions, with semantic deduplication, curated variables, confidence reductions for ambiguous combinations, and one-time upgrade import.
- Added a four-level gallery visibility preference—general, sensitive, questionable, or explicit—with automatic thumbnail blurring, right-click reveal, and intentional double-click viewing while keeping all rules and editing available.
- Removed the superseded Tkinter interface, retired standalone workflows, old tag-rule processor/index, legacy-bound visual test, and obsolete preview-launcher alias after replacing their remaining test contracts with native Qt and shared core coverage.
- Made 1080p the routine visual-regression target while retaining 1440p/scaled-4K and native-4K captures behind an explicit `--extended` check for layout-sensitive changes.
- Added a repeatable disposable 10,000-image/task and 5,000-tag performance profile; reused parsed dataset snapshots across interactive filters and searches, debounced large Knowledge searches, removed redundant Review reloads, and accelerated common automation-rule matching without changing variable rules.
- Made shipped automation rules and reusable value lists editable through durable per-user overrides, including local disable behavior, and linked concrete rule terms to the shared tag Knowledge vocabulary while keeping templates as patterns.
- Fixed restored Windows geometry so the complete decorated frame, including the title bar and Dashboard header area, is clamped onto the active monitor.
- Added a native reviewed knowledge-promotion workflow with semantic duplicate avoidance, portable sanitization, reference validation, selective approval, timestamped backups, atomic default updates, and upgrade-safe synchronization that preserves local corrections.
- The promotion review now teaches deterministic, high-confidence tag categories directly to both the working knowledge and promoted defaults; ambiguous tags remain uncategorized for explicit review.
- Kept Knowledge Pack exports limited to true user additions after promoted tags, characters, series, outfits, categories, and patterns are synchronized into local working stores.

### v0.9.0 Qt migration foundation

- Added a staged PySide6/Qt application with persistent navigation, themes,
  window placement, cached library restoration, and background refresh.
- Added a native Qt Dataset gallery with asynchronous paged thumbnails,
  filename/tag search, caption and organized-data filters, and an integrated
  image inspector.
- Added native tag and written-description editing with sidecar persistence,
  training-caption regeneration, cache refresh, and undo.
- Added gallery-based batch workflows for verifying existing tags, finding
  missing tags, and reviewing contextual conflict rules.
- Added scoped exception memory so intentional decisions are not repeatedly
  presented, with automatic cleanup when an image is later changed.
- Added Follow Windows, Light, Dark, and Midnight Blue themes.
- Improved legacy-window sizing and Qt geometry recovery so stale saved states
  do not open oversized or off-screen windows.
- Kept the existing interface available as a fallback while remaining
  workflows are migrated to Qt.

### v0.8.8 responsive text and overflow

- Added reusable labels that wrap according to their actual available width
  instead of fixed pixel assumptions.
- Applied responsive wrapping to dashboard workflows, recommended actions,
  Setup summaries, Dataset guidance, Review Center guidance, and AI descriptions.
- Added an auto-hiding scrollbar to the JoyCaption instruction editor; it
  appears only when the text exceeds the visible editing area.
- Kept tags, filenames, and other single-value inputs on one line for fast
  scanning and predictable editing.

### v0.8.7 remembered windows and cleaner dashboard

- Stopped content auto-fit from expanding the primary application to near-full
  screen on startup; the main window now opens at a comfortable default size.
- Added persistent size, position, and maximized-state memory for the main app,
  AI settings, dependencies, storage, knowledge packs, encyclopedia, knowledge
  editor, knowledge health, character references, and general settings.
- Saved positions are constrained to the visible desktop so windows remain
  recoverable after monitor or resolution changes.
- Removed Working Library selection from the Dashboard; library and storage
  configuration now live in Setup and the File menu.

### v0.8.6 workspace-focused layout

- Replaced the oversized editable Current Dataset section with a compact
  Dashboard header and Working Library selector.
- Embedded common startup, tooltip, subfolder, and gallery preferences directly
  into the Setup tab instead of requiring a second settings window.
- Added an inline summary of Ingest, Working, and Problems storage locations.
- General Settings from the Tools menu now navigates to Setup.
- Made AI Settings vertically scrollable with Save and Cancel fixed in a footer;
  expanding advanced controls can no longer push actions off-screen.

### v0.8.5 stationary-pointer tooltips

- Tooltip delays now restart whenever the pointer moves, so help appears only
  after the pointer rests over a control.
- Any movement after a tooltip appears closes it immediately and prevents it
  from reopening until the pointer leaves and returns to that control.

### v0.8.4 tooltip dismissal fix

- Removed sticky focus-triggered tooltips; normal tooltips now appear only while
  the pointer remains over the associated control.
- Tooltips close on pointer exit, clicks, control destruction, or automatically
  after seven seconds.
- Pressing F1 on a focused control still provides keyboard-accessible help, but
  the popup now dismisses automatically.
- Disabling tooltips in General Settings immediately closes any visible popup.

### v0.8.3 responsive dialogs

- Added shared content-aware sizing for Tag Manager windows and dialogs.
- Dialogs now measure their actual controls after layout, enlarge when required,
  account for Windows font/display scaling, and stay within the visible screen.
- Applied the sizing fix automatically to later popup windows so individual
  screens no longer require one-off fixed-height corrections.

### v0.8.2 general preferences

- Added General Settings to the Setup tab and Tools menu.
- Added preferences for contextual tooltips, restoring the last library,
  startup component checks, default subfolder inclusion, and gallery page size.
- Tooltip changes apply immediately; startup preferences apply on the next
  launch, and gallery size updates the current Dataset workspace.
- Kept destructive and batch-operation confirmations mandatory for safety.

### v0.8.1 contextual help

- Added a shared delayed tooltip system that works with mouse hover and keyboard
  focus throughout Tag Manager.
- Added concise contextual explanations to high-traffic dashboard workflows,
  dataset search fields, remembered-tag controls, AI actions, dependency setup,
  review filters, batch confirmation, and optional reusable-subject controls.
- Kept essential workflow guidance visible in the interface; tooltips provide
  clarification without becoming the only source of required instructions.

### v0.8.0 focused dashboard

- Moved storage, dependencies, AI settings, knowledge packs, logs, and tests to
  a dedicated Setup tab for occasional maintenance work.
- Promoted the recommended next action above the library overview and removed
  the duplicate needs-attention statistic from the overview.
- Added clearer library-health statistics for images, caption coverage,
  organized image data, and understood tag vocabulary.
- Replaced internal terms such as structured records and knowledge decisions
  with novice-friendly descriptions throughout the dashboard.
- Shortened scan activity text so it remains readable at normal window sizes.

### v0.7.3 startup setup

- Tag Manager now offers to install its small everyday image-preview dependency
  on startup when missing, after receiving user approval.
- Normal application setup is separated from the optional WD and JoyCaption AI
  stacks; the general setup button no longer installs every AI package.
- Pillow is now clearly identified as a normal application component, while AI
  packages and models remain grouped under their capability setup cards.

### v0.7.2 dependency setup

- Added a permanently visible action for the selected dependency.
- Python packages and AI model downloads can now be installed individually,
  while the capability-wide one-click setup options remain available.
- Individual model downloads explain and enforce their Hugging Face Hub
  prerequisite instead of silently installing an entire AI stack.

### v0.7.1 tag decision memory

- Added persistent per-image memory for tags an image does not need. Missing-tag
  and tag-verification galleries now confirm one manageable page at a time,
  remember both positive and negative decisions, and suppress repeated questions.
- Added an "Include images previously marked as not needing this tag" safety
  toggle, exact-search reset controls, and an image-level editor for forgetting
  mistaken not-needed decisions.
- Adding a tag through any shared editing workflow now automatically removes that
  tag from the image's not-needed memory. AI tag suggestions also respect it.

### v0.7.0 unified completion workflow
- Added optional JoyCaption plain-language image interrogation. Confirmed tags
  are supplied as grounding facts, the model can add visible context from the
  image, and the editable result remains evidence until the user accepts it.
- Added beginner-friendly AI settings with caption-style presets and hidden
  advanced controls for token limits, beams, sampling, temperature, top-k,
  top-p, repetition control, phrase repetition, and GPU selection.
- Split dependency setup into plainly labeled SDXL tag suggestions and written
  descriptions, with independent readiness status and model downloads.
- Preserved WD EVA02 general, character, and rating predictions as distinct
  review groups, with separate confidence controls for each use.
- Added retroactive gallery AI checks for existing datasets, including whole-
  page or all-result selection, cached model sessions, live progress, alias and
  duplicate removal, and batch accept/reject controls.
- Added a high-throughput JoyCaption description queue with grounded known
  facts and editable Save/Skip/Next navigation for many images in a row.
- Added first-class reusable outfits linked to characters, including outfit
  names, SDXL tags, written descriptions, style tags, export support, and
  Knowledge Encyclopedia search.
- Added a shared training-readiness assessment for missing records, confirmed
  tags, descriptions, character identity, outfits, style classification, and
  export output.
- Added a shared Smart Completion service that combines dataset readiness,
  missing-data preparation, source evidence, learned rules, and optional AI
  recommendations into one prioritized image queue.
- Replaced the vague "images needing the most help" check with **Improve
  incomplete images**, including plain-language readiness states and a clear
  next action for every result.
- Added a gallery-based completion workflow so users can select several
  incomplete images and safely prepare their existing TXT information and
  source evidence together.
- Added Smart Completion details to the image overview so the same readiness
  explanation is visible in gallery browsing and detailed inspection.
- Kept Smart Completion ranking responsive on large libraries by deferring
  embedded-metadata extraction until an image is opened or explicitly checked,
  instead of launching ExifTool for every image in the initial queue.
- Added a shared cooperative background-job manager with progress, pause,
  resume, cancellation, failure, and completion states for continued migration
  of scanning, metadata, batch, and AI tasks.
- Advanced the application and structured-data schema versions for the new
  unified workflow.

### v0.6.5 fixes
- Fixed image overview loading after dataset scans when review-task context is
  present.
- Simplified new-tag decisions by hiding shared-subject pattern details behind
  an optional advanced control.
- Rebalanced the Dataset Workspace after the window reaches its real size so
  image and information panels no longer start squeezed or truncate every tab.
- Ensured gallery results render before detailed image inspection begins, and
  removed unavailable batch controls that crowded normal browsing.
- Shortened Dataset Workspace tab and action labels while preserving their
  behavior.
- Simplified the Dashboard into one recommended action and three distinct
  starting workflows: ingest images, work on the library, and explore learned
  knowledge. Removed the duplicated Review action and compacted status/setup
  sections so important controls remain visible on smaller screens.
- Reworked Ingest preparation around explicit information actions: import from
  TXT/metadata, directly edit SDXL tags and plain-language descriptions, or ask
  AI for suggestions. Clarified record/status columns, removed duplicate
  destination controls, wrapped destination evidence, and improved responsive
  pane sizing.
- Added **Check all incoming images** to assess an Ingest folder in the
  background, report which images can be prepared from TXT, and identify where
  embedded metadata could add information.
- Separated safe batch preparation from trust decisions: TXT captions can
  create missing records automatically, metadata can be retained as
  unconfirmed evidence, and bulk confirmation of generation metadata requires
  an explicit warning and confirmation.
- Prevented metadata-only images from receiving empty records when bulk
  metadata confirmation is disabled.
- Source review now shows only information that is not already confirmed and
  offers direct editing when every discovered value has already been imported.
- Added **Check missing data** to the Dataset workspace. It assesses the current
  library in the background and reports missing Tag Manager records, SDXL tags,
  plain-language descriptions, and metadata that could fill an empty field.
- Added a shared batch-preparation service so Ingest and Dataset maintenance use
  the same safety rules. Existing TXT captions can prepare records
  automatically, metadata may be retained as unconfirmed evidence, and optional
  metadata confirmation only fills fields that are completely empty.
- Dataset batch preparation reports progress and refreshes the incremental
  dataset cache after changes so dashboard totals remain accurate.

### Performance
- Added a local SQLite dataset index keyed by dataset path. Image, TXT, and
  JSON modification signatures allow unchanged records to be reused while only
  new or modified image groups are reparsed on later scans.
- Split dataset loading into a fast inventory and a deeper background index.
  Images become browsable as soon as paths are discovered, while captions,
  sidecars, and tag counts continue loading in the background.
- Added an active-set prioritization API so selected images, visible results,
  and current queries can be indexed ahead of the remaining library.
- Dataset scans and full-library attention checks now run outside the interface
  thread, keeping the application responsive on large or network-hosted
  libraries.
- Added determinate progress reporting while captions and sidecars are read and
  while images are audited, with throttled interface updates for large scans.

### Interface
- Standardized the remaining Base concept labels as Reusable subject so the
  Review Center and knowledge tools use the same novice-friendly terminology.
- Kept routine tag decisions inside Review Center: categories can now be chosen
  from an inline list, while the separate category tree is retained only as an
  optional full-browser action.
- Added an optional, plain-language Reusable subject field to new-tag review.
  Previously, base concepts could be assigned by automatic suggestions but
  were not visible or editable during the normal decision workflow.
- Clarified completed tag decisions that do not have a base concept. A tag can
  be fully learned from its preferred name and category; reusable base concepts
  are now explicitly labeled as optional structured detail.
- Added a paged, lazily loaded image gallery beside the detailed Inspector in
  the Dataset Workspace. Tag-verification searches can now be checked visually
  as a group: mark only the images where the searched tag is incorrect, preview
  the batch, remove it from those image records, and undo the whole batch.
- Added a shared interface style across the main application and standalone
  tools, standardizing typography, spacing, notebook tabs, result rows, and
  primary actions.
- Standardized navigation and terminology: Dataset and Review Center tabs now
  match their menu/workflow names; user-facing screens prefer caption file and
  Tag Manager record over unexplained TXT/JSON/sidecar jargon.
- Tightened the Review Center instructions, emphasized the safest next action,
  and normalized sentence case and action ordering across Ingest, Dataset,
  Knowledge, Storage, and Dependencies screens.
- Replaced the Dataset Workspace's hidden task dropdown with visible choices
  grouped under Browse, Find or Fix Tags, and Review Dataset Quality. Each task
  now explains what it will search for before the user runs it.
- The last valid dataset now restores automatically on startup using the
  persistent index. User-facing actions say Load or Refresh Dataset instead of
  implying a full from-scratch scan is required every session.
- Replaced the ambiguous dashboard “sidecars” count with separate TXT caption
  and structured Tag Manager record counts, making it clear which information
  sources were actually found during a dataset scan.
- Clarified that the dataset total counts distinct tag names observed in files,
  while Learned Knowledge counts definitions Tag Manager already understands.
- Streamlined new-tag review with plain-language outcomes, contextual explanations,
  one-click acceptance for confident suggestions, related-family bulk confirmation,
  and keyboard shortcuts for accepting or setting aside questions.
- Simplified Review Center filtering by separating review status (needs a
  decision, set aside, or completed) from the optional question kind (tags,
  image information, or cleanup), replacing the mixed redundant dropdown.

### Knowledge
- Added a previewed high-confidence confirmation batch. Tag Manager can now
  interpret pending tags from trusted reusable knowledge, summarize the
  proposed categories, and learn the entire safe batch after one confirmation
  without changing image or caption files.
- Expanded conservative foundation patterns for common anatomy, skin, hair,
  eyes, clothing, accessories, poses, composition, scenes, objects, species
  traits, expressions, and effects. Existing review questions are reevaluated
  against these patterns without discarding learned user knowledge.
- Moved related-tag-family confirmation inline in Review Center, preselecting
  all members while allowing exceptions to be deselected. Partially confirmed
  groups retain their unresolved members instead of disappearing.
- Future scans now treat a one-tag match as a normal suggested tag decision
  rather than creating a misleading one-item “family.”
- Moved new-tag decisions directly into the Review Center. Category selection,
  canonical-tag replacement, exclusion, deferral, and Apply & Next now happen
  inline without opening a duplicate review window.
- Added a read-first Knowledge Encyclopedia with unified search across learned
  tags, characters, series, categories, foundation concepts, and modifiers,
  plus links to reference images and knowledge editing.
- Reduced the dashboard to three primary workflows—Ingest, Improve Dataset,
  and Review & Teach—and moved specialized utilities into their workspaces or
  a compact maintenance row.
- Simplified Review Center terminology around questions and decisions, added a
  short guided workflow, separated active questions, set-aside items, and
  completed history, and replaced internal task titles with plain-language
  questions.
- Completed review items now show the learned outcome instead of recalculating
  and presenting another active suggestion, and may be explicitly reopened.
- Reworked Ingest into an explicit four-stage workflow: scan, gather sources,
  review gaps, and organize into Working. Each selected image now has one
  clearly labeled recommended next action.
- Added a unified source-review dialog for confirming selected TXT, JSON, and
  embedded-metadata tags or descriptions before they become training data.
- Reworked new-tag review around Tag Manager's best interpretation, with a
  direct confirmation action, an explicit explanation, and bulk confirmation
  for related pending tags.
- Added a task-focused “What Needs Attention” view that explains why an image
  was selected, what information is present, and the recommended next action.
- Dataset check results now show their leading issue instead of an unexplained
  numeric score.
- Search labels and actions now adapt to Verify Tag, Find Missing Tag,
  Conflicts, Folder Audit, and priority-review modes.
- Embedded metadata for the selected image is inspected in the background and
  can be selectively imported into confirmed SDXL and plain-language data.
- Added opt-in AI interrogation directly to the Dataset Workspace.
- Reworked Dependencies around capabilities, with readable component names,
  full paths, contextual actions for the selected row, double-click setup, and
  visible progress during installation.

### Data Sources
- Expanded embedded metadata reading to include PNG/ComfyUI generation
  parameters and to separate prose accidentally stored among keyword tags.
- Tag Manager can now download and verify a private ExifTool runtime when a
  system installation is unavailable, while preserving explicitly configured
  or bundled copies.

### Knowledge
- Pending tag suggestions are recalculated from the latest foundation and user
  knowledge when selected, so old review tasks benefit without a rescan.
- Added composable body-part knowledge for bare arms, legs, shoulders, feet,
  back, midriff, hands, and thighs.

### Fixed
- Mixed TXT captions no longer mistake SDXL tags such as `painting (medium)`
  or `photo (object)` for the beginning of a plain-language description.


<!-- collectigen-history:end changelog_release:v0.10.0 -->

<a id="v0110-history"></a>
<!-- collectigen-history:start changelog_release:v0.11.0 -->
## v0.11.0 — 2026-07-18

- Added a reproducible, fresh-history public-source export with an exact file allowlist, deterministic reviewed-default staging, provenance/license inventories, private-path/secret/identity/raw-evidence scans, and clean-export test/package gates. End-user packages now exclude private release-promotion controls and ledgers while retaining upgrade-safe synchronization of reviewed shipped defaults.
- Added one canonical versioned release-notes check across the signed manifest and draft GitHub Release body, plus private/public release recovery and operating procedures. Removed obsolete root GUI/update notes from the supported source surface.
- Fixed Windows launcher argument quoting when the application folder ends in a directory separator; the pending-update helper now receives a normalized path instead of failing with illegal path characters before startup.
- Renamed Setup's final section to **Updates & Maintenance**, separated **Application Updates**, **Knowledge Packs**, and **Maintenance**, and made Knowledge Pack export/import preview the included custom record types and counts before acting.
- Added **Help → What's New in Tag Manager vVERSION** using the packaged canonical release notes, and expanded **About Tag Manager** with the installed application, Knowledge, and data-schema versions.
- Consolidated contextual guidance under **F1** and **Help → Help for current page**, removed redundant top-right Help buttons without removing any page-specific guidance, and removed the Go menu that duplicated the permanent workspace navigation.
- Added signed, hash-verified stable/beta application updates for verified portable installations. Setup checks GitHub Releases only on request, shows signed release notes, resumes interrupted downloads, quarantines damaged packages, and accepts the same offline/manual update bundle without a connection. The Windows launcher repeats signature, artifact, and per-file verification before applying after restart; application payload remains separate from user data, caches, models, libraries, journals, and Knowledge Packs.
- Added update health and exact rollback across application versions. Before replacement, the launcher snapshots the current application plus migration-sensitive profile data. A failed apply, data migration, or Qt window construction leaves the update unconfirmed so the next start restores the prior verified application and matching data snapshot; Setup can also request a deliberate rollback with an explicit post-update-data warning. Directly opening a profile with an older application is refused.
- Replaced `migrate_v040.py` and `migrate_v050.py` with one automatic sequential startup migration ledger. Supported v0.4/v0.5 root knowledge/settings and `saved_rules.json` inputs now migrate in order with sanitized fixtures, meaningful local-field preservation, exact transaction backups, atomic/read-back checks, interrupted-run recovery, failure rollback, idempotent checkpoints, and documented retirement boundaries for every retained compatibility reader.
- Hardened the PKG-01 portable Windows runtime: checked-in source pins now cover Python, the pip bootstrap, and ExifTool with SHA-256 verification; builds occur in an isolated staging tree and replace an existing runtime only after package/import/manifest validation, with rollback on failure. Startup validates resolved PySide6/Pillow versions and critical runtime hashes, and can offer a verified full-runtime repair even on a clean machine without system Python.
- Added clean portable-package staging, system-`PATH` runtime verification, internal artifact manifests, and ZIP SHA-256 output while excluding user data, caches, models, and development state. The core package now uses the official PySide6 Essentials distribution, reducing the verified runtime from 719 MiB to 287 MiB without changing the Qt Core/GUI/Widgets API used by Tag Manager. ExifTool Setup downloads are checksum-verified and preserve the installed component on failure; optional AI model service calls default to no download and remain explicit, confirmed Setup actions.
- Extended the unified Setup component workflow with installed versions/model identities, locations, purposes, readiness, and disk-use reporting plus discoverable lifecycle management for optional WD and JoyCaption assets. Removal previews the exact model folders, capability-exclusive packages, retained shared/core components, estimated space, and automation effect; model-only and complete-capability choices preserve existing Image Knowledge, reject unowned paths or protected packages, disable unavailable automatic analysis, and restore quarantined models and settings when package removal fails. If library work or another long task blocks Setup, an explicit dialog now says that installation did not start and tells the user to wait or cancel safely before retrying.


<!-- collectigen-history:end changelog_release:v0.11.0 -->

<a id="v0111-history"></a>
<!-- collectigen-history:start changelog_release:v0.11.1 -->
## v0.11.1 — 2026-07-18

- Polished Dashboard, Ingest, Dataset, and the universal image-data editor around the first managed scan. Dashboard recommendations now follow active, cached, paused, failed, and partial-ready library states without blocking safe cached browsing; harmless background-work collisions now use a brief status message instead of an acknowledgment dialog; Ingest distinguishes automatic first import from explicit TXT/Metadata refresh, keeps redundant **Recheck Data** under clearly grouped advanced actions, and uses concise **Recheck Ingest Folder** and **Move to Library** primary actions; single-image editing stays with double-click or **Edit image data**, while the distinct **Review Selection** queue appears only when several images are selected; once no information remains to review, Ingest points to the existing selection-scoped **Move to Library** completion path instead of presenting a redundant **Mark reviewed** endpoint; internal `.tagmanager-backups` recovery images and sidecars are excluded from recursive inventories so saving Metadata cannot appear to duplicate an incoming image; mixed TXT captions retain short capitalized follow-on sentences as Plain Language instead of misclassifying their comma fragments as SDXL Tags; disabled buttons remain legible without appearing active in dark themes; Ingest and Dataset selected-image summaries apply current System Knowledge tag priority and compact one-line description spacing; completed accepted/rejected AI evidence no longer returns as a new Ingest or editor recommendation merely because a later authoritative edit uses different wording; Dataset opens with a quiet, correctly initialized no-library state; image context menus no longer duplicate selection controls, double-click opens the universal editor, and **View Image** sits beside **Open in External Viewer** for deliberate viewing; and the editor opens on **Review Findings** before **Tag Manager**, **Ignored**, and **Metadata**, shows current ordered tags and descriptions beside reviewable findings for comparison, and makes the Tag Manager list the same complete confirmed tag set even when tags are stored in scene, global, character, uncategorized, style, or custom groups. Tag edits preserve those organized locations, remove deleted values from their owning groups, and add new values without flattening or duplication. The editor removes checked tags/descriptions from the per-image ignore list through their own tab and presents file properties plus parsed generator settings before exact raw Metadata. It retains visible retry guidance while pending edits stay open after write failures and exposes multi-sentence Plain Language evidence as independent choices governed only by exact prose redundancy rather than SDXL Tag automation. **Ignore checked…** offers per-image or exact normalized global description suppression with reversible management while preserving raw evidence, while **Remove and ignore** stages checked confirmed tags for removal and adds them to the per-image ignore list in the same saved edit. The default description prompt discourages missing artist/signature/prompt/provenance boilerplate. **Add checked** removes accepted sentences immediately, confirmed sentences use one compact line each, and the global **Save Changes** action visibly identifies staged work. Shared checkable item lists support visible-range Shift-click consistently, and shared zoomed-image previews support click-drag panning.
- Extended the 1080p regression matrix with Dashboard library-job assertions, automatic-import and no-library empty states, sentence-level Plain Language decisions, shared range checking and image panning, sticky Ingest inspector actions, and a universal-editor read-only failure view. The checkpoint candidate passes 220 automated tests, 100% native migration parity (47 native, 0 partial/fallback/planned), and 51 full 1080p views with no reported layout issue.
- The configured Ingest folder now refreshes once automatically after startup library work completes, or immediately when no working library is configured, so saved image-data changes do not appear stale until **Recheck Ingest Folder** is clicked.
- Selective Plain Language review now merges sentences by their original evidence sequence instead of the order in which they were accepted; existing manual descriptions retain their position while earlier or later source sentences return to the correct relative place.
- Compact image cards no longer repeat routine **Sensitive**, **Uncertain**, or **High confidence** captions beneath every thumbnail. Red **Problem** and orange **Needs review** remain visible, while all confidence and sensitivity context stays available through borders, filters, tooltips, accessible names, and content-blur behavior.
- Review Findings now separates **Already on this image** from **Findings to review** with two clear panels. The findings table uses compact **Type** and **Source** columns (for example, **Description** and **JoyCaption**) while retaining exact kinds and model identifiers in tooltips, leaving substantially more width for the information being reviewed.
- Documented the pre-public `REL-03` licensing, identity, and stewardship gate. The intended application-code direction is AGPL-3.0-or-later, while Frameweave and “Built with AI, for people creating with AI.” remain provisional pending dependency/license, public-identity, repository-name, and rename-compatibility review; no application identity, Git remote, or license has changed.


<!-- collectigen-history:end changelog_release:v0.11.1 -->

<a id="v0120-history"></a>
<!-- collectigen-history:start changelog_release:v0.12.0 -->
## v0.12.0 — 2026-07-19

- Simplified startup vocabulary decisions so Decision and Category cells are directly editable, **Set All Visible** handles the common bulk path, and row selection is needed only for optional bulk category changes.
- Corrected the explainable category guess for the `light`/`lighting` family—including `backlighting`, `side lighting`, and `sidelighting`—and for generic or qualified `bangs` names; these now receive high-confidence Lighting or Appearance → Hair suggestions. Startup saving now commits an active inline editor before closing, rejects an empty durable outcome, uses the supported Qt dialog-result constant so saving actually continues after the modal closes, reload-verifies the complete decision set, and never reports silent success.
- Expanded Knowledge categories into the configured parent/child tree with direct and descendant tag counts, ancestor-preserving search, optional validated category colors for future tag accents, and automatic review recording when ordering controls are deliberately changed. Tag Relationships now expose priority-ordered reviewed wildcard modifiers such as `{color} bangs` and `{color} {material} shirt`. A reproducible report-first audit enriched 31 exact shipped records with categories, concepts, properties, and obvious generic relations while leaving 423 lexical-family guesses unapplied.

- Polished Review Center, Rules & Automation, and Knowledge as the second bounded `UX-01` slice. Review Center now shows saved-queue freshness and scan authority, embeds related images beside exact tag decisions with the universal editor one double-click away, supports Ctrl/Shift multi-selection for compatible exact-tag questions, and previews one shared answer while recording separate outcomes without creating semantic patterns. Automation's guided Yes/No review now states the exact add/remove consequence, conflict warning, recoverable-batch effect, and unchanged-image result. Knowledge opens with a readable SDXL Tag list, provides bounded alias-aware **Character Source** search, adds category search/counts with caption ordering disclosed on demand, turns Knowledge Health into an explained finding-to-action workflow with honest freshness and disabled unavailable fixes, and makes Rules & Automation the sole operational rule editor while retaining read-only relationship/conflict inspection.
- Reconciled the pre-checkpoint Ingest/Dataset findings without adding parallel editors or file engines. Editable gallery cards now open the universal editor by double-click or Enter and retain a keyboard context menu, allowing the redundant inspector buttons to be removed. One shared Image Knowledge state supplies Ingest and Dataset cards, filters, inspector guidance, and move readiness; completed scans clear their progress honestly. **Move to Library** now finishes below the gallery with a background preview of ready/pending scope, exact destinations, missing routing criteria, deliberate fallback use, optional verified TXT/Metadata synchronization, ready-only/review-pending/move-all/cancel outcomes, stale revalidation, cancellation, journaled moves, and preserved pending selection. Dataset separates goal-oriented Image Knowledge filters from TXT Projection maintenance and provides selected- or one-image **Sync confirmed data…** through the existing backup/read-back/recovery service. Quick Import suppresses tag candidates rejected by active unattended rules, wildcard placeholders preserve underscore/space/hyphen identifiers, optional visual-style knowledge no longer causes a universal completeness deduction, dark themes retain readable search-placeholder contrast, and startup vocabulary intake now verifies durable decisions, supports mixed **Remember Tag**, **Always Ignore Tag**, and **Decide Later** outcomes with an editable best-guess category, repairs an interrupted missing meaning question, and routes global ignores through Rules & Automation.
- The combined candidate passes 242 automated tests, 100% native migration parity (47 native, 0 partial/fallback/planned), and an expanded 57-view full 1080p matrix with zero reported layout issues, including move, startup-vocabulary, and tag-relationship previews in light and dark/color-blind modes and confirmed-data synchronization.
- Hardened the `IMGK-04` boundary between SDXL Tags and Plain Language Descriptions. Canonical exports now carry a recorded typed projection identity; matching app-owned TXT bypasses heuristics, while changed/external TXT retains exact Unicode text and classifies tags, prose, and ambiguity separately. Metadata tag/description fields and AI/candidate kinds are validated without losing raw evidence; ambiguous or suspicious historical values are reported in the universal editor without automatic reclassification; tag automation, ignores, ordering, search/indexing, reconciliation, and export consume only their declared type. Added a mixed-format corpus spanning booru phrase tags, short/long and multilingual prose, internal commas, multiple sentences, trailing tags, malformed line splits, model chatter, and provenance text. Capitalized comma-bearing opening clauses now remain attached to their complete Plain Language sentence, so Ingest does not propose a detached clause that is already confirmed; normalized-equivalent TXT and Metadata descriptions appear as one review choice with combined source provenance rather than duplicate rows.
- Expanded the final `QA-02` v1.0 gate with a structured, application-wide exploratory bug pass covering complete cross-page journeys, adversarial action order and repeated input, cancellation/concurrency/shutdown boundaries, malformed or unavailable data, partial failures, and recovery. The gate now requires a dated test charter and finding log, retesting of release-blocking fixes, and explicit disposition of residual limitations in addition to automated, visual, migration, offline, packaging, and scale regression checks.


<!-- collectigen-history:end changelog_release:v0.12.0 -->

<a id="v0130-history"></a>
<!-- collectigen-history:start changelog_release:v0.13.0 -->
## v0.13.0 — 2026-07-19

- Polished Setup, the shared shell, progress, and dialogs as the third bounded `UX-01` slice. Ordinary preferences—including common AI suggestion and automatic-run checkboxes—save immediately. All persistent folder preferences, including AI model storage, live together under **Libraries & folders**; paths save when editing or folder selection finishes, changing the model root does not move existing files, folder-routing choices apply immediately to future moves, and validated folder names save when editing finishes without reorganizing existing images. Components distinguishes not-set-up, partially-ready, and ready capabilities, presents one primary next setup action, and labels secondary existing-asset management as **Manage Installed…**. AI Analysis now groups on-demand analysis, automatic post-scan analysis, and automatic application, explains the current outcome with a compact example, and provides review-first, automatic-analysis, and maximum-safe-automation starting points. Maximum safe automation uses every already-downloaded tagger with a strict-majority threshold, never installs silently, confirms only non-conflicting tag consensus, and leaves disagreements, conflicts, and all generated descriptions for review. Recheck Data now honors its SDXL Tag suggestion switch, and automatic library analysis now honors safe consensus application instead of always producing review-only tags. Coordinated model/tuning changes show **Save Model Settings** only while pending. Direct action links follow the same concise Title Case convention as buttons. Missing-model and unbenchmarked statuses now open their exact existing setup or benchmark workflow; models cannot be selected until their required local files are downloaded, and benchmarking a missing model asks whether to install it instead of showing a dead-end acknowledgment. Setup benchmark/update work appears in the global activity strip with honest progress.
- Added explicit configurable category containers before high-cardinality Character Source, Character, Outfit, and Species values. Clean profiles receive reviewed defaults, existing saved routes remain unchanged until deliberately changed, invalid Windows folder names are rejected, and compatible internal identities remain stable. Combo/spin controls in scrollable forms now pass wheel gestures to their containing page instead of accidentally changing a value; keyboard, dropdown, and arrow-button editing remain available.
- Kept Dataset navigation, content-rating changes, card selection, and double-click editor handoff responsive on large or network-backed libraries. Ordinary Dataset opening no longer loads the complete search index, shared gallery rendering never opens sidecars on the window thread, and image status, content ratings, records, and editor previews load in bounded background work. The exact rating controls now say **Apply Blur** and keep every image in gallery paging while selected ratings—or ratings above the no-blur limit—receive the real Qt card blur effect; protected unknown previews stay blurred during their determinate check. Confirmed rating tags drive the same policy even without a separate vocabulary record. After an image-data edit, Dataset reassesses only that image and preserves its colored inner Image Knowledge border beneath the blue active-image outline. Ingest and Problems share the same honest checking and failure-safe states.
- Corrected the universal editor's verified Metadata save path so preserved IPTC/EXIF/other keyword fields no longer make a successful XMP Subject write appear to fail and roll back. Quoted sentence-like Metadata with an embedded comma now remains one ambiguous raw observation instead of becoming two false SDXL Tags, and stale Metadata-only cache fragments are suppressed against the current source read. Review Findings provides direct reversible **Discard Checked**, while **Clear Confirmed Data…** stages removal of all confirmed tags, descriptions, and character assignment until **Save Changes** without discarding raw evidence. Tag Manager now accepts one exact per-image SDXL Tag directly without modifying System Knowledge, and a single recognized character tag in confirmed data or reviewable Metadata gets an explicit **Use Character** or **Add Tag and Use Character** handoff instead of being silently promoted or ignored.
- Reusable Automation values now appear once per logical name even when a private legacy list overlaps a newer shipped default. The effective values remain merged and user data remains untouched; editing the row creates one deliberate user override, and adding a second list with the same name is rejected with a direct route to **Edit**.
- Startup vocabulary intake now discovers every current typed tag from confirmed Image Knowledge, adjacent TXT, embedded Metadata, and valid AI findings with source attribution instead of seeing only confirmed indexed tags. Unknown non-prose TXT values remain typed tags even before System Knowledge recognizes their names. A new per-row **Use Existing Tag** decision records an observed name such as `kemonomimi` as a verified alias of a chosen canonical tag such as `animal ears`; clicking its canonical-target cell selects that decision automatically, while clicking Category directly selects **Remember Tag**. That alias then shares canonical automation, search, ordering, sensitivity, and character/source recognition. Obvious Metadata-only sentences and broken quotation fragments are retained as ambiguous raw evidence rather than flooding the tag-name list; current refresh reclassifies earlier cached candidates without altering confirmed Image Knowledge, and older typed-source caches are filtered in memory instead of forcing another large-library rebuild. Enabling automatic TXT/Metadata import immediately runs the existing background source refresh for the open library and applies every eligible deterministic merge/global-ignore rule, leaving conflicts and true type ambiguity for review.
- Completed a bounded whole-app `UX-01` consistency audit. Remaining direct actions use concise Title Case, the Knowledge tab correctly renders **Safety & Sources**, the universal editor shows friendly category paths and deduplicated generation-stage headings, Problems separates folder and file recovery paths, and an empty Ingest page no longer presents a disabled completion action. The Qt visual runner now uses disposable process-specific settings and cache roots and verifies that real user data remains unchanged on both successful and failed runs.
- The slice-3 candidate passes 278 automated tests, 100% native migration parity, the seven-page 1080p smoke pass, and an expanded 59-view full 1080p matrix with zero reported layout issues. A focused synthetic 10,000-image Dataset run restored the changed typed-source cache in about 0.30 seconds and completed representative tag/conflict queries in about 0.12 seconds on the development machine; the final release-scale gate remains `QA-02`.


<!-- collectigen-history:end changelog_release:v0.13.0 -->

<a id="v0131-history"></a>
<!-- collectigen-history:start changelog_release:v0.13.1 -->
## v0.13.1 — 2026-07-19

- Fixed interrupted first managed scans so each completed image or bounded batch publishes an exact local Dataset row and managed-job checkpoint immediately. Restart validates image, sidecar, rule, and job signatures, opens the retained SQLite view before validation, begins visible progress at the retained count, and processes only missing or stale work. Successful inventory also retires deleted/moved rows and checkpoints without weakening shared-drive stale guards or making the cache authoritative.
- Consolidated the former standalone thread runner and app-wide activity gate into one resource-aware job coordinator. CPU, I/O, and GPU work now shares explicit concurrency limits, matching-request deduplication, cooperative cancellation state, progress, and completion/failure snapshots; visible operations remain conservatively exclusive until profiling justifies safe overlap, and GPU analysis/benchmark paths are classified explicitly.
- Added serialized persistent ExifTool reads for bounded Metadata batches with UTF-8 transport, a bounded timeout, process restart, and automatic one-shot recovery. Writes remain separate backup/read-back transactions. A real 32-image profile reduced a bounded read from about 227 ms to 59 ms after startup; single-image process launches took about 5.6 seconds for the same set.
- The disposable 10,000-image gate created all authorities with no failures, retained 5,000 exact checkpoints across interruption, validated them in 0.324 seconds, resumed progress at 5,000, and reused all 10,000 unchanged records in 0.065 seconds with no Metadata reads or persistent writes. The shared gallery continued to materialize at most 96 cards; filtering 10,000 paths took about 0.02 ms, page rendering about 73 ms, and selection about 1.5 ms, so a virtualized item model was not justified. The checkpoint passes 287 automated tests, all 47 native migration checks, the seven-page 1080p smoke pass, and the 59-view full 1080p matrix with no reported layout issue.


<!-- collectigen-history:end changelog_release:v0.13.1 -->

<a id="v0140-history"></a>
<!-- collectigen-history:start changelog_release:v0.14.0 -->
## v0.14.0 — 2026-07-20

- Adopted **CollectiGen** as the approved working public product name with the tagline **“Collect. Identify. Organize. Generate.”** Application titles, Help/About text, setup and recovery messages, new portable-package names, offline-update bundle names, diagnostics, Knowledge Pack exports, and current public documentation use the new identity. `Start_CollectiGen.bat` is the primary launcher; `Start_Tag_Manager.bat`, `TAG_MANAGER_*` environment variables, `tag-manager-*` manifest/format identifiers, signing trust, Image Knowledge, schema identities, and the functional **Tag Manager** editor label remain compatible so existing shortcuts, updates, libraries, and user data are not invalidated. Exact-name automated searches found no CollectiGen product, repository, package, domain-string, handle-string, or trademark match; official legal trademark review and domain/handle registration or ownership remain required before publication.
- Continued the `REL-03` public-stewardship gate without applying a project license or authorizing publication. Added a machine-readable audited component contract, exact portable-runtime binary and license-file inventory generation, Qt LGPL/GPL license evidence and source route, offline/network privacy and pre-public support/security/funding/contribution guidance, and public issue templates. Optional model downloads now use exact reviewed upstream revisions, record that revision locally and in evidence fingerprints, and disclose Apache, Llama 3.1 Community, or NVIDIA proprietary terms before a confirmed network install. The Frameweave identity candidate was rejected after exact-name conflicts were found in imaging software and another software studio. Project/documentation/knowledge license approval, final contribution terms, JoyCaption legal treatment, a build-specific Qt SBOM/attribution appendix, Microsoft runtime redistribution review, exact tested optional-AI dependency locks, and final legal/domain/handle clearance remain explicit release blockers.


<!-- collectigen-history:end changelog_release:v0.14.0 -->

<a id="v0150-history"></a>
<!-- collectigen-history:start changelog_release:v0.15.0 -->
## v0.15.0 — 2026-07-20

- Aligned Ingest's **Additional information** list with the universal editor: image-level rejected Plain Language Descriptions no longer return as importable findings, and cached Metadata-only tag findings disappear when the current Metadata read no longer contains them. Exact source evidence and provenance remain preserved.
- Clarified the SDXL Tag setup confirmation: analysis runs locally after setup and images are not uploaded for analysis, while setup may connect to the internet to download the explicitly listed missing runtime components or models. The former vague **Everything runs on this computer** statement has been removed.
- Fixed Knowledge Encyclopedia SDXL Tag edits so valid changes to an existing tag save automatically after a brief typing pause or when a completed field loses focus, with clear saved/error status and exact category-label resolution. New SDXL Tag records still require an explicit **Create SDXL Tag** action so partial typing cannot create accidental knowledge.
- Started `TAGUI-01` with a reusable native Qt SDXL Tag chip editor and persistent, clearly labelled **Add Known SDXL Tags** palette in the universal image-data editor. The Tag Manager tab is now a focused tag workspace, while Plain Language Descriptions and Character information have dedicated sibling tabs and Review Findings routes accepted content to the matching workspace. Confirmed tags wrap as category-accented chips with textual category context, accessible removal, staged **Remove and Ignore**, and undo before save; the palette uses searchable **Main category** and **Child category** selectors over System Knowledge categories, aliases, ordering, bounded incremental results, disabled already-present tags, and machine-local Favorites/Recent views without changing Image Knowledge authority or importing an external vocabulary. Less-common exact/CSV tag entry now expands only from the compact **Create New Tag** action beside **Undo Tag Change**, preserving per-image-only semantics without consuming the palette workspace.
- Completed the implementation-owned `REL-03` release evidence gates. The core Windows runtime now installs exact hash-locked Pillow, PySide6 Essentials, and shiboken6 wheels, and the reviewed component contract binds the complete runtime lock by SHA-256. Clean packages verify every exact wheel-`RECORD`-owned Qt binary and carry a conservative Qt 6.11.1 appendix with all upstream attribution records and unique source license texts. Optional WD CPU, WD NVIDIA CUDA, and JoyCaption NVIDIA CUDA setup uses complete exact wheel closures and hashes, retains a profile-bound installed component/license inventory, and passed offline installation plus representative pinned-model inference. JoyCaption now uses the official PyTorch CUDA 12.8 wheel, routes its reviewed generation controls to model generation, and cannot report ready or begin setup without its required NVIDIA hardware; WD CPU no longer tries to preload absent CUDA libraries. The public-source allowlist now includes all three runtime modules required by the exported core package. Public portable packages remove the Visual C++ DLL copies conveyed by the upstream Python/PySide6 binaries, fail closed until Microsoft's official system-wide x64 prerequisite is current, and allow offline recovery only through an explicit user-supplied Microsoft-signed installer. Public release remains blocked only by external CollectiGen identity clearance and JoyCaption/Llama legal confirmation.
- Added `TRN-03` for a bounded comparison of Kohya_ss and OneTrainer as possible local Stable Diffusion training adapters. The investigation will use the available development copies only when deliberately started, compare their supported workflows, configuration translation, process control, progress, cancellation, recovery, outputs, dependencies, licenses, privacy/offline behavior, and integration risks, and produce a trainer-neutral adapter recommendation before any execution feature is roadmapped or implemented. Adding the task does not authorize running either trainer, installing dependencies, downloading models, inspecting user datasets, or starting training.
- Applied the user-approved public license boundaries: original CollectiGen application code is AGPL-3.0-or-later, while original documentation and copyrightable compiled-knowledge selection/organization/additions are CC-BY-SA-4.0. Added canonical license texts, an exact scope map that excludes user-owned and third-party material, same-license inbound contribution terms with no private relicensing grant, public-source/package inclusion, and About-page disclosure. Optional JoyCaption remains a separately licensed, unbundled download; its source is Apache-2.0, its supported model uses Llama 3.1 terms, and CollectiGen now provides conservative **Built with Llama** attribution without calling the weights OSI open source. Public support uses GitHub Issues and private vulnerability reporting, maintains only the latest stable release on a best-effort basis, and promises no response time or service level. A disposable working-tree public export and privacy scan passed. At that checkpoint, `REL-03` remained open for the recorded identity, JoyCaption legal, Qt attribution, Microsoft runtime, optional dependency-lock, and final clean-package gates.
- Reconciled planned stewardship, storage, source, and generation boundaries without selecting a paid edition or changing application behavior. The public-release gate now keeps a useful local/private/offline-first community edition and honest open-source versus open-core labeling while leaving exact funding choices for explicit approval; `LIB-01` defines named local, shared, cloud-synchronized, and removable libraries plus verified recoverable movement; `SRC-01` now covers safety-aware Civitai image discovery and explicit download to Ingest as unconfirmed attributed evidence; and `GEN-06` retains optional SwarmUI/ComfyUI, Forge/A1111, and SD.Next connections behind one generator-neutral workflow. `KM-04` now defines non-destructive modular Knowledge Pack layers with exact-identity deduplication, separate General/Sensitive/Questionable/Explicit official tiers, a minimal always-present Safety Core, General-only default enablement, arbitrary deliberate tier toggles, derived per-tag sensitivity checks, conservative unclassified handling, and unrestricted user-authored local packs.


<!-- collectigen-history:end changelog_release:v0.15.0 -->

<a id="v0151-history"></a>
<!-- collectigen-history:start changelog_release:v0.15.1 -->
## v0.15.1 — 2026-07-20

- Completed the remaining `TAGUI-01` interaction candidate: Review Findings now reuses compact read-only category chips instead of a comma-heavy confirmed-tag summary; tag and palette actions expose explicit screen-reader state; Favorites and Remove/Remove-and-Ignore menus open from the keyboard; and focus advances predictably after adding or removing a tag. Undo now restores a removed tag to its exact original ordered position, so a remove-then-undo cycle no longer leaves a false unsaved change.


<!-- collectigen-history:end changelog_release:v0.15.1 -->

<a id="v0152-history"></a>
<!-- collectigen-history:start changelog_release:v0.15.2 -->
## v0.15.2 — 2026-07-20

- Started `DIST-01` with the approved portable-only v1.0 distribution boundary.
  CollectiGen keeps its signed automatic-update and exact-rollback transaction but
  does not add an installer or a paid recurring Microsoft Authenticode service.
  Added explicit unsigned Windows-warning, privilege, data-retention, SHA-256,
  detached release-signature, internal inventory, and clean-machine test contracts,
  plus a standalone public-source release-download verifier.


<!-- collectigen-history:end changelog_release:v0.15.2 -->

<a id="v0153-history"></a>
<!-- collectigen-history:start changelog_release:v0.15.3 -->
## v0.15.3 — 2026-07-20

- Fixed bundled ExifTool startup when the portable application is extracted to
  a Windows path containing non-ASCII characters. CollectiGen now invokes the
  same verified files through a process-local ASCII junction without moving the
  application or user data. Update permission-denial coverage also proves that
  a blocked replacement preserves the current application and user settings and
  can be retried after folder permissions are restored.


<!-- collectigen-history:end changelog_release:v0.15.3 -->

<a id="v0160-history"></a>
<!-- collectigen-history:start changelog_release:v0.16.0 -->
## v0.16.0 — 2026-07-21

- Started `CATUX-01` by replacing the split Category Details and Caption
  Sequence implementations with one staged **Category Workspace**. Semantic
  structure and caption position remain distinct synchronized views with shared
  search, selection, undo/redo, impact, atomic backup/read-back recovery, and one
  **Save Changes** boundary across categories, tags, and reusable patterns.
  Direct membership reuses draggable category-accented SDXL Tag chips; relative
  order remains a neighbor drag/drop interaction; secondary commands live in
  compact **Move**/**Actions** and right-click menus. New children inherit
  caption order and dynamically derive a bounded lighter-by-depth parent color
  by default, while explicit policies and overrides round-trip through Knowledge
  Packs. A persistent context-filtered shared gallery now shows canonical/alias
  tag matches or category/descendant examples from the active index without
  confirming Image Knowledge. Stable Learning Library topic IDs prepare later
  `LRN-01` links without adding duplicate Help panels. User review accepted the
  persistent-gallery correction tracked by `BUG-024`; the separate
  character/source resolver concern remains under `BUG-022`, `KM-03`, and
  `KM-04`.
  The pre-commit relational-data audit also makes every bounded search disclose
  exact shown/matching counts, gates structural commands against the complete
  category/tag selection, reuses a searchable stable-ID move destination with
  top-level support, and turns structural-health strings into typed findings
  that reveal affected records. A synthetic 30-level Unicode hierarchy now
  verifies readable depth, paths, selection, and inherited color independently
  from the existing 10,050-tag breadth gate.
  The reusable lessons are now consolidated in one canonical UI and data design
  contract required by repository instructions and task handoffs, with explicit
  rules for relationship authority, shared components, selection, scale,
  mouse/accessibility parity, saving, recovery, and visual evidence.

- Completed the remaining `SYSK-02` accessibility and rendering gate after user review.
  Caption Sequence now has an explicit keyboard focus path, named and described
  controls and rows, Alt+I inheritance reset, and assistive-technology alerts for
  selection, move, inheritance, undo, redo, and reset results. Inherited,
  category-order, and tag-override states remain visible as text rather than
  relying on color. The full visual matrix now includes deterministic nested,
  long-name, unbroken-name, and multilingual category/tag coverage.

- Expanded `SYSK-02` impact analysis to count the exact indexed images whose
  canonical or aliased confirmed SDXL Tags consume a staged order change. The
  saved result reuses that stable path set for separate caption and Metadata
  previews, suppresses projection actions when no indexed image is affected or
  no index is available, and refuses to treat unsupported profile flags as a
  tag-order-dependent folder route; current explicit organization levels remain
  clearly unaffected.

- Partially addressed `BUG-033` in the Knowledge SDXL Tag editor: **Shared
  subject** is now a clearly editable contains-search selector with a bounded
  12-row popup and completion list. Unsupported text restores the last valid
  stable-ID choice instead of remaining as a misleading unsaved value.

- Continued `SYSK-02` with contiguous and filtered multi-selection. Categories
  or SDXL Tags from one sibling scope now move as a stable ordered block through
  buttons, drag/drop, or Alt-key commands, retain selection after the view
  refreshes, and undo in one step. Mixed or cross-scope selections cannot move,
  and the accessible result states the affected count, old and new positions,
  and category or output-group scope.

- Started `SYSK-02` with a staged visual Caption Sequence workspace as the default
  view inside Knowledge's Categories tab; ordering no longer opens a separate window.
  Category and SDXL Tag moves now use relative neighbors, on-demand searchable
  lanes, mouse and keyboard controls, inheritance restoration, live preview,
  undo/redo/reset, and an explicit **Save Order** impact step. Saving updates only
  System Knowledge through a backup-first verified two-file transaction; caption
  and Metadata reconciliation remain separate previewed follow-up workflows, and
  ordinary explicit folder organization is identified as unaffected. Output-group
  lanes, category names, and parent context are labelled as distinct levels instead
  of repeating the same category path. **Change Order…** navigates to that embedded
  view directly. At that checkpoint the former editor remained available as
  **Category Details**; the `CATUX-01` candidate above now consolidates both.

- Completed the owner-reviewed `REL-03` licensing and identity gate without making
  outside legal review a publication prerequisite. The recorded CollectiGen name
  screen and JoyCaption/Llama attribution treatment remain explicit risk evidence,
  not legal opinions. Completed `DIST-01` with the portable-only release-host matrix;
  separate clean-profile, public-origin Mark-of-the-Web, and Smart App Control tests
  remain recommended optional hardening rather than v1.0 blockers.


<!-- collectigen-history:end changelog_release:v0.16.0 -->

<a id="v0161-history"></a>
<!-- collectigen-history:start changelog_release:v0.16.1 -->
## v0.16.1 — 2026-07-21

- Continued the `CATUX-01` accessibility gate by giving the Category Workspace
  explicit search/view/action descriptions, complete accessible text for tag
  rows, and alert events for staged edits, moves, merges, restoration,
  undo/redo/reset, and save outcomes. A new deterministic high-contrast visual
  state exposed and fixed shared transparent/disabled button labels that could
  disappear against a black system palette. The focused accessibility set and
  69-view full 1080p matrix pass, and direct Windows Narrator review accepted
  the control, row, focus, and staged-action announcements, completing
  `CATUX-01`.


<!-- collectigen-history:end changelog_release:v0.16.1 -->

<a id="v0170-history"></a>
<!-- collectigen-history:start changelog_release:v0.17.0 -->
## v0.17.0 — 2026-07-21

- Completed `REV-03` with one reusable **Guided Tag Review** workflow in Review
  Center. It builds cancellable whole-library or current-image queues for missing
  Character Identity, Species, Subject Count / Type, Clothing / Outfit, Action /
  Pose, Scene / Location, and optional Visual Style knowledge; shows one shared
  content-safe image card beside a bounded topic-scoped System Knowledge search;
  and advances after an explicit add, topic absence, exact proposal rejection,
  defer, or universal-editor handoff. Topic absence and candidate rejection stay
  distinct per-image assertions. Character decisions show Character Source,
  support multiple assignments and explicit original/generated, generic unnamed,
  or unidentified roles without pixel inference. Reusable outfits distinguish
  character-associated from generic records without restricting who may wear
  them, while each image decision records an explicit wearer. Writes are
  stale-guarded, journaled, read-back verified,
  recoverable, and immediately undoable while the saved after-state remains
  current.


<!-- collectigen-history:end changelog_release:v0.17.0 -->

<a id="v0180-history"></a>
<!-- collectigen-history:start changelog_release:v0.18.0 -->
## v0.18.0 — 2026-07-21

- Started `ONB-01` with a resumable five-step guided setup for genuinely new
  profiles and a safe re-entry path from Setup. The flow configures the existing
  locations and preferences, validates separate reachable writable folders,
  inventories installed and optional local components without downloading
  anything, explains adjustable conservative/balanced/hands-on consequences,
  verifies every saved checkpoint by reading it back, and distinguishes upgrades
  from first run before default-profile synchronization. Startup does not scan a
  library until the new-user checklist is completed; pausing or skipping leaves
  ordinary offline use available and keeps existing user data unchanged.
- Reused saved per-image rating evidence as soon as the remembered local Dataset
  view opens. Cached ratings stay presentation-only and fail-safe while exact
  image/TXT/Image Knowledge signatures validate, fresh indexed evidence avoids
  reopening sidecars or rereading Metadata, and only changed images are
  invalidated. **No dependable rating yet** is now a separate persisted preview
  protection rather than a fifth rating, and changing blur preferences repaints
  retained classifications instead of launching another rating scan.
- Successful library checks no longer open the new-SDXL-Tag-name editor
  automatically. CollectiGen caches the discovered candidates, shows their
  exact count as a non-modal status notification and persistent Dashboard card,
  and opens the existing durable decision workflow only when **Review Tag
  Names** is chosen. Cancelling keeps the Dashboard action available and does
  not start another library, Metadata, rating, or AI scan.


<!-- collectigen-history:end changelog_release:v0.18.0 -->

<a id="v0190-history"></a>
<!-- collectigen-history:start changelog_release:v0.19.0 -->
## v0.19.0 — 2026-07-21

- Completed `ONB-01` by making the shared
  Components workflow directly available during guided setup and adding
  offline, hash-verified model-pack import/export plus local ExifTool selection.
  Model packs record the exact reviewed model identity, revision, source,
  license, completion state, file sizes, and SHA-256 inventory. Imports check
  safe paths and available space, make no network request, and replace an
  installed model only after every file verifies.
- Online downloads and offline imports now use the same staged model-install
  transaction. Failed work preserves the previous model, while restart recovery
  restores an interrupted replacement and removes app-owned partial staging.
  Guided setup also explains shared versus machine-local state, read-only and
  portable locations, low model-storage space, offline capability boundaries,
  and keyboard/screen-reader consequences without starting a scan or download.


<!-- collectigen-history:end changelog_release:v0.19.0 -->

<a id="v0191-history"></a>
<!-- collectigen-history:start changelog_release:v0.19.1 -->
## v0.19.1 — 2026-07-21

- Continued the ongoing `UX-01` contract with a post-onboarding Dashboard
  audit. Dashboard now distinguishes a configured-but-closed library,
  saved-view validation, current data, a safely paused check, unavailable
  access, and partial Image Knowledge failures inside the recommendation
  without repeating the configured directory outside Setup or starting
  background work during presentation. Library metrics stay hidden until a
  current or saved summary exists, and **Open Working Library** reuses the
  configured location without another folder choice. The redundant workflow
  cards are removed because the permanent sidebar already owns those routes;
  independent cached tag-name review appears only when relevant under **Needs
  attention**. Dynamic status, recommendations, metrics, and notifications
  carry accessible descriptions and bounded alert events.


<!-- collectigen-history:end changelog_release:v0.19.1 -->

<a id="v0192-history"></a>
<!-- collectigen-history:start changelog_release:v0.19.2 -->
## v0.19.2 — 2026-07-21

- Continued `UX-01`/`PERF-01` Review Center maintenance for `BUG-044` and
  `BUG-045`. **Review Safe Suggestions…** now reserves the shared activity slot
  before touching the queue, prepares a cancellable background preview solely
  from saved high-confidence evidence, rejects stale authority, and applies
  exact System Knowledge, Review-outcome, and optional deterministic image
  cleanup changes through backup/read-back recovery without a UI-thread registry
  write or reload. The outcome-labelled confirmation lists exact records and
  separates future exact-name behavior, unchanged data, image cleanup, and
  recovery. The durable `ignored` queue state is now presented honestly as
  **Dismiss Question**/**Dismissed Questions**, with the distinct filtered bulk
  action named **Dismiss Visible Noise**; it is no longer duplicated as a
  misleading **Decide Later** decision. Review Center's single- and group-tag
  **Organize under** fields now reuse the shared stable-ID category selector,
  with case-insensitive matching on any part of a full category path, bounded
  results, an explicit typing hint, keyboard completion, and invalid-text
  restoration.


<!-- collectigen-history:end changelog_release:v0.19.2 -->

<a id="v0193-history"></a>
<!-- collectigen-history:start changelog_release:v0.19.3 -->
## v0.19.3 — 2026-07-21

- Continued `UX-01` with the remaining `BUG-023` Review Center shared-decision
  correction. Compatible exact SDXL Tag multi-selection now turns the decision
  pane into one explicitly scoped editor with its selected count, representative
  names, bounded category and alias-target search, and sole **Apply to N…**
  action together. Related examples load off the UI thread into the standard
  responsive embedded gallery, deduplicate paths, interleave evidence fairly
  across selected tags, label each card's tag coverage, and retain content
  safety, keyboard/editor access, counts, and **Show More**. Applying saves one
  exact reviewed outcome per selected tag through a coordinated background
  transaction that backs up, read-back verifies, and jointly restores System
  Knowledge, discovery, Review outcomes, and training-caption exclusions; it
  creates no semantic pattern and changes no image data.


<!-- collectigen-history:end changelog_release:v0.19.3 -->

<a id="v0194-history"></a>
<!-- collectigen-history:start changelog_release:v0.19.4 -->
## v0.19.4 — 2026-07-21

- Continued `UX-01`/`KUX-02` with the reopened `BUG-024` Knowledge gallery
  consistency correction. SDXL Tag and Category contextual examples now use
  the same compact cards as Ingest and Dataset: visible cards receive cached
  Image Knowledge status in the background, preserve the nested colored status
  and blue active borders, retain content-safety/tooltips/accessibility/editor
  access, and omit routine per-card sensitivity/status rows. Status work is
  bounded to visible examples, cached across both Knowledge surfaces, refreshed
  after returning to Knowledge, and does not promote gallery evidence or change
  Image Knowledge.
- Category color, description, and other inspector-only staging now preserves
  the existing category trees, direct-member chip widgets, contextual-example
  query, and compact status results. Name or parent changes refresh the affected
  relationship views without reloading unchanged evidence. The remaining
  whole-session undo copy and incremental category expansion work stays open as
  `BUG-046` under `KUX-02`.


<!-- collectigen-history:end changelog_release:v0.19.4 -->

<a id="v0195-history"></a>
<!-- collectigen-history:start changelog_release:v0.19.5 -->
## v0.19.5 — 2026-07-21

- Started `KUX-02` with the first `BUG-046` responsiveness slice. Category
  staging now keeps copy-on-write undo history instead of copying the complete
  10,000-plus-record workspace for one field edit. Category Structure is a
  category-only semantic navigator; tag searches retain the stable tag inspector
  while focusing its owning category and disclose exact matches. Caption
  Sequence expansion now creates 100 tag rows at a time with an accessible
  **Load more** row and exact shown/total counts. Focused 10,050- and
  20,000-record regressions require staging, first expansion, and continued fetch
  handlers to return within 200 ms while preserving staged save/recovery and
  undo/redo behavior. The refreshed 85-view full 1080p matrix reports no layout
  issues, including a directly inspected 100-of-105 continued-fetch state,
  Category Structure, high contrast, and long/Unicode labels. The broader unified
  workbench and custom reusable result model remain open under `KUX-02`. The
  manual-review follow-up also restores the live 26-pixel color swatch beside the
  Own color hex field, with exact accessible text and explicit inactive-state
  wording for stored colors under another policy; the dedicated own-color and
  high-contrast states were inspected directly.


<!-- collectigen-history:end changelog_release:v0.19.5 -->

<a id="v0200-history"></a>
<!-- collectigen-history:start changelog_release:v0.20.0 -->
## v0.20.0 — 2026-07-21

- Continued `KUX-02` with the model-backed Tags scope and completed `BUG-043`.
  The SDXL Tag result list now presents stable records through a
  reusable incremental table model, initially exposes 200 rows, discloses exact
  shown/total counts, and continues only through the accessible **Load More**
  action instead of creating up to 1,000 tree items. Ctrl/Shift and keyboard
  multi-selection retain stable IDs across refreshes and expose the exact
  selected count plus matching **Change Category…** commands in the visible and
  context/Actions menus. The bounded full-path picker previews the current
  category distribution, destination, and no-op state, then hands the complete
  selection to one undoable Category Workspace transaction; nothing writes
  until its existing Save Changes confirmation and backup/read-back/recovery
  path. During a multiple selection, the single-record inspector is unavailable,
  its current row is kept inside the highlighted set, and the preview names the
  exact selected tags so an unselected current row cannot be edited or staged.
  Existing single-record autosave remains separate. Focused 20,000-row
  model and staged-transaction regressions pass below the 200 ms fetch boundary,
  and the expanded 87-view full 1080p matrix reports zero layout issues.


<!-- collectigen-history:end changelog_release:v0.20.0 -->

<a id="v0210-history"></a>
<!-- collectigen-history:start changelog_release:v0.21.0 -->
## v0.21.0 — 2026-07-22

- Continued `KUX-02` by replacing the separate top-level SDXL Tags and
  Categories pages with one category-centered **Categories and Tags** canvas.
  Search reveals matching tags through their owning category; direct-membership
  chips support exact Ctrl/Shift selection, right-click and keyboard actions,
  focused Tag Details popup editing, and one previewed staged **Change
  Category…** transaction. Caption Sequence is no longer a permanent parallel
  tab: **Arrange Caption Order…** opens the same staged ordering authority as a
  temporary tool and returns to Category Structure when closed.


<!-- collectigen-history:end changelog_release:v0.21.0 -->

<a id="v0220-history"></a>
<!-- collectigen-history:start changelog_release:v0.22.0 -->
## v0.22.0 — 2026-07-22

- Continued `KUX-02` with the `BUG-047`/`BUG-048` correction candidate. Direct
  SDXL Tag chips now carry the complete stable-ID selection into Category
  Structure drag/drop; valid drops and confirmed category changes save one
  verified transaction automatically, while invalid or stale selections reject
  intact, the source category remains selected for continued organization, and
  Undo/Redo save the inverse/forward move. Tag Details replaces the
  ambiguous plain-text relationship fields and ordinary **Shared subject**
  selector with alias tokens, one bounded **Base SDXL Tag** picker, reviewed
  modifier-value chips, and bounded category-aware implied/conflicting tag
  chips. Self, duplicate, overlapping, unknown, stale, and cyclic links are
  rejected before autosave. Tag autosave now adds stale-file rejection,
  timestamped recovery backup, read-back verification, and exact rollback.
  The category canvas now keeps its vertical space for direct tags and examples;
  advanced name, semantic-parent, color-policy, own-color, and description fields
  open through matching right-click and keyboard-focusable **Actions > Edit
  Category Details…** commands while retaining the existing verified transaction
  and persisted Undo boundary. A dedicated alias-aware direct-tag filter now narrows the selected
  category's complete membership before the 200-chip rendering bound without
  changing category selection or restarting its example gallery.
  `BUG-049` restores the lifecycle commands lost in the category-centered merge:
  chip right-click and Actions menus now apply **Remove from System Knowledge…**
  or **Always Ignore Tag…** to the complete stable-ID selection. Removal previews
  and automatically saves only reusable-record deletion plus incoming tag-link cleanup, keeps
  images and rules unchanged, and persists local tombstones so shipped records
  stay removed. Always Ignore keeps System Knowledge, writes one deduplicated
  exact user rule per tag through a stale-guarded backup/read-back transaction,
  and explains its future managed-scan effect without changing image data now.
  `BUG-050` now keeps contextual examples synchronized with direct-chip
  selection: one selected chip shows canonical/alias matches for that tag,
  multiple selected chips show an explicitly labelled all-selected-tags
  intersection, clearing restores category examples, and stale background
  results cannot replace the active selection. The Dataset handoff is shown only
  for one exact selected tag.
  Dragging a chip now expands a collapsed category after a 650 ms stationary
  hover and cancels the pending expansion when the pointer leaves. Routine
  membership saves, including persisted Undo/Redo, now run their verified
  transaction outside the UI thread and send a scoped membership update on
  completion instead of clearing content-safety state and rebuilding unrelated
  image cards, Review Center, hidden tag results, and ordering views. Conflicting
  interaction is disabled only while the inline Saving state is active, then
  prior focus is restored.
  The final live-review correction keeps the source category, global query,
  expansion state, and tree scroll context after both drag and picker moves
  instead of redirecting to the destination or first category. Routine category
  name, color-policy, own-color, and description edits now use the same
  background automatic-save and persisted Undo/Redo model; their scoped
  transaction writes and verifies only the category layer, leaving unchanged tag
  and pattern files byte-for-byte and fast at the 20,000-tag gate. Semantic
  reparenting retains its confirmation preview and then saves automatically. Knowledge's tag and
  category galleries now submit each visible bounded path set to the shared
  content-rating coordinator, reuse the persistent fresh-image index across
  reloads, and repaint existing cards when validation completes instead of
  rebuilding the workbench or leaving a false checking blur. Failed or safely
  cancelled checks now become protected Unknown results rather than claiming
  work is still active. High-impact
  Knowledge saves no longer offer direct caption, Metadata, or organization
  writes; those belong to separately previewed Automation jobs. The active-rule audit also recognizes
  exact always-ignore rules as complete removal rules.
  `BUG-053` completes the previewed category lifecycle with matching right-click
  and **Actions > Delete Category…** commands. Nested deletion previews and
  promotes direct child categories, SDXL Tags, and reusable patterns to the
  semantic parent while preserving deeper descendants; top-level deletion
  requires an explicit replacement, and Uncategorized remains protected.
  Shipped categories receive a disabled-default tombstone, sibling collisions
  and stale or invalid destinations reject intact, and the complete three-file
  transaction retains Undo/Redo, backup, read-back, rollback, and separate
  projection disclosure without changing any image data.
  `BUG-054` separates contextual editing from Dataset navigation: double-click
  or Enter now loads the shared universal image-data editor coordinator without
  changing the active Knowledge, Review, or Automation page, while explicit
  **Open in Dataset…** handoffs still navigate normally. `BUG-055` adds a visible
  category-scoped **Add Tag…** workflow to populated and empty category
  inspectors. Its bounded alias-aware picker searches all known tags, shows
  current category paths and always-ignore status, moves the complete selected
  stable-ID set through the existing automatic membership transaction, labels
  already-present records, and prefills the established explicit-create editor
  only when no exact preferred name, alias, or recognizable tombstone matches.
  Ambiguous identities remain visible for selection instead of being recreated,
  and an active automatic save visibly disables the separate write authority.
  Image Knowledge, captions, Metadata, and image files remain unchanged. All 431
  automated tests pass, and the full 94-view 1080p visual matrix reports zero
  layout issues after direct inspection of the Relationships and focused
  category-details popups, Add Tag picker, exact tag/category lifecycle Actions
  menus, and selected-tag examples and background category-saving states.
  `BUG-056` removes the remaining mixed staged/manual save boundary that could
  become permanently stale after another Knowledge autosave. Confirmed category
  creation, deletion, merge, semantic reparenting, tag removal, and completed
  caption arrangement now each start one automatic verified System Knowledge
  transaction; the persistent **Save Changes** and staged-review controls are no
  longer shown. A stale or failed save reloads the restored live records instead
  of leaving the same poisoned transaction available for another failing retry.
  TXT, embedded Metadata, raw evidence, image files, and organization remain
  unchanged. The planned `AUT-06` Automation settings now explicitly own an
  optional designated pre-write backup policy for those later external-file
  jobs, with **Always (recommended)**, **Ask**, and **Off** modes. Fifty-one focused
  Knowledge/Category tests and all 432 automated tests pass; the full 94-view
  1080p visual matrix reports zero layout issues.
  `BUG-057` keeps the open category inspector coherent with Tag Details
  autosave: moving a tag through the popup immediately removes its chip from the
  selected source category and updates its counts without changing selection or
  restarting the contextual gallery. The new popup-autosave regression is part
  of the passing focused and complete suites.
- Continued `KUX-02` with a non-destructive character/outfit-to-tag bridge and
  **More > Review Character Tag Links…** preview in the unified Categories and
  Tags canvas. The bridge evaluates exact preferred names and declared aliases
  only inside **Character Identity**, preserves typed character, outfit, and
  Character Source records, forces one-to-many tag matches and duplicate record
  claims into review, and never saves or rewrites user data. Against the shipped
  defaults it reports 2,660 linked characters, 95 linked outfits, one missing
  character tag, zero ambiguous/conflicting records, and 461 Character Sources.
  The existing Characters compatibility tab remains available while stable link
  persistence, linked Tag Details editing, and cross-workflow verification are
  still in progress. Six focused bridge checks pass; the combined candidate's
  complete automated and visual evidence is recorded with the current
  correction slice above.


<!-- collectigen-history:end changelog_release:v0.22.0 -->

<a id="v0230-history"></a>
<!-- collectigen-history:start changelog_release:v0.23.0 -->
## v0.23.0 — 2026-07-22

- Continued `KUX-02` with the first writable character/outfit tag bridge. The
  existing review now distinguishes already persisted links from exact matches
  that are merely ready to link, and one explicit confirmation saves only the
  unambiguous preferred-name or declared-alias matches as reviewed stable-ID
  relationships. Character and outfit files receive a timestamped recovery
  snapshot, stale-file guard, atomic writes, semantic read-back verification,
  interrupted-save recovery, and exact two-file rollback; unknown fields and
  forward schema versions survive, while tags, Character Sources, Image
  Knowledge, captions, Metadata, TXT, raw evidence, and image files remain
  unchanged. Tag Details conditionally adds a **Character & Outfit** section for
  persisted links, showing typed identity, Character Source, association, and
  provenance-summary context with stable-ID navigation to the retained
  compatibility editor. Missing, ambiguous, same-tag duplicate claims, invalid
  stored links, and the one shipped missing identity tag remain review items;
  the separate Characters tab is not removed until editing, migration, scale,
  accessibility, and compatibility parity are complete. All 439 automated tests
  pass, and the full 95-view 1080p visual matrix plus the post-recovery-change
  seven-page startup smoke pass report zero layout issues.


<!-- collectigen-history:end changelog_release:v0.23.0 -->

<a id="v0240-history"></a>
<!-- collectigen-history:start changelog_release:v0.24.0 -->
## v0.24.0 — 2026-07-22

- Continued `KUX-02` with reviewed local character/outfit tag-link collision
  resolution. **Review Character Tag Links…** now exposes one bounded searchable
  **Review Selected Link…** action over existing Character Identity SDXL Tags.
  A person can explicitly link a missing, ambiguous, or conflicting typed record;
  the preview names any unlinked competitors that claimed the same tag and the
  verified transaction records durable stable-ID exclusions for them instead of
  deleting, merging, or flattening either identity. Existing reviewed ownership
  cannot be transferred silently. Character and outfit schema versions now
  recognize reviewed exclusion decisions while preserving unknown future fields.
  The same two-file stale guard, recovery snapshot, atomic write, semantic
  read-back, interrupted recovery, and exact rollback protect both the link and
  every associated collision decision. The picker remains bounded at the
  20,000-tag scale and offers only existing tags in Character Identity. Export
  projection and character-question behavior are unchanged by adding links;
  reviewed links and exclusions round-trip through Knowledge Packs. Image
  Knowledge, captions, Metadata, TXT, raw evidence, image files, and System Tag
  Knowledge remain unchanged. The separate Characters compatibility tab remains
  available while direct Tag Details editing parity and the remaining cross-page,
  accessibility, and final removal gates are completed. All 445 automated tests
  pass, and the full 95-view 1080p visual matrix reports zero layout issues after
  direct inspection of the updated bridge review state.


<!-- collectigen-history:end changelog_release:v0.24.0 -->

<a id="v0250-history"></a>
<!-- collectigen-history:start changelog_release:v0.25.0 -->
## v0.25.0 — 2026-07-22

- Continued `KUX-02` with direct editing for reviewed character and outfit
  records inside Tag Details. **Edit Linked Record…** now opens a focused
  autosaving Character Knowledge editor without closing Tag Details or
  navigating to the compatibility Characters tab. Character identity, Character
  Source, aliases, reusable descriptions, associated/style SDXL Tags, origin,
  creator, and outfit notes are editable; outfit-to-character associations use
  reviewed Character Identity tag chips while retaining any legacy unlinked
  associations visibly. Each validated edit uses a stale-file guard, timestamped
  recovery backup, atomic write, semantic read-back, and exact rollback while
  preserving the reviewed tag link and unknown future fields. It never renames
  the SDXL Tag or changes Image Knowledge, captions, Metadata, TXT, raw evidence,
  or image files. `BUG-058` makes free-text aliases become visible chips when
  completed with Enter, **Add Alias**, or ordinary focus movement, and replaces
  the ambiguous removal glyph with an explicit **Remove** button plus exact
  tooltip and accessible name. `BUG-059` makes the complete confirmed-image tag
  chip own its right-click surface and exposes explicit **Open Tag Details...**,
  **Remove from This Image**, and **Remove from This Image and Add to Its Ignore
  List** actions. Tag Details opens above the still-active image editor, while
  the ignore operation remains reversible and scoped only to that image.
  `BUG-060` keeps known-tag search inside the visibly selected Main and Child
  category (with **All** as the explicit global scope) and renders add results
  through the same category-accented tag chips used elsewhere. The
  `BUG-061` Category Details correction adds stable-ID Base SDXL Tag selection
  and reviewed sensitivity policies with explicit own, inherited, and unset
  states. Child categories inherit both by default; effective sources remain
  visible in text, unset member tags automatically resolve the category base and
  sensitivity without storing duplicate overrides, and Tag Details can make the
  current member its category anchor. Effective base context drives modifier and
  reusable-form presentation; anchors avoid self-inheritance, malformed cycles
  stop safely, explicit tag values win, intentionally-unclassified tags remain
  exceptions, and removing an anchor safely restores inherited or unset behavior.
  Category names now wait for editing completion or focus loss before autosaving,
  so a debounce cannot commit a partially typed name.
  Base-tag and color pickers remain available under inherited or unset policies;
  selecting a tag automatically chooses **Use selected base tag**, choosing a
  color automatically chooses **Own color**, and the base prompt now reads
  **Select one SDXL Tag**.
  Automatic Category Workspace saves also retain an authoritative busy state
  through the worker-finished/UI-completion gap. Clicks, navigation, reload,
  discard, and application close can no longer replace or appear to cancel an
  Add Tag or membership transaction before its completion is acknowledged.
  Gallery protection, export filters, and readiness checks
  use the same fallback while preserving tag-specific precedence. These changes
  autosave System Knowledge without rewriting image data. The
  Characters compatibility tab remains while typed-record
  creation and the final downstream/accessibility/removal gates are completed.
  All 460 automated tests pass, and the complete 97-view 1080p visual matrix
  reports zero layout issues after direct inspection of the new editor.


<!-- collectigen-history:end changelog_release:v0.25.0 -->

<a id="v0260-history"></a>
<!-- collectigen-history:start changelog_release:v0.26.0 -->
## v0.26.0 — 2026-07-22

- Continued `KUX-02` with direct typed character and outfit creation from an
  existing unlinked SDXL Tag in **Character Identity**. Tag Details now exposes
  **Create Character Record…** and **Create Outfit Record…** without navigating
  to the compatibility Characters tab. The focused create dialog retains typed
  Character Source and outfit-to-character relationships, resolves associated
  character tag chips back to stable typed IDs, and writes one reviewed
  `knowledge_tag` link only after explicit creation. Existing reviewed owners,
  exact canonical/alias typed-record candidates, stale tag or Character
  Knowledge files, and invalid relationships reject without writing and direct
  the user to the existing bridge review where appropriate. Successful creation
  uses a generated stable typed-record ID, timestamped recovery backup, atomic
  replacement, semantic read-back, and exact rollback. It changes Character
  Knowledge only: the existing SDXL Tag is not renamed and Image Knowledge,
  captions, Metadata, TXT, raw evidence, and image files remain untouched. The
  compatibility Characters tab remains while the remaining downstream/common-
  shell/removal gates are completed.
  `BUG-062` adds **Associated outfits** to the character Relationships tab as
  reviewed Outfit SDXL Tag chips and keeps `outfit.character_ids` synchronized
  through the same automatic, stale-guarded Character Knowledge transaction.
  `BUG-063` evolves Character Source schema to version 3 with an optional
  reviewed `knowledge_tag` link, extends **Review Character Tag Links…** to
  Copyright/Series source records, and replaces the character editor's name-only
  source selector with one category-bounded **Character Source tag** chip.
  Existing unlinked sources and outfits remain visible and preserved. Balanced
  trailing parenthetical groups provide exact source/outfit suggestions, while
  missing, ambiguous, nested, conflicting, or role-incompatible candidates stay
  in review; no tag is created, renamed, or assigned to an image. The character
  Relationships tab now contains the actual source/outfit links, while general
  descriptions and typed text fields live under **Notes & Sources**. Editor
  teardown also releases transient tag-link validators so disposable Qt test
  processes exit cleanly on Windows instead of showing a `python.exe` memory
  error.
  Sixty-eight focused character/bridge/workbench checks and all 474 automated
  tests pass.
  The expanded complete 100-view 1080p visual matrix reports zero layout issues;
  direct inspection confirms the source-link review table and the focused
  character/outfit edit and creation layouts, including the compact relationship
  surface and reachable Create/Cancel controls.


<!-- collectigen-history:end changelog_release:v0.26.0 -->

<a id="v0270-history"></a>
<!-- collectigen-history:start changelog_release:v0.27.0 -->
## v0.27.0 — 2026-07-23

- Continued `KUX-02` by making Character Source, Character Identity, and
  Character Outfit explicit, non-overlapping SDXL Tag roles. Shipped defaults
  now provide 461 source tags, 2,661 character tags, and 94 official named outfit
  tags for exactly the same number of typed Character Knowledge records. The
  bridge, review picker, focused editors, creation actions, linked labels, and
  parenthetical-name suggestions all require the exact matching category, so a
  same-name source, character, or outfit cannot silently claim another role.
  The prior synthetic `classified_crypto` character plus duplicate
  `crypto (apex legends)` outfit is consolidated for new defaults while
  retaining the character stable ID and aliases; existing local legacy records
  are preserved as review findings rather than deleted or silently reassigned.
- Tag Details now derives Character Source, known-character, and named-outfit
  behavior from protected inherited category roles. The role anchors cannot be
  deleted, disabled, merged away, or reparented, while safe presentation,
  base-tag, sensitivity, color, and description customization remains available.
  Character-only source/outfit/character relationships and provenance edit inline
  in the conditional Character Knowledge tab using stable SDXL Tag chips; the
  common name and aliases are not repeated in another popup. The shared exact-tag
  gallery now fills the space below Basics instead of using a separate reference
  search. Tag Details is now bounded to the active monitor and scrolls oversized
  shared-tab content internally, preventing the Basics gallery or linked
  Character/Outfit editor from opening taller than the usable screen. Every
  write remains stale-guarded,
  backup-protected, atomic, read-back verified, and rollback-safe, and no Image
  Knowledge, captions, Metadata, TXT, raw evidence, or image file is changed.
- One hundred seven focused category-role, character-edit, bridge, and workbench
  checks and all 482 automated tests pass. The complete 104-view
  supported-1080p visual matrix reports zero layout issues, including direct
  Character Source creation, the inline outfit editor, the Basics gallery,
  protected category details, and a preserved legacy wrong-role conflict.


<!-- collectigen-history:end changelog_release:v0.27.0 -->

<a id="v0280-history"></a>
<!-- collectigen-history:start changelog_release:v0.28.0 -->
## v0.28.0 — 2026-07-23

- Reopened the remaining `BUG-048` Tag Details information-architecture gap and
  extended `KM-03`/`KM-04` rather than treating the current read-only **Allowed
  modifiers** string as a finished editor. The plan now separates how an exact
  tag is derived from how it may be reused, supports inherited, explicit
  stable-dimension, and explicit no-modifiers policies, and groups aliases,
  derivation, reuse, and semantic links instead of presenting one flat form.
  It also adds a reviewed **Meaning & Usage** summary for concise definitions
  and source-attributed community guidance. Training utility remains the
  conditional investigation in `TRN-02`; generation utility belongs to
  model/checkpoint-specific `GEN-07` evidence, and neither becomes a universal
  unexplained score. These are roadmap/contract clarifications only; current
  tag records and application behavior are unchanged.

- Refined the remaining `KUX-02` Tag Encyclopedia consolidation plan. The static
  **Knowledge health** tab will be removed after its remaining maintenance
  actions have explicit destinations: semantic relationships remain in Tag
  Details; System Knowledge concerns use saved views and filters in Categories
  and Tags; concrete image conflicts go to Review Center; and rescans, reports,
  and previewed safe-fix jobs go to the `AUT-06` Automation workbench. Diagnostic
  image conflicts remain review-oriented and never combine facts, while
  deduplication, specificity, and tag combination belong to lossy training
  projections. The plan preserves the existing registries, analyzers, findings,
  stable identities, and recovery services.

- Extended `AUT-07`/`KM-03` with a report-first reusable-modifier inventory and
  reviewed modifier families. The initial planned taxonomy groups Material and
  Pattern beneath a protected **Style Modifiers** family while retaining their
  distinct stable typed relationships; Shape is an explicit inventory candidate,
  not an assumed default. Derived destinations such as **Horn Style** may accept
  that family without flattening whether each tag is material-, pattern-, shape-,
  or multi-modifier based. This is a roadmap/contract clarification only; current
  categories, tags, Image Knowledge, and projections are unchanged.

- Extended the planned external-evidence correction workflow. **Not on This
  Image** will remain a reviewed per-image evidence/Image Knowledge decision,
  while explicit **Remove from Training TXT…** and **Remove from Metadata…**
  handoffs will open exact source-scoped Automation previews. Those jobs preserve
  unrelated content and raw generator payloads, follow the configured optional
  backup policy plus stale guards, verified writes, journal, rollback, and
  recovery, and do not silently delete a separately confirmed Image Knowledge
  fact. This is a roadmap/contract clarification only; current files and
  application behavior are unchanged.

- Reconciled the planned Image Knowledge and training-caption authority around
  `IMGK-05`. Authoritative image records will retain every separately meaningful
  valid confirmed association for robust encyclopedia search, filtering,
  sorting, relationship suggestions, conflict review, and future reuse.
  Reviewed implication and base/modifier relationships may propose bounded
  missing facts such as `large breasts` → `breasts`, while goal-specific
  projection profiles—not Image Knowledge cleanup—own caption concision,
  specificity, combination, ordering, and exclusions. Profiles are versioned
  for a target model family/type and applicable version, such as SDXL or Anima,
  plus the training goal and caption strategy, so the same robust image record
  can reproducibly produce different concise outputs. Existing legacy
  merge/global-ignore intent requires a previewed reversible migration before
  the future Automation and training work proceeds. Adjacent formats now have a
  planned explicit direction: app-written TXT is exported training data,
  managed image Metadata tags are the portable loss-aware backup of the complete
  confirmed set, and external changes are import evidence. The planned health
  split keeps Image Knowledge completeness independent from profile-specific
  Training Export Health and container-specific Metadata Backup Health. This is
  a roadmap/contract decision only; current application behavior and user data
  are unchanged.

- Added built-in **Needs organization**, **Sensitivity review**, and **Missing
  relationships** views to the Categories and Tags canvas. Each view filters the
  category tree and direct SDXL Tag chips by stable ID, reports exact counts,
  intersects with the retained global search, and refreshes after automatic
  System Knowledge saves. The redundant **Rule relationships** tab is removed:
  operational transform rules remain in Automation, while the read-only
  diagnostic image-conflict inventory now appears in Automation's **Rules**
  area with explicit non-mutating language. Image conflict detection remains
  separate from training-caption deduplication and combination.

- Continued `KUX-02` by removing the separate visible Characters/series/outfits
  compatibility browser after role-aware Tag Details reached source, character,
  and named-outfit editing and creation parity. Protected Character Source,
  Character Identity, and Character Outfit categories are now the discoverable
  entry points; exact matching images remain below **Basics**, and the conditional
  **Character Knowledge** tab retains the typed stable records, source/outfit
  relationships, aliases, provenance, and local collision review. The typed
  Character Knowledge stores and all downstream character assignment, Review
  Center, export, routing, Knowledge Pack, and universal-editor services remain
  intact. `BUG-064` also corrects Knowledge Health's **Open Categories** action,
  which previously targeted the removed tab index instead of returning to the
  unified category canvas. This slice changes System Knowledge presentation only
  and does not rewrite Image Knowledge, captions, Metadata, TXT, raw evidence, or
  image files. The final consolidation candidate passes 181 focused
  workbench/core checks and all 487 automated tests; the complete 103-view
  supported-1080p visual matrix reports zero layout issues, with direct
  inspection of Categories and Tags, Knowledge health, Automation Rules, and
  role-aware Character Knowledge states.
  The visible navigation destination and page heading are now **Tag
  Encyclopedia**, while the underlying System Knowledge terminology and
  authority remain unchanged. A follow-up seven-page supported-1080p smoke pass
  reports zero layout issues after the rename.

- Refined the remaining Tag Details and Knowledge Health surfaces from the
  v0.28.0 review. The Tag Details category field now uses the shared bounded
  stable-ID contains-search selector. Relationships are grouped into names,
  derivation, reuse, semantic links, and notes; the inherited allowed-modifier
  policy is presented honestly as a read-only effective summary until the
  versioned `KM-03`/`KM-04` policy editor exists. Knowledge Health removes the
  redundant generic detailed-report popup and direct-apply command. **Review
  Safe Fixes...** opens an exact, non-mutating checklist, explains the
  backup/external-file boundary, and writes only checked System Knowledge
  records through a separate **Apply Checked Fixes** action.


<!-- collectigen-history:end changelog_release:v0.28.0 -->

<a id="v0290-history"></a>
<!-- collectigen-history:start changelog_release:v0.29.0 -->
## v0.29.0 — 2026-07-23

- Continued `KUX-02` with durable Tag Encyclopedia navigation context. Compact
  **Back** and **Forward** actions restore the prior global query, built-in or
  saved review view, selected category/tag, and selected direct tag chips by
  stable ID. Users can save the current query plus review filter under a
  machine-local name, reopen it from the review selector, delete it without
  changing System Knowledge, and revisit recent contexts from **More**.
  Saved/recent UI state uses the existing Qt settings file; it does not create a
  second knowledge store or touch Image Knowledge, captions, Metadata, TXT, or
  image files.


<!-- collectigen-history:end changelog_release:v0.29.0 -->

<a id="v0300-history"></a>
<!-- collectigen-history:start changelog_release:v0.30.0 -->
## v0.30.0 — 2026-07-23

- Completed the visible `KUX-02` Tag Encyclopedia consolidation. The former
  static **Knowledge health** tab is removed; **Needs organization**,
  **Sensitivity review**, and **Missing relationships** remain editable saved
  review views in the category-and-tag canvas. Because that canvas is now the
  sole encyclopedia workspace, it is embedded directly without a redundant
  one-tab navigation strip.
- Added an explicit **System Knowledge** destination to Rules & Automation for
  deterministic maintenance scans and safe-fix review. Cross-page handoffs use
  stable function IDs and typed scope, preserve the originating query and
  stable selection for return, and never start a scan merely because the
  destination was opened.
- System Knowledge scans remain non-mutating. **Review Safe Fixes…** shows the
  exact proposed records first, and only **Apply Checked Fixes** writes the
  selected records through the existing backup and recovery path. Image
  Knowledge, captions, Metadata, TXT, raw evidence, and image files remain
  unchanged.
- The final candidate passes 38 focused Tag Encyclopedia/Automation checks,
  all 490 automated tests, and the complete 103-view supported-1080p matrix
  with zero reported layout issues. The direct canvas, Automation maintenance
  destination, and safe-fix dialog were inspected directly. Live user review
  passed, completing `KUX-02`.


<!-- collectigen-history:end changelog_release:v0.30.0 -->

<a id="v0310-history"></a>
<!-- collectigen-history:start changelog_release:v0.31.0 -->
## v0.31.0 — 2026-07-24

- Refined the planned `AUT-05`/`AUT-06` Ingest workflow around one
  selection-aware preparation action with visible TXT/Metadata, SDXL Tag,
  Plain Language, safe-consensus, and user-configurable AI-age options.
  Redundant refresh and AI buttons retire after parity; **Move to Library...**
  becomes the single destination picker with contextual undo. The result
  filter, count, size, and selection controls remain attached directly to the
  Ingest gallery rather than being separated by the action panel. Extended
  `LIB-01` with a previewed **Add Images...** path that can safely copy or move
  complete image families from selected files or another folder into Ingest
  through the shared verified transfer and recovery engine. The planned
  **Move to Library...** preview also gains an optional collision-resistant
  image-hash naming policy that renames the complete owned family together,
  preserves original-name provenance, and surfaces identical hashes as
  duplicate decisions instead of overwriting them. These are roadmap and
  contract clarifications only; current file-transfer behavior is unchanged.
- Began the first bounded `IMGK-05` authority slice for `BUG-065`/`BUG-066`.
  Manual image-editor, Ingest, Dataset, and automatic SDXL Tag analysis now use
  the same configured multi-model evidence service. Every model retains its
  complete structured observation set while the unresolved novel union remains
  reviewable; training-style merge rules no longer prune AI findings or replace
  valid Image Knowledge facts. Single-image editor actions now use the same
  rerun and automatic-application confirmation as Ingest. Shared image cards
  now show a compact bottom-right **AI** history badge when a durable SDXL Tag
  or Plain Language scan date exists; its tooltip and accessible label report
  the two most recent typed scan times separately without reopening sidecars
  during card rendering.
- Reframed automatic application around **Independent sources required**. Each
  distinct model counts once, while an exact matching pending TXT or Metadata
  finding can contribute one additional source in total. Only known,
  non-conflicting tags meeting that threshold are confirmed in authoritative
  JSON. Unknown, below-threshold, and conflicting results stay reviewable;
  explicitly rejected results remain durable raw evidence but stay suppressed
  by that decision. This path no longer exports TXT or writes Metadata.
- Made the Ingest inspector's incomplete-image explanation actionable. It now
  shows the current combined score, separates authoritative image-record and
  review components from TXT/Metadata file and source checks, lists each exact
  point deduction, and recommends the highest-impact Image Knowledge correction
  instead of presenting an unexplained number or an optional Metadata check as
  the only next step.


<!-- collectigen-history:end changelog_release:v0.31.0 -->

<a id="v0311-history"></a>
<!-- collectigen-history:start changelog_release:v0.31.1 -->
## v0.31.1 — 2026-07-24

- Continued `IMGK-05` by containing legacy caption-optimization rules at the
  Image Knowledge authority boundary. Merge, wildcard, combination,
  specificity, and global-ignore matches no longer prune confirmed facts,
  candidate evidence, shared preparation results, folder health, or Review safe
  batches. Exact ignore rules reject matching incoming evidence only. Automation
  now presents these rules as non-mutating training projections, destructive
  apply/resume and cleanup-scan entry points are blocked, and historical
  recovery remains available. Existing user rule records are intentionally
  unchanged pending the later previewed intent migration.
- Extended the shared roadmap and UI/data contract for unified AI actions,
  conflict-aware tag review and batch addition, relationship-aware related-tag
  suggestions, durable scan-history presentation, responsive review-queue
  saving, and accessible progressive disclosure. These are planned follow-up
  requirements; this checkpoint does not claim their implementation.
- Verification passed all 501 automated tests, the focused final UI wording
  checks, and the complete 104-view supported-1080p visual matrix with no
  reported layout issues. Live user review passed.


<!-- collectigen-history:end changelog_release:v0.31.1 -->

<a id="v0320-history"></a>
<!-- collectigen-history:start changelog_release:v0.32.0 -->
## v0.32.0 — 2026-07-24

- Continued `IMGK-05` with a previewed, reversible intent migration for legacy
  user Automation rules and stable-ID System Knowledge merge relationships.
  Unclassified records keep their compatibility behavior until reviewed; the
  migration previews unchanged confirmed Image Knowledge plus before/after
  training-projection and incoming-evidence behavior, then records an explicit
  **Build training captions**, **Reject incoming evidence**, or
  **Review image corrections** intent. New rules record explicit intent at
  creation. Stale guards, verified backups, operation-journal snapshots,
  rollback, and latest-operation undo protect both rule stores, and the workflow
  never changes images, Image Knowledge, TXT, Metadata, or file locations.
  Training-projection rule creation and editing now also analyze related active
  rules before saving. Exact prerequisite reductions are combined
  automatically, duplicate rules and same-input/different-result ambiguity are
  surfaced instead of creating another competing record, and result wildcards
  must be bound by the matching inputs. The Rules view offers a separate
  previewed repair for equivalent overlaps already stored in user or stable-ID
  System Knowledge rules, with exact before/after prerequisites, stale guards,
  verified backups, operation-journal recovery, and exact latest-repair undo.
  This bounded repair deliberately avoids fuzzy or lexical guesses and never
  applies projection minimization to confirmed Image Knowledge.
  `IMGK-05` remains open for relationship suggestions, named projection
  profiles, remaining decision audits, and scale/recovery gates.


<!-- collectigen-history:end changelog_release:v0.32.0 -->

<a id="v0330-history"></a>
<!-- collectigen-history:start changelog_release:v0.33.0 -->
## v0.33.0 — 2026-07-24

- Continued `IMGK-05` with a bounded, review-only **Related Tags** section in
  the universal image-data editor. Exact stable-ID tag bases, inherited
  category bases, implications, and reviewed attribute links may suggest
  existing SDXL Tags through at most three steps and sixty results. Suggestions
  show the supporting confirmed tag, exact direct or transitive path,
  image-wide scope, reviewed source, and any confirmed-absent, rejection, or
  conflict block. Alias identities, cycles, already-confirmed tags, and
  equivalent paths are deduplicated. Eligible standard tag chips can be staged
  as one undoable batch; nothing is auto-confirmed and TXT, Metadata, and files
  remain unchanged. The section and Tag Manager attention count hide when
  empty. Owner/object-scoped character/outfit expansion, multi-image review,
  approved automatic fact expansion, projection profiles, and scale/recovery
  gates remain open under `IMGK-05`.


<!-- collectigen-history:end changelog_release:v0.33.0 -->

<a id="v0340-history"></a>
<!-- collectigen-history:start changelog_release:v0.34.0 -->
## v0.34.0 — 2026-07-24

- Continued `IMGK-05` by extending review-only **Related Tags** into exact
  typed character assignments. Reviewed Character Identity, Character Source,
  and explicitly assigned compatible named outfit links can suggest existing
  SDXL Tags for one precise owner. Identity and source additions save to that
  character's `other` group, outfit additions save to `clothing`, and the same
  stable source remains independently reviewable for multiple characters.
  Conflicts are owner-aware, unidentified assignments may use an exact outfit
  link without guessed identity, unreviewed links are omitted, and incompatible
  outfit paths remain visible but blocked. Compact wrapped headings keep long
  scopes readable. Suggestions still require review, stage as one undoable
  batch, and never write TXT, Metadata, or image files.


<!-- collectigen-history:end changelog_release:v0.34.0 -->

<a id="v0350-history"></a>
<!-- collectigen-history:start changelog_release:v0.35.0 -->
## v0.35.0 — 2026-07-24

- Continued `IMGK-05` with one shared **Add Tag to Selected Images...**
  workflow in the Ingest and Dataset galleries. The visible selection
  **Actions** menu and gallery right-click menu use the same stable-tag picker
  and preview exact **Will add**, **Already present**, **Conflicts**,
  **Unavailable/stale**, and **Failed** partitions before changing anything.
  Compatible images save as one cancellable, stale-guarded, recoverable Image
  Knowledge-only operation with per-image outcomes and whole-batch undo.
  Conflicts are skipped by default or handed to the existing image-review
  queue with every proposed tag, canonical rule, and involved confirmed fact
  preserved per image.
- The same preview offers bounded reviewed Related Tags for deliberate
  selection. Every relationship remains unchecked unless a future explicitly
  approved fact-expansion policy permits a default; its exact path, scope, and
  per-image eligibility remain visible. Related conflicts use the same
  partition and review queue, exact character ownership is preserved, and
  lexical guesses, unavailable owners, conflicts, confirmed absence, and
  rejected facts are never silently added. TXT training data, embedded
  Metadata, image files, and file locations remain unchanged.


<!-- collectigen-history:end changelog_release:v0.35.0 -->

<a id="v0360-history"></a>
<!-- collectigen-history:start changelog_release:v0.36.0 -->
## v0.36.0 — 2026-07-24

- Continued `IMGK-05` by extending bounded, review-only Related Tags through
  stable-ID relationships that begin inside an exact character semantic group.
  Base, inherited category-base, implication, and reviewed attribute paths now
  preserve the same character assignment and its `appearance`, `clothing`,
  `pose`, `expression`, `actions`, or `other` destination in both the universal
  editor and shared multi-image add workflow.
- Owner-scoped conflicts compare image-wide facts plus only the affected
  character. Targets already present anywhere on that character are
  suppressed, the same target remains independently reviewable for another
  character, and explicit relationship-root filtering no longer manufactures
  an image-wide suggestion from a character-owned root. Suggestions still
  require review and never write TXT, Metadata, or image files.


<!-- collectigen-history:end changelog_release:v0.36.0 -->

<a id="v0370-history"></a>
<!-- collectigen-history:start changelog_release:v0.37.0 -->
## v0.37.0 — 2026-07-24

- Continued `IMGK-05` by preserving exact structured image destinations for
  reviewed Related Tags. Relationships beginning in a Global group, Scene
  group, Visual Style, or a named custom group now return to that same
  container in both the universal editor and shared multi-image add workflow
  instead of being flattened into generic image tags.
- Targets already confirmed anywhere on the image are suppressed, duplicate
  structured destinations resolve deterministically, explicit root filtering
  stays within the real starting group, and conflicts still compare the full
  image-wide fact set. Suggestions remain review-only and never write TXT,
  Metadata, image files, or file locations.


<!-- collectigen-history:end changelog_release:v0.37.0 -->

<a id="v0380-history"></a>
<!-- collectigen-history:start changelog_release:v0.38.0 -->
## v0.38.0 — 2026-07-25

- Continued `IMGK-05` with exact, independently identified per-image object
  owners. Image Knowledge schema v4 adds stable object-assignment IDs, display
  slots, one reviewed identity tag ID/display snapshot, object-owned confirmed
  tags, and forward-compatible unknown fields without introducing a reusable
  object database or lexical owner inference.
- The universal image-data editor now provides an **Objects** tab built from
  the shared stable-tag picker and standard tag chips. Reviewed base, inherited
  category-base, implication, and attribute suggestions preserve the exact
  object assignment through editor save and shared multi-image preview/apply;
  conflicts compare image-wide facts plus only the affected object.
- Existing v1-v3 image sidecars upgrade additively to v4 with exact backup,
  stale-file protection, semantic read-back verification, and automatic
  recovery. This workflow remains review-only and never writes TXT, embedded
  Metadata, image files, or file locations.


<!-- collectigen-history:end changelog_release:v0.38.0 -->

<a id="v0390-history"></a>
<!-- collectigen-history:start changelog_release:v0.39.0 -->
## v0.39.0 — 2026-07-25

- Continued `IMGK-05` with stable, versioned Training TXT projection profiles
  built on the existing caption engine. Profiles now serialize their exact
  target/objective/strategy metadata and inclusion settings and expose a
  deterministic fingerprint.
- Dataset now previews and exports one of three conservative built-in
  strategies: SDXL Tags plus descriptions, SDXL Tags only, or descriptions
  only. The separate output includes a profile/content manifest and never
  changes Image Knowledge, Metadata, source images, or existing TXT.
- App-written adjacent TXT and confirmed-data reconciliation now record the
  exact projection profile ID, version, fingerprint, and snapshot in projection
  state for reproducible typed output.


<!-- collectigen-history:end changelog_release:v0.39.0 -->

<a id="v040-history"></a>
<!-- collectigen-history:start changelog_release:v0.4.0 -->
## v0.4.0

### Added
- Explainable suggestion engine using foundation concepts, modifiers, patterns, and similar known tags.
- Reusable modifier knowledge for colors, materials, patterns, sizes, and states.
- Foundation concept registry for common appearance and clothing concepts.
- Grouped review tasks for related tag families.
- Separate discovery registry for observed but not-yet-reviewed tags.
- Knowledge Health checker.
- Dashboard-style home screen focused on Dataset, Review, and Knowledge.

### Changed
- Removed tag approval status from permanent Knowledge records.
- Review Center now uses clear outcomes: keep new, use existing, exclude, or defer.
- Replaced ambiguous alias wording with “Use an existing tag instead.”
- Replaced misleading “Save & Next” with “Save.”
- Category creation now reuses an existing sibling with the same normalized name.
- Built-in patterns suggest rather than silently auto-apply.

### Migration
- Preserves categorized knowledge, usage counts, rules, categories, and provenance from the latest v0.3 Knowledge Pack.
- Moves pending uncategorized observations into the temporary discovery registry and creates review tasks on the next scan.


<!-- collectigen-history:end changelog_release:v0.4.0 -->

<a id="v050-history"></a>
<!-- collectigen-history:start changelog_release:v0.5.0 -->
## v0.5.0

### Added
- Unified Dataset Workspace with integrated image viewer.
- Browse, verify-tag, missing-tag, and conflict-review modes.
- Shared dataset query, structured tag editing, problem-file, and metadata services.
- Per-image change history and single-step undo in the workspace.
- Full-state updater that replaces managed code and validates the installation.
- Foundation/user knowledge merge migration and migration report.

### Fixed
- AppSettings launch failure caused by mixed-version files.
- Mixed installations can no longer retain obsolete managed modules after update.

<!-- collectigen-history:end changelog_release:v0.5.0 -->

<a id="v060-history"></a>
<!-- collectigen-history:start changelog_release:v0.6.0 -->
## v0.6.0

### Added
- Integrated Ingest workspace for newly captioned image groups, including
  readiness checks, sidecar preparation, previews, and routing to Working or
  Problems while preserving relative folders.
- Conservative destination suggestions based on confirmed rating, visual style,
  character, and series data, matched against the existing Working hierarchy.
- Ingest support for uncaptioned and partially captioned images, including
  metadata evidence capture and opt-in WD analysis.
- Shared application state for the active dataset, settings, selected image,
  knowledge registry, review queue, edit history, and AI services.
- Embedded Knowledge Review page alongside the Dashboard and Dataset Workspace.
- Image-specific review mode inside the shared image viewer.
- AI evidence schema that keeps model observations separate from confirmed tags.
- Optional local WD EVA02 interrogation backend with confidence scores.
- Guided dependency and model setup for local AI analysis.
- Dataset-priority mode for finding images that need the most attention.

### Changed
- Reworked the Dashboard around a context-sensitive next step: scan, continue
  review, or browse images.
- Consolidated Dashboard actions into image work, specific checks, teaching Tag
  Manager, and importing or sharing data.
- Dashboard, Dataset Workspace, and embedded review pages now operate on the
  same live application state.
- Image questions can be confirmed, declined, or deferred from the shared
  Dataset Workspace.

### Fixed
- Consolidated learned knowledge, review tasks, discoveries, and settings into
  the user-owned `data/user` directory without discarding either legacy copy.
- Added a one-time backup and migration report for data consolidation.
- Updated the Windows launcher to find either the `py` launcher or `python` and
  display a useful installation message when neither is available.

### Development
- Added local Git safety rules that exclude private user data and generated files.
- Expanded the test runner so v0.4/v0.5 and migration tests actually execute.

### Interface
- Embedded the Dataset Workspace directly in the main application as the first
  unified page.
- Dashboard scans and the Dataset Workspace now share one in-memory
  `DatasetManager` instead of maintaining separate scans.
- Compacted the dashboard so status and next actions no longer stretch across a
  large empty panel.
- Rebalanced the Dataset Workspace around a wider image preview and readable
  filter panel.
- Removed the duplicate dataset path controls from the embedded workspace and
  moved Tags and TXT Preview into tabs.
- Replaced the component-oriented dashboard with task-oriented workflows for
  browsing, reviewing, cleanup, knowledge management, and import/export.
- Cleanup shortcuts now open the Dataset Workspace directly in the selected mode
  and scan the dataset automatically when needed.


<!-- collectigen-history:end changelog_release:v0.6.0 -->

