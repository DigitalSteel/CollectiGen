# Knowledge architecture investigation

This document records the completed architecture investigation and its implementation contract. It prevents per-image truth, reusable application knowledge, training captions, and generator evidence from becoming competing sources of authority.

## Audit outcome

`KNOW-01`, `IMGK-01`, `IMGK-02`, and `CONF-01` were implemented as one schema-and-safety batch. The audit found five material risks in schema v2: export exclusions were treated as if the facts were absent, unknown JSON fields were discarded on save, sidecar and TXT writes were not atomic, embedded writes had neither preview nor read-back verification, and the readiness score was a flat severity subtraction unrelated to cross-source agreement. Schema v3 and the reconciliation/completeness services address those risks without moving generator-specific parsing out of `generation_metadata.py`.

## Image Knowledge

Image Knowledge is the complete, organized record of what one image knows about itself. The `.tags.json` sidecar is the authoritative editable representation. It must be forward-compatible and retain information that cannot be represented in a TXT caption or embedded metadata field.

The investigation must inventory and test:

- confirmed-present SDXL tags;
- confirmed-absent SDXL tags, which are not the same as tags merely excluded from a training export;
- plain-language descriptions stored as distinct sentences or description units;
- characters, series/IP, outfits, roles, style relationships, rating, scene, action, and other structured groups;
- standard image metadata such as dimensions, format, color information, and stable file identity where available;
- evidence proposed by AI, metadata, captions, community sources, and rules, including acceptance/rejection decisions and provenance;
- the exact untouched raw generation payload plus separately parsed generator-neutral settings and unknown generator-specific extras;
- fingerprints, timestamps, and format versions needed to detect whether JSON, TXT, or embedded metadata changed since the last verified synchronization.

External TXT or metadata edits remain valid import evidence. They must be compared with the authoritative record and presented for review; they must not silently overwrite reviewed JSON assertions.

### Maximal Image Knowledge and lossy training projections

The [typed Tag relationship contract](TAG_RELATIONSHIP_SYSTEM.md) defines the
canonical relationship registry consumed by this architecture. Categories
organize reusable knowledge; they do not prove identity, implication,
compatibility, ownership, context, or presence on an image. Alias identity,
specificity, entailment, advisory association, modifier composition, scoped
constraints, and per-image context remain explicitly typed. Relationship
traversal may cross an owner or scene-context boundary only when the reviewed
relationship declares that behavior.

`IMGK-05` makes explicit that Image Knowledge is maximally descriptive, while a
training caption is purposefully selective. Every separately meaningful,
valid, confirmed association remains available on the image even when another
tag subsumes or combines it for one training strategy. Exact duplicate values
and declared aliases that resolve to one stable identity are one fact; broad,
specific, component, and combined tags with different stable identities are
not. A valid image may therefore retain `panties`, `striped panties`, `blue
panties`, and `blue striped panties` together. Removing one merely to shorten a
caption would confuse knowledge authority with projection policy.

Reviewed System Knowledge relationships may help make that record more complete
by producing bounded missing-association suggestions. An implication such as
`large breasts` to `breasts`, or reviewed base-preserving relationships from
`torn dark blue denim jeans`, can propose compatible existing tags such as
`torn clothes`, `torn pants`, `torn jeans`, `pants`, `jeans`, `dark blue pants`,
and `dark blue jeans`. A modifier composition still explains the compound, but
its detached color, material, state, or other value is not itself a suggestion.
Suggestions retain the source and target
stable IDs, exact direct or transitive relationship path, and compatible
subject/object ownership. They deduplicate aliases, cycles, and equivalent
paths; honor confirmed-absent and rejected decisions; stop at configured depth
and count limits; and never invent a vocabulary record from token overlap.
Ordinary suggestions remain reviewable. Only a separately enabled, reviewed
deterministic fact-expansion policy may confirm them automatically, with the
same stale guards, provenance, recovery, and owner-scope checks as any other
confirmed addition.

The first bounded relationship-expansion implementation is review-only and
image-wide. The universal image-data editor traverses exact stable-ID tag
bases, inherited category bases, and implications through at most three steps
and sixty results. It displays the supporting
confirmed tag and exact path, keeps confirmed-absent, rejected, and conflicting
targets visible but disabled, and stages selected eligible tags as one
undoable edit.

Confirmed Character Identity, Character Source, and Character Outfit Tags plus
their reviewed reusable links are the ordinary per-image character facts. The
universal editor derives its grouped Character view from those Tags and does not
create or rewrite a per-image assignment merely because one or several identities
are present. Multiple identities without exact owner context remain **Ownership
not specified**.

Broad, combined, and context-confirmed identities remain valid Image Knowledge
when their meanings are distinct. A more specific Tag, low community frequency,
nonvisual identity evidence, or selective training profile is not by itself a
retirement reason. A retirement correction pins the prior decision and exact
stable IDs (including reviewed layer spellings), retains historical evidence,
and restores only the reviewed shipped vocabulary. Personal removal markers and
archived removals remain under the existing explicit Restore transaction; a
shipped correction never guesses that a local tombstone was unintentional.
Subject Background separates known personal identities such as Asian and
Egyptian from Species, appearance, clothing, culture, and setting. Their default
consumer policies require manual context for identification, retain confirmed
knowledge, and leave training/prompt selection conditional.

Retired confirmed Tags remain image facts until a reviewed image correction.
The universal editor exposes recorded removal reasons and versioned, reviewed
`retirement_guidance` from historical Tag records. Alternative labels are choices,
not equivalences or image facts; a stable target must resolve to a live identity,
and a missing pinned target cannot silently rebind by name. An absent alternative
can use the existing explicit identity-creation transaction. Image replacement
preserves structured placement and owner details, enforces ordinary negative and
conflict decisions, and is staged through Undo/Save/recovery. Removing a Tag that
owns details requires one replacement to preserve those details. Global
restoration remains a separate reviewed backed-up transaction. Unknown guidance
versions yield no automatic interpretation; existing removal notes remain visible.

Incoming retired Tag evidence uses the same replacement guidance. A reviewed
replacement stages the selected live facts and an image-local ignore decision
for the old suggestion, preserving exact raw evidence and the Undo/Save boundary.
Reviewed built-in color coverage now supplies blue sneakers, pink sneakers and
the other accepted exact footwear colors. Choice labels missing from the live
authority still require explicit reusable identity creation; their presence never confirms an image fact.

The user-approved 2026-09-06 editor defaults add two bounded automatic paths.
A confirmed, uniquely linked Character Identity may stage its source Tag only
through one active reviewed canonical Character Source relationship, a unique
reviewed source-to-Tag bridge and a consumer policy permitting fact expansion.
Compatibility-only sources, missing/ambiguous identities, explicit negative
decisions and conflicts remain held. Stored tag identities and merge redirects
take precedence over historical spellings in both the Character view and Save.

For one confirmed linked character, the editor may prepend a deterministic
identity sentence when the existing prose lacks its name/declared aliases. Its
source is included only when separately confirmed and linked by a reviewed
canonical relationship. Description matching also recognizes names without
trailing parenthetical Tag qualifiers; generated names omit those qualifiers
and use spaces for underscores. Qualifiers never establish source authority,
and stored identities, Tags and existing user prose retain their exact values.
When the character name or declared alias is already
present but its confirmed source is missing, insert ` from <source>` after the
first safely matched name, preserving its spelling/capitalization and surrounding
text. An already-mentioned source, explicit `from` wording, possessive name, or
unsafe normalized span prevents insertion. Do not repeat the character in a new
sentence solely to supply its source. An earlier redundant automatic sentence
is replaced only while its exact tracked text is untouched. The policy retains
the original line as `original_sentence` for exact restoration of inline edits;
raw AI/source evidence is untouched, and no model is run to rewrite prose.
Only the exact untouched sentence generated or enriched by this path may be
updated or restored after the confirmed identity changes. Multiple or unresolved identities
and conflicting confirmed facts do not generate an identity sentence. This is
the explicitly approved exception to the earlier review-only prose rule; it
does not authorize general unattended caption rewriting or prove training quality.

Each automatic path has a per-image control. Versioned `source` policy fields
also support the explicit **Clear Character Identity** correction. The shared
core plan resolves Character Identity/Source roles and exact known names without
writing. The editor stages tag removals and per-image rejections, clears only
named subject links, preserves appearance/outfit facts and unknown fields, and
detaches secondary contexts from removed identity owners without losing their
facts. Confirmed descriptions use neutral character wording or safe attached
source-clause removal; other matching sentences are removed whole and reported.
Generic or ambiguous aliases remain for manual review. One combined Undo restores
the correction; later manual prose edits are retained. Both automatic policies
are disabled through their version-aware writers. Raw evidence, reusable records,
and the existing Save/Cancel/recovery boundary remain unchanged.

The versioned `source` policy fields
`character_source_autofill` and `character_description_autofill` retain the
choice, stable source exclusions, or the exact generated sentence. Removing or
undoing a source stages an exclusion; editing or undoing the generated sentence
turns off further identity insertion for that image. Manual re-addition or
explicit re-enabling remains available. Policies, Tags and prose share the
editor's Save, Cancel, stale comparison, read-back and recovery boundaries;
unknown fields remain intact and unsupported policy versions disable automation.

Optional owner authoring stays on that same boundary. **Review Ownership…** is
available only when confirmed stable Character Identity Tags and an exact
confirmed outfit or other Tag make a deliberate owner choice possible. The user
may select one or several confirmed identities. An ordinary fact then keeps its
same confirmation and stable Tag identity while its image-specific placement
moves between image-wide scope and one exact `CharacterAnnotation` group. A
Character Outfit Tag remains an ordinary confirmed Tag; only its typed wearer
relationship is stored per image. Clearing every owner returns an ordinary fact
to image-wide scope. This review creates no reusable identity, outfit, alias, or
relationship, infers no owner, and participates in the universal editor's
staged Save, Undo, Cancel, conflict, stale-write, and recovery boundaries.

The next bounded implementation preserves owner scope for reviewed typed
character relationships already retained as optional `CharacterAnnotation`
context. An exact retained context may suggest its reviewed Character Identity,
Character Source, and explicitly assigned compatible named outfit tags. Identity
and source additions remain in that context's `other` group; outfit additions
remain in its `clothing` group.
The same stable source tag may therefore appear once for each owner, and
conflicts are evaluated against image-wide facts plus that owner rather than
against unrelated characters. An unidentified owner can use an exact assigned
outfit without inventing a character identity. Missing or unreviewed links are
omitted, while incompatible outfit paths are visible but blocked. Neither
slice infers from words, invents vocabulary, confirms facts automatically, or
writes TXT/Metadata.

The tag-rooted universal editor consolidates those canonical identity/source/
outfit targets into its Character view and stages them as ordinary image Tags,
so the same target is not offered simultaneously as a legacy scoped addition.
Generic implications derived from an owner-scoped root retain their exact owner
and group through Related Tags.

The next bounded owner-scope extension applies the same reviewed stable-ID tag
graph to confirmed tags already stored in one character's `appearance`,
`clothing`, `pose`, `expression`, `actions`, or `other` group. A relationship
target returns to that exact assignment and group rather than becoming
image-wide. Conflicts compare image-wide facts plus only that owner, a target
already present in any group on that owner is not repeated, and the same stable
target remains independently reviewable for another owner. Explicit
relationship-root filtering narrows paths inside their actual scope and cannot
turn a character-owned root into an image-wide assertion. The universal editor
and shared multi-image add workflow use the same scoped result.

The next bounded owner-scope extension covers the typed image containers that
already exist in the Image Knowledge schema. A reviewed relationship path
starting in one exact Global group, Scene group, the Visual Style tag list, or
a named custom group returns to that same container. Generic `sdxl_tags` and
`uncategorized` remain image-wide inputs and generic results remain in
`sdxl_tags`; typed inputs are not flattened merely because the editor presents
one combined confirmed-tag surface. A target already confirmed anywhere on the
image is suppressed. If more than one typed image group can support the same
missing image-wide fact, deterministic relationship ranking selects one exact
destination instead of duplicating that fact across groups. Conflict checks
still consider all image-wide confirmed facts, and explicit root filtering
traverses only the containers that actually contain those roots. This does not
invent an object assignment or infer ownership from tag text.

The next bounded owner-scope extension adds exact per-image object assignments.
Each assignment has a stable owner ID, a display slot, one reviewed System
Knowledge identity tag ID with its display snapshot, and confirmed tags owned
by that object. It is Image Knowledge about this image, not a reusable object
database. The universal editor uses the shared stable-tag picker and standard
chips to create, identify, and edit these owners. A reviewed relationship path
beginning on the identity or an owned tag returns to that exact assignment;
conflicts compare image-wide facts plus only that object, and the shared
multi-image add workflow preserves the same destination. Missing identities,
lexical resemblance, and words that merely look like object names never create
or select an owner. This additive contract is Image Knowledge schema v4.

Related Tags in the universal editor share **Ignore Selected on This Image**
with incoming Tag findings. Resolve UI-only owner/path row keys to their real
Tag identities; this explicitly image-wide decision suppresses that Tag across
related owner paths and subsequent preparation. Keep ignored findings in
**Ignored**, not as disabled pending rows. Stage ignores until Save Changes,
support batch Tag Undo and Cancel, and allow restoration through the existing
per-image decision service. Do not delete supporting relationships, raw evidence,
confirmed facts, or training captions to dismiss a suggestion.

The first approved deterministic fact-expansion policy is a separate,
versioned decision layer over that same suggestion graph. It is disabled by
default and configured in Automation by reviewed relationship family and a
one-to-three-step depth. It may accept only existing stable target identities
with supported destinations that pass the ordinary absence, rejection,
conflict, and owner-scope guards. The universal editor previews the exact
policy identity, supporting fact, relationship path, and destination before
staging the eligible set as one undoable edit; the normal image save remains
the confirmation boundary. Enabling this policy never makes lexical
resemblance, an unreviewed relationship, an ambiguous owner, or an unsupported
destination authoritative, and it never writes TXT, Metadata, captions, image
files, or file locations.

Policy version 2 excludes modifier-composition slots from the suggestion graph.
Existing settings keep their enabled state, supported relationship selections,
and bounded depth while the normal cleaner drops the retired `attribute` kind.

Caption and export profiles consume that complete fact set and decide what to
emit for a stated training goal, model family, caption strategy, token budget,
and desired trigger behavior. Specificity, combination, implication
redundancy, and exclusions are therefore projection decisions. The profile may
emit only `blue striped panties`, but the omitted valid component facts remain
confirmed Image Knowledge and remain available to another profile, search,
review, or future export. `export_excluded` is likewise a projection decision,
not evidence that the fact is absent.

