# Dynamic SDXL Tag builder contract

**Roadmap owner:** `AUT-07`
**Status:** Complete. The shipped workflow includes bounded discovery, format-v2
stable-chip assembly and editing, complete multi-slot subset expansion, explicit
selection, versioned approval, reviewed Category Base and multi-dimension
organization, parameterized owner-scoped export projection, bounded association
suggestions, separately approved generation and fact-expansion policies, and
restart-safe history/Undo.

This contract defines the Automation workflow for deliberately building
reusable System Knowledge from reviewed tag templates. It extends the
[Automation workbench](AUTOMATION_WORKBENCH.md),
[Knowledge architecture](KNOWLEDGE_ARCHITECTURE.md), and shared
[UI and data design contract](UI_AND_DATA_DESIGN.md). The roadmap remains the
source of truth for priority, dependencies, and completion.

## Purpose and authority

The builder creates reusable SDXL Tag vocabulary. It does not add generated tags
to any image, confirm external evidence, or write TXT, embedded Metadata, or file
locations. Those remain separate Image Knowledge and Automation operations.

A template combines:

- one or more literal reviewed tag anchors selected as chips by stable ID;
- typed wildcard/value sets already owned by the Automation rule repository,
  such as `{color}`, `{material}`, or `{pattern}`; and
- visible separators and token order.

For example, `{color} {material} panties` uses `panties` as the anchor and
expands reviewed color and material values. `{color} {pattern} shirt` uses
`shirt` as the anchor. Free text may be used only for visible formatting tokens;
it cannot impersonate an unresolved tag or wildcard reference.

Multiple literal anchors represent a reviewed composite, not several untyped
parents. A generated or matched Tag retains one primary **Base SDXL Tag** when
one anchor supplies the specialization hierarchy, while every additional
literal anchor remains a typed stable-ID component or implication relationship.
If no primary anchor is unambiguous, the preview asks for the relationship roles
or retains the composite without inventing a parent. This keeps inheritance
deterministic while allowing one Tag to preserve several semantic facts.

## Candidate discovery from existing tags

The builder does not require a person to recognize every reusable family
manually. A bounded background inventory decomposes existing canonical names and
declared aliases against exact stable base Tags and reviewed modifier values. If
System Knowledge contains base Tag `fur` and Tag `blue fur`, and `blue` is the
reviewed Color value in that exact token position, the inventory proposes
`{color} fur`. The proposal shows the anchor, modifier dimension/value, matching
records, category compatibility, aliases considered, and any conflicting
decomposition. The same discovery applies to other reviewed dimensions and to
multi-modifier families when every substituted token has one unambiguous typed
value.

This is automatic discovery, not automatic semantic confirmation. A name-only
match, singularization, token overlap, or shared category may rank a candidate
but cannot establish its base/modifier graph. Exact existing typed relationships
and reviewed category anchors increase confidence; ambiguous anchors, modifier
values, token orders, or meanings remain held for review.

The first implemented slice lives under **Rules & Automation > Reusable
values > Discover Reusable Tag Families…**. It reads a worker-owned System
Knowledge snapshot, scans at most 20,000 Tags, retains at most 1,000 exact
single-modifier family candidates, and reports every retained matching record
and exact decomposition through paged models. The stable family fingerprint
contains the anchor stable IDs, modifier-family stable ID, and prefix/suffix
token position; every exact canonical or declared-alias anchor form remains
visible evidence on that stable family. Reviewed Base Tag, Allowed Details value
scope, and current typed modifier authority determine whether a proposal is
ready for later template review or held; canonical names and declared Other
Names expose candidates but never confirm them.

The current shipped distribution processes 14,094 Tags into 458 retained
families: 79 have at least one exact match ready for later review and 379 are
wholly held; four ready families retain separately disclosed held
decompositions. The required `{color} fur` shape is present with every exact
retained match; current `blue fur` authority correctly holds it because its
reviewed Base Tag is `body fur`, and current
Allowed Details value scopes can exclude individual colors. The core discovery
pass completes in about 0.4 seconds on the development machine after canonical
relationship authority is loaded. Cancellation stops without a partial report,
and the slice performs no persistent write.

