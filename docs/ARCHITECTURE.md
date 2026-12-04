# Application architecture

This is the high-level map of the current application. Product priority and incomplete work live only in [ROADMAP.md](ROADMAP.md); detailed Knowledge authority, schema, and migration rules live in [KNOWLEDGE_ARCHITECTURE.md](KNOWLEDGE_ARCHITECTURE.md).

## Design boundaries

- CollectiGen is the neutral continuity layer between fragmented AI image-generation tools. Integrations translate generator, model, resource, source, and export formats into shared Image/System Knowledge contracts while preserving exact attributed originals; an adapter must not make its provider's vocabulary, availability, or workflow the application's core architecture.
- Core services expose structured requirements, effects, estimates, provenance, and recovery; Qt turns them into goal-led guidance. A page must not substitute an unexplained score or trainer-specific jargon for the concrete reason an item is blocked, recommended, or ready, and it must not hide the inspectable expert value behind the explanation.
- `core/` owns reusable storage, parsing, indexing, analysis, reconciliation, automation, migrations, recovery, and export behavior.
- `qt_app/` coordinates core services and presents decisions. A page must not invent a second schema, per-image editor, confidence scale, or file-writing path.
- `AppState` owns settings, the active `DatasetManager`, System Knowledge, review tasks, edit/move histories, duplicate index and reviewed-distinct decisions, AI evidence services, the shared resource-aware job coordinator, and the in-process event bus.
- The universal image-data editor is the only complete per-image editing surface. Dataset, Ingest, Review Center, and Knowledge references hand work to it.
- Long-running library operations reserve the shared CPU/I/O/GPU coordinator before their Qt or core worker starts. Matching work is deduplicated, GPU capacity is one, cancellation/progress uses the same job state, and visible operations remain conservatively exclusive until profiling proves safe overlap. Cold-page core preparation follows the same boundary: the shell paints a named placeholder, core-only preparation may run in the coordinator, and Qt widgets are constructed only on the interface thread after the current prepared result returns. A visible operation blocked only by safe `AUT-04` maintenance asks that coordinator to yield at a transactional checkpoint; user-authorized writes, AI work, external/page-owned jobs, and unrelated work are never preempted. Library-wide work uses bounded materialization plus restart-safe per-image/batch checkpoints or recovery manifests.
- `AUT-04` is the proactive-assistance boundary. Its event-driven path routes authoritative image/knowledge/rule events through one AppState-owned `DerivedRefreshCoordinator`, coalesces exact or broad work on the shared `PERF-03` coordinator, and transactionally rebuilds machine-local typed Dataset rows and current-rule results before refreshing Dataset, Review Center, and Dashboard state with an explicit cause. A successfully checked library publishes its exact changed images after that library becomes current; if its rebuildable v8 dependency coverage is incomplete, the coordinator escalates safely to a broad readable-library repair. Review questions are derived only from saved Image Knowledge, cached candidate findings, current diagnostic conflicts, folder context, and bounded reviewed System Knowledge relationship paths. Stable source keys plus exact content/path digests update or retire applicable pending questions while preserving resolved/dismissed history; the machine-local question cache is rebuildable, and Review Center's explicit **Recheck Questions** action invokes this same path rather than rereading external sources. Rebuildable cache schema v8 also records a complete stable-ID dependency set per image, including reviewed character-derived relationship roots. Fully attributed reviewed relationship and Tag-membership events select only intersecting images; Category Base relationship changes conservatively refresh broad because their current publisher cannot prove a complete inherited per-Tag scope. Missing coverage, incomplete payloads, identity changes, rule-wide changes, or a failed per-library dependency lookup likewise fail safely to a broad pass. Reused affected paths still invalidate Dataset attention state before Review count and Dashboard recommendation publication. If newly started visible work needs the occupied slot, the coordinator requeues its exact in-flight scope, cooperatively stops at the next safe checkpoint, and remains deferred until that visible operation releases the slot; committed batches and events received during the yield are reused on one resumed pass. Each federated library keeps its own disposable index; readable read-only data is eligible, unavailable data is held, cancellation retains committed work, and trusted fingerprints resume or no-op without touching portable authority. A failed local cache or Review projection is isolated to its owning library so other readable peers still complete and the held library can rebuild independently after recovery. The shared/read-only/unavailable and 10,000-image event/no-op matrix is proven. Review Center presents automatic queue freshness plus one explicit **Recheck Questions** maintenance action; its obsolete merge-cleanup scanner is retired, while explicit external-folder, Metadata, AI, selected-topic, and deterministic System Knowledge maintenance retain their distinct actions. Event-driven work is never a second authority path and cannot silently refresh external Metadata, force AI, confirm findings, learn generalized semantics, move files, or rewrite images, sidecars, captions, or reviewed knowledge.
- `OFF-01` is the offline-first boundary: startup and every local library, editing, search, review, automation, recovery, export, and installed-model AI path must work without network access. Internet adapters are optional acquisition paths, never authority or runtime dependencies; their cached observations remain locally usable with source/version/retrieval/staleness provenance. The shipped entry points, separate model/component pack contract, and release matrix are recorded in [OFFLINE_FIRST_AUDIT.md](OFFLINE_FIRST_AUDIT.md).
- The Learning Library is a separate instructional plane: it can explain application state and link to relevant actions, but its prose, search ranking, and optional local answers never become Image Knowledge, System Knowledge, automation rules, or permission to modify data.
- A shared library does not make a shared database authoritative. Portable image-adjacent records may be team-owned, while indexes, caches, settings, and transient job state remain per-machine; every shared write uses optimistic version checks and preserves concurrent versions for review.

