# Typed Knowledge and Tag relationship system contract

**Roadmap owners:** `KM-04`, `AUT-06`, and `AUT-07`
**Training validation:** `TRN-02`
**Status:** The `v0.62.0` foundation checkpoint is approved; the schema-v6
secondary image-context candidate is implemented for review, while remaining
migration application and consumer retirement are pending

This contract defines one understandable relationship system for reusable Tag
identity, meaning, compatibility, contextual use, and training-caption
projection. It extends the [Knowledge architecture](KNOWLEDGE_ARCHITECTURE.md),
[Automation workbench](AUTOMATION_WORKBENCH.md),
[Dynamic Tag builder](DYNAMIC_TAG_BUILDER.md), and shared
[UI and data design contract](UI_AND_DATA_DESIGN.md). `ROADMAP.md` remains the
only source of truth for priority, dependencies, and completion.

## Outcome and authority

System Knowledge owns reviewed reusable relationships. Image Knowledge owns the
facts confirmed for one image, including their character, object, or scene
context. A named, versioned training profile derives a selective caption from
those facts. No relationship editor or training projection may silently confirm,
remove, move, or rewrite an Image Knowledge fact.

The registry is entity-capable rather than Tag-only. Tags, alias text,
categories, modifier dimensions and values, Character Sources/properties and
works, characters, outfits, and future typed concepts keep their existing record
authorities while participating through typed stable endpoints. A relationship
never flattens a character, source, outfit, or species concept into a Tag merely
because the UI uses its linked Tag as the visible entry point.

Category membership answers only **where a Tag is organized**. It never proves
identity, meaning, implication, compatibility, ownership, context, or presence
on an image. A category may reference a reviewed base Tag or permitted modifier
dimensions, but consumers must follow the explicit typed relationship rather
than infer semantics from the category name or tree position.

## Relationship types

One canonical registry and resolver must expose these distinct meanings:

| Visible term | Internal role | Required behavior |
| --- | --- | --- |
| **Other Names** | Alias/identity | Resolves one spelling to one canonical stable Tag identity. Exact aliases may canonicalize automatically. |
| **Allowed Details** | Reusable modifier policy | Names reviewed dimensions that may specialize a base Tag, such as Color or Length. It does not assert any value on an image. |
| **Broader Tag** | Specificity parent | States that the source is a more specific form of the target in the same owner and context. |
| **Also Means** | Semantic entailment | States that the target is always true when the source is true under the declared scope/context requirements. |
| **Usually Related** | Advisory association | May produce an explained suggestion but never automatic confirmation, conflict, organization, or projection. |
| **Contrary Values** | Scoped constraint | States that values cannot describe the same owner in the same applicable context. Different owners or contexts remain valid. |
| **Context** | Per-image fact placement | States where a confirmed fact applies, such as the main scene, a character, an object, or a secondary depicted view. |
| **Character Source** | Character-to-source origin | Names the reviewed primary source shown in the ordinary character editor. |
| **Other Appearances** | Additional source association | Links a character or outfit to adaptations, sequels, crossovers, or other works without changing primary origin. |
| **Version Of** | Typed identity relationship | Links a reviewed alternate form/version to its base character without merging the distinct identity. |
| **Associated Characters** | Descriptive outfit association | Names characters commonly or canonically associated with an outfit; it never restricts who may wear it. |
| **Species / Traits** | Typed concept or Tag association | Relates a character or character-owned Tag to reviewed species knowledge under the declared owner scope. |

“Merge” remains reserved for duplicate identities and aliases. Reducing broad
and specific facts in a caption uses **Keep Most Specific** and never merges or
deletes their System Knowledge or Image Knowledge identities.

## Canonical record and resolver

The implementation must provide one relationship service used by identity
resolution, related-Tag suggestions, conflict evaluation, Tag editing,
Automation, search, organization, and training projection. It replaces direct
consumer interpretation of scattered `aliases`, `parent`, `implies`, per-Tag
`conflicts`, and separate conflict-family records.

Each canonical relationship retains:

- a stable relationship ID and version;
- a typed relationship kind;
- stable endpoint identities, with alias text retained only for an alias
  endpoint;
- direction or symmetric-family semantics;
- applicable owner kinds: image, character, object, or scene context;
- context propagation requirements;
- an optional stable modifier dimension and value/branch identity;
- single- or multi-valued behavior where applicable;
- structured conditions and defined Any/All behavior;
- default, pack, or user layer ownership plus disabled/tombstone state;
- provenance, review status, freshness, and explanation; and
- forward-compatible unknown fields.

### Typed endpoints and authority

Each endpoint declares its kind and stable value. Initial kinds are `tag`,
`alias_text`, `category`, `modifier_dimension`, `modifier_value`,
`character_source`, `character`, and `outfit`; `species_concept` is supported as
a forward-compatible kind when a reviewed reusable species entity is warranted.
The canonical per-Tag modifier decision uses a `category` endpoint for a
reusable-family role or the narrow `modifier_role_state:ordinary` endpoint for
an explicit reviewed ordinary outcome; that state is not a second vocabulary or
reverse-link store.
Until then, ordinary species and species-trait vocabulary remains stable Tag
endpoints with character scope. New endpoint kinds must be ignorable and
round-trip exact in older compatible readers.

The relationship registry owns links, not the records at their endpoints.
`TagDatabase` continues to own Tag identity and reviewed Tag fields;
`CharacterDatabase` continues to own Character Sources, characters, outfits,
their names, descriptions, tendencies, and compatibility data. The resolver may
present one joined view but cannot silently move fields between those stores.

The first cross-entity adapters expose existing reviewed bridges without behavior
change:

- Character Source, character, and outfit `knowledge_tag` links;
- character `series_id` as legacy **Character Source**;
- outfit `series_id` and `character_ids` as typed source and descriptive
  character associations; and
- reviewed character `tag_associations` without treating every observed Tag as
  identity or species authority.

Later migration may replace those compatibility fields only after a report shows
that typed links preserve every stable ID, alias, provenance field, override,
unknown field, and round trip. Ambiguous property/work, version/form, outfit, and
species cases remain unchanged and reviewable.

Validation rejects missing/self references, duplicate canonical relationships,
alias collisions, invalid symmetric/directional use, forbidden cycles,
implication/constraint contradictions, unknown dimensions, incompatible value
branches, and conditions that cannot be evaluated safely. Read and write paths
remain stale-guarded, backup-first, atomic, read-back verified, and recoverable.

The resolver returns both the effective result and a concise explanation path.
It must distinguish direct, inherited, derived, suggested, reviewed, disabled,
and blocked relationships. Bounds on depth, result count, and cycle traversal
apply everywhere, including large libraries and imported Knowledge Packs.

## Evaluation order

All consumers use the same deterministic sequence:

1. Resolve canonical identity and exact aliases.
2. Preserve the confirmed character, object, or scene context of each fact.
3. Resolve reviewed base, modifier, specificity, and entailment paths within
   their declared scope and context.
4. Separate compatible ancestor/descendant facts from contrary branches.
5. Evaluate contrary values only within the same owner and applicable context;
   unknown ownership remains an ambiguous review finding.
6. Produce bounded suggestions from advisory relationships without confirming
   them.
7. Let the selected training profile decide which valid facts to emit; never
   write the selective result back into Image Knowledge.

Category membership, lexical resemblance, shared words, community frequency,
AI confidence, and physical proximity in a list are not relationship evidence.

## Consumer applicability

The completed `KM-05` audit keeps semantic truth separate from conditional
consumer use. The `KM-06` layered policy resolver applies this precedence:
exact relationship, exact Tag usage decision, exact reviewed historical-term
decision at compatibility boundaries, relationship-kind default, then the
consumer's fail-closed default. Search, image-identification
suggestions, maximal Image Knowledge, training projection, generation prompt
planning, and import compatibility therefore receive explicit decisions rather
than assuming that one valid relationship is eligible everywhere.

Applicability is not a universal Tag score and is not copied onto all
relationship records. Training and generation may narrow a decision for one
goal, dataset, model, adapter, or prompt role, but cannot broaden an
organization-only, composition-only, advisory, or compatibility-only record
into an image fact. Default and user policy records preserve unknown fields,
condition on explicit owner/scope context, and return the selected stable policy
ID plus every missed or selected precedence step. Disabled, unreviewed,
conflicting, missing, unknown, or newer unsupported authority is terminal and
fails closed instead of falling through to a permissive broader default.

The first runtime consumer slice suppresses organization-only Category Base
from Related Tags, presents Usually Related as non-transitive review only,
retains the detached-modifier prohibition, and makes the exact policy path
inspectable. Tag Encyclopedia relationship discovery is separately opt-in and
bounded; aliases, broader/narrower Tags, entailment, composition, and advisory
neighbors retain exact stable-ID paths and scope. Optional schema-9 Knowledge
Pack policy patches remap exact Tag and relationship selectors and use the same
preview, local-authority hold, stale guard, backup, rollback, and recovery
transaction as the rest of the pack. See the
[KM-05 decision memo](KM05_CONSUMER_APPLICABILITY_AUDIT_2026-08-19.md).

`BUG-163` records the first shipped exact Tag usage exception outside ambiguous
historical terms. The semantic `parted bangs → bangs` Broader Tag relationship
remains valid and searchable, and imported or already-confirmed broad `bangs`
facts remain preserved. Because the broad Tag is deprecated when a precise form
is known, exact Tag policy excludes `foundation_bangs` only from
image-identification suggestions; every other consumer continues through its
ordinary specificity decision.

`BUG-164` records the complementary boundary: `skull → bone` was removed rather
than consumer-restricted because material composition does not establish a
separate `bone` image fact. The semantic-audit hold prevents that Broader Tag
edge from being recreated; no consumer sees an invalid relationship.

`BUG-165` records the exact-relationship form of the same consumer boundary.
The valid `lily pad → leaf` and `reflective water → reflective liquid` taxonomy
edges remain available to search, inspection, imports, and confirmed facts, but
their exact paths are excluded from image-identification suggestions. Other
specificity relationships continue through the reviewed kind default.

`BUG-166` and `BUG-170` apply that exact-relationship boundary to broader
taxonomy paths whose generic endpoints are not separately useful image facts.
`breath → steam` and `firefly → beetle` remain valid for discovery, while
image-identification policy excludes each exact first edge. Blocking
`firefly → beetle` also stops fact-expansion traversal from manufacturing the
transitive `insect` and `animal` suggestions; the downstream hierarchy remains
available when `beetle` itself supplies the confirmed starting fact. `BUG-170`
also excludes exact `eyewear on head → object on head` from image-identification
suggestions while retaining that displaced-object taxonomy for discovery.

## Image contexts

Ordinary tagging remains simple. Unqualified scene facts belong to **Main
Scene**. Character and object assignments retain their existing stable owner.
Additional context is created only when needed through **Set Context...** on one
or more selected Tag chips.

The initial reviewed context kinds are:

- **Main Scene**;
- **Seen Through...**;
- **Reflected In...**;
- **Shown On Screen...**; and
- **Depicted In Picture...**.

Each secondary context has a stable per-image ID, kind, optional owning
object/Tag, and concise user label. Moving facts between contexts is a deliberate
Image Knowledge edit with the normal undo, stale-write, and save protections.
Context relationships do not copy all secondary facts into the main scene.

Reference case:

```text
Main Scene
  indoors
  window

Seen Through Window
  beach
  ocean
```

The image matches a search for `beach`, but its primary location remains
indoors. `beach` does not imply `outdoors` in the Main Scene, and `indoors` does
not conflict with a separately scoped outdoor beach view. A context-aware
caption profile may emit `indoors`, `window`, `beach`, and a supported
view-through relation without altering either context.

The schema-v6 implementation candidate stores these records only in portable
Image Knowledge. The owning Tag must be an identity-complete confirmed Main
Scene fact; an owning object must be one current stable object assignment.
Moving a selected fact is staged in the universal editor, retains its stable Tag
identity and order, participates in the existing Undo/discard/stale-save path,
and removes an empty secondary context. Search and the disposable dataset cache
continue to use the complete confirmed-fact view. Conflict evaluation and
related-Tag destinations instead use the exact Main Scene or stable context ID,
so facts from separate views are not treated as co-located.