A ready discovery row now enables **Preview Ready Family…**. The handoff starts
a second worker-owned, cancellable job, reruns bounded discovery, and requires
the exact family review fingerprint—including anchors, token order, policy, and
retained decompositions—to remain unchanged. It then enumerates at most 20,000
reviewed values from that stable modifier-family ID and pages exact-existing,
declared-alias-equivalent, new/missing, excluded-by-scope, active-ignore,
deleted/tombstoned, invalid, and conflicting outcomes. Active identities are
indexed once; deletion history is indexed once; a current library above the
20,000-Tag identity boundary fails closed instead of producing a partial dedup
plan. Conflicting Base Tag or modifier authority remains held. This remains a
preview: until a separate approval it stores no decision and writes no Tag,
relationship, Category, rule, Image Knowledge, TXT, Metadata, pixel, or
location. The manual builder extends this discovery path for reviewed composite
and multi-modifier templates without weakening the same authority checks.

For one ready single-modifier family, **Approve Template…** is now available
after the complete expansion report. A separate confirmation names the included,
excluded, and held value counts and the exact non-effects. Approval then reruns
discovery and expansion in a worker, requires the candidate and expansion
fingerprints to remain unchanged, and saves one structured `tag_templates`
record in the existing layered Automation repository. The record has a stable
template ID, format and review versions, typed anchor and slot tokens, exact
prefix/suffix order, included/excluded/invalid/held stable value IDs, policy and
plan fingerprints, and a per-run cap. Generation and fact expansion flags are
both false on initial approval and require their own later policy review. The user-layer write preserves
unknown fields, rejects stale Automation bytes, creates a recovery backup,
rolls back failed or semantically invalid read-back, and is idempotent when the
same plan is approved again; a changed reviewed plan increments the version.
The Reusable values tab lists effective default/user templates and their version.
Approval creates no Tag, relationship, Category, projection rule, Image
Knowledge, TXT, Metadata, pixel, or location. **Edit Template…** reopens the
same stable-chip builder; structural edits version the record, clear older
policy approvals and projection rules, and require a fresh complete preview.

The expansion report now provides explicit result selection without loading the
whole result set into the widget. Only non-held rows are checkable; **Select All
Ready** selects stable result IDs across loaded and unloaded pages when all fit;
larger reports expose **Select Ready Up to 1,000** and stop at the stored per-run
limit. **Clear Selection** records an explicit empty future-creation scope.
Reopening an approved family restores every saved result that remains ready and
explicitly reports any saved result that is now held or absent, so reapproval
cannot silently replace a reviewed scope with an empty one. Unknown current-
format fields survive at the top level and inside anchor, slot, token, and
selection objects. A record from a newer format is preserved exactly and shown
read-only; it is not interpreted through current single-slot validation or
overwritten by this application version. Malformed current-format storage fails
closed with a record-specific recovery report.
Approval revalidates the complete expansion fingerprint, rejects unknown, held,
or over-limit IDs, and stores the ordered IDs, reviewed state, and a selection
fingerprint with the template. An unchanged scope is idempotent; changing only
the reviewed scope increments the template version. This selection authorizes
no creation by itself and remains disabled until the later category and atomic-
write plan.

Approving one candidate establishes the reusable template once. Its preview then
enumerates every included reviewed value in the dimension: for `{color} fur`,
all allowed reviewed Color values are known potential variants. Existing exact
and alias-equivalent Tags are reused and linked; missing valid variants are
offered for bounded selected creation; exclusions, tombstones, ignores,
conflicts, and invalid combinations remain visible and are not recreated.