There is no universal best caption. Each projection profile records a stable ID
and version, target model family/type and applicable version (for example SDXL
or Anima), training objective, supported vocabulary/adapter assumptions,
caption strategy, trigger policy, ordering, token constraints, and exclusions.
It evaluates the same complete Image Knowledge and explains every emitted,
combined, or omitted fact. Reapplying the same profile is reproducible; choosing
a different target profile may produce different concise training data without
changing image truth.

The bounded `v0.39.0` profile foundation keeps the existing projection engine
and gives it stable identity. A profile snapshot includes every current
inclusion, ordering, canonicalization, rating, and automation setting together
with target/objective/strategy metadata; its deterministic fingerprint changes
when that exact contract changes. Built-in strategies cover SDXL Tags plus
descriptions, SDXL Tags only, and descriptions only without claiming a
universal model optimum. Dataset previews the exact first selected result
before a separate Training TXT export. That export writes a manifest containing
the complete profile snapshot, stable version/fingerprint, result counts,
relative TXT paths, and content hashes. App-owned adjacent TXT projection state
records the same profile identity.

Projection format 6 makes reusable Outfit assignment training-valid without
duplicating knowledge per character. When an image assigns an Outfit collection
to a wearer, the profile resolves that collection's one reviewed `entity_tag`
representative and emits it under **Outfit identity and reviewed component SDXL
Tags** for that actual wearer; its component Tags remain independent facts. The
native/default Character relationship groups and suggests the Outfit but never
restricts who may wear it. If no reviewed representative exists, the renderer
records a held decision and never manufactures a Tag from the collection name.
Users therefore review the Outfit once, assign it anywhere, and receive the
same exact preview and manifest output. Older profile formats retain their
saved behavior for reproducibility and the profile manager directs new outfit
work to a current-format duplicate.

The bounded `v0.40.0` explanation slice makes each projection decision
auditable without adding a second renderer. Every supported confirmed source
fact produces one structured result containing its fact type, original value,
Image Knowledge source location, `emitted`, `combined`, or `omitted` outcome,
final output when applicable, and exact reason. Canonical alias resolution,
duplicate collapse, explicit per-image export exclusions, disabled profile
groups, rating limits, and automatic training-projection rules all report
through that same trace. Dataset presents the trace beside the exact preview
and on demand in the image inspector: its default Training view keeps the named
profile, outcome counts, and Training Export Health concise, while one counted
accessible disclosure retains every exact per-fact decision. Separate Training
TXT manifests retain the same trace with per-outcome counts. Explanations are
derivative audit data only: they do not change Image Knowledge, Metadata,
source images, or existing TXT. User-authored profile administration remains
later `IMGK-05`/`AUT-06` work.

The bounded user-profile foundation separates a person's profile revision from
the projection-format version that determines renderer behavior. CollectiGen
profiles remain immutable; **Manage Profiles…** duplicates one into a stable
user-owned ID and lets the person record its target, objective, trigger policy,
included Image Knowledge groups, ordering, alias, and training-rule choices
beside the same exact selected-image preview used for export. A saved edit
increments only that user profile's revision. Historical manifests and adjacent
TXT projection snapshots retain their complete saved profile, so editing or
deleting the live profile cannot change past output provenance.

User profiles live in one forward-compatible local store. Unknown top-level and
per-profile fields remain exact, malformed or newer-format records are retained
without becoming selectable, and CollectiGen profiles remain usable when the
user file is unreadable. Writes compare the exact file opened by the editor, create a
recovery copy, replace atomically, verify semantic read-back, and restore the
prior bytes after a failure. Profile administration never opens or writes Image
Knowledge, TXT, Metadata, source images, or file locations. Contextual Dataset
projection controls plus reusable adapter/token-budget policy in Rules &
Automation remain `AUT-06`.

The bounded `v0.42.0` coverage slice advances the built-in SDXL Tag profiles to
profile version 2. Confirmed object identities and object-owned traits now
participate in caption ordering and receive the same source-specific
`emitted`, `combined`, or `omitted` trace as other authoritative facts. The
Plain Language-only profile intentionally omits those structured object facts.
Saved version-1 profile snapshots continue to omit object facts and round-trip
without changing their serialized form or fingerprint, so prior manifests and
projection state remain reproducible. Confirmed-absent and per-image
export-excluded facts remain explicit omission decisions rather than silently
falling outside the projection audit.

This boundary does not retain false assertions, permit contradictory
single-owner facts, or manufacture the transitive closure of every related tag.
Corrections still remove facts that do not describe the image, exact aliases
still canonicalize to one identity, and unresolved evidence still requires its
established confirmation path. Evidence rejection, correction of image truth,
and caption suppression must be separate named decisions.

A stale universal-editor session is reconciled as three distinct authorities:
the record opened by the editor, the newest valid sidecar, and the user's staged
record. The opening annotation and sidecar fingerprint must describe the same
loaded version, including prefetched records. A stale refusal detected after
the editor's first assessment also enters this recovery review if no part of
the save has persisted. Save-before-preparation starts work only after that
review saves successfully; cancellation or another intervening write retains
the draft and holds preparation. Known disjoint values merge automatically,
including stable-ID
Character, Object, evidence, and generation records. Overlapping fields and
confirmed-Tag scope changes require an explicit current/local decision; unknown
future fields round-trip and are never discarded merely because this version
does not interpret them. A removed field, list member or entity stays absent
after automatic merging or an explicit deletion choice; internal missing-value
markers never become serialized values or confirmed Tags. Explicit JSON null
and retained mutable values remain distinct from absence. The newest sidecar
is rechecked, backed up and
verified before atomic replacement, then semantically read back. Failed or
interrupted work restores the exact prior authority only while no third writer
has diverged. This recovery owns `.tags.json` only: changed TXT is reported but
left exact, while Metadata, image bytes, raw evidence, and System Knowledge are
outside the transaction.

The final `IMGK-05` decision audit enforces that separation at every ingress.
`confirmed_absent` is a reviewed negative image fact, `source.rejected_tags`
and rejected AI decisions suppress matching evidence for only that image, an
Automation evidence-rejection rule suppresses matching incoming evidence
globally, a diagnostic conflict holds an addition for review, and
`export_excluded` suppresses a valid confirmed-present fact only from selected
training projections. The exact `AUT-06` source-correction handoff exposes that
decision in Dataset's versioned training-caption workflow; it saves or reverses
only the per-image exclusion through stale-safe Image Knowledge recovery while
leaving the confirmed fact and current external projections unchanged. Source
scans, AI consensus, completeness/workflow
calculations, Review questions, Ingest quick save, Dataset batch review, and
multi-image tag batches cannot silently reverse any negative decision. The
  universal editor may reverse confirmed absence only through its distinct
  staged confirmation; cancellation and undo restore the prior decision, saving
  removes only the exact absence, and raw observations plus export exclusions
  remain intact. A present/absent intersection remains a blocking contradiction
  outside that explicit review path.

The paired `AUT-06` source-correction meaning is the deliberate bridge from an
external false assertion to reviewed image truth. For a Tag, it removes every
confirmed-present spelling of the same stable identity and records one
`confirmed_absent` value. For a Plain Language Description, it removes every
exact normalized confirmed sentence and records the sentence as **Not on This
Image** through the existing per-image rejection model. Both retain the exact
raw observations and every unrelated fact, decision, and owner/group placement.
The adjacent Training TXT or app-managed Metadata removal and Image Knowledge
correction form one protected transaction with separate stale guards, verified
backups, semantic read-back, joint rollback, and conservative interruption
recovery. The negative decision does not delete raw evidence or create a
reusable ignore rule. When external-write protection is Off, the paired choice
is held because two authority files cannot provide crash-safe recovery; the
source-only and projection-only decisions remain distinct and available under
their own contracts.

The current bounded `IMGK-05` containment blocks automatic merge, wildcard,
combination, specificity, and global-ignore optimization from rewriting
confirmed JSON. Those rules may still produce a training-projection preview or
rendered export. Exact global ignore is treated only as rejection of matching
incoming evidence; an already confirmed fact remains confirmed until a person
corrects image truth through the established authority path. Startup refresh,
shared preparation, Ingest/editor suggestions, folder audits, Review safe
batches, and legacy cleanup tasks all honor the same boundary. Historical
operation records and recovery manifests remain readable, but new destructive
apply or resume entry points are blocked.

The bounded `IMGK-05` intent migration now covers existing user Automation rules
and stable-ID System Knowledge merge relationships. Containment does not
silently rewrite an unclassified record or guess whether it was intended as
evidence rejection, image correction review, or caption suppression.
Unclassified records retain their compatibility behavior until a person
reviews one transaction that shows unchanged confirmed Image Knowledge plus
before/after training-projection and incoming-evidence examples for each rule.
The transaction preserves stable IDs and unrelated fields, writes an explicit
**Build training captions**, **Reject incoming evidence**, or
**Review image corrections** intent, and is protected by stale guards, verified
backups, operation-journal snapshots, rollback, and latest-operation undo.
It never opens or changes an image, TXT, Metadata, or other external file.
New rules record an explicit intent when they are created.

Interrupted intent migration is recovered before Automation uses the affected
rules. Recovery restores an exact journaled pre-migration payload only while
the current file still equals that operation's recorded after-state, and it
removes a file created by the interrupted operation when the recorded prior
state was absent. A diverged file is left untouched and the recovery problem
is shown for review instead of preventing Automation from opening. The
recovery path never changes Image Knowledge, TXT, Metadata, images, or file
locations.

The same bounded slice composes exact overlaps among active
training-projection rules without changing their authority boundary. Creation
and editing may remove a prerequisite only when another enabled rule proves the
exact reduction and its result is still an input to the proposed rule. It
rejects unbound result wildcards and undefined reusable values, reuses exact
duplicates, and flags identical inputs with different results for review.
Fuzzy names, lexical containment, and inferred semantic similarity never prove
composition. Existing safe overlaps can be reviewed retroactively as exact
before/after prerequisite lists for user Automation rules and stable-ID System
Knowledge relationships; applying selected repairs is stale-guarded,
backup-verified, journaled, rollback-safe, and exactly undoable. Confirmed Image
Knowledge, evidence, TXT, Metadata, and image files remain unchanged. Broader
maximal-compatible modifier-family resolution and vocabulary construction stay
within the future reviewed `AUT-07` builder.

### First managed scan

`IMGK-03` closes the remaining pre-authority gap. The first managed inventory of an image without a sidecar creates a minimal current-schema `.tags.json` atomically in a bounded background batch. When automatic Metadata import is enabled, adjacent TXT and embedded SDXL Tags and Plain Language Descriptions enter `source.candidate_findings` as rule-neutral, attributed, unconfirmed observations; generator records, exact raw payloads, standard image facts, and file/source fingerprints enter their dedicated fields. Current-rule suppression, projection matches, diagnostic flags, ranking, queue, count, search, and completion results are machine-local cache material, not portable Image Knowledge. Turning the setting off still creates JSON authority and stable file identity, but performs no TXT or embedded extraction. Existing sidecars are never replaced and projections are not rewritten merely because authority was initialized.

The existence of valid current JSON is the normal reuse boundary. Routine managed scans trust its cached external observations and do not reopen TXT or embedded Metadata, even when those sources later change. Source fingerprints describe what was imported; they do not silently authorize a refresh. If the image itself changes, embedded-derived findings, generator records, and standard Metadata are moved into a bounded stale-observation history and are not treated as current; confirmed JSON remains untouched until Setup's explicit **Refresh Metadata** maintenance action rereads the image. That action is the only library-wide path that rereads TXT and embedded fields, and it still stores new values as unconfirmed findings without replacing confirmed JSON. Previously accepted or ignored decisions remain intact. Rule-only changes re-evaluate JSON and its cached observations into exact local rows without reopening either external source or rewriting the sidecar.

The per-machine Dataset index now commits each successfully handled image row, current-rule result, and managed completion checkpoint at an image or bounded-batch boundary rather than withholding trust until the entire library succeeds. Managed-scan contract v2 keeps the durable job fingerprint independent from the rule fingerprint. Cache schema v7 binds each result to the current image/sidecar signatures, exact authority SHA-256, rule fingerprint, and result digest; the result and completion publish through one SQLite savepoint. Rebuildable cache schema v8 adds complete per-image stable Tag and relationship dependencies for exact `AUT-04` selection. A sentinel distinguishes a truly empty dependency set from legacy, interrupted, or failed coverage, which always falls back to a safe broad refresh; an exception while resolving one federated library's dependency rows also broadens conservatively rather than silently selecting zero work. Cancellation or process restart opens the retained view immediately, validates those local checkpoints cheaply, begins progress at the retained count, and runs only missing or stale rows. A damaged cache, changed image/sidecar/rule/job, or explicit Metadata refresh bypasses trust and rebuilds from portable Image Knowledge. If one library's machine-local cache cannot open or stops during refresh, that library is held for **Recheck** while other readable libraries continue; its retained view and trusted peers remain available, and recovery rebuilds only the missing local work. The local database never becomes authority and is never placed beside a shared library by default. A durable authority write still uses `ImageRecord` atomic replacement, stale checks, semantic read-back, and exact recovery. Known legacy `candidate_automation`, `automatic_rule_state`, and `managed_scan` fields retire only during such an already-required write, so migration itself never causes sidecar churn and unknown/future fields remain intact.

The same `AUT-04` completion publishes proactive Review Center questions from
that saved authority and its current derived result. Rebuildable image-question
cache schema v5 fingerprints the sidecar, reviewed relationships/policies, and
current rule set without opening TXT or embedded Metadata. Cached attributed
questions and their complete dependency IDs are retained together with a
matching payload digest; stale, missing, incomplete or damaged entries rebuild.
An unchanged refresh still reconciles the current Review queue and preserves
resolved and ignored decisions without reparsing each saved image record.
Cached attributed findings, diagnostic conflicts, and bounded missing-association paths retain
their exact sources, rule messages, stable IDs, relationship IDs/kinds, depth,
and owner scope. A changed digest creates the new current question and retires
only the obsolete pending projection; resolved and dismissed history is never
resurrected. The queue path may present a direct reviewed choice or hand the
person to the universal Image Data editor, but it never confirms evidence,
generalizes a meaning, or writes Image Knowledge, captions, Metadata, or image
files by itself.

AI Tag evidence remains durable per exact model identity, revision, settings,
prompt, and image hash. Each record retains both its complete structured model
observations and its reviewable result. Review surfaces deduplicate the current
union by stable Tag identity while retaining every contributing model and
evidence ID; a below-threshold observation is never discarded merely because
another model also produced it. Consensus may confirm an eligible known Tag,
but it does not erase either model's raw observation. Restart, rejection,
deferral, conflicts, and cached/current mixed runs preserve the same source
attribution without writing TXT or Metadata.

