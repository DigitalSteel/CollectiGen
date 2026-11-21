# LRN-01G43A1 - Duplicate-review write custody source checkpoint

2026-10-30;based on 5c2a201c. [Frozen Plan](LEARNING_DUPLICATE_REVIEW_PLAN.md).
[Pinned source review](patches/LRN-01G43A1-source-review.json);
[integration patch](patches/LRN-01G43A1-integration.patch).

Product fit:keep an explicitly accepted duplicate-review write observable until
its outcome returns. Reuse canonical services,stock coordinator/progress and
existing confirmation/result UI. Preserve image facts,exact decisions and recovery.

## Ownership and change-to-check map

G43A reproduced BUG-328;this single coordinator owns parent lifecycle/result
integration and generated tests. No delegation. Track accepted mark/recycle writes
separately from read-only search/restore/preview. Pending Close/Escape/reject/done
or cancel_work refuses to detach a write observer;read-only detach stays available.
No implicit Close/retry. Hide write Cancel and reuse stock scoped elapsed/activity
with owner-wired Close. Known result retained;external cancellation/failure no
longer claims no decision or file changed. Recycle outer failures have write-
specific uncertainty instead of generic search/no-image-changed text.

Nine parent methods changed,five helpers added. Raw sibling/history prefix and
all other methods exact. Both nested mark/recycle callables AST exact;canonical
writers/coordinator/currentness/protected views untouched.11 reference pins exact.
Planner coarsely maps256 shell-UI modules/smoke,no full-checkpoint flag;focused cases
and existing43 history cases cover this source boundary,not a full-suite claim.
No topic/corpus/version change;58 topics/rev37/51 contexts remain unchanged.

## Tests,visual review and retained failures

82 distinct checks pass:39 final new cases plus43 unchanged history regressions
from the earlier77-case combined run. New tests cover ordinary/preflight mark
success/failure and four completion routes;recycle component receipts;write cancel
without detach/replay;external late cancellation uncertainty;ordinary/preflight
read-only Close;outer authority failure and dark/light delayed/result states.
Every generated owned manager physically drains. No actual scan,decision/image/
recycle/reset/private operation. Canonical generated DTOs,actual constructor and
stock tasks are used;manually supplied empty group report/pair choices are setup.

Initial34-case run had12 failures from intercepting PySide warning rather than
the owning FooterMessageBox wrapper;correct that hook and strengthen conditional
recycle assertions.77-case combined run passed. Add authority failure and visible
uncertainty cases;retain all intermediate logs/XML. First Windows runner stopped
before QApplication because required profile-root flags were omitted;fix only
the existing validated-profile setup. Next run exposed missing fields in synthetic
DTO Qt callbacks despite test success. Use canonical generated fingerprints and
record callback errors. Visual review then exposed stale Ready to search during
pending recycle;fix owned busy text and assert accepted-result scope. Final39-case
run passes and final Windows log has no traceback/callback error.

Final visual03:8 Windows source cases/18 inspected captures,1920x1080 logical,
DPR2,Segoe UI10. Confirmation default Cancel readable;fixed footer shows write
scope,elapsed1s,unknown total,moving activity and waiting Close. Known results
and explicit uncertainty stay visible. Compare mature history custody/shared
progress:reuse fixed actions/scoped footer rather than a new progress panel.
Existing weak light borders stay UI-06/shared theme;generic Duplicate search
prefix belongs to G43B consistency review. No theme refactor.

Manual empty-group setup displays no search/empty previews while configured
choices exercise write custody. This is component evidence,not full first-run
or group/preview acceptance. Recycle submission bypasses its preview controls.
Actual normal/frozen Training entry,image evidence/protection,writer persistence,
global shutdown,interruption,recovery,native/package/font/accessibility and novice
acceptance remain untested. Required journey review stays partial.

Source patch inverse/forward recovery passes for two disposable normalized source
copies;not installed/user decision/family recovery. Source/capture/JUnit/recovery
identities are pinned in the receipt and .tmp/lrn-full/g43a1 artifacts.

Documentation and journey manifest checks pass. Owned navigation targets resolve;
full map retains680 preexisting errors with no new errors. Required reviewed
acceptance remains incomplete for explicitly untested connected/native states.

## Independent G43A2 gap and next action

BUG-328 Close-detachment source correction is retained;Evaluate remains partial.
BUG-329/G43A2 owns independent partial-family accounting. Existing recycle loop
raises on a checkpoint/currentness failure between families,discarding accumulated
moved results;generic per-family errors can also leave uncertainty. This source
path is unchanged here. External manager cancellation can suppress normal result
delivery;an unknown-outcome label is honest but does not recover known receipts.
No actual recycle-loss/corruption trial or physical writer failure reproduced.

Next freeze/execute G43A2 with generated no-IO adapters:two families,first known
completion,then cancellation/currentness/error at the next boundary;inspect stock
manager/task result retention before proposing any change. Compare returned versus
owner-known successful/uncertain counts and exact identities. Always drain. Own
only duplicate orchestration/result accounting;no canonical transfer/journal/
recovery or real image operations. A correction needs per-family known/unknown
evidence,no false zero/rollback claim,and must preserve search cancellation and
G43A1 custody. G43B guidance waits for this disposition/correction.

Census193=9 infrastructure+41 joins+2 legacy+2 holds+1 reviewed-open+138 initial
reviews unchanged. Full LRN/G/H remain active. C3A blocked;fixtures,G16/G31,
Root/Reader and Local Only untouched. Clean composition/shared Pack/private
completeness/native/package/recovery gates prohibit deployment/export/push/CI;
none attempted. Existing updater check retained;no repeated poll this run.
