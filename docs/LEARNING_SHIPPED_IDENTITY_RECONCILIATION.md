# Current shipped identity reconciliation

LRN-01H12 resolves the stale global snapshot found during G68A. The historical
fixture records81topics/revision63/74contexts;the pre-G68A cohort already held
83topics/revision65. Three reviewed source additions are now frozen in a
separate current snapshot:known model folders,exact copy and Category creation.
The canonical identity check reads that static snapshot,not generated expectations.

Current84topics/revision66/77contexts retain all81 earlier topic objects and74
bindings exactly. The old fixture remains byte-exact and its hash is checked by
a new history-preservation test. Its old source label points to the80-topic
pre-change commit;the exact81-topic source was verified at e0421ce1. This
provenance correction is recorded without rewriting the historical file.

Ten focused identity tests pass:the current positive check,eight rejected drift
variants and historical-preservation check. Original G68A mismatch and H12's
premature missing-fixture failures remain retained. Initial snapshot generation
correctly refused the old source-label mismatch;tests were launched too early
before the new fixture existed. After resolving the source identity and creating
the artifact,only those failed identity cases were repeated.

No runtime,guide,corpus,context binding,Category callback or historical fixture
changed. G68A's35 passing cases/18reviewed captures remain valid and were not
rerun. This is source identity evidence,not offline package startup,native
execution,actual data recovery,editorial comprehension or full LRN completion.
All C3A/fixture/G16/G31/S,privacy and release boundaries remain retained.

[Exact ledger](patches/LRN-01H12-source-evidence.json) records source/artifact
identities and result pins. Next LRN work may advance another dependency-safe
contextual source role;do not reopen settled native holds or replay this check
unless its shipped identities,bindings or snapshot inputs change.