## Base Tags, dimensions, and patterns

A base Tag declares reusable **Allowed Details** by stable modifier dimension.
Each dimension defines reviewed values, optional specialization branches,
single- or multi-valued behavior, and applicable owner/context scope. Templates
reference stable base, dimension, and value identities instead of extracting
meaning from words.

A Category may be explicitly designated as a reusable value collection. Its
reviewed direct and descendant Tag members supply the collection's stable value
identities; Category membership does not grant that collection to any Base Tag.
Each Base Tag/family policy separately records one value scope: **All values**,
**Only chosen branches and Tags**, or **All except chosen branches and Tags**.
All starts with the complete current and future collection. Only starts closed;
All-except starts open. A reviewed descendant-Category decision then overrides
that starting point for the Category and every current or future descendant Tag
member belonging to the same nearest reusable collection. A descendant that is
separately designated as a reusable collection starts its own boundary instead
of leaking values into its ancestor collection. Opposing nested branch
decisions are permitted, and the deepest
matching branch wins. An exact stable-Tag decision overrides every Category
branch. The same Category or Tag cannot hold both decisions in one policy.

Canonical `allowed_dimension` records retain the collection as their first
`modifier_dimension` endpoint. Optional typed `category` and `tag` endpoints
carry selection or opposing-exception roles; pack remapping, removal history,
fingerprints, and Undo therefore preserve stable identities without opaque
name lists. A legacy family-only record has **Value scope needs review** and
cannot authorize a new composition, although existing composed values remain
preserved. Reverse views from a modifier value add the smallest exact allow or
exclude override required by the effective branch policy without removing the
family or changing sibling values. Every composition picker, reverse inventory,
preview, inherited policy, import, and read-back verification uses the same
exact-Tag → deepest-branch → starting-scope precedence.

Before legacy projection storage can be retired, **Manage Relationships**
provides one read-only **Review Allowed Details Policies** inventory over the
installation's actual local authority. It lists direct editable owners once per
family rather than repeating every inherited consumer, defaults to unreviewed,
invalid, or compatibility scopes, and can isolate all-value, narrow, explicit
no-details, and compatibility policies. Stable Base Tag/family IDs, layer,
provenance, relationship IDs, and exact branch/Tag rule counts remain visible.
An all-value policy is broad, not automatically wrong; the audit never infers
semantic fit from names or Categories. Its only action hands the exact owner to
Tag Details' Relationships tab and the existing scope editor, so review and
save continue to use one canonical writer, stale guard, recovery transaction,
and Undo path. A direct personal or compatibility policy may be cleared only
from that owner view through **Reset Direct Policy…**. Before confirmation it
names the current policy and exact reviewed-default, foundation, inherited, or
unset result. The established two-file transaction then clears the direct
canonical relationship or inline compatibility authority and its old-reader
projection with stale guards, backup, semantic read-back, rollback, startup
recovery, and Undo; it never changes image facts or evidence.

The Hair reference family is:

```text
Base Tag: hair
Allowed Details: Color, Length
Patterns: {color} hair; {length} hair

Length branches:
  Short -> Very Short
  Medium
  Long -> Very Long -> Absurdly Long
Scope: Same character
```

The arrows in the visible hierarchy move from broader to more specific. Values
on the same branch are compatible. Distinct terminal branches are contrary for
the same character unless a reviewed exception applies. Thus:

- `long hair` plus `absurdly long hair` is valid for one character;
- **Keep Most Specific** emits `absurdly long hair` for a concise caption;
- `short hair` plus `long hair` is a definite same-character conflict;
- different characters may validly own short and long hair; and
- unowned short/long facts in a multi-character image remain ambiguous until
  ownership is reviewed.

Patterns may reuse or propose existing vocabulary but never invent or confirm a
Tag during an image scan. Creating new reusable Tag records remains the reviewed
`AUT-07` workflow.

## Training projection

Training export follows reviewed hierarchy and composition rules automatically;
users do not maintain every pairwise broad/specific reduction. The selected
profile records the target model family/version, training goal, vocabulary
assumptions, hierarchy policy, context policy, token constraints, and exact
relationship/default-layer fingerprint.

The initial hierarchy policies are:

- **Keep Most Specific** (recommended): emit the most specific compatible
  confirmed value in each owner/context branch;
- **Include Broader Tags**: emit the most specific value plus its reviewed
  broader ancestors when the target vocabulary expects the implication chain;
  and
- **As Confirmed**: preserve confirmed compatible facts without hierarchy
  reduction for compatibility or investigation.

Projection first resolves aliases, then groups facts by owner, context, base,
and dimension; holds true or ambiguous conflicts; chooses the most-specific or
maximal compatible reviewed target; applies remaining explicit profile rules;
and finally applies ordering and token constraints. A manual projection rule is
an explicit override or compatibility rule, not a second semantic hierarchy.

Every source fact receives an `emitted`, `combined`, `omitted`, or `held`
decision with its relationship path, owner/context, profile policy, and concise
reason. For example:

```text
long hair -> omitted
Reason: Kept the more specific Hair Length “absurdly long hair” for Character 1.
```

A conflict is never resolved by silently choosing the longest, newest, most
frequent, or highest-confidence label. It is held for review.

Existing saved profile snapshots retain their historical output and
fingerprints. A new relationship-aware projection format/version is explicit;
opening or rebuilding an older manifest never silently adopts new hierarchy
behavior.

Projection format v5 is the first context-aware format. When contexts are
enabled it audits every secondary fact under its exact context source and may
append one deterministic relationship description. Formats v1-v4 omit context
records exactly as they did before schema v6; loading, previewing, or rebuilding
one does not silently upgrade its output. Image Knowledge remains unchanged by
either projection.

## Interaction and terminology

The relationship workspace uses a bounded list/detail layout, searchable stable
selectors, category context, and these compact groups:

- **Names**;
- **Build Tags**;
- **Meaning**;
- **Compatibility**;
- **Context**; and
- **Training Output**.

Free-text relationship filtering is one short debounced typing action. The
dialog retains its unchanged effective typed-plus-compatibility inventory,
keeps an unchanged stable selection loaded, and shares one native searchable
endpoint model across repeated selectors of the same kind and optionality.
Filtering therefore never rebuilds complete Tag selectors per keystroke, while
optional, unavailable compatibility, and future preserved endpoints remain
selectable by their stable identity.

The inventory defaults to active relationships. Disabled records appear only
in **Disabled history** or **Active + history**, while review state remains an
independent filter. Rows sort by visible type and endpoint and consistently show
the endpoint pair first, followed by type, authority, review, and active/history
state; exact shown, matching, active, and history counts remain visible. A
read-only source-owned relationship hides unavailable save/reset controls and
offers the correctly named owner handoff instead.

Primary labels remain one to four words. One-sentence tooltips and matching
accessible descriptions explain the effect:

| Label | Tooltip/accessibility description |
| --- | --- |
| **Allowed Details** | Details that can specialize this Tag, such as Color or Length. |
| **Tag Pattern** | How a reviewed detail combines with the base Tag. |
| **Broader Tag** | A less-specific Tag that is also true in the same context. |
| **Also Means** | Another Tag that is always true under this relationship’s scope. |
| **Usually Related** | A possible association that remains a review suggestion. |
| **Contrary Values** | Values that cannot both describe the same subject and context. |
| **Applies To** | Whether this relationship applies to the image, character, object, or scene context. |
| **Keep Most Specific** | Export only the most detailed compatible value; Image Knowledge is unchanged. |
| **Include Broader Tags** | Also export reviewed broader Tags when the target vocabulary expects them. |

Category Base Tags are dynamic fallback authority, not copied Broader Tag
records. A Tag with no explicit reviewed Broader Tag resolves the effective Base
Tag of its current category; the category's own anchor avoids a self-link. In
Category Details, removing the selected Base Tag clears its stable-ID reference
and returns a child category to parent inheritance or a top-level category to
no-base behavior through the verified Category Workspace autosave.

The bounded **Find New Knowledge…** Category Base report creates no authority.
An exact candidate enters the same Category writer only after the editor
revalidates its stable identity, direct membership, current authority, explicit
`direct` or `descendants` scope, and the before/after effective Base result for
every Tag in the Category branch. New-target and descendant findings use a
broader explicit confirmation; a changed preview fails closed. The write retains
Tag-specific Broader Tags and uses the ordinary stale guard, backup, semantic
read-back, rollback, recovery, and saved Undo/Redo boundary.

`BUG-107` adds one deliberate inverse operation for explicit member overrides.
**Reset Member Broader Tags…** previews direct members by default and includes
descendant-category members only after the user selects that scope. The preview
names exact current targets, canonical/default/user/compatibility authority,
post-reset category inheritance, ambiguous or cyclic overrides that can be
cleared together, unavailable rows that must be held, and members that already
have no override. Confirmation disables the applicable canonical specificity
records and clears their old-reader `parent` projections in one stale-guarded,
backed-up, read-back-verified Category Workspace transaction with persisted
Undo/Redo. It never changes category membership, Image Knowledge, TXT, Metadata,
raw evidence, Automation rules, or image files.

Every edit previews **Allowed Together**, **Possible Conflict**, and **Training
Output** with exact sample values and reasons. Advanced IDs, provenance,
conditions, layer ownership, and migration detail remain inspectable without
dominating the ordinary decision. Each relationship kind has one enabled
ordinary writer. During the bounded specificity/entailment compatibility
retirement, Tag Details is that per-Tag writer and the universal workspace lists
canonical and inline rows read-only with an exact source-Tag handoff. Both use
the same resolver and transaction; a future workspace consolidation must retire
that handoff rather than enable a second writer.

One normalized canonical name or **Other Name** belongs to one live Tag. If a
new alias is already claimed, compare both stable records in context and require
one explicit outcome: cancel and inspect them, merge identical meanings through
the existing recoverable identity workflow, or atomically move the alias while
retaining both distinct Tags. The editor never overwrites the prior claim,
stores the alias twice, or treats lexical similarity as merge authority.

The current bounded authority makes Tag Details the sole ordinary Other Name
writer. It resolves layered `identity_alias` records before inline
compatibility, treats any canonical record (including disabled history) as the
authority over that spelling, and saves canonical records without a represented
`TagRecord.aliases` projection in one stale-guarded two-file transaction. An
explicit compatibility serializer reconstructs that old-reader field only for
portable and recovery boundaries. Review Center exact decisions, startup
vocabulary intake, and duplicate identity merge stage the same canonical records
inside their existing multi-store recovery boundaries. Application-wide
`TagDatabase` lookup and the
confirmed Image Knowledge resolver consume the canonical ownership index, so
ambiguous names resolve to nothing instead of changing with file order. The
universal workspace lists canonical/projected Other Names read-only and hands
the source Tag to Tag Details. The reviewed compiler/recovery source contains
20,989 aliases across 8,103 pre-lifecycle Tag identities; the live graph compiles
20,973 meaningful aliases, while one historical self-alias remains a non-owning
no-op solely so the pre-retirement old-reader view stays exact. Foundation,
community, and promoted Tag layers no longer duplicate represented aliases.
Before a Tag Details addition or removal, cached index data
reports confirmed, TXT, Metadata, AI, and total observed uses without reading
image files. The save changes no Image Knowledge or external evidence; the
separate matching-image correction and cached Dashboard notice are implemented
through `BUG-029` / `AUT-06` and remain outside the alias transaction itself.

The application-wide index also publishes each Tag's effective display label
and Other Names. Tag and Category search, bounded selectors/palettes, evidence
galleries, caption-order impact lookup, Review Center, Automation rule choices,
the universal image editor, matching-image correction, content-sensitivity
invalidation, duplicate merge, relationship resolution, and Character
Knowledge bridges consume that view. Canonical labels need not be present in
`TagRecord.aliases` to be found, and disabled or ambiguous canonical history
cannot reappear through a stale inline value. Display, inline, and canonical
owner maps are cached during the normal lookup rebuild so enumerating 20,000
Tags remains linear. Archived removed records, Knowledge Packs, historical
projection payloads, and report-only migration inventory deliberately retain
their exact stored compatibility data; they are not active identity resolvers.

