# SUITE-08B2A exact current-source observer qualification

Completed 2026-10-27 against 8c8b4f79. The five-module diagnostic component run
passes **91 tests**, with no errors, failures or deselections. This includes all
25 existing observer tests, the previously blocked 24 cases, and five new source
admission checks. The retained 08B1 failure evidence has not been overwritten.

Product fit: restore trustworthy diagnostic regression checks using the existing
bridge, lifecycle fixtures and observer contract while preserving operation,
privacy and recovery authority. No production behavior or visible UI changed.

The test admission now names CURRENT_QUALIFICATION_PIN separately from the
historical LANDED_PIN. Both exact identities are accepted in the canonical test
branch; the original pre-landing isolated fallback remains unchanged. Three
negative cases reject an unknown digest, the pre-landing digest presented as
canonical, and an altered current digest. The runtime source matches
`1fae0bd8419cf8fa6735b7546dfb361cf3e89b085081e753f009b8be6b5246c4`
before and after qualification. This does not establish historical source
equivalence or recover the unavailable original backup.

The same existing behavioral assertions now exercise the pinned current bridge:
exact request/session admission, stale/foreign/cancelled/malformed rejection,
failure and cleanup handling, observer exception isolation, and original error
and recovery linkage. No expected outcome was relaxed. Existing process, socket,
DLL and worker-start exclusions are unchanged; the separately scoped existing
owner-placement tests retain their two bounded stock-thread cases. No
QApplication, Root/Reader, native probe, external network or retained-fixture
operation occurred.

The historical bridge test file was already untracked. Only the finite admission
delta is committed as a [patch](patches/SUITE-08B2A-source-admission.patch), with
pre/post and dependency pins in the [receipt](patches/SUITE-08B2A-result.json).
Whole unrelated test/source files remain outside the checkpoint. Stock Git
reverse-check with --unidiff-zero verifies the patch against the tested file.
Evidence is under `.tmp/suite08b2a-requalification-20261027`; the planner selected
the affected test module, no visual scope or full-checkpoint gate. The additional
four diagnostic modules supply the frozen connected regression scope.

This qualifies the existing disabled-worker observer component contract on those
bytes. It does not qualify metadata/disposable worker execution, producer/export
composition, application startup/Close, packaging or live-data recovery. No
deployment/version bump applies to a test-only delta. The affected test owners
are absent from the public-source allowlist, so this private finite checkpoint
is not pushed as an unqualified public export.

The diagnostic pin blocker is resolved within this scope. C3A, 08C and 07B's
application criteria stay held. Next independent outcome: SUITE-09's bounded
acquisition evidence plan; no further C3A planning/probe is opened.
