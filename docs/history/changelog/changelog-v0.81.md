# released-changelog-wrapup-006 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="v0810-history"></a>
<!-- collectigen-history:start changelog_release:v0.81.0 -->
## v0.81.0 — 2026-08-27

- Reconciled the complete private-development Tag Encyclopedia delta before
  packaging. Four reviewed Allowed Details history records now ship as
  defaults. Six local Category label or parent refinements were held because
  they conflicted with reviewed Category contracts or stable UI lookups. The review retained newer
  semantic-audit authority over 343 stale or equal working Tag snapshots,
  rejected 90 unreviewed intake records, and preserved the canonical merge or
  retirement outcomes for 11 older reviewed spellings instead of resurrecting
  them. Four additional stale Category fields were held because they duplicated
  or contradicted newer semantic and typed-relationship authority. Exact
  hash-only exclusions keep those unchanged working copies out of
  future distribution prompts without copying their text into public defaults;
  any later edit returns for review. Promotion now preserves a shipped stable
  Tag ID when a working profile still uses an older layer-local ID. The Tag
  retirement compiler also removes compatibility redirects whose targets are
  themselves retired, while retaining both historical IDs as recoverable
  retired records. The final reviewed graph contains 13,971 live Tags and
  32,306 validated relationships, and the private distribution gate is clear.
- Corrected the 9,537-image startup regression exposed during Ingest preflight.
  A changed System Knowledge or Automation fingerprint no longer makes the
  remembered Dataset job reopen every already validated Image Knowledge
  sidecar before the app becomes practical to use. Startup restores the
  separately fingerprinted portable-authority completion from the local
  catalog and defers only stale rebuildable rule results to the existing
  cancellable, foreground-yielding coordinator; actual refresh work retains an
  exact before/after stale guard with fewer redundant sidecar reads (`BUG-122`,
  reopening the `BUG-095` / `PERF-03` live-availability gate).
  Follow-up profiling separated the remaining pre-window delay from post-paint
  CPU contention. CollectiGen now paints a responsive startup progress window
  before building application state, performs that state build off the Qt UI
  thread, keeps the shell copy to its current phase and progress, compacts and
  streamlines the versioned default-sync ledger, avoids a
  quadratic bulk relationship projection and duplicate Review-queue load,
  backgrounds startup vocabulary discovery, and gives visible startup work
  priority over low-priority derived refresh. A synthetic changed-default cold
  state build fell from about 31.2 to 14.1 seconds and a warm build to about 2.2
  seconds; the progress window remains responsive during the cold conversion.
  The same live retest exposed an additional Ingest-only full-folder readiness
  pass that reopened every Image Knowledge record after managed initialization,
  repeated optional TXT/output-health work, and issued filesystem freshness
  probes while sorting the gallery. Ingest now derives its state cache from the
  records and current-rule results already loaded by initialization, rechecks
  only paths actually changed by later batches or AI, throttles progress events,
  and performs no per-image storage probes while sorting or painting cached
  cards. Any remaining bounded read-only check is explicitly labelled
  **Checking Image Knowledge readiness** and states that it does not run AI or
  rewrite image, TXT, Metadata, or Image Knowledge files. The final live
  contention trace also found that startup eagerly constructed hidden Ingest
  and could launch the entire incoming-folder authority/AI pipeline, while lazy
  page construction had no visible state. Startup now leaves unopened pages
  unopened, first navigation paints a named page shell, manual Ingest recheck
  stays read-only, and **Prepare All Images** owns the potentially long writes
  and AI work. The shared Qt worker pool retains foreground capacity, batch UI
  updates are bounded to five per second, missing-record readiness avoids
  redundant probes, and startup vocabulary/derived refresh no longer overlap.
  The complete regression matrix passes 2,562 tests with one expected skip;
  the corrected startup/authority boundary then passes all 248 affected tests.
- Clarified Ingest's **Prepare Images** AI timing. The dialog now labels the
  displayed value as the full-scope upper bound rather than a remaining-work
  prediction, counts the selected Tag and Description passes, reports observed
  prior AI coverage, and explains the exact freshness reuse that **Force all
  scans** disables. Matching current results are still skipped by preparation.
- Repaired two repository gates exposed by the full pre-Ingest test run. The
  deterministic sanitized public-source allowlist now includes the AUT-07 Tag
  organization runtime/dialog and shared Prepare-results dialog (`BUG-138`),
  and the relationship-authority matrix now records Broader Tag discovery as a
  reader of the canonical specificity relationship (`BUG-139`). The exact
  public export/import and authority-matrix audits pass.
- Implemented and documented one layered readiness vocabulary across the roadmap, README/user
  guide, Image Knowledge architecture, and UI/data contract. Image Knowledge
  completeness, selected-profile eligibility/non-empty output, materialized
  Training Export Health, goal/dataset readiness, typed AI coverage, preferred
  resolution, and technical quality are now explicitly independent states.
  Confidence is reserved for a named evidence/automation estimate; dimensions
  never imply quality. Resolved `BUG-136`: contextual soft targets no longer
  short-circuit to score zero, simple/complex baselines are reachable, raw
  ambiguous evidence is non-actionable, ignored Descriptions are honored, and
  unresolved facts retain their calculated score under qualified shared card
  and filter labels. Selected-profile and output health remain separate.
- Clarified the planned `AI-02` preferred-resolution and resizing contract.
  Its first slice now records independent lower/upper megapixel preferences,
  rebuildable actual-pixel inspection, separate Ingest/Dataset Resolution
  filtering, and non-writing issue notifications that remain distinct from
  Image Knowledge completeness. Manual Forge-style adapter work follows only
  after that read-only slice; automatic upscale/downscale remains independently
  opt-in, off by default, and gated by verified derivative/backup recovery.
  Preferred-resolution behavior is explicitly outside the current Ingest
  manual-workflow test until `AI-02` is implemented.
- Completed a documentation-size and workflow-handoff audit. Resolved
  `BUG-137`: Ingest and Dataset **Prepare** completion now presents its existing
  bounded per-image outcomes and offers **Review Remaining Images…** only for
  the exact unresolved result scope. Saved decisions re-evaluate and shrink the
  existing editor queue; deliberate deferral stays visibly unresolved. Also
  strengthened `TRN-01`
  with actual-input compatibility, related-image split leakage, recorded
  source/license/consent uncertainty, caption compatibility, and final package
  integrity checks. Added `DOC-02` plus a governed archival contract with dry
  runs, exact payload hashes, stable-ID routing, semantic-retention reports,
  stale guards, rollback, reopen behavior, and staged cohorts. No historical
  content was moved by this documentation-only milestone.
- Started `AUT-07` with the required report-first reusable Tag family
  discovery. **Rules & Automation > Reusable values** now runs a private,
  background, cancellable scan of at most 20,000 System Knowledge Tags and
  retains at most 1,000 exact single-modifier family candidates. Canonical
  names and declared Other Names are decomposed only against stable Tag
  anchors and reviewed modifier values; the report lists every retained exact
  record/decomposition and distinguishes ready proposals from missing,
  ambiguous, excluded, or conflicting Base Tag, Allowed Details, and typed
  modifier authority. The shipped pass currently processes 14,094 Tags into
  458 candidate families (79 with at least one match ready for later review and
  379 wholly held); four ready families retain separately disclosed held
  decompositions. The report includes the required `{color} fur` / `blue fur`
  shape as a held conflict with the
  reviewed `body fur` Base. Discovery writes no System Knowledge, Image
  Knowledge, TXT, Metadata, pixels, rules, or file locations. A ready family
  can now open a second worker-owned, cancellable preview that
  revalidates the exact discovery fingerprint before enumerating every retained
  reviewed value in its typed dimension. The paged report separates exact
  existing, alias-equivalent, new/missing, excluded, active-ignore,
  tombstoned, invalid, and conflicting results; conflicting Base/modifier
  authority remains held, and identity work is capped at 20,000 current Tags
  so deduplication never becomes partial. After a separate confirmation, the
  same report can now approve one disabled, versioned single-modifier template
  in the existing layered Automation repository. Approval reruns the complete
  authority and expansion preview, rejects a changed fingerprint, preserves
  included/excluded/invalid/held value IDs and exact token order, and uses the
  repository's stale guard, backup, rollback, and semantic read-back. Repeating
  an unchanged approval is idempotent; changed approval increments the template
  version. The paged report now also provides explicit stable-ID result
  selection: only ready rows are checkable, the bulk control includes unloaded
  pages up to the 1,000-result per-run cap, and approval fingerprints and
  persists the ordered selection.
  Unknown or held selections fail before any write, and changing only the
  reviewed selection creates a new template version. A wrap-up correction now
  restores the saved ready selection when an approved family is reopened,
  discloses previously selected results that became held, preserves unknown
  nested template fields, and retains newer template formats byte-for-byte as
  read-only records while other supported templates are approved. Malformed
  template storage exposes its exact record and recovery paths instead of a
  tooltip-only hold, and cancellation language now names the atomic-save
  boundary. Saved template rows now provide a direct revalidated review path
  and a separate background, cancellable, read-only organization plan. The
  plan resolves one reviewed Category Base, derives a stable child identity
  from the parent Category plus modifier dimension, proposes or reuses that
  child, and classifies the saved selected scope as missing Tag creation,
  existing Tag movement, in-place reuse, or held review. Unique exact Category
  matches may be shown as proposed Base relationships; ambiguous Bases, label
  collisions, protected placements, stale selections, incompatible
  destinations, and collections above 10,000 Categories fail closed. Automatic
  generation and fact expansion remain off. The all-ready single-modifier plan
  can now be applied after a separate exact-count confirmation. A freshly
  revalidated background operation creates or reuses its deterministic derived
  Category, creates missing stable-ID Tags, moves eligible exact existing Tags,
  and records canonical Broader Tag plus typed Modifier Value relationships with
  reviewed provenance. The existing three-store Category Workspace transaction
  supplies stale guards, exact backups, semantic read-back, and rollback;
  durable history adds restart reconciliation and exact-byte Undo that refuses
  newer edits. Repeating the same materialized selection is a no-op, and the
  operation never changes Image Knowledge, TXT, Metadata, pixels, locations,
  projections, or policies. Multi-slot assembly, multi-dimension organization,
  projection rules, broader bulk recovery, and generation/fact expansion remain
  open in `AUT-07`.
- Completed `KM-03` after a closure audit across all eight bounded
  existing-vocabulary slices and every named **Find New Knowledge…** route. The
  final report scans 13,967 Tags and 32,295 canonical relationships with no
  effective-default, modifier-policy, related-collection, or
  training-projection integrity issue. Expected Category Base, Modifier Role,
  and Broader Tag findings remain explicit review inputs; semantic, constraint,
  and Usually Related holds remain non-promotion evidence. All `KM-03` backlog
  defects are resolved, and 105 focused discovery/reranking tests pass. Network
  evidence acquisition, runtime training-policy expansion, and generated
  vocabulary/tree work remain owned by `SRC-01`, `TRN-02`, and `AUT-07` rather
  than being hidden follow-up scope.
- Continued `KM-03` with a bounded, non-writing Category Base discovery
  handoff. **Find New Knowledge…** scans at most 10,000 Categories, retains at
  most 1,000 exact stable-ID, canonical-name, or declared-Other-Name matches,
  and **Review Category Bases…** distinguishes behavior-preserving leaf
  candidates from new-target or descendant-scope findings. The
  current shipped distribution is 39 candidates in about one second: 24 are
  behavior-preserving leaf candidates and 15 require a new-target or
  explicit descendant-scope review.
- The dedicated report shows exact evidence, before/after authority, affected
  direct members, retained Tag-specific Broader Tags, and downstream effects.
  Every row can open the exact existing Category editor with the proposal
  context visible without preselecting the target. A separate **Apply Proposed
  Base Tag…** action revalidates exact identity, direct membership, current
  authority, the selected direct-or-descendant scope, and a complete
  before/after comparison of branch Tag Base results before one final
  confirmation. New targets and descendant scope require the broader explicit
  path; stale branch membership or authority fails closed. Only then does the
  established layered, stale-safe, recoverable, read-back-verified,
  Undo-capable Category Workspace writer save the reviewed relationship.
  Discovery and application read no images and do not rewrite Image Knowledge,
  captions, TXT, Metadata, pixels, or Automation rules.
- The same bounded Category Base report now lists the 15 held candidates beside
  the 24 ready candidates, with separate **new effective target**,
  **descendant scope decision**, or combined hold reasons and exact direct /
  descendant member impact. Held rows default to **Direct members only** in the
  Category editor and expose **Direct and descendant members** when the branch
  has descendants; both choices show the exact number of branch Tags whose
  effective Base target would change. A shipped compatibility audit found 98
  canonical Category Bases, including 12
  above descendants and 110 Tags currently inheriting one of those ancestor
  Bases, so missing scope is not silently reinterpreted as direct-only.
- Continued `KM-03` with an explicit Category Base member-scope contract.
  Canonical relationships now record `direct` or `descendants`; newly chosen
  Bases default to direct members, while the Category editor exposes the
  descendant choice and its effective source. The 98 reviewed shipped records
  are migrated to 86 direct and 12 descendant scopes, preserving every prior
  effective Tag result without granting future descendants to current leaves.
  Older unscoped personal records retain their legacy
  descendant behavior until edited and are labelled for review instead of
  changing silently. Scope-only changes use the existing stale guard, backup,
  read-back, rollback, saved Undo/Redo, and Knowledge Pack paths.
- Continued `KM-03` by including the existing exact legacy Modifier Role
  inventory in **Find New Knowledge…**. The local report now counts current
  review-required candidates and routes **Review Modifier Roles…** directly to
  **Manage Relationships → Migration & History → Review Migration**. It reuses
  the existing fingerprinted **Retain Modifier Role**, **Change Family**, or
  **Keep Ordinary** decision workflow; lexical matches remain evidence and no
  Review queue, Tag category, Image Knowledge, caption, Metadata, or file is
  changed by discovery.
- Fixed `BUG-135`: the report-only default Knowledge audit now configures UTF-8
  console output before printing detailed Unicode evidence. A Windows CP1252
  regression proves the reviewed `→` before/after text prints instead of
  terminating the completed audit. The current shipped aggregate remains 57
  exact legacy modifier matches, including 32 category-backed Tags and 25 that
  require review.
- Continued `KM-03` by turning the report-only Broader Tag audit into a bounded
  local Review workflow. **Find New Knowledge…** scans at most 20,000 saved
  Tags, reports up to 1,000 exact reusable-pattern proposals without writing,
  and opens **Review Broader Tags…** before queueing. That bounded report lists
  new independently safe proposals beside exact held findings, shows the
  pattern/category evidence and downstream boundary, and queues only one
  explicitly selected ready or held row. A proposal
  requires at least 95% ranking confidence, one current exact target, the
  current source category, and a target already inside that category path;
  pattern evidence never becomes unattended semantic authority. The current
  shipped pass retains `streaked hair` → `hair` as ready, six Category-coupled
  findings and two out-of-path targets as held. Selecting a held row creates
  only its exact Review question; it does not itself change a relationship,
  Category, or Image Knowledge fact.
- Review Center shows the current/proposed canonical relationship, both
  category paths, pattern source, evidence, confidence, and downstream effects.
  Held acceptance requires a second exact impact confirmation. A
  Category-coupled finding moves the Tag Category and writes canonical
  specificity in the same stale-safe two-file semantic-relationship backup,
  read-back, rollback, and recovery transaction; a target outside the current
  Category path writes only canonical specificity and keeps the source
  Category unchanged. Rejection changes only the durable Review outcome.
  Interrupted approval verifies both Category and relationship authority when
  both were requested, and either decision reranks only related ordinary Tag
  questions without an image scan. Tag Details exposes an exact proposal
  handoff.
- The current 13,967-Tag shipped vocabulary completes this focused discovery in
  about 1.6 seconds in the deterministic aggregate gate and yields one
  independently safe proposal (`streaked hair` → `hair`). Six candidates that
  also require a category change and two whose saved target lies outside the
  source category path remain held until one is explicitly queued and reviewed;
  notably, the earlier `backlighting`/`sidelighting` audit evidence is never
  applied merely because it appears in the report. No Image Knowledge,
  captions, TXT, Metadata, raw evidence, or pixels are read or changed.
- Continued `KM-03` with a bounded, offline attributed Meaning & Usage evidence
  inbox. **Find New Knowledge…** now reports unrecorded local or explicit cached
  evidence groups without mutating the Review queue, and a separate explicit
  action queues exact stable-Tag proposals. Exact canonical names and declared
  aliases may resolve an identity; missing or ambiguous names, incomplete
  attribution, generic boilerplate, copied multi-line text, duplicate IDs, and
  observations beyond the 10,000-row pass bound remain reported exclusions;
  the inbox itself fails closed above 16 MiB.
- Review Center keeps up to 20 conflicting concise definitions for one Tag side
  by side with up to 50 supporting source/page/version details per definition,
  retrieval time, freshness, confidence, and a count/fingerprint for any
  additional observations retained in the inbox. Approval saves only the
  selected summary through the existing
  stale-safe Tag backup/read-back/rollback writer and records reviewed source
  provenance; rejection is durable and changes no System or Image Knowledge.
  Tag Details exposes a direct handoff when its exact Tag has a pending update.
- Evidence refresh supersedes only an older pending proposal for the same Tag,
  and an accepted or rejected decision reranks only that Tag's remaining
  attributed questions. Interrupted approval recovers from saved meaning
  authority; unrelated Review tasks remain unchanged. No path contacts a
  provider, scans images, or changes Image Knowledge, captions, TXT, Metadata,
  or pixels.
- Continued `KM-03` by completing related-only invalidation and deterministic
  reranking for ordinary SDXL Tag meaning reviews. Exact single/shared decisions
  and previewed safe batches now recompute only pending questions that share an
  exact name, reviewed pattern/concept/parent path, or the suggestion engine's
  bounded lexical-family anchor. Unrelated Review tasks remain byte-for-byte
  unchanged, and related groups that no longer share one interpretation fall
  back to explicit individual review instead of retaining a stale safe batch.
- Related reranking is part of the existing backup, stale-guard, semantic
  read-back, and rollback transaction. It scans the saved Review queue once,
  performs suggestion work only for matched families, and never rereads the
  image library, approves a semantic claim, or changes Image Knowledge, TXT,
  Metadata, or pixels. Focused coverage includes a 10,001-question queue.
- Resolved the final `BUG-022` Character ownership gap without restoring the
  retired per-image identity form. The tag-rooted Characters view now offers an
  optional **Review Ownership…** action only for confirmed stable Character
  identities and exact confirmed outfit or other facts. Ordinary facts retain
  their confirmation and stable Tag identity while moving between image-wide
  and exact Character-group scope; outfits retain their confirmed Tag and store
  only the typed per-image wearer relationship. One fact may have one or
  several explicit owners, and clearing every owner returns an ordinary fact to
  image-wide scope.
- Character ownership changes are staged with the universal editor's existing
  Save, Undo, Cancel, diagnostic-conflict, stale-write, and recovery behavior.
  Unrelated legacy Character contexts, stable assignment IDs, roles, unknown
  fields, raw evidence, TXT, Metadata, pixels, and reusable System Knowledge
  remain unchanged. Focused owner-scope and recovery coverage passes 91 tests;
  the full 178-view supported-1080p matrix reports no layout issues.
- Updated the last top-level regression that still named the retired
  `confirmed_tag_chips` compatibility alias. It now verifies the supported
  `tag_chips` editor surface; no legacy UI element was restored. The repository
  run passed the other 2,385 tests with one expected skip, and the corrected
  regression passes with its neighboring legacy-widget and backlog checks.
- Resolved the remaining `BUG-029` status after verifying the current explicit
  canonical-rename handoff. The behavior implemented by `51f4c44c` opens
  Dataset only when **Update All Images…** is deliberately chosen; **Not Now**
  saves the reusable rename, preserves the selected Tag Details/Tag
  Encyclopedia context, emits no Dataset or Automation navigation, and leaves
  the persistent downstream review available. This closure adds regression
  evidence and documentation only; production behavior and app version do not
  change.
- Reconciled six completed bug records with their repository history so the
  open backlog no longer falsely lists `BUG-007`, `BUG-032`, `BUG-116`,
  `BUG-119`, `BUG-120`, or `BUG-121` as unresolved. Their product fixes,
  verification, and checkpoint commits were already complete. A deterministic
  backlog audit now rejects duplicate IDs, missing or unknown open status, and
  section/status contradictions while reporting the older resolved records
  that still need explicit status migration before final `QA-02` strict mode.
- Finished the final `BUG-032` universal-editor ingress and legacy-component
  audit. Every ordinary Tag addition route and the save-time bypass guard now
  share the canonical eligibility boundary for stable identity, global and
  per-image rejection, confirmed absence, and diagnostic conflict decisions.
  The last `confirmed_tag_chips` presentation alias is removed; the retired
  Review Summary and Objects widgets remain absent while exact object-owned
  compatibility data continues to round-trip. The refreshed full Qt visual
  matrix captures all 178 expected supported-1080p states with zero reported
  layout issues.
- Resolved `BUG-134`: editing only a Category's presentation while it had a
  canonical Category Base relationship could stage compatibility-only
  `base_tag_id` / `base_tag_policy` fields. Read-back correctly removed those
  projections, so exact verification treated the valid save as drift, rolled
  the Category file back, and discarded the persisted Undo checkpoint.
  Presentation-only updates now clear represented base projections before
  signatures and snapshots while preserving the canonical relationship.
- Resolved `BUG-133` and restored the repository-wide automated gate. Stale
  schema, page-label, retired-widget, inline-alias/constraint, default/
  tombstone, reviewed-semantics, bug-protocol, and Qt-state assertions now follow
  the current canonical contracts. Knowledge Pack summaries include Consumer
  Policies, and Windows release download/update helpers use the .NET SHA-256 API
  without depending on PowerShell module discovery.
- Removed scale-path repetition in Category membership filtering, Tag palette
  search/state, chip appearance, hierarchy/conflict evaluation, verified
  relationship-store reuse, alias indexing, and Allowed Details inventory. The
  explicit boundedness sweep passes 69 tests; the final repository gate passes
  2,372 tests with one expected skip in 1,604.64 seconds. This development QA
  milestone does not change the application version or complete the broader
  `DATA-01` or final `QA-02` release gates.
- Added the current-library `KM-03` Character Source and source-qualified Other
  Name workflow to **Find New Knowledge…** and Review Center. A cancellable scan
  uses only cached **Confirmed Image Knowledge**, requires exactly one reviewed
  Character Identity and one reviewed Character Source stable-record bridge,
  and shows counts, source-library scope, and representative examples. Rows
  with an absent or ambiguous character/source, AI-only evidence, invalid
  bridges, existing authority, alias collisions, or durable decisions stay out.
- Character Source association and the canonical
  **{character} from {source}** Other Name are separate Review questions. The
  Other Name cannot be accepted before the matching source association.
  Approval revalidates the indexed evidence and typed authority, then reuses the
  existing Character editor or canonical Other Name recovery transaction;
  rejection is exact and durable. Interrupted approvals recover from current
  authority, including downstream alias-update scope, and only related pending
  questions rerank. No choice changes Image Knowledge, captions, TXT, Metadata,
  or pixels. Focused coverage includes stale authority/indexes, collisions,
  queue rollback, both link and alias recovery, 10,000 cached records, scoped
  routing, legacy inline-alias compatibility, and supported-1080p UI state.
  Those 172 focused/neighboring checks pass. A repository-wide run separately
  exposed 25 stale or unrelated failures, logged as `BUG-133` for a dedicated
  `QA-02` / `DATA-01` batch rather than weakening current authority contracts.
- Corrected two `KM-03` Character collection workflow reports. **Find New
  Knowledge…** now counts saved collection questions only in the current
  included named-library scope and distinguishes a saved-queue summary from the
  fresh scan started by **Check Character Collections…**. If a Character
  Knowledge approval succeeded before the final Review save was interrupted,
  Review Center now reports the recovered acceptance as complete; a genuinely
  unapplied decision is returned to pending review instead of receiving the
  same misleading error. Neither correction changes Image Knowledge.
- Added the current-library `KM-03` Character/outfit collection discovery
  workflow to **Find New Knowledge…** and Review Center. It reads only cached
  confirmed Image Knowledge from the included named-library scope, requires an
  exact reviewed Character Identity or Character Outfit representative, and
  ranks in-scope Appearance, Apparel, and style Tags by observation/sample
  counts, rate, baseline rate, lift, conservative confidence, source libraries,
  and representative examples. Character-only samples never absorb an outfit-
  tagged image, outfit samples remain a separate family, and ambiguous multi-
  owner rows, invalid representative roles, unresolved Tags, existing members,
  and durable rejections are kept out.
- Collection candidates remain explicit Review questions. Approval updates only
  the exact character/outfit `sdxl_tags`, `original_style_tags`, or `style_tags`
  field through the existing stale-safe backup/read-back transaction; rejection
  is an exact durable decision. Interrupted cross-store decisions recover from
  saved collection truth, accepted members removed later can return for review,
  and only related pending candidates are reranked. Discovery, preview,
  rejection, and approval never change Image Knowledge, captions, TXT,
  Metadata, or image pixels. Focused verification covers queue rollback, stale
  index and representative authority, recovery, 10,000 cached records, and the
  supported-1080p Review Center state.
- Completed the eighth and final bounded `KM-03` existing-vocabulary audit
  slice by tracing every audited relationship class through reviewed training-
  projection policy and the current caption projector. The report covers ten
  identity, semantic, constraint, modifier, organization, and collection
  classes; verifies all resolved modes against the proposal-only `KM-05`
  matrix; and preserves the distinction between 32 reviewed runtime policy
  records and the projector paths that actually affect output.
- The consequence inventory gives exact training before/after behavior for all
  67 pending relationship candidates: 39 Category Base candidates remain
  excluded from output, 25 Modifier Role candidates remain classification-only,
  and three Broader Tag candidates become eligible only for the selected named
  hierarchy policy after review. Aliases canonicalize by profile choice,
  Usually Related and collection evidence remain excluded, and contrary values
  are held rather than silently removed within the implemented owner-aware path.
- Nineteen prior training-specific holds across seven semantic-audit families
  are now visible as non-runtime evidence: 13 **Training Projection** and six
  **Training Output** decisions. All subjects resolve to canonical Tags, but
  none has an exact runtime Tag policy. The current exporter does not
  manufacture their listed candidate tokens; source-level omission or scoped
  composition still needs a reviewed goal/profile-specific `TRN-02` decision.
  The report scans no image, renders no caption, writes nothing, and identifies
  conditional entailment, modifier composition, and policy/projector handoff as
  follow-up capability gaps rather than silently promoting audit prose.
- Continued the `KM-03` report-first vocabulary audit with evidence-ranked
  Usually Related and Character Knowledge collection inputs. The canonical
  graph contains no shipped Usually Related relationship and preserves 1,532
  reviewed Related Tags non-promotion decisions. The only positive shipped
  co-occurrence input is the historical build-time compatibility
  `character.tag_associations` cache: 286 observations across 36 canonical
  characters. Every representative identity and target name resolves to one
  live stable Tag; 235 targets are under Appearance, 49 under Apparel, and two
  Pose/action spillovers are outside the collection contract.
- Fifty-nine of those aggregates across 11 characters still meet the bounded
  compatibility threshold for advisory Character identity question ranking;
  the report makes that existing consumer explicit without expanding it or
  mistaking a question rank for identity, collection, or image-fact authority.
- All 286 aggregates remain ranked evidence only. They preserve no
  representative image references, raw-cache fingerprint or capture time,
  current library scope, character-wide versus outfit-specific separation, or
  durable accepted/rejected decision; the shipped Character and Outfit
  collections also contain no existing member to reconcile. The report
  therefore proposes zero Usually Related relationship and zero collection
  member rather than converting co-occurrence into semantic authority. Every
  row records exact before/after semantics, rank within its character family,
  blockers, source-file fingerprint, and no-Image-Knowledge boundary.
- Continued the `KM-03` report-first vocabulary audit with reusable modifier
  roles, Modifier Values, and Allowed Details. Seven Category-backed reusable
  families currently supply 229 stable modifier values without any shipped
  per-Tag Modifier Role override. The legacy registry contains 100 attributed
  values: 57 match one stable Tag, 32 of those Tags already have matching
  Category authority, and 25 remain explicit review candidates—20 ordinary
  Tags plus five Category/legacy-family mismatches. The report groups them into
  Color, Material, Pattern, Size, and State evidence and gives each candidate
  exact Retain Modifier Role, Change Family, and Keep Ordinary semantics, source
  fingerprint, and no-Image-Knowledge boundary. Nothing is applied.
- The same slice verifies all 246 canonical Allowed Details records (240 active,
  six disabled lifecycle records), eight explicit no-details policies, 1,181
  exact allowed-value paths, and 1,187 reviewed Modifier Value records. Every
  allowed path has an exact composition; four conservative compositions remain
  composition-only, and all seven reviewed policy retirements resolve to six
  disabled records plus one audited replacement. Two reviewed `blue striped
  shirt` slots currently retain exact legacy-literal endpoints that resolve
  uniquely to `foundation_blue` and `foundation_striped`; they are disclosed as
  bounded compatibility rather than rewritten or misreported as a defect.
- Continued the `KM-03` report-first vocabulary audit with scoped conflict
  families. The canonical report accounts for all 50 active reviewed Contrary
  Values relationships—26 image, eight same-character, and 16 same-object
  families—covering 130 endpoints and 220 unique direct pairs with no missing
  endpoint, repeated pair, disabled authority, or active unreviewed record.
  Forty-seven come from reviewed semantic audits, two from reviewed diagnostic
  knowledge, and one from typed relationship review.
- The same slice verifies all 28 stable diagnostic-rule shims uniquely map to
  active canonical constraints with their obsolete flat member projections
  retired; 22 additional constraints remain canonical relationship families
  without separate shipped shims. Eight exact Contrary Values holds across
  seven audit families remain unapplied
  because valid coexistence requires finer owner, object, character, or time
  scope. No new constraint candidate, automatic Tag removal, or Image Knowledge
  change is proposed.
- Continued the `KM-03` report-first vocabulary audit with specificity,
  implication, and advisory relationships. The canonical report accounts for
  5,447 active Broader Tag records and 1,409 active Also Means records—7,429
  target paths—with no active Usually Related defaults, disabled/unreviewed
  semantic record, missing Tag endpoint, or ambiguous effective parent. It
  distinguishes three same-path hair-length records that deliberately retain
  both global and same-character scope and does not misclassify them as
  conflicting parents.
- The same slice preserves 3,702 exact reviewed non-promotion decisions across
  118 audit families: 149 Broader Tag holds, 1,029 Also Means holds, 1,532
  Related Tags holds, and 992 mixed relationship holds. Only three new
  review-required Broader Tag candidates remain—`backlighting` and
  `sidelighting` to `light`, plus `streaked hair` to `hair`—in two reusable
  pattern families. Each row states its exact before/after semantics and
  downstream boundary; no relationship or Image Knowledge is changed.
- Continued the `KM-03` report-first vocabulary audit with aliases and duplicate
  identities. The canonical report now publishes the same complete alias
  authority as the application and accounts for 13,967 canonical names plus
  21,069 effective Other Names across 8,151 Tags: all 35,036 normalized identity
  names have exactly one live owner. It also carries the exact reviewed reasons,
  before/after semantics, and Image Knowledge boundary for all 139 prior
  duplicate candidates—96 merged, 27 kept separate, and 16 retained under
  compatibility-only policy—without proposing or applying another merge.
- Fixed `BUG-130` in that audit: Category Base alias matching previously used the
  reviewed pre-lifecycle alias source rather than the effective canonical alias
  graph, so it missed the approved donor-name alias from **See-Through
  Clothing** to `see-through clothes`. The corrected Category Base report now
  lists 39 exact review-only candidates: 28 unchanged effective targets and 11
  proposed new targets. No Tag, Category, relationship, or Image Knowledge data
  is changed.
- Continued the `KM-03` report-first vocabulary audit with Category structure
  and Default Base SDXL Tags. The canonical default report now accounts for all
  259 shipped Categories and 98 reviewed Category Base relationships, confirms
  zero ambiguous or missing targets, and lists 39 exact stable-ID, canonical-
  name, or declared-alias candidates. Twenty-eight would only replace an
  existing derived exact-name fallback with portable reviewed authority; 11
  would establish a new effective target. Every row shows its Category path,
  total and affected direct members, descendant members, Tag-specific Broader
  Tag overrides, before/after authority, and Image Knowledge no-change boundary.
  Nothing is applied.
- Fixed the stale `KM-03` default-Knowledge audit (`BUG-129`). It now reads all
  13,967 effective shipped Tags and 32,295 canonical relationships instead of
  treating retired inline parent/implication projections as missing authority,
  preserves compatible specific Category and Broader Tag decisions, and
  refuses its obsolete direct-default `--apply` path. The non-mutating report
  reduces 32 misleading deterministic changes to seven explicit review-only
  candidates and five lower-confidence family candidates, with exact proposed
  semantics, downstream effects, and an Image Knowledge no-change boundary.
- Extended the `KM-03` **Find New Knowledge…** entry point into one explicit,
  non-mutating local report. It now shows visible counts for unknown Tag names,
  saved meaning/family questions, Tags needing organization, and Tags missing
  reusable relationship context; counts are labelled as potentially
  overlapping, and each available action opens its existing canonical Review
  Center or Tag Encyclopedia owner. Report creation waits for pending System
  Knowledge saves and still rereads no TXT, Metadata, or image bytes, contacts
  no provider, starts no job, and changes no saved data.
- Reconciled the `KM-03` / `BUG-022` shipped Character relationship audit with
  the canonical authority completed by `KM-04`. The report now resolves
  canonical aliases for role bridges and active specificity relationships for
  reviewed Broader Tags instead of treating retired inline `aliases` and
  `parent_id` projections as current truth. It also emits exact entity, status,
  candidate Tag IDs, match basis, and reason for any future bridge finding.
  The non-mutating audit again reports all 3,216 role bridges ready or linked,
  all 26 reviewed character/outfit composites valid, and zero findings without
  modifying shipped Tags, Character records, review decisions, or relationships.
- Continued `KM-03` with the first explicit **Find New Knowledge…** entry point
  in the Tag Encyclopedia. The action analyzes the already-indexed local
  vocabulary against saved System Knowledge without rereading TXT, Metadata, or
  contacting an online provider. Unknown names reuse the existing durable
  Remember Tag / Use Existing Tag / Always Ignore review; saved meaning and
  related-family ambiguity hands off to Review Center with **Needs My
  Decision**, **SDXL Tags and meanings**, and meaningful-question filters set.
  Choosing **Review Added Names Now** uses the same stable handoff. The route
  starts no background job, creates no competing editor, and keeps caption
  fragments outside the Knowledge decision view. Queue reload now preserves an
  acknowledged name's separate pending meaning question instead of treating
  permanent name recognition as semantic review (`BUG-019`).
- Removed the universal editor's remaining hidden **Objects** authoring page and
  its unreachable add/change/remove controller (`BUG-032` / `UX-01`). Existing
  object assignments and stable owner IDs still round-trip losslessly, and the
  supported **Related Tags** workflow still stages, undoes, and saves an exact
  object-owned fact through the shared ignore-restoration and Image Knowledge
  boundary. The editor no longer constructs and refreshes two hidden chip
  editors and their surrounding widget tree, removing 296 lines of dead runtime
  presentation/controller code. All 323 focused and neighboring object/editor
  tests pass. The refreshed seven-state supported-1080p matrix reports zero
  layout issues, and its Tag/Description editor captures are pixel-identical to
  the preceding visible-workflow milestone.
- Corrected the remaining visible-workflow fallout from retiring the universal
  editor's legacy **Review Summary** (`BUG-032` / `UX-01`). Routed batch Tag
  conflicts now appear inside the canonical **Review Pending** workspace rather
  than under an unshown ancestor, incoming/suppressed-finding status remains
  visible above the typed tabs, and the cross-type **Clear Confirmed Data…**
  action is reachable from the editor footer. The complete hidden Review
  Summary widget tree and its stale refresh branches are removed instead of
  being constructed for test-only compatibility. All 205 affected and
  neighboring editor/source-correction tests pass; the seven-state supported-
  1080p source-correction matrix reports zero layout issues, and its changed Tag
  and Description editor states were inspected directly.
- Hardened the completed `AUT-06` conflict-review milestone after a corrective
  concurrency, scope, workflow, legacy-UI, and performance audit (`BUG-128`).
  Batch failure and multi-image undo now restore only records this operation
  actually changed and require the expected current after-state before every
  recovery write, preserving a concurrent Image Knowledge edit. Exact handoffs
  no longer broaden a retired rule or partially scan a stale image scope, and
  footer navigation keeps the displayed finding, selection, and action target
  aligned. Dataset's unreachable legacy conflict writer and its irrelevant
  conflict-mode filters are removed. A selected-rule scan evaluates only that
  canonical rule family and bounds progress notifications; a real 10,000-call
  evaluator regression completes in 0.09 seconds on the verification host.
  All 203 affected tests, 141 neighboring authority/evaluator tests, and 43
  repository contract tests pass. Sixteen supported-1080p states report zero
  layout issues, and the changed conflict state was inspected directly.
- Completed `AUT-06` with compatible diagnostic-conflict multi-selection and
  the final ownership/scale audit. Review Center's explicit queue now supports
  Ctrl/Shift selection, collapses sibling findings to one image/rule decision,
  and enables a shared outcome only when every selected image has the same
  canonical relationship authority, accepted/active state, and writable
  Image Knowledge. One reviewed reason can accept an exception, defer, or
  reopen the complete selection through a single append-only journal operation
  with all-image stale preflight, read-back verification, guarded
  written-record rollback, and exact multi-image undo; factual correction remains a deliberate
  one-image universal-editor action. Deterministic 10,000-image queue
  control-flow runs remain bounded to 5,000 queued decisions and cancellation
  stops at the requested boundary. The final matrix audit confirms the
  one-owner contextual destinations and all five completed prerequisites. All 195 affected conflict,
  Review Center, Automation, Dataset, routing, and ownership checks pass.
  Sixteen supported-1080p states report zero layout issues, and the compatible
  selection was inspected directly.
- Continued `AUT-06` by moving concrete diagnostic-conflict decisions into
  Review Center. **Conflicts & Guided Checks…** now builds an explicit bounded,
  cancellable queue from current Image Knowledge and the same canonical rules
  authored in Rules & Automation; opening a prefilled handoff does not scan or
  write. Each finding names the exact values, subject/object ownership or
  ambiguity, scope, stable relationship ID, provenance, version, structured
  allowance, and existing exception/defer decision in the shared content-safe
  gallery. A person can correct facts in the universal editor, record a
  reasoned per-image exception, defer or reopen it, undo the last decision, or
  open the exact canonical rule. Decisions are stale-guarded, journaled,
  read-back verified Image Knowledge-only writes with rollback; Training TXT,
  Metadata, pixels, file locations, and diagnostic rules remain unchanged.
  Dataset conflict batches and inspector findings now hand exact scope to this
  Review Center owner instead of running the legacy Dataset writer. All 189
  affected conflict, Review Center, Automation, Dataset, and routing checks
  pass. Sixteen supported-1080p states report zero layout issues, and the new
  guided-conflict dialog was inspected directly. At that checkpoint,
  compatible conflict multi-selection and the final cross-workflow/scale audit
  still kept `AUT-06` open.
- Continued `AUT-06` by completing advanced diagnostic-conflict authoring.
  Rules & Automation is now the sole editor for all 50 active canonical
  conflict families, with symmetric stable-ID membership, exact image-wide,
  same-subject/character, and same-owned-object/assignment scopes, plus
  structured Any/All allowances for reviewed exception Tags, confirmed owner
  separation, and bounded subject counts. Runtime diagnostics now consume the
  same canonical authority, honor exact object ownership, retain unknown
  same-owner placement as ambiguous, and accept both migrated legacy and
  canonical per-image exception identities. Tag Details shows the effective
  scope/allowance summary and hands off to the same rule; the generic
  relationship workspace is read-only for scoped conflicts. Shipped defaults
  retain stable IDs and provenance when overridden, and saves reuse the verified
  atomic relationship transaction without changing Image Knowledge, captions,
  Metadata, or projections. All 105 focused model/evaluator/UI checks and all
  47 repository contracts pass. Fifteen supported-1080p Automation and
  contextual states report zero layout issues, and the canonical rule
  list/editor were inspected directly. Remaining
  contextual correction and guided-review outcome consolidation keeps `AUT-06`
  open.
- Continued `AUT-06` by completing the broader reusable policy/settings audit.
  Rules & Automation now exclusively stages and verifies automatic AI behavior,
  library-check startup and default subfolder scope, inward evidence intake,
  Dataset export content limits, folder-routing defaults, image-family filename
  defaults, fact expansion, and external-write protection. Setup retains models,
  components, runtime/hardware and generation parameters, storage locations,
  privacy/presentation preferences, and direct handoffs to each exact policy; its
  AI Configuration save no longer writes hidden Automation behavior. Folder
  organization is no longer edited in Setup, and a filename choice made inside
  one **Move to Library...** preview applies only to that operation instead of
  silently replacing the reusable default. Every new policy save starts no job,
  reports its no-write consequence, and restores the prior in-memory policy when
  verified settings persistence fails. All 147 Setup/responsiveness/queue checks
  and 132 affected Automation/organization/move/onboarding/preparation checks
  pass. Thirteen targeted supported-1080p Setup, Automation, and contextual
  evidence states report zero layout issues.
- Continued `AUT-06` by completing the remaining System Knowledge downstream-
  change classification layer. One path-free typed result now separates blocked
  identity work, automatic presentation/index refreshes, matching-image cleanup,
  and independent Caption, Metadata, or Organization follow-ups. Tag Details
  category/order changes, accepted Other Names, startup **Use Existing Tag**,
  Review Center alias decisions, duplicate merges, and Category Workspace saves
  retain exact stable Tag scope in the rebuildable Dashboard state; no image
  paths or evidence are stored. Each affected workflow reports what remains
  current, what refreshed automatically, and which optional Dashboard actions
  remain. **Review Organization...** now opens a read-only Dataset audit over
  only the re-resolved saved scope and clears only the reviewed notice revision.
  System Knowledge saves still do not rewrite Image Knowledge, Training TXT,
  Metadata, source images, or file locations. Advanced diagnostic-conflict
  authoring and remaining non-identity contextual correction consolidation
  remain open. The
  startup alias transaction now verifies its canonical relationship after
  reloading that authority, avoiding a false failure after a valid save. Final
  selected gates pass 173 Knowledge/Category checks, 106 downstream/Dashboard/
  ownership/Review/startup checks, and all 47 repository contracts. Thirteen
  supported-1080p smoke/design-language captures report zero layout issues, and
  the Knowledge workspace plus longest combined Dashboard notice were inspected.
- Expanded the pre-beta `QA-02` plan with a validated readiness inventory for
  every unchecked roadmap parent and ongoing-contract release slice, bounded
  integration rehearsals before the final gate, a repository-wide code-informed
  defect audit, a guarded legacy cleanup re-audit, and one consolidated
  cross-page workflow/layout review. The gate now explicitly covers local crash
  diagnostics without telemetry, an owner-approved public-beta support route,
  exact platform and restore matrices, and machine-validated bug status so
  resolved candidates cannot remain ambiguous open blockers. `UX-01`, the bug
  backlog protocol, and the legacy cleanup record now carry the corresponding
  evidence and preservation boundaries. This is planning and release-gate
  clarification only; no application behavior or version changed.
- Completed the remaining protected paired source-correction meanings for
  `AUT-06`. A false Training TXT Description now removes the exact confirmed
  sentence and records it as **Not on This Image** without discarding its raw
  evidence. App-managed `XMP:Subject` Tags and `XMP:Description` Descriptions
  offer the same explicit paired choice through the existing Dataset-owned
  preview, including the current-Ingest one-shot handoff. Managed Metadata is
  staged on a same-format image and verified for unchanged pixels, unrelated
  Metadata, and raw generator payloads. Both authorities receive independent
  stale guards, exact verified backups, one append-only operation, semantic
  read-back, combined failure/interruption recovery, and newer-target-safe
  restore. Description previews recover interrupted paired work before staging,
  and both source writers recheck the paired Image Knowledge result after the
  external replacement so a late editor save is preserved and cannot be
  reported as a completed transaction. Source-only removal and the separate Tag
  training exclusion remain independent choices.
- Started the `AUT-06` explicit source-correction transaction with a bounded
  reusable core for removing one exact SDXL Tag from an adjacent Training TXT.
  Preview freezes the image, source value, TXT bytes, current Image Knowledge
  consequence, external-write policy, backup choice, and privacy confirmation;
  apply uses verified protection, stale guards, atomic read-back, an append-only
  journal, and exact newer-file-safe restore without changing Image Knowledge.
  In-place editing is limited to unambiguous tag-list TXT so unrelated bytes and
  formatting remain intact; mixed prose/ambiguous TXT is held for a future
  profile-regeneration preview. Dataset now owns the compact exact-value
  protection, before/after, consequence, result, and immediate verified-restore
  dialogs behind stable `dataset.source_correction.preview` routing. The shared
  universal editor exposes **Remove from Training TXT…** for one selected
  confirmed or pending Tag only when that Tag is present in the current live
  TXT evidence. Dataset-hosted editors use the strict current-Dataset route;
  Ingest now offers the same action only for an image in its current inventory
  and grants one synchronous, in-memory authorization to the Dataset-owned
  modal. Dataset rechecks that exact Ingest ownership after preview, never adds
  the image to the current Dataset, rejects saved/expired/changed scopes, and
  returns to a freshly inspected Ingest Tag Manager afterward. Descriptions and
  managed Metadata fields remain open.
  The next continuation makes **Keep the fact but omit it from training**
  actionable in the existing Dataset **Build training captions** destination.
  It freezes one confirmed image/Tag, saves only that image's versioned
  `export_excluded` projection decision through the existing stale-safe Image
  Knowledge recovery service, and keeps the confirmed fact, current TXT,
  Metadata, image pixels, and reusable rules unchanged. The same in-place
  control reverses the exclusion, and an Ingest-origin handoff remains in
  Dataset until explicit return to a freshly inspected Ingest editor; live
  contextual ownership is rechecked before and after confirmation. Dataset
  export and editor shortcuts stay disabled for that outside-Dataset path, and
  navigating away abandons the consumed one-shot authority.
  The paired **The fact is false for this image** choice is now available from
  the same frozen review when verified external-write protection is enabled.
  One recoverable transaction removes the exact Training TXT value, removes
  every confirmed-present spelling of that same reviewed stable Tag identity,
  records the image-level `confirmed_absent` decision, and preserves raw source
  evidence, unrelated facts and owner/group placement, descriptions, Metadata,
  pixels, and reusable rules. Both authorities are stale-checked, backed up,
  journaled, written atomically with semantic read-back, restored together on
  failure, and recovered conservatively after interruption; a newer TXT or
  Image Knowledge record holds restore before either target is changed. The
  result dialog offers one combined immediate restore. Because an unprotected
  two-file write cannot be crash-safe, this paired choice stays unavailable
  while external-write protection is Off; source-only correction and the
  separate internal training exclusion retain their existing availability.
  The next source-only continuation adds exact Plain Language Description
  removal for a structurally proven app-owned Training TXT projection or one
  whole-file description, and exact app-managed `XMP:Subject` Tag or
  `XMP:Description` Description removal from the image container. The universal
  editor presents Training TXT and Metadata as independent actions for one
  selected live value, including combined-provenance findings, and preserves
  the Tag Manager versus Descriptions workspace across the one-shot Ingest
  handoff. Managed Metadata correction rewrites a same-format staged image,
  verifies decoded pixels, the exact target field, every unrelated Metadata
  field, and the unchanged Image Knowledge fingerprint before replacement,
  then provides exact backup, journal, interruption recovery, and newer-image-
  safe restore. Parsed aggregates, non-managed fields, raw generator payloads,
  Image Knowledge, and global rules are never correction targets. Ambiguous or
  duplicate prose, mixed external TXT, and unsupported Metadata fields remain
  held. Paired false-description and paired managed-Metadata/Image-Knowledge
  meanings remain open. All 187 affected source-correction, managed-Metadata,
  universal-editor, and editor-polish checks pass with one expected Windows
  symbolic-link capability skip; all 114 neighboring external-write,
  Metadata-backup, Training TXT export, Image Knowledge recovery, Automation
  ownership, and Ingest-freshness checks pass. The seven-view supported-1080p
  gate reports zero layout issues, and direct inspection prompted a corrected
  default Tag Manager splitter allocation so both source-action rows remain
  fully visible. All 47 repository contracts pass after adding the new core
  module to the deterministic public-source inventory. Application version
  remains 0.80.14 for this unreleased partial milestone.
  The combined restore now records its inverse direction before either file
  changes, so a fresh preview can finish an interrupted restore without
  guessing or overwriting newer authority. All 141 direct source-correction,
  Image Knowledge recovery/decision,
  projection, export-profile, and UI checks pass with one expected Windows
  symbolic-link capability skip; all 64 neighboring external-write, Training
  TXT export, Metadata backup, Automation ownership, and Ingest-freshness checks
  pass. The two-view supported-1080p paired preview/result gate reports zero
  layout issues and was inspected directly, while all 47 repository contracts
  pass. Application version remains 0.80.14 for this unreleased partial
  milestone.
  The projection-exclusion continuation passes all 53 direct source-correction,
  projection, route, and recovery checks with one expected Windows symbolic-link
  skip, plus all 298 broader affected recovery, export-profile, Dataset,
  ownership, protected-preview, and editor-polish checks with the same skip.
  Its five-view supported-1080p Dataset projection gate reports zero layout
  issues, direct inspection confirms the exact decision remains compact, and
  all 47 roadmap/public-source/documentation/encoding/version contracts pass.
  Pre-commit hardening preserves a UTF-8 BOM while keeping the first Tag exactly
  correctable. A typed external-write decision freezes policy, backup, and
  privacy scope; shared verified byte/JSON primitives now back the correction
  and are compatibly reused by Training TXT export, Metadata backup, and
  protected organization writes. Plans distinguish source-only removal, paired
  false-fact correction, and projection exclusion, including warnings that a
  still-valid fact may return on export and an app-owned projection will become
  out of date. The contract now has one AUT-06 ownership/completion matrix
  rather than another roadmap or job surface. The committed core passed all
  194 affected tests with one expected Windows symbolic-link capability skip;
  the visible Dataset UI checkpoint passed all 93 focused correction, editor-
  queue, ownership, backup-policy, Training TXT export, Metadata backup, and
  Ingest-editor checks with the same expected skip. Its Ingest continuation
  adds direct one-shot, stale-during-preview, shell-route, current-editor, and
  fresh-return regressions; all 79 focused correction, authority, routing,
  protection, export, backup, and Ingest checks pass with one expected Windows
  symbolic-link capability skip, and all 121 broader editor-polish checks pass.
  The separately open `BUG-092` strict large-editor timing check again exceeded
  its 0.200-second ceiling under current host load; this continuation does not
  touch its chip/identity refresh path. The earlier broader editor-polish
  run passed 120 checks; its sole synthetic-dialog compatibility failure passed
  after correction, as did all 32 version, encoding, roadmap, and deterministic
  public-source contracts. Two bounded dark-theme long-path captures fit at
  900×760 and 780×440 with no reported layout issue.
  The public-source export carries both new core modules and the new Dataset
  dialog. Application version remains 0.80.14 for this unreleased partial
  milestone.
- Continued the `AUT-06` System Knowledge dependency classification for
  Category Details. Changes to a Category Base Tag, a name-derived Base Tag,
  or the reusable-value-family role now compare the effective before/after
  policy for member Tags and refresh only indexed images using Tags whose
  dependency actually changed. Empty and presentation-only category edits
  create no derived refresh, while saved Undo and Redo retain the exact Tag and
  canonical relationship scope. A 20,000-Tag regression keeps the synchronous
  impact classification bounded. Application version remains 0.80.14 for this
  unreleased partial milestone.
- Continued the `AUT-06` System Knowledge dependency classification for
  relationship and reusable-policy saves. Direct Allowed Details edits,
  compatibility batches and undo, and existing-Tag Modifier Value composition
  saves now publish complete stable Tag/relationship scope to the shared derived
  refresh coordinator instead of causing an unnecessary full-library refresh.
  Newly created Tags and the mixed Manage Relationships workspace retain the
  conservative broad fallback when a complete prior consumer scope cannot be
  proven. These rebuildable result refreshes remain automatic and create no
  redundant Dashboard job. A stale modifier-policy test now follows the current
  Tag schema constant instead of hard-coding schema 10. Application version
  remains 0.80.14 for this unreleased partial milestone.
- Extended the `AUT-06` downstream projection classification to inherited order
  changes. Moving an SDXL Tag between Categories, or changing Category structure
  in a way that changes surviving Tags' effective output order, now publishes
  the same exact stable-ID Caption/Metadata follow-up as a direct caption-order
  edit. Category changes with no affected live Tags, relationship-only edits,
  removals, and changes that leave effective order unchanged do not create a
  redundant projection notice. Application version remains 0.80.14 for this
  unreleased partial milestone.
- Continued `AUT-06` with the first non-identity persistent downstream-update
  lifecycle. A saved category or SDXL Tag caption-order change now records the
  exact affected stable Tag IDs, changed category IDs, optional Caption and
  Metadata jobs, and an aggregate saved-index count in the rebuildable
  downstream cache without storing image paths or evidence. Dashboard combines
  this work with any alias cleanup under one **Review Downstream Updates...**
  status, then routes each choice to Dataset's existing TXT or managed Metadata
  preview by re-resolving only the saved stable-Tag scope in the current
  included libraries. Missing identities and stale scopes refuse to broaden;
  cancellation, unsupported or partial results, failures, and newer Knowledge
  revisions retain the notice, while a fully verified current result clears
  only its own target. The production autosave path now publishes the saved
  impact it previously discarded, and the unused immediate action signals were
  removed instead of retaining a second workflow. Application version remains
  0.80.14 for this unreleased partial milestone.
- Continued `AUT-06` with a provenance-bound explicit external-evidence scale
  gate and the workflow correction it exposed. The established large-library
  profiler now exercises the production planner, authority initializer,
  append-only resume checkpoints, and exact result taxonomy through an
  interrupted/resumed changed-only Metadata import, an unchanged warm pass,
  and a deliberate reread-all pass. Already-current changed-only rows remain in
  the frozen scope and reused totals but no longer reopen Image Knowledge or
  append no-work checkpoints. At 10,000 synthetic images, the final run planned
  the warm pass in 11.035 seconds and executed it in 0.089 seconds with 10,000
  reused rows, zero source reads, and zero sidecar writes, down from the
  206.973-second no-work execution exposed by the initial gate. Cold restart
  recovered exactly 5,000 durable checkpoints; deliberate reread-all processed
  and classified all 10,000 Metadata records, reported all 10,000 as unchanged,
  and preserved every sidecar timestamp. The unique passing report is
  `logs/scale_profiles/aut06-evidence-20260823T000832959029Z-33516-540d58de.json`.
  All 243 affected evidence-authority, Ingest, Dataset, automation, storage,
  profiler, and recovery tests and all 47 version/source/roadmap contracts pass.
  Application version remains 0.80.14 for this unreleased partial milestone.
- Continued `AUT-06` by completing the explicit external-evidence import result
  taxonomy in the shared Ingest/Dataset path. Each successfully processed image
  now contributes exact reread-image/source, unchanged no-op, known Tag, unknown
  Tag, ambiguous value, conflicted value, Description, and rule-suppressed
  counts; held rows and failures remain separate, while resumed work contributes
  its persisted prior outcomes exactly once. Ingest and Dataset use one shared
  summary contract and show a bounded completion dialog with reused, reread,
  recovered, unchanged, reviewable, skipped, and failed outcomes plus the
  unchanged authority boundary. Per-image result metadata is written only after
  verified Image Knowledge and Dataset-cache completion, and the resumable-job
  contract version now refuses earlier checkpoints that cannot supply exact
  outcomes. No finding becomes confirmed and no TXT, Metadata, or image file is
  written. All 234 affected evidence-authority, Ingest, Dataset, storage,
  automation, preparation, federated-library, and recovery tests and all 47
  version/source/roadmap contracts pass. The directly inspected seven-view
  dark supported-1080p ownership/import/result gate reports zero layout issues.
  The cold/warm 10,000-image gate remains open. Application version remains
  0.80.14 for this unreleased partial milestone.
- Continued `AUT-06` by making explicit Ingest and Dataset external-evidence
  imports durably resumable across cancellation and application restarts. The
  shared preview now binds the exact ready image paths, selected TXT/Metadata
  sources, reread mode, and active automation-rule fingerprint to one
  append-only job, then shows verified completed checkpoints and remaining
  source reads with an explicit **Resume External Evidence** action. Each
  completed image records a source-aware image/TXT/Image Knowledge fingerprint;
  changed inputs or rules invalidate reuse, while unselected TXT changes do not
  invalidate a Metadata-only job. Ingest and federated Dataset workers skip
  only verified current checkpoints, extend the same operation across included
  libraries, retain cancelled or interrupted progress, and close completed or
  failed operations without allowing an older cancelled job to reappear. No AI
  or outward file write was added. Complete result taxonomy and the cold/warm
  10,000-image gate remain open. All 196 affected evidence-authority, Ingest,
  Dataset, storage, automation, preparation, federated-library, and recovery
  tests and all 19 version/source/roadmap contracts pass. The directly inspected
  six-view dark supported-1080p ownership/import gate reports zero layout
  issues. Application version remains 0.80.14 for this unreleased partial
  milestone.
- Continued `AUT-06` by adding Ingest's persistent **Import External
  Evidence...** action through the same exact preview and authority initializer
  already used by Dataset. Ingest now freezes selected images, its current
  state/content filter, one folder inside the configured Ingest inventory, or
  every incoming image; keeps TXT and Metadata independently selectable; and
  defaults to missing/changed sources with deliberate reread-all available.
  Preview availability and accepted-plan freshness checks run in the existing
  background operation lane, hold unavailable/read-only/conflicted rows, and
  refuse changed scope before any evidence read. The accepted job runs no AI,
  writes no TXT, Metadata, or image files, keeps confirmed facts unchanged, and
  refreshes the gallery through the normal Ingest completion path. The shared
  dialog no longer depends on Dataset internals, and the unused legacy Ingest
  evidence-import implementation was removed instead of retaining a second
  reader. Durable cross-restart job fingerprint/resume presentation, complete
  result taxonomy, and the cold/warm 10,000-image gate remain open. All 201
  affected evidence-authority, Ingest, Dataset, storage, automation, and
  preparation tests pass. The six-view dark ownership/import gate and seven-page
  supported-1080p smoke gate report zero layout issues; the new Ingest dialog
  and header captures were inspected directly. Application version remains
  0.80.14 for this unreleased partial milestone.
- Continued `AUT-06` by replacing Dataset's whole-library external-evidence
  confirmation with a bounded exact preview. **Library Actions > Import
  External Evidence...** now freezes selected images, the current Dataset
  filter, one folder, one named library, or all included libraries; separates
  adjacent TXT from embedded Metadata; and defaults to missing/changed sources
  while retaining a deliberate re-read-all mode. The background preview shows
  exact image count, expected source reads and cache reuse, held rows, competing
  work, and the evidence-only authority boundary. Stale scope or newly held
  storage refuses to broaden or start. Accepted ready paths reuse the existing
  authority initializer, cache checkpoints, global progress/cancellation, and
  duplicate-job coordinator while suppressing unrelated automatic AI and
  whole-library analysis; an exact reread no-op does not rewrite Image
  Knowledge. The Ingest contextual entry, durable cross-restart job
  fingerprint/resume evidence, complete result taxonomy, and 10,000-image scale
  gate remain open. All 327 affected evidence-authority, Dataset, Setup,
  federated-library, refresh/recovery, and ownership tests and all 48 repository
  contracts pass. The directly inspected five-view dark supported-1080p gate
  reports zero layout issues. Application version remains 0.80.14 for this
  unreleased partial milestone.
- Continued `AUT-06` by moving the reusable automatic TXT/Metadata intake
  default from Setup into **Rules & Automation > Automation settings > External
  evidence intake**. The verified save is staged independently from AI behavior;
  enabling it reuses the existing current-library background refresh and never
  creates an Automation-owned import job. Setup's **Scanning & Import** section
  now keeps only its subfolder scan default plus an exact policy handoff, and
  its Maintenance page no longer owns the operational refresh. Dataset's
  **Library Actions > Import External Evidence...** preserves that deliberate
  whole-included-library reread with its existing confirmation, evidence-only
  authority, progress, and cancellation path. Broader selected-image,
  current-filter, folder, named-library, resume, and 10,000-image import scope
  remains open under `AUT-06`. All 279 affected Automation, Setup, onboarding,
  first-scan authority, derived-refresh, federated-library, and Ingest tests
  pass. The directly inspected four-view dark supported-1080p ownership gate
  reports zero layout issues. Application version remains 0.80.14 for this
  unreleased partial milestone.
- Continued `AUT-06` by moving reusable automatic AI behavior out of Setup and
  into **Rules & Automation > Automation settings**. The canonical surface now
  stages optional review/analyze/maximum presets, shows the resulting behavior,
  and saves contextual AI defaults, post-library-check generation, safe Tag
  confirmation, preparation confidence/votes, Description preparation, and AI
  suggestion thresholds without starting a job. Setup retains installed model,
  runtime, hardware, and generation-parameter prerequisites and provides one
  exact **Open Automatic Behavior...** handoff instead of duplicate policy
  controls. Verified saves refresh already-loaded preparation defaults; failed
  writes restore the prior active policy while keeping pending controls visible,
  and later Setup model saves cannot restore stale behavior. All 253 affected
  Automation, Setup, preparation, onboarding, shared AI-dialog, and authority
  tests pass. The directly inspected two-view dark supported-1080p ownership
  gate reports zero layout issues. Application version remains 0.80.14 for this
  unreleased partial milestone.
- Continued `AUT-06` by adopting the Automation-owned **Back up originals
  before external writes** policy for organization moves. Ingest and Dataset
  now resolve **Always**, **Ask**, or **Off** before their shared **Move to
  Library...** preview, and Dataset's single-image **Reorganize Image...** route
  uses that same plan instead of a direct file move. Protected jobs freeze the
  exact complete image families, destination and naming policy, conservative
  required/available space, shared-policy fingerprint, and Local Only
  consequences; every original image, Image Knowledge sidecar, adjacent
  Training TXT, and supported sidecar is copied and read-back verified before
  the first optional projection or move. Copy, policy, privacy, space, stale,
  or protection-journal setup failure stops before the first destination
  mutation. **Off**
  creates no protected copy but retains stale guards, verified transfer,
  operation journaling, and newer-target-safe Undo. Ingest's optional
  synchronization uses operation-local rollback inside the already protected
  move instead of creating a redundant durable projection backup. Problems
  transfers remain with their separately planned recovery/recycle lifecycle.
  All 50 focused protection/move/storage tests and the broader 430-test affected
  page and workflow run pass. The directly inspected two-view dark
  supported-1080p protection/exact-plan gate reports zero layout issues.
  Application version remains 0.80.14 for this unreleased partial milestone.
- Fixed `BUG-127` in Dataset. **Browse library** and **Focused review** now
  top-pack their search, filter, and batch-review controls instead of inheriting
  the preferred height of the two full-page Dataset workflows. Spare height
  belongs to the attached image gallery, with paging kept visible below it;
  **Correct image facts** and **Build training captions** still regain the full
  content area when selected. All 344 affected Dataset/UI tests and all 48
  repository contract tests pass. The focused compact/full geometry regression,
  two directly inspected dark supported-1080p compact-workflow captures, and a
  neighboring full-workflow capture report zero layout issues. Application
  version remains 0.80.14 for this unreleased partial milestone.
- Fixed `BUG-126` in the `AUT-06` rule-authoring surface. The editable Rules
  table now supports Ctrl/Shift multi-selection, shows the exact selected count
  and authority, keeps **Edit** single-record, and deletes one compatible
  selection after one count-specific confirmation. My rules and selected
  built-in-rule disables share one stale-guarded, backed-up, read-back-verified
  Automation save; System Knowledge projection rules use their own verified
  batch. Mixed authorities are held without partial application, filtering
  narrows selection to visible rows while preserving the query, and Image
  Knowledge, Training TXT, Metadata, image files, and diagnostic conflict
  definitions remain unchanged. All 202
  affected behavior tests, all 48 repository contract tests, and the targeted
  dark supported-1080p capture pass. Application version remains 0.80.14 for
  this unreleased partial milestone.
- Continued `AUT-06` by making Dataset's separate **Back Up Tags to Metadata**
  workflow the second consumer of the Automation-owned external-write
  protection policy. The action no longer enters the generic TXT/Metadata sync
  preview: it resolves **Always**, **Ask**, or **Off** before reading targets,
  then shows one frozen Metadata-only plan for `XMP:Subject` and
  `XMP:Description` with changed, current, unsupported, missing-authority, and
  blocked images in visible gallery order. Protected work verifies every source
  image and Image Knowledge backup before the first XMP write; Off retains a
  temporary failure rollback without creating a durable restore. Apply rechecks
  the shared policy, exact scope, image, sidecar, privacy boundary, and free
  space; preserves generator data, standard Metadata, confirmed Image Knowledge,
  adjacent TXT, and no-op timestamps; and keeps cancellation results inspectable
  per image. The creating Dataset workflow can restore only the matching frozen
  scope and refuses the complete restore when any image or projection state is
  newer. Organization writes, the broader downstream-update lifecycle, and
  cold/warm 10,000-image evidence remain open. All 85 focused tests, the 48-test
  repository contract gate, and the three-view supported-1080p visual gate pass;
  application version remains 0.80.14 for this unreleased partial milestone.
- Reopened independent `BUG-092` during the Metadata gate. The affected 342-test
  run first passed the unchanged large-editor action benchmark, but a later
  neighboring run and two exact fresh-process retries exceeded its strict
  0.200-second ceiling at 0.2033, 0.3000, and 0.3310 seconds. The Metadata slice
  does not touch that editor/identity path and all of its own gates remain green;
  `UX-01` / `DATA-01` now owns separating host timer/load variance from an actual
  chip-refresh regression without weakening the threshold.
- Continued `AUT-06` by completing the deliberate adjacent-versus-separate
  Training TXT destination and the first consumer of one Automation-owned
  **Back up originals before external writes** policy. Adjacent same-stem TXT
  is the default; the separate mirrored tree and manifest remain an explicit
  alternative, and both use the same profile renderer, aggregate planner,
  background apply path, stale guards, and plan-scoped recovery contract.
  Rules & Automation now owns **Always (recommended)**, **Ask for each
  operation**, and **Off** plus one approved backup folder outside every named
  image library. Protected writes verify every replacement backup before the
  first target changes; Off repeats that the new write creates no recovery while
  leaving earlier protected operations restorable.
  Plans disclose the exact TXT and backup privacy boundary, require a second
  confirmation for a Local Only crossing, refuse a changed shared policy after
  preview, and restore only the exact frozen adjacent target set while holding
  all newer output. The retired hidden **Update Caption Order** worker no longer
  duplicates adjacent TXT generation; profile ordering is applied by **Export
  Training TXT**. Focused fault coverage and two supported-1080p destination /
  protected-plan views pass. Cold/warm 10,000-image evidence and adoption of the
  same policy by other outward-write workflows remain open under `AUT-06`;
  application version remains 0.80.14 for this unreleased partial milestone.
- Continued `AUT-06` with a recoverable separate-folder Training TXT export
  lifecycle in Dataset. After profile selection and an explicit dedicated
  destination, a cancellable background pass previews the complete frozen
  scope and discloses exact create, replace, already-current, rating-excluded,
  empty, collision, and failed results plus required and available space.
  Accepted exports recheck Image Knowledge, profile, targets, manifest, and
  free space; verify every replacement backup before writing; preserve
  unchanged TXT and manifest timestamps; journal durable per-file outcomes;
  and keep verified partial results on cancellation. Reopening the same export
  folder exposes exact restore, including interrupted operations, and refuses
  to overwrite newer output. The destination cannot overlap an image library,
  so that slice never replaces adjacent source TXT. It deliberately deferred
  the adjacent choice and shared cross-workflow protection policy completed by
  the newer `AUT-06` entry above; application version remains 0.80.14 for this
  unreleased partial milestone.
- Moved the bounded `AUT-06` automatic training-caption rule diagnostic out of
  **Rules & Automation** and into Dataset's **Build training captions**
  workflow. The canonical `dataset.training_captions.preview` destination
  freezes the current filter, explicit selection, writable-library scope, or
  exact saved paths without starting work; stale and unsupported scopes are
  refused instead of broadened. Its explicit background preview is protected,
  paged, filterable, cancellation- and shutdown-safe, reports partial read
  failures, and is discarded after Dataset, System Knowledge, or reusable-rule
  authority changes. **Review Exact Training TXT Export…** passes the same
  frozen paths to the existing profile-aware export dialog, which recomputes
  current authority. Saved `review_changes` and `training_captions.preview`
  routes redirect at the shell without constructing Automation. The retired
  Automation preview's unconsumed per-rule choices and disabled apply path are
  removed; rule authoring and historical recovery remain. Full aggregate TXT
  preview, destination/write recovery, large-scope progress, and scale gates
  remain open under `AUT-06`. Application version remains 0.80.14 because this
  is another unreleased partial milestone, not a distributable checkpoint.
- Moved `AUT-06` deterministic **System Knowledge maintenance** out of
  **Rules & Automation** and into Tag Encyclopedia's **Knowledge Actions >
  Review Safe Fixes…** destination. The non-mutating scan and explicit checked
  review now fingerprint System Knowledge, discovery intake, and the shipped
  review authorities; stale reports are discarded. Checked application uses a
  read-back-verified two-store recovery transaction, navigation and competing
  Knowledge writes remain locked until it finishes, and app shutdown drains
  the operation instead of abandoning its worker. The canonical destination is
  now
  `knowledge.system_knowledge.safe_fixes`; saved Automation routes redirect
  safely without opening Rules & Automation or starting work, and the in-page
  return restores the originating query, related-concepts mode, review view,
  and stable selection. Image Knowledge, captions, TXT, Metadata, raw evidence,
  and image files remain unchanged. Application version remains 0.80.14 because
  this is an unreleased partial `AUT-06` milestone, not a distributable
  checkpoint.
- Moved `AUT-06` matching-image maintenance out of **Rules & Automation** and
  into Dataset's contextual **Correct image facts** workflow. Dataset's
  **Library Actions** menu now keeps **Check Matching Images…** discoverable
  without crowding ordinary selection actions; Dashboard alias cleanup and Tag
  Encyclopedia lifecycle handoffs open the exact Dataset scope without starting
  work. The canonical destination ID is Dataset-owned, saved legacy Automation
  handoffs redirect safely, and progress, cancellation, interrupted recovery,
  apply, and exact restore now report Dataset as their visible operation owner.
  The shared core correction service, journal identity, downstream cache, and
  Image Knowledge/TXT/Metadata authority boundaries are unchanged.
- Revised the active `AUT-06` direction from a central Automation workbench to
  contextual automation after live use of the uncommitted overview candidate.
  The duplicate current/recommended landing and its Ingest/Dataset shortcut
  cards are retired. Dashboard owns summaries, exact next actions, and a compact
  **Guided workflows** section whose first entry opens library-wide Guided Tag
  Review without starting a queue. Dashboard action rails use matching
  full-height buttons with centered labels. Ingest, Dataset, and Review Center
  keep contextual jobs beside their visible scope and results;
  the creating workflow keeps recovery; and the top-level workspace retains the
  focused **Rules & Automation** identity for reusable rules, policies,
  thresholds, triggers, and defaults. Caption projection remains a transition
  surface until its contextual Dataset entry and return trail are complete;
  matching-image and System Knowledge maintenance are relocated by the
  subsequent milestones above. The same gate realigned eight stale
  assertions with the already-committed canonical relationship and task-routing authorities:
  retired inline Tag/Character projections stay absent on disk while explicit
  compatibility views continue to serve supported readers. The deterministic
  public-source manifest now also includes AUT-04's derived coordinator, so an
  exported public tree can import `AppState` and the Qt application successfully.
- Completed the final `AUT-04` routine-Scan retirement milestone.
  Review Center now exposes automatic saved-queue freshness plus the single
  explicit **Recheck Questions…** recovery action, and removes its obsolete
  hidden merge-cleanup scanner and stale Scan cancellation/progress paths.
  Current training-projection rules remain in Rules & Automation and export;
  already-saved legacy suggestions remain reviewable without creating new
  cleanup questions. Explicit Ingest/Problems folder checks, Metadata refresh,
  AI runs/history, guided selected-topic work, and deterministic Tag
  Encyclopedia maintenance retain their distinct actions. Always-ignore copy
  now accurately says incoming evidence is suppressed during automatic refresh
  or later intake while confirmed Image Knowledge and raw evidence remain.
  A post-completion sanity pass also closed the remaining event-publisher gaps:
  each successfully checked library now queues its exact changed images and
  repairs incomplete dependency coverage conservatively, while reviewed
  Category Base relationship changes trigger a broad derived refresh without
  making ordinary category-description edits expensive.
  The product owner accepted the final live Review Center pass on 2026-08-21.
- Added the fifth testable `AUT-04` event-driven milestone. Federated derived
  refresh now isolates an unavailable or damaged machine-local Dataset cache to
  its owning library so readable peers still complete, and a failed exact
  dependency lookup falls back to the safe broad path instead of aborting or
  missing images. Synthetic shared/read-only, unavailable/reconnect,
  per-library Review/cache failure, and cross-library cancellation/restart
  coverage proves that local indexes and retained views recover independently
  without opening unavailable authority or writing images, sidecars, TXT, XMP,
  or reviewed knowledge. A provenance-bound 10,000-image coordinator profile
  reused every warm row with zero Dataset, Review, question-cache, or portable
  writes; one changed authority row produced exactly one cache/completion
  update; and 100 duplicate exact events coalesced into one job. Only retirement
  of the remaining routine **Scan** entry points remains open under `AUT-04`.
- Added the fourth testable `AUT-04` event-driven milestone. A newly started
  visible operation can now make the safe derived-refresh coordinator yield at
  its next transactional checkpoint, release the shared resource slot, and
  resume its exact coalesced image/System Knowledge scope after the visible
  operation finishes. Completed cache batches remain reusable, events arriving
  during the yield join the resumed pass, partial derived state is not
  published to Dataset/Review/Dashboard consumers, and the UI explains the
  temporary deferral. User-authorized writes, AI work, external/page-owned
  jobs, and unrelated background work are never preempted by this contract.
  Retirement of remaining routine Scan entry points and the full shared-
  library/10,000-image matrix remained open at that checkpoint.
- Added the third testable `AUT-04` event-driven milestone. Rebuildable Dataset
  cache schema v8 records complete per-image stable Tag and relationship
  dependencies, including reviewed character-derived relationship roots, so
  fully attributed reviewed relationship and Tag-membership
  changes refresh only affected images while legacy, incomplete, ambiguous,
  identity-changing, and Automation-rule events fail safely to the established
  broad refresh. Newly added paths create applicable Review questions, removed
  paths retire only obsolete pending questions, completed history remains
  unchanged, and unrelated cached rows and Review queue bytes remain stable.
  Reused-but-affected images now propagate through Dataset attention state,
  Review counts, and Dashboard's recommended action after the queue transaction
  commits. Visible-work preemption, retirement of remaining routine Scan entry
  points, and the full shared-library/10,000-image matrix remain open.
- Added the second testable `AUT-04` event-driven milestone. The shared derived
  coordinator now maintains current Review Center image questions from saved
  Image Knowledge, cached candidate findings, current diagnostic conflicts, and
  bounded reviewed System Knowledge relationship paths. Stable source keys and
  exact finding/path digests create, update, or retire only applicable pending
  questions; resolved and dismissed history remains intact, legacy destructive
  cleanup projections retire safely, and Dashboard's pending count updates
  before its recommended action. Review Center replaces its source-rereading
  **Scan Images** action with **Recheck Questions**, which reuses the same
  restart-safe saved-authority path and never rereads TXT/Metadata, confirms a
  fact, or writes images, sidecars, captions, Metadata, or reviewed knowledge.
  Exact System Knowledge dependency targeting, visible-work preemption, and the
  full shared-library/10,000-image matrix remain open under `AUT-04`.
- Started the first testable `AUT-04` event-driven milestone. Image Knowledge,
  System Knowledge, and reviewed-rule events now coalesce through the shared
  job coordinator and refresh only stale machine-local Dataset Tag,
  Description, and current-rule rows. Bounded transactions keep the live
  Dataset summary aligned with committed cache state across cancellation;
  federated libraries retain separate indexes; readable read-only images are
  supported; and unavailable or failed images are held for **Recheck** without
  rereading TXT/Metadata or writing images, sidecars, captions, or Metadata.
  Dataset preserves the current gallery page and explains the refresh cause,
  while Dashboard counts and its recommended action update from the same
  completion. Proactive Review Center queue maintenance, finer dependency
  targeting, and the full 10,000-image/shared-library matrix remain open. The
  product owner accepted this first event-driven milestone in live review on
  2026-08-20.
- Fixed `BUG-124`: the shared low-level Image Knowledge writer now binds every
  normally loaded record to the exact `.tags.json` identity it read, rechecks
  that identity after storage readiness and immediately before persistence,
  and refuses stale saves even when `force=True` requests an otherwise
  unchanged write. New records use atomic no-replace creation so a sidecar that
  appears concurrently wins, while successful writes require exact-byte and
  semantic read-back before their next write baseline advances. Competing
  sidecars remain untouched and the caller receives an explicit reload error.
- Fixed `BUG-123`: Review Center's related SDXL Tag group save and cleanup-rule
  disable actions now use the same exact-scope, multi-file transaction as newer
  Review decisions. Partial groups retain their unchecked names as one pending
  question; cleanup disablement validates the complete current affected set;
  and every participating registry is backed up, read back, and restored
  together after failure. Canonical System Knowledge verification now compares
  the deliberately projection-free saved payload instead of rejecting valid
  relationship-backed records because their compatibility view differs.
- Completed the bounded `AI-01` supported local-model baseline. The product
  owner confirmed that the installed-ready aggregate evaluation completed
  successfully on the supported hardware profile without a model-specific
  concern requiring more evidence. The recorded disposition is **keep the
  current installed set**: absent models remain optional and no catalog or
  adapter expansion is justified by the review.
- Continued the ongoing `UX-01` visual-language contract across the obvious
  remaining outliers found in a seven-page supported-1080p sweep. Dashboard's
  recommended action and General Setup's guided checklist now reuse one bounded
  name/state card with a flush-right state and an adjacent aligned action rail.
  Shared image galleries, Review Center, and the Automation training preview now
  use a bordered empty-state panel instead of floating workspace text; Review
  Center also removes the repeated empty-detail heading and guidance. The
  shared bottom bar now keeps library scope, a concise task summary, fixed-width
  progress, and safe cancellation in one tightly aligned strip; duplicated
  startup scan text no longer competes for that space, while exact phase and
  library detail remain available through its tooltip and accessible description.
  Focused dark-mode visual gates and the seven-page smoke report zero layout issues.
- Reopened `BUG-039` after live review of **AI Configuration > Overview**.
  Saved behavior is no longer described as a saved “starting point”; the page
  now distinguishes saved or pending behavior, an optional multi-setting
  preset, and installed component state. Selecting a preset remains preview-
  only, **Stage Preset Changes** changes controls without saving, and **Save AI
  Configuration** remains the sole write. Installed versus enabled/selected
  terminology is explained inline, while redundant Tags, Descriptions, and
  Components shortcut buttons were removed because those adjacent tabs are the
  canonical destinations.
- Added the bounded `AI-01` installed-model review candidate. **Evaluate
  Installed AI…** runs only supported models currently Ready on the computer on
  the same sample of up to four deliberately selected local images. Missing or
  unready models are skipped without forcing an install, download, repair, or
  navigation to Components. Each included model still requires deterministic
  saved settings and reviewed CUDA placement. The review covers useful accuracy,
  material unsupported claims, content-safety handling, speed, and optional
  process-memory peaks. Paths, pixels, prompts, and raw model outputs remain
  temporary; the workflow writes no settings, benchmark history, Image
  Knowledge, TXT, Metadata, or image data, and copies only a privacy-safe
  aggregate after every included result is rated. The cross-capability action
  now lives on **AI Configuration > Overview** instead of appearing to belong
  only to Descriptions. Tags and Descriptions use the same workflow, model and
  speed, output controls, and advanced-details hierarchy; both capability tabs
  keep component management flush-right and secondary model actions in one
  compact aligned row.
- Replaced the dense installed-AI removal prompt found during supported-1080p
  review with separate **Manage AI Tags…** and **Manage AI Descriptions…**
  component managers. Each supported model and the capability's verified
  shared runtime now has an explicit Installed, Not installed, Needs repair, or
  Unavailable state plus one applicable Install, Repair, or Uninstall action;
  raw package names, revisions, and paths remain under technical disclosure.
  Models are managed independently, while interdependent Python/CUDA packages
  stay grouped as one safe runtime component. Tags and Descriptions now route
  their contextual component actions into that same canonical manager, while
  the global technical inventory is read-only and no longer exposes a second
  selected-component action strip or an empty disk-use column. **Check Again**
  now creates a fresh dependency service instead of redisplaying cached state.
  The capability summary now separates protected **Application services** from
  **Optional local AI**. Each bounded status card keeps its name left and its
  readiness state flush-right, while setup and management controls occupy one
  consistent external action rail; optional rows use a reinforcing accent
  without relying on color alone.
- Reopened and corrected the `BUG-083` installed-asset review regression.
  Opening either component manager is lightweight and remains available during
  a library scan. Only a selected uninstall starts exact size inventory, which
  runs in a low-priority background worker and immediately reports a competing
  active scan with safe wait/cancel guidance instead of blocking Qt.
- Strengthened the `OFF-01` local-AI transfer matrix. Model-pack damage and
  insufficient-space preservation now cover all seven supported identities
  with every adapter download path forbidden, while component-pack round-trip
  and damaged/unlisted preservation cover the reviewed WD CPU, WD CUDA, and
  JoyCaption profiles. `AI-01` remains open until the aggregate evaluation is
  reviewed on the supported hardware profile.
- Corrected `BUG-122`: a System Knowledge or Automation-rule fingerprint
  change now invalidates exact per-image Dataset cache rows without rewriting
  otherwise unchanged `.tags.json` Image Knowledge. Managed-scan contract v2
  separates durable job identity from rule identity, while cache schema v7
  stores the authority SHA-256, image/sidecar signatures, rule fingerprint,
  result digest, actionable candidate/diagnostic payload, and completion state
  in machine-local SQLite.
- Kept portable authority portable. New or durably changed sidecars retain
  confirmed facts, explicit per-image decisions, exact imported evidence and
  provenance, schema data, and future fields, but no longer publish new
  `candidate_automation`, `automatic_rule_state`, or `managed_scan` cache
  material. Known legacy copies retire only when another durable change already
  requires the existing atomic, stale-guarded, read-back-verified write.
- Made missing, old, malformed, cancelled, and partially published rule-result
  rows fail closed and rebuild incrementally from JSON. Result and completion
  rows share one SQLite savepoint, cancellation resumes from exact committed
  rows, and cache loss never becomes authority. The 157-test affected gate
  passes. A provenance-bound 10,000-image run reused every unchanged row in
  0.071 seconds, rebuilt all 10,000 after a rule change in 7.976 seconds with
  zero sidecar or Metadata writes, then retained 9,999 rows and rebuilt exactly
  one after one authority change without rewriting an unchanged sidecar.
- Started the first bounded `DATA-01` recovery checkpoint. Structurally invalid
  settings now restore only from the newest completely valid bounded history
  after exact-byte quarantine, stale checks, atomic replacement, semantic
  read-back, and exact rollback. Without a valid snapshot, CollectiGen keeps
  safe defaults in memory, blocks settings saves and library startup, and
  requires an explicit **Use Safe Defaults** decision that preserves the exact
  invalid file first. The startup dialog identifies what was preserved or
  restored and states which image, knowledge, Metadata, model, and optional-
  component authorities were not changed.
- Corrected `BUG-120`, found during that checkpoint: startup default sync no
  longer tries to iterate its missing-field sentinel when a legacy Tag omits
  `aliases`. A genuinely missing alias list can inherit reviewed shipped aliases
  without becoming a false local override, while invalid non-list data remains
  distinct and is not silently normalized. Synthetic recovery, startup, and
  legacy-profile checks pass, and the reporter's live retry opened the existing
  profile successfully; no private profile content was inspected.
- Corrected the `BUG-121` shared activity timer. Determinate and
  unknown-scope work now keeps one monotonic total-elapsed clock per live owner
  across throttled count events, phase changes, safe cancellation, and
  concurrent-owner restoration. A current-phase ETA appears only after a
  bounded scope supplies enough stable smoothed-rate samples and is explicitly
  labelled as an estimate. Unstable or unknown scope omits the visible ETA
  placeholder, while tooltips/accessibility retain the exact uncertainty,
  phase, count, timing, concurrent owner, and safe-stop context without
  implying worker idleness. The shared strip also retains a stable control
  order during scans instead of letting independent permanent widgets drift, squeeze, and
  truncate one another. A seven-page visual sweep confirmed that its earlier
  unknown-length failure was a stale **Starting…** assertion; the current concise
  `Elapsed 0s` state retains its named phase and ETA uncertainty inspectably.

- Completed `KM-06` with a versioned, layered consumer-applicability registry
  for six consumers. Reviewed shipped authority covers all 15 current
  relationship kinds and 16 exact compatibility-only identities; exact
  relationship and Tag decisions override kind defaults, disabled or unknown
  authority fails closed, and every result exposes its stable policy record and
  precedence path. The checked migration is preview-fingerprinted,
  stale-guarded, backup-first, atomic, read-back verified, rollback-safe, and
  recoverable without rewriting Tags, relationships, Image Knowledge, TXT,
  Metadata, or raw evidence.
- Corrected `BUG-118`: organization-only Category Base no longer appears as a
  missing image fact in Related Tags. Explicit Broader Tag and Also Means paths
  remain eligible for reviewed opt-in expansion; Usually Related is visibly
  review-only and cannot expand transitively; detached modifier values remain
  explanation-only. Related Tags now shows the effective applicability
  decision and its exact policy path.
- Added an explicit **Include related concepts** Tag Encyclopedia search mode
  for reviewed aliases, broader/narrower Tags, entailment, composition, and
  advisory neighbors. Results show the exact stable-ID path, relationship
  scope, and Search & Organization decision. Tag Summary shows a concise usage
  restriction only for exact reviewed exceptions, while Meaning & Usage stays
  in Summary. Policy-bearing Knowledge Packs use optional schema 9 records with
  Tag/relationship remapping, local-user holds, unknown-field preservation,
  whole-pack validation, and the existing multi-file rollback/recovery
  transaction; packs without policy remain schema 8 compatible.
- Accepted this user-visible workflow as the completed `KM-06` task milestone.
  Application version remains 0.80.14 because this task commit is not a
  separately approved distributable checkpoint; release notes, matched media,
  packaging, and a 0.81.0 version decision remain release-workflow concerns.
- Completed the `KM-05` whole-vocabulary consumer-applicability audit without
  changing Tag meaning, relationships, Image Knowledge, captions, Metadata, or
  image files. A checked inventory covers all 13,967 live Tags, 32,295
  relationships, 139 resolved merge candidates, 517 resolved existence
  candidates, and ten privacy-safe representative cases across search,
  identification, maximal facts, training projection, generation planning, and
  compatibility resolution.
- Accepted a separate layered applicability-policy architecture instead of a
  universal Tag-quality score or per-relationship eligibility booleans. The
  proposal records 52 aligned consumer paths, 14 partial paths, nine current
  gaps, and 15 generation decisions owned by the existing generation roadmap.
  `KM-06` owns the policy schema/resolver and first search/Related Tags slice;
  `TRN-02`, `GEN-08`, and `GEN-07` retain conditional training and generation
  evidence.
- Logged `BUG-118`: Related Tags currently presents inherited Category Base as
  a reviewable image-fact suggestion even though it is organization-only. Safe
  expansion already refuses automatic addition; the shared `KM-06` policy will
  suppress it from identification while preserving Tag Encyclopedia
  organization explanations. This documentation/tooling checkpoint does not
  change application behavior or version 0.80.14 and warrants no visual, layout,
  scale, or full application-suite gate.
- Completed the `KM-04` effective-vocabulary, relationship-authority, and
  lifecycle audit. The final reviewed cohort replaces seven obsolete Allowed
  Details decisions: six remain disabled as recoverable lifecycle history and
  one is superseded by a corrected policy. `bandaid` and `penis in panties`
  now explicitly allow no reusable details, `blood` allows only reviewed pink,
  and `hair` allows only short or long Length values. Exact `black border`,
  `pink blood`, `short hair`, and `long hair` compositions remain available
  without making detached modifiers into image facts.
- Added a fail-closed shipped-policy audit. All 240 active Allowed Details
  policies are reviewed, all 1,181 allowed value paths have exact compositions,
  eight policies explicitly allow no details, and four exact compositions
  deliberately remain composition-only rather than opening a broad Base policy.
  The compiled graph contains 32,295 valid relationships. Historical projection
  verification retains checkpoint `b3287b18` and permits only the eight named
  Tag-record differences caused by this reviewed correction.
- Passed the final focused lifecycle and scale gate across failed/interrupted
  relationship writes, removed-vocabulary restoration, Knowledge Pack layering
  and rollback, aliases, semantic cycles, default restoration, 20,000-Tag and
  20,000-relationship bounds, and direct cold/warm relationship projection for
  10,000 synthetic images. This data/core checkpoint changes no UI, Image
  Knowledge, Metadata, or image files; application version remains 0.80.14 and
  no manual, visual/layout, or full application-suite gate is warranted.
- Added a deterministic `KM-04` relationship authority matrix covering all 15
  current relationship kinds and 121 runtime kind/file references across
  writers, readers, editors, Knowledge Packs, merge/removal lifecycle,
  Automation, projections, adapters, and registry validation. Eleven kinds
  explicitly retain old-reader adapters; Usually Related, Modifier Role, Other
  Appearance, and Species / Trait are canonical-only and cannot manufacture an
  inline projection. Current schema-v8 Knowledge Packs now derive their
  supported kind set from the same central registry, so a future type requires
  an explicit registry and matrix decision instead of silently losing data at
  an import/export boundary.
- Corrected inherited Category Base handling in reviewed relationship
  expansion. Category Base remains visible as an organization and review-only
  Related Tags explanation, but version 3 of the opt-in safe-add policy no
  longer treats Category membership as proof of an independent image fact.
  Explicit Broader Tag and Also Means paths remain eligible. This core/policy
  checkpoint changes no layout, Metadata, image files, or confirmed Image
  Knowledge; application version remains 0.80.14 and no visual or full
  application-suite gate is warranted.
- Retired represented Tag aliases from ordinary storage. Foundation, community,
  and promoted Tag layers advance to schema v5, mutable user Tags advance to
  schema v11, and canonical `identity_alias` relationships now remain the sole
  live ownership authority. A reviewed `tag_aliases.json` compiler/recovery
  source preserves 20,989 aliases across 8,103 pre-lifecycle identities while
  the live graph emits 20,973 ordered Other Names; removed and historical
  collision-tail identities do not become live again.
- Preserved exact compatibility at explicit boundaries. Knowledge Pack export,
  removed-vocabulary archives and restoration checks, and Category Workspace
  recovery snapshots reconstruct old-reader alias lists through one cached
  relationship index, while merge-donor redirects are excluded because they
  never belonged to the survivor's historical alias field. Pre-order user
  relationships retain their inline order until explicit alias review upgrades
  them. Alias, semantic, modifier-policy, maintainer-promotion, default-sync,
  merge/removal, and pack-import writers keep represented live Tags
  projection-free with stale guards, backup, read-back, rollback, and existing
  recovery behavior. The report-only compatibility inventory is now empty
  instead of retaining 20,973 represented aliases.
- Expanded the deterministic historical Tag audit to include aliases. The
  current serializer exactly matches checkpoint `b3287b18`: 12,148 projected
  Tags, including 8,094 alias lists, 5,444 parents, 1,182 modifier-value lists,
  1,408 implications, 138 Allowed Details policies, and 69 conflict lists, with
  digest `f4d921d064894ac8c63140e1d0e21ab02b87756338628d6d36c89d72a71f3db4`.
  This internal data/core checkpoint changes no UI, Image Knowledge, Metadata,
  or image files; application version remains 0.80.14 and no manual,
  visual/layout, or full application-suite gate is warranted.
- Relocated shipped Character Knowledge projections into canonical typed
  relationships: 58 Entity Tags, 2,611 Character Sources, 102 Associated
  Characters, and 18 Versions Of. Shipped Character Source, character, and
  outfit stores advance to schemas 4, 6, and 4 respectively and no longer
  retain represented `knowledge_tag`, `series_id`, `character_ids`,
  `base_character_id`, or `variant_type` fields. The canonical store now holds
  32,288 relationships. The protected-character audit also drops eight
  already-retired duplicate donors from its live semantic decisions while
  retaining their lifecycle evidence.
- Made canonical cross-entity authority survive ordinary Character Database
  saves, focused character/outfit edits, Character Tag review, duplicate Tag
  merge, default synchronization and promotion, Knowledge Pack import/export,
  reviewed-variant application, community-default generation, and public-
  source validation. Explicit compatibility adapters reconstruct exact old-
  reader record shapes only at portable or compatibility boundaries. Existing
  local projection values that differ from shipped canonical defaults remain
  stored and authoritative until a reviewed writer promotes them; no user
  Character files are rewritten by the shipped migration. A checked comparison
  against the pre-migration defaults reconstructs all 2,807 nonempty projected
  fields exactly from canonical authority.
- Corrected Knowledge Pack preview so a pending canonical Character
  relationship participates in comparison with its accompanying old-reader
  record projection. A matching cross-install Character is no longer held as a
  false local conflict merely because the relationship has not yet been
  applied; held relationship changes still contribute no authority. Shared
  collection adapters build relationship indexes once, avoiding per-record
  graph reconstruction across thousands of Character records. This internal
  data/core checkpoint changes no UI, Image Knowledge, Metadata, or image files;
  application version remains 0.80.14 and no manual, visual/layout, or full
  application-suite gate is warranted.
- Added one shared historical Tag-relationship serializer for Knowledge Pack
  export, removed-vocabulary archives, pack restoration checks, and Category
  Workspace recovery snapshots. It reconstructs the exact old-reader
  `parent`, `implies`, `attributes`, `allowed_modifier_groups`, and `conflicts`
  view from canonical authority without returning those projections to ordinary
  mutable storage. Shipped-default removal comparison now requests that same
  complete relationship shape explicitly, so a projection-free current default
  is not mistaken for a distinct archived-user record.
- Added a deterministic `KM-04` historical-output audit. The current 13,967-Tag
  default graph reproduces the pre-retirement serializer at Git checkpoint
  `b3287b18`; the alias-retirement slice expands this gate to the complete
  old-reader Tag relationship view and records its current counts and digest
  above.
  Exact export-profile sentinels also lock formats v1 through v4, including
  their historical context omission and hierarchy-reduction differences. This
  internal compatibility checkpoint changes no UI, Image Knowledge, Metadata,
  or image files; application version remains 0.80.14 and no manual, visual, or
  full application-suite gate is warranted.
- Advanced shipped `conflicts.json` to schema v3 and removed all 28 flat Tag-
  member lists after verifying that every stable diagnostic rule references one
  active reviewed canonical scoped constraint with matching scope and complete
  branch coverage. Stable rule IDs, labels, severity, notes, and per-image
  accepted-exception identities remain unchanged; image diagnostics, Dataset,
  Rules & Automation, AI confirmation, and shared Automation now derive every
  effective member from canonical relationships and fail closed if that
  authority is unavailable.
- Reduced the report-only compatibility inventory from 21,001 to 20,973 records,
  all represented declared aliases. The checked default compiler now rejects a
  reintroduced conflict-rule member list, missing relationship, duplicate shim,
  invalid branch, or scope drift. This internal authority checkpoint changes no
  UI, Image Knowledge, Metadata, or image files; application version remains
  0.80.14 and no visual/layout or full application-suite gate is warranted.
- Advanced mutable user Tag storage to schema v10 and retired represented
  `relations.conflicts` plus matching `constraint_provenance` records from
  ordinary scoped-constraint, semantic, alias, Modifier Value, and Allowed
  Details saves. Canonical presence—including disabled or unreviewed history—
  suppresses stale inline fallback, while active reviewed relationships remain
  the effective contrary-value authority and unknown or future inline pairs
  remain stored unchanged.
- Kept portability and recovery explicit: Knowledge Pack export and removal
  history reconstruct active old-reader conflict views, while pack import,
  Category Workspace removal/restoration, and duplicate identity merge retain
  projection-free live storage with stale guards, read-back, rollback, and
  interrupted recovery. This internal storage/lifecycle checkpoint changes no
  UI, Image Knowledge, Metadata, or image files; application version remains
  0.80.14 and no visual/layout or full application-suite gate is warranted.
- Advanced shipped foundation, community, and promoted Tag layers to schema v4
  and removed every `relations.conflicts` and `constraint_provenance` field
  after validating all 24 effective inline pairs against independently reviewed
  canonical scoped-constraint authority. Four redundant modifier-pair compiler
  records were pruned, leaving one canonical relationship for each reviewed
  contrary meaning instead of two authorities for the same pair.
- Kept effective constraint behavior and old-profile reads unchanged while
  reducing the report-only compatibility inventory to 21,001 of 21,001
  represented records: 20,973 declared aliases plus the 28 retained
  `conflicts.json` compatibility descriptions. The canonical store now contains
  29,499 relationships—29,331 generated and 168 independently managed reviewed
  records. The public-source manifest now includes both reusable-modifier and
  scoped-constraint projection modules, so an isolated export imports cleanly.
  Mutable user conflict projections, conflict-rule member projections,
  historical output, the person's local real-policy review, and the final
  lifecycle/scale gate remain open. Application version remains 0.80.14; this
  internal data/compiler checkpoint changes no UI and needs no visual/layout or
  full application-suite gate.
- Advanced mutable user Tag storage to schema v9 and retired represented
  `relations.attributes`, `allowed_modifier_groups`, and their field-provenance
  projections from ordinary Modifier Value and Allowed Details saves. Layered
  canonical relationships remain authoritative, while unresolved exceptional,
  unknown, ambiguous, out-of-policy, and future values remain stored as
  compatibility data.
- Preserved portability and recovery through explicit adapters: Knowledge Pack
  export and removed-vocabulary history reconstruct the old-reader view, while
  pack import, Category Workspace, duplicate merge, and Tag restoration keep
  represented live records projection-free. Retired tag-removal relationships
  remain reversible history rather than malformed live modifier slots. This
  internal storage/lifecycle checkpoint changes no UI, Image Knowledge,
  Metadata, or image files and needs no visual/layout or full application-suite
  gate. Application version remains 0.80.14.
- Advanced shipped foundation, community, and promoted Tag layers to schema v3
  and removed every `relations.attributes`, `allowed_modifier_groups`, and
  corresponding field-provenance projection after validating all four Modifier
  Value slots and all fifteen Allowed Details decisions against active reviewed
  canonical authority. Eleven Allowed Details records and two Modifier Value
  records retain their stable IDs as independently managed compiler input;
  semantic-audit records continue to own the other reviewed slots.
- Kept effective reusable-policy behavior unchanged while reducing the
  report-only compatibility inventory to 21,025 of 21,025 represented records:
  20,973 declared aliases and 52 scoped-constraint projections. The canonical
  store still contains 29,503 relationships, now divided into 29,335 generated
  and 168 independently managed reviewed records. The public-source validator
  also resolves character-variant Broader Tags through canonical specificity
  authority instead of requiring the retired inline field. Mutable user
  modifier projections, exceptional/future values, scoped conflicts, historical
  output, and the final combined gate remain open. Application version remains
  0.80.14; this internal data/compiler checkpoint changes no UI and needs no
  visual/layout or full application-suite gate.
- Advanced shipped foundation, community, and promoted Tag layers to schema v2
  and removed every `relations.parent` / `relations.implies` field after
  validating that all 150 effective legacy semantic edges already have reviewed
  canonical coverage. The 49 former inline-compiler records—38 Broader Tag and
  11 Also Means relationships—are now retained reviewed authority with stable
  IDs instead of output regenerated from another store.
- Retired the corresponding semantic fallback gap across default compilation,
  runtime publication, Category Workspace, Knowledge Pack import, and removed-
  vocabulary restoration. A redundant inline implication covered by a
  canonical Broader Tag can no longer survive or revive when that authority is
  disabled, while unrepresented user/imported compatibility values remain
  intact. Modifier compilation now reads canonical Broader Tag authority, so
  both reviewed `blue striped shirt` modifier slots remain represented. The
  remaining compatibility inventory is 21,044 of 21,044 represented records;
  the canonical store contains 29,348 generated and 155 independently managed
  relationships. Application version remains 0.80.14; this internal compiler
  and shipped-storage checkpoint changes no UI and needs no visual/layout or
  full application-suite gate.
- Advanced mutable user Tag storage to schema v8 and retired represented
  `relations.parent` / `relations.implies` fields from ordinary saves. Layered
  canonical Broader Tag and Also Means relationships remain authoritative,
  while unrepresented legacy fields stay intact for later review and promotion.
  Tag Details, Category Workspace, duplicate merge, and removal/restoration now
  keep represented mutable records projection-free through save and read-back.
- Preserved exact portability and recovery across that retirement. Knowledge
  Pack export and removed-vocabulary history deliberately reconstruct the
  compatibility view, schema-v8 import removes represented fields only after
  canonical relationship staging, and lifecycle fingerprints compare the same
  explicit view. The neighboring reviewed-vocabulary contract now also expects
  `short gradient grey hair` to use its shipped direct `gradient grey hair`
  parent rather than the older generic `gradient hair` assertion. Application
  version remains 0.80.14; this internal storage checkpoint changes no UI and
  needs no visual/layout or full application-suite gate.
- Retired the ordinary in-memory Category Base projection adapter. Category
  registries now index canonical `category_base` authority without rewriting
  `CategoryRecord.base_tag_id` / `base_tag_policy`; Category Workspace, its Qt
  editor, related-tag and modifier services, duplicate merge, Tag removal, and
  read-back verification query direct or effective authority explicitly.
  Unrepresented legacy fields remain reviewable compatibility input, while
  Knowledge Pack and removal-history serializers still reconstruct their exact
  portable view. Category pack export also retains default fingerprints for
  disabled Categories so an unchanged disable decision no longer fails closed
  as false default drift.
- Relocated shipped Category Base compilation authority from Category
  compatibility fields to the 98 reviewed canonical `category_base`
  relationships. The deterministic compiler now retains and validates those
  stable relationship IDs, endpoints, policies, labels, and current Tag and
  Category identities instead of regenerating them from another store.
- Advanced shipped Category defaults to schema v3 and removed the represented
  `base_tag_id` / `base_tag_policy` fields. The explicit runtime adapter still
  materializes the same effective values for current editors and lifecycle
  consumers, while unrepresented `none` / `inherit` policies remain intact.
  The remaining compatibility inventory contains 21,194 represented records;
  the 98 canonical Category Bases are now retained reviewed authority rather
  than compiler output. Also declared `gradient grey hair` in the exact audit
  scope that already uses it as the reviewed parent of `short gradient grey
  hair`.
- Retired represented Category Base projections from mutable user Category
  storage. Category schema v6 omits `base_tag_id` / `base_tag_policy` whenever
  layered canonical `category_base` authority represents that Category, while
  preserving unrepresented legacy choices until review. The current editor and
  lifecycle paths receive an explicit in-memory compatibility adapter rather
  than treating those fields as stored authority.
- Kept Knowledge Pack and removed-vocabulary history behavior exact across the
  storage migration. Pack export deliberately re-materializes the compatibility
  fields, schema-v8 import removes them again only after canonical relationship
  authority is staged, and removal/restoration fingerprints continue to compare
  the versioned compatibility view. Removing a Category Base Tag now also
  records the safe canonical `inherit` or `none` policy instead of leaving a
  disabled relationship mislabeled `own` and therefore ambiguous.
- Migrated all 98 explicit shipped Category Base choices into canonical layered
  `category_base` defaults while retaining `base_tag_id` as the old-reader
  organization projection. After the following reviewed compatibility
  reconciliation, the report-only `KM-04` / `BUG-048` inventory represents all
  21,292 current compatibility records with zero unexplained additions.
- Made layered `category_base` relationships authoritative for ordinary
  Category Base resolution. Category Workspace is the sole ordinary writer and
  saves each canonical decision with schema-v6 Category storage in one
  stale-guarded, backed-up, read-back-verified transaction with rollback and
  startup recovery. Canonical disable suppresses a stale projection, competing
  active records fail closed, and reviewed edits promote legacy projection-only
  choices without changing their value.
- Routed Related Tags, Allowed Details inheritance, modifier composition,
  startup/refresh consumers, Category health, duplicate merge, Tag removal and
  restoration, Category merge/delete, and restore-default behavior through the
  same effective Category Base authority. Knowledge Packs, historical payloads,
  and report-only migration retain an explicit compatibility view; shipped
  compiler-source and adapter retirement plus the final scale gate remain open.
- Resolved the ten deliberate shipped compatibility findings from the Category
  Base milestone. `4 toes` now explicitly allows no reusable details instead of
  inheriting accidental Color, Size, and State families preserved while
  reviewing `striped`. Bokeh, double-parted bangs, low twin braids, short
  gradient grey hair, two-tone fur, and yellow fur now project their most direct
  reviewed parents, with redundant broad implications removed.
- Added stale-safe reviewed-audit operations for replacing an exact legacy
  parent or Allowed Details projection. A changed old value or provenance now
  blocks compilation instead of being overwritten, while an already-applied
  reviewed value remains idempotent. The canonical store contains 29,503 valid
  relationships. Application version remains 0.80.14; this relationship-only
  checkpoint changes no UI and needs no visual or long application test.
- Corrected migration and runtime equivalence for reviewed modifier values whose
  canonical endpoint is a stable foundation Tag but whose old projection stores
  the same exact display literal. `blue shirt` and `striped shirt` no longer
  expose duplicate literal values, while ambiguous or differently named values
  still remain compatibility findings. The canonical store contains 29,502
  valid relationships. Application version remains 0.80.14; this internal
  authority checkpoint changes no UI and needs no visual or long application
  test.
- Fixed deterministic public-source validation for the three reviewed legacy
  redirects whose canonical recovery targets were deliberately retired in the
  preceding vocabulary checkpoint. Such a redirect is accepted only when its
  target is tombstoned, has an exact historical Tag payload, and is not itself
  another redirect; a missing or chained noncanonical target still fails.

- Completed the post-retirement `KM-04` / `BUG-007` whole-vocabulary family and
  graph sanity pass. Twenty retained identities now carry their final active
  meanings, Categories, and useful broader or entailment paths instead of stale
  “retired,” “pending merge,” or “use another Tag” instructions. This includes
  scoped compounds such as `black blindfold` and `red lipstick`, graded braid
  and wing hierarchies, exact food, armor, cutout, print, eye, object, and weapon
  concepts, and a corrected generic `mechanical parts` object identity.
- Merged redundant `light blue eyes` into canonical `pale blue eyes` through the
  recoverable stable-ID lifecycle, bringing the reviewed totals to 139 merge
  candidates and 96 applied merges. The effective result contains 13,967 live
  Tags, 13,505 live reviewed identities, zero placeholder or stale-workflow
  notes, and 29,404 valid relationships. The deterministic audit now fails if a
  live reviewed note still presents a resolved lifecycle decision as pending or
  retired.

- Applied all 60 reviewed `KM-04` vocabulary retirements as recoverable shipped
  lifecycle decisions. Deprecated, ambiguous, unsafe-to-infer, redundant, or
  target-unused routers no longer participate in image identification, Related
  Tags, positive training output, or generation vocabulary, while their exact
  reviewed records remain available under the same stable IDs in **Removed
  Vocabulary**. Three older hyphenated layer IDs redirect to the corresponding
  retired identities instead of leaving duplicate live concepts.
- Reconciled the default graph after retirement: five generated alias,
  specificity, or entailment records with retired endpoints are no longer live,
  redirect-only donors are not offered as independent restoration choices, and
  the whole-vocabulary audit now verifies retirement tombstones, historical
  recovery records, non-live names, and endpoint absence. The deterministic
  result contains 13,968 live Tags, 13,506 live reviewed identities, zero
  placeholder notes, 60 applied retirements, and 29,384 valid relationships.
  Fresh profiles receive the tombstones; an explicitly restored or locally
  changed Tag remains higher user authority.

- Resolved the final twenty historical `KM-04` / `BUG-007` existence-review
  candidates. Eight precise live concepts remain canonical; seven ambiguous,
  deprecated, unsafe, or cross-kind routers (`breast curtain`, `club`, `cum on
  boy`, bare `egyptian`, `imminent stimulation`, bare `roots`, and `starry
  background`) are recorded for recoverable retirement; `mixed bathing` is
  already merged into `mixed-sex bathing`; and `on horse`, `on sand`, and `on
  snow` remain deliberately unshipped in favor of exact action or composable
  support-plus-surface facts.
- Added `on bicycle` as a distinct support relationship for riders,
  passengers, and stationary bicycle-supported poses. It entails a visible
  `bicycle` but deliberately does not infer `riding bicycle`, motion, control,
  posture, road location, or rider count; one hold and one keep-separate review
  enforce that suggestion and training boundary.
- All 517 historical existence candidates now have explicit outcomes, with
  zero live or unshipped candidates unresolved. The deterministic result
  contains 14,028 live Tags, 13,566 live reviewed identities from 13,661
  historical decisions across 151 cohorts, 2,450 additions, 5,651 holds,
  2,886 identity reviews, 138 merge candidates, zero placeholder notes, and
  29,389 valid saved relationships. This vocabulary-only checkpoint needs no
  UI, layout, scale, packaging, or full-suite gate.

- Expanded the ongoing `PERF-01` roadmap contract with an explicit pre-beta
  whole-application responsiveness audit prompted by user reports of slow
  sections and options. The audit now measures cold and warm interaction
  latency, UI-thread stalls, work/cache reuse, and bounded presentation across
  every major workflow; defines reportable responsiveness thresholds; and
  requires each reproducible slow path to receive a focused backlog owner,
  acceptance budget, and regression check before `QA-02`.

- Corrected Dataset **Issues** so preserved raw ambiguous evidence and already
  confirmed, ignored, deferred, globally excluded, or Automation-rejected
  observations no longer appear as actionable Image Knowledge findings. Flat
  confirmed Tags now contribute their reviewed System Knowledge Categories to
  semantic coverage instead of counting as one undifferentiated group. When an
  otherwise complete record only lacks explicit review confirmation, Dataset
  offers a sidecar-only **Mark Reviewed** action that reloads current authority
  and leaves Training TXT, Metadata, and image bytes unchanged.

- Fixed universal image-data saves that repeatedly failed embedded Description
  read-back when confirmed Tags or Plain Language Descriptions contained
  XML-incompatible controls, non-ASCII Unicode, multiline text, or values too
  long for the Windows command line. The preview discloses the deterministic
  Metadata-safe projection, and ExifTool now receives every write through its
  documented UTF-8 argument stream. Exact Image Knowledge and Training TXT
  remain unchanged, while XMP read-back still verifies the projected value
  before the transaction completes.

- Reassessed the complete direct Species neighborhood for `KM-04` / `BUG-007`
  after note coverage and real-animal expansion. New organizational **Humanoid
  & Hybrid Species**, **Fantasy Creatures**, **Spirits & Undead**, and
  **Artificial Beings** children place 147 reviewed identities into useful
  browsing groups without emitting category membership as an image fact. Four
  other records move to Anthropomorphic, Occupation / Role, or Uncategorized;
  ambiguous `tanuki` remains the sole direct Species compatibility record.
- Corrected fourteen imported Other Name assignments that had collapsed rabbit
  anatomy into bunny-suit terminology, lion-ear anatomy into `lion girl`,
  reaction or parody phrases into creature identities, and nine narrower
  Pokemon subsets into the broad `pokemon (creature)` identity. Six typed links
  support exact broader-identity suggestions for demon, slime, and kyuubi forms;
  the ambiguous `shikigami -> spirit` path is removed; and seven holds plus six
  pairwise reviews preserve unresolved boundaries instead of inventing facts.
- Nine historical existence candidates now have explicit dispositions. Seven
  ambiguous, default, compound, or deprecated routers are recorded for later
  retirement, while the existing `devil` and `devil girl` compatibility records
  remain recoverable pending their already-recorded merge reviews. No new
  speculative fantasy identities are shipped in this checkpoint.
- The deterministic result contains 14,027 live Tags, 13,565 live reviewed
  identities from 13,660 historical decisions across 150 cohorts, 2,449
  additions, 5,650 holds, 2,885 identity reviews, 138 merge candidates, zero
  placeholder notes, and 29,388 valid saved relationships. This data-only
  checkpoint changes no Image Knowledge, raw evidence, Metadata, TXT, image, or
  user file and needs no UI, layout, scale, packaging, or full-suite gate.

- Audited the remaining direct Animal neighborhood for `KM-04` / `BUG-007`.
  New organizational **Whole-Animal States** and **Prehistoric Animals**
  categories separate reusable complete-subject states from extinct identities
  without emitting category membership as an image fact. `clothed animal`,
  `dead animal`, and `oversized animal` move into the state branch;
  `prehistoric animal` and `dinosaur` move into the prehistoric branch; and the
  fictional `slime (creature)` moves out of real animals into Species.
- Eighteen familiar, visually distinct, prompt-useful prehistoric gaps are
  filled: eleven dinosaurs, broad `pterosaur` plus `pteranodon`, three marine
  reptiles, `woolly mammoth`, and `saber-toothed cat`. The broad aliases
  `pterodactyl` and `mosasaur` remain searchable without creating duplicate
  training identities, while media-influenced Velociraptor and Dilophosaurus
  usage is documented without turning optional reconstruction traits into
  automatic facts.
- Twenty-three typed links, 25 Automation holds, and 12 new pairwise
  keep-separate reviews retain exact identity without detaching anatomy,
  color, scale, habitat, action, prey, group behavior, fossil state, fantasy
  status, or reconstruction choices. Taxidermy, open-ended animal-state
  compounds, weakly separable sauropods and raptor dinosaurs, fossil-led
  identities, sparse extinct fauna, and unbounded taxonomy remain deliberately
  unshipped for dedicated evidence-based review.
- The deterministic result contains 14,027 live Tags, 13,565 live reviewed
  identities from 13,660 historical decisions across 149 cohorts, zero
  placeholder notes, and 29,396 valid saved relationships. This data-only
  checkpoint changes no Image Knowledge, raw evidence, Metadata, TXT, image,
  or user file and needs no UI, layout, scale, packaging, or full-suite gate.

- Audited the real-invertebrate neighborhood for `KM-04` / `BUG-007`. New
  organizational **Invertebrates**, **Insects**, **Arachnids**, **Crustaceans**,
  **Centipedes & Millipedes**, **Mollusks**, **Corals, Jellyfish & Anemones**,
  **Sea Stars, Urchins & Sea Cucumbers**, and **Worms & Leeches** categories
  group 64 reviewed whole-animal and life-stage identities without emitting
  taxonomy membership as an automatic image fact.
- Thirty-three common visible and prompt-useful gaps are filled, including the
  broad `insect` router; familiar ants, wasps, flies, mantises, cockroaches,
  cicadas, grasshoppers, crickets, caterpillars, fireflies, bees, and beetles;
  scorpions and tarantulas; centipedes and millipedes; common crustaceans,
  mollusks, cnidarians, echinoderms, worms, and leeches. Qualified `fly
  (insect)` and `cricket (insect)` avoid action and sport collisions.
- Thirty-nine typed broader-identity links, 35 Automation holds, and 24 new
  pairwise keep-separate reviews preserve visible identity without detaching
  color, anatomy, habitat, multiplicity, action, food state, effects, or
  humanoid traits. Four multilingual aliases that specifically mean insect
  move from broad `bug` to `insect`, one malformed unrelated alias is removed,
  `hornet` remains a searchable Other Name of `wasp`, and `nudibranch` stays a
  narrower identity than `sea slug` rather than becoming a lossy alias.
- The deterministic result contains 14,009 live Tags, 13,547 live reviewed
  identities from 13,642 historical decisions across 148 cohorts, zero
  placeholder notes, and 29,348 valid saved relationships. Tiny or weakly
  identifiable parasites, unbounded species expansion, shell/food-state
  collisions, technical generic taxonomy Tags, humanoids, isolated traits,
  and fantasy forms remain deliberately unshipped or separately organized.
  This data-only checkpoint changes no Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file and needs no UI, layout, scale, packaging,
  or full-suite gate.

- Audited the real-reptile and amphibian neighborhood for `KM-04` / `BUG-007`.
  New organizational **Reptiles** and **Amphibians** categories group 19
  reviewed whole-animal and life-stage identities without manufacturing vague
  taxonomy Tags. Twelve visually useful identification and prompting gaps are
  filled: `alligator`, `crocodile`, `tortoise`, `gecko`, `chameleon`, `iguana`,
  `komodo dragon`, `cobra`, `rattlesnake`, `salamander`, `axolotl`, and
  `tadpole`.
- Twelve typed broader-identity links, 19 Automation holds, and 15 new pairwise
  keep-separate reviews preserve exact animal meaning without detaching
  habitat, color, anatomy, behavior, toxin, adult life stage, humanoid traits,
  objects, or fantasy creatures. Alligator and crocodile follow unresolved
  `crocodilian`; tortoise follows `turtle`; exact lizards and snakes follow
  their broad identities; axolotl follows `salamander`; and `tadpole` follows
  only `animal`, not adult `frog`. The existing `white snake` composition keeps
  white attached for reconstruction and training export without suggesting a
  context-free `white` image fact.
- The deterministic result contains 13,976 live Tags, 13,514 live reviewed
  identities from 13,609 historical decisions across 147 cohorts, zero
  placeholder notes, and 29,255 valid saved relationships. Generic
  reptile/amphibian Tags, ambiguous python/boa, weakly bounded newt and frog
  subtypes, sparse crocodilian/turtle subtypes, dinosaurs, dragons, humanoids,
  and unbounded species/color expansion remain deliberately unshipped or
  separately organized. This data-only checkpoint changes no Image Knowledge,
  raw evidence, Metadata, TXT, image, or user file and needs no UI, layout,
  scale, packaging, or full-suite gate.

- Audited the real-fish neighborhood for `KM-04` / `BUG-007`. A new
  organizational **Fish** category groups 37 reviewed whole-fish identities
  and states without manufacturing a vague habitat or anatomy Tag. Twenty-six
  conspicuous identification and prompting gaps are filled: `angelfish`,
  `arowana`, `barracuda`, `betta fish`, `carp`, `catfish`, `coelacanth`, `great
  white shark`, `hammerhead shark`, `lamprey`, `lionfish`, `manta ray`, `moray
  eel`, `oarfish`, `ocean sunfish`, `piranha`, `pufferfish`, qualified `ray
  (fish)`, `regal blue tang`, `sailfish`, `salmon`, `seahorse`, `stingray`,
  `swordfish`, `tuna`, and `whale shark`.
- Twenty-six typed broader-identity links, 29 Automation holds, and 27 pairwise
  keep-separate reviews retain useful fish taxonomy without detaching water,
  swimming, colors, scales, fins, food state, humanoid traits, objects, toys,
  or characters. Koi and goldfish now follow `carp`; moray eel follows `eel`;
  manta ray and stingray follow collision-safe `ray (fish)`; and exact shark
  forms follow `shark`. The too-narrow `淡水魚` alias is removed from generic
  `fish`, and `freshwater fish` remains unshipped because habitat is normally
  not identifiable from an unresolved body alone. Community-maintained
  `flying fish` and `saury` keep their dual-use compatibility meanings with
  explicit review-before-training guidance instead of receiving an unreliable
  automatic split.
- The deterministic result contains 13,964 live Tags, 13,502 live reviewed
  identities from 13,597 historical decisions across 146 cohorts, zero
  placeholder notes, and 29,226 valid saved relationships. Trout/marlin,
  megalodon, arbitrary color or anatomy modifiers, and unbounded species
  expansion remain deliberately unshipped. This data-only checkpoint changes
  no Image Knowledge, raw evidence, Metadata, TXT, image, or user file and
  needs no UI, layout, scale, packaging, or full-suite gate.

- Audited the real-mammal neighborhood for `KM-04` / `BUG-007`. A new
  organizational **Mammals** category groups 92 exact whole-animal identities
  and nests the existing Feline Animals and Canid Animals branches without
  manufacturing a vague `mammal` image Tag. Twenty-eight conspicuous
  identification and prompting gaps are filled: `mouse (animal)`, `rat`,
  `giraffe`, `zebra`, `rhinoceros`, `hippopotamus`, `camel`, `donkey`, `alpaca`,
  `llama`, `kangaroo`, `koala`, `ape`, `gorilla`, `chimpanzee`, `red panda`,
  `capybara`, `walrus`, `manatee`, `moose`, `bison`, `hyena`, `sloth`, `skunk`,
  `beaver`, `sea lion`, `orangutan`, and `platypus`.
- Thirty-one typed broader-identity links, 28 Automation holds, and 39 keep-
  separate reviews preserve useful animal and taxonomy structure without
  detaching anatomy, coat color or pattern, habitat, behavior, humanoid traits,
  objects, toys, or characters. AI-facing precision deliberately separates
  mouse from rat, llama from alpaca, true seals from sea lions and walruses,
  and neighboring ape identities even where older community vocabulary was
  broader. Bare `mouse` becomes an Uncategorized compatibility router instead
  of pretending to mean only the animal; exact `mouse (animal)` and `computer
  mouse` retain separate identities. `rabbit` gains practical `bunny` and
  `rabbits` aliases while a phrase-like interest alias is removed.
- The deterministic result contains 13,938 live Tags, 13,476 live reviewed
  identities from 13,571 historical decisions across 145 cohorts, zero
  placeholder notes, and 29,154 valid saved relationships. Combinatorial coat,
  color, sex, life-stage, and unbounded species expansion remain deliberately
  unshipped. This data-only checkpoint changes no Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file and needs no UI, layout, scale, packaging,
  or full-suite gate.

- Audited the real-bird neighborhood for `KM-04` / `BUG-007`. A new
  organizational **Birds** category groups 34 exact whole-bird identities,
  visible juvenile forms, a flock state, and the maintained `white bird`
  class without manufacturing an ambiguous `avian` image Tag. Canonical
  `raven (animal)`, `hawk`, `falcon`, `vulture`, `goose`, `swan`, `peafowl`,
  `peacock`, `flamingo`, `ostrich`, `heron`, `hummingbird`, `pelican`, `stork`,
  `toucan`, and `turkey (animal)` fill conspicuous identification and prompting
  gaps.
- Sixteen typed broader-identity links, 16 automation holds, and 18 keep-
  separate reviews preserve exact bird identity without detaching color,
  habitat, behavior, food, humanoid traits, prints, objects, or named
  characters. `raven (animal)` is deliberately distinct from `crow` because
  their visible anatomy supports more precise identification and training;
  `pigeon` now follows `bird`, five phrase-or-interest aliases are removed from
  `bird`, and the plural `hawks` remains owned by the existing character Tag.
  Combinatorial bird colors and unbounded species, sex, or life-stage expansion
  remain deliberately unshipped.
- The deterministic result contains 13,910 live Tags, 13,448 live reviewed
  identities from 13,543 historical decisions across 144 cohorts, zero
  placeholder notes, and 29,090 valid saved relationships. This data-only
  checkpoint changes no Image Knowledge, raw evidence, Metadata, TXT, image,
  or user file and needs no UI, layout, scale, packaging, or full-suite gate.

- Audited the real dog-family neighborhood for `KM-04` / `BUG-007`. A new
  organizational **Canid Animals** category groups 15 exact domestic and wild
  canid identities without creating an ambiguous `canine` image Tag. Canonical
  `coyote`, `dingo`, `red fox`, `arctic fox`, `silver fox`, `african wild dog`,
  `dhole`, and `raccoon dog` fill supported identification and training gaps.
- Eight typed broader-identity links, eight automation holds, and nine
  keep-separate reviews preserve exact animal meaning without detaching coat
  color, markings, humanoid anatomy, folklore, characters, or neighboring
  species into unsupported image facts. Existing dogs, wolves, foxes, and
  jackals move into the organizational child category; `fennec` and both
  `gray wolf` / `grey wolf` become exact Other Names, while the misleading
  `Doggy` alias is removed. Generic `canine`, ambiguous `wild dog`, and
  unbounded breed or coat-color expansion remain deliberately unshipped.
- The deterministic result contains 13,894 live Tags, 13,432 live reviewed
  identities from 13,527 historical decisions across 143 cohorts, zero
  placeholder notes, and 29,062 valid saved relationships. This data-only
  checkpoint changes no Image Knowledge, raw evidence, Metadata, TXT, image,
  or user file and needs no UI, layout, scale, packaging, or full-suite gate.

- Audited the newly expanded real-cat neighborhood for `KM-04` / `BUG-007`.
  A new organizational **Feline Animals** category groups 23 domestic and wild
  cat identities without inventing a vague `feline` image Tag. Canonical
  `cheetah`, `caracal`, `ocelot`, `sand cat`, `lynx`, `bobcat`, `mountain
  lion`, `tortoiseshell cat`, `tabby cat`, and `tuxedo cat` fill directly
  supported gaps with concise identification and exclusion guidance.
- Kept `mountain lion` / Puma concolor outside Panthera, made only qualified
  `cougar (animal)` and `puma (animal)` spellings exact Other Names, and
  retained bobcat as a narrower Lynx identity. Ten typed taxonomic links,
  eleven modifier/automation holds, and ten keep-separate reviews prevent
  coat markings, prints, humanoid traits, similarly named characters, habitats,
  and colloquial cross-kind words from becoming unsupported image facts.
  Mis-scoped `animal` and `cat` aliases were removed; broad `feline`, `big cat`,
  and combinatorial cat-color or breed expansion remain deliberately unshipped.
- The deterministic result contains 13,886 live Tags, 13,424 live reviewed
  identities from 13,519 historical decisions across 142 cohorts, zero
  placeholder notes, and 29,038 valid saved relationships. This data-only
  checkpoint changes no Image Knowledge, raw evidence, Metadata, TXT, image,
  or user file and needs no UI, layout, scale, packaging, or full-suite gate.

- Resolved the complete 11-name Skin, Color, Animal, Print, and related
  Uncategorized existence queue for `KM-04` / `BUG-007`, then filled three
  directly encountered missing animal dependencies. Image-wide `primary
  colors` and `gradient theme` become exact palette Tags; `calico cat`,
  `jaguar`, `snow leopard`, and `serval` become canonical animal identities.
  Seven new typed declarations plus four corrected Panthera parents retain
  exact palette, pattern, animal, and taxonomy without detaching component
  colors, local gradients, humanoid traits, species guesses, or character
  identities.
- Promoted `panther` to a reviewed broad Panthera search identity while exact
  species remain preferred for identification and training. Deprecated
  `serval print` remains silent compatibility vocabulary and becomes a
  recoverable retirement candidate rather than being repurposed as a surface
  pattern; any future serval-coat pattern requires a distinct evidenced name.
  Bare `calico`, deprecated `gradient skin`, undefined `large animal`, and the
  sentence-like `water droplets cover her glistening skin` are the other four
  retirement candidates. Approved `metalic skin` and `kyubi` merges are
  recorded as complete under `metal skin` and `kyuubi`.
- The deterministic result contains 13,876 live Tags, 13,414 live reviewed
  identities from 13,509 historical decisions across 141 cohorts, zero
  placeholder notes, and 29,033 valid saved relationships. Of 515 historical
  existence candidates, 488 now have explicit outcomes and 27 remain: 22 are
  already live and five are unshipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete 17-name garment construction and state existence queue
  across Accessories, Dresses, General Apparel, Gloves, Sleeves, and Swimwear
  for `KM-04` / `BUG-007`. Literal `cake dress`, substantially feather-built
  `feather dress`, and `short-sleeved coat` become precise canonical Tags.
  Six typed declarations preserve their garment parents and the generic
  front-zip construction without detaching cake, feathers, wind, brand,
  activity, or exposure into unrelated suggestions.
- Updated earlier provisional evidence where the public vocabulary changed or
  the broader usage was confirmed. `floating clothes` is now a reviewed
  gravity-defying apparel state, `through clothes` is an Explicit sexual-
  activity umbrella kept mainly for search and organization when no exact act
  is available, and generic `front zipper swimsuit` is distinct from the
  branded Realise design. The latter two broad concepts remain conservative
  training inputs: exact act and exact garment construction should win when
  known.
- Recorded the approved `egyptian attire` merge under `egyptian clothes` and
  marked nine ambiguous, deprecated, zero-use, or redundant live routers as
  recoverable retirement candidates. Deprecated `half-dress` remains
  deliberately unshipped. The deterministic result contains 13,870 live Tags,
  13,408 live reviewed identities from 13,503 historical decisions across 140
  cohorts, zero placeholder notes, and 29,026 valid saved relationships. Of
  515 historical existence candidates, 477 now have explicit outcomes and 38
  remain: 29 are already live and nine are unshipped. No Image Knowledge, raw
  evidence, Metadata, TXT, image, or user file is changed.

- Resolved the 14-name Face, On Head, and Eyewear existence queue for
  `KM-04` / `BUG-007`. `blue nose`, `book on head`, `dog on head`, `ofuda on
  head`, `plant on head`, and `stuffed animal on head` become precise canonical
  Tags. Ten typed placement and necessary-object relationships retain useful
  search structure without detaching color, activity, character type, species,
  magic, or emotion.
- Normalized singular `background character` as an exact Other Name for the
  role-aware `background characters`, kept it with the reviewed Subject Count
  and structure vocabulary, and distinguished it from broader `people`. The
  already-approved `eyewear removed` merge is recorded as complete under
  `unworn eyewear`.
  Generic `eyebrows`, deprecated `pouty lips`, unsupported `white nose`, and
  ambiguous `mouth in shadow`, `pillow on head`, and `symbol in mouth` remain
  deliberately unshipped rather than becoming weak training labels.
- Repaired the prior `bow skirt` retirement disposition so its audit remains
  targetless as required; the recoverable merge candidate is unchanged and no
  merge was applied. The deterministic result contains 13,867 live Tags,
  13,405 live reviewed identities from 13,500 historical decisions across 139
  cohorts, zero placeholder notes, and 29,020 valid saved relationships. Of
  515 historical existence candidates, 460 now have explicit outcomes and 55
  remain: 41 are already live and 14 are unshipped. No Image Knowledge, raw
  evidence, Metadata, TXT, image, or user file is changed.

- Resolved the complete 24-name Skirt, Shorts, and Kimono existence queue for
  `KM-04` / `BUG-007`. Eleven stable garment constructions, decorations,
  layers, cultural components, and unworn states become canonical, including
  `chima (clothes)`, `kimono dress`, `backless kimono`, and `unworn kimono`.
  `chima` and `shorts under shorts` remain exact Other Names for the clearer
  canonical identities.
- Promoted the already-live `dark blue shorts` to the reviewed Shorts family
  and added scoped dark-blue Color compositions for Shorts and Skirt. The
  structured values remain useful for prompting and training without making a
  detached dark-blue suggestion. `bow skirt` is now a reviewed compatibility
  duplicate of `skirt bow`, while it and deprecated `legwear under shorts`
  remain recoverable retirement candidates rather than being silently deleted.
- Nine negative, vague, unsupported-shade, combinatorial, or construction-
  ambiguous names remain deliberately unshipped. Fourteen reviewed typed
  declarations, 12 holds, and 12 identity reviews keep garment facts separate
  from detached objects and colors, complete outfits, wearer identity, nudity,
  actions, harm, and narrative context.
- The deterministic result contains 13,861 live Tags, 13,399 live reviewed
  identities from 13,494 historical decisions across 138 cohorts, zero
  placeholder notes, and 29,009 valid saved relationships. Of 515 historical
  existence candidates, 446 now have explicit outcomes and 69 remain: 41 are
  already live and 28 are unshipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the combined 18-name Grabbing, On-body Support, and overlapping
  shoulder-contact existence queue for `KM-04` / `BUG-007`. Five deferred
  identities become canonical: `antler grab`, `guided thigh grab`, `hamster on
  shoulder`, `insect on shoulder`, and `bird on leg`. The already-live `foot
  on another's shoulder` and `leg on another's shoulder` now have precise
  reviewed single-limb contact meanings instead of silent source-less notes.
- Added the maintained `animal on leg` parent and four exact replacements that
  the deprecated routers require: `hand on another's knee`, `hands on
  another's knees`, `pinching own belly`, and `pinching another's belly`.
  Eleven ownership-, count-, target-, or garment-ambiguous names remain
  deliberately unshipped rather than weakening image identification or
  training data.
- Eleven typed declarations, eight exact Other Names, 12 holds, and 11 identity
  reviews preserve search organization while keeping foot versus leg contact,
  one versus both limbs, self versus other ownership, real-animal species,
  grip versus rest, motive, pain, restraint, sexuality, dominance, and consent
  context attached to their exact evidence. `Animal on Leg` is a reviewed Pose
  child Category with its own non-inferential base.
- The deterministic result contains 13,850 live Tags, 13,388 live reviewed
  identities from 13,483 historical decisions across 137 cohorts, zero
  placeholder notes, and 28,992 valid saved relationships. Of 515 historical
  existence candidates, 422 now have explicit outcomes and 93 remain: 44 are
  already live and 49 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete remaining eleven-name Eyes and Pupils/Sclera existence
  queue for `KM-04` / `BUG-007`. `byakugan`, `geass`, `mangekyou sharingan`,
  `persona eyes`, `rinnegan`, and `sharingan` become strict visible identities
  for identification, prompting, and training; the imported
  `snowflakes-shaped pupils` wording now normalizes to `snowflake pupils`.
- Kept deprecated `big eyes`, animation-only `blinking`, undefined `halation
  pupils`, and under-specified `moon-shaped pupils` deliberately unshipped.
  Exact existing proportion, eyelid-state, glow, crescent, disk, or eye-symbol
  vocabulary remains available without manufacturing a still-image fact from
  those ambiguous imports.
- Five specificity declarations, six holds, and seven live identity reviews
  preserve useful search paths while preventing color, glow, power, command,
  character, franchise, or alternate fictional-eye inference. The deterministic
  result contains 13,840 live Tags, 13,378 live reviewed identities from 13,473
  historical decisions across 136 cohorts, zero placeholder notes, and 28,973
  valid saved relationships. Of 515 historical existence candidates, 404 now
  have explicit outcomes and 111 remain: 46 are already live and 65 are not
  shipped. No Image Knowledge, raw evidence, Metadata, TXT, image, or user file
  is changed.

- Resolved the complete seven-name Bangs, Hair Style, and Hair Color existence
  queues for `KM-04` / `BUG-007`. `silver hair` and `platinum blonde hair`
  become strict, image-groundable identities for identification, prompting, and
  training even though the source wiki collapses them into broader colors.
- Recorded `dyed bangs`, `medium bangs`, and `gradient streaked purple hair` as
  recoverable retirement candidates; acknowledged the already-applied `heart
  hair` merge into `heart-shaped hair`; and retained explicitly ambiguous
  `folded hair` only as silent compatibility and search vocabulary.
- Two specificity declarations, one scoped silver-hair Color composition, two
  holds, and four identity reviews keep silver, grey, white, platinum blonde,
  age, lighting, dye process, and literal metallic material distinct. The
  deterministic result contains 13,834 live Tags, 13,372 live reviewed
  identities from 13,467 historical decisions across 135 cohorts, zero
  placeholder notes, and 28,966 valid saved relationships. Of 515 historical
  existence candidates, 393 now have explicit outcomes and 122 remain: 46 are
  already live and 76 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete combined nine-name Fur Markings and Horns existence
  queues for `KM-04` / `BUG-007`. `inconvenient horns`, `gold horns`, `silver
  horns`, and `two-tone horns` become canonical Tags; previously reviewed
  `horned hood` remains the exact artificial-garment identity.
- Kept `leopard spots`, `jaguar spots`, `cheetah markings`, and `spotted coat`
  deliberately unshipped. Those undefined, zero-use, or polysemous names route
  to exact rosette, spotted-fur, facial-mark, or garment-print vocabulary
  instead of weakening identification and training data with unstable labels.
- Four typed semantic declarations, two scoped horn-modifier compositions, four
  holds, and four identity reviews preserve visible obstruction, golden or
  silver appearance, and exact two-color structure without inferring horn size,
  literal precious-metal material, detached colors, gradients, stripes, tips,
  or mismatched horns. The deterministic result contains 13,832 live Tags,
  13,370 live reviewed identities from 13,465 historical decisions across 134
  cohorts, zero placeholder notes, and 28,963 valid saved relationships. Of 515
  historical existence candidates, 386 now have explicit outcomes and 129
  remain: 50 are already live and 79 are not shipped. No Image Knowledge, raw
  evidence, Metadata, TXT, image, or user file is changed.

- Resolved the complete combined 15-name Earrings and Hairband/Headband
  existence queues for `KM-04` / `BUG-007`. Five maintained earring identities
  and four headband identities become canonical Tags. `pendant earring` and
  `headband removed` remain searchable as compatibility names.
- Kept six ambiguous, redundant, deprecated, or weakly evidenced names
  deliberately unshipped: `unworn earrings`, `asymmetrical hairband`,
  `mismatched hairband`, `braided hairband`, `beige hairband`, and `silver
  headband`. Their reviewed routes preserve visible alternatives such as
  `unworn jewelry`, `crown braid`, maintained colors, and two-tone or
  multicolored appearance without inventing unstable identities.
- Eight typed semantic declarations, nine holds, and nine identity reviews
  preserve earring construction, cross-character matching, ornament shape,
  forehead placement, lace trim, worn state, and canonical absence without
  detaching animals, gemstones, gold material, or generic color facts. The
  deterministic result contains 13,828 live Tags, 13,366 live reviewed
  identities from 13,461 historical decisions across 133 cohorts, zero
  placeholder notes, and 28,957 valid saved relationships. Of 515 historical
  existence candidates, 377 now have explicit outcomes and 138 remain: 51 are
  already live and 87 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete eight-name Neckwear existence queue for `KM-04` /
  `BUG-007`, including the newly identified maintained `multicolored bowtie`
  parent required by the rainbow subtype. Six visible, promptable bowtie and
  neckerchief identities become canonical Tags; source-deprecated `beige
  neckerchief` and `silver bowtie` remain deliberately unshipped in favor of
  their maintained observable color alternatives.
- Added a scoped Pattern composition for `camouflage bowtie` and a Color
  composition for `multicolored bowtie`. `rainbow bowtie` narrows that parent,
  `pioneer neckerchief` requires supporting uniform or organizational context,
  and `see-through bowtie` entails garment-specific `see-through clothes`
  without suggesting body transparency, generic objects, or x-ray imagery.
- Seven typed semantic declarations, two reviewed modifier compositions, six
  holds, and six identity reviews preserve exact neckwear scope. The
  deterministic result contains 13,819 live Tags, 13,357 live reviewed
  identities from 13,452 historical decisions across 132 cohorts, zero
  placeholder notes, and 28,947 valid saved relationships. Of 515 historical
  existence candidates, 362 now have explicit outcomes and 153 remain: 51 are
  already live and 102 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete 12-name Neck Accessories existence queue for `KM-04`
  / `BUG-007`. Eleven maintained choker, collar, scarf, and necklace identities
  become canonical Tags; `silver choker` remains deliberately unshipped because
  its source policy redirects annotation to an observable color such as grey or
  white rather than treating reflective silver as a stable color identity.
- Added scoped compositions for `multicolored choker`, `yellow collar`,
  `checkered collar`, and `two-tone scarf`. `gradient scarf` preserves scarf
  identity without assuming that a lightness or single-hue transition is
  multicolored; `unworn scarf`, `padlocked collar`, and `glowing necklace`
  preserve their necessary object facts without inferring detached
  color/material values, restraint, ownership, consent context, pose, or a
  generic light effect.
- Twelve typed semantic declarations, four reviewed modifier compositions, 11
  holds, and 11 identity reviews preserve exact neck-accessory scope. The
  deterministic result contains 13,813 live Tags, 13,351 live reviewed
  identities from 13,446 historical decisions across 131 cohorts, zero
  placeholder notes, and 28,938 valid saved relationships. Of 514 historical
  existence candidates, 354 now have explicit outcomes and 160 remain: 51 are
  already live and 109 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete 14-name Belt existence queue for `KM-04` / `BUG-007`.
  All fourteen maintained identities become canonical Tags: belt-attached or
  waist-worn bows, charms, and flowers; denim, flotation, rainbow, lifeline,
  scarf, and skull belts; and miniature belts worn in hair or around horns,
  footwear, sleeves, and tails.
- Placed the new identities by meaning rather than shared wording across Bow,
  Objects, Belt, Hair Ornament, Clothing Accessories, Footwear, Sleeves, and
  Tail. `denim belt` becomes the only new exact Belt modifier composition;
  `rainbow belt` narrows `multicolored belt` without reusing the unrelated
  actual-rainbow identity. Boot-specific `belt boots` now entails the broader
  footwear-belt construction while retaining `boots` as its single semantic
  parent.
- Fifteen typed relationships, one newly enabled material composition, 14
  holds, and 14 identity reviews preserve attachment, placement, material,
  decoration, safety function, and repurposed-object scope without detaching
  colors, flowers, skulls, anatomy, occupations, water, rescue, restraint, or
  vehicle context. The deterministic result contains 13,802 live Tags, 13,340
  live reviewed identities from 13,435 historical decisions across 130
  cohorts, zero placeholder notes, and 28,919 valid saved relationships. Of 514
  historical existence candidates, 342 now have explicit outcomes and 172
  remain: 51 are already live and 121 are not shipped. No Image Knowledge, raw
  evidence, Metadata, TXT, image, or user file is changed.

- Resolved the complete 28-name Pants and Legwear existence queues for
  `KM-04` / `BUG-007` as one lower-body garment milestone. Nineteen canonical
  identities add supported trouser construction, material, pattern,
  decoration, displacement, and abnormal placement; exact gold and wet
  hosiery; sock holding and removal; unworn kneehighs; and thighhighs beneath
  pantyhose. `naked socks` becomes an Other Name of `socks`, while the already
  reviewed `bow thighhighs` alias remains owned by `bow legwear`.
- Kept unused `toeless thighhighs`, animal-, cat-, rabbit-, and horn-band
  thighhigh compounds, and `mismatched pantyhose` outside the shipped
  vocabulary because their visible facts are already represented by maintained
  garment, construction, and decoration identities. Unsupported live `hand
  down pants` becomes a recoverable retirement candidate rather than being
  silently removed.
- Nineteen typed relationships, two newly enabled exact Pants modifier
  compositions, 19 holds, and 19 identity reviews preserve garment, material,
  pattern, texture, decoration, layer order, action, wear state, anatomy, and
  activity scope. The deterministic result contains 13,788 live Tags, 13,326
  live reviewed identities from 13,421 historical decisions across 129
  cohorts, zero placeholder notes, and 28,903 valid saved relationships. Of 514
  historical existence candidates, 328 now have explicit outcomes and 186
  remain: 51 are already live and 135 are not shipped. No Image Knowledge, raw
  evidence, Metadata, TXT, image, or user file is changed.

- Resolved the complete 15-name Leotard existence queue for `KM-04` /
  `BUG-007`. Ten canonical identities add supported checker and plaid patterns,
  qipao-inspired construction, denim material, lower-half construction, maid,
  sailor, and Santa costume forms, chromatic rainbow order, and visible wetness.
  `leotard tug` becomes an Other Name of the identically defined and established
  `leotard pull` identity.
- Kept Dragon Quest items `angel leotard` and `pink leotard (DQ)` outside the
  general vocabulary for protected series/outfit handling. Explicitly
  deprecated `sleeveless leotard` remains represented by separate `leotard` and
  `sleeveless` facts rather than a false alias, while deprecated `silver leotard`
  routes to the closest supported visible color.
- Ten typed relationships, three newly enabled exact Leotard modifier
  compositions, ten holds, and eight identity reviews preserve garment,
  pattern, material, culture-inspired construction, costume, occupation,
  wetness, and nudity scope. The deterministic result contains 13,769 live Tags,
  13,307 live reviewed identities from 13,402 historical decisions across 128
  cohorts, zero placeholder notes, and 28,879 valid saved relationships. Of 514
  historical existence candidates, 300 now have explicit outcomes and 214
  remain: 52 are already live and 162 are not shipped. No Image Knowledge, raw
  evidence, Metadata, TXT, image, or user file is changed.

- Resolved the complete 27-name Coat, Jacket, and Upper-Garment existence
  queues for `KM-04` / `BUG-007` as one coherent outerwear milestone. Eighteen
  canonical identities add a coat rack; backless, belted, and visibly
  FBI-marked jackets; exact cardigan color treatment, patterns, wear states,
  and minimal outfit states; multicolored hoodie; utility, naked, and unworn
  vests; and tied or torn tank tops. `sleeveless vest` becomes an Other Name of
  `vest`.
- Kept undefined `half-coat`, ownership-ambiguous `coat hold`, cause-ambiguous
  `coat lift`, deprecated beige/silver coat colors, franchise-only `ballistic
  coat`, and zero-use `eisenhower jacket` unshipped. Live zero-use `black
  leather jacket` becomes a recoverable retirement candidate in favor of the
  independently useful `black jacket` plus `leather jacket` facts; nothing is
  deleted in this checkpoint.
- Seventeen typed relationships, one Cardigan pattern policy with two exact
  values, 18 holds, and eight identity reviews preserve garment, construction,
  pattern, wear-state, damage, nudity, object-content, occupation, and real-
  event scope. The deterministic result contains 13,759 live Tags, 13,297 live
  reviewed identities from 13,392 historical decisions across 127 cohorts,
  zero placeholder notes, and 28,864 valid saved relationships. Of 514
  historical existence candidates, 285 now have explicit outcomes and 229
  remain: 52 are already live and 177 are not shipped. No Image Knowledge, raw
  evidence, Metadata, TXT, image, or user file is changed.

- Resolved the complete 18-name Wings existence queue for `KM-04` /
  `BUG-007`. Fifteen canonical identities add winged-heart symbol and tattoo,
  wing-decorated bag, wing print and tattoo, excessive count, bowed posture,
  one-pair sharing, severing, biting, prehensile use, iridescence, inverted
  orientation, wing amputation, and deliberate concealment vocabulary. The
  already-reviewed `wing cape` identity is reused, while `winged backpack`
  and `羽リュック` become Other Names for `winged bag`.
- Kept ambiguous router `artificial wings` and undefined `wings as legs`
  unshipped. Twelve typed relationships, 15 holds, and 16 identity reviews
  preserve symbol, tattoo, print, object, anatomy, count, posture, damage,
  action, finish, orientation, and absence scope. In particular, wing symbols,
  prints, tattoos, and bag decorations never imply anatomical `wings`;
  `severed wings` and `wing amputee` remain non-projecting rather than emitting
  generic limb-loss vocabulary; and `iridescent wings` does not detach an
  image-wide iridescent or multicolored judgment.
- The deterministic result contains 13,741 live Tags, 13,279 live reviewed
  identities from 13,374 historical decisions across 126 cohorts, zero
  placeholder notes, and 28,837 valid saved relationships. Of 514 historical
  existence candidates, 258 now have explicit outcomes and 256 remain: 53 are
  already live and 203 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete 19-name Cape, Capelet, and Cloak existence queue for
  `KM-04` / `BUG-007`. Eighteen canonical identities add supported argyle,
  gradient, stripe, check, multicolor, trim, collar, one-shoulder, protective,
  makeshift-covering, overhead-shelter, and fantasy-function vocabulary. The
  existing `no cape` identity now also owns the maintained `no capelet` and `no
  cloak` compatibility names; `side capelet` and `invisibility cloak` gain
  three other source-compatible names.
- Seventeen typed relationships, six scoped pattern compositions, 18 holds,
  and 14 identity reviews preserve the exact visible target. In particular,
  `blanket cape` remains a blanket rather than a purpose-built cape, `barber
  cape` does not imply capelet, poncho, occupation, or an active haircut, and
  an `invisibility cloak` does not automatically suggest `invisible` unless
  the image independently establishes that the effect is active.
- The deterministic result contains 13,726 live Tags, 13,264 live reviewed
  identities from 13,359 historical decisions across 125 cohorts, zero
  placeholder notes, and 28,823 valid saved relationships. Of 514 historical
  existence candidates, 240 now have explicit outcomes and 274 remain: 54 are
  already live and 220 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete remaining 21-name Tail existence queue for `KM-04` /
  `BUG-007`. Sixteen image-groundable identities now cover distinct gold and
  silver tail appearance; fantasy tail-tip anatomy; tail-mediated acts;
  reciprocal biting; four tail accessories; two support or partner-wrap poses;
  anus-specific insertion; and dinosaur-like tail form. `animal tail` and
  `butt plug tail` are now Other Names of `tail` and `anal tail`, while the
  already-reviewed `tail insertion` identity is reused.
- Kept undefined `penis tail` and meaning-ambiguous `tail removed` unshipped.
  Seventeen typed broader or necessary-fact relationships, two scoped color
  compositions, 16 holds, and 14 identity reviews keep colors, ordinary
  anatomy, objects, species, acts, poses, and consent context attached to the
  exact Tail concept. `tail rape` is explicitly limited to fictional fantasy
  or consensual-non-consent context and never asserts a real person or event;
  the obvious `anal tail` and `tail insertion` sensitivity records are now
  reviewed as explicit sexual activity.
- The deterministic result contains 13,708 live Tags, 13,246 live reviewed
  identities from 13,341 historical decisions across 124 cohorts, zero
  placeholder notes, and 28,795 valid saved relationships. Of 514 historical
  existence candidates, 221 now have explicit outcomes and 293 remain: 55 are
  already live and 238 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete 16-name Bra/Underwear existence queue for `KM-04` /
  `BUG-007`. Four image- or context-groundable identities now cover a
  hand-shaped `clutching bra`, rigid-cup `underwire bra`, the February 14
  `fundoshi day` theme, and pregnancy-accommodating `maternity underwear`.
  `bra hat` and `wedding lingerie` are now Other Names of `bra on head` and
  `bridal lingerie`; the already-approved `beltbra` merge continues to resolve
  recoverably to `belt bra`.
- Kept nine unstable, ambiguous, undefined, or vocabulary-relative labels
  unshipped. This includes preserving `shell bra` for review instead of
  flattening a possibly top-only garment into CollectiGen's complete `shell
  bikini` identity, and withholding `tentacle underwear` until examples can
  distinguish a living or tentacle-made garment from tentacles interacting
  with ordinary underwear. Three typed broader relationships, four holds, and
  four identity reviews prevent garment details, calendar themes, wearer
  states, anatomy, and actions from becoming detached suggestions.
- The deterministic result contains 13,692 live Tags, 13,230 live reviewed
  identities from 13,325 historical decisions across 123 cohorts, zero
  placeholder notes, and 28,772 valid saved relationships. Of 514 historical
  existence candidates, 200 now have explicit outcomes and 314 remain: 56 are
  already live and 258 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete 21-name Panties existence queue for `KM-04` /
  `BUG-007`. Eight image-groundable identities now cover argyle, denim,
  pinstripe, and ordered-rainbow appearance; bat- and rabbit-ear construction;
  improvised mask panties; and two visible pairs worn in layers. `panty`, `panty
  cap`, and `panty hose` are now Other Names of `panties`, `panties on head`,
  and `pantyhose` rather than competing concepts.
- Kept seven ambiguous or deprecated labels unshipped and recorded `hand down
  panties` plus `hand in panties` as recoverable retirement candidates in favor
  of owner-specific interactions. The already-approved `panties removed` merge
  remains recoverable through `unworn panties`. Eight typed relationships, two
  scoped modifier compositions, eight holds, and four identity reviews preserve
  garment detail without suggesting detached colors, patterns, materials,
  masks, animal anatomy, or an actual rainbow.
- The deterministic result contains 13,688 live Tags, 13,226 live reviewed
  identities from 13,321 historical decisions across 122 cohorts, zero
  placeholder notes, and 28,760 valid saved relationships. Of 514 historical
  existence candidates, 184 now have explicit outcomes and 330 remain: 56 are
  already live and 274 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the remaining 25-name Animal Ears existence queue for `KM-04` /
  `BUG-007`. Twenty-two maintained, image-groundable identities now cover
  three scoped ear accessories, eighteen species-like ear forms, and the fake
  `pikachu ears` design; `rabbit ear hairband` was already complete from the
  Hairband audit. `small ears` remains unshipped because it has no maintained
  definition or examples and no stable cross-species size baseline, while the
  deprecated `komainu ears` label routes to the visible `dog ears` or `lion
  ears` shape.
- Added 22 reviewed broader or entailment records and 21 explicit holds.
  Species-like ears browse beneath `animal ears` without implying a complete
  species identity; helmets, piercings, and headphones preserve their object
  context instead of emitting detached real ears, spikes, colors, or costume
  roles. The four maintained Other Names include `oryx ears` for `gazelle
  ears` plus Japanese or Chinese compatibility spellings.
- The deterministic result contains 13,680 live Tags, 13,218 live reviewed
  identities from 13,313 historical decisions across 121 cohorts, zero
  placeholder notes, and 28,747 valid saved relationships. Of 514 historical
  existence candidates, 163 now have explicit outcomes and 351 remain: 58 are
  already live and 293 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the remaining 25-name Footwear existence queue for `KM-04` /
  `BUG-007`. Twenty-three live, deprecated type-unspecified or holiday routers
  are now explicit retirement candidates rather than being mislabeled as
  unshipped vocabulary. They remain searchable and import-compatible until the
  recoverable stable-ID removal workflow reviews them; this checkpoint deletes
  nothing.
- Recorded `spats` as an existing Other Name of `bike shorts` and added the one
  supported exact identity, `winged slippers`. Its broader `slippers` relation
  supports search while an explicit hold prevents decorative footwear wings
  from suggesting anatomical `wings`, `flying`, or the deprecated `winged
  footwear` router.
- The deterministic result contains 13,658 live Tags, 13,196 live reviewed
  identities from 13,291 historical decisions across 120 cohorts, zero
  placeholder notes, and 28,721 valid saved relationships. Of 514 historical
  existence candidates, 138 now have explicit outcomes and 376 remain: 59 are
  already live and 317 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved a second 53-name `KM-04` / `BUG-007` existence milestone. The 41
  previously researched source-less candidates now have explicit ledger
  outcomes—26 already exist and 15 are covered by approved merge redirects—and
  all 12 outstanding Headwear/Hood candidates have case-by-case dispositions.
  Maintained, visually specific `boar hood`, `orca hood`, and `striped hood`
  become canonical Tags; nine ambiguous or unsupported lexical combinations
  are deliberately not added.
- Added three hood hierarchy/entailment records, one `striped` modifier-value
  composition, and three explicit automation holds. Animal-shaped hoods remain
  searchable beneath `animal hood` without implying a boar or orca subject,
  while `striped hood` composes with `hood` and `striped headwear` without
  implying a tiger motif. Hood pattern policy now admits the maintained
  `striped` value but does not synthesize unattested gradient, plaid, polka-dot,
  print, two-tone, fur, gold, or silver combinations.
- The deterministic result contains 13,657 live Tags, 13,195 live reviewed
  identities from 13,290 historical decisions across 119 cohorts, zero
  placeholder notes, and 28,720 valid saved relationships. Of 514 historical
  existence candidates, 113 now have explicit outcomes and 401 remain: 82 are
  already live and 319 are not shipped. No Image Knowledge, raw evidence,
  Metadata, TXT, image, or user file is changed.

- Resolved the complete 60-name Hat-family existence queue for the `KM-04` /
  `BUG-007` post-merge reassessment. Fifty-seven distinct, image-groundable
  canonical Tags now cover cultural and occupational headwear, hat actions,
  animal-shaped hats, and scoped hat ornaments; `fez hat` is an Other Name for
  `fez`, `cabbie hat` and `hat removed` retain their approved merge redirects,
  and `holding unworn helmet` reuses the existing identity.
- Added 56 reviewed Hat hierarchy/entailment records and 24 explicit holds.
  These preserve useful search and generation structure without inferring a
  wearer's culture, occupation, species, event, holiday, or character identity
  from headwear or a small ornament. The deterministic result contains 13,654
  live Tags, 13,192 live reviewed identities from 13,287 historical decisions
  across 118 cohorts, zero placeholder notes, and 28,716 valid saved
  relationships.
- Corrected the whole-vocabulary audit to distinguish 514 historical existence-
  review candidates from explicit case-by-case outcomes. Sixty now have checked
  dispositions (56 added canonically, one added as an alias, two already
  merged, and one already present); 454 still lack the new explicit disposition
  record. No Image Knowledge, raw evidence, Metadata, TXT, image, or user file
  is changed, and this focused data/compiler milestone leaves `KM-04` open.

- Applied the 95 approved `KM-04` / `BUG-007` duplicate identities through one
  recoverable shipped-default transaction. Each historical donor stable ID is
  now a tombstone with a durable redirect to its reviewed survivor, while the
  donor's canonical spelling remains a non-projecting Other Name for exact
  search, import, and historical compatibility. Locally restored or edited
  donor records remain user authority and are not silently deleted.
- Rebuilt default relationships against the post-merge identity graph and made
  historical or user-authored donor endpoints resolve to their survivor in
  memory without rewriting the stored evidence. Relations that collapse to a
  self-edge are disabled in that effective view. The checked result contains
  13,597 live Tags, including 13,135 live reviewed identities derived from all
  13,230 historical decisions, and 28,650 saved relationships: 28,642 compiled
  defaults plus eight independently managed records. The two default files use
  one backup/read-back/rollback manifest; no Image Knowledge, raw evidence,
  Metadata, TXT, image file, or user relationship file is rewritten. Public-
  source validation now treats redirects as canonical lifecycle authority and
  exports the reviewed merge manifest, compiler, and matching post-merge
  relationship defaults together rather than accepting a mixed graph.

- Completed the first deliberate identity-reconciliation gate for the `KM-04`
  / `BUG-007` whole-vocabulary audit. All 137 prior merge candidates now have
  one checked disposition: 95 are approved as true duplicate identities for a
  subsequent recoverable merge, 27 remain separate promptable meanings, and 15
  ambiguous legacy labels remain compatibility-only without an unsafe
  redirect. The checked manifest fails on a missing, duplicate, unexpected, or
  non-live endpoint.
- Preserved distinctions that improve image identification and generation even
  where narrower community vocabularies collapse them: `hairclip` versus
  `hairpin`, `baozi` versus broader `steamed bun`, `teal eyes` versus `aqua
  eyes`, `jaguar print` versus `leopard print`, generic `front zipper swimsuit`
  versus the Realise design, and era content versus decade rendering style.
  Ambiguous `x`, `record`, `normal suit`, `newhalf`, and age-sensitive `cum on
  boy` do not manufacture a canonical meaning. No stable ID, Image Knowledge,
  raw evidence, user override, or image file changes in this report-first gate.

- Added the first complete-vocabulary `KM-04` / `BUG-007` sanity gate. All
  13,692 live Tags now resolve deterministically to 13,230 reviewed semantic
  decisions, 461 generated Copyright/Series source identities, or the one
  reviewed foundation record. The gate also verifies zero blank or boilerplate
  notes, 137 unique recoverable merge candidates with live endpoints, 514
  existence-review names, and structural validity of all saved relationships.
- Replaced silent duplicate-ID shadowing in the shipped relationship build with
  explicit fail-closed reconciliation. Seventy-three older compatibility
  projections are now deliberately superseded by reviewed semantic authority;
  every other compiler collision blocks the build. Counts now distinguish
  28,624 emitted records, 28,551 unique compiled defaults, eight independently
  managed records, and 28,559 saved relationships.
- Removed three stale vague projections: `female child` and `male child` no
  longer imply ambiguous `young`, while `covering own ears` no longer emits the
  compatibility umbrella `covering`. `Spooning` now entails canonical `lying`
  rather than misspelled compatibility vocabulary `laying`. The corrected
  `imminent orgasm` spelling also replaces its superseded spelling in the merge
  queue. No merge or Image Knowledge change is applied.

- Completed the protected Character Identity / Character Outfit note boundary
  for `KM-04` / `BUG-007`. All 2,906 formerly boilerplate records now have
  concise source-, owner-, and variant-aware Meaning & Usage notes that keep
  exact identity, named outfit, component garment, visible trait, and art style
  separate for image identification, search, generation prompts, and
  target-specific training.
- Matched 2,755 records to typed Character Knowledge by stable identity or exact
  normalized name and conservatively reviewed the 151 unlinked exceptions.
  One hundred thirty generic cosplay, costume, uniform, alternate-design, armor,
  and swimsuit records move out of the protected identity boundary into their
  ordinary visual Categories. `mod3 (girls' frontline)` is an Alternate rather
  than an identity by itself.
- Eight obvious duplicate character spellings—`annie leonhardt`, `christa
  renz`, `d. va (overwatch)`, `gawr gura (vtuber)`, `glaceon (pokemon)`,
  `kamado tanjirou (demon slayer)`, `leafeon (pokemon)`, and `lucy heartfilia
  (fairy tail)`—are searchable non-projecting compatibility records and enter
  recoverable merge review. No destructive merge or image-data change occurs.
- Cumulative coverage is now 13,230 decisions across 117 cohorts, with 2,019
  reviewed additions, 5,219 holds, 2,542 identity reviews, and 137 merge
  candidates. The effective 13,692-Tag vocabulary has 238 effectively
  Uncategorized compatibility records and zero blank or boilerplate notes.
  Deterministic compilation remains at 28,627 relationships: 20,722 Other
  Names, 5,095 Broader Tags, 1,367 Also Means groups, 239 Allowed Details
  policies, 1,153 Modifier Values, and 51 Contrary Values. This remains a
  data-focused partial milestone at app version 0.80.14; deliberate merge
  application and the final whole-vocabulary sanity reconciliation remain open,
  while layout, scale, packaging, and full-application gates are not relevant.

- Completed the thirteenth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 147 remaining non-character placeholder-note Tags now
  have concise image-identification, search-aware, generation-aware, and
  training-aware Meaning & Usage notes. The remaining 2,906 boilerplate notes
  belong exclusively to protected character identities and outfits.
- Reconciled the final mixed semantic families across age-relative portrayals,
  canonical alternates, reaction symbols, biting/kissing/licking and pulling,
  blood, absent anatomy, intimate anatomy and objects, wet/dirty states,
  vehicles, and the last source identities. Broad or ambiguous compatibility
  terms—including `teen`, `young`, `missing limb`, and the damaged `k|da
  (league of legends)` spelling—remain searchable but cannot manufacture image
  facts, suggestions, or positive training tokens.
- Added 80 reviewed semantic paths, 36 non-inference holds, 14 pairwise identity
  reviews, and two same-character contrary policies. Four likely duplicate
  spellings—`ear biting`, `glove biting`, `lip biting`, and damaged `k|da
  (league of legends)`—enter recoverable merge review without applying a
  destructive merge. The `child` record no longer implies broad `young`, and
  its note explicitly prevents sexualized or explicit preadolescent vocabulary
  from being inferred from ordinary child presence.
- Cumulative coverage is now 10,324 decisions across 116 cohorts, with 2,019
  reviewed additions, 5,219 holds, 2,534 identity reviews, and 129 merge
  candidates. The effective 13,692-Tag vocabulary has 230 effectively
  Uncategorized compatibility records and 2,906 blank or boilerplate notes,
  all protected character records. Deterministic compilation reports 28,627
  relationships: 20,722 Other Names, 5,095 Broader Tags, 1,367 Also Means
  groups, 239 Allowed Details policies, 1,153 Modifier Values, and 51 Contrary
  Values. This remains a data-focused partial milestone at app version 0.80.14;
  no layout, scale, packaging, or full-application gate is relevant.

- Completed the twelfth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 44 remaining placeholder-note Tags across theme and
  mood, art style and realism, surface appearance, striped patterns, shapes and
  symbols, length, and size now have concise image-identification,
  search-aware, generation-aware, and training-aware Meaning & Usage notes.
  Added a distinct `low resolution` identity so measurable resolution no
  longer aliases the subjective `low quality` judgment.
- Separated Art Style & Medium and Realism & Rendering from Theme & Mood;
  moved the physical `anchor` to Objects; created a policy-aware Image Quality
  Category; and documented Patterns, Striped Patterns, Shapes & Symbols,
  Surface Appearance, Length, and Size as scoped vocabulary. Removed the
  corrupted `80???` and `90???` aliases plus both incorrectly attached
  low-resolution aliases from `low quality`. The misspelled `metalic` record is
  compatibility-only and a recoverable merge candidate for `metallic luster`.
- Added eight safe semantic groups, 33 non-inference holds, 14 pairwise
  identity reviews, and four scoped contrary policies. `photorealistic`
  retains `realistic`, `dark fantasy` retains `fantasy`, `cyberpunk` retains
  `science fiction`, and exact stripe variants retain the striped pattern for
  search; vague parent styles, genre cues, symbols, colors, sizes, lengths,
  finishes, provenance, and quality judgments are not detached into training
  output or image suggestions.
- Cumulative coverage is now 10,177 decisions across 115 cohorts, with 2,019
  reviewed additions, 5,183 holds, 2,520 identity reviews, and 125 merge
  candidates. The effective 13,692-Tag vocabulary has 222 effectively
  Uncategorized records and 3,053 blank or boilerplate notes: 2,906 protected
  character records and 147 remaining non-character records. Deterministic
  compilation reports 28,547 relationships: 20,723 Other Names, 5,020 Broader
  Tags, 1,363 Also Means groups, 239 Allowed Details policies, 1,153 Modifier
  Values, and 49 Contrary Values. This remains a data-focused partial milestone
  at app version 0.80.14; no layout, scale, packaging, or full-application gate
  is relevant.

- Completed the eleventh large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 62 remaining placeholder-note Tags across viewpoint and
  framing, in/under spatial relations, interiors, outdoor and background scene
  elements, dark lighting and darkness phenomena, shade and shadow, day phases,
  and furniture now have concise image-identification and generation-aware
  Meaning & Usage notes. Added the maintained `deck chair`, `immersed`, and
  `partially immersed` identities exposed by deprecated compatibility routers.
- Renamed **Camera Angle** to **Viewpoint & Framing**, separated ordinary `dark`
  lighting from supernatural `darkness`, and documented Scene, Location,
  Background, Time, Furniture, In, Under, Indoors, Outdoors, Shade, and Shadow
  Category boundaries. Vehicle interiors and `underwater` are Locations;
  `invisible chair` is a seated pose; `reflective floor` is a background surface;
  and `drop shadow` is a graphic composition effect. Deprecated `beach chair`,
  `interior`, and `in water`, plus ambiguous `bust shot`, remain searchable but
  cannot create related suggestions or training tokens.
- Added 35 reviewed semantic groups, 31 non-inference holds, and 19 pairwise
  identity reviews, with no Allowed Details, modifier compositions, or merge
  candidates. Exact containment retains its visible vessel, furniture retains
  its construction, dawn and dusk retain twilight, and shade and shadow remain
  distinct; camera position, broad scene context, activity, roles, disability,
  material, and detached color are never inferred.
- Cumulative coverage is now 10,132 decisions across 114 cohorts, with 2,018
  reviewed additions, 5,150 holds, 2,506 identity reviews, and 124 merge
  candidates. The effective 13,691-Tag vocabulary has 221 effectively
  Uncategorized records and 3,097 blank or boilerplate notes: 2,906 protected
  character records and 191 remaining non-character records. Deterministic
  compilation reports 28,540 relationships: 20,726 Other Names, 5,012 Broader
  Tags, 1,363 Also Means groups, 239 Allowed Details policies, 1,153 Modifier
  Values, and 47 Contrary Values. This remains a data-focused partial milestone
  at app version 0.80.14; no layout, scale, packaging, or full-application gate
  is relevant.

- Completed the tenth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 92 remaining placeholder-note Tags across armor,
  uniforms and roles, sailor and police attire, chef headwear, jewelry and
  rings, headphones, body wraps, upper-body garments, mittens, and reusable
  materials now have concise image-identification and generation-aware Meaning
  & Usage notes. Four maintained sailor-collar identities add aqua, yellow,
  multicolored, and gradient treatments.
- Separated occupational sailors, policemen, and policewomen from garment
  Categories; moved sailor collars, hats, shirts, badges, chef hats, body gems,
  piercings, and other outliers to their semantic homes; and renamed the
  remaining school-garment family **Sailor-Style Uniforms**. Deprecated or
  noncanonical `black crop top`, `black uniform`, and `cloth` remain searchable
  compatibility vocabulary but cannot create suggestions or training tokens.
  `Cotton` and `plastic` remain conservative material values that require
  trusted material evidence rather than texture or color guesses.
- Added 71 reviewed semantic groups, four Allowed Details policies, 22 scoped
  Modifier Values, 28 non-inference holds, and 18 identity reviews. No merge is
  proposed in this cohort. Armor, sailor-collar, tube-top, and mitten colors
  remain attached to their exact garments; material values never become
  detached image-wide suggestions; roles do not manufacture uniforms or
  equipment; and sport or seasonal uniforms do not manufacture activities,
  teams, weather, or settings.
- Cumulative coverage is now 10,067 decisions across 113 cohorts, with 2,015
  reviewed additions, 5,119 holds, 2,487 identity reviews, and 124 merge
  candidates. The effective 13,688-Tag vocabulary has 217 effectively
  Uncategorized records and 3,159 blank or boilerplate notes: 2,906 protected
  character records and 253 remaining non-character records. Deterministic
  compilation reports 28,505 relationships: 20,726 Other Names, 4,987 Broader
  Tags, 1,353 Also Means groups, 239 Allowed Details policies, 1,153 Modifier
  Values, and 47 Contrary Values. This remains a data-focused partial milestone
  at app version 0.80.14; no layout, scale, packaging, or full-application gate
  is relevant.

- Completed the ninth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 97 remaining placeholder-note Tags across body fur,
  anthropomorphic/furry/feral body types, general appearance, braids,
  ponytails, buns, sidelocks, hair length/absence, beards, makeup, and wings
  now have concise image-identification and generation-aware Meaning & Usage
  notes. Six maintained identities add `donut hair bun`, `fur tuft`, `gradient
  fur`, `striped fur`, `ugly bastard`, and `very long braid`.
- Renamed Fur to **Body Fur**, Missing Hair to **Hair Absence**, and supplied
  missing Category scopes and exact bases. Ambiguous or retired `fur`, `fur
  tufts`, `multiple arms`, `ugly man`, `french braid`, `long braid`, `doughnut
  hair bun`, `no hair`, `red lipstick`, and `large wings` become non-projecting
  compatibility vocabulary; `japari bun` moves to Food, `braided ponytail` to
  Braid, and other anatomy, body-type, head-state, and hairstyle outliers move
  to their semantic homes.
- Added 73 reviewed semantic groups, two Allowed Details policies, six scoped
  Modifier Values, 16 non-inference holds, and 23 identity reviews. Seven true-
  duplicate or maintained-alias pairs enter recoverable merge review without
  applying a merge. Exact fur colors and treatments imply only `body fur`; they
  do not emit detached image-wide color tokens. `Furry hybrid` remains one
  mixed-species body identity, separate from multi-character `mixed species`
  and relationship/act `interspecies`, while `fur tuft` remains separate from
  animal-ear fluff, ear-tip tufts, and neck ruffs.
- Cumulative coverage is now 9,971 decisions across 112 cohorts, with 2,011
  reviewed additions, 5,091 holds, 2,469 identity reviews, and 124 merge
  candidates. The effective 13,684-Tag vocabulary has 214 effectively
  Uncategorized records and 3,251 blank or boilerplate notes: 2,906 protected
  character records and 345 remaining non-character records. Deterministic
  compilation reports 28,408 relationships: 20,726 Other Names, 4,918 Broader
  Tags, 1,351 Also Means groups, 235 Allowed Details policies, 1,131 Modifier
  Values, and 47 Contrary Values. This remains a data-focused partial milestone
  at app version 0.80.14; no layout, scale, packaging, or full-application gate
  is relevant.

- Completed the eighth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 76 remaining placeholder-note Tags across censorship,
  blur, crop/frame exclusion, visible text, attribution and watermarks, comic
  layout, optical/perspective effects, render treatments, and sensitivity
  ratings now have concise image-identification and generation-aware Meaning &
  Usage notes. Six maintained identities add `6koma`, `censored identity`,
  `convenient hair`, `gradient text`, `multicolored text`, and `rainbow text`.
- Renamed the affected organizational Categories to **Attribution &
  Watermarks**, **Optical & Perspective Effects**, **Censorship**, and **Body
  Cropping & Frame Exclusion**, supplied their missing scope descriptions, and
  removed unsafe generic bases. Source-state `cropped`, ambiguous `colored
  text`, and retired `hair censor`, `identity censor`, and `tail censor` become
  non-projecting compatibility vocabulary. `Soft shading` and `thick outline`
  move to Artstyle, while singular and plural foot-out-of-frame forms now share
  the frame-exclusion family.
- Added 42 reviewed semantic groups, 27 non-inference holds, and 26 identity
  reviews. The three retired censor names are recoverable merge candidates for
  `convenient hair`, `censored identity`, and `convenient tail`; no merge is
  applied. Removed three stale whole-image Contrary Values from `uncensored`:
  current guidance permits one region to remain uncensored while another is
  censored. Sensitivity labels remain filtering/export facts rather than
  ordinary training tokens, and attribution remains searchable without being
  mistaken for creator identity or concept-training content.
- Cumulative coverage is now 9,868 decisions across 111 cohorts, with 2,005
  reviewed additions, 5,075 holds, 2,446 identity reviews, and 117 merge
  candidates. The effective 13,678-Tag vocabulary has 204 effectively
  Uncategorized records and 3,348 blank or boilerplate notes: 2,906 protected
  character records and 442 remaining non-character records. Deterministic
  compilation reports 28,328 relationships: 20,726 Other Names, 4,847 Broader
  Tags, 1,350 Also Means groups, 233 Allowed Details policies, 1,125 Modifier
  Values, and 47 Contrary Values. This remains a data-focused partial milestone
  at app version 0.80.14; no layout, scale, packaging, or full-application gate
  is relevant.

- Completed the seventh large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 20 remaining placeholder-note Tags directly in the
  former Bottoms Category now have concise identification and generation
  boundaries. The Category is renamed **Lower-Body Apparel**, describes its
  waist/hip/leg/foot scope, and deliberately has no generic base because both
  `bottoms` and `legwear` are too ambiguous to become automatic image facts.
  Eight maintained exact identities fill the seam-direction, heel-opening,
  animal-band, and printed-legging gaps. `Print legwear` becomes a deprecated
  compatibility router to exact garment-scoped vocabulary, while source-less
  `matching purple bottoms` remains preserved but non-projecting until an exact
  garment and matching counterpart are known. Ten reviewed semantic groups,
  17 holds, and 17 pairwise identity reviews preserve exact garment
  construction without detaching colors, patterns, materials, animals,
  anatomy, roles, or events. No Allowed Details, Modifier Values, Contrary
  Values, or merge candidate is justified.
- Cumulative coverage is now 9,786 decisions across 110 cohorts, with 1,999
  reviewed additions, 5,048 holds, 2,420 identity reviews, and 114 merge
  candidates. The effective 13,672-Tag vocabulary has 199 effectively
  Uncategorized records and 3,424 blank or boilerplate notes: 2,906 protected
  character records and 518 remaining non-character records. Deterministic
  compilation reports 28,289 relationships: 20,726 Other Names, 4,805 Broader
  Tags, 1,350 Also Means groups, 233 Allowed Details policies, 1,125 Modifier
  Values, and 50 Contrary Values. This is a data-only partial milestone at app
  version 0.80.14; no UI, layout, scale, or full-application gate is relevant.
- Completed the sixth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 68 remaining placeholder-note Tags across Clothing
  Cutouts, Missing Apparel, Covered / Obscured, Apparel Pull, Clothing
  Modifications, and Pulling now have concise image-identification and
  generation-aware Meaning & Usage notes. Thirteen maintained exact cutout
  identities close clear location and shape gaps without combinatorial
  expansion.
- Clothing Cutouts now uses exact `clothing cutout` as its Category Base;
  Pulling uses `pulling` instead of the vague `pull`; Missing Apparel, Covered /
  Obscured, and mixed Clothing Modifications deliberately have no generic Base
  Tag. `Leash pull`, `partially undressed`, and broad `torn` move to Pulling,
  Missing Apparel, and Effects respectively. Ambiguous `cutout`, `rolled up`,
  and bare `baggy`, `tight`, and `pull` wording become silent compatibility
  vocabulary.
- Added 40 reviewed relationship groups, 22 non-inference holds, and 20
  pairwise identity reviews. Removed legacy `bare back` → `back`, `bare legs`
  → `legs`, and `covered navel` → `navel` projections so scoped visibility or
  covered-contour facts do not become vague anatomy suggestions. Five true-
  duplicate candidates are recorded for recoverable review—`argyle cutout` →
  `diamond cutout`, `breast cutout` → `breast cutouts`, `baggy` → `baggy
  clothes`, `tight` → `tight clothes`, and `pull` → `pulling`—without applying
  any merge.
- Cumulative coverage is now 9,758 decisions across 109 cohorts, with 1,991
  reviewed additions, 5,031 holds, 2,403 identity reviews, and 114 merge
  candidates. The effective 13,664-Tag vocabulary has 197 effectively
  Uncategorized records and 3,444 blank or boilerplate notes: 2,906 protected
  character identity/outfit records and 538 remaining non-character records.
  Deterministic compilation reports 28,277 relationships: 20,724 Other Names,
  4,797 Broader Tags, 1,348 Also Means groups, 233 Allowed Details policies,
  1,125 Modifier Values, and 50 Contrary Values. Application version remains
  0.80.14; this data-only semantic checkpoint does not warrant visual, scale,
  or full-application testing.

- Completed the fifth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 45 remaining placeholder-note Tags in Weapon, Gun, and
  Sword now have concise image-identification and generation-aware Meaning &
  Usage notes. The pass adds maintained `heavy machine gun` and `holding sword
  behind back` identities and distinguishes weapon identity from containers,
  ammunition, handling, firing, effects, operator role, target, franchise, and
  harm.
- Moved `magazine (weapon)`, `weapon bag`, and `weapon case` to Objects;
  firearm and saber identities to Gun and Sword; and ambiguous `beam saber`,
  `holstered weapon`, and `sword behind back` to silent compatibility
  vocabulary. Sword now has an exact `sword` Category Base; Gun deliberately
  inherits the broader Weapon base because it contains both conventional and
  directed-energy forms. `Beam saber` → `energy sword` and `holstered weapon`
  → `holstered` are recorded as recoverable merge candidates, not applied.
- Added 42 reviewed relationship groups, 38 non-inference holds, and 19
  pairwise identity reviews. Exact compounds preserve necessary visible facts
  such as smoke, damage, sword identity, or carry geometry without manufacturing
  actions, detached effects, users, settings, species, or narrative context.
  The two added Tags and all 45 reviewed records receive general sensitivity;
  a weapon object alone does not establish violent activity.
- Cumulative coverage is now 9,677 decisions across 108 cohorts, with 1,978
  reviewed additions, 5,009 holds, 2,383 identity reviews, and 109 merge
  candidates. The effective 13,651-Tag vocabulary has 190 effectively
  Uncategorized records and 3,512 blank or boilerplate notes: 2,906 protected
  character identity/outfit records and 606 remaining non-character records.
  Deterministic compilation reports 28,240 relationships: 20,724 Other Names,
  4,764 Broader Tags, 1,344 Also Means groups, 233 Allowed Details policies,
  1,125 Modifier Values, and 50 Contrary Values. Application version remains
  0.80.14; this data-only semantic checkpoint does not warrant visual, scale,
  or full-application testing.

- Completed the fourth large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 121 remaining placeholder-note Tags in Anatomy and its
  animal-genital, anus, areola, armpit, ass, breasts, nail, nipple, fluid,
  partial-visibility, penis, vulva, toenail, and tongue families now have
  concise image-identification and generation-aware Meaning & Usage notes.
  Anatomy remains restricted to fictional content, and explicit anatomy notes
  require clearly adult fictional subjects without inferring age, identity,
  species, nudity, sex acts, consent context, cause, or intent.
- Added the maintained `gigantic penis`, `light nipples`, and `very long tongue`
  identities. Deprecated broad `areola` and underspecified `fake nails` are now
  silent compatibility vocabulary; `penis awe` moves to Expression, `penis
  shadow` to Shadow, worn-condom and hidden-under-clothing spread compounds to
  Sex Objects/context, and `urethra` to the broad Anatomy container. Category
  bases now distinguish exact body-part families from organizational Anatomy,
  Nails, Fluids, Areolae, Peek, and mixed Sex Objects containers that
  deliberately emit no generic image fact. A condom therefore no longer
  becomes a generic `sex toy` suggestion.
- Added 73 reviewed relationship groups, seven Allowed Details policies, ten
  Modifier Values, 31 non-inference holds, and 17 keep-separate identity
  reviews. Size, length, and tongue-color modifiers remain useful structured
  training facts without becoming detached related-tag suggestions; partial
  visibility, covered anatomy, nail color, bodily fluids, shadows, and animal-
  shaped anatomy do not manufacture full exposure, polish, actions, species,
  or sexual context.
- Cumulative coverage is now 9,630 decisions across 107 cohorts, with 1,976
  reviewed additions, 4,971 holds, 2,364 identity reviews, and 107 merge
  candidates. The effective 13,649-Tag vocabulary has 187 effectively
  Uncategorized records and 3,557 blank or boilerplate notes: 2,906 protected
  character identity/outfit records and 651 remaining non-character records.
  Deterministic compilation reports 28,198 relationships: 20,724 Other Names,
  4,731 Broader Tags, 1,335 Also Means groups, 233 Allowed Details policies,
  1,125 Modifier Values, and 50 Contrary Values. Application version remains
  0.80.14; this data-only semantic checkpoint does not warrant visual, scale,
  or full-application testing.

- Completed the third large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 103 remaining placeholder-note Tags in Action,
  Adjusting, Covering, Lifting, Looking, Sitting, and Laying now have concise
  image-identification and generation-aware Meaning & Usage notes. `Throwing
  knife` is correctly treated as a weapon rather than proof of a throwing
  action; body and clothing writing move to Markings and Text; `afloat` moves
  to Pose; and fictional/CNC molestation, sleep-molestation, and transactional
  sexual context move to Sex Acts with explicit evidence boundaries.
- Broad `covering`, ownership-ambiguous `covering mouth`, `lifted by another`,
  `lifted by self`, `looking through legs`, and deprecated `swinging` are now
  silent compatibility vocabulary. The Laying Category keeps its stable ID
  but is displayed as **Lying**, uses exact `lying` as its Base Tag, and records
  `laying` → `lying` as a recoverable merge candidate. Clear compounds such as
  `sitting on bench`, `sitting on desk`, and `sitting on rock` remain useful
  exact generation concepts while retaining their independently meaningful
  sitting and support facts.
- Added 40 reviewed relationship groups and twenty non-inference holds. Exact
  actions may retain necessary visible components such as a door being opened,
  water being sprayed, a phone being viewed, or a bench supporting a seated
  character, while gaze, covering, lift, accident, struggle, and fictional/CNC
  context never manufacture emotion, intent, injury, restraint, consent,
  occupation, nudity, or a sexual act. Action, Adjusting, Covering, Lifting,
  and Looking now explicitly have no Category Base Tag; Sitting uses exact
  `sitting`.
- Cumulative coverage is now 9,506 decisions across 106 cohorts, with 1,973
  reviewed additions, 4,940 holds, 2,347 identity reviews, and 107 merge
  candidates. The effective 13,646-Tag vocabulary has 185 effectively
  Uncategorized records and 3,678 blank or boilerplate notes: 2,906 protected
  character identity/outfit records and 772 remaining non-character records.
  Deterministic compilation reports 28,108 relationships: 20,724 Other Names,
  4,666 Broader Tags, 1,327 Also Means groups, 226 Allowed Details policies,
  1,115 Modifier Values, and 50 Contrary Values. Application version remains
  0.80.14; this data-only semantic checkpoint does not warrant visual, scale,
  or full-application testing.

- Completed the second large already-categorized `KM-04` / `BUG-007`
  second-pass slice: all 102 remaining placeholder-note Tags in Tattoo, Scar,
  Mole, Piercing, Bandaid, Bandage, Facial Mark, and adjacent Markings now have
  concise image-identification and generation-aware Meaning & Usage notes.
  Permanent tattoos, healed scars, isolated moles, applied facepaint, body
  piercings, adhesive patches, wrapped bandages, freckles, and visible stitches
  remain distinct rather than collapsing into one generic marking concept.
- Reviewed 93 scope-safe Broader Tag paths and added ten useful English aliases. Exact
  tattoo motifs do not manufacture objects or symbols; scars and coverings do
  not manufacture injury or medical context; raccoon-like facial marks do not
  establish species; and intimate placements retain reviewed sensitivity
  without becoming censorship, cause, or intent. Nine identity reviews retain
  tattoo/facial-mark, scar/stitches, mole/freckles, bandaid/bandage, piercing,
  and bodypaint boundaries; no merge or combinatorial modifier expansion is
  justified.
- The Markings organizational Category now explicitly has no base Tag, while
  Tattoo, Scar, Bandage, and Bandaid use their exact reviewed family bases.
  Their Category descriptions explain the inference boundary, complementing
  the already exact Mole, Piercing, and Facial Mark bases without making
  Category membership alone a detached image fact.
- Cumulative coverage is now 9,403 decisions across 105 cohorts, with 1,973
  reviewed additions, 4,920 holds, 2,338 identity reviews, and 106 merge
  candidates. The effective 13,646-Tag vocabulary has 178 effectively
  Uncategorized records and 3,781 blank or boilerplate notes: 2,906 protected
  character identity/outfit records and 875 remaining non-character records.
  Deterministic compilation reports 28,068 relationships: 20,724 Other Names,
  4,634 Broader Tags, 1,319 Also Means groups, 226 Allowed Details policies,
  1,115 Modifier Values, and 50 Contrary Values. Application version remains
  0.80.14; this data-only semantic checkpoint does not warrant visual, scale,
  or full-application testing.

- Completed the first large already-categorized second-pass slice for `KM-04`
  / `BUG-007`: 99 image-level Tags across art styles, effects, celebrations,
  lighting, and time vocabulary now have concise image-identification and
  generation-aware Meaning & Usage notes. Forty-eight misplaced records move
  to more defensible Categories, including `after paizuri` to Sex Acts,
  `flashlight` and reusable Christmas items to Objects, greeting phrases to
  Text, `morning` to Time Theme, and HDR rendering to Artstyle.
- Renamed the Light Category to Lighting and removed its broad Base Tag.
  Deprecated ambiguous `light` is now silent compatibility vocabulary, and
  reviewed compilation clears the three stale inline `backlighting`,
  `sidelighting`, and `side lighting` paths that previously recreated the same
  vague suggestion. `Side lighting` / `sidelighting` and `spot lighting` /
  `spotlight` remain recoverable merge candidates rather than duplicate
  training concepts.
- Added the missing canonical `1970s (style)`, `2000s (style)`, and `metallic
  luster` identities. Bare decade names remain import/model compatibility
  vocabulary for their exact style Tags, while numeric 2007–2024 source-year
  metadata no longer masquerades as pixel-identifiable time themes. Holiday
  objects and written greetings stay separately identifiable and do not force
  an entire celebration scene.
- Cumulative coverage is now 9,301 decisions across 104 cohorts, with 1,973
  reviewed additions, 4,900 holds, 2,329 identity reviews, and 106 merge
  candidates. The effective 13,646-Tag vocabulary has 178 effectively
  Uncategorized records and 3,883 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,965 relationships: 20,714 Other Names, 4,541 Broader Tags, 1,319
  Also Means groups, 226 Allowed Details policies, 1,115 Modifier Values, and
  50 Contrary Values. Application version remains 0.80.14; this data/core
  semantic checkpoint warrants the focused semantic suite, not visual, scale,
  or full-application testing.

- Completed the first `KM-04` / `BUG-007` existence-review reconciliation.
  All 43 live non-character Tags that were both queued for existence review and
  still had blank or boilerplate notes now have an observable meaning or an
  explicit silent compatibility disposition. Added the maintained ownership-
  explicit `arm around another's back` pose; legacy, ambiguous, deleted, and
  duplicate wordings remain recoverable vocabulary rather than independent
  suggestion or training facts.
- Added 14 scope-safe semantic groups, 14 holds, one `long tail` Modifier Value,
  and five new identity reviews. Revised `holding eyewear` and `holding helmet`
  from unsupported separate identities to recoverable merge candidates for
  `holding removed eyewear` and `holding unworn helmet`. Exact colors remain
  scoped to garments or eyes; participant-relative poses do not manufacture
  sex, force, or intent; species-shaped ears and tails do not establish a whole
  species.
- Cumulative coverage is now 9,199 decisions across 103 cohorts, with 1,970
  reviewed additions, 4,890 holds, 2,323 identity reviews, and 100 merge
  candidates. The effective 13,643-Tag vocabulary has 150 effectively
  Uncategorized records and 3,982 blank or boilerplate notes, including the
  unchanged protected character identity/outfit backlog. Deterministic
  compilation reports 27,968 relationships: 20,714 Other Names, 4,544 Broader
  Tags, 1,319 Also Means groups, 226 Allowed Details policies, 1,115 Modifier
  Values, and 50 Contrary Values. Application version remains 0.80.14; this
  data-only checkpoint does not warrant visual, scale, or full-application
  testing.

- Fixed the `BUG-007` Category Workspace failure exposed while creating a
  Rosette Markings child Category. A later shipped Tag that still names a
  deliberately disabled default Category now follows that Category's nearest
  active ancestor, or Uncategorized when no active ancestor exists, without
  reviving the tombstone or overriding an explicit per-Tag move. Category
  saves continue to reject structural problems introduced by the current
  change, while unchanged historical health issues no longer prevent an
  unrelated child Category from being created.
- Completed the first focused fur-marking pass for `KM-04` / `BUG-007`.
  `Spotted fur`, `rosette markings`, `leopard rosettes`, `jaguar rosettes`, and
  `cheetah spots` now have concise image-identification notes, reviewed General
  sensitivity, and explicit coat-pattern relationships. Species-pattern Tags
  do not establish species identity, printed fabric, bare-skin markings, or
  detached color facts. Rosette Markings is a child of Markings with no
  Category base, so organization alone cannot create suggestions.
- Cumulative coverage is now 9,155 decisions across 102 cohorts, with 1,969
  reviewed additions, 4,876 holds, 2,318 identity reviews, and 93 merge
  candidates. The effective 13,642-Tag vocabulary still has 127 effectively
  Uncategorized records and 4,025 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,953 relationships: 20,714 Other Names, 4,534 Broader Tags, 1,315
  Also Means groups, 226 Allowed Details policies, 1,114 Modifier Values, and
  50 Contrary Values. Application version remains 0.80.14; this focused
  data/core correction does not warrant a visual, scale, or full-application
  gate.

- Fixed the `BUG-032` multi-library contextual-evidence regression. **All
  libraries** now exposes one aggregate evidence revision and merges each
  scoped library's durable indexed query, so saving **Not on This Image**
  invalidates the existing Tag Encyclopedia result instead of returning its
  stale cached path. Exact raw Metadata and AI observations remain preserved
  as rejected evidence, but the reviewed negative decision immediately removes
  that image from positive tag/category examples and follows library-scope
  changes without a restart or full scan.

- Completed the data-only body-support placement pass for `KM-04` /
  `BUG-007`. All 25 unresolved On Arm, On Face, On Hand, On Lap, On Shoulder,
  and adjacent shoulder-contact records now have observable meanings or
  explicit compatibility dispositions; 21 maintained additions fill exact
  occupant, material, head-rest, lap-object, body-contact, and draped-garment
  gaps.
- Renamed five mixed-purpose Categories to Arm Support / Perching, Material on
  Face, Hand Support / Surface, Lap Support / Contact, and Shoulder Support /
  Contact while retaining their stable IDs. Their bases are explicitly unset,
  preventing exact-name derived anchors from turning person-on-lap, garment,
  hand, leg, or head relations into unrelated broad `on lap` or `on shoulder`
  suggestions. Exact real-animal child Categories retain their own reviewed
  bases.
- Added 54 scope-safe semantic groups. Source-less `on arm`, `on hand`,
  `foot on another's shoulder`, and `leg on another's shoulder`, deprecated
  ambiguous `hands on shoulders`, and shortened `legs on shoulders` are silent
  compatibility vocabulary. One recoverable `legs on shoulders` → `legs on
  another's shoulders` merge candidate is recorded but not applied.
- Cumulative coverage is now 9,150 decisions across 101 cohorts, with 1,964
  reviewed additions, 4,871 holds, 2,314 identity reviews, and 93 merge
  candidates. The effective 13,637-Tag vocabulary has 127 effectively
  Uncategorized records and 4,025 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,948 relationships: 20,714 Other Names, 4,529 Broader Tags, 1,315
  Also Means groups, 226 Allowed Details policies, 1,114 Modifier Values, and
  50 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the data-only On pass for `KM-04` / `BUG-007`. All twenty
  unresolved shipped records now have observable meanings or explicit
  compatibility dispositions, and sixteen maintained additions fill exact
  body-contact, furnishing, structure, surface, and vehicle-placement gaps.
  The Category summary now defines support/contact scope without implying a
  posture, activity, motion, location, or intent.
- Added 33 scope-safe semantic groups. Exact placements retain only the
  supporting target's necessary identity; `on grass` composes to `on ground`
  plus `grass`; and `on one knee` moves to Pose as a posture rather than a
  support-target relation. `on vehicle`, source-less `on liquid`, and source-
  less `on one leg` are silent compatibility vocabulary, so they cannot create
  weak related-Tag suggestions or training facts.
- Added one recoverable, non-applied `on one leg` → `standing on one leg`
  merge candidate. Cumulative coverage is now 9,104 decisions across 100
  cohorts, with 1,943 reviewed additions, 4,837 holds, 2,296 identity reviews,
  and 92 merge candidates. The effective 13,616-Tag vocabulary has 121
  effectively Uncategorized records and 4,050 blank or boilerplate notes,
  including 2,906 protected character identity/outfit records. Deterministic
  compilation reports 27,894 relationships: 20,714 Other Names, 4,501 Broader
  Tags, 1,289 Also Means groups, 226 Allowed Details policies, 1,114 Modifier
  Values, and 50 Contrary Values. Application version remains 0.80.14; no UI,
  layout, or long application gate is warranted for this data-only boundary.

- Completed the data-only On Head / Animal on Head pass for `KM-04` /
  `BUG-007`. All 23 unresolved shipped records now have observable meanings or
  explicit compatibility dispositions, and four maintained additions fill the
  bucket, cake, chibi, and both-hands-on-headphones gaps. The two Category
  summaries now state their placement, occupant, object, and inference
  boundaries.
- Added 36 scope-safe semantic groups. `on head` is the animate-occupant branch;
  `object on head` is the nonliving branch; exact animal, person, food, fruit,
  cake, leaf, towel, bucket, eyewear, goggle, mask, flower, headphone-contact,
  and body-contact Tags preserve only their necessary facts. No detached item,
  activity, emotion, role, sexuality, consent, or narrative context is emitted.
- Kept direct-head and on-headwear placements, one- and two-hand headphone
  contact, growing flowers and hair ornaments, head rests and generic contact,
  and breasts-on-head and breast-smother concepts distinct. Source-less `leg on
  head` and `legs on head` are now silent Uncategorized compatibility
  vocabulary pending recoverable evidence; no merge candidate was created.
- Cumulative coverage is now 9,064 decisions across 99 cohorts, with 1,927
  reviewed additions, 4,813 holds, 2,280 identity reviews, and 91 merge
  candidates. The effective 13,600-Tag vocabulary has 118 effectively
  Uncategorized records and 4,074 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,861 relationships: 20,714 Other Names, 4,496 Broader Tags, 1,261
  Also Means groups, 226 Allowed Details policies, 1,114 Modifier Values, and
  50 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the combined data-only Headwear / Hood / Animal Hood pass for
  `KM-04` / `BUG-007`. All 38 unresolved direct records now have observable
  meanings, `cat hood` moves into Animal Hood, and thirty maintained additions
  fill the supported hood-color set, thirteen animal designs, frilled,
  transparent, two-sided, ribbon-trimmed, horned, hair-through, and hat-over-
  hood gaps. The three Category summaries now state their item, construction,
  state, species, and detached-modifier boundaries.
- Added 49 scope-safe semantic groups, two reviewed Allowed Details policies,
  thirteen exact modifier compositions, and one same-hood Contrary Value.
  Exact hood colors remain scoped compounds, animal designs roll up only to
  `animal hood`, and exact constructions preserve necessary hood, trim,
  frill, layering, or broader-headwear facts without emitting detached colors,
  species, anatomy, roles, garments, or x-ray concepts.
- Kept whole animal-shaped hoods distinct from ears-only animal-ear hoods,
  hats distinct from hoods, artificial horned hoods distinct from real horns
  through a hood, and inner-versus-outer two-sided construction distinct from
  generic multicolor design. Unsupported `headwear removed` is now silent
  Uncategorized compatibility vocabulary rather than being guessed to mean
  unworn, missing, or an action; no merge candidate was created.
- Cumulative coverage is now 9,037 decisions across 98 cohorts, with 1,923
  reviewed additions, 4,792 holds, 2,266 identity reviews, and 91 merge
  candidates. The effective 13,596-Tag vocabulary has 116 effectively
  Uncategorized records and 4,097 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,825 relationships: 20,714 Other Names, 4,478 Broader Tags, 1,243
  Also Means groups, 226 Allowed Details policies, 1,114 Modifier Values, and
  50 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the combined data-only Horns / Horn Style pass for `KM-04` /
  `BUG-007`. All 33 unresolved direct records plus `horned headwear` and `horn
  ring` now have observable meanings, while sixteen maintained additions fill
  aqua and orange colors, direction, size, material, asymmetry, eastern-dragon,
  giraffe, tree, transparency, and horns-through-hood gaps. Horns and Horn Style
  now state their anatomy, construction, accessory, identity, and detached-
  modifier boundaries.
- Added 53 scope-safe semantic groups, two reviewed Allowed Details policies,
  fourteen exact modifier compositions, and three scoped Contrary Values.
  Exact colors and patterns retain horn scope, precise forms roll up to `horns`,
  uneven and mismatched horns specialize different kinds of asymmetry, and real
  horns through headwear remain distinct from artificial horned headwear.
  Thirty-one holds prevent species, folklore identity, powers, detached colors,
  materials, objects, and nearby shapes from becoming automatic suggestions.
- Made the maintained `devil horns` alias explicit without overwriting stable
  identity: the legacy record is silent Uncategorized compatibility vocabulary
  and one recoverable merge candidate for `demon horns`. Oni and demon horns,
  goat and sheep horns, curved and curled horns, size versus placement, and
  crystalline versus generally transparent horns remain separate. Five
  ambiguous or unsupported combinations remain uncreated existence-review
  candidates.
- Cumulative coverage is now 8,969 decisions across 97 cohorts, with 1,893
  reviewed additions, 4,762 holds, 2,256 identity reviews, and 91 merge
  candidates. The effective 13,566-Tag vocabulary has 115 effectively
  Uncategorized records and 4,130 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,760 relationships: 20,714 Other Names, 4,440 Broader Tags, 1,232
  Also Means groups, 224 Allowed Details policies, 1,101 Modifier Values, and
  49 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the data-only Pupil / Sclera pass for `KM-04` / `BUG-007`.
  All 24 unresolved direct Pupil records, seven unresolved direct Sclera
  records, and misplaced `no sclera` now have observable component-specific
  meanings. Twenty maintained additions fill rectangular and symbolic pupil
  shapes plus pink and purple sclera; `clock eyes` moves from general Eyes to
  Pupils with its scope narrowed to a clock-shaped pupil. Eyes, Pupils, and
  Sclera now have concise Category summaries that state their component and
  non-inference boundaries.
- Added 38 scope-safe Broader Tag groups and two same-eye-object Contrary
  Values. Exact symbols roll up to `symbol-shaped pupils`, exact sclera colors
  roll up to `colored sclera`, white pupils roll up to relative brightness,
  and square pupils specialize rectangular pupils. Eighteen holds prevent
  detached colors or symbols, species, emotions, causes, powers, and character
  identities from becoming automatic. The older `power symbol-shaped pupils`
  path now suggests the scoped symbol-pupil parent instead of detached `power
  symbol`.
- Made two questionable scraped identities explicit without deleting history.
  Ordinary `black pupils` is silent Uncategorized compatibility vocabulary
  because black is the non-discriminating default, while source-less `large
  pupils` is silent and recorded as one recoverable merge candidate for
  maintained `dilated pupils`. `Halation pupils` and `moon-shaped pupils`
  remain uncreated existence-review candidates pending a stable rule.
- Cumulative coverage is now 8,918 decisions across 96 cohorts, with 1,877
  reviewed additions, 4,731 holds, 2,246 identity reviews, and 90 merge
  candidates. The effective 13,550-Tag vocabulary has 114 effectively
  Uncategorized records and 4,170 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,677 relationships: 20,703 Other Names, 4,389 Broader Tags, 1,230
  Also Means groups, 222 Allowed Details policies, 1,087 Modifier Values, and
  46 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the data-only reusable Color / Color Theme pass for `KM-04` /
  `BUG-007`. All 23 protected reusable color values and all 14 unresolved
  image-wide color-theme records now explain their exact scope, while ten
  maintained additions fill saturation, neon, warm/cool, color-wheel,
  character-theme, palette-swap, and reversed-palette gaps.
- Kept component colors composition-only: a scoped Tag such as `white flower`
  never suggests or emits detached `white`, and no image-wide theme implies a
  reusable modifier. Added only three necessary palette paths—cool and warm
  colors specialize analogous colors, while neon palette entails saturated and
  cool colors. Forty-six explicit holds preserve every local-color versus
  whole-image boundary and prevent vague palette neighbors from expanding
  automatically.
- Distinguished complementary hue contrast from tonal `high contrast`.
  `Color contrast` is now silent Uncategorized compatibility vocabulary and a
  recoverable merge candidate for canonical `complementary colors`; no merge
  was applied. `Vibrant colors` remains a separate broad generator-facing
  vividness phrase rather than being collapsed into saturated, colorful, or
  neon palette. Dead or underspecified `primary colors` and `gradient theme`
  references remain uncreated existence-review candidates.
- Cumulative coverage is now 8,866 decisions across 95 cohorts, with 1,857
  reviewed additions, 4,713 holds, 2,233 identity reviews, and 89 merge
  candidates. The effective 13,530-Tag vocabulary has 112 effectively
  Uncategorized records and 4,202 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,630 relationships: 20,696 Other Names, 4,351 Broader Tags, 1,230
  Also Means groups, 222 Allowed Details policies, 1,087 Modifier Values, and
  44 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the data-only Hair / Hair Color pass for `KM-04` / `BUG-007`.
  All 29 unresolved direct Hair records plus `alternate hair color` now have
  observable meanings, while 22 maintained additions fill pattern,
  transparency, exact streak-color, arm/leg hair-density, and generator-
  supported dark/light green shade gaps.
- Moved `ahegao` from Hair to Expression and classified its sexualized visual
  context without making orgasm or activity automatic. Moved arm and leg hair
  to Body; retained exact scalp-hair colors, color counts, layouts, and shades
  under Hair. `Gradient streaked purple hair` is now silent Uncategorized
  compatibility vocabulary pending existence or retirement review, while
  silver and platinum-blonde hair remain uncreated review candidates rather
  than guessed aliases.
- Added 49 scope-safe relationship groups, one Allowed Details policy, 17
  Modifier Values, 15 holds, and 20 identity reviews. Exact hair colors and
  arrangements expose only necessary hair-scoped facts: color compounds never
  suggest detached image-level colors, streaks preserve both placement and
  scoped hair color, ahegao exposes only its required visible face components,
  and transparency does not infer x-ray or liquid material. No merge candidate
  is justified.
- Cumulative coverage is now 8,819 decisions across 94 cohorts, with 1,847
  reviewed additions, 4,667 holds, 2,198 identity reviews, and 88 merge
  candidates. The effective 13,520-Tag vocabulary has 111 effectively
  Uncategorized records and 4,239 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,624 relationships: 20,693 Other Names, 4,349 Broader Tags, 1,229
  Also Means groups, 222 Allowed Details policies, 1,087 Modifier Values, and
  44 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the data-only Kimono-family pass for `KM-04` / `BUG-007`. All 26
  unresolved direct Kimono records plus `kimono lift` and `kimono pull` now
  have observable meanings, while 20 maintained additions fill supported
  patterns, trims, garment components, formal subtypes, layering and wear
  states, and the missing `short yukata` and `yukata lift` identities.
- Preserved kimono, casual yukata, formal furisode, outer uchikake, bridal
  shiromuku, trailing susohiki and hiki furisode, ritual shiroshouzoku,
  undergarment juban, decorative han'eri, and Heian karaginu mo as distinct
  training identities. Source-compatible aliases improve intake without
  changing canonical output; no merge candidate is justified.
- Added 47 scope-safe relationship groups, four Allowed Details policies, 22
  Modifier Values, 24 holds, and 20 identity reviews. Exact garment colors,
  patterns, states, actions, and layers suggest only necessary scoped facts;
  reversible compositions do not emit detached raw values, and no path infers
  nudity, anatomy, wearer roles, occasions, cultures, or supernatural
  identities. Gradient and pinstripe kimono stay exact non-compositional
  identities because the current reusable vocabulary lacks an exact standalone
  `gradient` Tag and uses the non-composable `pinstripe pattern` spelling.
- Cumulative coverage is now 8,767 decisions across 93 cohorts, with 1,825
  reviewed additions, 4,652 holds, 2,178 identity reviews, and 88 merge
  candidates. The effective 13,498-Tag vocabulary has 110 effectively
  Uncategorized records and 4,269 blank or boilerplate notes, including 2,901
  protected character identity/outfit records. Deterministic compilation
  reports 27,525 relationships: 20,661 Other Names, 4,314 Broader Tags, 1,215
  Also Means groups, 221 Allowed Details policies, 1,070 Modifier Values, and
  44 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the combined data-only Hairband and Headband pass for `KM-04` /
  `BUG-007`. All 31 unresolved direct records now have observable meanings,
  while 45 maintained additions fill supported colors, patterns, materials,
  decorations, cultural types, actions, wear states, and canonical absence.
  The target vocabulary's over-the-crown hairband versus forehead-wrapping
  headband distinction remains explicit even though ordinary regional English
  often overlaps the two words.
- Added source-compatible `hair band`, `Alice band`, and `head band` aliases,
  plus exact Japanese and Chinese aliases for cat-, rabbit-ear, and hachimaki
  identities. Forehead protector moves from Headband to general Headwear
  because its protective plate need not use a band; chain hairbands, chain
  headbands, and draped head chains remain separate by placement and
  construction.
- Added 72 scope-safe relationship groups, seven Allowed Details policies, 39
  Modifier Values, 20 holds, and 17 identity reviews. Exact colors, patterns,
  lace, fake ears, horns, spikes, flowers, trim, transparency, damage, holding,
  and tying retain accessory scope rather than suggesting detached modifiers,
  anatomy, roles, cultures, activities, or outfit facts. Gold hairband remains
  outside reusable material composition because community usage permits golden
  material while the reusable `gold` value requires actual gold. No merge
  candidate is justified.
- Cumulative coverage is now 8,719 decisions across 92 cohorts, with 1,805
  reviewed additions, 4,628 holds, 2,158 identity reviews, and 88 merge
  candidates. The effective 13,478-Tag vocabulary has 110 effectively
  Uncategorized records and 4,292 blank or boilerplate notes, including 2,901
  protected character identity/outfit records. Deterministic compilation
  reports 27,432 relationships: 20,641 Other Names, 4,281 Broader Tags, 1,201
  Also Means groups, 217 Allowed Details policies, 1,048 Modifier Values, and
  44 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the first combined data-only Socks, Thighhighs, and Pantyhose pass
  for `KM-04` / `BUG-007`. All 57 unresolved direct records now have observable
  meanings, while 47 maintained additions fill supported length, color,
  pattern, material, construction, layering, and wear-state gaps. The missing
  core `over-kneehighs` and `hiphighs` lengths are now explicit rather than
  being flattened into generic thighhighs.
- Separated socks ending at or below the knee, just-above-knee stockings,
  mid-thigh thighhighs, groin-high hiphighs, connected waist-to-toe pantyhose,
  and non-hosiery thighhigh gaiters. Socks, Thighhighs, and Pantyhose now have
  useful Category descriptions and exact own bases. `sock`, `stocking`,
  `stockings`, and `tights` resolve as source-compatible aliases without
  changing canonical training labels.
- Added 108 scope-safe relationship groups, twelve Allowed Details policies,
  59 Modifier Values, 23 holds, and 20 identity reviews. Exact garment colors,
  patterns, lace or latex material, and torn state retain garment scope rather
  than suggesting detached modifiers; black or blue striped thighhighs suggest
  the corresponding scoped color and striped-thighhigh facts. Layering,
  transparency, trim, fishnet, unworn, pull, and `no socks` paths expose only
  facts necessarily visible. Ambiguous `naked socks`, query-only combinations,
  and the unresolved gold color-versus-material collision remain held. No
  merge candidate is justified.
- Cumulative coverage is now 8,643 decisions across 91 cohorts, with 1,760
  reviewed additions, 4,608 holds, 2,141 identity reviews, and 88 merge
  candidates. The effective 13,433-Tag vocabulary has 110 effectively
  Uncategorized records and 4,323 blank or boilerplate notes, including 2,901
  protected character identity/outfit records. Deterministic compilation
  reports 27,303 relationships: 20,630 Other Names, 4,229 Broader Tags, 1,181
  Also Means groups, 210 Allowed Details policies, 1,009 Modifier Values, and
  44 Contrary Values. Application version remains 0.80.14; no UI, layout, or
  long application gate is warranted for this data-only boundary.

- Completed the first combined data-only Cape, Capelet, and Cloak pass for
  `KM-04` / `BUG-007`. All 48 unresolved direct records now have observable
  meanings, while 35 maintained additions complete the standard color families
  and add supported patterns, materials, trims, constructions, wear states,
  actions, and canonical `no cape` absence vocabulary.
- Separated back-only capes, shoulder-length capelets, front-covering cloaks,
  and waist-worn panels. `waist cape` moves to Bottoms instead of implying a
  neck-fastened cape, Cloak gains its missing exact Category base, and all three
  Categories now explain their scope. Floating and shared cape remain
  non-projecting because either cape, capelet, or cloak may satisfy the visible
  state.
- Added 76 scope-safe relationship groups, twelve Allowed Details policies, 50
  Modifier Values, 25 holds, and 14 identity reviews. Colors, patterns, fur,
  and torn state suggest only the exact garment base; trims, hoods,
  transparency, open state, and unworn state project only when necessarily
  visible. Three older two-sided-garment paths now resolve to cape, capelet, or
  cloak rather than suggesting detached `two-sided fabric`. No merge candidate
  is justified.
- Cumulative coverage is now 8,534 decisions across 90 cohorts, with 1,713
  reviewed additions, 4,585 holds, 2,121 identity reviews, and 88 merge
  candidates. The effective 13,389-Tag vocabulary has 110 effectively
  Uncategorized records and 4,393 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 27,117 relationships: 20,623 Other Names, 4,145 Broader Tags, 1,157
  Also Means groups, 198 Allowed Details policies, 950 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first combined data-only Upper Garments pass for `KM-04` /
  `BUG-007`. All 94 unresolved Cardigan, Hoodie, Sweater, Tank Top, and Vest
  records now have observable meanings, and eighteen maintained additions
  complete six standard color families plus ribbed cardigan.
- Corrected semantic outliers rather than sorting by word shape: `bulletproof
  vest` moves to Armor, `virgin killer sweater` moves to Dresses as a
  backless sweater-dress construction, and `virgin destroyer sweater` moves to
  general Clothing as a distinct multi-piece meme outfit. `Tactical vest` is
  retained as an alias of load bearing vest without equating it to ballistic
  armor, a plate carrier, wearer role, weapons, or combat.
- Added 106 scope-safe relationship groups, nine Allowed Details policies, 77
  Modifier Values, 26 holds, and 11 identity reviews. Exact garment colors and
  patterns suggest their cardigan, hoodie, sweater, tank-top, vest, or sweater-
  vest base—not detached colors or patterns. Redundant legacy `hood`
  implications are removed from hoodie and blue hoodie, while genuinely
  compositional hooded, open, cropped, around-waist, armor, and meme-attire
  distinctions remain explicit. No merge candidate is justified.
- Cumulative coverage is now 8,451 decisions across 89 cohorts, with 1,678
  reviewed additions, 4,560 holds, 2,107 identity reviews, and 88 merge
  candidates. The effective 13,354-Tag vocabulary has 110 effectively
  Uncategorized records and 4,441 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,979 relationships: 20,623 Other Names, 4,086 Broader Tags, 1,140
  Also Means groups, 186 Allowed Details policies, 900 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first combined data-only Neck Accessories pass for `KM-04` /
  `BUG-007`. All 112 unresolved Choker, Collar, Collared, Necktie, Scarf, and
  Necklace records now have observable meanings, and seven maintained additions
  complete supported choker, standalone-collar, scarf, and necklace variants.
  Current authority canonicalizes `head scarf` to `headscarf` while preserving
  the old spelling as an alias.
- Separated standalone neck collars from garment constructions: `detached
  collar`, `fur collar`, `fur-trimmed collar`, `high collar`, and `mandarin
  collar` move to Collared, while the ancient Egyptian `usekh collar` moves to
  Necklace. Open and popped collars remain garment states, and the usekh's
  broad multi-row jewelry form does not imply an ordinary collar, rank, role,
  nationality, or supernatural function.
- Added 117 scope-safe relationship groups, six Allowed Details policies, 54
  Modifier Values, 26 holds, and 11 identity reviews. Exact colors and patterns
  suggest only their choker, collar, necktie, or scarf base—not detached values
  or sibling accessories. Motif jewelry retains the accessory rather than
  manufacturing scene objects, while frills, lace trim, pendants, holding,
  between-breasts placement, and pendant-watch identity project only when they
  are necessary visible facts. No merge candidate is justified.
- Cumulative coverage is now 8,339 decisions across 88 cohorts, with 1,660
  reviewed additions, 4,534 holds, 2,096 identity reviews, and 88 merge
  candidates. The effective 13,336-Tag vocabulary has 110 effectively
  Uncategorized records and 4,535 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,788 relationships: 20,622 Other Names, 3,994 Broader Tags, 1,128
  Also Means groups, 177 Allowed Details policies, 823 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Bow family pass for `KM-04` / `BUG-007`.
  All 28 unresolved direct records plus four bow-named companions now have
  observable meanings. `Bow legwear` is promoted as the maintained broad
  socks/thighhighs identity with four exact community aliases, while the
  source-less reversed wording `bow skirt` moves to non-projecting
  Uncategorized review instead of being silently merged into `skirt bow`.
- Added 34 scope-safe relationship groups, 17 Modifier Values, 34 holds, and
  nine identity reviews. Color and pattern compounds retain their bow base
  without suggesting detached colors, patterns, sibling ribbons or bowties;
  `diagonal-striped bow` preserves the broader striped-bow path, and attached
  bow, choker, hairband, legwear, dress, weapon-action, and frill facts remain
  distinct. No merge candidate is justified.
- Cumulative coverage is now 8,220 decisions across 87 cohorts, with 1,653
  reviewed additions, 4,508 holds, 2,085 identity reviews, and 88 merge
  candidates. The effective 13,329-Tag vocabulary has 110 effectively
  Uncategorized records and 4,647 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,610 relationships: 20,621 Other Names, 3,887 Broader Tags, 1,118
  Also Means groups, 171 Allowed Details policies, 769 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Neckwear family pass for `KM-04` / `BUG-007`.
  All 30 unresolved direct records now have observable meanings, and six
  maintained additions fill the four missing standard ascot colors, distinguish
  an unraveled `undone bowtie`, and retain `jabot` as a visually distinct
  generator-neutral identity rather than flattening it into ascot.
- Moved `criss-cross halter` and `fringe trim` to Clothing Modifications,
  `gorget` to Armor, `long neck` to Body, `strangling` to Action, and the
  around-neck goggles, mask, towel, and whistle states to their actual object
  families. `Lanyard`, `pentacle`, and `tie clip` now reside with general
  accessories, necklaces, and neckties respectively.
- Added 31 scope-safe Broader paths, 31 holds, eight identity reviews, two
  complete 12-color Allowed Details policies, and 22 new Modifier Values.
  Color compounds suggest only their ascot or neckerchief base—not detached
  colors or another garment—and around-neck states preserve the mask, goggles,
  towel, or whistle without manufacturing roles, settings, actions, or sound.
  No merge candidate is justified. `Strangling` is explicitly fictional-image
  vocabulary with reviewed sensitive/violence classification and never infers
  sexual context, consent, death, or a real event.
- Cumulative coverage is now 8,187 decisions across 86 cohorts, with 1,652
  reviewed additions, 4,474 holds, 2,076 identity reviews, and 88 merge
  candidates. The effective 13,329-Tag vocabulary has 109 effectively
  Uncategorized records and 4,680 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,555 relationships: 20,617 Other Names, 3,857 Broader Tags, 1,114
  Also Means groups, 171 Allowed Details policies, 752 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Skin family pass for `KM-04` / `BUG-007`.
  All 31 unresolved direct Skin records plus misplaced `albino` now have useful
  observable meanings, and seven maintained additions cover aqua and silver
  skin, plastic skin, colored extremities, vitiligo, imprinted skin, and
  sunburn.
- Separated natural tone, non-natural color, alternate material, surface state,
  pressure deformation, residual marks, and subject-scoped identities. `Deep
  skin` moves to Grabbing, while deprecated `gradient skin`, misspelled
  `metalic skin`, and the source-less “water droplets…” prompt fragment move to
  Uncategorized compatibility review instead of remaining active Skin facts.
- Added 18 scope-safe Broader paths and no Allowed Details or Modifier Values.
  Exact colors resolve only to `colored skin`, never to detached `blue`,
  `white`, or similar vague suggestions; natural tones, shine, wetness,
  materials, species, causes, demographics, and subject ownership remain
  separately evidenced. `metalic skin` / `metal skin` is one recoverable merge
  candidate.
- Cumulative coverage is now 8,151 decisions across 85 cohorts, with 1,646
  reviewed additions, 4,443 holds, 2,068 identity reviews, and 88 merge
  candidates. The effective 13,323-Tag vocabulary has 109 effectively
  Uncategorized records and 4,710 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,499 relationships: 20,614 Other Names, 3,826 Broader Tags, 1,114
  Also Means groups, 171 Allowed Details policies, 730 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Earrings family pass for `KM-04` / `BUG-007`.
  All 27 unresolved earring records now have observable meanings, and nine
  maintained additions cover floating, teardrop, mismatched, chain, diamond,
  silver, and glowing earrings plus ear cuffs and the reusable glowing-jewelry
  base.
- Distinguished attached dangle earrings from magically unsupported floating
  earrings and shape-only teardrop earrings. Current maintained authority
  identifies `drop earrings` as the same identity as dangle earrings, so it is
  recorded as one recoverable merge candidate instead of being silently
  redirected. Single earring now requires exactly one worn earring, while
  multiple earrings requires more than one on the same ear.
- Added 36 scope-safe Broader paths, one base-preserving Also Means group, two
  Allowed Details policies, three Modifier Values, 32 holds, and nine identity
  reviews. Earring materials and represented motifs remain scoped: `gold
  earrings` suggests `earrings`, not detached `gold`, while `glowing earrings`
  can safely reach `glowing jewelry` without emitting generic glow, light, or
  sparkle facts.
- Kept ear cuffs directly under Jewelry because their outer-rim mounting is not
  always an ordinary earring. Potara earrings do not infer a Dragon Ball
  character or fusion; pill, skull, food, flower, heart, and other miniature
  motifs do not manufacture corresponding scene objects or context. Six weaker
  construction, matching, absence, and long-tail motif candidates remain in
  existence review.
- Cumulative coverage is now 8,112 decisions across 84 cohorts, with 1,639
  reviewed additions, 4,404 holds, 2,050 identity reviews, and 87 merge
  candidates. The effective 13,316-Tag vocabulary has 106 effectively
  Uncategorized records and 4,742 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,476 relationships: 20,609 Other Names, 3,808 Broader Tags, 1,114
  Also Means groups, 171 Allowed Details policies, 730 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Leotard family pass for `KM-04` / `BUG-007`.
  All 32 unresolved leotard or lexical-neighbor records now have observable
  meanings, and 25 maintained additions complete useful colors, materials,
  patterns, constructions, layering states, and garment actions.
- Corrected the earlier contradictory classification of `unitard` and
  wrestling `singlet`: both now remain directly under Clothing, and their
  false Broader paths to `leotard` are removed. `Leotard aside` moves to
  Clothes Pull, while adjusting, lifting, and peeling actions use their
  corresponding action categories.
- Added 38 scope-safe Broader paths, 18 necessary-fact Also Means groups, four
  Allowed Details policies, 19 Modifier Values, 29 holds, and 15 identity
  reviews. Scoped colors and materials suggest `leotard`, not detached
  `white`, `latex`, or other vague facts; anatomical visibility, activity,
  role, intent, and sexual context remain separately evidenced.
- Distinguished highleg from thong backs, taut from impossible contouring,
  ribbing from stripes, fishnet from general transparency, breastless from
  open-bust design, strapless from off-shoulder construction, and adjustment
  from directional pull, lift, aside, or peel states. Fifteen weak,
  deprecated, franchise-specific, or redundant candidates remain in existence
  review; no merge is justified in this cohort.
- Cumulative coverage is now 8,076 decisions across 83 cohorts, with 1,630
  reviewed additions, 4,372 holds, 2,041 identity reviews, and 86 merge
  candidates. The effective 13,307-Tag vocabulary has 106 effectively
  Uncategorized records and 4,769 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,424 relationships: 20,599 Other Names, 3,772 Broader Tags, 1,113
  Also Means groups, 169 Allowed Details policies, 727 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Belt family pass for `KM-04` / `BUG-007`.
  All 33 unresolved belt or lexical-neighbor records now have observable
  meanings, and 27 maintained additions complete useful colors, patterns,
  materials, constructions, placements, wear states, and actions.
- Kept Belt purely organizational so category membership cannot manufacture an
  ordinary waist-belt fact. `Ammunition belt` moves to Weapon and resolves to
  ammunition rather than clothing; `hat belt` moves to Hat; and `belt collar`
  remains a Collar. Fabric waist wraps remain sashes, and bandoliers remain
  worn equipment rather than firearm feeding belts.
- Added 55 scope-safe Broader paths, four necessary-fact Also Means groups,
  five Allowed Details policies, 22 Modifier Values, 31 holds, and 19 identity
  reviews. Belt colors and patterns remain accessory-scoped: `black belt`
  suggests `belt`, not detached `black`, while exact compounds remain available
  to search and target-specific training projection.
- Distinguished black color from martial-arts construction; loose from open,
  long, and unworn states; studs from spikes and gems; shoulder belts from Sam
  Browne belts and bandoliers; and utility, tool, and gun belts without
  inferring rank, role, weapons, contents, combat, or setting. Fourteen weaker
  lexical additions remain explicit existence-review candidates. No merge is
  justified in this cohort.
- Cumulative coverage is now 8,019 decisions across 82 cohorts, with 1,605
  reviewed additions, 4,343 holds, 2,025 identity reviews, and 86 merge
  candidates. The effective 13,282-Tag vocabulary has 106 effectively
  Uncategorized records and 4,801 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,341 relationships: 20,593 Other Names, 3,734 Broader Tags, 1,097
  Also Means groups, 165 Allowed Details policies, 708 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Coat family pass for `KM-04` / `BUG-007`.
  All 34 unresolved coat or lexical-neighbor records now have observable
  meanings, and 40 maintained additions complete useful colors, patterns,
  trims, materials, constructions, wear states, and actions.
- Added a dedicated Coat category beneath Outerwear and moved previously
  reviewed coat identities into it. `Waistcoat` remains a Vest, historical
  `surcoat` remains a generic Top, and the short naval-style `peacoat` remains
  directly under Outerwear rather than being forced across the local
  coat-versus-jacket boundary.
- Added 52 scope-safe Broader paths, 17 necessary-fact Also Means groups, five
  Allowed Details policies, 23 Modifier Values, 32 holds, and 19 identity
  reviews. Coat colors and patterns remain garment-scoped: `black coat`
  suggests `coat`, not detached `black`, while exact compounds remain
  available to search and target-specific training projection.
- The source-less duplicate spelling `labcoat` becomes silent Uncategorized
  compatibility vocabulary and a recoverable merge candidate for `lab coat`.
  Role, setting, weather, exposure, contents, action, and canonical absence
  remain separate facts; `no coat` requires trusted character/outfit context.
- Cumulative coverage is now 7,959 decisions across 81 cohorts, with 1,578
  reviewed additions, 4,312 holds, 2,006 identity reviews, and 86 merge
  candidates. The effective 13,255-Tag vocabulary has 106 effectively
  Uncategorized records and 4,834 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,253 relationships: 20,591 Other Names, 3,679 Broader Tags, 1,093
  Also Means groups, 160 Allowed Details policies, 686 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Grabbing family pass for `KM-04` / `BUG-007`.
  All 34 unresolved direct records now have observable meanings, and 40
  maintained additions cover precise ownership, contacted anatomy, garment and
  object grips, appendage interactions, guided contact, and imminent versus
  completed action.
- The deprecated generic `grabbing` umbrella and seven ambiguous body-part
  routers become silent Uncategorized compatibility records. The Grabbing
  category no longer uses generic `grabbing` as its base, so exact interactions
  do not emit a redundant deprecated suggestion. `Penis grab`, `shirt grab`,
  `head grab`, `horn grab`, and `grabbing own ankles` retain their stable IDs
  under precise current canonical names and searchable legacy aliases.
- Corrected the pre-existing Uncategorized category base from the unrelated
  `heart-shaped facial mark` Tag to no base. Unresolved and compatibility-only
  vocabulary therefore no longer manufactures that facial-mark suggestion.
- Added 24 scope-safe Broader paths, 31 necessary-fact Also Means groups, 42
  holds, and 19 identity reviews. Ownership, participant count, exact contacted
  part, garment movement, pulling, restraint, injury, consent, dominance, and
  sexual context remain separate visible facts. No Allowed Details, Modifier
  Value, or new merge candidate is justified.
- Cumulative coverage is now 7,885 decisions across 80 cohorts, with 1,538
  reviewed additions, 4,280 holds, 1,987 identity reviews, and 85 merge
  candidates. The effective 13,215-Tag vocabulary has 105 effectively
  Uncategorized records and 4,868 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,152 relationships: 20,587 Other Names, 3,627 Broader Tags, 1,076
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Eyewear family pass for `KM-04` / `BUG-007`.
  All 36 unresolved direct records now have observable meanings, and 45
  maintained additions complete missing frame colors, lens tints, shapes,
  construction types, eyewear states, actions, storage, and iconic reusable
  designs.
- Removed the Eyewear category's incorrect `glasses` base so sunglasses,
  goggles, monocles, shapes, colors, and actions no longer suggest ordinary
  glasses merely because they share an organizational category. Goggles,
  monocles, diving masks, ski goggles, and scouters now reside in Eyewear;
  identity-relative `bespectacled` also requires trusted canonical context.
- Added 33 scope-safe Broader paths, one necessary Also Means group, seven
  same-object Contrary rules, 41 holds, and 16 identity reviews. Frame colors
  and lens tints remain attached to their eyewear, so compounds such as
  `white-framed eyewear` and `blue-tinted eyewear` never suggest detached
  `white` or `blue`. No Allowed Details or Modifier Value is justified.
- The maintained `eyewear removed` alias becomes a silent Uncategorized
  compatibility record and recoverable merge candidate for `unworn eyewear`.
  Glasses, sunglasses, goggles, monocles, tinted lenses, placement states, and
  broad versus iconic frame designs otherwise remain separately useful for
  identification, search, prompt reconstruction, and derived training output.
- Cumulative coverage is now 7,811 decisions across 79 cohorts, with 1,498
  reviewed additions, 4,238 holds, 1,968 identity reviews, and 85 merge
  candidates. The effective 13,175-Tag vocabulary has 97 effectively
  Uncategorized records and 4,902 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,085 relationships: 20,574 Other Names, 3,603 Broader Tags, 1,046
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 44
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Bangs family pass for `KM-04` / `BUG-007`.
  All 18 unresolved direct records now have observable meanings, and six
  maintained additions cover center-flap, wispy, fanged, loosely tucked, and
  V-shaped bangs plus the adjacent front-braid boundary.
- Deprecated `medium bangs` and the maintained `dyed bangs` alias become silent
  Uncategorized compatibility records with recoverable merge candidates for
  `bangs` and `colored bangs`, respectively. Broad `bangs` remains useful for
  imported evidence and search, while its note directs suggestion and training
  output toward a precise visible subtype when available.
- Added 20 scope-safe Broader paths, one necessary Also Means group, two
  same-character Contrary rules, 23 holds, and 20 identity reviews. Bang
  length, eye placement, color, cutting, density, direction, braid placement,
  and holding accessories remain scoped rather than manufacturing detached or
  over-specific image facts. No Allowed Details or Modifier Value is justified.
- Cumulative coverage is now 7,730 decisions across 78 cohorts, with 1,453
  reviewed additions, 4,197 holds, 1,952 identity reviews, and 84 merge
  candidates. The effective 13,130-Tag vocabulary has 96 effectively
  Uncategorized records and 4,938 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 26,022 relationships: 20,552 Other Names, 3,570 Broader Tags, 1,045
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 37
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Hair Style family pass for `KM-04` /
  `BUG-007`. All 45 unresolved direct Hair Style records and four unresolved
  boundary companions now have concise observable meanings. Twenty-nine
  maintained additions cover modern cuts, braided styles, counted drills,
  textured styles, shaped hair, detached hair, and hair accessories.
- Corrected `detached hair` to canonical `naturally detached hair` while
  retaining the old wording as an alias on the same stable ID. Hair tubes,
  frilled hair tubes, hairpods, and bun covers move to Hair Ornament; hair flip
  moves to Action; hair down/up move to character-relative Alternate; and
  eyebrows hidden by hair moves to Covered. Ambiguous `folded hair` and likely
  duplicate `heart hair` become silent Uncategorized review records, with
  `heart hair` / `heart-shaped hair` recorded as a recoverable merge candidate.
- Added 20 scope-safe Broader paths, seven necessary Also Means groups, one
  same-character Contrary rule, 30 holds, and 25 identity reviews. Hair
  material, color, glow, shape, eye crossing, body placement, and alternate
  styling remain scoped instead of manufacturing detached effects, anatomy,
  nudity, occlusion, activities, or character context. No Allowed Details or
  Modifier Value is justified for this family.
- Cumulative coverage is now 7,706 decisions across 77 cohorts, with 1,447
  reviewed additions, 4,174 holds, 1,932 identity reviews, and 82 merge
  candidates. The effective 13,124-Tag vocabulary has 94 effectively
  Uncategorized records and 4,955 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 25,998 relationships: 20,551 Other Names, 3,550 Broader Tags, 1,044
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 35
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Sleeves family pass for `KM-04` / `BUG-007`.
  All 46 direct blank or boilerplate records and eight unresolved sleeve or
  sleeveless companions now have concise observable meanings. Thirty-two
  maintained missing identities add contrast-scoped colors and patterns,
  lengths, constructions, wear and absence states, and sleeve actions.
- Corrected `sleeve garter` to Accessories, `pinching sleeves` to Grabbing, and
  broad `sleeveless` to Sleeves. The zero-use `sleeve grab` record is now
  canonical `grabbing another's sleeve`, with its old wording retained as an
  alias on the same stable ID. Source-less `sleeves past elbows` and deprecated
  `very long sleeves` become silent Uncategorized existence-review records.
- Added 20 scope-safe Broader paths and 17 necessary Also Means groups. Sleeve
  colors and patterns remain attached to visibly distinct sleeves instead of
  emitting detached `white`, `striped`, or similar suggestions. Length,
  layering, puffing, detachment, sleeveless construction, active adjustment,
  completed wear state, and character-relative absence remain separately
  learnable facts. Twenty-seven holds and 22 identity reviews prevent costume,
  anatomy, activity, material, and completion context from being invented.
- Cumulative coverage is now 7,628 decisions across 76 cohorts, with 1,418
  reviewed additions, 4,144 holds, 1,907 identity reviews, and 81 merge
  candidates. The effective 13,095-Tag vocabulary has 92 effectively
  Uncategorized records and 5,004 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 25,960 relationships: 20,541 Other Names, 3,530 Broader Tags, 1,037
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 34
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Jacket family pass for `KM-04` / `BUG-007`.
  All 47 direct blank or boilerplate records and three jacket-specific action
  companions now have concise observable meanings. Twenty-three maintained
  missing identities add useful types, constructions, layering and carry
  states, and jacket-specific lift, pull, grab, and tug distinctions.
- Added 56 scope-safe Broader paths and 17 necessary Also Means groups. Jacket
  colors, materials, and patterns retain the garment identity without emitting
  detached `white`, `denim`, `camouflage`, or similar suggestions. Wear states
  distinguish both-shoulder draping, one-shoulder carrying, partial removal,
  full removal, waist or neck placement, tied hems, open fronts, and undone
  buttons so image identification and training projection do not collapse
  materially different compositions.
- Added 34 holds and 20 identity reviews. Garment styling does not manufacture
  occupations, complete uniforms, activities, locations, exposed anatomy,
  restraint, or sexual context. Maintained `holding jacket` now routes to the
  more precise new `holding unworn jacket` identity and becomes the sole new
  recoverable merge candidate. Five rare or source-less records remain explicit
  existence-review candidates rather than receiving invented definitions.
- Cumulative coverage is now 7,542 decisions across 75 cohorts, with 1,386
  reviewed additions, 4,117 holds, 1,885 identity reviews, and 81 merge
  candidates. The effective 13,063-Tag vocabulary has 90 effectively
  Uncategorized records and 5,058 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 25,916 relationships: 20,534 Other Names, 3,510 Broader Tags, 1,020
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 34
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Animal family pass for `KM-04` / `BUG-007`.
  All 52 direct blank or boilerplate records now have concise observable
  meanings, and four maintained missing identities add `black panther`,
  `fenghuang`, `western dragon`, and `winged unicorn` where they are necessary
  to distinguish the audited family.
- Moved actual mythical creatures such as dragons, kyuubi, pegasus, phoenix,
  unicorn, and dual-use `tanuki` to the broader Species category instead of
  treating them as unambiguously real animals. `Cat mask` now sits with
  wearable accessories, `maneki-neko` with physical objects, and `pet` with
  subject roles. Zero-use `kyubi`, `large animal`, and `panther` become silent
  Uncategorized existence-review records.
- Added 46 scope-safe Broader paths, one necessary Also Means group, 51 holds,
  and 15 identity reviews. Exact species and creature forms preserve useful
  parents without detaching colors, anatomy, habitats, behavior, ownership,
  mythology, or motifs. Maintained plural and alternate-name aliases are
  retained; `kyubi` / `kyuubi` becomes the sole new merge candidate. No Allowed
  Details policy or Modifier Value is justified from this incomplete color and
  trait sample.
- Cumulative coverage is now 7,469 decisions across 74 cohorts, with 1,363
  reviewed additions, 4,083 holds, 1,865 identity reviews, and 80 merge
  candidates. The effective 13,040-Tag vocabulary has 90 effectively
  Uncategorized records and 5,108 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 25,830 relationships: 20,521 Other Names, 3,453 Broader Tags, 1,004
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 34
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Food family pass for `KM-04` / `BUG-007`.
  All 53 direct blank or boilerplate records now have concise observable
  meanings, and six maintained missing identities add `censored food`,
  `crimes against food`, `fed by viewer`, `food art (medium)`, `fruit as cup`,
  and `fruit bowl`.
- Corrected semantic placement where the surface name was misleading:
  `bagged fish` now describes a living fish in a transport bag under Animal,
  `food bite` records a visible bite result under Effects, and `spoken food`
  records a bubble pictogram under Text. Deprecated `incoming food` is now
  canonical `feeding viewer` with the old name retained as an alias. A
  corrective multi-source review activates source-less `fruit cup` as a small
  serving of fruit in a cup while documenting that the bare phrase remains an
  unreliable generation prompt on many existing models.
- Added 21 scope-safe Broader paths, ten necessary Also Means groups, 31
  explicit holds, and 16 identity reviews. Specific foods may preserve their
  visible ingredients, container, or presentation structure when necessary,
  but containers do not infer contents, food appearance does not infer an
  event or reaction, and viewer-facing feeding directions remain distinct.
  No Allowed Details policy, Modifier Value, or merge candidate is justified.
- Cumulative coverage is now 7,413 decisions across 73 cohorts, with 1,359
  reviewed additions, 4,032 holds, 1,850 identity reviews, and 79 merge
  candidates. The effective 13,036-Tag vocabulary has 87 effectively
  Uncategorized records and 5,160 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 25,766 relationships: 20,504 Other Names, 3,407 Broader Tags, 1,003
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 34
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Print family pass for `KM-04` / `BUG-007`.
  All 58 direct blank or boilerplate records now have concise observable
  meanings that distinguish a motif printed on a surface from an actual
  object, animal, symbol, scene, role, or wearer identity. Eleven previously
  reviewed generic pattern companions now sit under Patterns, while the
  single-, double-, and pinstripe constructions sit under Striped.
- Added 20 maintained missing identities, including grid, dazzle, moon,
  fireworks, controller, piano, watermelon, and distinct animal-print forms.
  `Pinstriped` is now canonical `pinstripe pattern` with the old spelling kept
  as an alias. Deprecated `serval print` becomes a silent Uncategorized
  compatibility record rather than pretending to be a maintained motif.
- Added 40 scope-preserving Broader paths, 65 explicit holds, and 18 identity
  reviews. Specific prints may retain useful print-family structure, but no
  relationship detaches the motif into a real animal, food, flower, celestial
  body, physical symbol, weather, setting, nationality, religion, or role.
  `Bunny print` / `rabbit print`, `jaguar print` / `leopard print`, and `serval
  print` / `serval (kemono friends)` remain recoverable merge candidates.
- Cumulative coverage is now 7,354 decisions across 72 cohorts, with 1,353
  reviewed additions, 4,001 holds, 1,834 identity reviews, and 79 merge
  candidates. The effective 13,030-Tag vocabulary has 87 effectively
  Uncategorized records and 5,213 blank or boilerplate notes, including 2,906
  protected character identity/outfit records. Deterministic compilation
  reports 25,728 relationships: 20,497 Other Names, 3,386 Broader Tags, 993
  Also Means groups, 155 Allowed Details policies, 663 Modifier Values, and 34
  Contrary Values. Application version remains 0.80.14; no UI, layout, or long
  application gate is warranted for this data-only boundary.

- Completed the first data-only Sex Acts family pass for `KM-04` / `BUG-007`.
  All 122 direct blank or boilerplate records now have concise observable
  meanings for fictional image identification, related search, selective
  training projection, and generation prompting. The pass uses maintained Sex
  Acts and Sexual Positions references for 105 records and explicit local
  evidence for 17 source-less compatibility concepts.
- Corrected `fucked silly` to Expression, `implied futanari` to Gender, and
  `penis size difference` to Penis. The misspelled `immanent orgasm` identity is
  now canonical `imminent orgasm` with the old spelling retained as an alias.
  `Close to orgasm`, `cum on boy`, and `imminent stimulation` remain silent
  existence-review records; the first two contribute recoverable merge
  candidates rather than changing stable identities automatically.
- Added 74 reviewed semantic paths, 60 holds, and 17 identity reviews. Exact act,
  fluid, object, and water-source compounds preserve their necessary reusable
  facts, while imminent, implied, denied, aftermath, mood, position, and
  source-less labels do not manufacture current acts, consent, orgasm,
  participant identity, or vague detached context. No Allowed Details,
  Modifier Values, or missing Tags were justified.
- Scoped non-consent vocabulary to CollectiGen's fictional-AI domain as fantasy
  or consensual-non-consent (CNC) scenario classification, never a claim about
  real people, events, crimes, or actual consent. Content sensitivity and legal
  safety remain independent conservative boundaries; the wording cannot soften
  minor sexual-content handling or make prohibited material acceptable.
- Cumulative coverage is now 7,276 decisions across 71 cohorts, with 1,333
  reviewed additions, 3,936 holds, 1,816 identity reviews, and 76 merge
  candidates. The effective 13,010-Tag vocabulary has 86 effectively
  Uncategorized records and 5,266 non-character blank or boilerplate notes.
  Deterministic compilation reports 25,688 relationships: 20,497 Other Names,
  3,346 Broader Tags, 993 Also Means groups, 155 Allowed Details policies, 663
  Modifier Values, and 34 Contrary Values. Application version remains 0.80.14;
  no UI, layout, or long application gate is warranted for this data-only
  boundary.

- Completed the first data-only General Apparel family pass for `KM-04` /
  `BUG-007`. All 129 direct blank or boilerplate records in the structural
  Apparel umbrella and its general Clothing child now have concise observable
  meanings for image identification, related search, selective training
  projection, and generation prompting. The two categories remain separate:
  Apparel organizes the complete wearable hierarchy, while Clothing holds
  general garments and garment-wide states.
- Corrected 98 Category placements across roles, uniforms, cultural garments,
  underwear, wraps, outerwear, armor, masks, accessories, garment
  modifications, effects, themes, and compatibility vocabulary. The misspelled
  `pelvic curtain asside` identity is now canonical `pelvic curtain aside` with
  the old spelling retained as an alias. `untied`, `floating clothes`, `through
  clothes`, and `greek clothes` become silent Uncategorized compatibility
  labels because their bare meanings are incomplete or unstable.
- Added 37 reviewed semantic paths, 56 holds, 18 identity reviews, one scoped
  Allowed Details policy, and four Modifier Values. Pattern compounds retain
  structured `clothes` composition without suggesting detached `argyle`,
  `checkered`, `multicolored`, or `striped` values; vague `clothes` ancestry is
  likewise not emitted as an automatic suggestion. `Egyptian attire` /
  `egyptian clothes` and `greek clothes` / `ancient greek clothes` become two
  recoverable merge candidates, while direction, garment construction, role,
  and historical-scope distinctions remain separate.
- Cumulative coverage is now 7,154 decisions across 70 cohorts, with 1,333
  reviewed additions, 3,876 holds, 1,799 identity reviews, and 74 merge
  candidates. The effective 13,010-Tag vocabulary has 86 effectively
  Uncategorized records and 5,388 blank or boilerplate notes. Deterministic
  compilation reports 25,624 relationships: 20,496 Other Names, 3,284 Broader
  Tags, 992 Also Means groups, 155 Allowed Details policies, 663 Modifier
  Values, and 34 Contrary Values. Application version remains 0.80.14; no UI,
  layout, or long application gate is warranted for this data-only boundary.

- Added `AI-03`, a dependency-placed local vision-language reconciliation and
  large-library triage contract. A candidate VLM must first observe the image
  independently, then reconcile that observation with attributed WD Tags,
  JoyCaption or Florence-2 prose, Image Knowledge decisions, and relevant
  System Knowledge while counting as only one evidence source. The planned
  workflow groups strong agreement, safe additions, likely corrections, and
  uncertain cases without automatically changing any image fact or source.
- Made reduced review work the acceptance measure for `AI-03`: representative
  evaluation must measure useful accepted results per review minute, decisions
  avoided, false-safe classifications and warnings, hallucinations caught and
  introduced, subject ownership, draft acceptance, sustained cost, and peak
  memory. The feature must be rejected or narrowed if it hides consequential
  errors or creates more review than it removes.

- Hardened application-test evidence under `QA-02`, `BUG-031`, and `BUG-116`.
  Qt visual runs now own exclusive run-specific artifact directories, refuse
  accidental reuse, and record application-version, relevant-source, runner,
  and Git provenance. Public-media generation consumes an explicit run path and
  rejects stale report identity instead of trusting a shared latest report.
- Added an exact `--qa-gate` large-library preset for 10,000 images and review
  tasks plus 20,000 tags. Scale work uses ignored repository-local temporary
  storage and persists a unique provenance-bound JSON report. Corrected the
  documented pytest temporary root and narrowed its parallel-safety claim to
  the isolation the harness actually provides.

- Completed the first data-only Clothing Accessories family pass for `KM-04` /
  `BUG-007`. All 120 direct blank or boilerplate records now have concise
  observable meanings for image identification, related search, selective
  training projection, and generation prompting. The maintained source supports
  119 exact identities; source-less `feather armlet` becomes silent
  Uncategorized compatibility vocabulary pending real evidence rather than
  receiving a definition from its words alone.
- Corrected 95 Category placements while respecting effective category bases.
  Bags, cases, portable devices, loose ornaments, and ritual objects move to
  Objects; helmets and forearm protection to Armor; crowns and other headwear to
  Headwear; jewelry, neckwear, belts, socks, footwear, garments, sleeves,
  symbols, facial marks, and expression records move to their exact semantic
  branches. Goggles, monocles, eyepatches, scouters, and similar non-glasses
  eyewear remain in broad Accessories because the current Eyewear category
  inherits `glasses`; moving them there would manufacture a false base Tag.
- Renamed the stable `barefoot sandals (jewelry)` identity to the maintained
  `barefoot sandals` wording while retaining the qualified old name as an alias.
  No missing Tag or recoverable merge candidate was added. In particular,
  `charm (object)` and `keychain` remain separate despite the community alias so
  a decorative hanging charm does not erase useful key-bearing structure for
  identification or generation.
- Added 78 reviewed semantic paths, 76 holds, and 20 identity reviews. Bag and
  cellphone charms preserve their required attachment objects for broad search;
  blush stickers preserve visible blush rather than a physical sticker; floral,
  star, heart, animal, print, size, role, status, religion, activity, and contents
  stay scoped instead of becoming detached suggestions. No new Allowed Details
  or Modifier Values were justified. Cumulative coverage is now 7,025 decisions
  across 69 cohorts, with 1,333 reviewed additions, 3,820 holds, 1,781 identity
  reviews, and 72 merge candidates. The effective 13,010-Tag vocabulary has 82
  effectively Uncategorized records and 5,522 blank or boilerplate notes.
  Deterministic compilation reports 25,581 relationships: 20,495 Other Names,
  3,247 Broader Tags, 992 Also Means groups, 154 Allowed Details policies, 659
  Modifier Values, and 34 Contrary Values. Application version remains 0.80.14;
  no UI, layout, or long application gate is warranted for this data-only
  boundary.

- Completed the first data-only Objects family pass for `KM-04` / `BUG-007`.
  All 138 direct blank or boilerplate records now have concise observable
  meanings suitable for image identification, related suggestions, training
  projection, and generation prompting. No speculative missing Tags were
  added.
- Corrected 24 obvious taxonomy outliers. Sports and tabletop games move to
  Theme; magical energy constructs move to Effects; the sun and floating-petal
  composition move to Scene and Composition; ambiguous red liquid and lotion
  move to Fluid; bamboo shoot moves to Food; gag devices and condom packaging
  move to Sex Objects; and ambiguous `club`, `lights`, and `phone screen`
  become silent Uncategorized compatibility vocabulary instead of confident
  training facts.
- Reviewed all 13 source-less Objects identities with explicit evidence or a
  conservative existence disposition. `Blinds` / `window blinds`, singular
  `feather` / `feathers`, and `stuffed bunny` / `stuffed rabbit` become
  recoverable merge candidates; no stable identity is changed automatically.
  Public examples or maintained references support `backpack removed`, the
  Legends-era Poke Ball, stuffed bunny, and tickle machine meanings, while
  seven lower-evidence constructions remain marked for later existence review.
- Added 95 reviewed semantic paths, one exact feather-color Allowed Details
  policy, and five scoped Modifier Values. Sixty-seven holds and 15 identity
  reviews keep object presence separate from detached colors, sport, location,
  nationality, sexual context, restraint, action, emotion, and intent.
  Cumulative coverage is now 6,905 decisions across 68 cohorts, with 1,333
  reviewed additions, 3,744 holds, 1,761 identity reviews, and 72 merge
  candidates. The effective 13,010-Tag vocabulary has 81 effectively
  Uncategorized records and 5,642 blank or boilerplate notes. Deterministic
  compilation reports 25,502 relationships: 20,494 Other Names, 3,174 Broader
  Tags, 987 Also Means groups, 154 Allowed Details policies, 659 Modifier
  Values, and 34 Contrary Values. Application version remains 0.80.14; no UI,
  layout, or long application gate is warranted for this data-only boundary.

- Corrected a coverage gap in the data-only `KM-04` / `BUG-007` vocabulary
  audit. A thirty-seventh Uncategorized cohort now reviews all 72 live positive-
  observation WD/community records that lacked both an exact page in the pinned
  export and a prior semantic decision. Each now has per-record research
  evidence and a concise identification- and generation-oriented meaning.
- Separated recoverable legacy naming drift from distinct visual concepts.
  `Baozi` / `steamed bun`, colored `gemstone` / `gem` spellings, `kaijuu` /
  `kaiju`, `exercise` / `exercising`, and similar pairs become merge candidates
  without changing stable IDs. `Gamepad`, `mechanical eye`, `plate carrier`,
  `round image`, `sleep bubble`, and `otoko no ko` retain useful independent
  meanings. Ambiguous `egyptian`, `calico`, `roots`, and `breast curtain` stay
  silent review records instead of receiving a guessed identity.
- Reviewed 56 companion identities, including 54 genuine additions needed to
  express exact alternatives
  and safe broader paths, including the maintained gem-color family, ancient-
  Egyptian culture/clothing/mythology versus Egypt as a location, `dry humping`
  and `pussyjob` beneath broad `grinding`, qualified Gundam and Metroid normal
  suits, two distinct `poi` meanings, and neutral, evaluative, and spoken X
  concepts. Deprecated `newhalf` is explicitly limited to compatibility with
  the fictional `futa without pussy` anatomy and is not treated as a real-world
  transgender identity label.
- Added 51 reviewed semantic paths, one exact gem Allowed Details policy, and 16
  scoped Modifier Values. `Blue gem` can suggest the independent broader fact
  `gem` but never detached `blue`; legacy `blue gemstone` remains silent until
  the recoverable merge workflow resolves it. Nineteen holds and 51 identity
  reviews prevent broad or overloaded labels from manufacturing nationality,
  role, anatomy, clothing, sex acts, setting, or symbol meaning.
- All 6,607 pinned exact pages and 160 cumulative per-decision evidence records
  validate. Cumulative coverage is 6,767 decisions and 1,333 reviewed missing-
  Tag additions across 67 cohorts. The effective vocabulary is 13,010 Tags,
  with 78 effectively Uncategorized and 5,780 blank or boilerplate records.
  Deterministic compilation reports 25,401 Tag relationships: 20,494 Other
  Names, 3,084 Broader Tags, 982 Also Means groups, 153 Allowed Details
  policies, 654 Modifier Values, and 34 Contrary Values. `KM-04` and `BUG-007`
  remain open for other categorized families, all 69 merge candidates,
  unresolved existence dispositions, complete note coverage, and the final
  whole-vocabulary sanity pass. Application version remains 0.80.14; focused
  semantic, source, and documentation checks are proportionate, with no UI or
  long application gate warranted.

- Completed the Species boundary for the data-only `KM-04` / `BUG-007`
  vocabulary audit. The twenty-ninth categorized-family cohort reviews all 97
  unresolved direct Species records and nine maintained missing counterparts
  or parent identities, for 106 concise image-identification and generation-
  oriented meanings. The effective Species Category now has 139 records and no
  placeholder notes.
- Corrected semantic outliers instead of treating every imported member as a
  species. `Cyclops` moves to Eyes; `giant`, `giantess`, `giant male`, `mini
  person`, `minigirl`, and `miniboy` move to Body; `witch` and `wizard` move to
  Occupation / Role; and `animalization` moves to Theme. Deprecated or
  unsupported `asian`, `devil`, `devil girl`, `human`, `kemonomimi`, `spirit`,
  and `white tiger girl` become silent Uncategorized compatibility or
  existence-review records rather than active identification vocabulary.
- Added 32 reviewed species hierarchy paths, six necessary-fact paths, one
  narrowly value-scoped oni-color policy, and exact `red oni` and `blue oni`
  compositions. Useful ancestry such as `dark elf -> elf`, `arachne -> spider
  girl` plus `taur`, and `mermaid -> merfolk` plus `monster girl` supports
  search and prompting. Modifier values remain scoped to the composed identity
  and never appear as detached related-tag suggestions.
- Removed legacy implications that guessed `bear ears`, raccoon anatomy,
  `animal ears`, or a complete white-tiger trait bundle from broader character
  labels. Thirty-four holds and 21 identity reviews preserve species, body
  plan, anatomy, role, transformation, and setting boundaries. `Devil` /
  `demon` and `devil girl` / `demon girl` become the twenty-ninth and thirtieth
  recoverable merge candidates; neither stable identity is changed yet.
- All 6,551 pinned exact pages and 88 cumulative per-decision evidence records
  validate. Cumulative coverage is 6,639 decisions and 1,279 missing-Tag
  additions across 66 cohorts. The effective vocabulary is 12,957 Tags, with
  107 effectively Uncategorized and 5,855 blank or boilerplate records.
  Deterministic compilation reports 25,333 Tag relationships: 20,494 Other
  Names, 3,036 Broader Tags, 979 Also Means groups, 152 Allowed Details
  policies, 638 Modifier Values, and 34 Contrary Values. `KM-04` and `BUG-007`
  remain open for other categorized families, all 30 merge candidates,
  unresolved existence dispositions, complete note coverage, and the final
  whole-vocabulary sanity pass. Application version remains 0.80.14; focused
  semantic, source, and documentation checks are proportionate, with no UI or
  long application gate warranted.

- Completed the Subject Structure boundary for the `KM-04` / `BUG-007`
  vocabulary audit. The twenty-eighth categorized-family cohort reviews 124
  existing or missing identities across Subject Count, Subject Focus, Subject
  Relationship, and Interspecies, including 46 collision-free additions from
  the current character-count, focus, and family indexes. Every reviewed Tag
  now has a concise image-identification and generation-oriented meaning.
- Added neutral `mixed species` for images containing multiple species without
  implying interaction, romance, sex, or bestiality. The established bare
  `interspecies` token retains its narrower romantic or sexual humanoid-species
  meaning for model compatibility. `Animal with human` and related neutral
  participant combinations may imply only mixed-species composition;
  `kemonomimi with human` no longer implies interspecies, and `furry with
  furry` does not manufacture different species when both characters may share
  one. Exact subject counters likewise do not suggest redundant vaguer count
  Tags merely because those facts could coexist in maximal Image Knowledge.
- Filled the missing `5others`, symmetric `female focus`, 13 focus concepts,
  and 30 family-relationship concepts. Fifty-six Category assignments or
  corrections separate historical themes, composition, sex, focus, neutral
  participant groupings, and romantic or sexual relationships. Two zero-use
  compatibility identities become recoverable merge candidates:
  `background characters` / `people` and `mixed bathing` / `mixed-sex
  bathing`.
- Restored the reviewed explicit/minor-content classification erased from the
  legacy `child with child` override and restored `child on child` as its
  visible canonical name. The ambiguous old wording remains searchable only as
  an alias, preventing it from being mistaken for neutral child co-presence.
  Reviewed semantic audits can now reproduce content-sensitivity corrections,
  remove a stale inline implication, and compile scoped Contrary Values.
  Twenty-five audited constraints complete female, male, and other-gender
  count ranges through `5` and `6+`, complete solo contradictions, distinguish
  solo from solo focus, and enforce gender-focus and shared-bathing boundaries.
- All 6,447 pinned exact pages and 86 cumulative per-decision evidence records
  validate. Cumulative coverage is 6,533 decisions and 1,270 missing-Tag
  additions across 65 cohorts. The effective vocabulary is 12,948 Tags, with
  100 effectively Uncategorized and 5,952 blank or boilerplate records.
  Deterministic compilation reports 25,296 Tag relationships, including 34
  compiled Contrary Values. `KM-04` and `BUG-007` remain open for other
  categorized families, all 28 merge candidates, unresolved existence
  dispositions, complete note coverage, and the final whole-vocabulary sanity
  pass. Application version remains 0.80.14; focused semantic, constraint,
  source, and documentation checks are proportionate, with no UI or long
  application gate warranted.

- Completed the Composition and Background boundary for the data-only `KM-04`
  / `BUG-007` vocabulary audit. The twenty-seventh categorized-family cohort
  reviews 170 existing or missing identities: every unresolved direct record
  in both Categories, adjacent blur, crop, and generic-pattern anchors, and 37
  collision-free additions from the current Image Composition and Backgrounds
  indexes. All receive concise identification- and generation-oriented
  meanings.
- Assigned or corrected 88 Categories: 37 additions receive reviewed homes and
  51 existing outliers move according to what the image actually shows. Camera
  angles and optical effects leave generic Composition; cast groupings move to
  Subject Count; nature and still life move to Subject Focus; anatomy defects
  move to Image; text mistakes and URLs move to Text; traditional patterns move
  to Print; color-contrast treatments move to Color Theme; and source-only
  `tegaki` provenance moves to Artist/Watermark. Ice, open doors, and arches no
  longer masquerade as backgrounds. Ambiguous `starry background` becomes a
  silent Uncategorized compatibility router between symbol and celestial-star
  backgrounds.
- Added 49 safe Broader paths and four necessary-fact groups without creating
  detached color, symbol, object, media, or setting suggestions. Patterned
  backgrounds remain background facts; fake transparency rolls up through a
  checkered background but never actual alpha transparency; photo, screenshot,
  collage, 3D, and realistic backgrounds do not relabel the whole image.
  No Allowed Details or Modifier Values were created because this family has no
  unambiguous canonical background base and its contextual details should not
  be offered alone.
- Reconciled the one previously uncovered legacy `holding beachball -> ball`
  migration edge by retaining both the exact beachball and broader ball facts
  in its existing reviewed entailment group. The shipped default-relationship
  parity check now explicitly treats reviewed records as authoritative over
  colliding lexical compiler output.
- Kept `male pov` as a visible specialization of generic `pov`, symmetric with
  `female pov`, instead of encoding male as the unmarked default. Clear natural
  prompting concepts such as `night sky`, `light blue background`, and
  `realistic background` remain valid broad Image Knowledge, while holds keep
  them from manufacturing subject gender, exact anatomy, photographic origin,
  or whole-image style. Target-specific training profiles remain responsible
  for omitting redundant broad facts or unsupported legacy tokens.
- All 6,339 pinned exact pages and 70 cumulative per-decision evidence records
  validate. Cumulative coverage is 6,409 decisions and 1,224 missing-Tag
  additions across 64 cohorts. The effective vocabulary is 12,902 Tags, with
  98 effectively Uncategorized and 6,029 blank or boilerplate records. The
  graph is current at 25,179 relationships: 20,494 Other Names, 2,976 Broader
  Tags, 913 Also Means groups, 151 Allowed Details policies, 636 Modifier
  Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open for other
  categorized families, unresolved existence dispositions, complete note
  coverage, all 26 merge candidates, and the final whole-vocabulary sanity
  pass. Application version remains 0.80.14; this data-only checkpoint warrants
  focused semantic/compiler and documentation checks, not UI or long testing.

- Completed the Swimsuit, Bikini, and One-piece boundary for the data-only
  `KM-04` / `BUG-007` vocabulary audit. The twenty-sixth categorized-family
  cohort reviews 166 existing or missing identities, including every unresolved
  direct record in those three Categories plus adjacent movement, layering,
  protection, component, transparency, and wetness concepts. Sixty-eight
  collision-free missing Tags receive concise image-identification and
  generation-oriented meanings.
- Added `two-piece swimsuit`, `bikini top`, and `bikini bottom` as observable
  structural facts so a component-only image does not imply a complete bikini.
  Bikinis roll up through two-piece swimwear, tankinis retain their more covered
  construction, and one-piece suits remain separate from slingshot swimsuits,
  leotards, underwear, rash guards, sports uniforms, and bikini-shaped armor.
  Swim briefs, trunks, jammers, and legskin now imply only swimwear; garment cut
  no longer manufactures `male swimwear` or wearer gender.
- Added 133 safe Broader paths, 24 necessary-fact groups, two narrow Allowed
  Details policies, and 28 exact Modifier Values. Complete-set colors preserve
  their useful garment base without suggesting detached colors; top-only,
  bottom-only, pull, lift, aside, untied, and unworn component states stop at
  the appropriate top or bottom identity. Broad Image Knowledge can therefore
  remain searchable while a later training profile decides whether a valid
  broader fact is redundant for its target vocabulary.
- Demoted the zero-observation `bikini lift` and `highleg swimsuit` routers plus
  unsupported `o-ring swimsuit` and unqualified `front zipper swimsuit` to
  silent Uncategorized review. The last becomes the twenty-sixth recoverable
  merge candidate with the supported Realise design; `sports bikini`, Tracen
  construction, and nontraditional school suits remain explicitly non-
  projecting where community usage spans incompatible structures. Twenty-one holds
  and 25 identity reviews lock those boundaries.
- All 6,173 pinned exact pages and 66 cumulative per-decision evidence records
  validate. Cumulative coverage is 6,239 decisions and 1,187 missing-Tag
  additions across 63 cohorts. The effective vocabulary is 12,865 Tags, with
  97 effectively Uncategorized and 6,162 blank or boilerplate records. The
  graph is current at 25,126 relationships: 20,494 Other Names, 2,927 Broader
  Tags, 909 Also Means groups, 151 Allowed Details policies, 636 Modifier
  Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open for other
  categorized families, unresolved existence dispositions, complete note
  coverage, all 26 merge candidates, and the final whole-vocabulary sanity
  pass. Application version remains 0.80.14; this data-only checkpoint warrants
  focused semantic/compiler and documentation checks, not UI or long testing.

- Completed the Bra and remaining Underwear boundary for the data-only `KM-04`
  / `BUG-007` vocabulary audit. The twenty-fifth categorized-family cohort
  reviews 154 existing or missing identities, including every remaining
  unresolved direct Bra and Underwear record plus adjacent athletic tops,
  lingerie, fundoshi, visibility, movement, placement, and wearer-context
  concepts. Ninety-five collision-free missing Tags receive concise image-
  identification and generation-oriented meanings.
- Kept conventional bras under Underwear while treating sports bras as athletic
  tops that must not imply `bra` or `underwear`. Moved context-dependent
  `fundoshi` to general Clothing, `organic bra` and `claw bra` to Body,
  `polka dot swimsuit` to Swimsuit, and `lingerie`, `cat lingerie`, `briefs`,
  and `jockstrap` to Underwear. `Bralines`, transparent bra fabric, and a bra
  visible through transparent outer clothes retain three distinct mechanisms.
- Added 119 safe Broader paths, 26 necessary-fact groups, ten narrow Allowed
  Details policies, and 63 exact Modifier Values. Garment compounds preserve
  their useful base without suggesting detached colors, materials, patterns,
  or states; male-underwear cut does not manufacture wearer gender, and
  fundoshi compounds do not select underwear, swimwear, festival, or wearer
  context. Forty-three holds and 36 identity reviews preserve construction,
  transparency, outline, absence, movement, action, anatomy, garment, and
  context boundaries.
- Recorded source-less `beltbra` / supported `belt bra` as the twenty-fifth
  recoverable merge candidate while leaving the former silent and
  Uncategorized pending that workflow. Fifteen other ambiguous, deprecated,
  narrow, or insufficiently supported identities remain explicit existence
  decisions instead of guessed vocabulary.
- All 6,013 pinned exact pages and 60 cumulative per-decision evidence records
  validate. Cumulative coverage is 6,073 decisions and 1,119 missing-Tag
  additions across 62 cohorts. The effective vocabulary is 12,797 Tags, with
  93 effectively Uncategorized and 6,254 blank or boilerplate records. The
  graph is current at 24,937 relationships: 20,492 Other Names, 2,794 Broader
  Tags, 885 Also Means groups, 149 Allowed Details policies, 608 Modifier
  Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open for other
  categorized families, unresolved existence dispositions, complete note
  coverage, all 25 merge candidates, and the final whole-vocabulary sanity
  pass. Application version remains 0.80.14; this data-only checkpoint warrants
  focused semantic/compiler and documentation checks, not UI or long testing.

- Completed the Panties boundary for the data-only `KM-04` / `BUG-007`
  vocabulary audit: all 16 unresolved direct Panties records, 49 panties-
  specific or structurally adjacent records in neighboring Categories, three
  previously reviewed family anchors needing Category correction, and 62
  source-backed missing garment, color, pattern, material, state, layer,
  displacement, action, placement, and theme identities. All 127 new decisions
  now have concise image-identification and generation-oriented meanings.
- Consolidated the no-leg garment family under the dedicated Panties Category,
  while generic `thong`, `g-string`, `strapless bottom`, and `crotch seam`
  retain their broader Underwear meanings. Added the current `pantsu`, print-
  panty, `boyshorts`, and `assless panties` spellings without creating
  competing identities. `Thong panties` is now distinct from generic thong
  construction, and outlines, transparent outer clothing, transparent panties,
  exposure, absence, displacement, and sexual actions remain separate facts.
- Added 71 safe Broader paths, 47 necessary-fact groups, four narrow Allowed
  Details policies, 29 exact Modifier Values, 62 explicit holds, and 23
  identity reviews. Scoped colors, materials, patterns, and damage preserve
  useful garment bases without suggesting detached modifier values. The
  deprecated `hand in panties` router, unsupported `hand down panties`, and
  source-less `panties removed` record emit no automatic facts.
- Recorded `panties removed` / `unworn panties` as the twenty-fourth recoverable
  merge candidate; 21 other ambiguous, deprecated, reversed, or insufficiently
  supported labels remain explicit existence decisions. All 5,874 pinned exact
  pages and 45 cumulative per-decision evidence records validate. Cumulative
  coverage is 5,919 decisions and 1,024 missing-Tag additions across 61 cohorts.
  The effective vocabulary is 12,702 Tags, with 92 effectively Uncategorized
  and 6,319 blank or boilerplate records. The graph is current at 24,710
  relationships: 20,482 Other Names, 2,675 Broader Tags, 858 Also Means groups,
  140 Allowed Details policies, 546 Modifier Values, and nine Contrary Values.
  `KM-04` and `BUG-007` remain open for other categorized families, unresolved
  existence dispositions, complete note coverage, all 24 merge candidates, and
  the final whole-vocabulary sanity pass. Application version remains 0.80.14;
  this data-only checkpoint warrants focused semantic/compiler and
  documentation checks, not UI or long testing.

- Completed the Shorts boundary for the data-only `KM-04` / `BUG-007`
  vocabulary audit: all 36 unresolved direct Shorts records, four shorts-
  specific records in neighboring Categories, and 44 source-backed missing
  garments, patterns, materials, sports forms, layers, actions, states, and
  skin-mark identities. All 84 decisions now have concise image-identification
  and generation-oriented meanings.
- Corrected `short shorts` to Shorts and `shorts around one leg` to Clothes
  Pull. The unsupported `dark blue shorts` and deprecated ambiguous `legwear
  under shorts` move to explicit Uncategorized existence review instead of
  receiving invented relationships. Added current `short pants`, `jorts`,
  bike-shorts, and short-shorts aliases without creating competing live
  identities, and added the newly evidenced `basketball shorts` concept.
- Added 60 safe Broader paths, 22 necessary-fact groups, seven narrow Allowed
  Details policies, 29 exact Modifier Values, 48 explicit holds, and 17
  identity reviews. Colors, denim, latex, patterns, and damage retain useful
  garment bases without suggesting detached values; the earlier `denim shorts
  → denim` entailment was removed for the same reason. Garment construction
  does not manufacture a sport, wearer role, exposure, scene, activity, or
  missing-clothing fact.
- Nine deprecated, ambiguous, narrow, or insufficiently supported missing
  labels remain explicit existence decisions; no merge candidate was added.
  All 5,768 pinned exact pages and 24 per-decision evidence records validate.
  Cumulative coverage is 5,792 decisions and 962 missing-Tag additions across
  60 cohorts. The effective vocabulary is 12,640 Tags, with 89 effectively
  Uncategorized and 6,384 blank or boilerplate records. The graph is current
  at 24,552 relationships: 20,475 Other Names, 2,604 Broader Tags, 811 Also
  Means groups, 136 Allowed Details policies, 517 Modifier Values, and nine
  Contrary Values. `KM-04` and `BUG-007` remain open for other categorized
  families, source-less and deprecated existence dispositions, complete note
  coverage, all 23 merge candidates, and the final whole-vocabulary sanity
  pass. Application version remains 0.80.14; this data-only checkpoint warrants
  focused semantic/compiler and documentation checks, not UI or long testing.

- Completed the Pants boundary for the data-only `KM-04` / `BUG-007`
  vocabulary audit: all 33 unresolved direct Pants records, seven pants-
  specific records in neighboring categories, and 32 source-backed missing
  garments, patterns, materials, outfits, layering states, viewpoints, and
  actions. All 72 decisions now have concise image-identification and
  generation-oriented meanings.
- Corrected protective open-seat `chaps` to Bottoms, coordinated `pant suit` to
  Clothing, and `torn jeans` to Pants. The unsupported `hand down pants` record
  moves from Pants to an explicit Uncategorized existence and identity hold
  rather than inventing a definition or premature merge. Added the reusable
  high-visibility-clothing base and reviewed `slacks` / `trousers`, flares,
  riding-breeches, flight-pants, and dress-pants aliases without creating
  competing live identities.
- Added 57 safe Broader paths, seven necessary-fact groups, six narrow Allowed
  Details policies, 24 exact Modifier Values, 39 explicit holds, and 12
  identity reviews. Colors, latex, leather, patterns, damage, and the exact
  white-bloomers and torn-jeans states retain useful garment bases without
  suggesting detached modifiers. Pants, shorts, leggings, bloomers, chaps,
  displaced garments, viewpoints, and coordinated outfits remain distinct.
- Thirteen source-less missing compounds plus `hand down pants` remain explicit
  existence decisions; no merge candidate was added. All 5,689 pinned exact
  pages and 19 per-decision evidence records validate. Cumulative coverage is
  5,708 decisions and 918 missing-Tag additions across 59 cohorts. The
  effective vocabulary is 12,596 Tags, with 87 effectively Uncategorized and
  6,424 blank or boilerplate records. The graph is current at 24,426
  relationships: 20,466 Other Names, 2,544 Broader Tags, 790 Also Means groups,
  129 Allowed Details policies, 488 Modifier Values, and nine Contrary Values.
  `KM-04` and `BUG-007` remain open for other categorized families, source-less
  and deprecated existence dispositions, complete note coverage, all 23 merge
  candidates, and the final whole-vocabulary sanity pass. Application version
  remains 0.80.14; this data-only checkpoint warrants focused semantic/compiler
  and documentation checks, not UI or long testing.

- Completed the Skirt boundary for the data-only `KM-04` / `BUG-007`
  vocabulary audit: all 54 exact-source unresolved direct Skirt records, ten
  skirt-specific records already filed in neighboring categories, and 50
  source-backed missing garments, materials, patterns, coordinated outfits,
  layering states, actions, and cultural forms. All 114 decisions now have
  concise image-identification and generation-oriented meanings.
- Corrected `belt skirt` to Belts, `skirt around one leg` to Clothes Pull,
  `skirt set` and `skirt suit` to coordinated Clothing, and `petticoat` and
  `tutu` to Skirts. `Circle skirt` follows the community visual meaning of a
  skirt or dress skirt spread into a disk rather than silently adopting the
  broader fashion-construction meaning. Cross-garment terms such as `circle
  skirt`, `showgirl skirt`, `skirt cutout`, and shorts beneath a skirt or dress
  do not manufacture a standalone `skirt` suggestion.
- Added 79 safe Broader paths, 27 necessary-fact groups, five narrow Allowed
  Details policies, 28 exact Modifier Values, 53 explicit holds, and 28
  identity reviews. Colors, denim, fur, latex, leather, patterns, damage, and
  length retain the useful skirt base without suggesting detached modifiers;
  garment identity does not manufacture exposure, action, wearer identity,
  occupation, location, or scene context.
- Source-less `black pleated skirt`, `dark blue skirt`, `bow skirt`, and nine
  other candidates remain explicit existence decisions rather than receiving
  meanings from lexical form. `Skirt bow` is added as the exact attached-bow
  identity, but is not merged with source-less `bow skirt` without stronger
  evidence. Corrected the preceding Dress cohort's evidence bookkeeping so
  `dress removed`, `sideless dress`, and `vietnamese dress` cite their current
  external research instead of being miscounted as pages in the older pinned
  export. All 5,620 pinned exact pages and 16 per-decision evidence records now
  validate. Cumulative reviewed coverage reaches 5,636 decisions and 886
  missing-Tag additions across 58 cohorts. The effective vocabulary is 12,564
  Tags, with 86 effectively Uncategorized and 6,464 blank or boilerplate
  records. The graph is current at 24,323 relationships: 20,457 Other Names,
  2,487 Broader Tags, 783 Also Means groups, 123 Allowed Details policies, 464
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for other categorized families, source-less and deprecated existence
  dispositions, complete note coverage, all 23 merge candidates, and the final
  whole-vocabulary sanity pass. Application version remains 0.80.14; this
  data-only checkpoint warrants focused semantic/compiler and documentation
  checks, not UI or long testing.

- Completed the Dress boundary for the data-only `KM-04` / `BUG-007`
  vocabulary audit: all 66 unresolved direct Dresses records, ten dress-
  specific records previously filed under neighboring action, accessory,
  material, or uniform categories, and 32 source-backed missing constructions,
  materials, patterns, silhouettes, cultural forms, and actions. All 108
  decisions now have concise image-identification and generation-oriented
  meanings.
- Corrected the semantic placement of `dress removed`, `side slit`, `skirt
  basket`, and `turtleneck dress`; added reviewed qipao/cheongsam, áo dài, ball-
  gown, and nightgown aliases without creating competing live identities. The
  uncertain `cake dress`, `feather dress`, and `half-dress` remain explicit
  existence-review candidates rather than receiving definitions from lexical
  form alone.
- Added 82 safe Broader paths, 21 necessary-fact groups, five narrow Allowed
  Details policies, 28 exact Modifier Values, 52 holds, and 11 identity
  reviews. Color, denim, latex, pattern, fit, damage, and length compounds keep
  the useful `dress` base without suggesting detached modifiers. Garment
  design does not manufacture an event, action, nationality, occupation,
  location, anatomy, or wearer intent.
- Cumulative reviewed coverage reaches 5,522 decisions and 836 missing-Tag
  additions across 57 cohorts. The effective vocabulary is 12,514 Tags, with
  86 effectively Uncategorized and 6,528 blank or boilerplate records. The
  graph is current at 24,180 relationships: 20,453 Other Names, 2,408 Broader
  Tags, 756 Also Means groups, 118 Allowed Details policies, 436 Modifier
  Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open for other
  categorized families, source-less and deprecated existence dispositions,
  complete note coverage, all 23 merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long testing.

- Completed the Shirt boundary for the data-only `KM-04` / `BUG-007`
  vocabulary audit: 59 exact shipped records, one externally corroborated
  black-undershirt composition, and 17 exact missing shirt types, materials,
  layering states, and actions. Seventy-five decisions now have concise image-
  identification and generation-oriented meanings. `Frilled shirt collar`
  moves to Collar, while `adjusting shirt` and `shirt behind neck` enter their
  exact action families.
- Added 65 safe Broader paths, nine necessary-fact groups, six narrow Allowed
  Details policies, 24 exact Modifier Values, 42 explicit holds, and 18
  identity reviews. Color, denim, pattern, fit, damage, length, and black-
  undershirt compounds retain their useful garment bases without suggesting
  detached modifiers. `Chiffon shirt` does not manufacture transparency,
  `college shirt` does not manufacture a student or classroom, and garment
  style does not manufacture occupation or location.
- Added `shirt under shirt` only as a silent compatibility identity and the
  twenty-third recoverable merge candidate with `layered shirt`; its exact
  source defines the same two-shirts-worn-in-layers construction. Ambiguous
  `shirt under dress` is not added because its source redirects to several
  distinct garments. Source-less generated `black striped shirt`, `blue
  striped shirt`, and `magenta shirt` remain explicit existence decisions
  rather than receiving definitions from lexical composition alone.
- All 5,401 cumulative exact research pages and 2,735 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,482 Tags, with 86
  effectively Uncategorized and 6,604 blank or boilerplate records. The graph
  is current at 24,036 relationships: 20,445 Other Names, 2,326 Broader Tags,
  735 Also Means groups, 113 Allowed Details policies, 408 Modifier Values,
  and nine Contrary Values. `KM-04` and `BUG-007` remain open for source-less
  and deprecated existence dispositions, other categorized families, complete
  note coverage, all 23 merge candidates, and the final whole-vocabulary sanity
  pass. Application version remains 0.80.14; this data-only checkpoint warrants
  focused semantic/compiler and documentation checks, not UI or long testing.

- Completed the exact-source Appearance / Body boundary for the data-only
  `KM-04` / `BUG-007` vocabulary audit: all 152 resolvable unresolved direct
  records, four misplaced body companions, 18 exact missing identities, and
  three concepts validated from local, Civitai, or combined evidence. All 177
  decisions now have concise image-identification and generation-oriented
  meanings; 160 Category assignments or corrections separate body traits and
  anatomy from focus, pose, action, sex, clothing, exposure, objects, effects,
  composition, drawing errors, and deprecated compatibility routers.
- Added 58 safe necessary-fact relationships, four narrow Allowed Details
  policies, six exact Modifier Values, 32 explicit relationship holds, and 38
  identity decisions. Detailed size and length compounds retain useful body-
  part bases while detached modifiers stay out of suggestions: `large feet`
  yields `feet`, and `long legs` yields `legs`, but neither emits `large` or
  `long`. Deprecated `breast hold`, `unfastened`, and `neck` remain silent,
  compatibility-oriented records; `neck focus` and `bad neck` were added so
  the reviewed alternatives are available. `Womb window` now means a bounded
  lower-abdominal viewing/access feature, while new `mechanical womb` means the
  distinct artificial gestation system it may reveal or that may exist as a
  separate engineered chamber. `Embedded penetrable sex toy` records the
  installed device's penetrable function; it may coexist with either concept
  but does not establish gestation or a window. `Xray`, `x-ray view`, and
  `xrayvision` resolve to their reviewed canonical identities. Source-less
  `6 arms` remains an explicit existence decision.
- Added per-decision evidence provenance to the semantic compiler.
  Exact community-derived decisions still require their pinned wiki pages,
  while locally reviewed, external, or combined evidence records a concise abstract
  and never retains the supplied example image, local path, or file hash.
- All 5,314 cumulative exact research pages and 2,735 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,461 Tags, with 84
  effectively Uncategorized and 6,680 blank or boilerplate records. The
  deterministic graph reaches 23,916 relationships: 20,445 Other Names,
  2,246 Broader Tags, 725 Also Means groups, 107 Allowed Details policies, 384
  Modifier Values, and nine Contrary Values. The Body audit is included in the
  public-source allowlist.

- Completed the adjacent See-Through and Transparent Object boundary: all 18
  unresolved shipped records plus four missing hollow-body, transparent-body,
  translucent-body, and x-ray-glasses identities. Seven Category corrections
  organize body material, garment material, object material, composition,
  in-world capability, eyewear, empty-body state, and ambiguous compatibility
  terms by what each tag asserts.
  Bare `see-through` becomes a silent compatibility umbrella, and `see-through
  clothing` / `see-through clothes` becomes the twenty-second recoverable merge
  candidate rather than two competing active meanings.
- Added 15 reviewed Broader paths, one necessary x-ray-vision fact, eight holds,
  and eight identity decisions. Transparent and translucent bodies remain
  different material treatments; hollow body does not imply transparency;
  see-through silhouette does not imply sheer clothing; `see-through breasts`
  stays silent because usage conflicts between transparent tissue and sheer
  clothing; and route-specific
  generator phrases such as `vaginal xray` remain compositions of `x-ray` plus
  the exact act rather than redundant aliases.
- All 5,327 cumulative exact research pages and 2,735 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,465 Tags, with 86
  effectively Uncategorized and 6,662 blank or boilerplate records. The graph
  is current at 23,932 relationships: 20,445 Other Names, 2,261 Broader Tags,
  726 Also Means groups, 107 Allowed Details policies, 384 Modifier Values, and
  nine Contrary Values. `KM-04` and `BUG-007` remain open for source-less and
  deprecated existence dispositions, other categorized families, complete
  note coverage, all 22 merge candidates, and the final whole-vocabulary sanity
  pass. Application version remains 0.80.14; this data-only checkpoint warrants
  focused semantic/compiler and documentation checks, not UI or long testing.

- Completed the exact-source Holding boundary for the data-only `KM-04` /
  `BUG-007` vocabulary audit: all 165 unresolved direct records, including five
  zero-observation legacy routers, plus 20 highest-observation exact missing
  garment, hair, instrument, food, weapon-position, body, and detached-head
  identities. All 185 decisions now have concise image-identification and
  generation-oriented meanings; 29 Category assignments or corrections move
  reciprocal contact, body holding, concealed positioning, viewer-relative
  composition, breath holding, and worn-garment lifting outside generic Holding.
- Added 159 safe necessary-object relationships, 185 explicit relationship
  holds, and 30 identity decisions. Detailed compounds retain useful objects—
  `holding sword` yields `sword` and its existing weapon ancestry, while
  `holding guitar` yields guitar and instrument—but deliberately do not suggest
  generic `holding`. That broad umbrella remains useful for organization and
  search but would be redundant in training or generation text until those
  projections have a distinct specificity policy. Ambiguous `holding leg`,
  `holding head`, `holding hair`, and `holding clothes` emit no automatic facts.
- All 5,140 cumulative exact research pages and 2,721 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,441 Tags, with 81
  effectively Uncategorized and 6,837 blank or boilerplate records. The
  deterministic graph is current at 23,842 relationships: 20,439 Other Names,
  2,246 Broader Tags, 667 Also Means groups, 103 Allowed Details policies, 378
  Modifier Values, and nine Contrary Values. The Holding audit is included in
  the public-source allowlist. `KM-04` and `BUG-007` remain open for three
  source-less Holding existence decisions, other categorized families,
  complete note coverage, all 21 merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Completed the direct Scene Location boundary for the data-only `KM-04` /
  `BUG-007` vocabulary audit: all 89 unresolved exact records, seven central
  existing indoor, outdoor, natural, road, station, and amusement-setting
  companions, and 23 exact missing retail, worship, transport, agricultural,
  lodging, and industrial locations. All 119 decisions now have concise image-
  identification and generation-oriented meanings; 34 Category assignments or
  corrections separate natural-scene composition, national or historical
  themes, and ride or structure objects from literal depicted locations.
- Added 32 reviewed Broader relationships and 50 necessary-fact groups while
  recording 119 explicit holds and 36 identity decisions. Location evidence no
  longer manufactures activity, occupation, mood, residents, culture, weather,
  or assumed objects: `ocean` safely yields `water` and `outdoors`; `floating
  island` yields `island` and `sky` without detached `floating`; `tokyo (city)`
  yields `city` without automatically asserting `japan`; and a lone `ferris
  wheel` does not imply an amusement park.
- All 4,955 cumulative exact research pages and 2,561 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,421 Tags, with 81
  effectively Uncategorized and 7,002 blank or boilerplate records. The
  deterministic graph is current at 23,683 relationships: 20,439 Other Names,
  2,246 Broader Tags, 508 Also Means groups, 103 Allowed Details policies, 378
  Modifier Values, and nine Contrary Values. The Location audit is included in
  the public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all 21 merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Completed the remaining exact live or documented Pose boundary for the data-
  only `KM-04` / `BUG-007` vocabulary audit: 90 shipped records, including six
  zero-observation ambiguous legacy routers, plus 26 exact missing bow, hug,
  hand-contact, gesture, accessory, theme, support, and yoga identities. All
  116 decisions have concise image-identification and generation-oriented
  meanings; 71 Category assignments or corrections place observable actions,
  sex, shapes, text, relationships, expressions, composition, objects, and
  accessories outside generic Pose where appropriate.
- Added 19 reviewed Broader relationships and 32 necessary-fact groups while
  recording 116 explicit holds and 35 unique identity decisions. Ambiguous
  `arm between legs`, `hands on own breasts`, `hands on ass`, `hands in hair`,
  `hand on leg`, and `hand on forehead` remain compatibility-visible but emit
  no automatic suggestions. Exact constructions stay distinct: `flower
  eyepatch` entails flower plus eyepatch, while `flower over eye` entails flower
  plus one-eye-covered; `hand on wall` does not become `against wall`; and the
  symbolic `arrow through heart` entails only the visible heart rather than
  emotion, injury, or an ambiguous standalone arrow.
- All 4,836 cumulative exact research pages and 2,472 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,398 Tags, with 81
  effectively Uncategorized and 7,098 blank or boilerplate records. The
  deterministic graph is current at 23,601 relationships: 20,439 Other Names,
  2,214 Broader Tags, 458 Also Means groups, 103 Allowed Details policies, 378
  Modifier Values, and nine Contrary Values. The third Pose audit is included
  in the public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all 21 merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with the next 100 highest-observation unresolved
  exact Pose records, six direct shipped count companions, and 24 exact missing
  contact, gesture, glass-contact, heart-hand, clothing-lift, and anatomy
  identities. All 130 decisions now have concise image-identification and
  generation-oriented meanings. Fifty-six Category assignments or corrections
  distinguish Action, Sex, Kissing, Laying, Holding, Adjusting, Food, Shapes,
  Clothing Accessories, Grabbing, and Lifting from generic Pose where the
  observable meaning belongs elsewhere.
- Twenty-five reviewed Broader relationships and 17 necessary-fact groups retain
  only safe paths for posture subtypes, exact sex-position geometry, mouth-held
  objects, visible symbols, clothing lifts, shared objects, and count-specific
  gestures or contacts. One hundred thirty holds and 26 identity reviews block
  unsupported emotion, intent, consent, relationship, occupation, species,
  cause, motion, and neighboring-pose inference.
- Kept lexical and contextual neighbors from contaminating training or
  generation text: `finger gun` never suggests an actual `gun`; `pillow hug`
  suggests `hugging object` but not person-to-person `hug`; and `condom in
  mouth` emits only the visibly required condom and mouth-hold facts rather than
  a sex act or invitation. Source-less `bunny pose` overlaps exact `rabbit pose`
  and becomes the twenty-first recoverable merge candidate, while exact `bunny
  ears prank` remains a separate V-sign gesture behind another person's head.
- All 4,720 cumulative exact research pages and 2,388 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,372 Tags, with 81
  effectively Uncategorized and 7,188 blank or boilerplate records. The
  deterministic graph is current at 23,550 relationships: 20,439 Other Names,
  2,195 Broader Tags, 426 Also Means groups, 103 Allowed Details policies, 378
  Modifier Values, and nine Contrary Values. The second Pose audit is included
  in the public-source allowlist. `KM-04` and `BUG-007` remain open for the 96
  other exact unresolved Pose records, other categorized families, non-exact
  and source-less existence decisions, complete note coverage, all 21 merge
  candidates, and the final whole-vocabulary sanity pass. Application version
  remains 0.80.14; this data-only checkpoint warrants focused semantic/compiler
  and documentation checks, not UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with the 100 highest-observation unresolved exact
  Pose records, direct muscle-display companions, and 33 established missing
  posture, gesture, restraint, interaction, viewpoint, and weapon identities.
  All 135 decisions now have concise image-identification and generation-
  oriented meanings. Fifty-eight Category assignments or corrections separate
  actions, sitting forms, sexual positions, composition, anatomy, water
  relations, hair style, and weapons from generic Pose when their observable
  meaning belongs elsewhere.
- Thirty reviewed Broader relationships and 23 necessary-fact groups preserve
  only required paths such as exact sitting and split forms, bound body-part
  variants, count-specific gestures, sex-position components, and visible
  support or viewpoint facts. One hundred twenty-one holds and 47 identity
  reviews prevent a pose from manufacturing emotion, intent, occupation,
  sexual context, species, camera direction, or adjacent geometry.
- Corrected the misleading lexical reading of `arm cannon`: it is an integrated
  gun covering or replacing an arm and safely suggests only `gun`, never the
  muscle-display pose or anatomy. `flexing` remains the broad display action,
  `biceps` remains visible upper-arm anatomy, and the added `double biceps pose`
  safely specializes `flexing` and entails `biceps`. Five source-less ownership
  or word-order duplicates become recoverable merge candidates without changing
  stable IDs: `hand on hip`, `hands on hips`, `object hug`, `arm around waist`,
  and `arms around waist` against their exact reviewed destinations.
- All 4,590 cumulative exact research pages and 2,288 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,348 Tags, with 81
  effectively Uncategorized and 7,294 blank or boilerplate records. The
  deterministic graph is current at 23,508 relationships: 20,439 Other Names,
  2,170 Broader Tags, 409 Also Means groups, 103 Allowed Details policies, 378
  Modifier Values, and nine Contrary Values. The Pose audit is included in the
  public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all 20 merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with 67 exact Face-family pages spanning lips,
  noses, mouth and teeth shapes, eyebrows, saliva, face-local shadow and glow,
  silhouettes, expression constructions, cosmetic objects, and mouth-focused
  composition. Thirty-nine still-boilerplate shipped records and 28 missing
  active identities now have concise image-identification and generation-
  oriented meanings. Thirty-nine Category assignments or corrections place
  visible cosmetic products in Objects; named expressions in Expression;
  charts and eyed silhouettes in Composition; nosebleeds in Blood; saliva
  trails in Fluid; face-local lighting conventions in Effects; missing noses
  in Missing Bodypart; clown noses in Clothing Accessories; text inside mouths
  in Text; physical whiskers in Fur; and mouth-focused compositions in Subject
  Focus rather than forcing every neighbor into Face.
- Thirty-three reviewed Broader relationships and six necessary-fact groups
  retain only scoped paths such as colored or detailed lips to `lips`, exact
  nose forms to `nose`, sharp or clenched teeth to `teeth`, excessive
  nosebleeds to `nosebleed`, and the visible components required by expression
  charts, sneers, runny noses, glowing mouths, and Kubrick stares. Sixty-two
  holds and 20 identity reviews prevent facial geometry, color, shadow, fluid,
  expression, accessories, or composition from manufacturing emotions, causes,
  species, actions, character roles, cosmetic application, or adjacent forms.
- One scoped Color Allowed Details policy and twelve Modifier Values support
  established `<color> lips` identities. A complete Tag such as `red lips`
  safely suggests `lips` for organization and search but never detached `red`
  or inferred `lipstick` for image annotation, training text, or generation
  prompts. Source-less `big nose` overlaps exact `large nose` and becomes the
  fifteenth recoverable merge candidate without changing either stable ID;
  source-less `lion nose`, generic `eyebrows`, ambiguous `pouty lips`, and
  other unsupported names remain explicit existence or identity decisions.
- All 4,455 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,315 Tags, with 81
  effectively Uncategorized and 7,396 blank or boilerplate records. The
  deterministic graph is current at 23,455 relationships: 20,439 Other Names,
  2,140 Broader Tags, 386 Also Means groups, 103 Allowed Details policies, 378
  Modifier Values, and nine Contrary Values. The Face audit is included in the
  public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all fifteen merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with 81 exact Eyes-family pages spanning iris and
  pupil color, sclera, eye anatomy and count, gaze alignment, prosthetics,
  stylized eye shapes, glow and energy effects, text, expressions, and eye-
  directed actions. Forty-four still-boilerplate shipped records and 37
  missing active identities now have concise image-identification and
  generation-oriented meanings. Forty-seven Category assignments or
  corrections move pupil and sclera concepts into their established branches;
  `akanbe` and `pleading eyes` to Expression; `sideways glance` to Looking;
  `shading eyes` to Covering; eye trails, glow, electricity, and beams to
  Effects; missing-eye anatomy to Missing Bodypart; `text in eyes` to Text;
  `eye poke` to Action; `googly eyes` to Objects; and `fake eyelashes` to
  Makeup.
- Nineteen reviewed Broader relationships and two necessary-fact groups retain
  only safe scoped paths such as `rainbow eyes` / `gradient eyes` / `two-tone
  eyes` to `multicolored eyes`, `missing eye` to `one-eyed`, mechanical and
  glass eyes to `artificial eye`, gaze-alignment subtypes to `asymmetrical
  eyes`, and `akanbe` to its eyelid-pull and tongue-out components. Seventy-two
  holds and 35 identity reviews prevent eye shape, color, gaze, glow, injury,
  disability, or character-relative design from manufacturing emotions,
  causes, species, directions, states, or neighboring eye structures.
- No Allowed Details or Modifier Values are added. A complete Tag such as
  `blue eyes`, `rainbow eyes`, or `green pupils` remains useful for
  identification, search, and generation, while the detached `blue`,
  `rainbow`, or `green` value is not independently suggested. The source-less
  `fiery eye` overlaps exact `flaming eye`, and source-less `teal eyes`
  overlaps the source's explicit teal coverage under `aqua eyes`; both pairs
  become recoverable merge candidates without changing any stable ID.
  Source-less `large eyes`, oval-eye variants, and `pale blue eyes` remain
  explicit existence decisions rather than guessed aliases. Animated-only
  `blinking`, deprecated `big eyes`, and series-specific eye systems are not
  added to this still-image semantic family.
- All 4,388 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,287 Tags, with 81
  effectively Uncategorized and 7,435 blank or boilerplate records. The
  deterministic graph is current at 23,403 relationships: 20,439 Other Names,
  2,107 Broader Tags, 380 Also Means groups, 102 Allowed Details policies, 366
  Modifier Values, and nine Contrary Values. The Eyes audit is included in the
  public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all fourteen merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with 112 exact Expression-family pages spanning
  named emotions, smiles, blush, eye and mouth constructions, punctuation
  faces, reactions, role/context distinctions, composition, and action. Seventy-
  six still-boilerplate shipped records and 36 missing active identities now
  have concise image-identification and generation-oriented meanings. Fifty
  Category assignments or corrections move eye-only forms to Eyes, mouth and
  eyebrow anatomy to Face, `turn pale` to Skin, `heavy breathing` and
  `stifled laugh` to Action, `tehepero` to Pose, `multiple expressions` to
  Composition, `color drain` to Effects, `smiley face` to Text, and
  `assertive female` to Occupation / Role.
- Twenty-eight reviewed Broader relationships and 26 necessary-fact groups
  retain safe smile, frown, blush, eye, mouth, wink, tongue, tears, eyebrow,
  and composite-expression paths. Seventy-seven holds and 23 identity reviews
  prevent shapes from manufacturing emotions or causes, emotional states from
  manufacturing common cues, sexual context from becoming a depicted act,
  local face or panel color from becoming image-wide `monochrome`, and symbols
  from becoming character expressions. No Allowed Details or Modifier Values
  are added: `light smile` and `light blush` remain established exact
  identities because the existing `light` Tag denotes illumination rather than
  a compatible expression-intensity modifier.
- The source-less `:x` record overlaps the exact active `x mouth` identity and
  becomes the twelfth recoverable merge candidate without changing either
  stable ID. Source-less `=3` remains under existence review rather than being
  assumed equivalent to `:3`; deprecated `>o<` remains a compatibility identity
  distinct from its separately useful `> <` and `:o` components.
- All 4,307 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,250 Tags, with 81
  effectively Uncategorized and 7,479 blank or boilerplate records. The
  deterministic graph is current at 23,382 relationships: 20,439 Other Names,
  2,088 Broader Tags, 378 Also Means groups, 102 Allowed Details policies, 366
  Modifier Values, and nine Contrary Values. The Expression audit is included
  in the public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all twelve merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with 80 exact Animal Ears/Ears-family pages
  spanning species-like forms, real versus fake anatomy, construction, size,
  posture, count, placement, visibility, ornaments, piercings, headwear,
  actions, character-relative absence, and alternate designs. Fifty-nine still-
  boilerplate shipped records and 21 missing active identities now have concise
  image-identification and generation-oriented meanings. Twenty-three Category
  assignments or corrections include moving `animal ear piercing` to Piercing,
  `notched ear` to Ears, drawn forms to Composition, missing ears to Missing
  Bodypart, and interaction or accessory records to their exact families.
- Generic `animal ears` intentionally covers both visible real and fake
  animal-like forms, but ordinary animal subjects, drawn overlays, and
  character-relative absence remain distinct. Extra human-plus-animal ears do
  not collapse into several animal-ear pairs; naturally droopy or floppy ears
  remain distinct from temporary one- or two-ear lowering; headwear and
  headphones with fake ears do not create real anatomy; and ear materials,
  species, emotions, accessories, roles, and interactions remain compound-
  scoped unless independently visible.
- Forty-seven reviewed Broader relationships and 17 necessary-fact groups
  retain safe animal-ear, species, state, accessory, piercing, action, and
  alternate-design paths. One narrow Allowed Details policy and Modifier Value
  compose `long pointy ears` without suggesting detached `long`. Fifty-one
  holds and 24 identity reviews preserve species, anatomy, construction,
  posture, count, attachment, injury, and interaction boundaries. The zero-post
  `pokemon ears` compatibility page only directs users to `animal ears`, so the
  pair becomes the eleventh recoverable merge candidate without changing
  either stable record.
- All 4,195 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,214 Tags, with 81
  effectively Uncategorized and 7,555 blank or boilerplate records. The
  deterministic graph is current at 23,323 relationships: 20,434 Other Names,
  2,060 Broader Tags, 352 Also Means groups, 102 Allowed Details policies, 366
  Modifier Values, and nine Contrary Values. The Animal Ears audit is included
  in the public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all eleven merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with 72 exact Wings-family pages spanning real,
  fake, drawn, detached, elemental, mechanical, species-like, color, pattern,
  count, placement, damage, ornament, action, pose, and character-relative
  meanings. Forty-six still-boilerplate shipped records and 26 missing active
  identities now have concise image-identification and generation-oriented
  meanings. `Winged helmet` moves from generic Clothing Accessories to Armor;
  action, pose, composition, piercing, censor, hair, and alternate-design
  records retain their exact semantic Categories.
- Real wing anatomy is no longer inferred from word overlap. Fake and drawn
  wings do not suggest `wings`; winged helmets and wing collars do not create
  anatomy; missing wings do not suggest a present wing; wing-shaped hair stays
  distinct from head wings; and ankle/leg placements do not guess whether the
  form is anatomical, detached, drawn, or attached to footwear. Materials,
  species forms, complete supernatural identities, emotions, and censored
  context remain compound-scoped unless separately visible.
- Fifty-eight reviewed Broader relationships and six necessary-fact groups
  retain safe wing, insect-wing, helmet, hug, piercing, ornament, pose, and
  censor paths. Three narrow Allowed Details policies and 15 Modifier Values
  cover twelve wing colors, multicolored/two-tone patterns, and torn state
  without emitting detached modifier fragments. Forty-four holds and 20
  identity reviews preserve anatomy, construction, placement, count, design,
  state, and symbolic boundaries. Source-less `large wings` and exact
  `oversized wings` become the tenth recoverable merge candidate; neither
  stable identity changes automatically.
- All 4,115 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,193 Tags, with 81
  effectively Uncategorized and 7,614 blank or boilerplate records. The
  deterministic graph is current at 23,257 relationships: 20,434 Other Names,
  2,013 Broader Tags, 335 Also Means groups, 101 Allowed Details policies, 365
  Modifier Values, and nine Contrary Values. The Wings audit is included in
  the public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all ten merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with 100 exact Tail-family pages spanning species
  forms, construction, count, color, pattern, size, ornaments, actions, poses,
  absence, and hairstyle collisions. Seventy-three still-boilerplate shipped
  records and 27 missing exact identities now have concise image-identification
  and generation-oriented meanings. Six existing Category corrections move
  `anal tail` to Sex Objects, `tri tails` and `quad tails` to Hair Style,
  wrapping and raised-tail states to their proper families, and `tail ring` to
  Ring.
- Detailed natural, artificial, elemental, mechanical, and species-tail forms
  retain `tail` only when the broad visible fact is always valid. `Missing
  tail` never suggests a present tail; `forked tail` remains one split
  appendage rather than two tails; normal `multiple tails` remains distinct
  from character-relative `extra tails`; ghost and arthropod-abdomen forms do
  not manufacture ordinary anatomical-tail facts. The absent effective
  `animal tail` zero-post router is not created merely to merge it, while
  source-less `long tail` and `hedgehog tail` remain queued for existence
  review.
- Seventy-two reviewed Broader relationships and 21 necessary-fact groups
  retain safe type, count, ornament, pose, and action paths. Three narrow
  Allowed Details policies and 17 Modifier Values cover twelve tail colors,
  three patterns, and large/short size without suggesting detached color,
  pattern, or size tokens. Thirty-eight holds and 19 identity reviews preserve
  species, costume, count, anatomy, pose, attachment, and explicit-content
  boundaries. The earlier Ribbon-family hold is refined because the complete
  Tail source explicitly establishes `tail ribbon` as a `tail ornament`, while
  still withholding `bow` unless a bow shape is visible.
- All 4,043 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,167 Tags, with 81
  effectively Uncategorized and 7,660 blank or boilerplate records. The
  deterministic graph is current at 23,170 relationships: 20,429 Other Names,
  1,955 Broader Tags, 329 Also Means groups, 98 Allowed Details policies, 350
  Modifier Values, and nine Contrary Values. The Tail audit is included in the
  public-source allowlist. `KM-04` and `BUG-007` remain open for other
  categorized families, non-exact and source-less existence decisions,
  complete note coverage, all nine merge candidates, and the final whole-
  vocabulary sanity pass. Application version remains 0.80.14; this data-only
  checkpoint warrants focused semantic/compiler and documentation checks, not
  UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with 111 exact Hat-family pages spanning hat
  types, orientations, wear states, attachments, protective outliers, and
  neighboring headwear. Seventy-six still-unreviewed shipped records and 35
  missing exact identities now have concise image-identification and
  generation-oriented meanings. Thirty-three existing Category corrections
  separate true hats from a bowl on the head, hard and pith helmets, visible
  actions, holding states, missing clothing, and broad headwear states.
- The generic `hat` identity no longer flattens every object worn on the head.
  `Bowl hat` resolves to `bowl` plus `object on head`, while `hard hat` and
  `pith helmet` resolve to `helmet` rather than `hat`. Miniature hats remain
  distinct from full-sized forms and fascinators; animal hats do not imply
  anatomical ears or animals; decorative hat motifs do not emit detached
  flowers, food, animals, plants, skulls, symbols, or wings.
- Ninety-two reviewed Broader relationships and 12 necessary-fact groups retain
  safe type, state, object, and action paths. Two narrow Allowed Details
  policies and 13 Modifier Values cover the twelve active hat colors and
  `large hat` without suggesting detached color or size tokens. Fifty-five
  holds and 25 identity reviews preserve uncertain construction, role, theme,
  action, and attachment boundaries. `Cabbie hat` / `newsboy cap` becomes the
  ninth recoverable merge candidate because the shipped former record has no
  exact page and the current latter definition names cabbie hat as the same
  identity; neither stable ID changes automatically.
- All 3,943 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,140 Tags, with 81
  effectively Uncategorized and 7,733 blank or boilerplate records. The
  deterministic graph is current at 23,050 relationships: 20,422 Other Names,
  1,883 Broader Tags, 308 Also Means groups, 95 Allowed Details policies, 333
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for other categorized families, non-exact Uncategorized and source-less
  existence decisions, complete note coverage, all nine merge candidates, and
  the final whole-vocabulary sanity pass. Added the follow-on `KM-05` audit so
  the completed vocabulary can be evaluated for consumer-specific fitness
  across search, image identification, maximal Image Knowledge, training
  projection, generation planning, and compatibility resolution instead of
  assuming every valid community relationship belongs in every path. This
  audit complements rather than replaces the goal-specific `TRN-02` and
  model-specific `GEN-07` investigations. The continuing `BUG-094` public-source
  boundary now also allowlists the 15 reviewed semantic-audit JSON inputs that
  accumulated after cohort 026, including this Hat-family input, without
  admitting private maintainer state or optional components. Application version
  remains 0.80.14; this data-only checkpoint warrants focused semantic/compiler
  and documentation checks, not UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with the complete Footwear and Boots families,
  exact neighboring footwear types, and observable adjusting, holding,
  removal, loss, and unworn states. Eighty-one still-unreviewed shipped records
  and 29 missing exact identities now have concise image-identification and
  generation-oriented meanings. Eighteen existing Category corrections place
  socks, bows, laces, actions, holding states, slippers, sneakers, shoes, and
  boots by what they depict rather than by a shared word.
- Shoes, boots, sandals, and slippers remain distinct by ankle height,
  openness, construction, and intended use. Deprecated broad routers such as
  `black footwear`, `platform footwear`, and `holding footwear` remain
  available for historical interpretation but cannot guess a specific
  footwear type. `High tops` remain shoes rather than boots, `footwear bow`
  resolves only to `bow`, and `no shoes` does not imply shoes, unworn shoes, or
  bare feet.
- Sixty reviewed Broader relationships and 13 necessary-fact groups retain
  safe exact paths such as `high heel boots` to both `boots` and `high heels`,
  `holding shoes` to `holding` plus `unworn shoes`, and `adjusting shoe` to
  `adjusting footwear` plus `shoes`. Three narrow Allowed Details policies and
  three Modifier Values cover only black shoes, black boots, and leather boots;
  detached `black` and `leather` are not related suggestions or independent
  training/generation tokens. Fifty-six holds and 24 identity reviews retain
  uncertain or compatibility boundaries; no new merge candidate is added.
- All 3,832 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,105 Tags, with 81
  effectively Uncategorized and 7,809 blank or boilerplate records. The
  deterministic graph is current at 22,916 relationships: 20,407 Other Names,
  1,791 Broader Tags, 296 Also Means groups, 93 Allowed Details policies, 320
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for other categorized families, non-exact Uncategorized and source-less
  existence decisions, complete note coverage, all eight merge candidates,
  and the final whole-vocabulary sanity pass. Application version remains
  0.80.14; this data-only checkpoint warrants focused semantic/compiler checks,
  not UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with the complete 42-Tag Gloves category, 11
  neighboring exact companions, and 23 missing exact identities. Fifty-one
  still-unreviewed shipped records and all additions now have concise image-
  identification and generation-oriented meanings. `Baseball mitt`, `bridal
  gauntlets`, and `yugake` move into Gloves; action, holding, armor, biting,
  clothing-cutout, and accessory concepts retain their more precise Categories.
- The generic `gloves` identity remains limited to handwear with separate
  finger openings. Mittens, oven mitts, boxing gloves, baseball mitts, bridal
  gauntlets, armored gauntlets, and hand wraps remain distinct where their
  construction changes identification or prompting. Forty-six reviewed Broader
  relationships and 18 necessary-fact groups retain safe object and action
  paths: for example, `glove in mouth` resolves to `gloves` plus `mouth hold`,
  while `holding gloves` resolves to `holding` plus `unworn gloves`.
- Four narrow Allowed Details policies and 21 Modifier Values cover reviewed
  glove color, material, pattern, and state compounds without suggesting
  detached values such as `black`, `lace`, or `two-tone`. `Frilled gloves`
  instead resolves to `gloves` plus `frills`; generic `gloves` is deliberately
  not inferred from `no gloves`, `boxing gloves`, or `spiked gauntlets`. The
  deprecated `santa gloves` router and ambiguous mixed-use `cat paws` identity
  remain queued for final existence or split review. Forty holds and 23 identity
  reviews preserve these boundaries; no new merge candidate is added.
- All 3,722 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,076 Tags, with 81
  effectively Uncategorized and 7,890 blank or boilerplate records. The
  deterministic graph is current at 22,825 relationships: 20,395 Other Names,
  1,731 Broader Tags, 283 Also Means groups, 90 Allowed Details policies, 317
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for other categorized families, non-exact Uncategorized and source-less
  existence decisions, complete note coverage, all eight merge candidates,
  and the final whole-vocabulary sanity pass. Application version remains
  0.80.14; this data-only checkpoint warrants focused semantic/compiler checks,
  not UI or long application testing.

- Continued the already-categorized phase of the data-only `KM-04` /
  `BUG-007` vocabulary audit with the complete 70-Tag Hair Ornament browsing
  family. Sixty-seven not-yet-reviewed shipped records now have concise image-
  identification and generation-oriented meanings, while the earlier `hair
  tie` and `limiter (tsukumo sana)` decisions remain authoritative. `Hair tie
  in mouth` moves to Holding; the other functional and decorative hair
  accessories remain browsable together without falsely making every tie, bow,
  ribbon, clip, or pin imply the strict decorative `hair ornament` identity.
- Added the obvious high-observation live `sphere hair ornament` identity.
  Sixty-five reviewed Broader relationships and one necessary-fact group retain
  safe bases for exact motifs, functional accessories, quantity forms, and the
  mouth-held action. No Allowed Details or Modifier Values were added: animal,
  food, star, heart, and other motif words belong to the compound ornament and
  must not become detached suggestions or prompt/training tokens. Twenty-two
  holds and 12 identity reviews preserve those boundaries.
- Current official evidence now deletes and aliases the formerly distinct
  `hairpin` identity to `hairclip`, so that pair becomes the eighth recoverable
  merge candidate without rewriting stable IDs or historical Image Knowledge.
  The shipped `spaceship hair ornament` label has no live exact page in the
  pinned source and its current page is deleted; it remains unchanged but is
  explicitly queued for the final compatibility-only or recoverable-retirement
  disposition instead of receiving an invented reviewed definition.
- All 3,648 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,053 Tags, with 81
  effectively Uncategorized and 7,941 blank or boilerplate records. The
  deterministic graph is current at 22,726 relationships: 20,385 Other Names,
  1,685 Broader Tags, 265 Also Means groups, 86 Allowed Details policies, 296
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for other categorized families, non-exact Uncategorized and source-less
  existence decisions, complete note coverage, all eight merge candidates,
  and the final whole-vocabulary sanity pass. Application version remains
  0.80.14; this data-only checkpoint warrants focused semantic/compiler checks,
  not UI or long application testing.

- Began the required already-categorized-family phase of the data-only `KM-04`
  / `BUG-007` vocabulary audit with all 46 shipped Ribbon-category Tags plus
  two exact missing destinations. Every record now has a concise image-
  identification and generation-oriented meaning. Thirteen Category corrections
  move action, body-state, hairstyle, neckwear, holding, and garment-specific
  concepts out of the generic Ribbon bucket while retaining true ribbon types
  and placements together.
- `ribbon-trimmed legwear` is retained as a deprecated compatibility router,
  while the source-required `ribbon-trimmed socks` and `ribbon-trimmed
  thighhighs` become precise canonical Tags. Thirty-seven reviewed Broader
  relationships and ten necessary-fact groups preserve safe bases without
  turning related bows, bands, garments, anatomy, gift symbolism, or sexual
  context into automatic facts. Three narrow Allowed Details policies and 17
  Modifier Values cover the active ribbon color, pattern, and size compounds;
  `frilled ribbon` instead resolves to the two canonical facts `ribbon` and
  `frills` because no standalone `frilled` Tag identity exists.
- All 3,580 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,052 Tags, with 81
  effectively Uncategorized and 8,008 blank or boilerplate records. The
  deterministic graph is current at 22,660 relationships: 20,385 Other Names,
  1,620 Broader Tags, 264 Also Means groups, 86 Allowed Details policies, 296
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the other categorized families, non-exact Uncategorized records, complete
  note coverage, all seven merge candidates and broader existence decisions,
  and the final whole-vocabulary sanity pass. Application version remains
  0.80.14; this data-only checkpoint warrants focused semantic/compiler checks,
  not UI or long application testing.

- Completed the exact-source effectively Uncategorized tail of the data-only
  `KM-04` / `BUG-007` vocabulary audit. The thirty-sixth cohort reviews the
  remaining 28 zero-observation compatibility records explicitly rather than
  presenting them as popularity-ranked evidence, and adds the three missing
  canonical destinations `donut`, `mechabare`, and `plugsuit (evangelion)`.
  Concise notes now distinguish observable meanings from ambiguous legacy
  routers and direct new identification, prompting, and training annotation
  toward the precise vocabulary.
- Three reviewed Broader relationships retain safe search bases. Exact white-
  towel and white-wristband compositions retain their bases and reviewed color
  values without suggesting detached `white`; 31 holds suppress ambiguous
  devices, species, garments, objects, contexts, and neighboring concepts.
  Eight identity reviews add `doughnut` / `donut`, `mechanical parts` /
  `mechabare`, and `plugsuit` / `plugsuit (evangelion)` as recoverable merge
  candidates without changing any stable identity automatically.
- All 3,532 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary is 12,050 Tags, with no exact-
  source unresolved Uncategorized records, 81 other effectively Uncategorized
  records, and 8,054 blank or boilerplate notes. The deterministic graph is
  current at 22,593 relationships: 20,385 Other Names, 1,583 Broader Tags, 254
  Also Means groups, 83 Allowed Details policies, 279 Modifier Values, and nine
  Contrary Values. `KM-04` and `BUG-007` remain open for non-exact
  Uncategorized records, categorized-family review, complete note coverage,
  all seven merge candidates and broader existence decisions, and the final
  whole-vocabulary sanity pass. Application version remains 0.80.14; this
  data-only checkpoint warrants focused semantic/compiler checks, not UI or
  long application testing.

- Continued the data-only `KM-04` / `BUG-007` vocabulary audit with the
  thirty-fifth 100-Tag cohort. All selected records now have concise image-
  identification and generation-oriented notes plus reviewed Categories. The
  low-observation tail explicitly identifies broad compatibility routers and
  directs new annotation toward precise meanings without making those routers
  automatic training or generation facts.
- Forty-two reviewed Broader relationships and one necessary visible-fact group
  improve safe search paths. Exact orange-goggles and black-wristband color
  compositions retain their bases while detached colors remain suppressed.
  Ninety-four holds prevent props, participants, settings, brands, components,
  likely causes, and narrative interpretation from becoming automatic facts.
  Twelve identity reviews add `black blindfold` / `blindfold` and `carrying bag`
  / `holding bag` as merge candidates for the recoverable comparison workflow;
  no identity is merged automatically.
- All 3,501 cumulative exact research pages and 2,188 ranked Tags pass pinned-
  source validation. The effective vocabulary remains 12,047 Tags, with 109
  effectively Uncategorized and 8,082 blank or boilerplate records. The
  deterministic graph is current at 22,578 relationships: 20,376 Other Names,
  1,580 Broader Tags, 254 Also Means groups, 82 Allowed Details policies, 277
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for 28 exact unresolved Uncategorized candidates, categorized-family review,
  complete note coverage, all four merge/existence decisions, and final whole-
  vocabulary sanity checks. Application version remains 0.80.14; no UI or long
  application test is warranted for this data-only checkpoint.

- Continued the data-only `KM-04` / `BUG-007` vocabulary audit with the
  thirty-fourth 100-Tag cohort. All selected records now have concise image-
  identification and generation-oriented notes plus reviewed Categories. The
  cohort separates visible objects, actions, anatomy, media treatments, roles,
  and named artifacts from inferred intent, narrative state, source context,
  and ambiguous compatibility labels such as `pilot suit`, `psychic`, `wood`,
  and `flippers`.
- Forty-five reviewed Broader relationships and three necessary visible-fact
  links improve safe search paths. Material remains composition-bound for `fur
  cuffs`, so detached fur is not suggested. One hundred holds prevent props,
  participants, settings, brands, likely uses, emotions, and narrative causes
  from becoming automatic image or training facts. Twelve identity reviews
  preserve representation, anatomy/equipment, count, instrument, role/effect,
  hardware, intent, garment, species, and disappearance boundaries; no merge
  candidate is added.
- All 3,401 cumulative exact research pages and 2,100 ranked Tags pass pinned-
  source validation. The effective vocabulary remains 12,047 Tags, with 209
  effectively Uncategorized and 8,182 blank or boilerplate records. The
  deterministic graph is current at 22,531 relationships: 20,376 Other Names,
  1,538 Broader Tags, 253 Also Means groups, 80 Allowed Details policies, 275
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for 128 exact unresolved Uncategorized candidates, categorized-family review,
  complete note coverage, merge/existence decisions, and final whole-vocabulary
  sanity checks. Application version remains 0.80.14; no UI or long application
  test is warranted for this data-only checkpoint.

- Continued the data-only `KM-04` / `BUG-007` vocabulary audit with the
  thirty-third 100-Tag cohort. All selected records now have concise image-
  identification and generation-oriented notes plus reviewed Categories. The
  cohort distinguishes visible object, action, anatomy, symbol, and garment
  facts from cultural interpretation, narrative state, intent, source-only
  identity, and exact complete-group membership.
- Forty-three reviewed Broader relationships and three necessary visible-fact
  links improve safe search paths. The exact `red carpet` composition adds a
  narrow carpet color policy while detached red remains suppressed. `Red star`
  retains a safe symbol base without claiming a reusable composition whose
  canonical base name would not reproduce the exact compound. Ninety-one holds
  prevent common props, settings, emotions, brands, optional components, and
  narrative cues from becoming automatic image or training facts. Ten new
  identity reviews preserve useful species, weapon, action, representation,
  narrative, and franchise-artifact boundaries; no merge candidate is added.
- All 3,301 cumulative exact research pages and 2,000 ranked Tags pass pinned-
  source validation. The effective vocabulary remains 12,047 Tags, with 309
  effectively Uncategorized and 8,282 blank or boilerplate records. The
  deterministic graph is current at 22,483 relationships: 20,376 Other Names,
  1,493 Broader Tags, 250 Also Means groups, 80 Allowed Details policies, 275
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for 228 exact unresolved Uncategorized candidates, categorized-family review,
  complete note coverage, merge/existence decisions, and final whole-vocabulary
  sanity checks. Application version remains 0.80.14; no UI or long application
  test is warranted for this data-only checkpoint.

- Continued the data-only `KM-04` / `BUG-007` vocabulary audit with the
  thirty-second 100-Tag cohort. All selected records now have concise image-
  identification and generation-oriented notes plus reviewed Categories. The
  cohort separates visible actions from narrative outcomes, participant roles,
  franchise context, suggestive simulations, and the ambiguous legacy
  `legband` router, which now directs new annotation to precise garment terms.
- Forty-three reviewed Broader relationships and two necessary visible-fact
  links improve safe search paths. The exact `red bandeau` composition extends
  the existing bandeau color policy while detached red remains suppressed.
  `Frilled umbrella` keeps its safe umbrella base but is not decomposed through
  an invented detached `frilled` tag. Eighty-nine holds prevent common props,
  emotions, participants, brands, settings, and narrative cues from becoming
  automatic image or training facts. Twelve identity reviews preserve useful
  product, object/representation, weapon, makeup, gesture, and role boundaries;
  no merge candidate is added.
- All 3,201 cumulative exact research pages and 1,900 ranked Tags pass pinned-
  source validation. The effective vocabulary remains 12,047 Tags, with 409
  effectively Uncategorized and 8,382 blank or boilerplate records. The
  deterministic graph is current at 22,435 relationships: 20,376 Other Names,
  1,450 Broader Tags, 247 Also Means groups, 79 Allowed Details policies, 274
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for 328 exact unresolved Uncategorized candidates, categorized-family review,
  complete note coverage, merge/existence decisions, and final whole-vocabulary
  sanity checks. Application version remains 0.80.14; no UI or long application
  test is warranted for this data-only checkpoint.

- Continued the data-only `KM-04` / `BUG-007` vocabulary audit with the
  thirty-first 100-Tag cohort plus the exact `backpack` base needed by `unworn
  backpack`. All 101 records now have concise image-identification and
  generation-oriented notes and reviewed Categories. The cohort distinguishes
  depicted nib pens from nib-pen artwork, animal seals from unrelated
  homographs, partial power suits from full power armor, rounded cobblestones
  from rectangular setts, and observable harmful acts from unsupported intent.
- Thirty-five reviewed Broader relationships and three necessary visible-fact
  links improve safe search paths. Three exact garment-color compositions add
  narrow track-suit, jumpsuit, and male-swimwear policies while detached colors
  remain suppressed. Eighty-nine holds keep common context, roles, brands,
  inferred intent, ambiguous routers, and optional components from becoming
  automatic image or training facts. Nine identity reviews preserve useful
  object/medium, chess-piece, instrument, sexual-role, weapon, stain, and armor
  distinctions; no merge candidate is added.
- All 3,101 cumulative exact research pages and 1,800 ranked Tags pass pinned-
  source validation. The effective vocabulary remains 12,047 Tags after
  cross-layer identity deduplication, with 509 effectively Uncategorized and
  8,482 blank or boilerplate records. The
  deterministic graph is current at 22,389 relationships: 20,376 Other Names,
  1,407 Broader Tags, 245 Also Means groups, 79 Allowed Details policies, 273
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for 428 exact unresolved Uncategorized candidates, categorized-family review,
  complete note coverage, merge/existence decisions, and final whole-vocabulary
  sanity checks. Application version remains 0.80.14; no UI or long application
  test is warranted for this data-only checkpoint.

- Continued the data-only `KM-04` / `BUG-007` vocabulary audit with the
  thirtieth 100-Tag cohort plus the exact `sarong` family base. All 101 records
  now have concise image-identification and generation-oriented notes and
  reviewed Categories. The cohort separates `pixelated` mixed rendering from
  whole-image pixel art and mosaic censoring, a sexual `invisible man`
  convention from ordinary invisibility, non-military rockets from missiles,
  subjective symbolism from concrete image facts, and hidden implied acts from
  visible sexual actions.
- Forty-one reviewed Broader relationships and one necessary bicycle fact
  improve safe search paths. Five exact color compositions extend umbrella
  colors and add narrow sports-bra and sarong policies while detached colors
  remain suppressed. Eighty-five holds prevent tools, brands, faction cues,
  settings, inferred meanings, vague parents, and common action contexts from
  becoming automatic image or training facts. Nine identity reviews preserve
  useful astronomical, weapon, rendering, footwear, animal, and pose
  distinctions; no merge candidate is added.
- All 3,000 cumulative exact research pages and 1,700 ranked Tags pass pinned-
  source validation. The effective vocabulary remains 12,047 Tags after
  cross-layer identity deduplication, with 609 effectively Uncategorized and
  8,583 blank or boilerplate records. The
  deterministic graph is current at 22,345 relationships: 20,376 Other Names,
  1,372 Broader Tags, 242 Also Means groups, 76 Allowed Details policies, 270
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for 528 exact unresolved Uncategorized candidates, categorized-family review,
  complete note coverage, merge/existence decisions, and final whole-vocabulary
  sanity checks. Application version remains 0.80.14; no UI or long application
  test is warranted for this data-only checkpoint.

- Continued the data-only `KM-04` / `BUG-007` vocabulary audit with the
  twenty-ninth 100-Tag cohort. All selected Tags now have concise
  image-identification and generation-oriented Meaning & Usage notes plus
  reviewed Categories. Ambiguous legacy routers such as `messy` and `leg hold`,
  the subjective `truth` theme, and culturally sensitive `native american`
  vocabulary are explicitly review-only rather than automatic suggestions or
  training facts; `objectification` is correctly scoped to portraying a
  character as an inanimate object.
- Thirty-five reviewed Broader relationships improve safe search and related
  navigation. Five exact color compositions cover `black scales`, `blue
  bandana`, `white bandeau`, `blue shawl`, and `black babydoll`; their expanded
  or new Allowed Details policies keep color object-scoped instead of emitting
  a detached whole-image color. Eighty-six new holds suppress common context,
  equipment, stereotypes, subjective interpretations, and vaguer output when a
  precise Tag is already available. Ten identity reviews preserve useful
  species, media, garment, and composition distinctions; no merge candidate is
  added.
- All 2,899 cumulative exact research pages and 1,600 ranked Tags pass pinned-
  source validation. The 12,047-Tag vocabulary now has 709 effectively
  Uncategorized and 8,684 blank or boilerplate records. The deterministic graph
  is current at 22,294 relationships: 20,374 Other Names, 1,331 Broader Tags,
  241 Also Means groups, 74 Allowed Details policies, 265 Modifier Values, and
  nine Contrary Values. `KM-04` and `BUG-007` remain open for 628 exact
  unresolved Uncategorized candidates, categorized-family review, complete
  note coverage, merge/existence decisions, and final whole-vocabulary sanity
  checks. Application version remains 0.80.14; no UI or long application test
  is warranted for this data-only checkpoint.

- Continued the enlarged data-only `KM-04` / `BUG-007` vocabulary audit with
  the twenty-eighth 100-Tag cohort. All selected Tags now have concise
  image-identification and generation-oriented Meaning & Usage notes plus
  reviewed Categories. The review explicitly preserves represented-media
  boundaries: in-world pornography is not the whole image's rating, an in-world
  video game is not a character's source franchise, and fake covers and
  through-medium effects remain composition facts.
- Fifty-six reviewed Broader or necessary-fact relationships improve search and
  related suggestions. The exact `black bandeau` Modifier Value gains a narrow
  one-value Allowed Details policy while detached `black` remains suppressed.
  Ninety-three new holds prevent objects from proving their common setting,
  equipment from proving use, identity from manufacturing appearance traits,
  and represented media from leaking into whole-image training facts. Fifteen
  identity reviews add one merge candidate: `torpedo tubes` / `torpedo launcher`
  joins `machinery` / `machine` in the recoverable comparison queue.
- All 2,799 cumulative exact research pages and 1,500 ranked Tags pass pinned-
  source validation. The 12,047-Tag vocabulary now has 809 effectively
  Uncategorized and 8,784 blank or boilerplate records. The deterministic graph
  is current at 22,251 relationships: 20,374 Other Names, 1,296 Broader Tags,
  241 Also Means groups, 71 Allowed Details policies, 260 Modifier Values, and
  nine Contrary Values. `KM-04` and `BUG-007` remain open for 728 exact
  unresolved Uncategorized candidates, categorized-family review, complete note
  coverage, merge/existence decisions, and final whole-vocabulary sanity checks.
  Application version remains 0.80.14; no UI or long application test is
  warranted for this data-only checkpoint.

- Expanded the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  from 50 to 100 ranked Tags per cohort where the semantic boundary remains
  data-only and deterministic. The twenty-seventh cohort gives all 100 selected
  Tags concise Meaning & Usage notes and reviewed Categories, covering objects,
  food, actions, composition, roles, species, effects, weapons, holidays,
  clothing, anatomy, text, poses, and sexual concepts without adding speculative
  companion vocabulary.
- Thirty-nine reviewed Broader or necessary-fact relationships preserve safe
  search paths, while exact `black umbrella` and `brown border` modifier
  compositions retain their colors as object-scoped facts. Ninety-three new
  holds prevent contextual associations, role or setting stereotypes,
  subjective symbolism, and vague detached properties from becoming automatic
  image suggestions or training tokens. Seventeen identity reviews keep useful
  subtypes and representation layers separate; no new merge candidate is added.
- All 2,699 cumulative exact research pages and 1,400 ranked Tags pass pinned-
  source validation. The effective vocabulary remains 12,047 Tags, with 909
  effectively Uncategorized and 8,884 still blank or boilerplate. The
  deterministic graph is current at 22,193 relationships: 20,374 Other Names,
  1,250 Broader Tags, 231 Also Means groups, 70 Allowed Details policies, 259
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 828 exact unresolved Uncategorized candidates, then the
  explicitly required categorized-family audit, complete note coverage,
  existence and merge review, and final whole-vocabulary sanity reconciliation.
  This data-only checkpoint retains application version 0.80.14 and requires no
  UI or long application test gate.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the twenty-sixth 50-Tag ranked cohort and 48 directly encountered family
  companions. Ninety-eight additional Tags now have concise Meaning & Usage
  notes and 86 receive reviewed Category assignments or corrections. Twenty-
  five collision-free exact-source additions complete succulent, santoku,
  cymbal, analog-audio, weapon-strap, novel-art, crossbow-bolt, laser,
  specialized wiping, camping, notation, flower, tray, sling, pressure-wave,
  sound-wave, and expressive-steam identities.
- Forty-seven reviewed Broader or necessary-fact relationships and the exact
  `yellow border` color composition improve safe search, suggestions, and
  reversible prompt construction without detaching scoped modifier colors.
  Ninety-seven new holds and 26 identity reviews preserve brand/product,
  object/action, publication-position, homograph, effect-source, garment,
  representation-layer, and relationship boundaries. Ambiguous `visible air`
  and `kigurumi` remain non-generative compatibility routers; subjective
  `you're doing it wrong` remains reviewed search/curation vocabulary rather
  than an automatic identification or training fact. No new merge candidate is
  added; `machinery` / `machine` remains the sole pending comparison.
- All 2,599 cumulative exact research pages and 1,300 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 12,047 Tags, with
  1,009 effectively Uncategorized and 8,984 still blank or boilerplate. The
  deterministic graph is current at 22,152 relationships: 20,374 Other Names,
  1,216 Broader Tags, 226 Also Means groups, 70 Allowed Details policies, 257
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 928 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the twenty-fifth 50-Tag ranked cohort and 25 directly encountered family
  companions. Seventy-five additional Tags now have concise Meaning & Usage
  notes and 66 receive reviewed Category assignments or corrections. Twelve
  collision-free exact-source additions complete bagua, animal-spine,
  headbutting, testicle-squeezing, ginkgo-tree, skateboarding, computer-mouse,
  mascot-costume/head, chibikemo, yuru-chara, and familiar identities.
- Twenty-nine reviewed Broader Tags and 12 necessary-fact Also Means groups add
  safe search paths while preserving object/action, anatomy homograph,
  material, architecture, representation-layer, injury/action, and garment-
  state boundaries. The exact `red border` modifier mapping completes its
  already-reviewed border-color policy while `BUG-115` keeps detached `red`
  out of related-Tag suggestions. Sixty-six new holds and 24 identity reviews
  add no merge candidate. Ambiguous `mascot`, `berry`, and `ornament` routers
  remain non-generative compatibility vocabulary; `machinery` / `machine`
  remains the sole pending recoverable merge comparison.
- All 2,501 cumulative exact research pages and 1,250 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 12,022 Tags, with
  1,064 effectively Uncategorized and 9,057 still blank or boilerplate. The
  deterministic graph is current at 22,088 relationships: 20,358 Other Names,
  1,177 Broader Tags, 218 Also Means groups, 70 Allowed Details policies, 256
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 985 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the twenty-fourth 50-Tag ranked cohort and 21 directly encountered
  family companions. Seventy-one additional Tags now have concise Meaning &
  Usage notes and 59 receive reviewed Category assignments or corrections.
  Four collision-free exact-source additions complete distinct IV-stand,
  ear-cleaning, cotton-swab, and fainted-state identities; the source-declared
  ambiguous zero-post `stepping` label remains excluded instead of becoming an
  active suggestion or training term.
- Twenty-two reviewed Broader Tags and two necessary-fact Also Means groups add
  safe search paths while preserving franchise/folklore species, object/action,
  profession/source, unconscious/fainted/sleeping, living-animal/toy, and
  imminent/active-event boundaries. One new Allowed Details policy and two
  exact Modifier Values cover blue tabards and blue pajamas while `BUG-115`
  keeps detached `blue` out of related-Tag suggestions. Sixty-one new holds and
  24 identity reviews add no merge candidate; `machinery` / `machine` remains
  the sole pending recoverable comparison.
- All 2,426 cumulative exact research pages and 1,200 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 12,010 Tags, with
  1,114 effectively Uncategorized and 9,120 still blank or boilerplate. The
  deterministic graph is current at 22,022 relationships: 20,334 Other Names,
  1,148 Broader Tags, 206 Also Means groups, 70 Allowed Details policies, 255
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,038 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the twenty-third 50-Tag ranked cohort and ten directly encountered
  family companions. Sixty additional Tags now have concise Meaning & Usage
  notes and 55 receive reviewed Category assignments or corrections. Two
  collision-free exact-source additions complete the distinct `blunt
  sidelocks` and general `wiping` action identities; ambiguous generic `light`
  and zero-observation `slit` labels remain excluded rather than being promoted
  as useful semantic anchors.
- Twenty-seven reviewed Broader Tags and two necessary-fact Also Means groups
  add safe search paths without flattening visible ink into its artwork medium,
  implied relationships into visible interaction, screens into monitor devices,
  sealed condom packaging into exposed condoms, or franchise symbols into
  ordinary Tag endpoints that the graph cannot represent. Three new Allowed
  Details policies and five exact Modifier Values cover purple neckerchiefs and
  ascots, white umbrellas, green tunics, and red crosses while keeping detached
  colors out of related-Tag suggestions under `BUG-115`. Fifty-five new holds
  and 22 identity reviews add no merge candidate; `machinery` / `machine`
  remains the sole pending recoverable comparison.
- All 2,355 cumulative exact research pages and 1,150 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 12,006 Tags, with
  1,165 effectively Uncategorized and 9,187 still blank or boilerplate. The
  deterministic graph is current at 21,995 relationships: 20,334 Other Names,
  1,126 Broader Tags, 204 Also Means groups, 69 Allowed Details policies, 253
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,089 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the twenty-second 50-Tag ranked cohort and 32 directly encountered
  family companions. Eighty-two additional Tags now have concise Meaning &
  Usage notes and 69 receive reviewed Category assignments or corrections.
  Thirteen collision-free exact-source additions complete prehistoric-animal,
  transparent-clothing, notable-real-person, viewer-insert, Final Fantasy XI
  race, trick-or-treating, power-symbol pupil, human-dog restraint, tabletop-
  game, party, slipping, and spanking-state families. The source-declared
  ambiguous zero-post `arachnid` label and obsolete zero-post `vehicle` label
  are deliberately not added.
- Thirty-two reviewed Broader Tags and 12 necessary-fact Also Means groups
  add safe search paths without flattening objects into media, artificial
  attributes into natural anatomy, equipment into actions, temporal states
  into one event, or public festivals into private parties. Two Allowed
  Details policies and five exact Modifier Values cover blue, green, and purple
  fire plus black and white garter belts while keeping each detached color out
  of related-Tag suggestions under `BUG-115`. Eighty-two new holds and 29
  identity reviews preserve representation, source, homonym, role, cause,
  garment, and before/during/after boundaries. They add no merge candidate;
  `machinery` / `machine` remains the sole pending recoverable comparison.
- All 2,295 cumulative exact research pages and 1,100 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 12,004 Tags, with
  1,217 effectively Uncategorized and 9,245 still blank or boilerplate. The
  deterministic graph is current at 21,958 relationships: 20,334 Other Names,
  1,099 Broader Tags, 202 Also Means groups, 66 Allowed Details policies, 248
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,141 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the twenty-first 50-Tag ranked cohort and 26 directly encountered family
  companions. Seventy-six additional Tags now have concise Meaning & Usage
  notes and 69 receive reviewed Category assignments or corrections. Thirteen
  collision-free exact-source additions complete fine-art, cameo-jewelry,
  radio, hair-brushing, window-covering, sake-container, Japanese-mask,
  spacecraft, countdown, hypothetical-offspring, gambling, and watering
  distinctions.
- Added 33 reviewed Broader Tags and seven necessary-fact Also Means groups for
  container, parody, animal, weapon, radio, machine, clothing, food, hair,
  mask, instrument, interface, spacecraft, scene, zodiac, ladder, offspring,
  armor, symbol, fence, and tool families. Exact `blue tunic` retains its
  searchable `tunic` base while `BUG-115` suppresses detached `blue`.
  Seventy-seven new holds preserve source/cameo, object/action, garment/role,
  interface/physical-object, container/material, and homonym boundaries,
  including the important separation of decorative `frilled cuffs` from
  restraint `cuffs`. Twenty-nine identity reviews add no merge candidate;
  `machinery` / `machine` remains the sole pending recoverable comparison.
- All 2,213 cumulative exact research pages and 1,050 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,991 Tags, with
  1,270 effectively Uncategorized and 9,314 still blank or boilerplate. The
  deterministic graph is current at 21,907 relationships: 20,334 Other Names,
  1,067 Broader Tags, 190 Also Means groups, 64 Allowed Details policies, 243
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,194 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the twentieth 50-Tag ranked cohort and 18 directly encountered family
  companions. Sixty-eight additional Tags now have concise Meaning & Usage
  notes and 66 receive reviewed Category assignments or corrections. Thirteen
  collision-free exact-source additions complete eye-fire, provocation,
  cooking-action, keyboard, battery, restraint-device, coral-reef,
  personification-layout, and head-crop distinctions.
- Added 20 reviewed Broader Tags and 14 necessary-fact Also Means groups across
  facial-hair, instrument, animal, historical, food, anatomy, pose, weather,
  tool, action, weapon, symbol, vessel, case, and armor families. Exact `white
  snake` retains its searchable `snake` base while `BUG-115` suppresses the
  detached `white` suggestion. Forty-seven new holds preserve object/action,
  container/content, complete/partial restraint, representation-layer,
  symbol/context, and device/interface boundaries. Thirty-eight identity
  reviews add no merge candidate; `machinery` / `machine` remains the sole
  pending recoverable comparison.
- All 2,137 cumulative exact research pages and 1,000 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,978 Tags, with
  1,325 effectively Uncategorized and 9,377 still blank or boilerplate. The
  deterministic graph is current at 21,865 relationships: 20,334 Other Names,
  1,034 Broader Tags, 183 Also Means groups, 63 Allowed Details policies, 242
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,249 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the nineteenth 50-Tag ranked cohort and 28 directly encountered family
  companions. Seventy-eight additional Tags now have concise Meaning & Usage
  notes and 70 receive reviewed Category assignments or corrections. Eight
  collision-free exact-source additions complete useful hair-interaction,
  futanari-pairing, object-head, and playground-equipment distinctions:
  `playing with hair`, `playing with another's hair`, `twirling hair`,
  `tucking hair`, `male on futa`, `flower head`, `human head`, and `swing set`.
- Added 38 reviewed Broader Tags and six necessary-fact Also Means groups for
  phone, hair action, vessels, watermark, machine, composition, animal, sword,
  jewelry, clothing, tools, participant, comic, furniture, footwear,
  fertilization, ritual-object, and object-head families. Exact `pink border`,
  `blue border`, `white romper`, and `white garter straps` compositions retain
  their searchable bases while `BUG-115` suppresses detached color suggestions.
  Forty-five new holds preserve device, action/emotion, vessel/content,
  equipment/role, object/action, participant/dominance, sex/consent,
  representation-layer, and artificial/natural-anatomy boundaries. Thirty-nine
  identity reviews add no merge candidate; `machinery` / `machine` remains the
  sole pending recoverable comparison.
- All 2,069 cumulative exact research pages and 950 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,966 Tags, with
  1,379 effectively Uncategorized and 9,433 still blank or boilerplate. The
  deterministic graph is current at 21,829 relationships: 20,334 Other Names,
  1,014 Broader Tags, 169 Also Means groups, 62 Allowed Details policies, 241
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,303 exact unresolved candidates, complete note coverage,
  explicit merge and vocabulary-existence review, and the required post-
  coverage whole-vocabulary sanity reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the eighteenth 50-Tag ranked cohort and 11 directly encountered family
  companions. Sixty-one additional Tags now have concise Meaning & Usage notes
  and 55 receive reviewed Category assignments or corrections. Two
  collision-free exact-source additions preserve the broad `crustacean` animal
  identity and the `burnt` aftermath state rather than conflating shrimp with
  fish or charred remains with active burning.
- Added 25 reviewed Broader Tags and seven necessary-fact Also Means groups.
  Exact `purple umbrella` and `pink pajamas` compositions remain reversible
  while `BUG-115` suppresses their detached colors; diagonal stripe direction
  stays in the exact bowtie tag because the generic striped modifier would lose
  information. Thirty-nine new holds preserve distinctions such as
  equipment/action, clothing/role, active burning/burnt aftermath,
  reflection/error, submerged character/underwater scene, and physical
  symbol/context. Twenty-one identity reviews add no merge candidate;
  `machinery` / `machine` remains the sole pending recoverable comparison.
- All 1,991 cumulative exact research pages and 900 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,958 Tags, with
  1,440 effectively Uncategorized and 9,503 still blank or boilerplate. The
  deterministic graph is current at 21,780 relationships: 20,334 Other Names,
  976 Broader Tags, 163 Also Means groups, 61 Allowed Details policies, 237
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,364 exact unresolved candidates, complete note coverage,
  merge review, and final whole-graph reconciliation. That final pass now
  explicitly classifies questionable Tags as retained, split, merged or
  aliased, compatibility-only, or recoverably retired so ambiguous,
  meaningless, or accidental records do not influence identification,
  suggestions, training data, or generation prompts while historical meaning
  remains resolvable. This first coverage pass will be followed by a separate
  whole-vocabulary sanity reassessment for missed records, inconsistent
  families, unsafe relationships, and decisions that should change in fuller
  context. This data-only checkpoint retains application version 0.80.14 and
  does not require UI-media regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the seventeenth 50-Tag ranked cohort and nine directly encountered family
  companions. Fifty-nine additional Tags now have concise Meaning & Usage notes
  and 55 receive reviewed Category assignments or corrections. Two
  collision-free exact-source additions preserve `aircraft carrier` and `figure
  (medium)` so flight-deck context and physical-object versus photographic-
  medium meaning remain explicit.
- Added 20 reviewed Broader Tags and four necessary-fact Also Means groups.
  The exact `grey border` composition reuses the existing border-color policy
  while `BUG-115` prevents detached `grey` suggestions. Thirty new holds
  preserve distinctions such as smell/smelling, princess/attire,
  chainsaw/weapon, residual spill/active spilling, attack/incoming attack,
  stethoscope/occupation, and cellphone photo/photo-taking. Fifteen identity
  reviews add no merge candidate; `machinery` / `machine` remains the sole
  pending recoverable comparison.
- All 1,930 cumulative exact research pages and 850 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,956 Tags, with
  1,492 effectively Uncategorized and 9,562 still blank or boilerplate. The
  deterministic graph is current at 21,745 relationships: 20,334 Other Names,
  951 Broader Tags, 156 Also Means groups, 60 Allowed Details policies, 235
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,416 exact unresolved candidates, complete note coverage,
  merge review, and final whole-graph reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the sixteenth 50-Tag ranked cohort and 11 directly encountered family
  companions. Sixty-one additional Tags now have concise Meaning & Usage notes
  and 59 receive reviewed Category assignments or corrections. Five
  collision-free exact-source additions preserve `water lily flower`, `lotus
  leaf`, `stained glass (medium)`, `medicine`, and `lunar eclipse` rather than
  flattening distinct plant parts, representation layers, object classes, or
  astronomical events into nearby vocabulary.
- Added 22 reviewed Broader Tags and three necessary-fact Also Means groups.
  Four exact color compositions model `red moon`, `black garter straps`, `red
  umbrella`, and `red bandana` as reversible base-plus-color vocabulary while
  `BUG-115` continues suppressing detached color suggestions. Twenty-seven new
  holds prevent contextual neighbors such as red moon/lunar eclipse,
  tsundere/expression, contrail/airplane, humiliation/embarrassed, and
  praying/hand pose from becoming universal image facts. Eighteen identity
  reviews add no merge candidate; `machinery` / `machine` remains the sole
  pending recoverable comparison.
- All 1,871 cumulative exact research pages and 800 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,954 Tags, with
  1,544 effectively Uncategorized and 9,619 still blank or boilerplate. The
  deterministic graph is current at 21,720 relationships: 20,334 Other Names,
  931 Broader Tags, 152 Also Means groups, 60 Allowed Details policies, 234
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,469 exact unresolved candidates, complete note coverage,
  merge review, and final whole-graph reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media
  regeneration.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags and 25 directly encountered semantic-family companions. Seventy-six
  additional Tags now have concise Meaning & Usage notes and 66 receive
  reviewed Category assignments or corrections. The collision-free
  `shikishi (object)` addition distinguishes a depicted autograph or art board
  from shikishi as the physical medium of the image, while deprecated `foot up`
  and ambiguous `cartridge` remain documented compatibility routers rather than
  confident automatic vocabulary.
- Added 24 reviewed Broader Tags and five necessary-fact Also Means groups for
  halos, fishing tools, ammunition, clothed animals, armor, species, claws,
  gags, weapons, hair, symbols, sky patterns, city context, injuries,
  instruments, food, dialogue insets, sheaths, costume variants, tools, and
  material composition. One narrowly scoped latex-material policy and exact
  `latex bodysuit` composition recover `bodysuit` without suggesting detached
  `latex`. Thirty-eight new holds prevent contextual neighbors such as fishing
  rod/fishing, clothed animal/furry, danmaku/bullet, Au Ra/dragon traits,
  skates/skating, Soul Gem/magical girl, showering/shower location, and
  tokusatsu/superhero from becoming universal image facts. Twenty-six identity
  reviews add no merge candidate; `machinery` / `machine` remains the sole
  pending recoverable comparison.
- All 1,810 cumulative exact research pages and 750 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,949 Tags, with
  1,596 effectively Uncategorized and 9,675 still blank or boilerplate. The
  deterministic graph is current at 21,687 relationships: 20,334 Other Names,
  909 Broader Tags, 149 Also Means groups, 56 Allowed Details policies, 230
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,521 exact unresolved candidates, complete note coverage,
  merge review, and final whole-graph reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media regeneration.
  All 25 focused semantic/relationship tests and 21 public-source, encoding,
  and version-consistency checks pass.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags and 30 directly encountered semantic-family companions. Eighty
  additional Tags now have concise Meaning & Usage notes and 67 receive
  reviewed Category assignments or corrections. Four collision-free exact-page
  additions—`very hairy`, `shaved body`, `haze`, and `paint on body`—preserve
  distinct body-hair and atmospheric or paint-state meanings instead of
  flattening them into nearby generic Tags.
- Added 24 reviewed Broader Tags and seven necessary-fact Also Means groups for
  bob cuts, body hair, bleeding, locks, person-contact poses, citrus fruit,
  antlers, dialogue symbols, geta, weapons, planets, instruments, paint, food,
  and shawls. One narrowly scoped gold-material policy and exact `gold chain`
  composition remain composition-only, so related-Tag expansion can recover
  `chain` without suggesting detached `gold`. Forty-three new holds prevent
  contextual neighbors such as toilet/bathroom, dancer/dancing,
  spacesuit/astronaut, rubber duck/duck, and crotch/crotch focus from becoming
  automatic image facts. Thirty identity reviews preserve distinct promptable
  meanings and add no merge candidate; `machinery` / `machine` remains the sole
  pending candidate for deliberate recoverable review.
- All 1,734 cumulative exact research pages and 700 ranked Tags pass pinned
  source validation. The effective vocabulary now contains 11,948 Tags, with
  1,655 effectively Uncategorized and 9,750 still blank or boilerplate. The
  deterministic graph is current at 21,656 relationships: 20,334 Other Names,
  885 Broader Tags, 144 Also Means groups, 55 Allowed Details policies, 229
  Modifier Values, and nine Contrary Values. `KM-04` and `BUG-007` remain open
  for the remaining 1,581 exact unresolved candidates, complete note coverage,
  merge review, and final whole-graph reconciliation. This data-only checkpoint
  retains application version 0.80.14 and does not require UI-media regeneration.
  All 25 focused semantic/relationship tests and 21 public-source, encoding,
  and version-consistency tests pass.

- Fixed `BUG-116` in the `DOC-01` public-media tooling. The builder can now
  regenerate an explicitly selected asset from an exact passing targeted visual
  report instead of requiring the complete Qt matrix. Targeted reports must be
  synthetic, privacy-safe, issue-free, complete for the requested views, free
  of unrelated captures, and bound to the exact source PNG paths. Partial builds
  preserve unchanged assets and their earlier visual-report provenance, while
  every regenerated PNG is still decoded, re-encoded, metadata-stripped, hashed,
  and recorded in a schema-v2 manifest. A new `qt_visual_test.py --public-about`
  scope captures only the dark About dialog; its bounded run produced one clean
  view with zero layout findings, and the targeted builder produced a sanitized
  metadata-free result without visiting unrelated application pages.

- Continued the evidence-backed `KM-04` / `BUG-007` shipped-vocabulary audit
  with the next 50 highest-observation effectively Uncategorized exact-source
  Tags and 106 directly encountered semantic-family companions. One hundred
  fifty-six additional Tags now have concise Meaning & Usage notes and 130
  receive reviewed Category assignments or corrections. Fifty-three exact live
  source pages add collision-free missing Tags including watercraft,
  laboratory glassware, death-state distinctions, snow art, symbols, legwear,
  headwear, rope colors, and other reusable image concepts without lexical
  template expansion. Cumulative reviewed coverage reaches 1,654 Tags; the live
  vocabulary grows to 11,944, effective Uncategorized falls to 1,715, and 9,826
  effective notes remain blank or boilerplate.
- Added 73 reviewed Broader Tags and six grouped Also Means records where the
  detailed Tag necessarily supports a reusable generic or accompanying fact.
  Four narrowly value-scoped Allowed Details policies and 28 exact modifier
  compositions cover reviewed spider-lily, leggings, headdress, and rope color
  families. Modifier values remain composition-only under `BUG-115`, so a
  compound such as `black leggings` suggests `leggings` without manufacturing
  detached `black` training data. Twenty-five new holds preserve context and
  image-valid boundaries including road signs versus roads, damaged versus
  broken ownership, maid headwear versus the maid role, shooting stars versus
  meteors and comets, imminent assault versus a completed act, and puddles
  versus any particular liquid or weather cause. Forty-nine pairwise identity
  reviews find no new merge candidate; the existing recoverable `machinery` /
  `machine` candidate remains pending fuller vocabulary context.
- All 1,654 cumulative exact research pages and 650 ranked Tags pass pinned
  source validation. Deterministic defaults are current at 21,623 compiled
  relationships: 20,334 Other Names, 861 Broader Tags, 137 Also Means groups,
  54 Allowed Details policies, 228 Modifier Values, and nine Contrary Values.
  `KM-04` and `BUG-007` remain open for the remaining 1,641 exact unresolved
  candidates, 1,715 effectively Uncategorized Tags, complete note coverage,
  merge review, and final whole-graph reconciliation. This partial data-only
  audit retains application version 0.80.14 and does not regenerate unchanged
  public UI media.


<!-- collectigen-history:end changelog_release:v0.81.0 -->

