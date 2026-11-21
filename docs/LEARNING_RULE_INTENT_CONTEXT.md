# LRN-01G24C — Rule-intent migration reading boundary

Plan-only review at `aea9944f`, 2026-10-29. The
[source record](LEARNING_RULE_INTENT_BOUNDARY_REVIEW.json) pins inspected inputs.
No application imports, constructors, tests, migration, restore or recovery ran.
C3A, G16 and retained fixtures stay held; no native Root/Reader trial is added.

Product fit: help a user choose what an older rule means before changing its
future behavior. Reuse the existing review table, hypothetical examples, shared
readers and canonical migration service. Keep confirmed image facts, rule
classification, reading notes and recovery authority distinct.

## Reuse and content decision

The page guide explains broad Automation purposes. Rule-authoring Help explains
new rules and templates; the legacy-list guide explains wildcard text correction.
Neither teaches which older records require intent classification, why the
available meanings differ by rule family, how checked scope differs from the
selected example, or the parent-owned apply and restore sequence. Safety and
recovery articles remain related reading rather than substitutes for these steps.

Freeze one `automation-rule-intent` context and
`learning:automation-rule-intent` topic in C1. This is a reviewed instructional
gap, not an automatic article for every dialog. Preserve all 39 prior article
objects. Freeze actual prose and perform source/editorial review before marking
the new topic reviewed-source. Do not include dynamic rule names, user values,
file paths, Knowledge contents or candidate payloads in static Help or provenance.

The guide must explain:

- Candidates are unclassified user Automation records and legacy System
  Knowledge merge records. The storage column identifies those authorities;
  this is not an inventory of every built-in rule or an image scan.
- **Build training captions**, **Reject incoming evidence**, and **Review image
  corrections** are distinct meanings. Only ignore rules offer incoming rejection;
  merge/wildcard/combine rules offer the other two. Suggested dropdown values are
  recommendations. Nothing is migrated merely by opening the dialog.
- Checked rows are the proposed apply scope. Selecting a row changes its example;
  it does not automatically change the checked scope. At least one row is needed.
- The before/after example is constructed from the rule's Tags and target. It
  neither opens an image nor proves what any actual image contains. Confirmed
  Image Knowledge stays unchanged. Classification itself does not create or
  resolve an image-correction finding; later matching uses the stored meaning.
- Help/F1, Library, Find/Return and Save Note preserve the current checked rows,
  meanings and selected preview. Save Note saves reading, not classification.
- **Migrate Checked Rules** accepts the proposal; the owning page then applies
  it through the existing service. Only the owning saved result acknowledges
  migration. Cancel before acceptance does not apply this proposal.
- An apply error occurs after this dialog closes. Keep the error, review current
  candidates and reopen deliberately. Do not promise the closed draft remains
  open, choices are restored automatically, or uncertain writes can be retried
  blindly. Reading actions must never replay a deferred apply automatically.
- The page owns restore of its last eligible completed migration. Later changed
  files, unavailable snapshots and unexpected journal paths can refuse recovery.
  Restore does not change confirmed image facts or represent whole-library Undo.

## Preserve the proposal and publication boundary

`RuleIntentMigrationDialog` currently collects checked IDs and allowed combo
values, updates a read-only example and accepts only a nonempty selection.
`AutomationPage.review_rule_intent_migration` invokes `apply` only after Accepted,
then publishes events, refreshes and reports success. Restore has its separate
confirmation and `undo_last` call. Keep these parent/core methods unchanged.

C1 owns dialog Help and reading/result guards only. Settle marked libraries and
guide search before selection validation or result handoff. Veto preserves
checks, each meaning, selected row and preview and causes no parent callback.
Validate every Accepted route, including direct done/accept, and finish once.
No empty proposal may masquerade as an accepted migration. Rejected/native-close/
Escape paths must honor the same reading boundary and preserve Cancel semantics.

Do not copy the previous editors' `_saved_once`, void-success or Boolean callback
contracts into this proposal dialog. There is no dialog save callback and no
known-saved draft here. Do not move parent application into the dialog, introduce
a generic result framework or convert synchronous storage into a worker for Help.

