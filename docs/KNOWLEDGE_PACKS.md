# Knowledge Packs

Knowledge Packs are versioned ZIP archives for sharing reusable System
Knowledge without sharing dataset images or private observation history. The
current relationship, non-relationship record, field-default,
removed-vocabulary archive, exact rule-effect, and reviewed content-boundary
contracts are implemented. Remaining compatibility retirement stays owned by
`KM-04` in [ROADMAP.md](ROADMAP.md).

## Current version 8 scope

The exporter writes a manifest with `format: tagmanager_knowledge_pack`, schema
version 8, creation time, the `user_layer_patch` scope, a reviewed
content-rating boundary, and the current shipped-relationship fingerprint.
The ordinary UI first builds a stale-guarded export review and may author the
lowest verified `general`, `sensitive`, `questionable`, or `explicit` boundary;
programmatic export without that accepted plan remains conservatively
`explicit`. Version-4 additions-only, version-5 modifier, version-6
removed-vocabulary, and version-7 all-relationship packs remain readable. A
version-8 pack can include these portable user-layer records and decisions:

- Tags, Categories, Character Sources, characters, outfits, reusable patterns,
  and knowledge rules—including reviewed aliases, ordering, properties,
  implications, and conflicts—as additions, reviewed default overrides, or
  explicit disabled-default decisions;
- every canonical relationship kind: Other Names, Broader Tag, Also Means,
  Usually Related, Modifier Role, Modifier Value, Allowed Details, Category
  Base, Contrary Values, Entity Tag, Character Source, Associated Characters,
  Other Appearances, Version Of, and Species / Traits, including additions,
  reviewed default overrides, and disabled-default decisions;
- complete active removed-vocabulary batches, including each stable Tag record,
  recovery kind, reason and timestamp, and the exact before/after lifecycle
  transitions for related Tags, Category Base Tags, and canonical
  relationships.

Each portable record and relationship retains its stable identity, reviewed
fields, and forward-compatible unknown fields. A changed shipped record also
records the exact fingerprint of the default revision it overrides or disables;
`missing` identifies a genuine addition. A user record semantically identical
to its current default is omitted rather than turning a redundant copy into
portable authority.

Untouched shipped records are excluded by stable ID and semantic identity so packs
do not duplicate the application baseline. Usage counts, first/last-seen
timestamps, discovery queues, dataset paths, example images, machine-local
provenance, prompts, captions, caches, and per-image decisions are excluded.
Portable removed Tag records follow the same rule: their reviewed meaning and
forward-compatible fields travel, while machine-local usage and observation
history do not.

Setup keeps related records in one Knowledge Pack so references and dependencies
travel together. Before export, a bounded review shows per-type counts, every
distinct content identity and its reviewed rating basis, the resulting pack
boundary, and every portable Knowledge rule's exact sources, target, scope,
enabled state, and review requirement. Before import, the bounded review shows
those content findings and rule consequences beside every non-relationship
record, canonical relationship, and removed-vocabulary batch stable ID, type,
exact outcome, and reason. The
current format is not presented
as a selective per-type transfer because splitting it would make dependent
records easier to omit accidentally.

## Import and safety contract

Knowledge Packs are untrusted files. Import:

1. bounds archive file count and expanded size;
2. rejects absolute paths, parent traversal, and link entries;
3. requires the recognized manifest format;
4. validates the schema and recomputes the minimum safe content-rating boundary
   from the exact portable Tags, removed records, relationships, rules, and
   reviewed Category sensitivity before enabling apply; an unresolved or
   unclassified content identity requires `explicit`, and an understated lower
   declaration holds the complete pack;
5. resolves exact stable IDs, normalized canonical names, declared aliases, and
   collection context, remapping Tag, Category/modifier dimension, Character
   Source, character, and outfit endpoints in dependency order when one exact
   local identity has a different installation ID;
6. keeps exact record and relationship matches unchanged, deduplicates exact
   semantic matches under a local stable ID, permits a default override or
   disabled-default decision only when its per-record base still matches, and
   holds alias ownership collisions, default drift, missing or ambiguous
   dependencies, duplicate mapped identities/actions, differing reviewed
   content, malformed shapes, and local user conflicts;