Under the `IMGK-05` target, automatic redundancy, implication, specificity, and
combination rules are projection rules, not permission to prune valid confirmed
facts. Evidence-rejection rules may suppress a noisy observation before it is
confirmed. Fact-expansion rules may add a separately meaningful valid
association only through their explicitly reviewed authority. A typed modifier
slot explains a compound Tag but does not by itself establish the detached
modifier value as an image fact; any base-preserving compound suggestion needs
its own reviewed Tag relationship. A correction may
remove a confirmed tag only because it is false for that image, not because
another tag would make a shorter caption. Plain Language Descriptions are never
rewritten by an SDXL Tag rule. Diagnostic conflict rules are a separate
review-only layer: they never mutate confirmed or candidate data, and instead
retain the conflicting values with an explicit review flag. Any automatic
confirmed-data addition or correction requires the append-only operation
journal and verified atomic JSON write.

The reviewed breast-size constraint compares exact small, medium, large, huge,
and gigantic tiers within one character. A single-subject image receives a
definite diagnostic; unowned multi-subject values remain ambiguous, and separate
confirmed owners may retain different tiers. Generic `breasts` remains compatible.
Asymmetry or different portrayals may justify the existing deliberate exception
path; the rule never chooses a size or removes a confirmed fact.

Removing a tag from System Knowledge is not a global ignore. Removal deletes the
reusable vocabulary record and its disclosed incoming stable-ID relationships,
records a user tombstone so shipped-default synchronization does not recreate
  it, and stores a schema-v10 removal archive containing the complete original
batch, full local payloads, recovery source, related Tag and Category state,
canonical user-relationship state, provenance, reason, timestamps, and exact
post-removal fingerprints. **Review Removed Vocabulary…** searches that local
history by stable ID, name, alias, Category, and reason and restores the entire
original batch from the current verified shipped default or archived local
record only when every dependency and related record is unchanged. Removal and
restore normally leave every image fact, raw observation, caption, Metadata
field, image file, and Automation rule unchanged. When confirmed Image Knowledge
still uses the identity, an explicit **Remove from All Images…** choice may first
run one reviewed all-affected-images correction. That correction must inspect
authoritative sidecars, disclose exact scope, preserve unrelated facts and raw
evidence, use stale guards, an operation journal, verified writes, cancellation,
and undo, and permit the System Knowledge deletion only after every affected
image succeeds. An unavailable, ambiguous, stale, failed, cancelled, or partial
batch retains the reusable identity. This path never runs automatically and
never rewrites TXT, Metadata, source images, file locations, or Automation rules.
Global ignore deliberately keeps the
reusable tag record so the exact transform rule remains understandable and
reversible in Rules & Automation; creating that rule changes no image at command
time and takes effect through later managed scans.

A reviewed shipped-default retirement uses the same stable-identity boundary:
the effective vocabulary and relationship graph omit the Tag, while its exact
historical shipped record remains eligible as current-default recovery. Fresh
and untouched profiles receive the tombstone; an explicitly restored or locally
changed record remains higher user authority. Redirect-only compatibility IDs
are historical lookup paths, not independent records to restore.

The ordinary Removed Vocabulary surface is a recovery workspace, not a dump of
internal blockers. It lists complete restorable archives and verified current-
default recovery records by default. If the installation has only legacy ID-only
tombstones, it shows a concise no-restorable-records state and a counted advanced
history disclosure instead of repeating unknown names and disabled restore
actions. Those legacy markers remain active so defaults cannot resynchronize and
old identities cannot be recreated as duplicates. The disclosure explains that
this differs from ignoring future incoming evidence and may hand off to an exact
Knowledge Pack or approved System Knowledge backup when available; it never
fabricates missing reviewed details or silently clears the deletion decision.

Reusable System Knowledge and its external projections have separate UI
authorities. Knowledge may save validated tag, category, relationship, safety,
and ordering records automatically without touching image-side data. Any job
that writes or regenerates adjacent TXT, embedded Metadata, or an image's file
location belongs to Automation, where the exact scope, fields, destination,
staleness, backup, cancellation, verification, and recovery outcome are previewed
before explicit submission. Knowledge may expose a quiet handoff or stale-count
notice, but a Knowledge save never executes or silently enqueues that external
mutation.

Every System Knowledge write nevertheless owns a downstream-coherence
assessment. It must prevent unresolved stable-ID references, invalidate and
refresh rebuildable indexes or presentation caches, and report affected
authoritative facts and derived projections separately. A fact or identity
change offers the reviewed **Update Matching Images...** correction path;
output-order or projection-policy changes offer the independently previewed
**Update Captions...**, **Update Metadata...**, and, only when configured
organization actually depends on them, **Review Organization...** jobs.
Changing canonical output order does not rewrite user-reviewed Image Knowledge
group or owner order. Dashboard's persistent **Review Related Updates...**
state aggregates pending impact and contextual handoffs, but it is not a generic
bidirectional synchronization engine and never collapses Image Knowledge, TXT,
Metadata, indexes, or filesystem organization into one authority.

The shared assessment is a path-free typed consequence, not another knowledge
or job store. It classifies blocking stable-ID review, automatic rebuildable
refreshes, optional matching-image cleanup, and separate derived-output targets.
Only exact stable Tag IDs, prior reusable names, changed Category IDs, labels,
and aggregate counts may enter the rebuildable Dashboard cache. Direct Tag
Details and Category Workspace saves, duplicate merges, and reviewed aliases
from Tag Details, startup intake, and Review Center use that same classification.
The originating workflow reports what remains current and what refreshed before
offering any optional job. Dataset re-resolves every saved scope against current
included libraries; **Review Organization...** audits only those current images
and retires only the unchanged saved revision.

Alias creation uses the same stable-identity lifecycle. A proposed observed
spelling is checked against every live canonical name and alias plus tombstones
before it can join a canonical record. An existing owner is a possible
duplicate-record merge, never permission to reassign the name by lookup order.
An unowned spelling may become a reviewed alias while retaining its exact
source observations and provenance. The indexed preflight reports confirmed
Image Knowledge occurrences separately from TXT, Metadata, and AI evidence.
The matching-image correction may replace an alias display snapshot with the
canonical display while retaining its stable ID, semantic owner/group, local
order, and decisions; if both spellings already represent that same stable ID
on one image, only that identity duplicate collapses. Raw evidence is not
canonicalized. App-managed projections use their separate update jobs, and
external source correction remains explicit.

Cached unresolved alias-display counts participate in the shared downstream
state and its non-modal Dashboard notification. Dashboard consumes that state
without scanning the library, links to the exact prefilled Dataset job, and
never treats stale, unreadable, ambiguous, or conflicting records as
successfully cleaned.

A reviewed canonical rename retains the previous preferred name as a searchable
alias and does not silently rewrite image display snapshots. If the current
library index shows matching confirmed uses, Knowledge offers **Update All
Images…** through the same matching-image correction authority. The handoff
opens without starting a scan or write; its reviewed batch may update only the
canonical display snapshot while preserving stable identity, owner/group scope,
local order, decisions, provenance, separately meaningful facts, raw evidence,
TXT, Metadata, source images, and file locations.

Startup vocabulary intake keeps name acknowledgement, aliasing, semantic review, and global ignore as separate durable decisions. Per-row **Remember Tag** writes the user System Knowledge layer with the preselected or explicitly changed category and queues exactly one meaning question; **Use Existing Tag** attaches the observed name to one exact canonical record and immediately gives it the same character/source recognition, automation, search, sensitivity, conflict, and ordering semantics; **Always Ignore Tag** writes the same reversible user automation store used by Rules & Automation; **Decide Later** writes nothing. Clicking Category or the canonical target selects the corresponding decision directly. Bulk acknowledgement and ignore remain available, while aliases require a per-row canonical target. Typed observations and their TXT, Metadata, confirmed, or AI sources come from the rebuildable Dataset cache without rescanning the library on the UI thread. Completed decisions are reloaded and verified before success is reported, and a missing meaning question can be reconstructed from acknowledgement provenance after an interrupted cross-file save.

Configured local AI may also be enabled separately for SDXL Tags and Plain Language Descriptions. Every model's complete structured result remains attributed and durable evidence while its unresolved novel union remains reviewable; caption-optimization merge and ignore rules do not prune that evidence. An explicitly enabled safe-confirmation policy may promote an existing canonical System Knowledge tag into confirmed JSON Image Knowledge when it meets the configured independent-source threshold and introduces no diagnostic conflict. Each distinct model counts once. An exact matching pending TXT or Metadata tag may contribute one additional imported-source-family vote in total, even when both files contain it. Unknown, below-threshold, and conflicting observations remain review findings; explicitly rejected observations remain durable raw evidence but stay suppressed by that decision. Baseline Plain Language results remain review-only except for the bounded, explicitly submitted `AUT-05` preferred-captioner preparation policy below; the planned separately opted-in `AI-03` additive policy also permits automatic new Description units as specified below. Tag promotion adds facts without removing other valid facts and never writes TXT or Metadata.

`AI-03` may add an opt-in local vision-language reconciliation layer only after
`AI-01` demonstrates a material advantage over the supported baseline. The VLM
first records an image-only visual observation before it receives WD, Plain
Language, confirmed/rejected Image Knowledge, or relevant effective System
Knowledge context. Its second pass compares those attributed sources and may
produce agreement, missing-fact, contradiction, unsupported-prose, ownership,
or editable-draft findings. Both passes retain exact model and execution
identity, but together count as one model source: self-agreement, repeated
input evidence, and a derived reconciliation conclusion never supply another
independent vote.

Novel typed observations remain ordinary attributed AI evidence. Reconciliation
and critique are source-linked derived review findings, not a competing source
of per-image truth or reusable vocabulary authority. They may reduce attention,
group compatible review, and seed an editable Description draft. The planned
`AI-03` additive policy accepted on 2026-10-25 permits the canonical host writer
to automatically add supported typed image facts, Tags and new Description units
when users opt into this analysis, for both empty-data and existing-data images.
This distinct policy does not require the baseline independent-source threshold
for each addition. Retain source/model/settings and provisional machine-applied
status; neither its selection nor reconciliation becomes an extra source vote.

Recheck effective intake exclusions/ignores, image-local rejected/confirmed-absent
decisions and applicable global intake rules before every additive write. Resolve
canonical identities/aliases and avoid reintroducing excluded facts as paraphrases;
uncertain matches stay unapplied for review. Training/export-only exclusions remain
projection choices. Existing conflicts require review, not an incompatible addition.
The host checks current image/evidence, policy and exclusion fingerprints and uses
atomic writes, read-back, recovery and Undo. It never overwrites existing facts or
prose, creates System Knowledge, rewrites TXT/Metadata/images, or discards evidence.

Suspected mistakes or removal candidates in any existing image data remain intact
and generate source-linked review findings with the exact value and reason. Accept,
reject and defer are explicit decisions; removal, replacement, suppression, merging,
reordering or a negative assertion that effectively retracts existing data is not
an automatic addition. A **Strong agreement** classification remains provisional,
not human review. Outside this opt-in policy, existing automation retains its
independent-source admission rules; the VLM assessment never supplies another vote. Freshness includes the image, every compared
evidence identity and decision, relevant System Knowledge fingerprint, model,
prompt, quantization/precision, and runtime; a changed input invalidates only
the derived result and never erases its cited raw evidence.

The first implemented `AUT-05` preferred-captioner slice is a bounded, opt-in authority
for large-library preparation, not a general claim that one model always writes
better prose. A current, complete, type-valid preferred-captioner result may
provisionally fill an empty confirmed Plain Language set. It may replace one
confirmed description only when that value exactly matches the complete
attributed output of the previous captioner for the same image identity, there
is no additional confirmed prose, and no edited divergence is present. The
chosen model preference—not caption length, recency, or upgraded hardware—is the
replacement rule. Multiple, edited, mixed-source, unattributable, rejected,
stale, incomplete, or type-ambiguous values remain review findings. The batch
preview separates empty fills, exact prior-model upgrades, and held cases;
submission marks automatic results provisionally prepared, preserves every raw
model output, completion identity, prior decision, and operation record, and
uses stale-guarded atomic JSON writes with journaled rollback and whole-batch
undo. It never rewrites TXT, Metadata, or image files as a side effect.
Ingest and Dataset expose the same selected-image preview and service. The
broader unified Prepare All/Selected intake and optional AI execution remain
planned under `AUT-05`.

Each completed run stores an identity derived from the exact image hash, model and revision, analysis kind, prompt, and semantic settings plus its completion time; the same current run is skipped, while image/model/prompt/settings changes or a user-forced run execute again. Manual editor, Ingest, Dataset, and automatic execution use the same multi-model evidence and threshold service. Failed and cancelled work remains incomplete and retryable. Image context menus expose forced reruns for one image or the full current selection. Interrupted materialization and AI work resume idempotently. Read-only, unavailable, invalid, or concurrently changed locations remain untouched and produce an explicit problem rather than falling back to TXT authority. The narrow legacy TXT reader remains only as a tested compatibility input until `MIG-01` records its retirement boundary.

## TXT training export

An app-written adjacent TXT is explicitly exported training data, not Image
Knowledge authority or a complete database. Its canonical projection is:

1. ordered SDXL tags;
2. plain-language descriptions.

The renderer must be deterministic, deduplicate canonical aliases, respect confirmed-absent tags and export exclusions, and make its separator/sentence representation explicit. Round-trip tests must prove which information is intentionally lossy.

`IMGK-04` makes that loss explicit. Every CollectiGen TXT write records the exact emitted SDXL Tag and Plain Language segments together with a content hash and writer/format identity in `projection_state.txt`. A matching file is read from those typed segments instead of being heuristically reparsed. Adjacent external or changed TXT is a tag-oriented source: it retains its exact decoded text, every non-prose fragment remains an unconfirmed typed SDXL Tag even when the name is new, and clear prose stays a Plain Language observation. Prompt/provenance chatter and genuinely conflicting field content remain `kind: ambiguous`; tag automation, ordering, search, conflict checks, and exports ignore only those untyped observations until a person resolves them.

The narrow legacy reader no longer requires a name to pre-exist in System Knowledge before retaining its TXT tag type. Casing, length, punctuation, language, commas, and line breaks inform prose detection but do not by themselves discard an otherwise tag-shaped value. Quoted sentences, obvious prose fragments, and broken quotation pieces from Metadata tag fields remain ambiguous observations; a current refresh reclassifies earlier Metadata-only candidate rows, and typed-source caches are filtered defensively in memory without forcing another rebuild. Exact raw Metadata remains available. Existing confirmed `sdxl_tags` and `plain_language` are never reclassified by this audit; sentence-like historical tags, tag-like historical descriptions, invalid AI kinds, and nonstandard source fields are reported for review while their original values and raw evidence remain unchanged.

