# LRN-01G42A - Distinct-history result-custody evaluation

2026-10-30;based on c2bbe8f64dc2e2ee72ef113968e2202dbb05a374. [Frozen boundary](LEARNING_DISTINCT_HISTORY_PLAN.md).
[Pinned observation and retained evaluation source](patches/LRN-01G42A-custody-evaluation.json).

Product fit:keep an accepted durable-decision operation's result observable
before adding instructions around it. Reuse the current Qt dialog/task/coordinator;
preserve the mark store,images,Knowledge,protected previews and recovery authority.

## Bounded evidence and result

One generated no-IO callable held by Event ran through the actual current
BackgroundJobManager and CoordinatedCallTask. The actual DistinctHistoryDialog
type was initialized only as QDialog with lifecycle fields supplied directly;
its normal constructor,history store,protected preview and state were not run.
Actual Qt Escape exercised its existing reject override. This is component
lifecycle evidence,not an end-to-end duplicate workflow or visual acceptance.

Before callable return:the dialog became hidden and finished Rejected;the
adapter was cancelled and its observer detached. Release the same held callable
once:the generated effect completed,but the manager ended cancelled and the
owner received zero complete/failed/cancelled deliveries. Finally released the
hold and asserted owned coordinator shutdown/drain. No task/process remains.

The test intentionally asserts reproduction of the undesirable result;its one
pass is evidence of BUG-327,not a functional acceptance pass. The initial run
stopped during collection because the tests helper was not on sys.path. Add only
the known repository tests directory,then run once successfully. Both logs/XMLs
are retained;the artifact embeds the exact evaluation source and current pins.
No application source or real decision/data was changed. Dirty worker/coordinator/
core sources remain pinned reference dependencies;no clean composition claim.

Source interpretation:DistinctHistoryDialog.reject calls task.cancel then
QDialog.reject. CoordinatedCallTask.cancel unobserves and suppresses delivery;
the removal callable invokes remove_key without an in-transaction checkpoint.
The generated effect demonstrates that cancellation after acceptance cannot
establish that an actual store write did not occur. It does not prove a real
write,corruption or lost image data. Resolved BUG-168 was a different Mark
Distinct UI-blocking/freshness issue;no existing exact custody finding was found.

## BUG-327 / G42A1 frozen correction

Prioritize this ordinary safe-use result-custody defect before G42B guidance.
Only DistinctHistoryDialog lifecycle/progress/result and required imports are
owned;preserve every raw byte outside that class/import join. No parent duplicate
review,coordinator,decision writer,preview worker or broad test adoption.

Once Remove Mark is accepted,retain its observer until terminal delivery. Pending
Close/Escape/reject/done must refuse completion without task.cancel/unobserve.
No automatic Close,retry or removal replay. Idle Close still cancels only owned
preview tasks as before. Exact selected key stays bound despite later read-only
selection. Success emits changed(key) exactly once and refreshes once;show the
known removed/already-absent result. Failure or cancellation clears busy state
after terminal delivery,retains truthful uncertainty and allows deliberate review/
retry;never claim a late cancellation rolled back a transaction.

Reuse WindowJobProgress/bind_job_progress for scoped elapsed/unknown-total activity,
not a new timer/worker. This accepted bounded transaction has no new safe-cancel
promise. The existing Close action may serve as the owner-wired refused completion
control with an exact waiting tooltip;do not present generic Cancel Safely if
it would detach or overclaim reversal. Keep status and next action visible.
If a stock helper cannot express that capability,record the concrete gap before
extending it. Do not create a fake cancelled transaction or recovery artifact.

Verification:actual generated held task success/failure plus pending Close,
Escape,reject and done;observer retained,no premature finished,no duplicate key
delivery,no retry replay;terminal known-result acknowledgement and deliberate
Close;idle preview cancellation. Use generated state and no real transaction
first. A separate exact temporary-store test is permitted only after rechecking
the store/DTO ASTs against HEAD and proving no image/profile access;it remains
synthetic storage evidence. Existing broad duplicate UI tests construct real
service/profile owners and are excluded. Pin all reference-only dirty inputs.

Review dark/light1080p busy/result/error/retry and idle states,including delayed
scope/elapsed/activity. A constructor-bypassed shell does not qualify the normal
history view;use a generated no-IO constructor fixture for applicable visible
states while forbidding previews/service/store scans. Source inverse/forward
recovery and docs/journey/map complete the source checkpoint. Actual caller,
durable transaction/native/global Close/package/fonts/novice acceptance stays open.

## Post-evaluation

G42A complete:the single frozen criterion is reproduced and disposition recorded.
BUG-327 is open;G42A1 ready Implement/Evaluate. G42B depends on its correction.
No new topic/context or completion-count change:193 baseline identities remain
9 infrastructure,40 joins,2 legacy,2 holds,1 reviewed-open,139 initial reviews.
Full LRN/G/H remains open. No deployment/export/push/CI or runnable version.
C3A blocked;fixtures,G16/G31,Root/Reader,Local Only and privacy untouched.
Next implement G42A1's exact result-custody/progress correction;do not launch a
duplicate scan,real history removal or native trial to reproduce it again.