## End-to-end lifecycle

```mermaid
flowchart LR
    A["Bring in images"] --> B["Preserve and understand"]
    B --> C["Tag and describe"]
    C --> D["Search, filter, and organize"]
    D --> E["Prepare training data"]
    E --> F["Local trainer adapters"]
    M["Model and resource workspace"] --> F
    F --> M
    D --> G["Edit or derive images"]
    M --> G
    F --> H["Local generation adapters"]
    M --> H
    G --> H
    H --> I["Managed results"]
    I --> B
    K["Image Knowledge, System Knowledge, provenance, jobs, and recovery"] --- B
    K --- D
    K --- E
    K --- M
    K --- G
    K --- H
```

The application owns continuity, not necessarily every specialized engine. An adapter-backed operation still uses one selection model, job/progress system, model/component inventory, provenance vocabulary, content-safety boundary, and recovery path. Results return through normal inventory and authority initialization so training, editing, and generation outputs do not become disconnected folders with lost settings or uncertain ancestry.

## Data authority and flow

```text
external TXT / embedded metadata / AI / community sources
                         |
                         v
                  attributed evidence
                         |
                    user or reviewed
                  deterministic decision
                         |
           +-------------+--------------+
           |                            |
           v                            v
per-image .tags.json             reusable System Knowledge
authoritative Image Knowledge    tags/categories/identities/rules
           |                            |
           +-------------+--------------+
                         |
                         v
              deterministic export policy
                         |
              TXT / XMP / dataset export
```

Evidence never becomes a confirmed per-image assertion merely because it is popular or high-confidence. System Knowledge may canonicalize, order, suggest, or flag facts, while `.tags.json` remains authoritative for one image. TXT captions and embedded metadata are lossy, verified projections and reviewable import sources.

`IMGK-05` makes the projection boundary stronger: Image Knowledge retains every
separately meaningful valid confirmed association, including compatible broad,
specific, component, and combined tags. Reviewed relationships may produce
bounded missing-association suggestions with explicit owner/object scope, but
do not confirm an unbounded implication closure. Training-caption policy decides
which confirmed facts to combine, omit, or order for one goal without saving
that selective projection back into the image sidecar.

## Runtime layers