The proposed healthy baseline is at least 15 useful SDXL tags and at least 4 useful plain-language sentences. The investigation must test those targets against representative simple, complex, character, landscape, product, and multi-subject images. A score must not improve merely because tags are duplicated, aliases repeat the same concept, or prose is split/padded into low-information sentences.

## Embedded Metadata tag backup

Managed embedded Metadata should contain standard image facts, a portable
loss-aware backup of the complete confirmed SDXL Tag set, and generator-added
data. It is not the model- or goal-specific concise training caption. Generator
payloads from SwarmUI, Forge/A1111, SD.Next, ComfyUI, and future tools must remain
byte-for-byte or text-for-text recoverable where the container permits it.

Externally supplied or subsequently changed Metadata remains exact attributed
import evidence until reviewed. A managed backup never makes Metadata the sole
authority, and unsupported container limits must be reported rather than
silently truncating the backup or pretending it matches `.tags.json`.

Backing reviewed tags up to image Metadata must:

- preview the fields that will change;
- preserve unrelated and unknown metadata;
- preserve the exact raw generation payload;
- create a recoverable backup or transaction checkpoint;
- verify the written result by reading it back;
- report partial support or loss rather than claiming a complete synchronization;
- support selective and resumable batches.

## Format conversion and Image Knowledge

`EDIT-01`'s planned [format conversion contract](IMAGE_FORMAT_CONVERSION.md)
preserves complete Image Knowledge across original-preserving derivatives.
The authoritative sidecar, all unknown schema fields, confirmed-present/absent
facts, Descriptions, evidence and review decisions, relationships, rating, export
settings, raw generator data and owned companions survive with explicit parent
and result identities. Neither embedded Metadata nor a training TXT projection
may reconstruct or replace this richer authority during conversion.

Keep exact source evidence recoverable even where the target cannot embed it;
record per-field embedded, linked/original, derivative-updated or unpreservable
outcomes, including unknown and duplicate textual/binary payloads. Hold a job
whose requested preservation cannot be satisfied. Independent read-back and a
complete-family recovery check precede any claim of full preservation; exporting
only the raster cannot inherit that claim. Preserve original dimensions and
generator settings as provenance while computing current derivative properties.

Format-only conversion carries valid confirmed knowledge without new fact
confirmation. Pixel/color changes require qualified propagation and stale-result
handling; original observations remain source-linked rather than being relabeled
as current derivative evidence. Format preferences, outcome recommendations,
conversion success and codec compatibility do not change Image Knowledge
completeness, review status or training quality. Reuse existing schema/projection
and transaction services; no separate conversion knowledge authority is allowed.

## Contextual saved versions and selective restoration

Planned `HIST-01` extends the `AUT-01` journal through the shared
[History & Versions contract](HISTORY_AND_VERSIONS.md); `EDIT-01` supplies
protected pixel and complete owned-family versions. Historical snapshots remain
evidence, current domain stores remain authority, and the local history index
is rebuildable. Keep version payloads outside authoritative per-image JSON and
preserve concise stable references. Existing journal retention is not the new
user-visible version retention policy; legacy missing history stays unavailable.

Capture exact saved boundaries, verified pre/post states, schema/identity,
operation linkage and completion status, preserving absence, unknown fields,
raw evidence and review decisions. Unsaved editor changes are not committed
versions; batch members are not a global point-in-time snapshot. Selected restore
revalidates historical and current state, preserves later unrelated edits, and
requires explicit conflict choices for selected data that changed again.
Dependent identities, contexts, present/absent facts and relationships restore
as valid units or remain held. A per-image choice cannot silently restore or
rewrite System Knowledge, TXT, Metadata, pixels or immutable training artifacts.

Every restoration protects current state, uses canonical verified writers and
restart recovery, and creates a new linked version without deleting later
history. Pixel restoration previews matching historical knowledge versus current
data and holds unsafe combinations; it never promotes evidence or asserts that
newer facts still describe older pixels. New copies have distinct identities,
exact source-version lineage and the unreviewed Ingest handoff. Local Only
protection follows payloads, thumbnails, indexes, manifests and logs. Replace
blind saved-operation Undo entry points while preserving these recovery and
authority boundaries; keep ordinary unsaved editing Undo.

## Completeness system

The Image Knowledge completeness score is not a probability that an AI suggestion is correct. AI/evidence confidence and automation confidence remain separate values.

The score investigation must define explainable components for:

- confirmed tag coverage and useful semantic diversity;
- plain-language coverage and sentence quality;
- contradictions between confirmed-present and confirmed-absent assertions;
- discrepancies between JSON, TXT, and embedded metadata;
- missing, stale, unreadable, or unwritable projections;
- unresolved evidence and review questions;
- missing expected identity, style, rating, or generator fields when applicable;
- successful synchronization and read-back verification.

Every deduction must lead to a reviewable issue and a concrete repair action. Users must be able to resolve discrepancies and then preview pushing the reviewed JSON record back to TXT and embedded metadata.

Visual style is optional unless the record or selected workflow makes it
applicable. A missing style tag or `visual_style.relationship = unknown` is
neutral: style may contribute useful diversity, but it is not one of five
mandatory groups. An asserted modified, cross-source, or mixed relationship can
still raise an explained issue when it lacks any supporting source, style tag,
or note. Folder organization remains separate—choosing Visual style as an
explicit routing level produces a missing-route preview rather than a fabricated
completeness fact.

`TRN-02` investigates a separate **training-tag utility** assessment. It asks
whether confirmed tags are concise and useful for one stated training objective,
target model/caption strategy, image role, and selected dataset; it does not ask
whether Image Knowledge is complete or whether the evidence is correct. Any
candidate result must explain goal-specific factors such as specificity,
redundancy, semantic coverage, subject ownership, token cost, dataset balance,
discriminative value, and unwanted correlations. Community popularity, rarity,
caption position, System Knowledge priority, content rating, and AI confidence
are not utility by themselves. No schema field or user-facing score becomes
authoritative during the investigation, and no recommendation may silently
confirm, remove, reorder, or rewrite image tags.

The bounded `TRN-02` decision narrows implementation to `TRN-05` Caption Review:
inspect a frozen candidate's exact selected-profile trace and intended package
caption, with declared goal/target and unmeasured tokenizer/quality states.
The read-only inspector adds no Image Knowledge or draft schema and never
reclassifies a combined/omitted fact as false. The existing source editor owns
corrections; package configuration owns prefixes and the renderer owns the
selective output. Synthetic projection and caption-scheduling experiments
verify preservation and structure, not trained-model fidelity or usefulness.

System Knowledge may hold a reviewed tag-level **Meaning & Usage** summary:
a concise definition and optional community-usage guidance with provenance,
review state, and freshness. Existing attributed local evidence, an explicit
cached `SRC-01` lookup, and AI may propose candidate text, but their observations
remain evidence until reviewed, and conflicting sources are never flattened
into an invented consensus. This semantic summary is
distinct from aliases, private notes, content sensitivity, Image Knowledge, and
conditional utility. Training usefulness belongs to `TRN-02`; observed
generation usefulness belongs to `GEN-07` and is model/checkpoint, adapter,
prompt-role, and goal specific. Neither utility assessment is stored or
displayed as one unexplained universal “good tag” score.

The first user-facing attributed-evidence intake for this summary is one
versioned local inbox, not a provider adapter or a competing Knowledge store.
Each concise observation names an exact stable Tag ID or exact canonical/
declared-alias spelling and retains source kind, label, URL/page/version
identity, retrieval time, freshness, and ranking confidence. **Find New
Knowledge…** reads an inbox of at most 16 MiB, analyzes at most 10,000
observations per report, and queues at most 20 distinct variants per Tag only
after an explicit action. Each variant carries at most 50 source-detail records
into Review and accepted provenance while preserving the full supporting count
and evidence-set fingerprint; additional raw observations remain in the bounded
read-only inbox. Missing or ambiguous
identities, incomplete attribution, generic boilerplate, copied multi-line
text, and duplicate observation IDs fail closed. Review Center shows conflicts
side by side; acceptance writes the selected summary plus reviewed provenance
through `TagDatabase.save_verified`, while rejection remains durable queue
evidence. An applying queue marker recovers a process interruption after the
System Knowledge write, and only pending proposals for that exact Tag are
superseded or reranked. The inbox is not read during startup or ordinary local
work and performs no network or image-library access.

Reviewed Broader Tag repair uses the same report-first boundary. The local
scanner examines at most 20,000 saved Tags and retains at most 1,000 proposals
per pass. It accepts only an enabled reusable-pattern match with at least 95%
ranking confidence, an exact current source category, one exact live target,
and a target whose saved category is already the source category or one of its
ancestors. **Review Broader Tags…** retains exact blocked findings beside new
ready proposals and discloses their pattern evidence, current/proposed Category
paths, and downstream boundary. Only one explicitly selected ready or held row
is queued. Held evidence still creates no authority: Review Center requires a
second exact impact confirmation. A category-coupled acceptance supplies one
Category assignment to `TagSemanticRelationshipService`, which writes the Tag
Category in `tags.json` and canonical `specificity` in `relationships.json`
through its existing stale guard, two-file backup, read-back, rollback, and
recovery transaction. An out-of-path acceptance writes only specificity and
leaves the source Category unchanged. Rejection writes no System Knowledge.
Applying-state recovery requires both exact saved facts when both were requested,
and related-only reranking scans the Review queue rather than the image library.

Exact legacy Modifier Role evidence remains a separate migration inventory,
not a Review Center semantic queue. **Find New Knowledge…** builds its current
count from the same `ModifierRoleDecisionService` inventory and hands
**Review Modifier Roles…** to the canonical Migration & History report. The
report's source fingerprint, category-backed authority, family mismatch, and
ambiguity remain visible before one explicit retain, change-family, or ordinary
decision. Discovery itself writes nothing and cannot turn lexical evidence
into a reusable Tag role.

Category Base discovery is likewise report-only before the existing Category
writer. One bounded pass examines at most 10,000 Categories and retains at most
1,000 candidates established only by stable-ID equality, exact canonical name,
or an exact declared Other Name. The report separates behavior-preserving leaf
candidates from held new-target, descendant-scope, or combined findings. Every
row carries the exact before/after authority, direct and descendant member
counts, retained Tag-specific Broader Tags, and downstream boundary into the
existing Category editor without preselecting the target. Held candidates enter
a broader explicit path that defaults to direct members and offers descendant
coverage only when descendants exist. A separate apply action recomputes the
exact identity basis, direct membership, current authority, selected scope,
effective target, Tag-specific overrides, and every current branch Tag's
before/after effective Base result, then requires confirmation.
The resulting canonical relationship uses the existing Category Workspace
stale-file guard, layered backup/rollback transaction, semantic read-back, and
saved Undo/Redo. A stale or broadened candidate fails closed without a write.
Missing scope cannot simply be
reinterpreted as direct-only: 12 of the 98 shipped canonical Category Bases sit
above descendants, and 110 shipped Tags currently inherit one of those
ancestor Bases. Canonical Category Base details therefore record
`member_scope=direct|descendants`: new choices default to direct members. The
98 reviewed shipped records migrate to 86 direct and 12 descendant scopes, so
all existing effective Tag results remain unchanged without granting future
descendants to current leaves. Pre-scope personal records continue to resolve
as descendants, remain visibly labelled as legacy, and become explicit only
through the recoverable Category writer.

Under `KM-04`, the shipped semantic audit evaluates the effective layered Tag
identity rather than counting the same Tag independently in foundation,
community, promoted, and user layers. A completed summary says what visible
concept or condition the Tag denotes and when it applies; it adds a concise
boundary only when needed to distinguish a likely neighboring meaning. Generic
provenance statements, popularity, and statements that a Tag merely exists in
a community vocabulary are not definitions. Each reviewed result retains the
source identity, source version or retrieval time, reviewer decision, and
freshness needed to revisit it without shipping copied wiki bodies.

The same audit treats Category placement, typed relationships, Allowed Details,
and modifier values as separate reviewed claims. Agreement among a name,
community grouping, related names, and an existing Category may prioritize a
candidate but cannot apply it unattended. Category membership does not imply an
image fact; word containment does not prove broader/narrower meaning; two Tags
that are rarely seen together are not necessarily contrary; and a modifier word
does not establish that a base accepts that modifier family or value. Ambiguous
records remain explicit holds. A newly added Tag requires a distinct reusable
visual meaning and supported target-vocabulary role; dynamic lexical expansion
remains the reviewed `AUT-07` authority.

The reviewed meaning is also a round-trip contract. Image identification,
related-Tag suggestions, training labels, and later generation prompts must
refer to the same visible or explicitly contextual concept. A useful prompt
distinction such as facing direction versus eye contact, generic versus
specific color/object form, or one-subject versus whole-image style must not be
flattened during training projection. Context-dependent Tags such as crossover,
character-relative casual clothing, or a culturally specific genre remain valid
confirmed knowledge and prompt vocabulary, but appearance alone cannot suggest
or confirm them without the identity or context named by their reviewed note.
Training profiles may choose a reviewed generic, a specific descendant, or both
for a target vocabulary; that selective output never changes the underlying
meaning or writes back into Image Knowledge.

Semantic-cohort decisions are reviewed evidence, but remain revisitable as
coverage grows. Explicit holds preserve unresolved alternatives instead of
forcing an early graph edge or merge. After every useful live Tag has a
reviewed meaning and Category, `KM-04` requires one complete-graph
reconciliation of Category outliers, canonical names, aliases and merge
candidates, broader and entailment relationships, advisory associations,
contrary relationships, Allowed Details, and modifier values. That pass may
confirm, refine, or replace an earlier cohort decision with recorded reasoning;
it must not silently reinterpret confirmed Image Knowledge or historical
training output.

The 2026-08-19 `KM-04` completion gate satisfies that reconciliation for the
current shipped graph. It accounts for 13,967 live Tags and 32,295 valid
relationships, all reviewed identities and existence/merge/retirement
dispositions, and every active Allowed Details value path. Exact modifier
compositions remain distinct from independent image facts, broad Category Base
organization remains review-only, and ambiguous policy is retired or held
rather than inferred. Further fitness optimization for search, image
identification, training projection, and generation belongs to `KM-05` and
does not rewrite this canonical meaning layer.

A final identity disposition must propagate back into every live semantic
record that depended on it. A keep-separate result needs an active definition
and graph position rather than notes that still say the Tag is pending removal
or merge; an approved merge or retirement leaves its reviewed recovery record
outside live authority. Whole-vocabulary validation therefore rejects stale
lifecycle wording on live reviewed Tags in addition to checking canonical IDs,
tombstones, redirects, and relationship endpoints.

