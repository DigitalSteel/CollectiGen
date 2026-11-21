# Documentation lifecycle, compaction, and archival

This contract keeps CollectiGen's live project documents concise without losing
stable IDs, decisions, verification evidence, or recovery history. Archival is
a verified repository migration, not deletion and not an excuse to rewrite past
evidence into a cleaner story.

## Canonical document roles

| Document | Live responsibility | What does not belong there |
| --- | --- | --- |
| `docs/ROADMAP.md` | Current priority, dependency, status, acceptance criteria, and a compact checked-task stub | Repeated implementation diaries, every test rerun, or release-note prose |
| `docs/BUG_BACKLOG.md` | Open findings and compact resolved stubs keyed by one stable bug ID | Full multi-checkpoint histories after resolution |
| `CHANGELOG.md` | Concise user-visible changes in the current Unreleased section and useful release summaries | Internal execution logs, exhaustive test matrices, or roadmap restatements |
| Architecture and design contracts | Current durable authority, data, safety, and interaction rules | Dated task progress that does not change the contract |
| `docs/USER_GUIDE.md` and `README.md` | Current shipped behavior and approachable entry points | Planned behavior presented as available or duplicated engineering history |
| `docs/history/` | Indexed, immutable historical task, bug, changelog, and superseded-contract evidence | New acceptance criteria, current priority, or the only copy of an active requirement |

The roadmap remains the only planning source of truth. An archive can explain
how a decision or completed checkpoint was reached, but cannot compete with the
live roadmap for current status or scope.

## Archive eligibility

Archive a record only when a dry-run audit proves all applicable conditions:

- A roadmap task is checked, its required review/verification is complete, and
  it has no partial, reopened, ongoing, or downstream acceptance criterion still
  expressed only inside the proposed historical text.
- A bug is resolved or closed with an explicit status and disposition. A current
  reopening remains live and links to—not edits or duplicates—the archived
  resolution history.
- A changelog section represents an actual released version. **Unreleased** may
  be semantically compacted after mapping every user-visible change to its
  owning ID/commit, but it is never archived merely because it is long.
- A dated contract passage is superseded by a concise current rule and every
  still-applicable acceptance criterion has been retained in the live contract
  or roadmap.
- Every inbound link and stable-ID reference has a deterministic live or archive
  destination after the move.

Do not archive open bugs, unchecked tasks, uncommitted acceptance decisions,
active recovery instructions, current release gates, Local Only information, or
the only usable explanation of present behavior.

## Archive representation

Use bounded files under:

- `docs/history/roadmap/`
- `docs/history/bugs/`
- `docs/history/changelog/`
- `docs/history/contracts/`

Group files by a documented stable range or release/checkpoint cohort rather
than creating thousands of tiny files or one new monolith. Preserve the exact
archived block text and Unicode unless a separately identified correction is
required. Archive headings must not masquerade as a second live canonical task
or bug marker.

`docs/history/index.json` is the machine-readable routing manifest. Each entry
records at least:

- record kind and stable ID or released-version identity;
- original live file and source anchor;
- archive file and anchor;
- source commit/checkpoint when available;
- SHA-256 of the exact archived payload;
- archive cohort/version and explicit archive date;
- the compact live stub expected to route to that payload.

The live roadmap retains one compact checked task marker so stable task lookup,
dependency references, and status remain obvious. The live bug backlog retains
one compact resolved stub with its stable ID, status, disposition, and archive
link. Full-history tools follow the manifest; routine tools read only live
state.

Roadmap IDs retain their full uppercase/alphanumeric hyphen-separated segments,
including existing children such as `LRN-01G48B-F1`. Empty segments are invalid.
Live lookup, archive validation and stable-reference discovery share this
grammar; a child never aliases its parent. This does not rename or archive IDs.

## Required archival procedure

1. **Inventory and classify.** Produce a read-only report of candidate blocks,
   line/byte savings, current status, inbound links, stable-ID references, and
   any acceptance language that appears active.
2. **Review the plan.** Select one bounded cohort. Exclude ambiguous, active,
   reopened, partial, or coupled records instead of guessing.