| Layer | Primary owners | Responsibilities |
| --- | --- | --- |
| Application shell | `qt_main.py`, `qt_app/main_window.py`, `core/app_state.py` | Startup recovery, sequential profile migrations, update health, shared state, navigation, cached-library restoration, application events |
| Image Knowledge | `core/annotation.py`, `core/image_record.py` | Forward-compatible sidecar model, atomic JSON/TXT writes, exact raw generator metadata |
| Reconciliation and health | `core/image_knowledge_reconciliation.py`, `core/image_knowledge_completeness.py` | Preview differences, stale guards, backups, read-back, rollback, explainable completeness |
| System Knowledge | tag/category/character/pattern/conflict registries plus `core/tag_ordering.py` | Canonical names, aliases, categories, identities, ordering, rules, provenance, independent safety classifications |
| Model and resource knowledge | future `MOD-01` registry plus generation/training/source adapters | Hash-based identity, compatibility, installed locations, licenses, usage links, benchmarks, and immutable parent/derived lineage |
| Learning Library | future `LRN-01` topic store, local search index, contextual Help routing | Offline concepts, goal-led guides, examples, troubleshooting, version/source/license scope, user notes, and grounded citations; no data authority |
| Shared workspace coordination | future `COLLAB-01` workspace identity, change observation, actor/audit fragments, merge review | Per-machine caches over portable shared authority, optimistic concurrency, attributed changes, disconnection/reconnection, no last-writer-wins |
| Dataset scale | dataset manager/index/scope, shared job coordinator, background workers, `image_authority_initialization.py` | Inventory, first-scan JSON authority, exact per-image image/sidecar/rule/job checkpoints, immediately published derived rows, paging, filtering, resumable large-library work |
| Duplicate finding | `core/duplicate_finder.py`, Dataset duplicate dialog, shared gallery/job coordinator, verified Recycle Bin | Rebuildable byte/pixel/perceptual index, bounded multicore fingerprint workers, packed corroborated-band candidate routing, explained candidates, current-content reviewed-distinct decisions, explicit reference choice, and safe handoff to existing edit/organize/recycle owners |
| Review and automation | review queue, image questions, automation and merge services | Durable questions, reasons/confidence, deterministic batches, exceptions, recovery |
| Optional connected sources | source-neutral adapters, component/model acquisition, `core/application_update.py` | Explicit and cancellable retrieval, signed/hash-verified local packs, dated caches, restart-time apply/rollback, offline recovery; never required by local workflows |
| Qt workflows | Ingest, Dataset, Review Center, Knowledge, Automation, Setup | Present core behavior consistently without owning schemas |

## Storage roles

