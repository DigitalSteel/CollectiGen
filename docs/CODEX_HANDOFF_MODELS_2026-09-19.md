# Models workflow milestone handoff — 2026-09-19

## Identity and outcome

- **Roadmap / defects:** `MOD-01`; open `BUG-294`.
- **Checkout:** `codex/trn-01-goal-plan`; source checkpoint based on `28587ea3`.
- **Product fit:** Models can be reviewed, registered, organized, prepared on Fast storage, connected to SwarmUI metadata/artwork, and browsed through shared views while canonical identity, Archive originals, recovery evidence, and user decisions remain intact.
- **Authority:** local commits are authorized. No push, tag, publication, release, download, live API access, user-model inspection, or Local Only access is authorized. The one-shot isolated Swarm fixture authorization is consumed and must not be rerun.

## Complete

- `21eb27d1` connects reviewed registration, organization, acquisition, required resources, Fast preparation, least-used cleanup review, Swarm folder projection, and resumable owner recovery.
- `91d125cc` adds canonical local artwork review and protected cached previews.
- `aea004bb` adds Cards, Thumbnails, List, and Details List to main Models management while preserving notes and scan assignments.
- `e04a1cfd` cancels delayed browser selection scrolling during close.
- `7128c65d` adds issued, pinned references to completed Fast copies without creating permanent aliases.
- `1eabf7d2` adds selected Swarm inline artwork plus guarded Fast-copy metadata/artwork core integration. Permanent-file entry points keep managed-root exclusions; bare inspections, foreign reviews, stale enrollment, released protection, ambiguous names, and changed content cannot publish.
- Keep Warm and opt-in **Make room using least-used models** are implemented. Cleanup previews exact eligible copies and protects Keep Warm, active/manual pins, uncertain ownership, and Archive originals.

## Verification and limits

- Fast-reference prerequisite: 74 distinct focused cases; root integration 111 cases; navigation 829 targets with zero errors.
- Selected Swarm artwork: 99 distinct core cases, 104 separated UI cases, 85 direct consumers, and 30 reviewed synthetic 1080p captures.
- Connected Fast-to-Swarm core: 152 distinct cases (`.tmp/swarm-fast-core-v1.xml` plus superseding affected cases in `.tmp/swarm-fast-core-v2.xml`). The six frozen source/test hashes match the checkpoint.
- Existing UI consumers: 36 cases pass in `.tmp/swarm-fast-root-ui-v1.xml` in 22.94 seconds.
- Final documentation audit: `.tmp/swarm-fast-core-docs-final-v1.txt`, five files, zero broken links. Navigation validation resolves 830 targets with zero errors. `git diff --check` passes.
- Evidence uses synthetic fixtures. It does not qualify live SwarmUI, real user models, hardware output, packaging, a release, or full-suite behavior.

## Remaining work and ownership

One new main task owns the remaining `MOD-01` milestone. Temporary bounded subagents may review disjoint surfaces; do not recreate permanent section tasks.

1. **Fast-source Qt connection:** construct `ModelCacheService` and one shared `ModelCacheReferenceService`, then pass that same owner to `ModelWorkspace` and `SwarmModelImport`. Offer recorded Fast files and prepared type/family choices; resolve receipt and manual-pin identifiers internally. Show readiness/protection and route missing preparation to the existing recovery workflow. Never create an implicit pin, permanent alias, or fallback.
2. **`BUG-294`:** retain as open. An ordered artwork/workspace Qt sequence previously failed natively during model-card reset; later ordinary 103-case and native event-only 103-case runs passed after fixture correction without demonstrating a cause. Do not close it from a successful retry or apply a speculative workaround. Obtain new causal evidence before changing application code.
3. **Integrated verification:** add focused factory/selector/save-reopen/failure/recovery checks and supported 1080p captures. Reuse all unaffected evidence above. Repeat broader checks only if the affected boundary or a failure requires them.
4. **Manual acceptance:** request the walkthrough below only after items 1–3 pass. Keep `MOD-01` and `BUG-294` open until their actual criteria are met.

## Repository and process state