Color completeness is reviewed per Base Tag, not inferred from a universal
palette. A family that already supports the complete ordinary palette must keep
that baseline internally consistent—including the distinct teal value—through
an exact scoped compound, Broader Tag relationship, and Modifier Value
relationship. Partial and source-specific families keep only their reviewed
values; adding a stable color identity never authorizes a blind color-by-noun
Cartesian expansion. Teal means the comparatively dark or green-leaning
blue-green boundary, while aqua is ordinarily lighter or brighter and an aqua
theme describes image-wide palette dominance.
“Potential variant” means reusable System Knowledge may be created—it never
asserts that the Tag is present on an image.

## Template editor and preview

Build templates with the same searchable tag chips and typed wildcard selectors
used elsewhere in Knowledge and Automation. Explicit Move Up/Down, Repeat
Selector, Required, value include/exclude, punctuation-separator, and exact
forbidden-combination controls change the structured plan without accepting
literal free text. A complete cancellable background preview follows before any
approval.

Templates support reviewed include/exclude values, allowed or forbidden value
combinations, repeated-slot equality, optional slots, and a bounded maximum
output count. The full expansion is calculated in background pages and may be
cancelled. It must not materialize an unbounded Cartesian product in the Qt
widget tree or write partial results merely to produce a preview.

One template may contain several independent modifier slots. `{color}
{material} panties` expands the reviewed Cartesian product in the exact declared
token order, while constraints may exclude nonsensical pairs before they reach
the result list. A multi-modifier result records every typed value separately;
its readable name is not the only place those facts survive.

Unless a reviewed constraint explicitly requires a slot, a multi-modifier
template expands the complete nonempty subset closure as well as the fully
populated product. Thus `{color} {pattern} {material} shirt` covers each valid
one-, two-, and three-family form: `blue shirt`, `striped shirt`, `denim shirt`,
`blue striped shirt`, `blue denim shirt`, `striped denim shirt`, and `blue
striped denim shirt`. Every subset retains the shared modifier-family priority,
deduplication, exclusions, conflicts, destination policy, preview limits, and
review boundary; omitting a slot does not create an untyped or empty value.

The preview separates:

- new candidate names;
- exact canonical matches;
- alias-equivalent or normalized-equivalent matches;
- ignored, removed, or tombstoned identities;
- invalid or empty expansions;
- relationship or conflict-rule warnings; and
- certain, ambiguous, or unavailable category destinations.

Each result exposes the values and records that produced it. Filtering and
multi-selection allow **Preview only** or **Create selected**. An unchanged
template produces the same stable plan and a second application creates no
duplicates.

## Identity, relationships, and categories

Deduplication checks canonical names, aliases, stable IDs, local overrides,
promoted/default layers, and deletion/ignore history. A removed or ignored name
is never recreated automatically; the preview offers the existing reviewed
restore or exception path when appropriate. Similar spelling or a shared
category is evidence for review, not proof of identity.

Each created record retains the template stable ID and version, anchor IDs,
wildcard/value IDs, rendered name, creation time, and operation ID. The literal
anchor supplies a stable base relationship such as generated `red cotton
panties` → `panties`; wildcard values remain reviewed modifier relationships
rather than flattened provenance text.

A template may name an explicit destination category. Otherwise it resolves the
category that declares the literal anchor as its reviewed **Default Base SDXL
Tag**. For example, when **Underwear > Panties** declares tag `panties`, the
builder understands `Panties` as the family category for `{color} panties`,
`{pattern} panties`, and `{material} panties`.

Each wildcard has a reviewed modifier dimension such as Color, Pattern, or
Material. The builder derives a child identity from the stable parent category
ID plus that dimension, then proposes a readable label such as **Panty Color**,
**Panty Pattern**, or **Panty Material**. Display-name inflection is editable
and retained with the template, but category identity never depends on whether
the visible label says `Panty`, `Panties`, or another localized form. An existing
child with the same parent-and-dimension identity is reused; a same-name child
with a different identity is a visible collision, not an automatic merge.