### Relationship batch receipts and following failures

`RelationshipBatchService.apply` and `undo` retain their actual returned
`RelationshipBatchResult` before the following service reload,inside the same
canonical admission. Successful calls return that same result. If reload or
admission exit then fails,`RelationshipBatchCompletionError` carries `.action`
(`apply` or `undo`),the exact `.result`,and the original exception as `__cause__`.
The receipt does not prove that reload or cleanup completed. Callers must retain
it before fallible presentation and must not automatically repeat or roll back
the writer. Errors before a nested writer returns a result remain unconfirmed;
this boundary must not manufacture a receipt for them.

LRN-01G102A2P qualifies this producer behavior with fake writers/admissions only.
Parent UI consumption remains G102A2;actual transaction,recovery,source/native
and package qualification remain G102B. Existing Knowledge authority is unchanged.

## Migration and compatibility

Migration is report-first and reversible. It inventories inline aliases,
`parent`, `implies`, and directional `conflicts`; canonical conflict-family
records; category base relationships; modifier values/dimensions; projection
rules; Character Source/character/outfit identity bridges and legacy links;
Knowledge Pack layers; merged/tombstoned IDs; and future unknown fields.

The inventory also names every writer and consumer, not only every stored
field. Tag Details, category and character/outfit editors, Review Center,
startup intake, identity merge/removal, bulk tools, imports, Automation,
related-tag suggestions, conflict evaluation, search, and training projection
must each declare whether they use the canonical resolver, write a canonical
record, or remain a read-only compatibility adapter. Once a typed kind is the
authority, an ordinary enabled control cannot keep writing its legacy field.
The universal workspace lists the complete effective set, including legacy
records awaiting retirement with their source and migration state, so a person
never has to repeat work in two editors. A symmetric constraint changed from
any member produces one atomic canonical edit and the same effective view from
every member.

### Individual editing and the batch workbench

Tag Details owns individual Tag relationship editing. When a relationship is
anchored in a Character Source, character, outfit, or another typed record, the
linked focused record editor owns the individual change. **Manage
Relationships** does not duplicate those editors: one selected result opens the
exact owning section directly, while the workbench itself is optimized for
audit and coherent changes across many records.

The workbench uses stable task sections rather than one generic type-changing
form:

- **Names & Meaning:** Other Names, Broader Tag, Also Means, and Usually Related;
- **Reusable Details:** Allowed Details, Modifier Role, Modifier Value, and
  Category Base authority;
- **Compatibility:** Contrary Values and their reviewed owner/context scope;
- **Characters:** Entity Tag, Character Source, Associated Characters, Other
  Appearances, Version Of, and Species / Traits; and
- **Migration & History:** compatibility projections, needs-review records,
  default/user layering, and disabled history.

Each section presents only the search, filters, current-effective state, and
commands relevant to that job. Its selection-first batch operations may set or
clear one shared target/policy, add or remove compatible members, retain or
migrate reviewed records, or reset eligible overrides across selected
homogeneous endpoints. Operations that cannot safely share one decision remain
unavailable with a specific explanation; for example, one alias spelling cannot
be assigned to several canonical Tags. Broader visible/all scopes are explicit,
exactly counted, and available only when the relationship kind supports them.

Before apply, one bounded preview lists every canonical addition, update,
disable, compatibility projection, hold, exception, and unchanged record. The
combined effective graph is validated once. One stale-guarded recovery manifest
then protects every touched store, projection, and selected fingerprint through
write, semantic read-back, rollback, startup recovery, and Undo. A batch must
not loop through the existing single-record save path or leave a partially
applied prefix. Rendering and selection remain bounded at 20,000 records while
the preview and transaction still account for the complete chosen scope.

### Current writer and consumer inventory

This code-reviewed inventory is backed by the checked, machine-readable
`tools/relationship-authority-matrix.json`. The companion
`tools/audit_relationship_authority.py` gate expands shared paths, verifies all
current kinds and their writer, reader, editor, import, merge/remove,
Automation, projection, adapter, and registry ownership, and rejects any new
runtime constant reference that has no declared owner.

| Relationship area | Current active compatibility paths | Typed-system state | Retirement gate |
| --- | --- | --- | --- |
| Canonical names and aliases | Shipped Tag schema v5 and mutable user Tag schema v11 omit aliases fully represented by ordered canonical `identity_alias` authority. Unrepresented local/future aliases and pre-order user compatibility lists remain stored, and one historical self-alias remains a non-owning no-op for exact pre-retirement output. `tag_aliases.json` is the reviewed shipped compiler/recovery source, retaining 20,989 aliases across 8,103 pre-lifecycle identities without making removed Tags live. Knowledge Pack export, removed-vocabulary archives/restoration checks, and Category Workspace recovery snapshots explicitly reconstruct the old-reader alias list in reviewed order and exclude merge-donor redirects that never belonged to the survivor's historical field. | Tag Details is the sole ordinary writer and resolves layered `identity_alias` authority before compatibility; explicit alias review upgrades pre-order user relationships before their inline list retires. Review Center single/shared decisions, startup vocabulary intake, default synchronization/restoration, duplicate merge, Category Workspace, Tag removal, and Knowledge Pack import preserve projection-free live records under their existing stale, backup, read-back, rollback, and recovery boundaries. Application-wide lookup, confirmed Image Knowledge, presentation/search, bounded pickers/palettes, galleries, Automation, matching-image correction, content-sensitivity invalidation, relationship resolution, and Character bridges consume one cached effective-name index; canonical disable/move suppresses stale inline ownership and ambiguity resolves to nothing. The deterministic compiler contributes 20,973 attributed, unique live **Other Name** records with explicit order and rejects empty, duplicate-owner, canonical-name, stable-ID, or lifecycle-ID collisions. Collision review offers inspect, recoverable duplicate merge, or atomic move while retaining both stable identities. | Complete for current kinds. Explicit old-reader boundaries, pre-order compatibility, and unrepresented local/future values remain deliberate adapters rather than competing live authority. |
| Base and specificity | Mutable user Tag schema v11 omits `TagRecord.parent_id` when layered canonical specificity represents that source; unrepresented legacy values remain compatibility input until review. Shipped compatibility source, report-only migration, historical projection payloads, Knowledge Pack export, and removal-history archives retain or explicitly reconstruct the exact old-reader view. | Tag Details resolves layered canonical specificity first and saves represented mutable Tags without the projection through one stale-guarded, backed-up, read-back-verified transaction with rollback and startup recovery. Review Center parent suggestions stage the same authority. Related-Tag traversal, effective Base Tag and cycle validation, Allowed Details inheritance, Tag Encyclopedia search/health, duplicate merge, Category Workspace, and removal/restoration use one cached canonical view. Canonical source presence, including disabled history, suppresses stale inline fallback; multiple active parents fail closed. Pack import retires represented fields only after relationship staging, while historical format-v4 output remains unchanged. | Complete for represented records. Explicit historical adapters remain checked compatibility boundaries. |
| Category Base organization | Shipped Category schema v3 and mutable user Category schema v6 omit `base_tag_id` and `base_tag_policy` when canonical authority represents that Category. Unrepresented legacy values remain intact until review. Canonical details record `member_scope=direct|descendants`; direct is the default for new choices, while missing pre-scope authority preserves legacy descendant behavior and is visibly labelled until edited. Knowledge Pack/removal-history serializers alone materialize the exact old-reader view; ordinary in-memory Category records are not rewritten. Category membership or a Category Base never proves that every member semantically implies the selected Tag. | The deterministic shipped-default compiler validates and retains 98 canonical layered `category_base` records for exact explicit-own policies: 86 direct and the 12 descendant scopes required to preserve every prior effective Tag result without granting future descendants to current leaves. Layered canonical source presence owns ordinary resolution: disabled authority suppresses stale projection fallback, invalid scope and competing active records fail closed, and direct-only ancestors are skipped while a broader explicit descendant authority may still resolve. `CategoryRegistry` publishes the canonical source index, and Category Workspace, its Qt editor, Related Tags, Allowed Details inheritance, modifier composition, startup/refresh consumers, Category health, duplicate merge, Tag removal/restoration, Category merge/delete, and restore-default lifecycle paths query or maintain direct/effective authority explicitly. Category Workspace remains the sole ordinary writer and uses one stale-guarded, backed-up, read-back-verified transaction with rollback and interrupted-startup recovery. Pack export deliberately reconstructs compatibility fields and retains disabled-Category base fingerprints; schema-v8 import retires represented fields only after relationship staging. Migration matching retains organization scope, so it never turns membership into Tag specificity or an image fact. | Complete for represented records. Exact scope, pack/history adapters, and organization-only semantics remain verified. |
| Implication and advisory association | Mutable user Tag schema v11 omits `TagRecord.implies` when layered canonical entailment represents that source; unrepresented legacy values remain compatibility input. Shipped compatibility source, report-only migration, historical projection payloads, Knowledge Pack export, and removal-history archives retain or reconstruct the exact old-reader view. Advisory association remains distinct and never confirms a fact. | Tag Details saves represented mutable Tags without the projection under the semantic recovery boundary. Review Center no longer creates a duplicate implication from a suggested parent. The deterministic shipped-default compiler contributes 61 reviewed grouped **Also Means** records, deduplicates repeated targets, and omits only an implication already supplied by the same source's canonical Broader Tag. Related-Tag traversal, cycle validation, Tag Encyclopedia search, Category Workspace, duplicate merge, and removal/restoration read cached canonical authority; represented disabled history suppresses inline fallback. Pack import retires represented fields only after relationship staging. | Complete for represented records. The distinction between entailment, likely association, and organization remains enforced by canonical kinds and explicit adapters. |
| Conflicts and constraints | Shipped Tag schema v4 and mutable user Tag schema v11 omit represented `TagRecord.conflicts` and matching `constraint_provenance`; unrepresented legacy, unknown, or future inline pairs remain compatibility input. Knowledge Pack export and removal-history archives explicitly reconstruct active old-reader conflict views, while import and live lifecycle writes normalize represented records again. Shipped `conflicts.json` schema v3 retains stable diagnostic identity and presentation metadata but no flat Tag members. Tag Details is a read-only symmetric compatibility view with a direct canonical handoff. | Fifty typed symmetric `scoped_constraint` records drive reviewed contrary meanings, including Hair Length, subject counts, same-character animal-ear species, and image content ratings. Canonical presence—including disabled or unreviewed history—owns and suppresses a represented inline pair; only active reviewed relationships resolve as an effective conflict. The scoped writer, ordinary semantic/alias/modifier-policy writers, Category Workspace removal/restoration, duplicate identity merge, and pack import all preserve projection-free mutable storage under their existing stale guards, backup, read-back, rollback, and interrupted-recovery boundaries. All 28 stable conflict-rule shims resolve canonical endpoints for image diagnostics, Dataset review, Rules & Automation, AI confirmation, and shared Automation consumers; missing or damaged authority fails closed. Related-Tag suggestions and Image Knowledge tag batches use the same effective constraint resolver. | Complete for represented records. Unrepresented values and explicit historical-profile adapters remain preserved without becoming live fallback authority. |
| Modifier values and reusable policies | Shipped Tag schema v4 and mutable user Tag schema v11 omit represented `attributes`, `allowed_modifier_groups`, and corresponding field-provenance projections. Unresolved exceptional, unknown, ambiguous, out-of-policy, and future values remain compatibility storage. The legacy literal/foundation registry remains attributed parsing and migration evidence, including for exceptional non-Tag values, but no longer classifies a stable Tag by canonical name or alias. | Category-backed families and reviewed `modifier_role` overrides supply runtime modifier-value roles. Each reviewed composition slot is one layered canonical `modifier_value` relationship. Reusable family sets and explicit no-details decisions are layered canonical `allowed_dimension` relationships with stable family order. The final audit accounts for all 246 shipped Allowed Details records: 240 active and six disabled lifecycle records. Seven obsolete decisions have explicit retirement or replacement; eight policies explicitly allow no details; all 1,181 active allowed-value paths have exact compositions among 1,187 Modifier Value records; and four exact compositions deliberately remain composition-only rather than opening a broad Base policy. Tag Details resolves canonical user/default authority before compatible inline or exact foundation fallback, then applies Base Tag inheritance. Both ordinary writers save canonical authority without rematerializing represented mutable projections under their stale guards, read-back, rollback, and startup recovery. Category Workspace, duplicate merge, Tag removal/restoration, and pack import maintain the same projection-free form; Knowledge Pack and removal-history serializers alone reconstruct the old-reader view. Related Tags deliberately does not consume composition slots: a detached modifier value is not independently true merely because it explains a compound Tag. Base-preserving compounds require their own reviewed Tag relationship. The restore affordance derives direct user ownership from canonical Allowed Details, while the shared composition service remains authoritative for editing, compatibility projection, and generation. The universal workspace lists canonical and compatibility composition and Allowed Details read-only and hands the source Tag back to Tag Details. All three kinds retain their typed layer through reviewed promotion, direct default reads, user override/clear-to-restore, and schema-v8 pack export/import; version-5 through version-7 packs remain readable. Pack preview is per-record and fail-closed for local conflicts, drift, missing dependencies, and invalid combined graphs; apply is one recoverable stale-guarded transaction. | Complete. Shipped and represented mutable projection storage plus obsolete compiler policy input are retired; historical adapters and explicit exceptional/future values remain bounded compatibility data. |
| Character Source, character, outfit, version, and trait links | Shipped Character Source schema v4, character schema v6, and outfit schema v4 omit represented `knowledge_tag`, `series_id`, `character_ids`, `base_character_id`, and variation-type fields. Mutable records likewise omit a represented default projection when it is absent or still matches, and always omit it after a canonical user review; an explicit differing legacy value remains compatibility input until reviewed. Knowledge Pack export and explicit record adapters reconstruct old-reader fields from canonical authority. Observed `tag_associations` remain tendency evidence rather than Species / Trait facts. | One cached layered `entity_tag` index resolves representative Tags and one cached cross-entity index resolves Character Source, Associated Character, Version Of, Other Appearance, and Species / Trait. Canonical presence wins even when disabled or unreviewed; conflicting Character Source or Version Of targets fail closed. Shipped defaults retain 58 Entity Tags, 2,611 Character Sources, 102 Associated Characters, and 18 Versions Of as independently reviewed relationships. The database, focused character/outfit editor, Character Tag review, default sync/promotion, duplicate Tag merge, reviewed/community builders, Knowledge Packs, and public-source validation keep represented live records projection-free under their existing stale, backup, read-back, rollback, and recovery boundaries. Pack preview compares companion projected records after layering only relationship changes eligible to apply. The universal workspace remains read-only with focused review handoff; Other Appearance and Species / Trait remain canonical-only reviewed writers. Canonical additional-appearance or trait knowledge may suggest review but never confirms Image Knowledge. | Complete for current kinds. Explicit old-reader adapters and differing legacy local values remain preserved; Other Appearance and Species / Trait remain canonical-only. |
| Lifecycle and bulk operations | No represented ordinary projection remains. Explicit old-reader serializers, unrepresented local/future values, pre-order alias ordering, and observed Character tendency evidence remain deliberate compatibility boundaries rather than competing live authority. | Duplicate identity merge remaps effective canonical Tag endpoints while keeping represented live Tag fields projection-free with its Tag, Category, and Character Knowledge changes. Explicit Tag removal updates canonical endpoints and explicit removal-history compatibility views, retires invalid records as audited user history, and captures the complete removed batch plus related Tag, Category, and user-relationship before-state. Searchable review restores the same stable identities from the current verified shipped default or archived local payload, expands one selected member to the complete original batch, and uses the same stale-guarded multi-file backup/read-back/rollback/startup-recovery boundary. Field-level default sync preserves reviewed fields while newer defaults update untouched fields for every current non-relationship record type; bounded review restores selected fields or complete records to the current default under that same recovery contract. Schema-v8 Knowledge Packs carry every current record and canonical relationship kind plus complete removal archives through exact Add/Override/Disable/Already present/Hold preview, dependency-ordered cross-install identity remapping, destination-specific current-default recovery, 20,000-record bounds, and the same all-store rollback boundary; version-4 through version-7 packs remain readable and legacy ID-only markers never fabricate recovery. Export review computes the minimum safe content boundary from exact portable identities, retains Explicit for unknown content, and discloses each Knowledge rule's exact sources, target, scope, enabled state, review requirement, and lifecycle action. Import recomputes that boundary independently and holds an understatement. | Complete for `KM-04`. Focused failed/interrupted-write, rollback, restoration, drift, 20,000-record, and cold/warm 10,000-image gates pass. |
| Universal relationship workspace | The old generic form remains only as compatibility code for its bounded migration/report helpers; the ordinary product entry no longer presents it as a parallel one-record editor. **Review Migration** still inventories the full legacy set without applying unsupported meanings. | The five-section batch/audit workbench is now the ordinary entry. Names & Meaning batches Broader Tag and Also Means; Reusable Details lists/filters current effective policies and batches All/Only/All-except branch/Tag scopes, removal, and reset; Compatibility creates one scoped symmetric constraint family; Characters hands one selected typed endpoint or related Tag to its focused editor; Migration & History keeps compatibility and disabled records separate. Selected is the default scope, All filtered is explicit, every supported action previews exact change/unchanged/hold rows, and the established semantic, Allowed Details, or constraint writer performs one recoverable transaction with session Undo. Aliases and mixed character meanings remain deliberately unavailable as bulk guesses. | Complete. Report-only unreviewed evidence remains visible without being presented as migrated authority. |