3. **Freeze exact inputs.** Record source file signatures and the repository
   baseline. Abort if any candidate block changes before apply; never absorb
   unrelated dirty content.
4. **Extract before compacting.** Write the exact historical payload and its
   manifest entry first. Verify its hash and read-back before replacing live
   prose with a stub.
5. **Validate topology.** Prove one live canonical ID, one manifest route, one
   existing archive target, unique anchors, no broken relative links, and no
   orphaned referenced record.
6. **Validate semantics.** Compare the candidate's acceptance/dependency/status
   sentences with the live stub and current contracts. A human-readable report
   must identify every sentence intentionally retained, archived, or rewritten.
7. **Apply atomically by cohort.** Archive additions, manifest changes, live
   compaction, and tool/test updates form one reviewable patch. Failure restores
   the pre-apply files; partial topology is never accepted.
8. **Run deterministic gates.** Validate roadmap slices, bug status, manifest
   hashes, links/anchors, Unicode/newlines, duplicate IDs, public-source/privacy
   boundaries, and `git diff --check`. Inspect the complete cohort diff.
9. **Commit only with milestone authority.** Stage only documentation/tooling
   paths owned by the archival cohort. Archival never authorizes a push,
   publication, tag, release, or deletion of Git history.

Git history is a recovery layer, not the primary archive interface: users and
tools must be able to find historical evidence from the current checkout
without knowing an old commit.

## Reopen and correction procedure

- Reopening an archived bug moves or expands its live stub into **Open
  findings**, records the new observed/expected scope, and keeps an **Archived
  history** link. Do not rewrite the archived resolution to imply it never
  passed.
- If a checked roadmap task's original acceptance criterion was never actually
  complete, restore the current criterion to its live task and uncheck it. Use a
  new ID only for a genuinely distinct deliverable.
- Correct a factual archive error through a visible correction note and a new
  manifest payload hash. Do not silently alter historical evidence.
- If an archive route, hash, or required current criterion cannot be verified,
  fail closed and retain or restore the full live record.

## Tooling and regression requirements

Before the first content move:

- Extend `tools/roadmap_slice.py` so routine slices use the live task and an
  explicit full-history mode follows the validated archive manifest.
- Extend `tools/bug_backlog_status.py` to validate live open/resolved stubs,
  archive routes and hashes, unique stable IDs, and reopened-entry placement.
- Add a read-only documentation audit that reports file/section sizes,
  historical density, oversized active blocks, duplicate paragraphs, broken
  links/anchors, and archive candidates without mutating files.
- Add a dry-run/apply archival tool with stale-file guards, deterministic output,
  path containment, collision refusal, verified read-back, and rollback.
- Test duplicate/missing IDs, missing targets, wrong hashes, changed sources,
  invalid status transitions, reopened records, active-criterion retention,
  Unicode and CRLF/LF inputs, deterministic reruns, interrupted apply, and
  exact restoration.

No bulk move begins until this tooling and its synthetic tests pass.

## Implemented tooling interface

The tooling-only foundation uses `docs/history/index.json` schema version 1 as
the only archive routing manifest. An empty manifest is valid, but a missing or
malformed manifest is not silently treated as empty by audit, routing, apply,
or rollback operations.

- `tools/documentation_audit.py` is read-only. It reports exact file and section
  sizes, historical density, estimated reducible bytes, oversized sections,
  archive candidates and lifecycle state, active-language warnings, stable-ID
  reference locations, inbound links, duplicate paragraphs, broken
  links/anchors, and manifest integrity. Its output contains no wall-clock
  timestamp and is deterministic for unchanged inputs.
- `tools/archive_documentation.py --dry-run REQUEST.json` creates a
  deterministic plan without changing repository files. Each request names one
  bounded cohort, an explicit archive date, exact live and archive paths and
  anchors, the proposed live stub, a human-reviewed retained/archived/rewritten
  disposition that classifies every nonblank source line exactly once, every
  active requirement retained in the stub, and an explicit confirmation that
  the payload contains no Local Only data.
- `tools/archive_documentation.py --apply PLAN.json` independently revalidates
  the selected canonical block, status eligibility, semantic declarations,
  exact byte range/hash, frozen source and manifest signatures, path
  containment, target/anchor uniqueness, and expected route. It writes and
  verifies archive payloads before the manifest and live stubs. Any failure at
  any phase restores every touched file and removes newly created targets.
