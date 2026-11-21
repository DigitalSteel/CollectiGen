# Known-folder guidance and reading-safe handoff

LRN-01G67B2A implements the [frozen A contract](LEARNING_KNOWN_FOLDERS_GUIDANCE_PLAN.json).
The exact Help/F1 guide distinguishes saved folders from inventory captured by
an import plan,source reading from preview,and preview from registration or
import approval. All81 older topics remain exact;the additive82nd topic uses
cohort revision64 and the known-model-folders context.

## Decision boundary

KnownModelFoldersDialog now uses the stock Learning owner. Reading refusal
precedes paging,picker,read/check submission,handoff and normal Close effects.
Private Learning notes preserve the folder/parent context;actions are retried
only by an explicit choice after reading settles. Stop Read retains its existing
cancellation role. The parent rechecks its lifetime/busy state after settling
reading and before constructing a child.

Parent actions dispatch once only after this attempt's actual Accepted signal,
with a current,visible,idle owner and original child. A false accept,old dialog
result,reading veto,superseded intent or replaced owner cannot dispatch. Preview
also checks the cached source token;reload/setup retain deliberate recovery
scope. No new UI-thread network/file revalidation or callback replay.

The original B1 admission,finish,cancellation and confirmed read-only detach
methods stay exact. Uncertain startup retains its original task/observer;held
details no longer suggest disabled setup/browse/read actions. C1 parent note
consent and all core/worker/source producer code stay unchanged.

## Evidence and remaining scope

[Source ledger](patches/LRN-01G67B2A-source-evidence.json) and
[review receipt](patches/LRN-01G67B2A-source-review.json) pin71 distinct passing
targeted cases and18 inspected dark/light source captures.36 cases cover new A
behavior,31 cover affected B1 routes,four cover guide/schema/provenance. Actual
Learning notes save only in isolated synthetic profiles. Captured inventories,
task results,parent actions and picker returns are metadata/memory actors;read,
check and canonical parent preview functions are never executed in these tests.

Only affected prose/entry checks were repeated after visual review. Passing C1,
unchanged guide/corpus/core and unrelated native evidence was not replayed.
The planner's coarse shared-help/full flag is accounted for by the scoped ledger
and exact old-body/source/cohort proofs;this is not full-suite qualification.

Whole known-folder/LRN acceptance remains partial. Normal source-read/check
elapsed/activity feedback belongs to B2B. Normal Models entry,actual connected
reads or folders,model/registry effects,physical drain,forced destruction,full
keyboard/accessibility,native/package and independent novice acceptance remain
unverified. No deploy/export/push/CI/version qualification. C3A,G16,G31,S and
retained fixtures stay unchanged;no probes,Root/Reader trials or actual resets.

Product fit:make recorded-source decisions understandable while reusing stock
reading and custody controls;preserve private notes,source and recovery authority.
Next:LRN-01G67B2B exact existing activity/footer binding,then its focused checks.
