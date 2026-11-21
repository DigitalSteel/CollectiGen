# Character origin and property relationships

**Status:** The user-facing replacement label **Character Source** was approved
on 2026-07-19. On 2026-07-22 the user requested a tag-centered Knowledge UI in
which character and outfit records are reached through their exact SDXL Tags and
outfit associations display linked character identity tags. The broader
relationship model and compatibility migration remain a design investigation;
no destructive schema migration is approved by this note. The bridge review is
available from **Knowledge > Categories and Tags > More > Review Character Tag
Links…**; its current bounded candidate can persist exact reviewed stable-ID
links with backup/read-back/rollback and expose them in Tag Details. A selected
missing, ambiguous, or conflicting record can now be explicitly linked to one
existing Character Identity tag; competing unlinked claims receive durable
reviewed exclusions instead of being deleted or merged. The bridge does not
create tags and does not yet replace the existing compatibility editor.

The shipped-default overlap and exact-link migration boundary are recorded in the
[character and outfit tag-bridge audit](CHARACTER_TAG_BRIDGE_AUDIT.md).
The shared endpoint, migration, explanation, and authority rules are now defined
by the [typed Knowledge and Tag relationship contract](TAG_RELATIONSHIP_SYSTEM.md);
this document retains the Character Source-specific vocabulary and audit cases.

