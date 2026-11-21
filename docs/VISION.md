# Vision

CollectiGen is a desktop application for collecting, identifying, organizing, and generating AI imagery using structured Image Knowledge instead of isolated flat caption files.

Every manual action should improve the current dataset, the reusable knowledge base, or both.

## Product principles

- One image has one authoritative, forward-compatible Image Knowledge record. Captions and embedded metadata remain portable projections and import evidence.
- System Knowledge provides a unified, user-correctable vocabulary for tags, aliases, categories, identities, outfits, relationships, ordering, conflicts, safety classifications, and generation context.
- The application automates deterministic work and explains it; ambiguity becomes efficient review rather than a silent guess.
- Shipped defaults should be immediately useful, locally overridable, easy to restore, and safely shareable without exposing private datasets.
- Evidence retains source, version, confidence, and review state. Community popularity, AI output, and prompts never become confirmed image facts by themselves.
- Operations over thousands of images remain backgrounded, resumable, recoverable, and understandable to a non-technical user.
- The unified Qt application owns every supported workflow. Data compatibility may be retained, but obsolete interfaces and parallel editors do not return.

## Success

An end user can ingest a library, correct one or many images, discover reusable knowledge, resolve conflicts, produce deterministic training captions, recover from mistakes, move knowledge between installations, and update the published application without understanding its internal files. The application remains useful offline and never requires a user to run a legacy maintenance script for an ordinary supported upgrade.

Roadmap priority and completion status live only in [ROADMAP.md](ROADMAP.md). Architecture and authority details live in [ARCHITECTURE.md](ARCHITECTURE.md) and [KNOWLEDGE_ARCHITECTURE.md](KNOWLEDGE_ARCHITECTURE.md).