After that reconciliation, `KM-05` audits the whole completed vocabulary for
**consumer applicability**. Semantic truth remains the shared foundation, but
truth alone does not make a Tag or relationship equally useful for search and
organization, image-identification suggestions, maximal Image Knowledge,
training projection, generation prompt planning, and compatibility resolution.
A broad identity can be valuable for discovery while redundant in one training
profile; a reviewed modifier can explain or reconstruct a compound without
establishing the detached value as an image fact; and a contextual community
term can remain searchable and import-compatible without being visually
inferable. The audit therefore evaluates whether applicability belongs on a
Tag, relationship, projection rule, or another reviewed policy and recommends
separate implementation work rather than silently changing the current graph.
It may flag aliases, merges, retirement candidates, ambiguous records, or
over-broad expansion paths, but it cannot delete identities, rewrite confirmed
Image Knowledge, or mutate historical projections. Conditional training utility
and observed generation utility remain the separately evidenced `TRN-02` and
`GEN-07` authorities rather than becoming one universal quality score.

The completed 2026-08-19 `KM-05` audit chooses a separate layered
consumer-applicability policy rather than copying eligibility booleans onto Tags
or semantic relationships. Exact relationship and exact Tag exceptions override
relationship-kind defaults, followed by each consumer's fail-closed default.
Training and generation profiles may narrow those semantic-safety decisions for
one goal/model, but cannot turn organization-only Category Base,
composition-only modifier values, or compatibility-only historical terms into
image facts. `KM-06` implements that policy as forward-compatible default and
user records with explicit condition context, terminal disabled/unreviewed
handling, O(1) subject indexes, and a complete explanation path. Its first
consumer slice suppresses Category Base from image-identification suggestions,
keeps Usually Related review-only, and adds separately opt-in explained Tag
Encyclopedia relationship discovery without changing the graph. See
[the dated decision memo](KM05_CONSUMER_APPLICABILITY_AUDIT_2026-08-19.md).

The exact `bug → animal` and `insect → animal` relationships illustrate this
boundary (`BUG-170`): keep their reviewed taxonomy and search applicability,
but exclude image-identification traversal so neither direct nor transitive
paths manufacture generic `animal` as an additional image fact. Already-
confirmed broad facts remain intact, and deliberate user policy overrides keep
their existing precedence.

Completeness may identify a missing, reviewed, separately meaningful
association as a concrete review opportunity, but it must not reward unbounded
implication expansion or penalize an image for retaining valid broad and
specific facts together. Caption concision and redundancy remain training-
utility/projection concerns, not completeness deductions.

## System Knowledge

System Knowledge is CollectiGen's reusable vocabulary and reasoning layer. It includes canonical tags and aliases, semantic categories, characters, series/IP, outfits, tag associations, implications, conflicts, rules, safety classifications, provenance, and reviewed defaults or user additions.

Tags need a semantic category and may also have an independent safety classification and ordering priority. These fields are not conflated: content sensitivity can hide or exclude content under a user-selected policy, but it never moves an action, body feature, outfit, or other semantic fact into the rating ordering group.

One stable reviewed tag category may be designated as the value authority for a
reusable modifier group. Reusable concepts then declare which groups they
accept, while the modifier registry owns one explicit descending group priority,
so recognition and display
normalize compatible forms deterministically—for example `{color} bangs` and
`{color} {material} shirt`—even when source words arrive in another order. A
concept association and its allowed modifiers are reusable System Knowledge;
they do not create an operational merge rule, invent a vocabulary target, or
confirm any modifier on an image. Exact reviewed concepts and patterns may
provide a high-confidence category and generic parent, while lexical-family
consensus stays review-only.

`SYSK-01` makes category policy the automatic default. Every category resolves to one output group and baseline numeric priority; child categories inherit from their parent. A reviewed tag-level override is available for exceptional cases, but ordinary tags require no per-tag setup. The deterministic hierarchy and baseline values are:

| Order | Output group | Category baseline |
| ---: | --- | ---: |
| 1 | Rating | 900 |
| 2 | Image style | 800 |
| 3 | Subject count | 700 |
| 4 | Specific character and series/IP identity | 600 |
| 5 | Subject traits | 500 |
| 6 | Outfit | 400 |
| 7 | Action | 300 |
| 8 | Scene | 200 |
| 9 | Other tags | 100 |

The group hierarchy is authoritative; the numeric value orders tags within the same group. Higher numbers appear first. The spaced baselines leave room for reviewed refinements and future groups without renumbering every existing category. A new child category inherits automatically. A new top-level category safely starts at Other / 100 and remains a visible health-review item until its semantic output group is reviewed.

Ordering resolves in this sequence:

1. canonicalize known aliases to the preferred System Knowledge tag and collapse duplicates;
2. use the reviewed tag override, otherwise the category or nearest parent-category policy;
3. order by the nine groups above;
4. within each group, sort by descending numeric priority and then alphabetically by normalized canonical display;
5. use stable canonical ID as the final tie-break, with subject slot consulted only when otherwise identical facts from multiple subjects still tie;
6. append plain-language description units after every structured tag.

This means end users never have to hand-order equal-priority tags: after category and reviewed priority have done their work, the remaining tags are alphabetized automatically. Multiple-subject facts participate in the same deterministic rule without losing their canonical identity or subject ownership in the authoritative JSON record.

Export profiles may disable System Knowledge ordering or alias canonicalization for a deliberately source-preserving target, but the normal application profile enables both. Schema-v3 through schema-v6 tag stores migrate in memory to System Knowledge schema v7: every legacy tag receives its category baseline without being falsely marked as individually reviewed, the tag-level removed-default tombstone collection defaults to empty when absent, and older ID-only tombstones remain recoverable only from a verified current default or recovery snapshot. Reviewed category and tag overrides, knowledge packs, promotions, removals, restoration, and upgrade synchronization preserve local authority.

Priority ordering is applied whenever a TXT projection is written: universal image-data editing, Ingest, Dataset tag review, manual tag edits, Review Center question decisions, automation application/restore, metadata/caption preparation, reconciliation, and separate dataset caption export all use the same renderer. A TXT file with the correct facts in stale order receives a low two-point Projection Health deduction, never an AI-confidence penalty. Reconciliation reports an order-only difference and the Dataset provides a backed-up, verified **Update caption order** batch action. The broader selected- or one-image **Sync confirmed data…** action previews TXT and embedded Metadata separately, runs in the background with safe cancellation, and uses the same stale guards, backups, read-back, and recovery. Ingest offers those same targets inside its previewed completion step before a reviewed move; **Refresh Metadata** remains the opposite inward evidence operation.

The Knowledge workspace exposes effective category policy, reviewed per-tag overrides, provenance, alias collisions, relationships, collection evidence, and health state. It presents automatic merge relationships and diagnostic conflicts as read-only reusable knowledge and hands operational creation, editing, preview, application, and recovery to the single Rules & Automation workspace. Tag search scans the indexed in-memory row cache but materializes at most 1,000 matching Qt rows until search/category/group filters narrow the result. Categories render as the existing stable-ID parent/child tree with direct and descendant counts; filtering keeps ancestor context and advanced caption ordering stays behind progressive disclosure. Deliberately changing a tag/category ordering control records that ordering as reviewed automatically, while an untouched save does not create review evidence. The completed scale check ordered 20,000 tags in about 0.04 seconds and the 10,929-tag workspace passed the full 1080p visual matrix without a reported layout issue.

System Knowledge is tag-centered, not tag-only. A real SDXL Tag record is the
primary stable node for reusable prompt vocabulary; base/broader relationships,
implications, conflicts, category membership, ordering, safety, examples, and
linked character/outfit records refer to that node rather than duplicating its
name in another ordinary registry. Non-tag meanings retain their own types and
stable IDs: categories, Character Sources, provenance, notes, internal abstract
pattern classes, modifier fragments that are not real unambiguous tags, and
per-image assignments/facts are linked to tags where useful but are never
manufactured into SDXL Tags merely to simplify presentation. Shared chips may
render these different atomic values, but their text, accessibility description,
and storage preserve the type distinction.

Known characters and outfits use one shared collection model. The typed record
owns a reusable collection of component SDXL Tags, descriptions, appearance or
style knowledge, source/provenance, and stable relationships. A reviewed
Character Identity or Character Outfit SDXL Tag is linked through layered
canonical `entity_tag` authority as the collection's named representative and
Tag Details entry point; `knowledge_tag` remains its synchronized old-reader
projection. The representative is not copied into the component list and component
`sdxl_tags` are never treated as aliases for the representative. An outfit may
remain an unnamed collection while it is being authored or when no dedicated
vocabulary Tag exists. New linked collection creation rejects a representative
name or alias added as a component; an existing local legacy duplicate is
preserved on unrelated edits until deliberately reviewed. Layered canonical
Character Source, Associated Character, and Version Of relationships drive
ordinary reads; `series_id`, `outfit.character_ids`, `base_character_id`, and
variation type remain synchronized old-reader projections and compatibility
fallback only when no canonical record represents that source. Other Appearance
and Species / Trait exist only as reviewed canonical relationships. Their
owner-scoped suggestions never confirm a fact about an image, and observed
character tendencies remain evidence rather than Species / Trait authority.

### Planned related sources and qualified character names

`KM-07` extends the current character relationships with distinct franchise,
work, world and unspecified source records and reviewed source-to-source
relationships. It reuses canonical Other Appearance for additional works and
preserves primary Character Source compatibility. An existing primary source
is not automatically an original work. Source spelling, parenthetical
qualifiers, aliases, membership and sequel/adaptation relationships never
establish image-specific source facts or new character identities by themselves.
Keep one character across works, exact vocabulary/evidence intact, and source
selection separate from biography. New caption behavior must use confirmed
image facts with versioned historical-profile compatibility. The current
primary-only lookup, source-autofill and legacy assignment projection paths do
not yet satisfy this complete contract. See the
[assessment and relationship semantics](CHARACTER_SOURCE_RELATIONSHIPS.md).

### Category roles and collection identity

Category membership supplies the automatic tag role. The protected Character
Source, Character Identity, and Character Outfit categories carry explicit
semantic roles, compatible descendants inherit the nearest role, and the
stable role—not a display name or punctuation heuristic—drives creation,
pickers, bridges, image grouping, and validation. Protected role anchors cannot
be disabled, deleted, merged away, or reparented; harmless presentation changes
do not change their stable meaning. The protected **Alternate** child has the
explicit `ordinary` role barrier: it groups descriptive Tags for a character or
outfit that is significantly outside its usual presentation, so its members are
not character or outfit names despite its visual placement.

An optional category-to-tag **Default Base SDXL Tag** relation describes a
member family without collapsing its two record types. It can supply a reviewed
or review-suggested base/implication expectation for direct members, with an
explicit separate descendant scope. Derived expectations are computed from the
stable category and tag IDs instead of copied into every tag record; the anchor
tag itself is exempt, explicit compatible tag relationships remain intact, and
conflicts are review findings. The relation is semantic evidence for family and
deduplication review, not authority to merge a category with a tag or fuzzily
deduplicate two tag IDs.

The reviewed shipped-default audit is deterministic and report-first. Its
2026-07-19 approved subset scanned 10,865 community records, enriched 31 exact
records, added the missing generic `bangs` foundation concept, corrected the
directly observed lighting family, and attached obvious generic relations. It
left 423 unresolved lexical-family category candidates unapplied and did not
read or write user library data. Upgrade synchronization can enrich an
unreviewed local field from those shipped records, but an existing local choice
continues to win.

Character vocabulary intake uses the same tag-rooted stable-ID bridge as the
rest of System Knowledge, not a startup-only name heuristic. An exact typed
character preferred name or declared alias can propose its one compatible
Character Identity Tag. A short name can do so only when it is unique within one
exact reviewed Character Source. The proposal preselects category and canonical
target but remains **Decide Later** until a person chooses the durable outcome;
it never confirms an image fact. Additional balanced qualifier groups preserve
the exact observed spelling and enter Uncategorized relationship review rather
than preselecting Character Outfit or becoming an alias of the base identity.
Parentheses alone, source ambiguity, missing or conflicting stable links, and
ordinary non-character phrases provide no automatic target. The reviewed
shipped composite manifest classifies 8 exact named outfit collections and
retains 18 exact Character Identity variations—8 ascensions, 8 class variants,
and 2 forms—with explicit broader-character relationships. That manifest, not
lexical shape, supplies the role decision.

### Layered defaults and portable overrides

`KM-04` extends System Knowledge into a complete suggested-default layer with field-level user overrides. The same contract applies to tags, aliases, categories, ordering, safety classifications, implications, conflicts, exclusions, merge/specificity rules, characters, series/IP, outfits, associations, collections, and future typed knowledge records. A default remains usable without setup; customization records only the changed fields or a reviewed disabled-default decision. Restoring a field or record clears that override so the current shipped default shows through, including improvements delivered by later releases.

Knowledge Packs must carry additions, reviewed overrides, disabled-default decisions, stable IDs, source/provenance, schema version, dependencies, the fingerprint/version of the default they were based on, and a declared content-rating boundary. Packs are installed as immutable, versioned layers that can be enabled or disabled without deleting the cached pack or destructively copying its records into user authority. Shipped defaults form the bottom layer, enabled packs have an explicit deterministic priority, and user-created additions, overrides, and tombstones remain the top authority. A local override that refers to a disabled pack remains preserved and visibly inactive or dependency-limited rather than being erased. Install and activation use a preview: additions, changed fields, rule effects, exact deduplication, collisions, missing dependencies, priority effects, base-version drift, and content-rating consequences are shown before applying. Stable IDs, exact canonical names, and declared aliases may deduplicate automatically; fuzzy names, conflicting identities, or meaning-level similarities require review and never merge automatically. The existing per-tag `content_sensitivity` record remains authoritative for reusable tag classification: it carries minimum rating, content flags, review status/confidence, and provenance. Pack inspection derives the strongest reviewed rating and unclassified-record count from those records, compares that result with the manifest declaration, and displays both. A missing or invalid declaration, a declaration weaker than a reviewed contained tag, or any unclassified record in a purported general-only pack is treated conservatively and requires deliberate review; it never silently broadens the user's enabled content level. Users remain free to create, import, and share their own local packs at any declared content level with the same manifest, preview, content-safety, provenance, and local-authority protections. Local authority is never silently replaced, and the generic versioned patch envelope must allow future System Knowledge record types without redesigning the pack format. A hosted/community pack marketplace, automatic remote pack discovery, and splitting the current official default into separately acquired content-rating tiers are not part of `KM-04`; they require separate demonstrated distribution demand and acceptance criteria.