The historical-output component named in the matrix retirement gates is now
satisfied for current Tag relationship projections, including aliases, and
export-profile formats v1 through v4 by the 2026-08-19 checked gate below.
Character Knowledge uses its separate exact compatibility comparison. All 15
current relationship kinds now have an explicit adapter decision: eleven use
retired projection serializers at deliberate old-reader boundaries, while
Usually Related, Modifier Role, Other Appearance, and Species / Trait are
canonical-only and never manufacture an inline field. Unknown future records
still round-trip in the generic store, but cannot enter current Knowledge Packs
or become a supported kind until the central registry and checked matrix both
receive an explicit decision. Export fails closed with that reason instead of
silently omitting an unsupported relationship.

Category Base remains useful for organization, inheritance, and a review-only
Related Tags explanation, but Category membership does not prove an independent
image fact. Reviewed relationship expansion v3 therefore removes inherited
Category Base from the opt-in safe-add policy while retaining explicit Broader
Tag and Also Means paths. This closes the matrix's Automation ownership gap
without changing confirmed Image Knowledge.

The final real-policy audit reviews every shipped Allowed Details record rather
than accepting inherited or historical breadth at face value. Seven obsolete
decisions are retired or replaced, leaving 240 active and six disabled policy
records. Eight Base Tags explicitly allow no reusable details, every one of the
1,181 active allowed-value paths has an exact composition among 1,187 Modifier
Value records, and four exact compounds deliberately remain composition-only.
The old checkpoint at `b3287b18` stays immutable; historical projection
verification permits exactly eight named reviewed Tag-record differences from
that baseline and fails on any additional drift.

An approved shipped-default identity batch compiles from historical donor
records before applying their tombstones, so relationship endpoints are
validated and remapped rather than lost. Promoted Tags and default
relationships are one recoverable multi-file transaction, and every donor name
becomes an attributed `identity_alias` of the survivor. Existing user and
historical relationship files remain byte-for-byte evidence: the effective
registry follows lifecycle redirects in memory, while an edge that collapses
to self is disabled rather than emitted as a false semantic relation. A local
restoration or changed donor record stays above the shipped lifecycle decision.

An approved shipped retirement similarly compiles from the complete historical
record before its tombstone is applied. The retired stable identity and any
layer-local compatibility IDs remain blocked from live lookup, suggestion, and
training authority, while the exact reviewed record remains a current-default
recovery source. Compiled relationships with a retired Tag endpoint are omitted
from the live default graph; independently managed records, Category bases, and
Character Knowledge references fail closed for explicit reconciliation. A
layer-local ID that already resolved to the same canonical identity may retain
that redirect even while the canonical identity is retired, but it is not a
separate Removed Vocabulary restoration choice. A local restoration or changed
record remains above the shipped retirement decision.

The bounded migration-queue slice keeps the complete report-only inventory but
uses the workspace's canonical representative matching for represented versus
new records. A canonical constraint that owns a broader set of inline pairs
therefore prevents those pairs from being overcounted as additions. The report
states how many additions have an implemented review path and can open the
workspace's **Needs migration** filter; canonical and active-compatibility
filters remain available for audit. A reviewed constraint disappears from the
queue only after its explicit owner/context scope and the atomic canonical-plus-
projection transaction succeed. Category-base organization and other legacy
authorities without an implemented writer remain visibly report-only rather
than becoming guessed bulk decisions.

**Migration-queue candidate verification (2026-08-08):** all 98 affected
relationship workspace, migration, Tag Details, and Knowledge workbench tests
pass, including a deterministic linear 20,000-record representative-index
check, as do all 20 public-source, documentation, source-encoding, and
versioning checks. Focused normal-Windows inspection of the 1,120 x 720 queue
and 1,180 x 720 report found no clipped, overlapping, or out-of-window controls.

**Shipped semantic-default application (2026-08-11):** the effective shipped
Tag layers contain 85 explicit parents and 123 explicit implications. The
compiler emits 85 specificity and 61 grouped entailment records; together they
represent all 208 legacy semantic edges after exact duplicate and redundant
parent/implication coverage. The complete legacy inventory remains 20,609
records, but 242 are now represented and the 20,367 remaining additions are
limited to 20,256 aliases, 17 Allowed Details projections, four modifier-value
projections, ten inline constraints, and 80 Category Base organization records.
No item in those distinct authorities is guessed or silently migrated. The
checked `tools/Build-DefaultTagRelationships.py` compiler preserves the 19
independently managed default records semantically, rejects stable-ID
collisions and invalid combined graphs, and verifies the canonical store after
its recoverable write. All 354 affected behavior checks, 66 release-documentation
and source checks, the checked compiler, and the complete 175-view synthetic
release matrix pass; the matrix reports zero layout issues.

The retained developer default-Knowledge audit is likewise report-only after
canonical projection retirement. It reads the complete effective Tag graph and
the canonical semantic index, preserves a compatible existing Category or
Broader Tag over broader lexical-pattern evidence, and refuses its historical
direct-default apply path. A suggested Broader Tag is one review candidate, not
a reason to rematerialize the same target as an inline parent and implication.
Every candidate states its downstream effect and that Image Knowledge remains
unchanged.

The Category structure/base-anchor slice uses that same report-only boundary.
It accounts for all 259 shipped Categories and 98 canonical Category Bases,
then separates 28 exact-name candidates whose current derived target would not
change from 11 stable-ID or declared-alias candidates that would establish a
new effective target. Every candidate retains existing Tag-specific Broader
Tags, names total/affected direct and descendant scope separately, and remains
unapplied until review; Category membership still does not imply an image fact.

The alias/duplicate slice publishes canonical Other Name authority before every
identity and Category Base check. The resulting graph contains 13,967 canonical
names and 21,069 effective aliases on 8,151 Tags: all 35,036 normalized identity
names have one live owner, with no masked canonical/alias collision. Its
report-only history retains the exact reason and before/after semantics for all
139 reviewed duplicate pairs—96 merged, 27 kept separate, and 16
compatibility-only—without treating lexical similarity as another proposal.
This complete graph also exposes the exact merged-name alias from **See-Through
Clothing** to `see-through clothes` that the pre-lifecycle alias source omitted;
the Category Base inventory therefore contains 39 review-only candidates, not
38. No identity, relationship, Category, or Image Knowledge record is changed.