A tag containing several modifier dimensions cannot belong exclusively to each
single-dimension child in the current one-category model. Its template therefore
uses one reviewed multi-modifier destination identified by the parent category
plus the normalized dimension set—for example a **Panty Color + Pattern** or a
shared **Panty Combinations** child. The first preview proposes the readable
label and lets the user choose the specific-dimension or shared-combination
policy; subsequent runs reuse that stable choice and do not multiply category
nodes merely because token order changed.

If a category has no reviewed base, one unique exact canonical-name or declared-
alias match between category and anchor may be included as a proposed base link
in the first structural preview. Applying that preview makes the relationship
reviewed. Lexical resemblance, singularization, or shared parentage alone never
establishes the link. Missing anchors, multiple incompatible anchors,
conflicting categories, or stale identities block affected rows for review
rather than silently choosing a destination.

### Modifier dimension families and inventory

Modifier dimensions remain exact typed relationships even when the UI groups
them. A protected **Style Modifiers** family may contain the reviewed Material
and Pattern dimensions, while Color remains a separate sibling by default. This
lets a base category expose an umbrella such as **Horn Style** for tags built
from `horns` plus a Material or Pattern value without losing which modifier
dimension produced each tag. A multi-dimension tag retains every exact
relationship even when the current one-category model places it in one shared
umbrella destination.

Before adding or reorganizing modifier dimensions, `KM-03` provides a
report-first inventory over shipped and local System Knowledge. The report
counts exact values and current uses, proposes stable dimension/family
relationships, identifies ambiguous or multi-dimension candidates, and previews
category moves without changing records. Shape is an explicit initial candidate;
other candidates such as texture, finish, length, size, or state remain evidence-
led findings rather than assumed defaults. A word appearing in a tag name is not
enough to classify it. Accepted dimensions require reviewed values, stable IDs,
clear combination behavior, and compatibility with existing wildcard rules.

Family membership is reusable policy, not category-name inference. A derived
destination may allow one exact dimension, a reviewed family such as Style
Modifiers, or an explicit dimension set. The preview names that policy and every
included dimension. Moving Material and Pattern beneath Style Modifiers must
preserve their stable dimension IDs, wildcard identities, protected default
behavior, existing template references, and rollback; it does not recategorize
Image Knowledge or rewrite TXT/Metadata.

Any existing stable category may be explicitly designated as a reusable
modifier family without moving it beneath a special parent. The category's
stable ID is the family identity; its reviewed tags and descendant tags provide
the selectable stable values, while aliases resolve those same identities and
do not create duplicate values. Base-tag policies store the accepted family IDs
in deliberate order, and that order governs composition and presentation.
Legacy Color, Material, and Pattern compatibility names resolve to the matching
canonical category IDs rather than remaining a second runtime vocabulary.
Designating a category does not recategorize its tags or authorize automatic
vocabulary generation: missing single, interim, and combined variations remain
previewed, reviewed `KM-03` / `KM-04` work with the same rollback boundary.

The `BUG-157` compatibility audit keeps the older plain-string wildcard lists
operational and visibly separate from this stable template authority. Its
read-only report maps exact consumers and identity outcomes, but does not treat
a canonical-name match as permission to migrate: scoped Color, Material,
Length, and Size candidates still require a previewed stable-ID conversion,
while Animal, held-item, Height, and arbitrary lists remain held until their
relationship semantics are reviewed. Matching and persistence stay unchanged
until that separate compatibility migration is explicitly selected.

The preview proposes companion stable IDs without replacing the legacy lexical
list. For each active consumer it materializes deterministic
representative inputs, runs the current strings and proposed companion view
through the same projection semantics, and requires exact before/after parity.
The plan is fingerprinted and bounded; any missing, colliding, tombstoned,
unscoped, unused, changed, or truncated case remains held with **Close** only.
A fully ready scoped family can save a versioned `variable_identity_bindings`
companion record after separate confirmation and exact current-authority
revalidation. The one user-layer transaction retains every legacy string and
unknown field, backs up and verifies semantic read-back, journals exact before
and after payloads before the write, recovers interrupted saves, and offers undo
only while the current payload still equals the recorded result. Old readers
continue to consume `variables`; Tags, Categories, rules, templates, and Image
Knowledge are not rewritten by the binding transaction.