Specificity and conflict behavior follows the same layering. Under `IMGK-05`, a
reviewed rule may project `shirt + blue shirt` as only `blue shirt` for one
caption profile, but both separately meaningful valid facts remain confirmed
Image Knowledge. The rule retains an explanation, supports preview, is
disableable or overridable by the user, restores to the shipped default, and
travels in a Knowledge Pack when the user chooses to share it. Mutual-exclusion
rules remain ownership-aware: `long hair + short hair` and incompatible specific
animal-ear species such as `wolf ears + fox ears` conflict for one character,
remain ambiguous review evidence when ownership is unknown, and may be valid
when separate characters own the traits. A conflict is one canonical,
bidirectional stable-ID rule family rather than duplicated directional links on
each member tag. Structured **Allow when** conditions may narrow that family by
owner separation, explicit exception tags, or bounded subject-count evidence
with defined Any/All semantics. Subject count alone never proves ownership:
`blue hair + red hair` on a multi-subject image remains ambiguous until the
traits have different owners, while `two-tone hair` or `multicolored hair` may
explicitly allow the combination for one owner. For unassigned `same_character` conflict values, the versioned per-rule
`subject_matching` payload exposes exact normalized literal Tag names in three
lists: any single-subject clue, exactly one single-count clue, and multiple-
subject blockers. Blockers and two or more count clues take precedence. Absent
payloads retain the legacy defaults; malformed or unsupported payloads fail
validation rather than being silently replaced. Changing these lists affects
only definite versus ambiguous fallback classification, never explicit owner
assignments, conflict suppression, or another rule. These literal-name clues
are distinct from stable-ID contrary members and reviewed exception Tags.
The separate numeric subject-count exception continues to interpret confirmed
count evidence through the existing evaluator. `image`, `same_character`,
`same_object`, and `same_context` matching remain defined engine behaviors;
there is no independently editable global scope registry. Reviewed per-image
exceptions suppress repeated false positives without weakening the reusable rule. Review
groups a family across matching images, explains definite versus
ownership-uncertain matches, and offers only common page-wide resolutions;
otherwise it hands each image to the universal editor. Applying a deterministic
projection rule may write recoverable TXT or an export package through
Automation, but it never saves a reduced confirmed-fact set back into the image
sidecar. Rules requiring judgment never enter an automatic projection path.

Undo data remains separate from authoritative image facts. `AUT-01` introduces one append-only operation journal for automation, tag edits, and file moves with transaction IDs, content-addressed before/after snapshots, reasons, status, restart-safe resume/undo, and bounded retention cleanup. Legacy automation checkpoints are imported when encountered, while exact reconciliation/migration/merge recovery manifests remain linked compatibility artifacts for their specialized rollback procedures. A `.tags.json` record carries only the latest relevant transaction ID and concise provenance, never an embedded undo log. This keeps portable image records compact while allowing cross-image recovery, pruning, and integrity checks.

`KM-03` provides the local discovery loop: existing vocabulary, reviewed System Knowledge relationships, imported attributed evidence, and explicit cached `SRC-01` observations can propose new tags, Character Sources, characters, outfits, aliases, relationships, and rules. It does not crawl public providers or require connectivity. Evidence remains attributed, uncertain candidates go to Review Center, and approved reusable facts enter the layered System Knowledge store. A reviewed decision deterministically invalidates and reranks only related pending suggestions; similarity, community frequency, lexical shape, and prior reviewer choices may order review but never become semantic authority or unattended behavior. `OFF-01` preserves the complete local loop and any explicitly cached lookup observations with their source, source version, retrieval time, and current/stale status. This discovery flow does not create a competing per-image editor, require an image-library rescan for System Knowledge reranking, convert source popularity into a confirmed fact about a particular image, or become a startup/runtime network dependency. `SRC-02` is reviewed but not planned as a standalone framework until a second provider is approved.

Review decisions that change more than one saved registry use one exact-scope
transaction. Related SDXL Tag groups preserve unchecked names in their current
pending question, while cleanup-rule disablement binds the complete current set
of matching questions. Both paths fingerprint their inputs, back up every
participating file, write canonical projection-free System Knowledge, read all
results back semantically, and restore the complete prior state after any
failure. They never change Image Knowledge, TXT, Metadata, or image bytes.

An accepted ordinary SDXL Tag meaning decision invalidates only pending meaning
questions sharing an exact normalized name, reviewed pattern/concept/parent
path, or the same bounded lexical-family anchor used by the suggestion engine.
The queue is scanned once; only those matched questions are recomputed and then
ranked deterministically by family, confidence, saved observation count, name,
and stable task ID. A formerly grouped question that no longer has one shared
interpretation becomes an individual-review hold. The rerank is saved inside
the same recovery transaction as the reviewed decision, does not scan image
records, and cannot resolve or promote another question.

For character/outfit collection discovery, a reviewed representative Tag may
select indexed images that explicitly contain that stable Tag. Co-occurring
apparel, appearance, and style Tags are ranked as candidate collection members
with sample/observation counts, rate, lift, confidence, provenance, and example
images. Character-wide appearance evidence and outfit-specific clothing or
appearance evidence remain separate. Candidates never become reusable truth or
per-image facts without review; accepted members enter the exact layered typed
collection, while rejections remain durable and suppress repeated proposals.
The historical compiler-only `character.tag_associations` summaries are
advisory evidence and do not satisfy this interactive `KM-03` workflow.

### Roadmap traceability

| Requirement | Roadmap owner |
| --- | --- |
| Category-owned defaults, aliases, deterministic priority/alphabetical ordering, migration, all caption-write boundaries, stale-order health, batch repair | `SYSK-01` |
| Goal- and dataset-aware investigation of concise training-tag utility, kept separate from completeness, confidence, authority, and caption ordering | `TRN-02`, informed by `CONF-01`, `IMGK-04`, `SYSK-01`, and `TRN-01` |
| Knowledge navigation/search/health/provenance/duplicate prevention and tens-of-thousands-of-tags behavior without a second image editor | `KUX-01`, ongoing `PERF-01` |
| Local reviewed discovery of tags, characters, Character Sources, outfits, relationships, and rules, plus explicit non-authoritative Civitai model lookup | `KM-03`, `SRC-01` |
| Complete suggested defaults, field-level user overrides, restore-to-current-default behavior, disabled defaults, and shareable Knowledge Packs | `KM-04`, `DATA-01` |
| Whole-vocabulary consumer-applicability audit across search, identification, maximal facts, training projections, generation planning, and compatibility resolution | `KM-05`, informed by `IMGK-05`, `TRN-02`, `GEN-07`, and `GEN-08` |
| First-scan JSON authority, explicit Metadata refresh, cached external observations, automatic transform/ignore rules, diagnostic conflicts, and durable automatic-AI run identities | `IMGK-03`, `DATA-01`, `PERF-01`, `UX-01` |
| Maximal valid confirmed facts, bounded missing-association suggestions, and goal-specific lossy tag projections without pruning Image Knowledge | `IMGK-05`, `AUT-04`, `TRN-01`, `TRN-02`, `DATA-01` |
| Legacy specificity/combination/global-ignore intent migration, ownership-aware conflicts, deterministic projection jobs, ambiguous review, and per-image exceptions | `IMGK-05`, `AUT-03`, `AUT-06` |
| Efficient cross-image undo and recovery outside authoritative image JSON | `AUT-01`, `DATA-01` |
| Complete local operation without connectivity, verified local AI/component packs, optional explicit remote lookup, and dated reusable source caches | `OFF-01`, `PKG-01`, `PKG-02`, `SRC-01`, `AI-01` |
| GitHub-published application updates, signed/hash-verified artifacts, channels, migrations, offline update, and rollback | `PKG-02` |
| Final clean-install/upgrade, integrity, performance, visual, packaging, and recovery proof | `QA-02` |

## Dependencies and boundaries

- `KNOW-01` defines the schema and authority contract before storage changes.
- `IMGK-01` and `CONF-01` provide the data model consumed by Review Center, Dataset, Ingest, and shared gallery confidence indicators.
- `IMGK-02` owns reconciliation and synchronization; generator adapters own parsing individual generator formats.
- `SYSK-01` owns reusable priority semantics; export profiles own which approved ordering and fields are emitted for a target.
- `KUX-01` owns the System Knowledge workspace audit; the universal image-data editor remains the per-image editing surface.
- Community adapters may propose System Knowledge evidence, but only reviewed reusable facts become defaults.

## Authoritative Image Knowledge schema (v6)

| Field | Meaning and authority | Migration/forward-compatibility rule |
| --- | --- | --- |
| `schema_version`, `image` | Format boundary and image name. | Readers upgrade v1-v5 in memory. A future higher version remains higher when rewritten. |
| `global`, `scene`, `characters`, `objects`, `sdxl_tags`, `uncategorized`, `custom_groups`, `visual_style.style_tags` | Main Scene organized confirmed-present assertions. An `objects` record is one per-image owner with a stable assignment ID, display slot, exact reviewed identity tag ID/display snapshot, and object-owned tags; it is not a reusable object database. `all_structured_tags()` deliberately includes export-excluded facts because they remain true. | Existing grouped and flat tags retain order. Unknown group names and object fields survive. Schema v4 adds an empty `objects` collection to older records without guessing owners. |
| `contexts` | Schema-v6 stable secondary image contexts. Each record has a stable per-image ID, one reviewed Seen Through / Reflected In / Shown On Screen / Depicted In Picture kind, a concise label, optional owning Main Scene Tag or object assignment, and its exact confirmed Tags. One fact can occupy only Main Scene or one secondary context. | Older records gain an empty list without inferred context. Unknown nested fields survive. Moving a fact is a staged universal-editor edit with Undo and stale-save recovery; it does not copy the fact or write TXT/Metadata. The owning Tag must retain its stable System Knowledge ID and remain in Main Scene; a missing object owner blocks save. Search sees every context fact, while conflict and related-Tag consumers keep the exact context partition. |
| `tag_identities` | Schema-v5 normalized confirmed-value to stable System Knowledge tag-ID links. Every confirmed SDXL Tag must resolve to exactly one live reusable identity; the visible value remains an exact image-fact spelling snapshot. | Older records load with an empty map and require reviewed reconciliation before their confirmed values can be saved as identity-complete. Canonical/alias matches reuse the live ID, genuinely new reviewed values create one uncategorized record in a separate verified System Knowledge transaction, and collisions, active incoming-evidence ignores, tombstones, or missing stored IDs stop. Removing a confirmed fact prunes only its stale link. |
| `confirmed_absent` | Reviewed assertions that a tag does not describe the image. | New in v3. It is never inferred from a missing tag, an export profile, or an undecided model observation. A present/absent intersection is a blocking contradiction. |
| `export_excluded` | Confirmed-present facts omitted from a training projection. | Legacy v2 `excluded` loads here. The in-memory `excluded` alias remains temporarily for existing editors, but v3 writes only the unambiguous key. |
| `plain_language` | Ordered description units. | TXT renders them after every tag. Multiple useful sentences round-trip as separate units. |
| `review_status`, `source`, `ai_evidence` | Review state, imported evidence, exact external TXT/Metadata fields, typed/ambiguous candidate findings, and per-observation decisions. | Rejected or invalidly typed evidence remains evidence history; it is not silently promoted, reclassified, or converted to `confirmed_absent`. AI `kind` must agree with the populated tag or description field before any consumer can use it. |
| `generation_records` | Parsed generator-neutral settings, typed resource references, ordered generation stages and durable inputs, per-setting adapter results, generator-specific extras, and the exact `raw` value. | `raw` is not stripped or normalized. Unknown record/resource/stage/input/result fields and adapter extras survive. Parsing and loss-aware target translation remain centralized in `generation_metadata.py`; these are nested schema-v3 values, not another per-image authority. |
| `standard_metadata` | Last verified standard facts such as dimensions, type, color/profile information, orientation, and software fields. | Refreshed only after a successful metadata read-back. |
| `file_identity` | Verified image fingerprint (existence, size, modification time, SHA-256). | Updated after a verified embedded write; it is a synchronization identity, not a portable user identity. |
| `projection_state` | Per-projection knowledge fingerprint, resulting file fingerprint, verification time, status, and—for TXT—the app writer/format identity, exact typed segments, and content hash. | Freshness requires the stored knowledge and file fingerprints both to match current values. A matching app-owned TXT is interpreted from its recorded typed segments; a changed file returns to external-evidence classification. |
| unknown fields | Data from future producers at the image, character, object, context, visual-style, AI-evidence, and generation-record levels. | Loaded into compatibility storage and merged back before known fields, so known canonical values win without dropping future data. |

Schema ownership is intentionally narrow: `annotation.py` owns serialization, `ImageRecord` owns authoritative loading and atomic JSON/TXT writes, `ExportProfile` owns the lossy TXT rendering policy, and the reconciliation service owns transactional projections. UI pages and automation services mutate the in-memory annotation and call those owners; they do not define competing schemas.

On startup, the visible application opens before its remembered library is restored. The background scan checks only per-image `.tags.json` sidecars whose changed signature or missing completion checkpoint requires inspection. Valid v1-v5 records are upgraded automatically to v6 with an exact backup, stale-file guard, semantic read-back check, per-file automatic recovery, and a durable completion checkpoint. The additive upgrade creates an empty context list and, for pre-v5 records, an empty identity map; it does not create System Knowledge, infer identity, or guess context. Later unchanged scans trust the completed local checkpoint instead of reopening that authoritative sidecar. Reviewed identity reconciliation remains a separate explicit step. Invalid, concurrently changed, or future-version records are left untouched and included in the end-of-scan issue count. Unrelated JSON files are never inspected or modified.

The rebuildable dataset cache has its own schema v8. It retains schema-v6's
stable context-scope marker beside each context fact while preserving the normal
confirmed Image Knowledge source label, and adds one exact current-rule result
per image. That disposable row carries actionable candidates, projection and
diagnostic matches, the authority SHA-256, image/sidecar signatures, rule
fingerprint, and result digest beside the independently versioned completion
checkpoint. Schema v8 also adds complete stable Tag and reviewed-relationship
dependency rows, including reviewed character-derived roots, used only to
select affected images for proactive refresh. A
missing completion sentinel rejects exact targeting and requests the safe broad
path. Search still uses the complete flattened fact view, but diagnostic
conflict and rule-result queries reconstruct their state from the cache instead
of synchronously reopening or rewriting thousands of authoritative sidecars. A
schema-v6 saved view is retained while its missing rule rows rematerialize; older
incompatible cache data is discarded. Cache data is never copied back into
Image Knowledge.

## Per-image reader and writer audit