7. validates every removal-envelope fingerprint and complete batch, then holds
   archive-ID reuse, live stable-ID/name/alias collisions, changed lifecycle
   fields, missing dependencies, or invalid combined relationship graphs;
8. rebuilds accepted removal archives for the destination: current-default Tags
   recover from that installation's verified shipped revision, while unrelated
   local fields on related Tags, Categories, and relationships remain local;
9. applies schema-v8 non-relationship decisions only after the complete exact
   preview is accepted; version-4 through version-7 packs retain their legacy
   additions/conflict compatibility behavior;
10. fingerprints both the archive and every relevant local/default authority
   file at preview, then rejects a stale apply;
11. stages every changed store, creates one recovery manifest and exact backups,
   applies all files as one transaction, verifies read-back hashes, and restores
   every touched file on failure or interrupted startup.

Any record, typed relationship, or removed-vocabulary hold blocks the entire
pack; the importer does not apply an apparently safe subset around it. Import
never writes image files, working-library data, defaults, runtime files, or
arbitrary archive paths.

Import and direct interrupted-import recovery acquire the shared rule-pair
exclusion for their actual `app_root/data/user` destination before staging or
recovery enumeration, retaining it through backups, writes, read-back, rollback
and receipt finalization. Pending conversion evidence holds both commands;
another active profile's binding is not substituted for the destination.
Same-root startup nesting remains supported. Export review and publication also
hold this exact source exclusion through snapshot validation and ZIP writing;
pending conversion refuses before touching the selected output. Export builds
a sibling staged ZIP, flushes it, verifies CRC, exact members and payload bytes,
then rechecks source authority and the destination before publication. Failures
before publication preserve the selected existing pack or its initial absence.
An initially absent output is published exclusively; a raced-in file is not
overwritten. An explicitly selected existing output is replaced atomically
after an identity/hash check, not with an external-writer compare-and-swap.
Redirected/nonregular targets and managed Knowledge/recovery destinations or
source hardlink aliases are refused. Staging cleanup cannot undo publication.
This is not a power-loss durability guarantee.

New import recovery receipts use schema 2 with exact `expected_before` and
`expected_after` digests (or explicit original absence). Existing-file backups
are checked before publishing the pending receipt. Startup recovery preflights
every participant of every pending receipt before any restoration write;
duplicate/unsafe targets, altered/missing backups, overlapping receipts,
unsupported or legacy unverified receipts, and divergent current contents hold
recovery for manual review. It never derives missing trusted hashes from the
backup that happens to exist now. Backup/receipt reads are regular, unredirected
and limited to 50 MiB per file.

Recovery retains the exact batch receipt and target identities. It skips exact
before states and restores/deletes only exact after states; interrupted partial
restoration can resume without rewriting already-restored participants. Receipt
or target changes stop further writes, preserve backups, and leave pending
evidence. All targets must read back at their before state before finalization.
Durably saved completion, not a modified in-memory status, determines whether an
import committed. A verified completion/restoration receipt saved before a
post-publication error is reported as success, not undone. New imports refuse
while an earlier recovery is pending or unsafe.

Atomic writes now use exclusive, unique sibling temporary files, not predictable
`.json.tmp` files that could belong to another operation. Identity checks and the
native lease exclude cooperative application writers, but are not an external
writer compare-and-swap or power-loss guarantee. Human recovery guidance and
visible-control acceptance remain open under `BUG-295`; this pack-only recovery
contract does not enable production cross-store rule conversion.

## Layered defaults and portable sharing

The Rules & Automation ribbon's Knowledge Packs group owns the import/export
commands. Reviews lead with reusable image-identification and training-caption
purpose, whole-pack scope and content boundary. Import's Needs attention view
finds held decisions without loading unrelated pages; filtering/selection never
changes the core plan or apply scope. Full selected reasons, consequences and
stable IDs remain selectable in a bounded plain-text viewer rather than only
clipped columns/tooltips. Global blockers remain visible when the filtered list
is empty. Completion actions are Import Pack and Export Pack. The footer shows
the exported filename or import count and restart-to-reload next step; exact
paths and result breakdown remain in More Status.

