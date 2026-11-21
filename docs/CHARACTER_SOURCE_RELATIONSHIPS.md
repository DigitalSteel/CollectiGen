# Character identity and related sources

Assessment date: 2026-09-13. Implementation status: **partially supported;
the complete workflow is not implemented**. Scope, priority, dependencies and
completion belong to `KM-07` in [the roadmap](ROADMAP.md). This assessment
specifies the accepted direction; it does not migrate existing knowledge.

Product fit: improve character identification, source browsing and selective
training captions through the existing typed records, canonical relationship
store, shared editors and projection services, preserving stable identity,
image confirmation, personal overrides and verified recovery.

## Current behavior and gaps

| Boundary | Verified current behavior | Required alignment |
| --- | --- | --- |
| Character identity | Stable character and representative Tag IDs are separate from source relationships. Name collision checks are scoped to the primary source, so the same name can create distinct records under different sources. | Keep one identity across appearances; offer existing-identity review before sequel-based creation. Same names alone must never merge different people. |
| Primary and additional sources | `character_source` is single-target; `other_appearance` already supports several additional sources, with reviewed canonical authority and no inline compatibility projection. | Reuse Other Appearance for **Also Appears In**. Preserve primary-source compatibility; qualify an **Original Source** only after its origin meaning is reviewed. |
| Source kinds and source-to-source links | `SeriesRecord` has no supported franchise/work discriminator. No supported Part Of, Sequel To or Adaptation Of relationship exists in the current kind registry. | Separate franchise, work, world and unspecified source records; add typed, reviewed source relationships. Unknown-field preservation is not executable feature support. |
| Character browsing and name resolution | `character_ids_for_source`, `search_characters` and source-qualified vocabulary resolution consult the primary source. A reviewed additional appearance does not make that source a compatible qualifier. | Resolve and browse explicit additional appearances without transferring primary-source authority or treating every franchise character as present in every work. |
| Related search | Tag Encyclopedia's opt-in **Include related concepts** traverses the Tag semantic graph. Dataset search indexes path, Tags and descriptions. Neither provides the proposed source graph scope. | Provide explicit source-only and related-source scopes, show paths and match reasons, and keep exact image matches distinguishable from character-association matches. |
| Image source autofill | The editor's source automation can stage the canonical primary source from a confirmed character. It has review, policy, conflict and Undo guards, but does not check additional appearances or resolve the depicted work. | A known origin or appearance is a candidate, not evidence of this image's installment. Respect explicit source decisions and leave an unspecified installment valid. |
| Caption projection | With character names enabled, a legacy `annotation.characters` identity causes `ExportProfile.project` to add its primary source. A separately confirmed sequel Tag also survives, so both can enter output. Tag-only image facts do not use that legacy assignment branch. | New projection behavior must use confirmed image source facts and the selected profile. Preserve historical profile output behind its versioned compatibility boundary; never silently rewrite saved TXT or Metadata. |
| Outfits and forms | Other Appearance can describe outfits, but the focused outfit picker rejects a different primary source; Version Of also requires equal primary sources. | Check explicitly reviewed owner/appearance compatibility. A sequel alone never creates a new identity or form, and sharing a franchise alone never authorizes an outfit or alternate identity. |
| Authority and recovery | Reviewed stable links, disabled/conflicting fail-closed resolution, staged image edits, atomic record transactions and unknown-field preservation already exist. | Reuse these protections for every new kind, editor, search consumer, pack adapter and migration. |

Evidence entry points:

- [Relationship cardinality and resolution](../core/character_relationships.py),
  [current kind registry](../core/knowledge_relationships.py),
  [endpoint validation](../core/relationship_store.py), and
  [typed records, lookup and matching](../core/character_database.py).
- [Focused relationship editing and parenthetical proposals](../core/character_record_edit.py),
  [vocabulary resolution](../core/character_vocabulary.py), and
  [additional-appearance editor](../qt_app/relationship_workspace.py).
- [Image character view and automatic source planning](../core/character_image_knowledge.py),
  [editor staging](../qt_app/image_data_editor.py),
  [owner-scoped suggestions](../core/related_tag_suggestions.py),
  [Tag semantic search](../core/consumer_policy_search.py), and
  [Dataset search projection](../core/dataset_search_projection.py).