Complete unscoped stable-Tag families do not inherit modifier semantics merely
because their strings resolve uniquely. A separate meaning dialog shows each
legacy value beside its stable Tag ID and identity basis plus every consumer's
current lexical example. Only an all-row review asserting that each string and
Tag are the same reusable identity can build the final parity preview. The
persisted companion marks `stable_tag_identity` authority and the reviewed
consumer set; partial, missing, ambiguous, unused, changed, or bounded families
remain held without an Apply action.

Families that do not qualify for a stable Tag companion use a separate explicit
authority decision. The reviewer must inspect every exact lexical value and the
complete current consumer set, record a specific rationale, and either retain
the family as the versioned `legacy_lexical_wildcard` type or retire it. Retain
keeps the current strings and rules unchanged. Retirement is offered only when
the list has no current consumer and records the prior values while suppressing
the effective layered list; shipped defaults are not deleted. The
`variable_authority_decisions` companion record is backward-readable and uses
the same current-source fingerprinting, verified user-layer save, backup,
rollback, operation journal, interrupted-startup recovery, idempotence, and
newer-edit-refusing exact undo as stable-ID bindings. Neither choice rewrites
Tags, Categories, templates, rules, or Image Knowledge.

A 2026-07-23 read-only scan of the shipped public defaults found 12 tags already
assigned to Color, 3 to Material, 20 to Pattern, and 13 to the separate top-level
Image Style category. A deliberately broad shape-name probe found 25 possible
compound tags spread across pupils, eyes, eyewear, objects, framing, hair, and
other meanings rather than one clean reusable-value set. This is preliminary
evidence for the reviewed inventory, not authority to promote Shape or reassign
those tags automatically.

### Hair reference family

The first ordered-dimension reference uses base Tag `hair` with **Allowed
Details** Color and Length and reviewed patterns `{color} hair` and `{length}
hair`. Length presents broader-to-more-specific branches: Short to Very Short;
Medium; and Long to Very Long to Absurdly Long. Values on one branch are
compatible, while distinct terminal branches are contrary only for the same
character unless a reviewed exception applies. A concise training profile uses
**Keep Most Specific**, so `long hair` plus `absurdly long hair` emits `absurdly
long hair` without changing either confirmed fact. `short hair` plus `long hair`
on the same character is held as a conflict; different or unknown owners retain
their existing valid or ambiguous behavior. The complete semantics, context
rules, labels, and tooltips are defined in the
[typed Tag relationship contract](TAG_RELATIONSHIP_SYSTEM.md).

The structural preview shows category links to add, child categories to create
or reuse, generated tags to create, and existing matching tags to move. Exact
existing matches are eligible when their stable base relationship and typed
modifier agree, or when their canonical token sequence matches the reviewed
template and every substituted token is a reviewed value. A conflicting
tag-level base, protected manual category decision, ambiguous token, or
incompatible destination remains held. **Create and organize** applies the
approved category and tag changes as one recoverable System Knowledge operation;
it does not touch Image Knowledge. Subsequent runs of an enabled template may
perform the same deterministic placement automatically within its reviewed cap.
Category placement follows the canonical Knowledge autosave/recovery authority.

Selecting a reviewed template in **Reusable values** enables **Review Saved
Template…**, which reruns current discovery or structured expansion and restores
its saved ready selection without requiring manual rediscovery. **Preview
Organization Plan…** then resolves at
most 10,000 Categories in a cancellable worker. One current reviewed Category
Base identifies the parent; with no reviewed Base, one unique exact Category
name matching the anchor's canonical name or declared Other Name appears only
as a proposed relationship and keeps every row held. The child stable ID is a
hash of the parent Category ID plus normalized modifier-dimension set, while
the editable proposed display label uses the visible parent and dimension.
Existing child identity is reused; a matching label with another identity,
multiple/compatibility-only Bases, explicit incompatible Base policy, protected
current placement, missing/newly held selected result, or changed template or
expansion fingerprint fails closed. The paged plan includes every saved selected
missing and exact/alias-equivalent existing Tag, distinguishing later creation,
movement, in-place reuse, and hold. It changes no persistent authority and does
not itself apply **Create and organize**.

