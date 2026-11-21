# RES-01 comparative image-workflow research

**Decision date:** 2026-08-28

**Source review date:** 2026-08-28

**Status:** Complete research decision. Downstream implementation remains owned by
the roadmap IDs named below.

## Scope and method

This review compares documented interaction patterns, not product popularity or
feature counts. Official product manuals, help centers, release pages, and license
files were checked first. No software was installed, no account was created, no
image was uploaded, no telemetry was enabled, and no Local Only path or user image
was inspected. “Not documented” means the reviewed official material did not
establish the behavior; it does not prove the product lacks it.

The comparison starts with digiKam and adds darktable, Immich, and PhotoPrism as a
small maintained set spanning desktop DAM, RAW workflow, and self-hosted media
libraries. Tagbox is the required cloud/team-DAM contrast. LocalGen is the required
on-device Stable Diffusion contrast. Obsidian, Notion, and Milanote are visual
knowledge-workspace contrasts rather than substitute image managers.

This document is decision evidence for `RES-01`, not a competing backlog. Product
names and links identify research sources only. No source code, interface, icon,
screenshot, documentation prose, brand asset, model, or template is approved for
reuse by this review.

## Executive decision

CollectiGen should keep one canonical asset and knowledge model, then expose
task-specific views over it. The strongest patterns are a two-lane duplicate
workflow, keyboard-first synchronized comparison, saved searches as live review
queues, explicit metadata merge plans, inventory-in-place by default, stable
identity across relocation, derivative lineage, and observable recoverable
background work.

Those decisions already have roadmap owners. No new roadmap ID is justified:
`DUP-01`, `ORG-01`, `EDIT-01`, `DATA-01`, `PERF-01`, `PERF-03`, `UX-01`,
`COLLAB-01`, `OFF-01`, `MOD-01`, `GEN-05`, and `GEN-06` contain the applicable
acceptance boundaries. A free-form spatial canvas is **reviewed but not planned**
before v1.0: it adds a new interaction and persistence island while the useful
parts—collections, relationships, contextual notes, drag intent, and multiple
views—fit the existing canonical workspace. It can be reconsidered only after a
concrete user problem cannot be solved by the shared gallery, list/table views,
saved queries, or typed relationships.

## Source identity and maintenance check

Every source below was reviewed on 2026-08-28. A live page without a version label
is recorded as such rather than being assigned an inferred product version.