The specificity/implication/advisory slice inventories 5,447 active canonical
Broader Tag records and 1,409 active Also Means records, or 7,429 target paths.
All are reviewed, active, and live-endpoint complete; no source has ambiguous
effective parents. Three hair-length paths deliberately exist at both `any` and
`same_character` scope with the same source and target, so they are reported as
reviewed scoped overlap rather than conflicting authority. The graph contains
no shipped Usually Related record. Of 6,812 accepted semantic source-audit
rows, the compiler consolidates eight through stable-ID relationship identity
and reviewed lifecycle resolution, retaining 6,804 generated records beside 49
reviewed shipped-compatibility records and three typed scoped records.

Prior non-promotion evidence remains equally explicit: 3,702 unique reviewed
holds across 118 audit families include 149 Broader Tag, 1,029 Also Means,
1,532 Related Tags, and 992 mixed relationship decisions. None becomes a new
relationship. The only new report candidates are three review-required Broader
Tags in the lighting and hair-pattern families—`backlighting` and
`sidelighting` to `light`, plus `streaked hair` to `hair`. Their previews name
effective Base/Allowed Details and opt-in broader-export consequences while
preserving the source Tag and all Image Knowledge. Later evidence-ranked local
Usually Related proposals remain the separate KM-03 collection/advisory slice.

The bounded runtime report keeps `streaked hair` → `hair` as the independently
queueable row and retains six Category-coupled plus two out-of-path exact
findings as held rows. **Review Broader Tags…** queues only one selected ready
or held row. A held row creates only its exact Review task. Review Center then
requires a second impact confirmation: Category-coupled acceptance writes the
Tag Category and canonical specificity through the existing two-file stale
guard, backup, semantic read-back, rollback, and recovery transaction, while an
out-of-path acceptance keeps the source Category and writes only specificity.
Interrupted Review recovery accepts a Category-coupled task only when both
saved facts match. Discovery evidence alone creates no relationship, Category
change, or Image Knowledge fact.

The scoped conflict-family slice accounts for all 50 active reviewed Contrary
Values records: 26 image, eight same-character, and 16 same-object families.
Their 130 live Tag endpoints form 220 unique direct branch pairs with no missing
endpoint, duplicate pair, disabled authority, or active unreviewed record.
Forty-seven compile from reviewed semantic audits, two retain reviewed
diagnostic-knowledge provenance, and one retains typed-relationship provenance.
Each report row names its stable family ID, endpoints, exact scope, semantics,
direct-pair count, source, reason when present, and the boundary between an
explained diagnostic and an Image Knowledge edit.

All 28 projection-free diagnostic-rule shims retain stable exception identity,
scope, severity, and presentation while mapping one-to-one to active canonical
constraints. The remaining 22 constraints are canonical relationship families
without separate shipped shims and do not need duplicated member lists. Eight
reviewed holds across seven audit families remain non-promotion authority because lowleg/highleg,
dark/light persona, trigger/finger placement, hot/cold, palette treatments,
dressing direction, damaged/broken, and cross-/wall-eyed can coexist across
different owners, objects, characters, or moments. No new constraint is
proposed or applied, and diagnostics never remove a Tag or rewrite Image
Knowledge automatically.

The reusable-modifier slice then joins the canonical runtime graph to the
existing report-only lexical inventory. Seven Category-backed reusable families
supply 229 stable modifier values; no shipped per-Tag `modifier_role` override
is currently present. The attributed legacy registry contains 100 values. Fifty-
seven values each match one stable Tag by exact canonical name or declared
alias, with no shared-value ambiguity. Thirty-two matching Tags already have
matching Category authority. The other 25 remain review candidates: 20 are
ordinary under current authority and five have a Category family that differs
from the legacy family. Color, Material, Pattern, Size, and State rows preserve
their exact source forms and fingerprints and explain the three recoverable
choices—Retain Modifier Role, Change Family, or Keep Ordinary. Lexical evidence
never selects a choice, writes a Tag, or becomes runtime authority.

Modifier decision completion preserves two evidence levels. A successful
`ModifierRoleDecisionResult` follows semantic read-back. If the public workspace
write returned before later verification failed,
`ModifierRoleDecisionCompletionError` retains that exact `write_return`, the
original requested relationship/action/family and `verification_error` (also the
raised cause); `verified_result` stays `None`. An exception before the workspace
returns is unknown and never becomes an invented receipt or unchanged claim.
The migration report captures successful and error-carried outcomes before
inventory/status work. Known original changes survive display failure;
unverified, foreign or unknown completion blocks further Apply and report
completion. This source contract does not qualify an actual transaction,
inner admission cleanup, native recovery or caller-source composition.

The same report verifies the complete reusable-policy graph: 246 canonical
Allowed Details records comprise 240 active policies and six disabled lifecycle
records, including eight explicit no-details policies. All 1,181 exact allowed-
value paths are composition-closed among 1,187 reviewed Modifier Value records;
four exact compositions deliberately remain composition-only. The seven
reviewed policy retirements resolve to six disabled records and one audited
replacement. Two reviewed slots on `blue_striped_shirt` retain legacy-literal
endpoints for `blue` and `striped`, each of which resolves uniquely to the stable
`foundation_blue` or `foundation_striped` Tag. They remain disclosed bounded
compatibility with unchanged runtime semantics, not a reason for an automatic
relationship rewrite. The slice applies nothing and changes no Image Knowledge.

The evidence-ranked advisory and collection slice records an equally important
negative result. There is no shipped canonical Usually Related relationship,
and all 1,532 reviewed Related Tags holds remain non-promotion authority. The
only positive shipped co-occurrence input is the historical build-time
compatibility `character.tag_associations` field: 286 aggregate observations
across 36 canonical characters. Every representative character identity and observed
target resolves to one live stable Tag. Their current taxonomy places 235
targets under Appearance, 49 under Apparel, and two under Pose; the latter
action observations fall outside the Character collection contract.

Fifty-nine of those aggregate rows across 11 characters meet the existing
bounded compatibility threshold for advisory Character identity question
ranking. That consumer remains explicit and unchanged: it can order a question,
but cannot establish the identity, a collection member, or an image fact.

The report ranks each observation within its character family but promotes none
of them. The aggregate rows retain no representative image references, raw-cache
fingerprint or capture time, current-library scope, character-wide versus
outfit-specific separation, or durable accepted/rejected decision. Shipped
Character and Outfit collections also contain no existing members to reconcile.
Every row therefore remains `legacy_ranked_evidence_only`, states its exact
blockers and hypothetical reviewed collection outcome, and explicitly does not
create a general Usually Related edge or confirm a Tag on an image. The future
interactive discovery path must scan current indexed stable facts, preserve
scoped examples and rejection history, and rerank only related pending
suggestions; this report changes no Character, System, or Image Knowledge.

The training-consequence slice completes the eight-part report-first audit by
joining those findings to reviewed consumer policy and the caption projector's
implemented paths. Ten relationship/knowledge classes resolve through 32
training-policy records without treating the proposal-only `KM-05` matrix as
runtime authority. The report gives a training-specific before/after for all 67
pending relationship effects: 39 Category Base candidates remain excluded, 25
Modifier Role candidates remain classification-only, and three Broader Tag
candidates become eligible only after review through the selected named
hierarchy policy. Alias canonicalization stays profile-controlled, Usually
Related and associated collection evidence stay excluded, and owner-aware
contrary values are held rather than silently removed. Image Knowledge is
never changed.

Nineteen reviewed holds across seven semantic-audit families specifically name
Training Projection or Training Output. All 19 subjects resolve to canonical
Tags, while none has an exact runtime Tag policy. Consequently, the current
projector does not invent any listed candidate token from those holds, but the
hold prose alone also does not omit or combine a confirmed source Tag. Turning
source-level omission, entailment expansion, or modifier composition into
output behavior remains a named goal/profile-specific `TRN-02` decision with
visible policy and relationship paths. The audit scans no image, renders no
caption, writes no authority, and reports any policy/matrix mismatch as an
integrity error. This completes the existing-vocabulary audit portion of
`KM-03`, not its still-open local discovery and durable review workflow.

**Shipped alias-default application (2026-08-11):** a deterministic audit of
the effective shipped layers found 20,256 declared alias entries. Exactly
20,255 are attributable, unique normalized names with no canonical-name,
stable-ID, or multi-owner collision; the remaining entry repeats its own
canonical name and is omitted as a no-op. The same checked compiler now emits
one layered canonical **Other Name** record per meaningful alias while leaving
every inline alias unchanged for old readers. The complete Tag/Category/
conflict-rule migration inventory is therefore 20,608 records: 20,497 are
represented and the 111 remaining additions are 17 Allowed Details
projections, four modifier-value projections, ten inline constraints, and 80
Category Base organization records. The 14.9 MB default store loads in 0.41
seconds, alias authority initializes in 0.69 seconds, and all 20,255 aliases
resolve in 0.05 seconds on the development scale gate. Reusing the cached
owner index reduces all 11,681 effective per-Tag alias summaries to 0.11
seconds rather than rebuilding the full alias index per row. The first parsed
default-store load is 0.36-0.41 seconds; later services reuse the small bounded
exact-content cache in about 0.02 seconds while retaining independent user
stores and exact stale-file guards.

**Shipped no-details default application (2026-08-11):** the 17 remaining
Allowed Details compatibility rows contain two materially different evidence
shapes. Five Tags have an explicit empty family list with direct review source
and timestamp; these are complete negative policies, so the checked compiler
emits five canonical default `allowed_dimension` records targeting **No allowed
details**. The other 12 rows name one or more families but carry no All, Only,
or All-except value scope. They remain compatibility findings and cannot
authorize any modifier value merely because the family name exists. Inline
fields remain unchanged for old readers in both cases. The complete 20,608-
record inventory now has 20,502 represented records and 106 additions: 12
Allowed Details family policies, four modifier values, ten inline constraints,
and 80 Category Base organization records. User authority still wins over the
five defaults, and clearing that user policy reveals the default no-details
decision.

**Shipped direct-family default application (2026-08-11):** nine of the 12
remaining family rows across seven Tags have direct Tag policy-editor
provenance. That evidence proves the deliberately selected family but does not
prove All, Only, or All-except value scope. The compiler therefore emits nine
canonical default `allowed_dimension` records with
`value_scope=unreviewed`. They remain visible as **Value scope needs review**,
and `allows_value` fails closed for every candidate until a personal reviewed
scope overrides the default. Reset returns to that same unreviewed default. The
three Color, Size, and State rows on `4_toes` stay compatibility-only because
their reverse-review provenance records `striped` as the subject and merely
preserved those unrelated families. The complete 20,608-record inventory now
has 20,511 represented records and 97 additions: three Allowed Details
carryovers, four modifier values, ten inline constraints, and 80 Category Base
organization records.

**Shipped modifier-composition default application (2026-08-11):** all four
remaining inline modifier values form one reviewed shipped composition example:
Color on `blue_shirt`, Pattern on `striped_shirt`, and both slots on
`blue_striped_shirt`. Each source now records exact field-level value, canonical
family, Base Tag, normalized composed name, review source, and review time. The
checked compiler emits one layered default `modifier_value` record per slot and
keeps the inline literal unchanged as an old-reader projection. Stable Tag
values require reviewed family authority; legacy literals require one exact
unambiguous registry match. Missing, stale, ambiguous, unsupported, or
duplicate-family evidence remains compatibility-only. Runtime composition
suppresses an inline literal only when an active canonical slot owns that exact
value, so unrelated exceptional and future values remain preserved. The full
20,608-record inventory now has 20,515 represented records and 93 additions:
three Allowed Details carryovers, ten inline constraints, and 80 Category Base
organization records. All 1,678 repository tests pass; the checked compiler is
current, all 27 release-documentation/source checks pass, and the complete
175-view synthetic release matrix reports zero layout issues.