- `tools/archive_documentation.py --rollback PLAN.json` accepts only the exact
  unchanged applied state described by that plan. It restores original payload
  bytes and manifest bytes and removes the exact verified cohort archives; a
  later live, manifest, or archive change fails closed.
- `tools/roadmap_slice.py --full-history` keeps the current live task visible
  and follows only a validated `roadmap_task` manifest route. Ordinary slices
  remain live-only, and the existing `--full` option continues to mean the full
  current live block rather than archived history.
- `tools/bug_backlog_status.py` automatically validates the repository
  manifest during the ordinary repository gate. A resolved archived bug must
  retain its exact compact stub; a reopened bug must be in an open section with
  an explicit open status and an **Archived history** route whose payload hash
  still validates.

Plans preserve archived payloads as exact UTF-8 bytes, including original LF or
CRLF newlines and Unicode. Generated archive wrapper markers and manifest JSON
are deterministic, and `.gitattributes` disables checkout newline conversion
for `docs/history/` so Git cannot invalidate those payload hashes. Its scoped
whitespace rule also treats preserved CR-at-EOL bytes and the deterministic
record separator as archive data during `git diff --check`. Plans are review
artifacts rather than authority: apply
re-derives and revalidates their claims against current files before any write.
Semantic classification is occurrence-aware: repeated identical source lines
must have the same number of retained, archived, or rewritten dispositions as
their source occurrences. This preserves the exact-once rule without treating
legitimate repeated evidence as an ambiguity.

The completed migration manifest contains 192 routes and 898,041 exact payload
bytes: 9 reviewed resolved bugs, 41 completed roadmap tasks (including this
contract's owning `DOC-02` task), and 142 released changelog sections from
v0.4.0 through v0.81.0. Every content cohort passed deterministic dry-run,
transactional apply, exact rollback, and identical reapply before the final
tree was accepted. Compact live records keep the applicable status,
disposition, acceptance/dependency language, and current-checkout route.

## Staged migration

1. **Complete (2026-08-28):** Build and verify the audit, manifest, routing, and
   rollback tools using only synthetic fixtures.
2. **Complete (2026-08-28):** Normalize an explicit resolved status across all
   152 backlog records and archive the 8 semantically reviewed low-risk bugs.
   The other 144 records remain fully live because release, recovery, user-
   authority, or ongoing-contract context did not have a separately verified
   compact replacement.
3. **Complete (2026-08-28):** Archive 40 heuristic-safe checked roadmap tasks,
   then archive `DOC-02` after its own acceptance gates passed. The 23 checked
   records flagged partial, reopened, ongoing, or pending remain fully live.
4. **Complete (2026-08-28):** Keep **Unreleased**, v0.82.0, and v0.83.0 live and
   archive all 142 older released sections in four bounded version-range files.
   **Unreleased** was already empty, so no user-visible change mapping was
   needed.
5. **Complete by reviewed exclusion (2026-08-28):** Review the audit-reported
   duplicate prose and candidate dated contract passages. README, user-guide,
   architecture, and UI/data contracts remain live because their current
   canonical roles or still-applicable rules lack a safer verified replacement;
   no contract was moved merely to meet a size target.
6. **Complete (2026-09-01):** Archive the independently reviewed `BUG-114`
   semantic-taxonomy resolution as a one-record maintenance cohort. Its compact
   live stub retains the exact Category authority, personal-override and
   no-image-fact boundaries, verification, checkpoint, and `KM-04` ownership.
   Deterministic dry runs matched byte-for-byte; transactional apply, exact
   rollback, identical replan, final reapply, and strict topology validation
   passed.

The final strict audit has no broken link or manifest error. Stable-ID routine
and full-history lookup, resolved-status completeness, archive payload hashes,
unique anchors, exact live stubs, public-source/privacy boundaries, Unicode and
newline preservation, and rollback topology are deterministic repository
gates. Success is the current smaller live surface with recoverable evidence
and unchanged authority, not a quota for moving every structurally eligible
record.
