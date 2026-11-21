# Known-folder task ownership before Learning guidance

LRN-01G67B source-readiness evaluation and freeze complete. The
[frozen B1 contract](LEARNING_KNOWN_FOLDERS_ADMISSION_PLAN.json) separates task
ownership from B2's Help/reading/handoff work. No application code or tests are
changed by this Plan. Full LRN/G67B remain incomplete.

Product fit: retain an honest known-folder review and its owning Models window
while original launch is uncertain; keep stock manager/task and parent authority.

## Findings and reuse

KnownModelFoldersDialog's generic startup exception handler calls task.cancel,
disconnects cancellation and clears _task before offering Retry. Stock
CoordinatedCallTask.start now retains its exact job/observer and raises when
admission is unconfirmed. Its cancel unobserves the task. This child therefore
needs its own admission gate; existing selector/core qualification does not prove
this owner preserves observation. Reuse the two exact stock pre-enrollment
refusals with no job id. Unexpected failures remain held,not silently classified
as non-launch. S/T coordinator and task implementation remain unchanged.

Normal read-only Close intentionally detaches and suppresses late results; prior
tests cover that settled behavior. Preserve it for confirmed work. Unknown
admission instead retains the original task/observer and visible ownership.
Stop or a pending Close may request canonical cancellation without unobserving.
Only matching original terminal delivery can retire that UI hold; a permanently
unconfirmed original launch remains unresolved. None of this proves physical
thread drain,native safety or S never-entry recovery.

Parent reject and closeEvent currently ignore child refusal and continue hiding
the parent. B1 makes the helper report closure and those callers respect refusal
before browser artwork closure/parent hide. Parent Accepted completion already
checks remaining visible child before publishing fields;keep that guard exact.
The helper's explicit boolean contract requires two memory fixture returns to
be updated. One generic synthetic startup-error test must use stock non-admission
reasons;do not broaden product rejection classification just to keep it green.

## B1 executable boundary

Own only the known-folder admission/close paths,closure helper and two parent
refusal checks,three exact fixture/test adjustments and new metadata-only tests.
Preserve all other workspace AST,dirty provider/parent hunks,other helpers,core,
workers,guides,corpus and shipped identities. Target class and parent methods
match HEAD at e0421ce1 despite unrelated changes in the shared file.

Checks distinguish pre-enrollment refusal from unknown/no-id/retained-id start,
Stop/Close,original eventual terminal,duplicate/stale delivery,constructor failure
and settled normal detach. Real parent methods run only over existing memory
owners. Inspect synthetic held/retry/Close source states in both themes;do not
run actual registry/file fixtures merely to repeat their setup. Exact original
S/T source pins permit reuse;no new original-worker probes or native trials.

## B2 stays separate

KnownModelFoldersDialog._return_to calls super.accept then dispatches its action
unconditionally. After reading can refuse completion,this could still invoke
parent preview/reload/setup. B2 must check actual accepted completion and current
owner/context before dispatch,not merely add a Help button or assume accept won.
Preloaded construction,source freshness and explicit connected-read/picker
authority are B2's own mapping requirements. No exact-copy write/recovery work
is included;that remains G67C.

No C3A/fixtures/G16/G31/private/native/release hold changes. No actual source
read,folder listing/scan,model/hash/registry/profile/provider/reset,Local Only,
retained native fixture,Root/Reader,export/deploy/push/CI or context-coverage
promotion. Next executable action is G67B1 under the JSON acceptance criteria.