**Shipped contextual-constraint default application (2026-08-11):** all ten
remaining inline findings have now been semantically reviewed. Nine are valid
contrary pairs: the four `dull` pairs plus `large`/`small` and `long`/`short`
apply only to the same object, while `uncensored` versus `censored`,
`bar_censor`, or `blank_censor` applies to the image. Each source records exact
field-level endpoint, scope, label, reason, review source, and review time. The
checked compiler emits canonical default `scoped_constraint` records using the
same stable IDs as the compatibility pairs, so existing personal overrides
remain above the new defaults. Inline values stay as old-reader projections and
are suppressed only for their represented pair. The tenth legacy relationship
was contradictory data rather than constraint authority: `two-tone` is now a
reviewed Broader Tag child of `multicolored`, and the incorrect conflict
projection is removed. The 20,608-record inventory now has 20,525 represented
records and 83 additions: three Allowed Details carryovers and 80 Category Base
organization records. All 1,681 repository tests pass; the checked compiler is
current, all 27 release-documentation/source checks pass, and the complete
175-view synthetic release matrix reports zero layout issues.

**Shipped Category Base default application (2026-08-18):** all 98 current
explicit-own Category Base policies compile into stable, layered
`category_base` defaults with exact Category and Tag endpoints, organization
scope, policy, projection source, and compiler provenance. The source Category
fields remain unchanged for old readers. Exact-name matching also recognizes a
legacy literal modifier value when one canonical stable Tag endpoint has that
same normalized name; an ambiguous or different value remains unrepresented.
The subsequent reviewed compatibility reconciliation replaces the ten findings
at their semantic source. `4_toes` now projects an explicit no-details policy
instead of three unrelated modifier families. Bokeh, double-parted bangs, low
twin braids, short gradient grey hair, two-tone fur, and yellow fur project their
most direct reviewed parents, and redundant broad implications are removed.
Exact old values and the accidental Allowed Details provenance act as build-time
stale guards. At this checkpoint the compatibility inventory contained 21,292
records and all 21,292 were represented. The canonical default store contained
29,495 compiled records plus eight independently managed records.

**Mutable Category Base projection retirement (2026-08-19):** user Category
schema v6 no longer stores `base_tag_id` or `base_tag_policy` when any layered
canonical record represents that Category, including deliberate disabled or
ambiguous history. An unrepresented legacy projection remains byte-semantic
input until the person reviews it. Category Workspace saves the Category and
relationship files under the existing recovery boundary, and read-back
materializes a bounded in-memory compatibility view for remaining record-field
adapters. Knowledge Pack export and removed-vocabulary history reconstruct that
view explicitly; schema-v8 import removes represented fields only after its
canonical relationships are staged. Removing a referenced Base Tag records a
safe disabled `inherit` or `none` policy, so compatibility cannot turn the
retired `own` target into ambiguous runtime authority. At this first retirement
boundary, shipped Category fields still remained the deterministic compiler
input; relocating that source, retiring the in-memory adapter, and the combined
release-scale gate remained open.

**Shipped Category Base source relocation (2026-08-19):** the 98 reviewed
canonical `category_base` records are now retained deterministic compiler input
instead of output regenerated from Category compatibility fields. Compilation
validates their stable IDs, endpoints, reviewed default layer, organization
scope, `own` policy, current labels, and live Tag and Category identities, and
migrates the obsolete compiler marker without changing relationship identity.
Shipped Category schema v3 omits the represented `base_tag_id` and
`base_tag_policy` fields while leaving unrepresented `none` and `inherit`
policies intact. The compiler materializes the bounded compatibility adapter
from canonical relationships before modifier composition, so current effective
behavior is unchanged. The remaining inventory contains 21,194 records and all
21,194 are represented; the canonical default store contains 29,397 generated
records plus 106 independently managed reviewed records. Retiring the in-memory
adapter, remaining projections, and the combined release-scale gate remain open.

**Ordinary Category Base adapter retirement (2026-08-19):** registry
configuration now publishes only a canonical relationship index and never
rewrites Category record fields. Direct policy and inherited effective-Base
queries serve Category Workspace, its Qt editor, suggestion/modifier services,
startup refresh, duplicate merge, Tag removal, Category merge/delete/default
restore, and semantic verification. Workspace staging clears represented raw
fields and compares normalized projection-free records during read-back, while
unrepresented legacy values remain unchanged until review. The mutating adapter
is gone; only explicit Knowledge Pack and removal-history serializers construct
old-reader payloads. Category pack export also retains shipped-base fingerprints
for disabled Categories, preventing an unchanged disable decision from being
held as false default drift. Other projection kinds, historical-output coverage,
and the combined release-scale gate remain open.

**Mutable Tag semantic projection retirement (2026-08-19):** user Tag schema
v8 omits represented `relations.parent` and `relations.implies` fields. Layered
canonical Broader Tag and Also Means records remain ordinary authority; Tag
Details, Category Workspace, duplicate merge, and removal/restoration normalize
represented mutable records before save and compare the same projection-free
form during semantic read-back. Unrepresented legacy fields remain intact.
Knowledge Pack export and removal-history archives deliberately reconstruct the
old-reader view, pack import strips represented fields only after relationship
staging, and lifecycle stale checks fingerprint that explicit compatibility
payload. Shipped Tag compiler-source relocation, other projections and adapters,
historical-output coverage, the person's local real-policy review, and the final
combined release-scale gate remain open.

**Shipped Tag semantic source relocation (2026-08-19):** foundation,
community, and promoted Tag layers are now schema v2 and contain no
`relations.parent` or `relations.implies` fields. Before retirement, the
deterministic build validates that every effective nonempty projection agrees
with active canonical authority; superseded lower-layer fields are then removed
as non-authoritative history. The 49 former inline-compiler records—38
specificity and 11 entailment relationships—retain their stable IDs and become
reviewed canonical compiler input with an explicit authority marker. The
ordinary resolver also treats an inline implication already covered by the
source's canonical specificity target as represented, including when that
canonical record is disabled, so stale fallback cannot revive a detached broad
fact. Shipped compilation publishes the current reviewed semantic graph before
building modifier compositions, preserving both reviewed `blue striped shirt`
slots without consulting removed fields. Knowledge Pack and removal-history
serialization remain explicit compatibility boundaries, while user/imported
unrepresented values remain intact. The report-only inventory contains 21,044
records and all 21,044 are represented; the canonical default store contains
29,348 generated records plus 155 independently managed reviewed records.
Other projection kinds, the person's local real-policy review, historical-
output coverage, and the final combined release-scale gate remain open.

**Shipped reusable-modifier source relocation (2026-08-19):** foundation,
community, and promoted Tag layers are schema v3 and contain no
`relations.attributes`, `allowed_modifier_groups`, or corresponding
field-provenance projections. The checked build first validates every one of
the four effective legacy composition slots and fifteen effective legacy
policies against active canonical authority. Eleven former Allowed Details
compiler records and two former Modifier Value compiler records retain stable
IDs and become reviewed canonical input with explicit authority markers; the
six overlapping semantic-audit records remain cohort-generated. Mutable user
projections and exceptional, unknown, ambiguous, or out-of-policy values remain
unchanged. The report-only inventory contains 21,025 represented records—20,973
declared aliases and 52 scoped constraints. The canonical default store remains
29,503 records, now divided into 29,335 generated and 168 independently managed
reviewed records. Public-source character-variant validation also follows
canonical specificity instead of requiring a removed inline parent. Mutable
modifier projection storage/adapters, scoped constraints, the person's local
real-policy review, historical-output coverage, and the final combined release-
scale gate remain open.

**Mutable reusable-modifier projection retirement (2026-08-19):** user Tag
schema v10 omits represented `relations.attributes`, `allowed_modifier_groups`,
and their field-provenance records. Canonical Modifier Value and Allowed Details
relationships remain ordinary authority, while unresolved exceptional, unknown,
ambiguous, out-of-policy, and future values stay stored as compatibility input.
The focused writers, Category Workspace, duplicate merge, Tag removal/restoration,
and Knowledge Pack import normalize represented mutable records before save and
compare the same projection-free form during read-back. Knowledge Pack export
and removal-history archives deliberately reconstruct the old-reader view.
Disabled tag-removal relationship records remain reversible lifecycle evidence
and do not resolve as live modifier slots. Scoped constraints, the person's
local real-policy review, historical-output coverage, and the final combined
lifecycle/scale gate remain open.

**Mutable scoped-constraint projection retirement (2026-08-19):** user Tag
schema v10 omits each `relations.conflicts` pair and matching provenance entry
represented by layered canonical scoped-constraint authority. Disabled or
unreviewed canonical history still suppresses stale inline fallback, but only an
active reviewed record enters the explicit old-reader view. Unrepresented
legacy, unknown, and future pairs remain stored. The constraint writer and
ordinary Tag relationship writers preserve this form; Category Workspace,
duplicate merge, removal/restoration, and Knowledge Pack import maintain it
through read-back and recovery. Pack export and removal-history archives alone
reconstruct the active compatibility view. Conflict-rule member projections,
the person's local real-policy review, historical-output coverage, and the final
combined lifecycle/scale gate remain open.

**Shipped scoped-constraint source relocation (2026-08-19):** foundation,
community, and promoted Tag layers are schema v4 and contain no
`relations.conflicts` or `constraint_provenance` fields. Before stripping those
fields, the checked build requires independently reviewed canonical
scoped-constraint authority for all 24 effective inline pairs and deliberately
ignores the legacy inline compiler as proof. Four redundant modifier-pair
compiler records are removed, leaving one canonical relationship per reviewed
contrary meaning and 50 scoped constraints total. Mutable old-profile values
and the 28 `conflicts.json` member descriptions remain compatibility input.
The report-only inventory contains 21,001 represented records—20,973 declared
aliases and 28 conflict-rule descriptions—and the canonical default store
contains 29,331 generated plus 168 independently managed reviewed records.
Mutable represented Tag projections/adapters are retired separately in schema
v10. Conflict-rule projection retirement, the person's local real-policy
review, historical-output coverage, and the final combined lifecycle/scale gate
remain open.

**Shipped conflict-rule member projection retirement (2026-08-19):** shipped
`conflicts.json` schema v3 retains the 28 stable diagnostic rule IDs, canonical
relationship IDs, scopes, labels, severities, notes, and per-image accepted-
exception identities but no flat Tag-member lists. Before retirement, the
checked validator proves that every projected member resolves to exactly one
branch of its active reviewed canonical scoped constraint, including descendants
such as the reviewed Hair Length branch. The default compiler now rejects a
reintroduced member list, missing or duplicate canonical relationship, unknown
member, incomplete branch family, or scope drift. Runtime diagnostics resolve
all effective members through canonical relationships and fail closed when that
authority is unavailable. Projection-free shims no longer enter legacy
migration, reducing the report-only inventory from 21,001 to 20,973 represented
declared aliases. The canonical store remains 29,331 generated plus 168
independently managed records. At that source-retirement checkpoint, the
person's local real-policy review, historical-output coverage, and the final
combined lifecycle/scale gate remained open.

**Historical Tag-relationship output gate (2026-08-19):** one shared serializer
now reconstructs the canonical old-reader `aliases`, `parent`, `implies`,
`attributes`, `allowed_modifier_groups`, and `conflicts` view for Knowledge Pack export,
removed-vocabulary archives and restoration checks, and Category Workspace
recovery snapshots. Ordinary mutable storage remains projection-free. A checked
audit evaluates the current effective default graph through both the current
serializer and the pre-retirement implementation at Git checkpoint `b3287b18`;
both produce 12,148 projected Tags, 8,094 alias lists, 5,444 parents, 1,182
modifier-value lists, 1,408 implications, 138 Allowed Details policies, 69
conflict lists, and digest
`f4d921d064894ac8c63140e1d0e21ab02b87756338628d6d36c89d72a71f3db4`.
Exact sentinels separately preserve format-v1 through format-v4 profile output,
including their historical omission of context and their differing hierarchy
reduction. Current-default removal comparison explicitly requests the complete
old-reader relation shape, so projection-free shipped data remains a current-
default recovery source instead of being mistaken for an archived override.
This completes current Tag-relationship historical-output coverage.