- [Caption projection](../core/export_profile.py),
  [existing authority matrix](../tools/relationship-authority-matrix.json),
  [knowledge contract](KNOWLEDGE_ARCHITECTURE.md), and
  [UI contract](UI_AND_DATA_DESIGN.md).

## First source contract for KM-07

Begin with the typed source record and its round trip through the existing
Character Database. The observable result is that an explicitly classified
source reloads with its reviewed kind, while an existing record without a kind
still behaves as an unspecified source. This is the first implementation slice
of KM-07. Its checked prerequisites are KM-04, KM-06 and IMGK-05.

- Reuse `SeriesRecord`, its existing dictionary codec and the Character Database
  transaction. Keep the stable ID, name, aliases, legacy character association
  and unknown fields. Treat absent kind as unspecified on read and preserve
  absence on an unchanged save. Explicit edits accept franchise, work, world
  and unspecified. An unrecognized stored value stays round-trippable and
  grants no typed relationship authority.
- Keep the slice within the record codec and its focused transaction tests.
  Validate synthetic old, known, and unknown kinds, an explicit valid edit,
  invalid edit refusal, stale writer refusal, and verified save/reload and
  rollback. Review the exact record and unrelated bytes after reload.
- Keep relationship registration and typed endpoint validation in the following
  slice under KM-07. That slice can reuse the canonical relationship registry
  and store after the record contract passes. Visible editing, graph traversal,
  image suggestions and versioned caption projection follow their existing
  owners.
- Delivery stays under the existing KM-07 runtime row. The package owner must
  verify the consuming component before release. The source contract allocates
  no component ID or version.

## Character names and parentheses

Keep the exact Tag spelling, stable identity, and relationships as distinct
concepts. A useful vocabulary label such as `hornet (hollow knight)` can remain
the representative Tag for one character who appears in several works. The
qualifier disambiguates the name; it does not limit the character to that game,
confirm an image source, or establish a franchise/work classification.

The UI should distinguish **Character**, **Tag Spelling / Other Names**,
**Original Source** where reviewed, and **Also Appears In**. A short presentation
label may be used when unambiguous, but exact Tag spelling stays inspectable.
Do not create another independently editable identity/name registry. Preserve
the shared preferred-name and Other Names writer and reviewed representative
Tag link. A typed record's current name may itself contain the qualifier;
there is no authority to strip it automatically.

Parenthetical parsing remains a proposal mechanism. Exact canonical spellings
and reviewed aliases resolve first. Otherwise, a source-qualified spelling may
propose an existing character only through an exact reviewed primary or
additional-source path, with collision checks and explicit review. Do not infer
an appearance link from the suffix, then use that same inferred link to prove
the identity. A shared franchise or lexical similarity is insufficient.

Retain composite names such as `character (outfit) (source)` intact until their
meaning is reviewed. An outfit, ascension, form, role, nested parentheses,
ambiguous name or unrelated parenthetical term must not be mechanically split,
aliased to a base character, or converted into new source facts. Different tag
spellings that refer to one identity may become reviewed Other Names; actual
different identities stay separate. Model-specific caption spelling belongs
in versioned output profiles/adapters, without rewriting raw generator evidence
or deleting useful vocabulary qualifiers from Image Knowledge.

## Relationship and image semantics

For the motivating example, the intended structure is one Hollow Knight
franchise record, distinct Hollow Knight and Silksong work records, and one
Hornet identity with reviewed origin/appearance relationships. The original
game and franchise may share a display stem while retaining distinct stable
IDs and visible type qualifiers. An existing unclassified `hollow knight`
record must not be silently reinterpreted as either one.

Use Part Of for work-to-franchise/world membership, Sequel To for work-to-work
sequence and Adaptation Of for an explicitly reviewed adaptation relationship.
These relationships do not mean alias, entailment, appearance or identity
equivalence. No automatic reverse appearance or all-franchise cast inheritance
is permitted. Validate endpoint types, self-links, inappropriate membership or
sequence cycles, duplicates, dangling references and disabled authority.