An unconfirmed import retains its diagnostic and warns users to preserve any
recovery backups/receipt rather than promising unconditional rollback. Startup
recovery assistance is not yet a supported visible correction route; do not
suggest deletion/manual replacement of receipts or restarting as a guaranteed
repair. Synthetic non-native chooser evidence does not qualify the native
Windows chooser or human comprehension.

The first `KM-04` patch slice established this lifecycle for the three modifier
relationship kinds, schema 7 extended it to every canonical relationship kind,
and schema 8 now applies it to every current non-relationship record type.
Shipped defaults remain immutable. Field-level sync records exactly which local
fields are overrides, so a newer shipped revision flows through untouched
fields while reviewed local choices remain. **Review Default Overrides…** can
restore selected fields or complete records to the current default under one
stale-guarded backup/read-back/rollback/startup-recovery transaction. Removed
Tags stay in the separate complete archive recovery path.

Mutable user Tag schema v10 does not store represented Broader Tag, Also Means,
Modifier Value, Allowed Details, or scoped-constraint projections. Pack export
deliberately materializes those fields for old readers and removal-history
portability; after pack relationships are staged, import removes the represented
fields from live Tag storage again. Unrepresented legacy, exceptional, unknown,
and future values remain intact.

The remaining `KM-04` contract covers future System Knowledge types and
retirement of legacy writers and projections. Those slices must reuse the
stable-ID, dependency, provenance, base-fingerprint, stale-preview, and
one-transaction rules established here.

Local schema-v7 Tag stores retain full removal archives and restore the complete
original batch through the Category Workspace transaction. Version-6 packs now
transfer that restorable state atomically. Every envelope is content-
fingerprinted and includes the removal-owned lifecycle delta, not blanket
authority over the destination record. Import accepts the delta only when its
changed path still matches the archived before or after state; unrelated local
fields survive. Relationship transitions that belong to a removal archive are
excluded from the ordinary modifier patch so one authority cannot be applied
twice.

A pre-archive ID-only tombstone with no current shipped recovery record remains
portable only as an explicitly labelled **legacy removal decision**. It can
preserve the old blocker across installations, but it does not create a fake
record or claim that restoration is available. A current shipped record may be
captured as a `current_default` recovery source instead. Full review/restore
continues to require a complete archive, the current verified default, or a
System Knowledge backup.

One pack is bounded to 20,000 non-relationship record decisions, 20,000
canonical relationships, 20,000 removal archives, 20,000 removed Tags, and
100,000 related lifecycle transitions. Validation and the 200-row preview
remain bounded at those maxima.

This remains a local file import/export and deterministic layering contract. A
hosted/community pack marketplace, automatic remote pack discovery, and
splitting the existing official default into separately acquired content-rating
tiers are reviewed but not planned under `KM-04`; each would require separate
evidence of distribution demand, privacy and safety boundaries, and acceptance
criteria.

The local exporter keeps `explicit` as the conservative API default. Setup may
author a lower boundary only from an accepted export plan that still matches
the complete System Knowledge authority fingerprint. The review deduplicates
content identities, resolves portable rule and relationship Tag references,
uses only reviewed Tag or Category sensitivity, and raises unknown Character,
Outfit, Pattern, legacy-removal, ambiguous, or otherwise unrated content to
`explicit`. Import independently recomputes the required boundary from the
archive plus current exact dependency identities; the manifest's declaration
is evidence to verify, never authority to trust. A changed export authority or
an understated import blocks before writing. Portable Knowledge rules disclose
their exact sources, target, scope, enabled state, review requirement, and Add,
Override, or Disable consequence in both reviews.

Local authority always wins. A different local user record or relationship is
a hold even when the person opened the pack dialog; it must be reconciled
deliberately rather than overwritten as a side effect of applying unrelated
records.

Knowledge Packs are community knowledge, not per-image editing bundles. Per-image corrections remain in the universal image-data editor and authoritative `.tags.json` sidecars.

When verified recovery holds startup, CollectiGen shows a read-only assistance
dialog with its reason and managed recovery location. Copy Diagnostic Summary
copies only displayed text after explicit action; it sends nothing. Close ends
startup without retrying or deleting evidence. Keep receipts and backups intact.
Restarting alone may not resolve unsafe/legacy evidence. This is not a manual
restore editor or a guarantee that every System Knowledge participant is unchanged:
earlier exact participants may already have been restored before a later hold.