## Exact recovery claims

`RuleIntentMigrationService.apply` validates current candidate IDs and allowed
meanings, records before/after journal snapshots and uses verified per-store
saves. If an earlier store was acknowledged before a later failure, its immediate
rollback uses captured original bytes. Journal snapshots and `undo_last` /
`recover_interrupted`, however, compare parsed JSON and write restored payloads
with normalized serialization. They establish semantic record equality and file
presence conditions, not general byte-for-byte restoration. Preserve stable IDs,
unknown meaningful fields and existing divergence/path/read-back guards; do not
weaken them or silently change the service to support stronger prose.

These source observations do not qualify concurrent native pair admission,
first-write safety, host bridge behavior or C3A. The dirty TagDatabase/conversion
dependencies are reference-only pinned inputs, not adopted work. A real admission
refusal is evidence to retain and route; do not bypass, reconfigure, enroll a new
native trial or retry it as a qualification probe.

## C1 executable scope and checks

One coordinator owns `RuleIntentMigrationDialog` changes in automation_page.py,
one exact static guide/context/topic, focused tests and affected docs/journey/
map/manifest references. Production parent callbacks, service, journal, writers,
other dialogs, projection repair and unrelated dirty work stay outside ownership.

Use generated temporary Automation, System Knowledge, journal and reading stores.
Reuse the existing migration fixtures and a lightweight AutomationPage composition
only after auditing all paths/defaults to that generated root. No actual user
rules, Knowledge, images, Local Only, model/provider, native Root/Reader, retained
fixtures, host bridge or first-write/admission probe. Existing tests are candidates,
not execution authority or proof of current passing behavior.

Freeze the change-to-check map before coding and verify current input identities.
The implementation/evaluation must cover:

1. Visible ordinary review entry, candidate storage and selected example; advanced
   checked-subset and allowed-meaning choices over the same draft. Exact Help/F1
   → Library/Find/Return retains checks, all meanings, selected row and preview.
2. Dirty and failed note saves and a physically held guide search veto all result
   routes before parent apply. Resolve reading and retry explicitly; no replay.
   Empty selections remain refused, direct Accepted validates, and completed
   proposal handoff delivers one immutable checked-meaning decision to its owner.
3. The real lightweight parent/service path applies only generated temporary
   selections; read back stored intent, retained fields and owning success state.
   Separate callback-order component checks from canonical stored evidence.
4. Canonical temporary stale/refused apply, a bounded later-store failure and
   explicit reopen retain evidence and current data. Restore/read-back proves
   semantic records and unrelated data preservation under the existing guards;
   no universal retry or byte-exact Undo claim. Retain real failures rather than
   fixing core writers or disabling admission inside this Help child.
5. Reuse appropriate migration tests after scope review; do not launch native
   entry or arbitrary full-suite/scale cycles. Startup recovery, native pair
   concurrency and slow synchronous storage remain unqualified unless separately
   authorized and actually evidenced. Source rollback is not deployable recovery.

Add the goal-led `review-legacy-rule-intent` journey and join
`find-local-workspace-help`. Compare mature rule review and the existing migration
table: goal, scope, meaning choice, hypothetical example, primary migration handoff,
secondary reading and parent-owned result/recovery. Inspect supported 1080p in
dark/light for ordinary and advanced review, Help/Return, note/search refusal,
owning saved result and refused/reopened recovery. Pin actual source, tests,
captures and execution records. Keep global journeys partial for excluded native,
package, accessibility, real-user and independent novice criteria. Technical
passes or supplied examples alone are not novice comprehension evidence.

## Exit

C Plan ends with this contract, the source review and one C1 executable child.
The corpus remains 39 articles/revision18/32 contexts; no app version or application
test is produced by planning. Full LRN/G/H, remaining contexts/statuses/settings/
terms, projection repair, native/human/package and source/private-completeness/
export/deploy/push/CI criteria remain incomplete. Next: implement and evaluate C1
within this exact temporary source boundary. C3A/G16 and fixtures remain held.