**Alias projection retirement (2026-08-19):** foundation, community, and
promoted Tag layers advance to schema v5, mutable user Tags advance to schema
v11, and fully represented ordered aliases no longer remain in ordinary Tag
records. Pre-order user aliases retain inline order until explicit alias review. A
separate reviewed `tag_aliases.json` preserves exact compiler/recovery input,
including removed and historical collision-tail identities, while compilation
filters that source through the live lifecycle graph. Ordinary alias, semantic,
Modifier Value, Allowed Details, maintainer promotion, Category Workspace,
merge, removal/restoration, default-sync, and Knowledge Pack writers publish
canonical alias authority before Tag storage. Explicit bulk serializers build
the alias index once and
reconstruct historical order; merge-donor redirects remain lookup compatibility
and are not misreported as old Tag aliases. A backup-first checked migration and
future reviewed/community writers update the source and projection-free layers
atomically. The report-only Tag/Category/conflict inventory is now empty rather
than retaining 20,973 already-represented aliases.

Each legacy relationship is classified as identity, base/specificity,
entailment, advisory association, scoped constraint, modifier composition,
organization-only, contradictory, ambiguous, or unsupported. Category
membership and category-base inheritance default to organization/build-policy
roles unless an explicit reviewed semantic relation proves more. No lexical or
category inference is promoted during migration.

The preview reports exact additions, deduplications, changed effective behavior,
holds, legacy compatibility projections, downstream image/conflict/search/
caption effects, and rollback scope. Applying uses a backup and operation
journal, preserves stable IDs and layer ownership, verifies semantic read-back,
and restores all touched files on failure. Old readers and saved profiles retain
their documented compatibility view until their explicit retirement gate.

The modifier portion begins with a read-only inventory of every exact canonical-
name or declared-alias match against shipped legacy values. Each row names the
stable Tag ID, current Category, legacy value/family, effective category-backed
authority, suggested stable family, ambiguity, and source fingerprint. Matched
and shared values plus unmatched legacy values that may represent exceptional
non-Tag data remain explicit. Opening and filtering the report never writes. A
separate decision preview revalidates the candidate and every source file, then
records one canonical reviewed `modifier_role`: Tag to reusable-family Category
for retain/change-family, or Tag to the explicit Ordinary state. One stable
relationship ID is reused per Tag, unknown fields survive, and a changed
decision appends the prior decision and fingerprints to audit history. The
normal relationship override service supplies destination stale protection,
backup, semantic read-back, rollback, and restored in-memory state after a
failed save. Tags and Categories are not rewritten. Runtime resolution checks
this explicit decision before Category inheritance; the legacy lexical match
never becomes authority, and damage to the canonical store fails matching Tags
closed as ordinary rather than silently restoring that fallback.

**Modifier-decision candidate verification (2026-08-06):** all 113 affected
modifier, relationship, Knowledge workbench, documentation, and versioning
tests pass in 78.84 seconds. The focused gate includes 20,000 explicit role
resolutions, source and destination drift, corrupted read-back with exact disk
and live-store restoration, Tag Details refresh, damaged-store fail-closed
behavior, and bounded report paging. The 1,180x720 migration report, 760x560
decision preview, and 1,120x720 universal-workspace read-only state each pass
the shared layout inspector with no findings and passed direct visual review.

The typed-composition candidate uses one deterministic relationship ID per Tag
and stable modifier family. Its stable value Tag or explicit family-scoped
**Not set** endpoint records accept, reject, manual-choice, and clear provenance;
later reviews retain prior record fingerprints and decisions. The effective
resolver applies default/user precedence, suppresses represented inline values,
and leaves unrepresented exceptional or forward-compatible values exact. Tag
Details is the sole ordinary writer for this kind. The universal workspace
shows both canonical and inline records read-only and hands the source Tag back
to Tag Details. Saving writes the user relationship layer and old-reader
`attributes` projection under one pending recovery manifest, verifies both
files and the effective slot, and restores both exact prior files plus live
state on failure or interrupted startup. Unavailable relationship or Modifier
Role authority fails edits closed without hiding the compatibility view.
All 1,388 repository tests pass in 311.75 seconds. The focused gates cover 103
modifier/Tag Details/workspace cases plus 125 relationship lifecycle,
merge/removal, documentation, public-source, and versioning cases. The 980x969
Tag Details and 1,120x720 workspace captures fit the supported 1080p boundary;
direct inspection finds no material clipping or overflow and confirms that the
workspace fields/save path are disabled while the Tag Details handoff remains
enabled. The generic offscreen text metric check reports only uniform two-pixel
label-padding warnings across existing and new buttons.

The allowed-policy candidate uses deterministic `allowed_dimension` IDs for
each Base Tag/family and a distinct explicit no-details state. The effective
resolver applies reviewed user/default layers first, then disclosed inline
compatibility or exact foundation policy, followed by Base Tag inheritance. It
retains stable family order, provenance, prior record history, disabled default
overrides, unknown future families, and policy fingerprints. Tag Details and
the reverse modifier-compatibility workspace are clients of this same service;
the reverse inventory contains only direct policy owners, labels its exact
canonical, compatibility, foundation, migration, or missing-provenance source,
and pages 200 rows at a time. One transaction writes the user relationship
layer and old-reader `allowed_modifier_groups` projection, verifies both files
and the effective result, and restores both exact prior files plus live state on
failure or interrupted startup. Saved reverse batches retain per-Tag add/remove
provenance and support exact stale-checked undo. The universal workspace shows
canonical and projected policies as one read-only row with a Tag Details
handoff. The focused 106-test modifier-policy, composition, Knowledge
workbench, relationship-workspace, recovery, and 20,000-canonical-policy gate
passes in 71.46 seconds. All 1,398 repository tests pass in 322.99 seconds; the
additional workspace/startup and public-source/documentation/versioning gates
are green. User live review approved the candidate on 2026-08-07.

The evidence-review continuation makes that reverse inventory a deliberate
retain-or-remove audit rather than a source label alone. Reviewed canonical and
exact foundation families are substantiated. Inline compatibility, migration,
unreviewed canonical records, and canonical reverse batches that preserved a
different or unrecorded family remain findings. **Retain as Reviewed** writes
the exact reviewed family ID; **Remove Selected** removes it. Other families on
the same Base Tag retain their value and prior evidence state, so reviewing
Pattern cannot silently certify Color, Material, or another family. Both
decisions use the existing staged, stale-guarded, atomic, recoverable, undoable
batch. The audit exposes a selected record's stable ID, complete current family
set, source, provenance, evidence reason, and staged outcome in visible text.
Its bounded **Review and Save** preview lists every affected stable ID and its
current/resulting family set before **Apply Exact Batch** writes reusable System
Knowledge. Image Knowledge and external projections stay outside that
transaction. An unavailable staged Base Tag blocks the whole preview/save; it
cannot be dropped into a misleading partial success. No category, lexical,
anatomy, count, action, identity, rating, or broad semantic resemblance selects
a decision or establishes authority.

An **exact foundation** Allowed Details fallback means that the stable Tag's
canonical name or one declared alias exactly identifies the shipped foundation
concept. `concept_id` remains reusable-subject/classification knowledge for
composition and curation, but it does not by itself certify that every
classified Tag owns the concept's modifier policy. Thus `pants` may receive the
exact shipped Pattern fallback, while `black pants`, `6 arms`, or `alcohol`
cannot become direct Pattern-policy owners merely because older curation linked
them to `pants`, `body`, or `object`. A real missing Base Tag may be created from
the reverse workspace through the shared exact-identity workflow; creation only
returns a stable Tag to the staged review and does not save an Allowed Details
decision until the bounded batch is reviewed and confirmed.

Retirement happens only after the writer/consumer matrix contains no unplanned
legacy writes, every supported consumer reads the canonical effective result,
and the compatibility projection plus rollback gates pass. Hiding a legacy
control without migrating its data, or presenting a typed workspace that omits
effective legacy records, does not satisfy migration.

The bounded modifier-consumer retirement uses that gate without deleting
compatibility data prematurely. `BUG-115` supersedes the earlier Related Tags
consumer: composition values remain available to Tag Details, projections, and
generation, but do not become standalone image-fact suggestions. Tag Details
also derives the restore-to-inherited action from the direct canonical user
policy, not projection presence. Composition consumers reuse the canonical
index rather than rebuilding it for each Tag. Projection storage, report-only inventory,
lifecycle synchronization, historical output, and old-reader support remain for
their explicit retirement gate. The bounded gate passes all 226 affected
consumer, image-batch, modifier, Allowed Details, Tag Details, relationship-
workspace, documentation, public-source, encoding, and versioning checks. Focused 980 x 650
geometry for a canonical policy with no inline projection has no visible
clipping or overflow; automated widget assertions establish its text and state
because the offscreen renderer substituted square glyphs.

The foundation candidate now routes the shipped Hair Length diagnostic through
the same reviewed branches used by training projection: `long hair`, `very long
hair`, and `absurdly long hair` are compatible on one branch, while Short,
Medium, and Long branches remain contrary for the same character. The legacy
rule ID and per-image accepted-exception identity remain stable. Applying the
remaining legacy migration is still report-only until its additions,
deduplications, downstream effects, and rollback are approved together.

The first post-foundation migration slice treats inline conflict links as an
explicit compatibility projection. Tag Details resolves that projection
symmetrically but cannot modify it. Saving a reviewed inline pair in the
universal workspace requires a concrete image/character/object/context scope,
creates canonical typed authority, and updates `relationships.json` and
`tags.json` under one pending recovery manifest. A failure restores both files;
startup restores any interrupted pending transaction before System Knowledge is
loaded. Disabling the typed record removes its projected pair from both members,
and resetting a migrated override restores the exact prior directional inline
payload. These guarantees apply only to this bounded writer/consumer slice;
remaining compatibility writers and readers stay open in the matrix above.

The second post-foundation slice applies that authority boundary to duplicate
Tag identity merges. The preview lists all effective typed records whose Tag
endpoints are in scope and separately identifies relationships that will be
retired. A donor endpoint in either the default or user layer becomes the live
survivor endpoint through a user override, preserving stable relationship IDs,
versions, unknown fields, prior endpoints, and merge provenance. If several
members of one relationship merge, duplicate endpoints are removed while a
valid two-or-more-member remainder stays active. A relationship that truly
collapses to self is disabled and retains the donor as an ignorable
`merged_tag` history endpoint; an exact semantic duplicate is disabled with its
surviving relationship ID. Endpoint overlap with different reviewed details or
conditions blocks for relationship review. Projection-owned constraints remove
the old pair and rebuild the surviving reciprocal inline projection in the same
transaction.
`tags.json`, user `relationships.json`, user Categories, and optional Character
Knowledge files share one stale guard, pending manifest, backup, semantic
read-back, exact rollback, and startup recovery. Default relationships remain
immutable; their remapped record is materialized in user authority. This closes
only duplicate identity merge in the lifecycle matrix.

The third post-foundation slice applies the same authority boundary to explicit
Tag removal. The preview lists every affected effective relationship ID and
separately names records that will be retained as disabled history. An
undirected family or directed target list loses only the selected Tag endpoint
when at least two valid endpoints and the original directed source remain. A
collapsed relation or one whose directed source is removed keeps its stable ID
and converts the selected live endpoint to `removed_tag`; exact prior endpoints,
unknown fields, version, and removal audit remain available. Exact semantic
duplicates retire with their surviving relationship ID, while overlap with
different reviewed details or conditions blocks for canonical review. Default
records remain immutable and materialize as user overrides. Projection-owned
constraints remove affected old pairs and rebuild the surviving reciprocal
inline projection.

`tags.json`, user Categories, Patterns, and user `relationships.json` share the
Category Workspace stale guard, pending manifest, backup, semantic read-back,
exact-byte rollback, persisted Undo, and startup recovery boundary. A reviewed
association, or any direct stable-ID/exclusion link from a Character Source,
Character Identity, or Character Outfit that still resolves to the selected Tag, blocks before any write;
that separate authority is never rewritten implicitly. The existing explicit
Image Knowledge removal safeguard remains unchanged. This closes only Tag
removal in the lifecycle matrix.