C10's [resolution workflow](RESOLUTION_WORKFLOW.md) adds a rebuildable
dimension/policy cache without changing source Image Knowledge. Its shared
derivative store writes new protected versions only: exact source family,
verified resized pixels, linked TXT/JSON, portable parent SHA-256 and ordered
recipe/model identity. Raw generator text, unknown knowledge fields and source
facts are preserved; stale file/projection/standard-metadata checks are cleared
for the new version. AI-created detail is explicitly unreviewed. Exact original
bytes and external XMP remain in the protected family. Neither resolution status
nor a successful resize confirms technical quality or per-image facts.

| Path | Reads | Writes | Authority and safety result |
| --- | --- | --- | --- |
| `core/image_record.py` | `.tags.json`, or TXT only when no JSON exists | Atomic `.tags.json` and canonical TXT replacement | Sole ordinary authoritative record gateway. TXT never overwrites existing JSON implicitly. |
| `core/caption_import.py`, `core/export_profile.py`, `core/typed_boundary.py` | External/app-owned mixed TXT and current annotation authority | Deterministic typed projection plus tags-first TXT text | The renderer returns typed segments before joining. Explicit projection format v5 may include context facts and an audited relationship description; formats v1-v4 remain context-unaware and byte-compatible. Matching app output uses its recorded identity; changed/external text retains exact raw content and separates tags, prose, and ambiguity. Historical suspicion is reported without reclassification. |
| `core/source_inspection.py` | JSON, exact TXT bytes decoded as UTF-8, embedded typed/raw fields | None | Produces review evidence; JSON is labeled separately from import sources. It retains raw TXT, raw generator fields, raw Metadata tag/description fields, ambiguity, type warnings, and standard facts in the report. |
| `core/metadata_sync.py` | XMP/IPTC/EXIF/PNG tag, description, generator, and standard fields | XMP Subject and Description only | Keeps tag fields and description fields separate, surfaces sentence-like tag-field content or strongly tag-marked description content without promotion, reads exact generator payload values, and delegates safe synchronization to reconciliation. It never clears all metadata or rewrites Parameters, Comment, Prompt, or Workflow. |
| `core/image_knowledge_reconciliation.py` | JSON authority plus current TXT/image fingerprints and embedded fields | Previewed TXT/XMP projections, v3 projection state, recovery manifests | Rejects stale previews and present/absent contradictions; backs up every affected file; compares and verifies only the managed XMP Subject/Description while preserving other embedded tag fields as external evidence; verifies sidecar state and unchanged raw generator fields; automatically restores on failure. Supports selective targets, cancellation, and resumable per-image batches. |
| `core/image_schema_migration.py` | Per-image `.tags.json` schema header and full legacy sidecar only when a changed signature or missing checkpoint requires it | Atomic v6 schema-only sidecar upgrade plus `.tagmanager-backups/schema-v6_*` recovery manifest | Startup-only migration owner. It preserves unknown fields and raw generator data, rejects stale files, verifies the loaded semantic record after writing, checkpoints each success, and never scans or changes unrelated JSON. It does not create or choose confirmed-tag identities or contexts. |
| `core/image_knowledge_completeness.py`, `core/image_knowledge_health.py`, `core/training_readiness.py` | Authoritative JSON facts and evidence decisions; optional TXT/embedded-output state and fingerprints | None | Computes Image Knowledge completeness separately from exact-profile Training Export Health and managed-field Metadata Backup Health. AI probability and automation safety are inputs to other systems, never score components here. |
| `core/image_workflow_state.py`, `core/library_move_plan.py` | Current completeness/readiness, authoritative records, routing profile, projection previews, and the saved library naming policy | None | Supplies one cached card/filter/inspector/move state and a no-write destination/projection plan. Readiness never comes from border color; fallback routes, full-hash family targets, exact duplicates, conflicting families, and stale authority remain explicit. |
| `core/ingest_import.py`, `core/verified_transfer.py`, `core/edit_service.py` | Selected external image paths, complete adjacent image-family members, named storage roles, file signatures, and verified hashes | Journaled no-overwrite family copy or move with contextual verified Undo | Add Images plans duplicate, collision, unsupported, subfolder, space, and privacy outcomes without changing Image Knowledge. Move to Library and Reorganize freeze one exact organization scope; they do not apply the external-content-write backup policy or rewrite TXT/Metadata. Same-volume moves use no-replace rename. Other moves copy every recognized family member, verify hash/read-back, and remove each source only after the destination is durable; stale guards, rollback, the move journal, restart recovery, and Undo remain active. Named-library hash movement applies the full image SHA-256 stem to every recognized family member, refuses duplicate/conflicting authority, rechecks the digest before mutation, and journals original/resulting names for recovery and Undo. Copy preserves its original. Neither path promotes evidence as an import side effect. |
| `core/batch_preparation.py` | JSON/TXT/metadata evidence | Rule-neutral attributed observations in authoritative JSON; current-rule actionable results in SQLite; optional TXT/metadata projections remain explicit exports | New TXT and embedded tag/description observations are compared with confirmed facts and explicit per-image decisions without applying mutable System Knowledge or Automation policy to portable storage. The same centralized evaluator applies current evidence-ignore, projection, and diagnostic rules to a disposable record for the local cache. Neither path silently promotes evidence. Parsed generator records, exact raw payloads, provenance, and standard image facts remain in JSON. |
| `core/dataset_manager.py`, `core/dataset_index.py`, `core/dataset_scope.py`, `core/query_engine.py` | Paths, file signatures, confirmed typed tag views, portable observations, current rule/System Knowledge fingerprint | SQLite cache only | Cache fingerprints image/TXT/JSON and never becomes Image Knowledge authority. Schema v7 stores exact authority-bound rule results and completion separately from the durable managed-job fingerprint; missing/corrupt/old rows fail closed, result and completion publish in one savepoint, and cancellation resumes from exact committed rows. Plain Language and ambiguous external fragments never enter the tag index or tag-query operators. Direct suffix checks are inventory probes, not schema readers. |
| `core/duplicate_finder.py`, `core/training_duplicate_evidence.py` | Current image bytes and pixels; read-only Image Knowledge completeness/provenance for comparison | Rebuildable per-machine SQLite fingerprints; separate atomic reviewed-distinct decisions; source-neutral diagnostic snapshots in training plan schema v5 | Byte equality, decoded-pixel equality, and perceptual candidates remain distinct evidence. Training reuse requires exact mapped identities, current algorithm and full inspected byte hashes; unavailable cache data remains unchecked. Snapshots cannot change inclusion, split roles or Image Knowledge. A distinct decision binds both stable identities and current content hashes, preserves unknown fields and a previous-file backup, and changes no image, sidecar, TXT, Metadata, or derivative lineage. |
| `core/dataset_export.py` | JSON through `ImageRecord` | Atomic captions in a separate output tree | Export profiles are deliberately lossy and never mutate source TXT or JSON. |
| `core/source_correction.py`, `core/metadata_source_correction.py` | One frozen image, exact live source field/value, Image Knowledge fingerprint, shared external-write decision, and optional protected backup root | One adjacent Training TXT field or one app-managed `XMP:Subject` / `XMP:Description` field; exact recovery manifest and journal entry | Source-only correction never changes Image Knowledge. A protected paired meaning may also remove the exact confirmed Tag/Description and record its typed per-image negative decision while preserving raw evidence. TXT prose is writable only as a structurally proven app-owned projection or a single whole-file description. Managed Metadata is rewritten on a same-format stage only after decoded pixels, unrelated fields, the exact target field, and Image Knowledge are verified; parsed aggregates, non-managed fields, and raw generator payloads are not targets. Paired apply/restore holds both authorities when either target is newer, preflights interrupted work before every Tag/Description preview, and rechecks the sidecar after source read-back before declaring completion. |
| `core/confirmed_tag_identity.py`, `core/image_fact_decisions.py`, `core/ai_interrogation.py`, `core/edit_service.py`, `core/automation_rules.py`, `core/image_questions.py` | JSON through `ImageRecord`; live System Knowledge for confirmation | Verified System Knowledge creation when explicitly needed, then JSON/TXT through `ImageRecord` | One alias-, collision-, ignore-, tombstone-, and stored-ID-aware boundary resolves every confirmed SDXL Tag before association. An archived removed identity hands off to the shared full-batch restoration transaction before a Tag-changing image operation resumes; ambiguous removed aliases remain blocked. A scoped character-slot assignment does not change confirmed Tags or their training projection, so it preserves any unrelated lifecycle blocker exactly for that repair workflow and writes only JSON. The shared decision layer distinguishes confirmed absence, per-image rejection, global incoming-evidence rejection, conflicts, and projection exclusions. AI suggestions retain raw observations and decisions separately; manual, automated, and question-driven edits share the same serializer. Existing automation checkpoints remain a separate recovery layer. |
| `core/character_reference.py`, `conflict_rules.py`, `evidence_resolver.py`, `folder_audit.py`, `image_attention.py`, `merge_review.py`, `merge_scan.py`, `destination_routing.py`, `organization.py`, `query_engine.py`, `content_sensitivity.py` | Confirmed JSON views, sometimes TXT/metadata evidence | None, except their explicit edit/review services | Consumers receive confirmed-present facts even when a training profile excludes them. |
| `qt_app/image_data_editor.py`, `ingest_page.py`, `dataset_page.py`, `review_page.py` | Shared core records/reports | Shared core writers | The universal editor and Ingest show exact embedded deltas before applying them. Exact manual entry or acceptance first resolves a live reusable identity and, for a genuinely new reviewed value, discloses and completes the independent verified System Knowledge transaction before staging or saving the image association. Existing identity gaps have a visible per-image repair review; blockers leave both authorities unchanged. The editor offers an explicit assignment when one confirmed or reviewable tag identifies a known character, directly discards findings through reversible per-image decisions, and provides focused selected-Tag removal, character identity correction and confirmed-Description clearing without deleting raw evidence. The footer has no blanket cross-type reset; Description clearing requires confirmation and supports native text Undo. Confirmed absence has a distinct staged reversal; Ingest/Dataset quick actions hand contradictory or conflicting additions to that editor rather than bypassing it. External evidence is never silently confirmed. Dataset displays component scores, deductions, the quickest corrective action, separate Image Knowledge/TXT Projection filters, and the shared confirmed-data synchronization entry point. Ingest and Dataset share one protected organization preview before calling the journaled file mover; Dataset Reorganize uses that same path. |
| `core/edit_service.py` problem/move services and Qt problem UI | Image plus `.txt`, `.tags.json`, `.xmp` file group | Moves/restores the group | Moving files never parses or changes schema. The outer organization protection set is separate from per-projection operation-local rollback and is linked to, rather than replacing, the existing move journal and stale-safe Undo. Problems-folder recovery remains outside the organization policy consumer. |

Managed XMP is an XML 1.0 portability projection, not a second exact-text
authority. Before preview and write, unsupported control characters become
deterministic portable characters only in XMP; the preview discloses the count,
and the writer sends Unicode, multiline, and long values through ExifTool's
UTF-8 argument stream rather than the Windows command line. Read-back verifies
that exact portable value, and authoritative Image Knowledge plus Training TXT
retain the original text unchanged.

No other module directly writes a per-image `.tags.json`. Direct `.tags.json`/TXT checks in Dataset, Ingest, content-safety, attention, and question scans only test existence or timestamps. System-level `tags.json`, character, category, rule, settings, task, promotion, and discovery files are separate registries and are not per-image sidecars.

## System Knowledge schema and ownership audit

| Store | Main fields | Reader/writer owner |
| --- | --- | --- |
| `tags.json` plus foundation/community/promoted layers and reviewed `tag_aliases.json` | canonical ID/display, semantic category, reviewed meaning/community-usage summary with provenance/review/freshness, private notes/properties, observation counts, independent content sensitivity, reviewed tag-order overrides, merge rules, removed-ID tombstones, full local removal archives/history, reviewed donor-to-survivor ID redirects, and separate exact alias compiler/recovery input; shipped Tag layers schema v5 contain no represented alias, semantic, reusable-modifier, or scoped-constraint projections, while mutable user schema v11 omits fully represented fields and preserves unrepresented local, legacy (including pre-order aliases), exceptional, unknown, or future values | `TagDatabase`, promotion and user-data migration services; layered canonical Other Name, Broader Tag, Also Means, Modifier Value, Allowed Details, and scoped-constraint relationships are runtime authority, while `tag_aliases.json` retains reviewed shipped alias input across lifecycle removal and one shared historical serializer reconstructs exact old-reader Tag fields only for Knowledge Packs, removal history, and recovery snapshots; `TagIdentityMergeService` owns duplicate-identity transactions across this store and canonical relationship endpoints; `CategoryWorkspaceSession` owns atomic Tag removal/restoration with related Category and relationship state |
| default and user `relationships.json` | versioned typed relationship kind, stable endpoints, direction/symmetry, scope, review and disabled state, layer/source, details, provenance, and forward-compatible fields; the central current-kind registry and checked authority matrix require an explicit writer/reader, lifecycle, Automation, projection, and adapter decision before a future kind becomes supported or portable | `RelationshipStore` and `RelationshipWorkspaceService`; reviewed subject-count constraints ship here instead of being created by Knowledge curation, `TagIdentityMergeService` owns endpoint remapping during duplicate identity transactions, and `CategoryWorkspaceSession` owns endpoint removal, historical retirement, and compatibility projection changes during explicit Tag removal; eleven current kinds reconstruct old-reader views only at explicit boundaries, while Usually Related, Modifier Role, Other Appearance, and Species / Trait remain canonical-only |
| default and user `consumer_policies.json` | schema/version, default or user layer, exact relationship/Tag/historical-term or relationship-kind selector, one of six consumer IDs, reviewed mode, conditions, disabled state, source/review time, explanation, and forward-compatible root/record/condition fields | `ConsumerPolicyStore` and `ConsumerPolicyResolver`; reviewed defaults compile from the accepted `KM-05` matrix and 16 compatibility-only identity dispositions, exact and user authority precedes kind defaults, invalid/newer authority fails closed, and schema-9 Knowledge Pack patches remap exact selectors under whole-pack preview/rollback/recovery without adding legacy Tag fields |
| `categories.json`, `patterns.json`, `concepts.json`, `modifiers.json`, `conflicts.json` | semantic hierarchy, optional reviewed category color, inherited output group/baseline priority, reusable patterns, priority-ordered implications/modifiers, and stable conflict-diagnostic presentation metadata; shipped Category schema v3 and user Category schema v6 omit represented Category Base fields, while shipped conflict-rule schema v3 omits flat Tag members because canonical relationships own both meanings and unrepresented legacy values remain compatibility input | category/pattern registries, knowledge engine, conflict engine; the default relationship compiler validates reviewed shipped Category Bases and every conflict-rule canonical relationship/scope, `CategoryRegistry` indexes canonical authority without rewriting Category records, `ConflictRuleEngine` resolves effective members from canonical scoped constraints and fails closed when unavailable, and explicit Knowledge Pack/removal-history serializers preserve their portable Tag compatibility form |
| `series.json`, `characters.json`, `outfits.json` | identities, aliases, default tags/descriptions, style relationships, and forward-compatible record details; shipped schemas 4/6/4 omit represented Entity Tag, Character Source, Associated Character, and Version Of projections, while an explicit differing local legacy value remains compatibility input until reviewed | `CharacterDatabase` and focused Knowledge editors own record fields; canonical default/user `relationships.json` owns representative Tags, source membership, outfit associations, and version/form links, with explicit old-reader adapters for Knowledge Packs and compatibility consumers |
| `automation_rules.json` | variables, merge/wildcard/combine rules, user overrides | automation repository and checkpointed engine |
| `discovered_tags.json`, review tasks, missing-tag exceptions | unreviewed vocabulary evidence and durable review decisions | discovery registry, review queue, exception store |
| promotion manifests/exclusions and knowledge packs | reviewed portability, provenance, exclusions, local override protection | promotion and pack services |

