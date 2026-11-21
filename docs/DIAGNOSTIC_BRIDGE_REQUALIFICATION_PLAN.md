# SUITE-08B2 current-source observer requalification plan

Completed 2026-10-27 against 5c44275c. Product fit: recover trustworthy diagnostic
regression coverage using the existing observer and lifecycle checks, preserving
original operation authority, source ownership and content-free evidence.

## Source comparison and limits

The historical [canonical landing](DIAGNOSTIC_CANONICAL_BRIDGE_SIGNAL.md) pins
bridge source bb13562c; the current source is 1fae0bd8 (full hashes and exact
dependencies in [receipt](patches/SUITE-08B2-plan.json)). This mismatch explains
the 24 retained setup errors before observer behavior is exercised. The three
import assertions fixed by 08B1 are a separate issue. No duplicate bug is opened.

Static comparison with the reviewed candidate patch confirms the complete frozen
LifecycleAdmission class and the complete observer notification block remain
identical. AST inspection confirms admission_observer still defaults to None.
The current bridge additionally contains metadata binding/completion, exclusive
disposable module ownership/worker support and additional snapshot/ticket fields.
The historical whole-file guard is therefore obsolete for current qualification;
matching the observer additions alone does not establish surrounding admission
semantics or harmless source drift.

The exact original source backup named by the landing document was checked and
is unavailable. Reconstruction stopped before patch application; no backup,
expected source or full historical diff was fabricated. No broad Temp search,
retained fixture access or native source recovery was attempted. Historical
whole-source equivalence remains unproved. Current code has no tracked Git
history at this path; the landing document is historical evidence, not new proof.

## Frozen implementation boundary: SUITE-08B2A

Use the existing diagnostic bridge tests as the smallest stock qualification
path. Preserve LANDED_PIN and the original pre-landing isolated fallback. Add a
separately named current-source qualification pin for the exact current bytes;
do not overwrite historical identity. Only finite test admission deltas are
owned. Keep the 08B1 import helper and unchanged lifecycle/observer assertions.
No runtime fix, shared production ownership, UI or package change is in scope.

Acceptance requires all 25 bridge checks, including the 24 blocked cases, and
the five-module 86-case diagnostic set. These cover foreign/generation/session,
stale/cancel/sequence/unaccepted/malformed results, failure and cleanup, observer
exception isolation and original error/recovery linkage. Preserve subprocess,
socket, DLL and Thread.start guards in the pure lane; the existing separate
owner-placement tests alone retain their bounded stock threads. Source must
match its pin before and after; unexpected hashes must still refuse.

Retain baseline and failed evidence. A real assertion failure stops current
qualification and is triaged without weakening expectations or changing runtime
code silently. Preserve the preexisting untracked test file through an exact
finite patch and pre/post hashes; never commit it wholesale. Review the owned
diff, document actual counts, verify the patch and make a narrow local checkpoint.
No deployment/version change applies to this test-only lane. Publication needs
a clean allowlisted integration; this private planning checkpoint is not pushed.

Passing these checks qualifies only the existing disabled-worker observer
contract on the pinned source. It does not qualify metadata/disposable worker
execution, cross-thread producer composition, native startup/Close, package or
user-data safety. C3A, 08C and the held 07B application criteria stay incomplete.

## Selection and evaluation

No other chat owns this diagnostic lane; the unrelated active queue was checked.
08B2 is the independent reproducible test-admission issue ahead of SUITE-09's
acquisition planning. Codex update check reports current. This planning outcome
ends with the comparison above and ready child 08B2A; no pytest or application
trial was run, and no native fixtures, shared caches or Local Only data were read.