The fourth post-foundation slice retires the remaining Knowledge curator and
Automation safe-fix conflict writer. Reviewed exact female and male count
families plus `solo` versus each supported multiple-subject value now ship as
canonical symmetric `scoped_constraint` records with explicit image scope and
stable Tag endpoints. The active typed evaluator sees those rules without a
maintenance write. Existing directional inline links remain a disclosed
compatibility projection and resolve to the shipped family in the universal
workspace; curation still records the reviewed subject kind/count properties
but cannot create new `TagRecord.conflicts` entries. This closes the
curator/batch writer boundary only. Direct-pair consumers, conflict-rule family
migration, other relationship kinds, and the complete scale/recovery gate
remain open.

The fifth post-foundation slice migrates the newly canonical subject-count
families through the active conflict-rule consumer. The ten existing diagnostic
rule IDs remain stable, so saved `accepted_conflict_rules` exceptions and
review history keep their exact identity, while the compatibility `tags` arrays
are no longer evaluation authority. Image-wide evaluation, Dataset candidate
review and decisions, Rules & Automation diagnostics, AI confirmation, and the
shared Automation engine resolve effective typed endpoints and current Tag
names. Saving, disabling, or resetting a relationship publishes the existing
broad System Knowledge refresh, invalidates relationship-aware Automation
caches, reloads Dataset/Ingest consumers, and exits a stale in-progress
conflict batch. A missing, unreviewed, disabled, or damaged typed record returns
no result instead of silently reviving its former flat rule. This closes only
the canonical subject-count conflict-rule consumer family. Direct inline-pair
consumers, untyped conflict-rule families, other relationship kinds, and the
complete scale/recovery gate remain open.

**Subject-count conflict-consumer candidate verification (2026-08-06):** all
1,344 repository tests pass in 344.29 seconds. Focused authority/cache tests,
the complete 113-test relationship-workspace and shared-page behavior set, and
144 neighboring Image Knowledge, batch, AI, and preparation tests pass. This
slice changes no Qt layout; automated verification is sufficient for the
consumer and refresh boundary.

The sixth post-foundation slice retires direct inline-pair decisions from the
two remaining image-facing readers. Related-Tag suggestions and Image Knowledge
tag batches resolve canonical constraints by stable relationship ID and
applicable image, same-character, or same-object scope. A canonical record that
owns an inline projection suppresses that pair even when disabled or
unreviewed, so compatibility data cannot become a second runtime authority.
One-sided, not-yet-migrated pairs remain symmetric only through the centralized
TagDatabase compatibility index; neither consumer reads `TagRecord.conflicts`.
Batch review keeps diagnostic rules and their accepted per-image exceptions in
their existing authority, deduplicates a rule already represented by the
canonical resolver, and uses the canonical relationship ID for newly migrated
constraint explanations. If the canonical relationship store is damaged, the
resolver returns no result and does not fall back to inline data. This closes
the image-facing direct-pair decision boundary only. Inline projection storage,
migration/search presentation, lifecycle transactions, untyped conflict-rule
families, and the complete scale/recovery gate remain open.

**Image-facing constraint-resolver candidate verification (2026-08-06):** all
1,352 repository tests pass in 326.22 seconds. The focused 38-test resolver and
consumer set, 119 relationship and lifecycle tests, 216 neighboring Image
Knowledge/UI tests, and deterministic public-source export check pass. This
slice changes no Qt layout; automated verification is sufficient for the
bounded authority migration.

The seventh post-foundation slice migrates the last three flat conflict-rule
families. `solo` versus `multiple characters` and the four content-rating Tags
are canonical image-scoped constraints. The sixteen reviewed animal-ear species
form one canonical same-character constraint, so two species on one character
conflict while different characters may retain different species. The existing
recognized `multiple characters` term now has a shipped stable subject-count
identity and exact endpoint. Every one of the 14 diagnostic rules retains its
stable rule ID, label, severity, and accepted per-image exception history while
resolving effective typed endpoints and current Tag names. The flat `tags`
arrays remain only as compatibility descriptions. Missing, disabled,
unreviewed, or damaged typed authority returns no diagnostic instead of
reactivating the old list. This closes the untyped conflict-rule family boundary
only. Inline projection migration/retirement, other relationship kinds, and the
complete scale/recovery gate remain open.

**Final conflict-rule family candidate verification (2026-08-06):** all 1,357
repository tests pass in 319.81 seconds. Focused gates include 24 canonical
evaluator/workspace tests, 80 batch/Automation/AI consumer tests, 113 shared
application/relationship-UI tests, and 73 relationship, distribution,
documentation, and versioning checks. This slice changes no Qt layout;
automated verification is sufficient for the bounded authority migration.

**Tag-removal lifecycle candidate verification (2026-08-06):** the complete
repository gate passes 1,335 tests in 343.40 seconds, including all 54 Category
Workspace tests. A focused 900×640 supported-1080p remove-everywhere preview
reports no clipped or out-of-window controls with the canonical relationship
and retirement summary.

**Removed-vocabulary restoration candidate (2026-08-07):** local removal now
persists the complete recoverable batch and restoration validates identity,
dependency, related-record, default, and canonical-graph drift before one
multi-file transaction. Search/review is bounded to 200 visible rows and all
tombstone-aware Tag ingress uses the same archive-aware authority. Portable
archive transfer remains open under `KM-04`. All 1,427 repository tests pass in
363.09 seconds, the 185-test affected boundary passes in 110.91 seconds, and the
focused 1,040 x 680 supported-1080p review capture has zero layout findings.

**Canonical-relationship pack candidate verification (2026-08-07):** all 164
affected relationship, promotion, merge, workspace, public-source, and
versioning tests pass in 93.01 seconds. The complete repository run exercised
all 1,459 tests: 1,458 passed, and its only failure was the unchanged core test
contract still expecting pack schema 6. After aligning that assertion with
schema 7, the invalidated case passes in 1.04 seconds; no application code
changed after the complete run. A focused 1,080 x 680 import-preview capture
reports zero layout findings and no horizontal scrolling.

**Non-relationship record-lifecycle candidate verification (2026-08-07):**
field-level default sync, selected-field/whole-record restoration, exact
schema-v8 record decisions, legacy pack compatibility, cross-install remapping,
rollback/startup recovery, unknown fields, and 20,000-record bounds pass the
affected core/UI boundary. Deterministic public export/import and versioning
pass all 7 focused tests. The complete repository run passed 1,472 of 1,473
tests; its only failure was the unchanged schema-7 core assertion. After that
test was aligned with schema 8 and fail-closed local-record authority, the
invalidated case passes in 0.84 seconds with no later application change.
Focused 1,080 x 680 captures retain fixed actions and bounded tables without
horizontal scrolling; matching Qt tests verify exact text and state because the
offscreen renderer lacked readable glyphs.

The Knowledge Pack content-review continuation replaces the hard-coded export
boundary and blanket rejection of lower declarations with one exact,
stale-guarded review. Distinct portable Tag identities, complete removed
records, Tag endpoints in relationships, and concrete Knowledge-rule sources
and targets resolve through reviewed Tag or Category sensitivity. Unknown,
ambiguous, legacy-ID-only, Character, Outfit, Pattern, or otherwise unrated
content requires the conservative **Explicit** boundary. Setup may author a
lower reviewed boundary only from that current plan; direct exports remain
Explicit. Import independently recomputes the minimum from the untrusted
archive plus exact local dependencies and holds the whole pack when the
declaration is lower. Both export and import use a 200-row bounded review to
show content-rating evidence and each Knowledge rule's sources, target, scope,
enabled state, review requirement, and Add/Override/Disable effect. The review
changes no System Knowledge, Image Knowledge, images, Metadata, or projections.

**Curator/batch writer-retirement candidate verification (2026-08-06):** all
1,338 repository tests pass in 344.16 seconds. The focused 18-test curator,
typed-evaluator, compatibility-workspace, and prior behavior gate passes. This
slice changes no Qt layout; automated verification is sufficient for its
default-data and writer-retirement boundary.

**Identity-merge lifecycle candidate verification (2026-08-06):** the pre-final
complete 1,324-test repository gate passed in 344.99 seconds. After the final
preview wording and overlap-safety adjustments, all 67 affected identity-merge,
relationship, and Category Workspace tests pass. The focused 860x620
supported-1080p merge preview reports
zero layout findings and discloses the canonical relationship and retirement
counts without expanding beyond its bounded height.

**Constraint-authority candidate verification (2026-08-06):** the full 1,317
repository-test gate passed in 341.58 seconds. The final bounded status-wrapping
and canonical-validation corrections pass all 12 affected relationship and Tag
Details tests. Bounded themed inspection reported no layout findings in the
focused 1,151x720 constraint workspace or 980x650 Tag Details relationship view,
and Tag Details required no horizontal scrolling.

### Approved bounded foundation

The approved `v0.62.0` checkpoint includes the versioned default/user relationship store,
unknown-field round trips, validation, stale-write protection, verified backup
and recovery, a read-only legacy adapter, the universal relationship workspace,
the Hair Color/Hair Length pilot, scoped diagnostic conflict evaluation, and
format-v4 training profiles with all three hierarchy policies and exact audit
fingerprints. Format-v3 snapshots restore **As Confirmed** and preserve their
historical fingerprints. Existing legacy specificity parents continue to inform
projection until migration.

The schema-v6 secondary-context candidate now covers persisted per-image
contexts, universal-editor movement/Undo/save, search, context-scoped conflicts
and related suggestions, and explicit format-v5 projection while historical
formats remain unchanged. Still pending under the open roadmap owners are its
final user gate, broader migration application and legacy-field retirement,
non-relationship field/tombstone priority, remaining implication/search/organization/
suggestion consumers, complete version/form/species editors, scale gates, and
the full acceptance matrix below. The workspace preserves future relationship
kinds and exposes the supported cross-entity endpoints, but that does not claim
all downstream consumers have migrated.

**Checkpoint verification (2026-07-31):** all 951 repository tests passed; the
complete 159-view full 1080p Qt release matrix reported zero layout issues; and
the new relationship workspace was separately inspected at 1080p in its
default, specificity, and override-capable layout. This evidence covers the
approved bounded foundation and is not a completion claim for `KM-04`.

## Verification and completion

Focused verification covers:

- aliases, collisions, redirects, tombstones, and identity merges;
- Character Source, character, outfit, version/form, associated-character, and
  species/trait endpoint links without authority flattening;
- direct/transitive specificity and entailment, bounds, cycles, and
  contradictions;
- single- and multi-valued dimensions, specialization branches, composites,
  missing targets, and reviewed exceptions;
- same/different/unknown character and object ownership;
- Main Scene, Seen Through, Reflected, Screen, and Picture contexts;
- Hair Length allowed/contrary/export outcomes and beach-through-window search,
  organization, conflict, and caption outcomes;
- all three hierarchy policies, per-fact decision traces, old profile snapshots,
  manifests, and no Image Knowledge mutation;
- default, enabled-pack, disabled-pack, user override, restore, and drift cases;
- stale, read-only, corrupted, cancelled, interrupted, rollback, and retry
  behavior;
- bounded interaction above 20,000 Tags and cold/warm 10,000-image evaluation;
  and
- keyboard, screen-reader, light/dark/color-blind/high-contrast, and supported
  1080p empty/current/ambiguous/conflicting/migration/error states.

Implementation completed in bounded checkpoints: behavior-preserving resolver,
canonical schema and migration, Hair/context evaluator pilots, relationship-
aware training projection, unified workspace, legacy-consumer retirement, and
the final real-policy reconciliation. The completion gate covers failed and
interrupted writes, rollback and restoration, drift rejection, Knowledge Pack
layering, semantic and alias bounds above 20,000 records, and cold/warm core
relationship evaluation across 10,000 synthetic images. It changes no UI,
Image Knowledge, Metadata, raw evidence, or image files, so no visual/layout or
full application-suite run is required for this final data/core slice.

## Other Name completion source boundary

Free-text token entry settles its transient input before notifying subscribers.
A consequence dialog may move focus and fire editingFinished; that must not alter
the original guard snapshot or emit a second identity action. Tag status updates
use the existing explicit footer refresh when collapsed text does not relayout.
[Connected source evidence](LEARNING_TAG_OTHER_NAMES.md) covers canonical attach,
reviewed empty-coverage removal and unavailable-coverage refusal. It grants no
actual image rewrite, native or independent novice acceptance.