- `data/defaults/`: version-controlled shipped System Knowledge and application defaults.
- `data/user/`: private settings, reviewed overrides, additions, tasks, histories, and local System Knowledge. It is never committed.
- Named library profiles classify a root as Local Only, network/shared (SMB, DFS, or NAS), a cloud-mounted drive or desktop-synchronized folder, or removable/archive storage. These are peer collections participating in one federated image catalog, not backup relationships or merged filesystem roots. The stable-ID registry and Setup editor preserve their definitions in user settings, reject duplicate or nested roots, migrate a legacy working folder to Local Only, and temporarily keep one preferred profile mirrored through compatibility working-directory fields. That preferred ID may supply startup focus or a legacy single-root operation, but never determines which included libraries are visible. The federated catalog aggregates separate machine-local per-library indexes through stable `(library ID, relative image path)` references; shared consumers must not build page-local multi-root scans, use one shared SQLite authority, or reduce identity back to an ambiguous absolute path. The central privacy policy fails closed for unknown roles, denies Local Only-derived content to network/hosted adapters, and identifies movement that requires a separately confirmed exact boundary preview. Ingest and Dataset named-library moves are bound to that gate; later `LIB-01` slices must bind every relevant online adapter. A role selects availability checks, privacy, files-on-demand/conflict guidance, caching, reconnection, and movement policy; it never blocks an otherwise available file merely because it is cloud-managed and never changes Image Knowledge authority. Files kept available offline retain ordinary local behavior, while passive catalog work must not hydrate online-only content in bulk. Local Only is a deny-by-default privacy zone for the library's files, pixels, thumbnails, Metadata, prompts, Image Knowledge, paths, names, derived indexes, and model results; only a separately confirmed, exactly previewed export or move may cross it. Image-version backups belong to the separate machine-local `EDIT-01` backup root and never appear as a library, Ingest, Problems, recycle, or ordinary movement destination.
- `core/library_storage.py` is the provider-neutral, non-hydrating storage gate.
  For desktop-synchronized folders it recognizes Windows Offline,
  Recall-on-Open, and Recall-on-Data-Access attributes plus conservative local
  conflict-copy filenames. Per-library inventory records a per-image availability
  result before any pixel, TXT, JSON, XMP, Metadata, AI, migration, or thumbnail
  reader runs. Online-only and unavailable files may retain machine-local cached
  catalog rows but are not validated; conflict-held and read-only files may be
  read when their bytes are already local but are excluded from every managed
  writer. Transfer preview, hash preparation, execution, recovery, and Undo
  recheck the same local-presence boundary. A disconnected or partially checked
  library never queues hidden writes; reconnection uses ordinary refresh before
  write authority returns. This gate does not infer provider sync completion or
  implement `COLLAB-01` field-level/actor conflict merging.
- Named-library transfer planning uses the declared source and destination roles
  before selecting a filesystem operation. Atomic same-volume rename is limited
  to Local Only-to-Local Only movement. A Network / Shared, cloud-managed,
  removable/archive, or unsupported fail-closed endpoint always uses the shared
  journaled copy/read-back/source-removal path; a common device ID is not treated
  as proof that those storage layers have local rename durability.
- image-adjacent `.tags.json`: authoritative portable Image Knowledge.
- the first managed scan materializes a minimal `.tags.json` for an image that lacks one. Normal scans trust existing current JSON and do not reread external Metadata; source fingerprints describe the cached observation, and Setup's explicit **Refresh Metadata** action is the only library-wide re-import path.
- image-adjacent app-written `.txt`: explicit target-model/training-goal export
  produced by a recorded projection profile, never authority;
- managed embedded XMP/IPTC/PNG tag fields: portable, loss-aware backup of the
  complete confirmed tag set supported by the container, never the concise
  training caption or sole authority;
- external or subsequently changed TXT and embedded fields: exact attributed
  import evidence until reviewed;
- SQLite and other cache files: rebuildable derived indexes, never authority.
- `duplicate_fingerprints.sqlite3` is a rebuildable per-machine byte, decoded-pixel, and perceptual index. Its saved unavailable-share rows are labelled browse-only and every decision or file action revalidates current bytes. `duplicate-decisions.json` is separate durable reviewed authority, binds both stable identities and current content hashes, and is never erased during cache rebuild.
- the per-machine Dataset SQLite cache publishes each completed managed image in the same bounded transaction as its completion checkpoint. Restart trusts a row only while its image/sidecar signatures and rule/job fingerprints still match; corrupt or stale rows fail closed and rebuild from portable authority. Successful inventory removes missing/moved local rows, while an unavailable shared library preserves its last clearly labelled cached view.
- old-to-current Image Knowledge schema upgrades keep their exact per-record
  backups beside the library, but checkpoint verified completion only in the
  rebuildable per-machine Dataset index. The checkpoint binds the image and
  sidecar signatures to the target schema, refreshes the saved Dataset and
  managed-scan rows before progress advances, and is never authority. Restart
  validates retained completions without reopening their sidecar headers;
  changed or corrupt checkpoints fail closed and portable Image Knowledge is
  inspected again.