| Product | Role in comparison | Source identity used |
| --- | --- | --- |
| digiKam | Desktop photo manager and editor; primary starting point | [digiKam manual 9.2.0](https://docs.digikam.org/en/index.html), including the requested [maintenance duplicate scan](https://docs.digikam.org/en/maintenance_tools/maintenance_duplicates.html), [Similarity View](https://docs.digikam.org/en/left_sidebar/similarity_view.html), [Search View](https://docs.digikam.org/en/left_sidebar/search_view.html), [Light Table](https://docs.digikam.org/en/light_table.html), [Versions View](https://docs.digikam.org/en/right_sidebar/versions_view.html), [Batch Queue](https://docs.digikam.org/en/menu_descriptions/menu_batchqueue.html), and [Database Settings](https://docs.digikam.org/en/setup_application/database_settings.html) |
| darktable | Desktop DAM/culling and non-destructive RAW handoff | [Current download 5.6.1](https://www.darktable.org/install/); the cited [development manual](https://docs.darktable.org/usermanual/development/en/) is explicitly unversioned development documentation, so its [culling](https://docs.darktable.org/usermanual/development/en/lighttable/lighttable-modes/culling/) behavior is evidence, not a 5.6.1 compatibility guarantee |
| Immich | Self-hosted media library and reviewed duplicate resolution | [Stable release 3.1.0](https://github.com/immich-app/immich/releases/tag/v3.1.0); [3.2.0-rc.1](https://github.com/immich-app/immich/releases/tag/v3.2.0-rc.1) was a prerelease; live docs for [duplicates](https://docs.immich.app/features/duplicates-utility/), [external libraries](https://docs.immich.app/features/libraries/), [search](https://docs.immich.app/features/searching/), [jobs](https://docs.immich.app/administration/jobs-workers/), and [integrity](https://docs.immich.app/administration/system-integrity/) |
| PhotoPrism | Self-hosted local/private library and safe-index/import contrast | Live [release notes](https://docs.photoprism.app/release-notes/) and docs for [first steps](https://docs.photoprism.app/user-guide/first-steps/), [duplicate detection](https://docs.photoprism.app/user-guide/library/duplicates/), [content settings](https://docs.photoprism.app/user-guide/settings/library/), and [search filters](https://docs.photoprism.app/user-guide/search/filters/); no product version is inferred for a live documentation page |
| Tagbox | Hosted team DAM contrast | Live [product](https://www.tagbox.io/product) and [pricing](https://www.tagbox.io/pricing) pages; no version label |
| LocalGen | On-device Stable Diffusion contrast | [LocalGen offline guide](https://www.localgen.tech/localgen/guides/offline-ai-image-generator-iphone), updated July 2026, and the [App Store listing](https://apps.apple.com/us/app/localgen-ai-art-playground/id6754815804), version 8.0.0 at review time |
| Obsidian | Local visual/structured knowledge workspace | Live help for [Bases](https://obsidian.md/help/bases), [Base views](https://obsidian.md/help/bases/views), [properties](https://obsidian.md/help/properties), [search](https://obsidian.md/help/plugins/search), and [Canvas](https://obsidian.md/canvas); no version label |
| Notion | Hosted page/database knowledge workspace | Live help for [databases](https://www.notion.com/help/intro-to-databases), [relations and rollups](https://www.notion.com/help/relations-and-rollups), [linked views](https://www.notion.com/help/notion-academy/lesson/linked-views), [offline pages](https://www.notion.com/help/use-pages-offline), and [export](https://www.notion.com/help/export-your-content); no version label |
| Milanote | Hosted spatial board contrast | Live help for [columns](https://help.milanote.com/en/articles/10478526-columns), [moving between boards](https://help.milanote.com/en/articles/491831-moving-content-between-boards), [links](https://help.milanote.com/en/articles/1722065-links), [export](https://help.milanote.com/en/articles/111395-exporting-your-work), and [lost-content recovery](https://help.milanote.com/en/articles/1887648-help-i-ve-lost-my-content); no version label |

## Product-level findings

| Product | Observed built-in interaction | Strength | Failure mode or boundary | CollectiGen disposition |
| --- | --- | --- | --- | --- |
| digiKam | Albums, tags, named live searches, similarity groups with a selectable reference, side-by-side Light Table, version trees, batch queues, and local database/index maintenance | Most complete reference for a review-oriented desktop DAM; scope and cost are visible in duplicate and maintenance workflows | A documented 100% fingerprint match is not proof of byte identity; broad indexing can be expensive; optional server database adds operational complexity | **Adopt/adapt.** Separate exact bytes, decoded pixels, and visual similarity; reuse live queues, comparison, lineage, and scoped jobs under `DUP-01`, `EDIT-01`, and `PERF-03` |
| darktable | Collection/filtering and grouping feed a culling mode with synchronized zoom/pan, keyboard navigation, fixed or dynamic counts, and an optional full-preview disk cache; edits remain non-destructive and export creates outputs | Best observed high-throughput visual comparison interaction and a clear catalog/review/edit/export boundary | Development-manual behavior is not a stable-version promise; cache use consumes disk; becoming a RAW developer would expand CollectiGen beyond its purpose | **Adopt interaction, reject scope expansion.** Put synchronized comparison and keyboard review in `DUP-01`; keep external editor handoff and derivatives in `EDIT-01` |
| Immich | ML duplicate groups suggest a keeper, permit trash/stack choices, and merge selected metadata only when one asset remains; search mixes structured facets and semantic candidates; jobs and integrity scans run in the background | Strong merge guardrail, explicit ML tradeoffs, and observable integrity work | Suggested keeper is heuristic; external-library moves can make a new asset and lose catalog-only edits; server/Postgres/ML topology is not a desktop architecture | **Adapt/reject failure.** Preview every per-field merge and preserve raw evidence; stable identity must survive relocation under `DUP-01` and `DATA-01`; reuse job/integrity concepts, not server topology |
| PhotoPrism | Index mode preserves existing names/locations; optional import copies, renames, organizes, and skips SHA1-plus-size duplicates; facets and labels support discovery | Clean distinction between safe inventory and mutating import; exact-ingest guard is independent of human duplicate review | Automatic organization and re-index/stack costs need stronger preview/recovery than the sampled workflow establishes; UI duplicate cleanup remains limited | **Adapt.** Inventory-in-place is the default; any copy/move/rename belongs to a verified, reversible `ORG-01`/`DATA-01` plan |
| Tagbox | Hosted assets can be tagged, categorized, collected, searched, viewed in tables, linked, versioned, and shared with permissions | Useful team subset, bulk metadata, table/detail, and link patterns | Cloud/team authority, subscription/access dependency, opaque AI evidence, and unverified local export/recovery conflict with local-first ownership | **Adapt UI concepts; reject cloud authority.** `COLLAB-01` may reuse explicit roles and collections without making a hosted service canonical |
| LocalGen | A model is selected and downloaded while connected; supported generation then runs on device, results can be refined by prompt iteration and saved/shared; the listing records AI Edit, model/performance/loading changes, and safety updates | Honest “offline after setup” boundary, hardware guidance, local iteration, and visible evolution of readiness problems | Model compilation, pinning, rollback, forced replacement, detailed safety behavior, and deterministic recovery are not adequately documented; listing permits unlinked analytics/diagnostics and reports no declared accessibility features | **Adapt readiness disclosure, reject opaque replacement.** `MOD-01`/`GEN-05` must identify, verify, and preserve installed models; `GEN-06` owns explicit execution/recovery and content-safety gates |
| Obsidian | Local Markdown properties feed Bases with saved table/list/card views; search and links/backlinks connect records; Canvas provides optional spatial arrangement; map view requires a plugin | Strong durable local representation, declarative views, and relationship navigation without replacing source files | Canvas arrangement is not image-catalog authority; plugins/custom views can blur built-in versus extension behavior; sync is not a backup | **Adopt local saved-view principles; defer canvas.** Keep views as queries over canonical Image/System Knowledge under `UX-01`/`DATA-01` |
| Notion | Each database item is a page with properties; the same database can have linked table/list/board/calendar/gallery/timeline/chart views, filters, sorts, groups, relations, and rollups | Clearest “one dataset, many task views” model and useful contextual item details | Hosted authority; offline support is bounded; exports can flatten or lose restorable relation semantics | **Adapt view semantics; reject lossy authority.** A CollectiGen export must round-trip stable IDs, relationships, provenance, and knowledge state under `DATA-01` |
| Milanote | Boards accept images, notes, links, columns, drag regrouping and cross-board movement with navigation context; export, undo, and trash paths exist | Good destination previews, spatial grouping, lightweight context, and reversible direct manipulation | Manual boards can become cluttered; exports may flatten structure; cloud state and spatial position are weak canonical semantics | **Adapt drag clarity; do not plan a canvas.** Use typed add/reference/move intents, continuity, and undo in shared `UX-01` components |

## Pattern decision matrix

| User problem | Observed interaction and strongest reference | Strength | Failure mode to avoid | Image/System Knowledge and local-first fit | Decision / owner |
| --- | --- | --- | --- | --- | --- |
| Inventory a library without surrendering folder ownership | PhotoPrism distinguishes index-in-place from importing/copying; digiKam catalogs local collections | Users can browse first and choose mutation later | Silent move/rename, ambiguous ownership, or catalog identity tied only to a path | File facts and raw Metadata remain evidence; a disposable index is not authority | **Adopt** inventory-in-place; mutating plans stay with `DATA-01` and `ORG-01` |
| Cull large candidate sets quickly | darktable culling uses side-by-side images, synchronized zoom/pan, keyboard navigation, and explicit cache tradeoffs; digiKam Light Table offers comparison | Answers visual questions faster than a metadata table | Destructive actions as the default, unsynchronized context, hidden cache cost | A comparison surface can show Image Knowledge, evidence, and content-safety state without changing them | **Adopt** in `DUP-01`, shared gallery, `UX-01`, and `PERF-01` |
| Distinguish exact duplicates from look-alikes | PhotoPrism prevents hash duplicates during ingest; digiKam finds fingerprint-similar groups with scoped search | Clear confidence vocabulary and bounded work | Calling a 100% perceptual fingerprint a byte-identical file; global pairwise scans without cost disclosure | Exact file identity, decoded-pixel equality, and perceptual similarity remain separate evidence types | **Adopt** in `DUP-01` |
| Choose keepers without losing useful knowledge | Immich proposes a keeper and limits metadata synchronization to a one-remaining-item case | Makes consolidation reviewable and prevents an ambiguous multi-keeper merge | Treating size/EXIF heuristic as truth, silently overwriting conflicts, discarding raw evidence | Every value needs source, scope, conflict preview, user decision, journal, and recovery | **Adapt** in `DUP-01`, `IMGK-02`, and `DATA-01` |
| Attach and edit structured context at scale | digiKam tag/Metadata tools and Tagbox bulk/table interactions combine detail and batch operations | Users can move between item-level and bounded-set work | Flattening typed ownership/provenance into comma text or broad irreversible metadata removal | Shared editor and exact selection scope preserve Image/System Knowledge authority | **Adapt** through existing `IMGK-02`, `SYSK-01`, `UX-01`, and `PERF-03` contracts |
| Return to useful subsets and pending decisions | digiKam named searches behave as live folders; Obsidian Bases and Notion linked views preserve reusable filters/sorts/groups | Saved queries become durable work queues rather than copies | Static albums drifting from source truth, stale results presented as current, or query state that mutates authority | Query definitions are convenience state over stable IDs and explicit knowledge/evidence states | **Adopt** under `UX-01`, `DATA-01`, and `PERF-01`; no new ID |
| Regroup or drag without losing context | Milanote shows board destinations and supports cross-board movement; Notion boards group one database; Obsidian Canvas arranges references | Direct manipulation can make intent and destination tangible | One gesture silently changing canonical membership, relationships, files, and display grouping | Drag must name one typed intent: display grouping, add reference, assign relation, copy, or verified move | **Adapt** under `UX-01` and the owning workflow; **defer** free-form canvas |
| Preserve edit history and use external tools | digiKam exposes parent/child versions; darktable preserves a non-destructive history and exports results | Original and derivative roles remain legible | In-place source mutation, detached outputs, or importing an editor's whole architecture | Derivatives keep parent ID, recipe/tool/model/version, validation, and linked knowledge | **Adopt** in `EDIT-01`; editing handoff remains an integration |
| Run batch and maintenance work safely | digiKam queues can run/stop; Immich workers and integrity jobs expose long-running maintenance | Large work is observable and can be bounded or resumed | UI blocking, hidden retries, partial success reported as complete, unbounded scans | Reusable jobs report phase/count/error/cancel/retry and journal only verified writes | **Adopt** in `PERF-03`, `DATA-01`, and workflow owners |
| Survive file moves, errors, and interrupted work | Immich external-library behavior is a negative example; Milanote/Notion exports illustrate recoverability limits | Negative evidence exposes where user work can disappear | Treating a moved file as a new asset, lossy exports, sync mistaken for backup | Stable IDs, stale-file guards, exact prewrite comparison, read-back, undo, and restorable export are mandatory | **Reject failure** through `DATA-01`, `ORG-01`, `COLLAB-01`, and `OFF-01` |
| Know whether local AI is actually ready | LocalGen distinguishes app/model setup from offline generation and publishes hardware guidance; digiKam discloses first-use model download; Immich exposes model/index tradeoffs | Users see network, storage, hardware, and readiness boundaries before committing | “Local” implying no prior download, no diagnostics, no model replacement, or no recovery cost | Models and results need exact identity, source/license, state, provenance, uncertainty, and recovery | **Adapt** in `MOD-01`, `GEN-05`, `GEN-06`, and `OFF-01` |
| Collaborate without making cloud state canonical | Tagbox and Notion expose roles/sharing over hosted state; Obsidian keeps local source files | Permission and shared-view concepts are useful | Hosted availability, account state, or opaque AI becoming the only authority | Shared-folder support must retain local raw evidence, stable workspace/actor IDs, conflicts, and audit fragments | **Adapt** only through `COLLAB-01`; **reject** required cloud authority |

## Complete-journey coverage audit

| Required journey dimension | Research conclusion | Existing roadmap owner |
| --- | --- | --- |
| Import and inventory | Inventory-in-place first; any relocation requires a previewed verified plan | `DATA-01`, `ORG-01` |
| Culling and comparison | Keyboard-first side-by-side review with synchronized zoom/pan and visible cache cost | `DUP-01`, `UX-01`, `PERF-01` |
| Exact and visual duplicates | Separate byte hash, decoded-pixel equality, and perceptual candidates; never reuse one confidence label | `DUP-01` |
| Tags and Metadata | Shared item/batch editor, typed ownership/provenance, exact selection scope, recovery before removal | `IMGK-02`, `SYSK-01`, `DATA-01` |
| Search, filtering, and saved views | Named live queries over canonical assets, Image/System Knowledge, evidence status, and review state | `UX-01`, `PERF-01`, `DATA-01` |
| Arrange, regroup, relate, and drag | Multiple views and typed relationships are accepted; drag must disclose whether it groups, references, relates, copies, or moves | `UX-01` plus each workflow owner; spatial canvas reviewed but not planned |
| Navigation and context | Preserve stable selection, query, scope, scroll/page, back/forward target, and typed handoff | `UX-01`, `PERF-01` |
| Batch operations | Preview exact scope, use shared background jobs, permit cancellation, and report partial outcomes honestly | `PERF-03`, `DATA-01` |
| Versions and derivatives | Original by default; every result has parent identity, ordered action/tool/model record, and validation | `EDIT-01` |
| Organization and recovery | Reversible, journaled file-family operations with collisions, stale guards, read-back, restore, and explicit permanent delete | `ORG-01`, `DATA-01` |
| Editing handoff | Integrate external editors and re-ingest verified derivatives; do not become a full RAW editor | `EDIT-01` |
| Progress and error recovery | Phase/count/progress, bounds, cancel/resume/retry, integrity state, and recovery-safe next action | `PERF-03`, `DATA-01`, `OFF-01` |
| Accessibility | Keyboard patterns are documented by digiKam/darktable; this sample does not establish dependable screen-reader coverage for any compared product | `UX-01`; CollectiGen must test its own accessible names, focus, shortcuts, and non-color meaning |
| Large-library behavior | Scope expensive comparisons, index incrementally, bound materialization, disclose disk/memory cost, and publish tested thresholds | `PERF-01`, `PERF-03` |
| Offline and privacy | Local processing must state what requires prior download, what remains machine-local, and whether diagnostics/network features exist | `OFF-01`, `MOD-01`, `GEN-05`, `GEN-06`, `COLLAB-01` |
| Export and recovery of structure | Export must preserve stable IDs, relationships, provenance, raw evidence, knowledge state, and a tested restore path | `DATA-01` |

## LocalGen boundary assessment

LocalGen is useful as a disclosure reference, not as a product-direction model.

| Required question | Official-source finding | CollectiGen consequence |
| --- | --- | --- |
| Model acquisition and compilation | The guide requires app and model download before offline use. The official listing does not specify a durable compilation contract, model pinning, checksums, rollback, or repair procedure. | `MOD-01` and `GEN-05` must show exact resource identity, download/import source, size, license, verification, compilation state, compatibility, and repair path. |
| Offline readiness | Generation is described as on-device only after app/model setup; later model downloads, updates, and sharing may use connectivity. | Never label an adapter “offline ready” until a selected model and one bounded health check pass without network access. |
| Hardware communication | The guide recommends A14-class hardware and calls out storage, memory, battery, and chip constraints; the App Store compatibility list is broader than the performance recommendation. | Separate minimum compatibility from recommended performance and measured local readiness. |
| Content safety | Version notes mention safety updates, including “Improved safety” in 8.0.0, but reviewed official material does not define categories, enforcement, override, evidence retention, or recovery. | Do not infer parity. Preserve CollectiGen's explicit content-safety controls and fail-safe presentation. |
| Editing and refinement | The guide describes prompt iteration; listing history records AI Image Edit and style/model changes. Exact edit lineage and knowledge invalidation are not documented. | Route verified outputs and edits through `GEN-06`/`EDIT-01` derivative lineage; never copy presumed facts to semantically changed pixels silently. |
| First-use responsiveness | The guide advises installing a model and making a test image before going offline; listing history records fixes for slow first generation and model-loading crashes. | Show download/compile/warm-up phases separately and make readiness testable before a creative task starts. |
| Updates and recovery | The listing shows frequent model, performance, loading, edit, and safety changes, but official recovery, rollback, model retention, and reproducible-version guidance is insufficient. | Never force replacement of a known-good local resource. Keep prior verified versions until an explicit, recoverable change is accepted. |
| Privacy and accessibility | The listing describes local prompts/images but separately says unlinked usage and diagnostic data may be collected; no supported accessibility features are declared. | “On-device generation” is narrower than “no network or telemetry.” Keep network/diagnostic controls explicit and test CollectiGen accessibility independently. |

## Licensing, attribution, and evidence limits

| Product | License/attribution boundary for this research |
| --- | --- |
| digiKam | The manual publishes a [credits and license](https://docs.digikam.org/en/credits_license.html) section. No implementation, copy, or asset reuse is approved. |
| darktable | The official site identifies the application as GPL 3.0 and the site/images under a separate CC BY-NC-SA 3.0 notice. The interaction was observed only; no code, copy, or image is reused. |
| Immich | The official repository is [AGPL-3.0](https://github.com/immich-app/immich/blob/main/LICENSE). No implementation or asset is reused. |
| PhotoPrism | The official source publishes an [AGPLv3 license with separate trademark terms](https://docs.photoprism.app/license/agpl/). No implementation, brand asset, or copy is reused. |
| Tagbox | Product/help behavior was observed. Code, interface assets, AI models, export content, and reuse terms were not evaluated; none is approved for reuse. |
| LocalGen | Product-guide and App Store behavior was observed. App code, model licenses, safety implementation, images, and brand assets were not evaluated; none is approved for reuse. |
| Obsidian | Built-in help behavior was observed separately from plugins/custom views. App, plugin, Canvas asset, and template reuse terms were not evaluated; none is approved for reuse. |
| Notion | Hosted product behavior was observed. App, template, exported-user-content, icon, and interface reuse terms were not evaluated; none is approved for reuse. |
| Milanote | Hosted product behavior was observed. App, template, board content, icon, and interface reuse terms were not evaluated; none is approved for reuse. |

- A software license does not automatically license brand assets, screenshots,
  documentation prose, user content, hosted data, or model files. Any later reuse
  requires a source-specific license and attribution review.
- AI labels, similarity scores, and suggested keepers remain attributed candidate
  evidence. They cannot become confirmed Image Knowledge, System Knowledge, or an
  unattended destructive decision.

## Roadmap reconciliation

| Accepted decision | Owner and disposition |
| --- | --- |
| Exact/pixel/perceptual duplicate lanes, scoped indexing, synchronized comparison, keeper choice, merge preview | Already required by `DUP-01`; no acceptance expansion needed |
| Recycle/restore and return-to-Ingest for discarded candidates | Already required by `ORG-01` |
| Non-destructive derivatives, original protection, editor integration, knowledge invalidation | Already required by `EDIT-01` |
| Stable identity, raw evidence, verified writes, restorable export, undo/recovery | Already required by `DATA-01` |
| Saved queries, context continuity, typed drag meaning, keyboard/accessibility, shared components | Already governed by `UX-01` and `PERF-01` |
| Bounded, cancelable, observable long-running work and exact checkpoints | Already required by `PERF-03` |
| Local/shared-folder identity, conflict review, audit fragments, no hidden offline writes | Already required by `COLLAB-01` and `OFF-01` |
| Model identity, offline readiness, hardware/storage disclosure, recovery, explicit execution | Already required by `MOD-01`, `GEN-05`, and `GEN-06` |
| Cloud DAM as canonical authority, opaque AI promotion, lossy export, path-only identity, silent model replacement | **Rejected** by the existing local-first and knowledge-authority contracts |
| Free-form spatial image canvas | **Reviewed but not planned** before v1.0; no distinct acceptance-backed user problem remains after existing shared-view work |

No new roadmap ID, parallel backlog, schema, or implementation task was created.
Hands-on evaluation remains unperformed and would require separate approval only
if a downstream implementation question cannot be answered by official sources and
synthetic CollectiGen tests.

## Local development-reference follow-up — 2026-09-01

A bounded read-only source review of the user-provided local application folders
reinforced existing roadmap owners rather than identifying another feature. A
future decision memo that relies on one of these copies must record its exact
revision or an explicit snapshot identity, inspected paths, license, and review
date; a folder name or machine path alone is not durable provenance. The copies
remain research inputs, not runtime dependencies or authority for CollectiGen's
data model, interface, vocabulary, defaults, or user data.

| Reference evidence | Useful pattern or warning | Roadmap disposition |
| --- | --- | --- |
| SwarmUI `docs/Advanced Usage.md` | Optional compilation can add substantial first-use latency before improving repeated execution. | Enrich `PERF-03` and `AI-01`: measure model/runtime load and compilation or warm-up separately from sustained throughput and warm reuse. |
| SD.Next `installer.py` | Rotating file logs plus a bounded structured in-memory ring buffer retain useful recent diagnostics without requiring an unlimited event history. | Enrich continuing `SUP-01` diagnostics: retain bounded structured fields, repetition folding, and privacy filtering. |
| OneTrainer `docs/ProjectStructure.md` and `docs/QuickStartGuide.md` | Model loading, setup, training, sampling, and saving are distinct roles; prior-run backups can be inputs while output format and precision remain separate choices. | Enrich `TRN-03`/`TRN-04`, `MOD-01`, and `PERF-03`: keep resource identity, recovery input, execution, and output policy separate. |
| kohya_ss `README.md` | Its headless mode avoids native prompts but can also imply overwrite behavior, showing that “non-interactive” is not automatically “safe.” | Enrich `TRN-03`/`TRN-04`: reject hidden native prompts and fail closed on collisions or tool modes that silently change overwrite policy. |
| TagManager-Old export profiles, review queue, merge review, and support-bundle modules | Named projections, durable deduplicated review work, review-required merge suggestions, and bounded support evidence are useful intent precedents. | Already superseded by `IMGK-03`, `IMGK-05`, `DATA-01`, and `SUP-01`; use the old application for intent archaeology and regression questions, not current architecture. |

The installed TagGUI and digiKam folders did not expose additional readable
source evidence beyond patterns already recorded here. Use current official
documentation when a later task needs versioned behavior evidence. Forge's
local folder was dominated by bundled runtime/toolchain material in this bounded
review and did not justify a roadmap change.