**Roadmap ownership:** [`KM-03`](ROADMAP.md#p2--unified-intelligence-creation-and-training)
owns character/property relationship discovery, `KM-04` owns layered defaults
and forward-compatible record changes, and the ongoing `UX-01` contract owns the
Knowledge display and search experience. This note refines those existing scopes;
it is not a separate backlog.

## Problem

The current model gives a character or outfit one `series_id`, and the Knowledge
editor labels that relationship **Series**. The shipped records represented by
that field are broader than serialized works: they include franchises, individual
games or works, creator/talent groups, software ecosystems, and other sources.
“IP” is broader but is also a legal ownership term, which is not necessarily the
fact CollectiGen knows or needs. A single series link also cannot clearly express
an original work, later appearances, adaptations, alternate versions, or
crossovers.

The interface compounds the model ambiguity: the related source is absent from
the character list, the selector is difficult to search at scale (see
[`BUG-004`](BUG_BACKLOG.md#bug-004--character-source-field-needs-a-bounded-searchable-selector)),
and searching a property does not provide an obvious grouped view of its
characters and outfits.

## Recommended direction

Use **Character Source** for the common character-editing field and a neutral
**Properties and works** concept in the underlying Knowledge model. This is more
specific than **From** without implying legal IP ownership. Generic outfits may
have no Character Source; character-specific outfits normally inherit or link to
the same source relationship rather than establishing a competing meaning.
An outfit's linked `character_ids` describe its reviewed native/default
association; they are not a compatibility restriction or exclusive ownership
claim. A character may wear one of their associated outfits, an outfit associated
with another character, or a generic outfit. Future generation selectors must
present those three groups explicitly while keeping the selected image/request
wearer separate from the reusable outfit association.

Character-flavored SDXL Tags must also be separated from the entities they
describe. A composite source tag such as `abigail williams (traveling outfit)
(fate)` remains a valid exact SDXL Tag, but System Knowledge should normally
represent it as an association among the base character, Character Source, and
an outfit or reviewed character version—not create an unrelated canonical
character merely because the source vocabulary labels it as a character tag.

The simplified Knowledge UI should make the character identity tag the visible
entry point while retaining the typed entity behind it. A linked character Tag
Details view may therefore edit Character Source and other identity fields, and
an outfit tag may display associated character identity tags as chips. The link
must use stable IDs rather than duplicated display text. It does not mean every
outfit observation confirms its associated character, that the association is a
wearer restriction, or that character/source/provenance fields can be discarded.

New-name discovery should classify a candidate as **Base character**,
**Character outfit**, **Character version/form**, or **Uncertain**. Exact source
relationships, an already-known base identity, linked character records, and
reviewed aliases are stronger evidence than wording. Parenthetical fragments,
words such as `costume`, `swimsuit`, `ascension`, or `uniform`, and name-prefix
similarity may rank a candidate but cannot confirm it: parentheses may instead
hold Character Source disambiguation, role/class, species/form, or another
identity. Uncertain candidates must ask the user to choose the base character,
relationship type, Character Source, and whether the exact composite SDXL Tag
belongs to the resulting outfit/version record.

A property/work record should retain a stable ID, preferred name, aliases,
provenance, and a forward-compatible kind such as franchise, series, individual
work, game, publication, creator/group, software ecosystem, or other. Character
and outfit links should eventually become typed relationships rather than one
unexplained link:

- **Originally from** — the primary origin shown in the simple **Character
  Source** field.
- **Appears in** — additional works, adaptations, sequels, or crossovers.
- **Version of** — an alternate/adapted character identity when that distinction
  is reviewed and useful.

The routine UI should remain simple. Show one searchable **Character Source**
selector with type-to-filter behavior and compact result context. Put additional
typed relationships behind a clear **Other appearances and versions** section
rather than requiring every user to manage a graph.

## Knowledge display and search

- Show **Name**, **Character Source**, and **Identity type** in the character
  master list; prioritize Name and Character Source over internal
  source/provenance labels.
- Search characters by preferred name, aliases, related property/work names and
  aliases, associated SDXL Tags, and Plain Language Descriptions.
- Let a property/work result open a concise related view of its characters,
  outfits, aliases, parent/related properties where supported, and provenance.
- Make search results distinguish a direct name match from a match reached
  through a related property or alias.
- Keep exact canonical identities separate even when two properties contain
  characters with the same display name.

## Current-index collection discovery

The implemented `KM-03` collection workflow is deliberately narrower than
general character inference. **Find New Knowledge…** can ask Review Center to
inspect the current included named-library cache. A record contributes only when
its representative Character Identity or Character Outfit Tag is saved as
**Confirmed Image Knowledge** and resolves through the reviewed typed bridge.
The workflow does not read image bytes, TXT, Metadata, or sidecars and does not
use compiler-only `character.tag_associations` as runtime evidence.

Character-wide samples require exactly one character representative and no
outfit representative. Outfit-specific samples require exactly one outfit
representative and no more than one character representative. This conservative
partition prevents one named outfit's clothing or appearance from becoming a
base-character tendency. Ambiguous multi-owner rows are reported but do not
rank a collection. Candidate Tags must resolve to the current Appearance,
Apparel, Art Style & Medium, or Realism & Rendering hierarchy. Existing members,
representative Tags, invalid role links, and durable exact rejections are
excluded.

Each Review question saves stable owner, representative, and candidate Tag IDs;
the exact destination field; observation/sample and baseline counts; rate,
lift, Wilson lower-bound confidence; source-library scope; up to three examples;
and an evidence snapshot/fingerprint. Approval revalidates the current index,
representative role/link, target Category, and destination, then uses the
existing `KM-04` Character record transaction with stale-file protection,
backup, rollback, and semantic read-back. Rejection is durable. A recovery
marker reconciles an interrupted cross-store approval from current collection
truth, and one decision reranks only pending candidates for the same owner.
Neither choice confirms or removes a Tag on any image.

The Find New Knowledge summary counts saved collection questions only when
their stable source-library scope intersects the current included named-library
scope. It describes that count as saved Review state and reserves freshness for
the explicit **Check Character Collections…** scan. When an approval is
interrupted after Character Knowledge has already been saved, the UI reports a
recovered completion only after collection-truth recovery synchronizes Review
state; a non-applied member returns to pending review.

## Current-index Character Source and Other Name discovery

The `KM-03` Character Source check uses the same current included named-library
cache and reads only Tags attributed to **Confirmed Image Knowledge**. A record
contributes only when its confirmed Tags resolve through reviewed stable bridges
to exactly one Character Identity and exactly one Character Source. Incomplete
or ambiguous pairs, AI-only source evidence, invalid semantic roles or bridges,
existing authority, canonical-name/Other-Name collisions, and durable prior
decisions are excluded rather than guessed.

Each exact pair can create two independent Review questions: link the Character
record to the Character Source, and optionally add the canonical reviewed Other
Name **{character} from {source}** to the Character Identity Tag. The alias
question cannot be accepted until the matching Character Source link is current.
Both questions preserve stable Character, source, and Tag IDs; observation
count; source-library scope; up to three examples; and the indexed evidence
snapshot/fingerprint. No row silently creates a Character record, merges Tags,
or treats lexical similarity as authority.

Approval revalidates the cached snapshot, both stable bridges and semantic
roles, exact alias spelling, and current Character Source before writing. The
source link uses the existing Character-record stale-file, backup, rollback, and
read-back transaction; the alias uses the canonical Other Name transaction and
records its normal downstream matching-image review scope. Rejection is exact
and durable. An interrupted approval reconciles Review state from current
Character/System Knowledge truth, and one decision reranks only pending source
questions for that Character. Neither decision changes per-image facts,
captions, TXT, Metadata, or pixels.

## Compatibility boundary

Do not rename files, rewrite stable IDs, or migrate `series_id` merely to change
the interface label. First treat existing `series.json` records and `series_id`
links as a compatible legacy representation behind the improved **Character
Source** UI.

Before any schema change, audit the current shipped and user records to learn
which concepts they actually represent, how many characters/outfits require more
than one relationship, and whether a neutral record plus typed links materially
improves real cases. Any later migration must preserve unknown fields, aliases,
provenance, user overrides, Knowledge Pack round trips, collision behavior, and
all existing character/outfit links. Ambiguous records remain unchanged and
reviewable rather than being automatically reclassified.

The audit must also compare character records with shared normalized prefixes,
Character Sources, source relations, and parenthetical qualifiers against the
existing outfit store. Produce a report of confident splits, probable
version/form relationships, ambiguous candidates, collisions, and affected
references before changing defaults. A reviewed repair adds or links the base
character and outfit/version records first, retargets portable references with
stable compatibility aliases where necessary, retains the exact composite SDXL
Tag as associated vocabulary, and removes a mistaken standalone character only
after reference, Knowledge Pack, default/user-layer, and rollback checks pass.

## Investigation acceptance criteria

1. Deterministically classify a representative audit of current `series.json`
   records without asserting legal ownership or silently changing data.
2. Compare the approved label-only **Character Source** improvement with neutral
   property/work records
   and typed relationships using standalone works, franchises with subworks,
   adaptations, games, virtual creator groups, software characters, original
   characters, and crossovers.
3. Prototype the searchable selector, character list columns, property-centered
   results, and multi-relationship progressive disclosure at supported 1080p.
4. Retain the approved **Character Source** user terminology and decide the
   minimum additional relationship kinds through explicit review before changing
   the schema or defaults.
5. If a migration is justified, specify additions-first compatibility,
   stale-write protection, rollback, user-override preservation, Knowledge Pack
   behavior, and focused/full/visual migration verification under `KM-04`.
6. Audit every shipped character/outfit record for composite outfit or
   version/form identities; review all ambiguous cases and verify that no
   Character Source qualifier or genuinely distinct identity is split by name
   shape alone.
7. Make new-tag discovery produce an evidence-backed base-character, outfit,
   version/form, or uncertain decision and route uncertainty to one user review
   rather than creating both a character and outfit silently.