**Create and organize…** is enabled only when every saved selected result and
the derived destination are ready. A separate
confirmation states the exact create, move, reuse, and Category counts and the
excluded Image Knowledge, file, projection, and policy scopes. The background
operation revalidates the saved template, expansion, selection, Category
authority, and complete plan fingerprint; cancellation remains available until
the atomic save begins. One transaction creates or reuses the deterministic
parent-plus-normalized-dimension-set Category, creates deterministic stable-ID
Tags for missing results, moves eligible exact existing Tags, and records
canonical **Broader Tag** links to the primary Base anchor, typed component or
implication links to additional anchors, and every typed **Modifier Value**
link. Each new
record and relationship keeps template ID/version, result/value IDs, operation
ID, and reviewed provenance. The existing Category Workspace stale guard writes
Categories, Tags, and relationships together with exact backups, semantic
read-back, and rollback. The operation journal recognizes complete or partial
restart states; **Restore Last Template Organization** restores exact original
bytes only while all three stores still match the operation result. Materialized
Tags do not invalidate an otherwise identical reviewed selection, so rerunning
the same operation is a no-op. No Image Knowledge, TXT, Metadata, pixels, file
locations, projection rule, or generation/fact-expansion policy is changed.

When the destination uses one unique exact canonical or declared-alias match,
**Review Exact Category Base…** stores the exact Category ID, stable Base Tag
ID, and match basis on a new template version. It does not write the Category
relationship immediately. The next organization preview must reproduce that
same proposal; only then may the existing three-store transaction apply the
reviewed Category Base and the generated/moved Tag scope together.

## Combination projection and association rules

A reviewed template may publish one parameterized combination rule to the
existing Automation rule repository. It does not create one opaque rule for
every rendered string. The rule uses stable base and modifier identities to
recognize compatible component tags and resolve the existing canonical target
with the greatest compatible modifier coverage.

For example, these facts in one ownership scope:

- `panties` → base `panties`;
- `striped panties` → base `panties`, Pattern `striped`; and
- `blue panties` → base `panties`, Color `blue`

may project as `blue striped panties`, whose record retains base `panties`,
Pattern `striped`, and Color `blue`. “Most data” means the union containing the
largest compatible set of typed facts. It never means the longest label, the
most frequently observed tag, the highest community count, or the most recently
created record. Under `IMGK-05`, “collapse” describes the selected training
projection only: `panties`, `striped panties`, `blue panties`, and `blue striped
panties` all remain confirmed Image Knowledge when they are separately
meaningful valid facts. If the combined target is missing, projection is held
until the reviewed template builder creates or restores that stable System
Knowledge record; an image scan cannot silently invent vocabulary.

Automatic collapse requires one compatible owner/object scope and no two values
for the same single-valued modifier. Separate owners remain separate. Unknown
ownership, `blue panties` plus `red panties`, a protected per-image decision, an
ambiguous alias, or a newly introduced semantic conflict enters preview or
guided review. Templates may explicitly declare modifiers multi-valued only
when the underlying System Knowledge policy supports that meaning.

The projection preview shows complete source facts, the resolved emitted target,
omitted caption components, retained typed facts, scope/owner evidence, the
reviewed template/rule, affected images, and conflicts introduced or removed.
Applying it writes only the selected recoverable TXT or export projection
through Automation; confirmed Image Knowledge and exact TXT, Metadata, AI, and
other raw evidence remain preserved.

The same reviewed base/modifier relationships may produce bounded missing-
association suggestions for Image Knowledge. A combined tag can suggest its
existing base, parent, state, material, color, and compatible intermediate tags,
but each suggestion retains its relationship path and owner/object scope,
deduplicates aliases and cycles, honors confirmed-absent and rejected decisions,
and requires review unless a separate deterministic fact-expansion policy is
enabled. Template name parsing alone never confirms a fact or creates a missing
target during an image scan.