- All milestone source, tests, navigation, changelog, roadmap, contracts, bug ledger, and this handoff are intended for the final narrow local commit. After that commit, there should be no milestone-owned uncommitted files.
- The pre-existing `28587ea3` policy commit is separate and preserved.
- No worker or test process is running. If an old terminal artifact appears, inspect its exact session/result before launching a duplicate. Use the single serialized Python/test lease.
- Recovery evidence lives under `.tmp`; do not delete or rewrite it. Do not rerun the consumed isolated Swarm fixture. Use `.venv\\Scripts\\python.exe` and synthetic data only.

## Archived specialist references

The following section tasks had no unsupervised active work at wrap-up and are
authorized for archival. Archival is organizational only: their histories retain
the detailed decisions, evidence, and prior handoffs; roadmap/contracts and the
commits above remain authoritative. Any unfinished cross-section acceptance is
owned by the next coherent milestone task rather than by a dormant specialist.

- Generation `01a0ad30-7102-76e3-9e34-df3ddb9a588f`: selected Swarm artwork and Fast-source core handoff; pending Qt connection and `BUG-294` are listed above.
- Settings `01a0b164-965a-79b2-ba72-51e579fbbd7d`: artwork UI handoff and reviewed captures; combined native failure remains `BUG-294`.
- Training `01a0af94-b45e-72b1-b6e7-ea008ccd3565`: Keep Warm/least-used implementation evidence is retained in the canonical Models verification ledger.
- Ingest `01a0b160-9128-7652-a1ec-7ad2b5c1c06f`, Dataset `01a0b19f-7079-7182-8564-fd24b444d6f8`, Tag Encyclopedia `01a0b169-ee5e-7c62-b2ee-80ecdaead9a4`, Review Center `01a0b172-4370-7d00-9b24-ab26913fed54`, Rules and Automation `01a0b167-954f-7d83-bb06-1f8972bed9bc`, Dashboard `01a0b171-24b2-7e21-b349-b99fbc2b0c39`, and Help `01a0b189-1e36-7612-a922-251ef5e6f836`: historical section decisions and checks remain in their archived tasks and existing commits; none owns current unsupervised work or a separate acceptance request.

## Consolidated manual walkthrough

After the remaining automation passes, use one synthetic or deliberately chosen non-Local-Only library:

1. Open Models, switch among Cards, Thumbnails, List, and Details List, filter/page, and confirm pending notes and scan assignments remain.
2. Scan a mixed model folder, review detected type/family per file, register selected files, and verify source files remain unchanged.
3. Review organization and required-resource choices, preview any move or download separately, prepare a chosen complete set on Fast storage, and verify Keep Warm/least-used consequences before applying.
4. Import metadata from an enrolled permanent Swarm model and from a prepared Fast copy; verify exact source/protection status, save, close, and reopen offline.
5. Choose local artwork, then matching Swarm artwork, review before applying, replace it, and reopen the cached preview without reconnecting.
6. Exercise cancellation, stale source, unavailable source, and interrupted-publication recovery. Confirm no permanent alias or implicit pin is created and Archive originals remain intact.
7. Repeatedly change model views and close/reopen the workspace while artwork/metadata states are present. Record any recurrence of `BUG-294` with the exact action and state.

## Next task

**Recommended model / effort:** `gpt-6-astra`, high. The remaining work combines Qt lifecycle diagnosis with security-sensitive cache authority wiring and benefits from one accountable owner.

**Ready-to-paste prompt:**

> Continue `MOD-01` from `docs/CODEX_HANDOFF_MODELS_2026-09-19.md` on `codex/trn-01-goal-plan`. Own the coherent remaining Models milestone: connect the Qt Fast-source factory/selector to the existing guarded Swarm metadata/artwork core, then resolve or retain `BUG-294` using causal evidence. Reuse the recorded passing evidence and do not rerun the consumed isolated Swarm fixture. Use synthetic data, preserve Local Only/live-access/publication boundaries, run proportional checks and 1080p review, update canonical roadmap/contracts, make narrow local commits, and request the single consolidated manual walkthrough only when every remaining milestone criterion is complete. Use temporary bounded subagents only where they save coordination cost; do not recreate permanent section tasks.