Retain the primary Character Source compatibility accessor and reuse canonical
Other Appearance. Do not relax the single-target rule into an unordered list
whose first member becomes the old-reader origin. Existing primary associations
may mean a world, franchise or work; their meaning remains unspecified until
reviewed. New kinds require an explicit registry and authority-matrix decision,
including every reader, writer, lifecycle and portability boundary.

Image source decisions remain confirmed image facts, separate from reusable
character biography. Reuse confirmed source Tags and existing subject/context
representation wherever sufficient; do not introduce a second image-source
authority. Allow identity alone, a confirmed franchise with unspecified work,
one confirmed work, and explicitly confirmed crossovers with multiple sources.
Do not mark an unknown installment as incomplete by default. A multi-character
image must not transfer one subject's source to another.

Source discovery should explain whether a result is an explicit image-source
match, an appearance of the selected character, or a related work. Selecting
or expanding a search scope never confirms source Tags, writes captions or
changes primary sources. Broad searches must not label generic character art
as depicting a particular game merely because that character appears there.

## Delivery and recovery boundary

Deliver the source records/relationships, focused editing, identity resolver,
related search, image decision flow and caption behavior together under
`KM-07`, with one consolidated user test. Maintain compatibility for legacy
assignments, vocabulary qualifiers, aliases, previously saved projections,
Knowledge Packs and all independently confirmed facts. Review historical
primary-source meaning before classification or deduplication. New profile
semantics need explicit versioning and preview; recovery must restore exact
prior data, not reconstruct it from current names.

`BUG-022` already owns ambiguous/composite identity intake, and `BUG-063` owns
typed source selection. This assessment extends their protected boundaries;
it does not reopen their completed fixes merely because the proposed feature
is broader. The primary-only resolver, autofill, export and same-source checks
are coupled to `KM-07` because deciding the existing source's meaning first is
necessary to change them safely. No separate ad hoc vocabulary rewrite or
second relationship store is warranted.

### Current acceptance versus the new plan

The existing knowledge contract explicitly records the user-approved
2026-09-06 primary-source autofill default: a confirmed identity, one active
reviewed canonical source link, a unique reviewed Tag bridge and permitted
consumer policy may stage the source, with per-image controls and Undo/Save.
The characterization does not demonstrate a violation of those current
guards. It demonstrates that this approved rule does not distinguish character
origin from the work depicted in an image, as the new `KM-07` plan requires.

The legacy character-assignment export branch likewise reproduces a current
compatibility behavior; the assessment has not established a regression,
unreviewed external-evidence promotion, or mutation of saved image authority.
It can emit a primary-source name beside an independently confirmed additional
work. Classify this as a characterized limitation requiring the planned
versioned projection correction, while preserving historical profile output.
These findings alone do not establish a new C4 release blocker. The release
owner must assess them against the release's explicit acceptance boundary;
`KM-07` remains open and must not be claimed as implemented by the current
candidate or by a separate exact Tag-to-record association fix.

## Assessment evidence

The assessment used source/contracts and isolated synthetic fixtures. It did
not inspect live library contents, user System Knowledge or Local Only data.
A bounded check of the shipped source/character records did not establish the
Hollow Knight/Hornet records shown in the screenshot; their local links and
intended source meaning remain unverified. No real-data migration is claimed.

Validation: **120 existing focused checks and seven synthetic characterization
cases pass**, combining unaffected evidence across bounded runs. The existing
checks cover character relationships, ownership, record editing, Image
Knowledge, parenthetical vocabulary and historical projection formats. The
temporary synthetic cases reproduce additional-appearance lookup omission,
primary-source autofill with and without a selected sequel, duplicate names
under different sources, cross-source form rejection, a sequel-qualified name
reported as a source conflict, and legacy caption projection adding the primary
source beside a separately confirmed sequel. These characterize current gaps;
they do not establish future feature acceptance. One temporary assertion
initially expected different error wording; it was corrected and rerun.

No application code, shipped defaults or image facts were changed by this
assessment. Manual application testing becomes useful when the complete
`KM-07` implementation is available; the acceptance gate must exercise the
examples above plus homonyms, adaptations, ambiguous legacy records,
crossovers, disabled links, stale writes, Undo/recovery, pack round trips and
bounded large-library traversal.