The implemented **Create and Add Projection Rule…** action revalidates and
materializes the saved result scope before publishing one parameterized rule on
the versioned template. Export profiles evaluate facts per image, character,
object, or context owner, select only an exact existing maximal-compatible
target, and retain a projection decision with template/version and relationship
paths. Missing targets, conflicting single-valued modifiers, unknown owners,
protected decisions, or ambiguous target graphs remain held; confirmed facts
and raw evidence are not mutated. The shared related-Tag suggestion path exposes
only already materialized base/intermediate graph associations, bounded by the
template cap and guarded by confirmed, absent, and rejected decisions.

## Optional automatic generation

Automatic creation is off by default. A person may separately enable one fully
reviewed template after seeing its slot sources, destination policy, maximum
per-run output, trigger, and consequences. Automatic runs use the same preview
planner, deduplication, constraints, stale guards, and per-run cap as manual
creation. They record potential, created, reused, held, skipped, and failed
counts in Automation history and remain pausable and reversible.

Changing a wildcard list, anchor, category, constraint, or template version
invalidates an older plan. Existing generated tags remain ordinary inspectable
System Knowledge records; a template change cannot rename or delete them
silently.

**Review Policies…** presents generation and association suggestions as two
independent flags. Each approval stores the current template version, structured
scope fingerprint, exact organization counts, per-run cap, owner requirement,
and absence/rejection guards. **Run Reviewed Generation…** reruns the complete
plan through the same atomic organization transaction. Its parent generation
history links the exact child operation, startup recovery reconciles interrupted
history without repeating a knowledge write, and **Restore Last Reviewed
Generation** delegates to the child operation's stale-safe exact Undo.

## Storage, recovery, and scale

Reuse the canonical tag database, category store, wildcard repository, and
append-only operation journal. Bulk creation uses bounded atomic commits,
read-back verification, stale-store guards, cancellation between commits,
restart-safe resumption, and exact recovery/undo. Do not add a parallel
generated-tag registry or duplicate category model.

Verification covers at least:

- candidate discovery from `fur` plus `blue fur` into a proposed `{color} fur`
  family, comparable exact single- and multi-modifier families, ambiguous
  lexical decompositions that remain unconfirmed, and complete reviewed-value
  expansion after one family approval;
- mixed literal/wildcard templates, token reordering, optional and repeated
  slots, include/exclude rules, and forbidden combinations;
- exact, normalized, alias, layered-default, ignored, removed, and tombstoned
  deduplication with idempotent reruns;
- one-, two-, and three-modifier expansion with deterministic token order,
  complete valid nonempty modifier-subset closure, required-slot constraints,
  and a bounded Cartesian preview;
- explicit, anchor-inferred, overridden, ambiguous, missing, and stale category
  destinations, including derived Color/Pattern/Material child creation, reuse,
  display-name collisions, and editable family-name inflection;
- reviewed Style Modifiers family inheritance, Material/Pattern stable-ID
  preservation, Shape accepted/rejected inventory outcomes, exact-dimension
  versus family destinations, and ambiguous or multi-dimension values;
- existing exact template matches in correct, incorrect, protected, ambiguous,
  and conflicting categories, with one atomic create-and-organize result;
- component-to-maximal combination projection, an already-present target, a
  missing target, bounded base/modifier association suggestions, conflicting
  single-valued modifiers, multi-valued policy, same, separate, and unknown
  owners, maximal confirmed-fact preservation, and reversible projection
  application;
- conflicts, partial failure, cancellation, restart, recovery, and template or
  wildcard changes during preview;
- 20,000 existing tags and deliberately large potential expansions without an
  unbounded widget or memory spike; and
- keyboard and assistive access plus empty, preview, filtered, running, held,
  partial, error, and recovery states at the supported 1080p layout.
