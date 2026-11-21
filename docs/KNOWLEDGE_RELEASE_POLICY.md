# Knowledge retention and release defaults

CollectiGen should become more capable by default as its maintainer reviews tags and teaches it reusable relationships. Reusable knowledge learned while maintaining the application must not remain trapped in ignored local user files. Learned knowledge is a release candidate by default; excluding it from the application baseline should be an explicit decision.

Roadmap status and priority are tracked under `KM-*`, the completed `QA-01`/`REL-01` checkpoint, and the final `QA-02` gate in [ROADMAP.md](ROADMAP.md). This document remains the release and storage contract.

## Storage roles

- `data/user/` is the working knowledge store. It preserves every local edit, review decision, alias, category, relationship, and rule without exposing private data in source control.
- `data/defaults/` is the version-controlled knowledge shipped to new users.
- Portable knowledge packs contain only end-user additions. They do not repeat shipped defaults or temporary discovery evidence.
- A release promotion workflow must compare the working knowledge with the shipped defaults and include reusable improvements by default while clearly identifying anything explicitly excluded.

Tags are the atomic structured vocabulary. Characters, series/IP, outfits, and similar named concepts are reusable collections of tags and relationships. Plain-language descriptions, including JoyCaption-style text, are an additional descriptive layer carried alongside those tag collections.

## Required behavior

1. Never discard or overwrite local knowledge while preparing application defaults.
2. Record learned tags, aliases, categories, ordering policies and overrides, concepts, properties, implications, conflicts, reviewed content-sensitivity classifications, patterns, merge rules, automation templates, reusable values, and reusable character, series, or outfit knowledge as release candidates when they are created or changed.
3. Let the maintainer review a clear diff before release, with reusable knowledge selected for promotion by default and explicit controls for excluding unsuitable entries.
4. Apply deterministic category and composable-tag knowledge at high confidence during promotion, updating both the local working record and the reviewed default. Leave ambiguous classifications visibly uncategorized instead of guessing.
5. Preserve useful provenance describing how promoted knowledge was reviewed.
6. Remove dataset paths, example-image paths, observation counts, per-image decisions, and other machine-specific evidence from the shipped copy.
7. New installations start with the complete promoted knowledge baseline.
8. Existing installations receive new default knowledge without replacing their local corrections; explicit user choices win conflicts and imported alternatives remain reviewable.
9. Validate the effective layered vocabulary—not merely the raw source files—before release so promoted knowledge cannot reference missing or discarded categories, concepts, Tags, identities, outfits, or rules. Exact canonical duplicates retain the earlier stable ID and receive later reviewed semantics; every cross-record reference must use the resulting canonical ID.
10. Resolve imported additions by normalized names, unique aliases, and collection context before creating records so different installation IDs do not produce duplicate knowledge. One normalized canonical name or alias may identify only one live Tag; alias-only ambiguity blocks review, promotion, and distribution instead of silently choosing an identity.
11. Let every user edit, replace, restore, or locally disable shipped knowledge through private layered overrides; upgrades must not overwrite those choices.
12. Link concrete tags referenced by rules to the shared tag vocabulary. Template expressions remain patterns and must not become literal tag records.
13. Treat saved private-development edits to Tags, Categories, disabled defaults,
    Tag removals/redirects, patterns, typed relationships, appearance, automation,
    characters, sources, and outfits as one distribution baseline. Existing
    shipped semantics changed deliberately by the maintainer are recommended for
    promotion; ambiguous discoveries remain blocked until promoted or excluded by
    exact payload hash.

## Automation at dataset scale

Reusable knowledge should power safe automation for libraries containing many thousands of images and tags. Automated changes must provide a preview, affected-item counts, understandable reasons, optional confidence thresholds, selective application, durable checkpoints, and undo or exact recovery. Long operations should run in resumable batches and must not keep all accepted work only in memory.

## Release check

Before publishing a build, use the private maintainer workflow to review the working-versus-default knowledge diff, promote the approved changes into clean staging, run the knowledge health and migration tests, and commit only the sanitized reviewed `data/defaults/` outputs with the application release.

Public-source export and private portable packaging must fail before writing an
artifact when any reusable `data/user/` difference is neither represented in the
reviewed defaults nor recorded as an exact reviewed exclusion. This completeness
gate is foundational: working-tree defaults are still explicit reviewed inputs,
not an implicit copy of private state.

The maintainer workflow previews the working-versus-default diff, selects reusable candidates by default, removes machine-specific evidence, validates cross-record references, creates private backups, and writes only approved records. Default synchronization tracks shipped records so new profiles receive the complete baseline and later releases can update untouched seeded records without overwriting local edits.

The same gate materializes a fresh isolated profile and verifies that reviewed
semantic overlays, alias ownership, lifecycle removals/redirects, category base
Tags, typed relationship endpoints, collection representatives, and appearance
references resolve exactly as the runtime will consume them. A raw ID that is
discarded by exact canonical deduplication cannot remain a valid reference merely
because it still appears in one source layer.

## Maintainer and public boundary

`REL-02` separates teaching and release preparation from the public application. The public runtime retains safe synchronization of reviewed shipped defaults into user-owned data. Candidate discovery, review and apply controls, promotion exclusions, operator notes and timestamps, backup locations, raw source ingestion, and private teaching evidence remain in private maintainer tooling and are excluded from both the public source export and portable package.

Promoted defaults must be generated into a clean staging area through an explicit allowlist. Public manifests may contain portable record identity, hashes, review provenance, source attribution, and licensing required to understand the shipped data; they must not contain local paths or private operator state. The public export gate validates deterministic output, references, licenses, secrets, absolute paths, and raw evidence, then requires an exact reviewed diff and a clean build/test/package run before publication. Making the private maintainer repository public is not a substitute for this export.

The one-way operating and recovery procedure is [Private maintainer to public source](PUBLIC_RELEASE_PROCESS.md). Its reviewed-default approval digest binds the exact committed input hashes to the deterministic public hashes; working-tree knowledge changes are never selected implicitly.

Community-derived defaults follow `docs/COMMUNITY_KNOWLEDGE_SOURCES.md`: retain source provenance, compile only reusable facts and aggregate statistics, keep one character per canonical identity, and treat plain-language, fuzzy, or external-service evidence as review input rather than automatic authority.
