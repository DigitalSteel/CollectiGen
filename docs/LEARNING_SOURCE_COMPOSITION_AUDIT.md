# LRN-01H — source composition evaluation

2026-10-29; evaluated committed source `8284461f1fffcb035dd91a8d20b48e94214c6ab0`.
This is a read-only source/metadata audit, not a public export or native trial.

The prior broad statement about the component-source manifest needs correction.
That manifest declares Suite Manager and Reader. Its untracked ownership status
alone does not establish that Root's general public-source route is blocked.
The canonical general route is `tools/Build-PublicSource.py` and
`tools.public_source.load_manifest`/`build_public_source`, governed by
[the private release procedure](PUBLIC_RELEASE_PROCESS.md).

Stock manifest validation and Git object metadata prove all **2,009** entries in
the committed general manifest exist at that exact commit. No default payloads,
native catalogs, user profiles or private completeness service were read or run.
The retained audit is `.tmp/lrn-full/export-composition-01/audit.json` with the
manifest hash and exact source ref. This proves membership/object availability,
not transitive closure, privacy review, runnable behavior or packaging.

There is a concrete missing dependency: `core/learning_library.py` imports
`checked_archive_entries` and `validate_json_depth` from
`suite_core/knowledge/pack_container.py`. That primitive is absent from the
committed general `files` allowlist and from the committed Git tree. A working
manifest's `shared_runtime_files` metadata does not fix this: the stock exporter
iterates the validated `files` list and does not consume that additional field.
The same canonical primitive is reused by the existing native Knowledge Pack
owner. Do not duplicate it or silently adopt its uncommitted source to obtain a
superficially green export. Resolve the owning source checkpoint and its exact
approved allowlist composition first, preserving the existing owner hold.

The ordinary CLI then calls `audit_private_distribution_completeness`, which
uses the native Knowledge Promotion authority. The current no-Root/Reader,
retained-fixture and Local Only boundaries do not authorize that live-state
inspection. This audit therefore does not invoke it, inject an empty audit,
invent an LRN component identity or repurpose the component-only exception.

Still required: exact approved source closure, the applicable privacy/default
gate within its own authority, a verified clean export, normal entry/shared-shell
and packaged execution, guarded deployment/recovery and applicable public CI.
No dirty-checkout push, successful package, native safety or release is inferred.
These blockers apply to those acceptance boundaries; they do not block the
independent explicit-context implementation under LRN-01G1.
