# G88C3 terminal-promotion disposition and frozen implementation

Planning deliverable complete at source313314fd. G88C3's broader terminal/restart
acceptance remains open and is implemented only under LRN-01G88C3I below. No
application, capture or recovery test ran for this planning step. The retained
G88C manifest-fault case is the discriminator, not a reason to rerun its seven
passing cases. C3A remains blocked and retained fixtures untouched.

## Proven boundary and reuse

KnowledgePromotionService.apply already keeps RulePairAdmission through validation,
participant writes/rollback and final manifest publication. The existing test
`test_promotion_actual_profile_admission_covers_terminal_publication_and_errors`
explicitly treats a raised manifest write as unconfirmed, not rollback. The
original dialog's uncertain latch prevents replay within that review. These are
settled correct behaviors, not newly discovered data loss or false UI success.

The actual gap is durable classification after the review/process is gone:
_apply_admitted writes recovery status complete before promotion_manifest.json.
The generated G88C fault proves all five participants can be saved with backups,
but no final manifest/report. Schema1 recovery has targets/existence only; it
cannot prove each expected after-state or settle an absent/diverged terminal
manifest. There is no promotion-specific restart inspection/admission consumer
in the inspected owner. A fresh review's uncertain latch is not durable evidence.

Stock path: keep _write_payload, verified read-back, exclusive backup-directory
creation, RulePairAdmission and original dialog error/hold handling. The existing
Knowledge Pack implementation supplies a reference pattern for exact before/after
fingerprints, receipt pinning, all-target preflight and divergence refusal.
Its _restore_pack_transaction and _pending_pack_receipts are Pack/catalog-specific;
do not import them to make promotion pretend to be a Pack. Linked Knowledge
admission currently has a fixed participant family; do not extend its schema or
enroll new shared writers in this task. The unmet requirement is a small local
promotion terminal receipt and read-only classification/admission, not a generic
transaction engine or automatic restore command.

## Frozen LRN-01G88C3I implementation

Owned production scope: KnowledgePromotionService.apply/_apply_admitted and only
direct local receipt/type helpers in core/knowledge_promotion.py. Tests extend
the private generated-data promotion qualification module and existing narrow
promotion tests where their terminal contract changes. Existing Qt error text
transport and uncertain hold are reused; no new button, Root/page entry, writer,
resource, catalog, Pack or shared locking change is authorized by this plan.
Preserve every unrelated dirty hunk. The five-file closure stays canonical.

1. Add a versioned local promotion receipt that distinguishes prepared,
   participants_verified and complete/restored. Retain schema1 receipts unchanged;
   never infer that a historical complete schema1 receipt is a proven transaction
   failure or start a global legacy migration. Explicitly inspected ambiguous
   legacy evidence is unknown/manual-review, never permission to mutate.
2. Pin actual backups, root-relative participant targets, before fingerprints
   and observed verified after fingerprints/absence in the receipt. Record the
   exact expected terminal manifest payload before its publication. Reuse the
   original writer/read-back; do not duplicate its OS-dependent serialization
   just to predict a byte hash. Any write-to-receipt crash window is unknown and
   held rather than guessed or automatically repaired.
3. Final completion requires read-back of the exact manifest and all participant
   fingerprints, then verified durable completion receipt. A writer exception
   after publication may be classified from durable exact read-back without
   replaying a write. Return normal PromotionReport only when that complete
   durable outcome is proved. Otherwise raise an explicit promotion-held result
   naming verified/unknown effects and retained recovery location; use the existing
   dialog error/uncertain path. Never promise rollback after verified participants.
4. Before another apply under the same native admission, inspect only the bounded
   local promotion-receipt namespace for unresolved current-version operations.
   Validate receipt format, rooted targets, redirects, exact backup/current state
   and receipt identity. Prepared/unknown/missing/diverged/corrupt evidence holds
   new writes. Completed prior operations do not block later legitimate changes.
   Read-only inspection does not clear, finalize, restore or replay anything.
5. No automatic recovery or new recovery UI is implemented. A deliberate future
   repair/finalization command would require its own exact before/after contract;
   this child ends with truthful durable classification and fail-closed retry.
   Preserve the existing in-process participant rollback behavior; do not turn
   this terminal fix into a broad restore redesign or power-loss guarantee.

## One final validation matrix

Author all affected tests and docs before execution. Use only newly generated
isolated stores; original native profile lock is allowed, subprocess/GPU/Root/
Reader/private/default data and retained fixtures are not. Run the completed
child's final matrix once, fixing only failures or invalidated checks:

- Terminal manifest failure before publication and exception after actual write:
  no write replay, exact verified versus unknown outcome and retained backups.
- Completion-receipt failure before and after actual write: durable read-back
  controls return/hold, never an in-memory status flag.
- Fresh-service apply against unresolved current receipt: no participant or
  manifest mutation, even when candidates are supplied explicitly.
- Read-only inspection of exact, absent, stale/diverged, corrupt/redirected
  receipt/backup/current targets: classify/hold without overwriting or clearing.
- Existing success/participant rollback and admission expectations: select only
  checks invalidated by the actual code diff; unrelated A/B/C1/C2/LRN cohorts
  remain retained. Do not rerun the full root or all contexts.
- If changed typed error text reaches the original warning, inspect that actual
  light/dark warning once with generated effects and explicit stock font; keep
  original-page, true restart/power-loss/concurrent process and novice/package
  acceptance distinct. No screenshot of a hidden state counts as visible proof.

The implementation brief must bind exact case nodes to these finite cells before
coding. No benchmark, new dependency or all-suite fallback is required. Scope
completion means terminal status is truthful and a fresh operation cannot replay
unresolved work; it does not mean recovery execution or the full LRN milestone
is complete. Local source rollback is the narrow clean patch; no installed
artifact/deployment/public export/CI or version qualification is planned.

Product fit: preserve reviewed reusable knowledge and later corrections while
making saved participants, completed publication and held recovery distinct.

## Implemented source disposition

G88C3I now source-qualifies this frozen boundary:22 distinct first-execution
passes/10inspected frames; [evaluation](LEARNING_PROMOTION_TERMINAL_EVALUATION.md).
The extra3cases are the original admission method invalidated by the terminal
order/after-write contract, not a repeated campaign. Current-version unresolved
receipts hold fresh Apply; durable completion requires exact publication/receipt.
Legacy receipts stay unmodified and no automatic repair is added. Whole G88C
original-entry/restart/concurrency/native/package/novice acceptance stays open.