Character record compatibility is a view, not a second live authority. Default
and user relationship indexes are built once per collection; user canonical
records layer over defaults, and canonical presence suppresses matching stored
fields even when the relationship is disabled or awaiting review. A legacy
local projection that explicitly differs from the shipped default continues to
win until a focused reviewed writer promotes the decision. Export and pack
comparison materialize old-reader fields deliberately, while import retires
them again only after the corresponding canonical relationships have been
staged and validated. Shipped migration never rewrites a person's Character
stores.

Character Source, Character, and Outfit records publish as one recoverable
Character Knowledge revision. Base database saves and focused record edits hold
the shared Character transaction lock, stale-check the exact three record files
plus user relationship authority, back up every target before a durable pending
manifest, atomically replace the complete target set, and verify exact read-back
through a relationship-aware database load. A failure restores the exact prior
bundle, while startup recovery restores an interrupted pending revision before
any reader can observe it. Character Tag-link edits use the same lock around
their existing four-file transaction. Unknown root and record fields remain
forward-compatible; invalid collections, IDs, duplicates, or cross-entity
references fail closed rather than being partially accepted.

System Knowledge can canonicalize aliases for counting and ordering, but it cannot turn reusable evidence into a per-image confirmed assertion. Community/model intelligence supplies attributed evidence and never owns core taxonomy semantics. Safety classification remains independent of semantic category. Per-image correction remains exclusively in the universal image-data editor; Knowledge reference images link to that editor instead of creating a competing surface.

An explicit duplicate-tag merge is a System Knowledge identity transaction, not
an image edit or lexical inference. The user selects every participant, chooses
one live survivor, and resolves incompatible reviewed fields. Compatible
aliases, provenance, semantic relationships, category base references, and
typed Character Knowledge links move to that survivor. Effective typed
relationship Tag endpoints also remap to the survivor; immutable defaults gain
a user override, valid multi-member records deduplicate, and self-collapsed or
exactly duplicated records become disabled merge tombstones with their prior
endpoints and surviving relationship recorded. Overlap with different reviewed
details or conditions blocks for relationship review. Represented symmetric
constraints remain projection-free while their canonical endpoints are remapped
inside the same transaction. Donor records become
removed-ID tombstones with durable `merged_tag_ids` redirects, allowing existing
Image Knowledge v5 stable-ID links to resolve to the survivor without rewriting
the image record or its exact vocabulary snapshot. The transaction uses
stale-file guards, exact backups, atomic multi-file replacement, semantic
read-back verification, rollback, and restart recovery. Optional spelling
normalization inside Image Knowledge remains a separate reviewed `AUT-06`
correction job.

A reviewed shipped-default identity batch follows the same authority and
recovery guarantees without pretending that the current live layer still
contains each donor. Its versioned decision manifest names the exact donor and
survivor stable IDs; compilation temporarily retains those historical source
records, validates every endpoint and disposition, then emits donor tombstones,
durable `merged_tag_ids` redirects, and attributed donor-name
`identity_alias` records together with a relationship graph compiled against
the survivors. Promoted Tags and default relationships replace one another
under one backup/read-back/rollback manifest. A restored or field-modified donor
in user authority remains live and wins over the shipped tombstone. Existing
user or historical relationship files are not rewritten merely to modernize an
endpoint: their effective view follows the shipped redirect, and a relation
that thereby becomes a self-edge is disabled in memory while its stored
evidence remains intact. This default-layer migration never rewrites Image
Knowledge or its exact display snapshots.

Explicit reusable Tag removal is likewise a System Knowledge transaction, not
permission to rewrite Character or Image Knowledge. Effective default/user
relationship records remove the selected endpoint only when their remaining
typed structure is still valid. Collapsed records, directed records whose source
is removed, and exact semantic duplicates become disabled user-layer history
with stable IDs, prior endpoints, and removal provenance; ambiguous semantic
overlap blocks. Default relationship bytes remain immutable. Direct stable-ID
or exclusion links and reviewed name associations must be removed or revised
through Character Knowledge first, and confirmed Image Knowledge retains its
separate explicit all-images preview.

Restoration uses the same lifecycle boundary. One selected archived Tag expands
to its complete original removal batch; shipped records resolve the current
verified default while locally changed records use their full archived payload.
Live canonical or alias collisions, ambiguous archived aliases, missing
dependencies, changed related Tags or Categories, changed user relationships,
stale defaults, and invalid combined relationship graphs block before writing.
Tags, Categories, and user relationships stage and recover together, and the
archive records who restored it and when instead of erasing removal history.

The planned `AUT-07` dynamic tag builder may create reviewed reusable tag
records from stable literal anchors and typed wildcard/value sets. Its output is
System Knowledge with template, anchor, modifier, category, and operation
provenance; it is not Image Knowledge and cannot confirm the generated tag on an
image. Canonical names, aliases, stable IDs, and ignored/removed history are the
deduplication boundary, while category inference remains a visible proposal
based on a reviewed anchor rather than proof of semantic identity.
For generated families, a reviewed category base plus a typed modifier dimension
may identify or create one derived child category; the durable identity is the
parent category ID and modifier dimension, not the localized display label.
Moving existing exact template matches is a recoverable System Knowledge change
and never rewrites the images that currently use those tag identities.
A separately reviewed template-derived combination rule may replace compatible
component assertions within one owner/object scope with an existing canonical
tag that retains their union of typed modifiers. This is a recoverable Image
Knowledge automation decision, not System Knowledge deduplication: conflicting
modifier values, unresolved ownership, or a missing combined target cannot be
collapsed automatically, and exact raw evidence remains preserved.

## Representative baseline investigation

The proposed 15-tag/four-sentence target is appropriate for a typical single-character image and remains the general reference, but it is not a universal readiness gate. Forcing it onto simple subjects and product images rewards filler; using it for multi-subject or dense scenes can hide missing ownership and relationship detail. The implemented contextual targets are soft saturation points:

| Representative case | Useful unique tags | Useful sentences | Finding |
| --- | ---: | ---: | --- |
| Simple single subject | 8 | 2 | Enough for subject, key traits, action, setting, and style without synonyms. |
| Product/object | 10 | 2 | Identity, material, view, condition, setting, and lighting dominate; four sentences usually pad. |
| Landscape | 12 | 3 | Scene, weather/time, lighting, composition, and style need moderate breadth. |
| Single character | 15 | 4 | The proposed baseline fits identity, traits, outfit, pose/action, scene, and style. |
| Multiple subjects | 20 | 4 | Extra tags should express ownership and interaction, not repeat shared traits. |
| Complex/dense scene | 20 | 5 | More distinct relationships are useful; a raw count alone remains insufficient. |

Counts collapse normalized duplicates and known aliases. A prose unit counts only when it has enough distinct information-bearing words; repeated sentences and generic phrases such as “this is an image” do not increase the score. The baseline affects one bounded part of the authoritative-record component, so an otherwise coherent simple image is not declared wrong merely for having fewer than 15 tags or four sentences.

## Explainable completeness score

Confirmed-value type review resolves recognized character/source titles through
saved stable Tag identities (including reviewed merge redirects), then canonical
names/aliases when no saved identity exists. Title length/capitalization alone
does not override that authority; unresolved templates and ordinary malformed
confirmed prose remain reviewable. Findings retain their exact value and Tag or
Description kind through completeness, workflow, badges and editor navigation.
They deduct zero points but block workflow completion. Old aggregate
`typed_boundary_review` cache rows are rejected for bounded reassessment without
changing Image Knowledge or invalidating unaffected cached rows.

| Component | Maximum | What earns credit |
| --- | ---: | --- |
| Authoritative record | 70 | Readable JSON authority, contextual useful-tag coverage, semantic diversity, non-padded description coverage, and no internal present/absent contradiction |
| Review resolution | 30 | Resolved source/AI evidence decisions, explicit rating and supported asserted style relationships, and a recorded distinction between automated readiness and human review; anonymous subject ownership needs no public identity or legacy role |

Every issue records a component, numeric deduction, human explanation, and corrective action. The highest deduction becomes the “quickest corrective action.” A 99% AI observation does not add completeness points; it creates an unresolved-evidence issue until reviewed. Automation confidence likewise remains separate.

Completeness and card review state share one actionable-finding calculation,
including canonical aliases/stored Tag IDs, per-image negatives, exact
source/evidence deferrals and fingerprint-bound edited wording. Different
sources can resolve the same sentence through different decisions. A fresh
source snapshot replaces only observations from successfully read sources and
adds new typed findings; unavailable/unknown provenance remains reviewable.
The selected Dataset inspector uses that snapshot for both its card and Issues,
without changing raw evidence or confirmed facts. Workflow cache version 3
invalidates older computed results; no Image Knowledge migration is required.

“Complete” requires useful confirmed Tags, at least one useful confirmed Description, at least 70/100, and no high-severity integrity issue or unresolved blocking review. Empty, whitespace-only, and generic filler descriptions do not satisfy the existing useful-sentence check. Missing descriptions remain a medium completeness gap and show Partially Prepared, not a red integrity problem. Contextual tag/sentence targets remain soft; their full counts are not mandatory. Reassessment invalidates older cached completion without changing Image Knowledge or source evidence.

Missing useful Tags retain their high-severity completeness finding and block
completion, but the shared Ingest/Dataset card presents this ordinary content
gap as orange Incomplete rather than a red damaged-data problem. Simple older
red cache projections are adapted without rereading image authority; uncertain
or conflicting projections are reassessed. No confirmed facts or review claims
are added by this presentation change.

### Completeness is not universal training readiness

The completeness score answers one bounded question: whether the authoritative
confirmed Image Knowledge is sufficiently complete, internally consistent, and
has no actionable evidence or structural review work unresolved. This does not
claim that a person inspected the image. The
saved human-review status remains separate provenance, does not deduct
completeness points or block routine local organization by itself, and remains
available to stricter consumers such as external-sharing safety. It is not
statistical confidence and cannot by itself establish that
an image is valid or useful training data. Preserve these separate decisions:

1. **Image Knowledge completeness** evaluates confirmed facts and actionable
   unresolved fact/evidence work. Contextual targets remain soft saturation
   points and never become an independent hard gate.
2. **Selected-profile readiness** evaluates whether one exact image is eligible
   and produces a non-empty result under one named/versioned projection.
3. **Training Export Health** evaluates whether an optional materialized output
   is current, reproducible, readable, and verified; missing TXT does not make
   the underlying facts incomplete.
4. **Training goal/dataset readiness** evaluates the stated goal, target model,
   caption strategy, image selection, balance/diversity, duplication and
   correlation, resolution/crop suitability, and explainable technical-quality
   cautions across the dataset. This belongs to `TRN-01`, not the completeness
   score.

Typed AI scan coverage is another independent workflow-policy input. A selected
policy may request a missing or stale SDXL Tag or Plain Language run, but AI is
not mandatory authority: a manually reviewed record may be complete without it,
and a completed run does not prove factual, caption, image, or training quality.
Reserve confidence language for a named evidence or automation estimate with an
inspectable source and consequence. Resolved `BUG-136` makes the shared
workflow branches and labels honor these boundaries.

`IMGK-05` migrates the earlier composite presentation into three honest,
separately named states:

- **Image Knowledge completeness** covers the authoritative robust record,
  applicable fact/description coverage, confirmed-present/absent integrity, and
  unresolved evidence or missing-association review. It does not require an
  exported TXT or a writable Metadata container.
- **Training Export Health** is calculated for one exact projection profile and
  reports whether its TXT/export is current, reproducible, readable, and
  verified.
- **Metadata Backup Health** reports supported capacity, complete/partial/
  unavailable state, current fingerprints, and read-back verification for the
  portable confirmed-tag backup.

Existing score/history data remains readable through that transition. Missing,
stale, unsupported, or unwritable optional outputs may create their own
actionable health state but cannot lower Image Knowledge completeness or make a
robust image look factually incomplete.

The active bounded `IMGK-05` implementation now performs that split in the
shared core service. Image Knowledge completeness is normalized to 100 points
from only the authoritative-record and review-resolution components; internal
present/absent contradictions and unresolved source/AI evidence remain part of
that score, while TXT and Metadata conditions do not. **Training Export Health**
evaluates one exact profile ID/version/fingerprint and requires matching output,
profile snapshot, Image Knowledge fingerprint, content hash, and read-back
fingerprint for a current result. **Metadata Backup Health** reads only the
app-owned managed XMP Subject field when comparing the complete confirmed tag
set; other IPTC/EXIF/hierarchical keywords remain external evidence and cannot
falsely prove or fail the managed backup. Dataset presents the three states
separately, Ingest explains only the completeness deductions, and the cached
workflow state keeps its TXT-health identity separate from card readiness.
Built-in profiles advance to version 3 so schema-defined groups and
forward-compatible extra groups traverse deterministically before and after
save; restored version-1/version-2 snapshots retain their prior ordering
semantics and fingerprints.

## Reconciliation transaction

1. Read authoritative JSON and calculate a semantic knowledge fingerprint.
2. Read current TXT and, when available, the XMP backup fields, standard facts, and exact generator fields.
3. Produce exact add/remove differences. Block on JSON contradictions or unreadable targets.
4. Before apply, compare JSON/TXT/image SHA-256 fingerprints with the preview to reject external changes.
5. Create a timestamped recovery directory containing the original sidecar and every target that will change, plus a manifest describing files that did not previously exist.
6. Write selected targets. TXT replacement is atomic; embedded writes touch only XMP Subject and Description.
7. Read every written target back. Verify exact TXT text, the exact XMP embedded recovery copy of confirmed tags and descriptions, unchanged generator fields, and the saved projection state.
8. On any failure, restore all affected originals automatically. Successful manifests remain available for explicit recovery. Batch apply commits each image as its own verified unit, so cancellation leaves a clear resumable remainder.