- `operation_journal.jsonl` plus content-addressed snapshots is the append-only cross-feature transaction history for automation, tag edits, and file moves. Events and snapshots are flushed and fsynced before a file-transfer mutation can proceed. Exact specialized recovery manifests remain compatibility rollback artifacts; image JSON stores only concise latest-operation/provenance references.
- Movement from Ingest or an explicit Dataset selection to a named library operates on the complete owned image family through the shared move-history service and one shared exact preview component. Same-volume no-replace rename is preferred; cross-volume, shared, cloud-synchronized, and removable destinations use temporary copy, SHA-256/read-back verification, no-replace promotion, and only then source removal. The exact plan is journaled first. Cancellation and ordinary failure roll back to the source; restart recovery rolls back when every source remains and completes forward only after verified source removal had begun. Collision and free-space preview, stale guards, recovery attention, durable history, and hash-verified undo use the same engine. Dataset keeps confirmed-data projection as a separate action. **Add Images...** uses that journaled family-transfer engine to copy or move an explicitly previewed external selection into the distinct Ingest location before ordinary preparation.
- `data/update-state/`: rebuildable local download/apply control plus the immediately previous application/data snapshot. It is never packaged as application payload or treated as Image/System Knowledge.

## Write and recovery contract

Any operation that can change many images or irreplaceable knowledge must validate before writing, preserve user-reviewed fields, use atomic replacement where possible, retain exact raw evidence, detect stale inputs, create a backup/checkpoint, verify by reading back, and report partial failure. Cross-image automatic work is restricted to reviewed deterministic rules; ambiguous conflicts remain review tasks.

The current pre-`IMGK-05` automatic SDXL Tag transform/global-ignore paths use
the operation journal whenever they change confirmed JSON. `IMGK-05` must
migrate their intent so evidence rejection, false-fact correction, bounded
fact-expansion, and training-caption suppression are separate authorities;
caption optimization must no longer prune valid confirmed facts. Conflict rules
remain diagnostic and never mutate. Optional automatic local AI writes only
unconfirmed findings plus exact completed-run identities; matching current work
skips, failed/cancelled work retries, and gallery context actions can force one-
image or selected-image reruns.

Knowledge Pack import is treated as untrusted input. Archives have bounded file counts and expanded size, reject traversal/link entries, require a recognized manifest, create a backup, resolve semantic identities, and retain local differences rather than overwriting them.

Installed AI and optional components run from explicit local pack paths. A Ready pack records its exact revision, hashes, license, adapter/runtime compatibility, and verified completion; inference must not trigger an implicit download. Online installation and offline file import use the same verification contract. When a network source or optional pack is unavailable, only its acquisition or dependent capability is unavailable, and the application exposes the cached as-of state or a focused recovery action without blocking local work.

Application replacement follows the same trust principle at a larger boundary. GitHub Releases is an optional version index; an offline-verifiable detached signature authenticates the exact release manifest, the manifest authenticates the portable ZIP and internal file inventory, and the restart helper repeats verification before replacing any application file. `core/application_migrations.py` runs before persistent registries are loaded. Its independent ledger, exact transaction snapshot, read-back, interruption recovery, and downgrade guard keep application SemVer separate from data-schema versions. Update health is recorded only after migrations and Qt window construction succeed. Details and retained-reader retirement boundaries are in [Application update and migration](UPDATE_AND_MIGRATION.md).

## Legacy boundary

The Qt migration is complete. Removed Tkinter entry points are represented only by migration audit records and historical documentation. The standalone v0.4/v0.5 maintenance scripts are also retired; one automatic startup ledger owns their supported data transformations. Current code retains narrow compatibility readers for old image schemas, root-level user data, old Knowledge Pack layouts, and `saved_rules.json`; active services use current names and formats. Last-supported inputs and retirement criteria are recorded in [Application update and migration](UPDATE_AND_MIGRATION.md), [LEGACY_CLEANUP_AUDIT.md](LEGACY_CLEANUP_AUDIT.md), and the ongoing `MIG-01` roadmap contract.
