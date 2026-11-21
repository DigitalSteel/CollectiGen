# Manager legacy Reader compatibility continuation

Owner: ALPHA-01 / REL-02, existing BUG-317. The user selected a serial handoff:
Manager may close, launch Reader through its unchanged standalone launcher, and
reopen after ordinary Reader Close. This does not authorize new publication,
signing, tags, pushes, production activation or access to real catalogs.

## Verified functional milestone — 2026-10-19

The bounded synthetic legacy workflow now passes: genuine Manager-owned Reader
0.2.2 installation and healthy handoff, actual public 0.3.1 update and healthy
Close, confirmed rollback with usable 0.2.2 catalog/details, and final corrected
ordinary Reader Close followed by automatic distinct Manager return. Returned
Manager retains the healthy 0.2.2 connection and closes normally; the final whole
original scope retires with exit 0, empty Job, output EOF and no surviving worker.
All 29 catalog files remain exact. No forced termination or health injection was
used. Desktop control is released.

This combines pinned R2 real transaction evidence, R3 fresh Reader regression
and R4 final changed-boundary proof, with unchanged direct consumers verified
by `R8-REUSED-EVIDENCE.json`. The final run is retained in
`native-evidence-r4/BOUNDED-R4-RESULT.json`. It is not a complete rerun of every
transaction in build-r5 or a clean-machine/live-catalog qualification.

The full acquisition novice journey remains partial: recovery does not name
its destination version clearly; Manager returns on Dashboard at 1200x800 and
Reader actions require Applications plus scrolling. `ui-packaged-review-r4`
retains actual inspected captures and an explicitly incomplete packaged review;
its validator rejects full acceptance only for recorded confusion, untested
states and partial disposition. Source component reviews pass. ALPHA-01,
REL-02 and UI-06 are not marked complete. No publication is authorized.

## Source owner and reuse

Implementation is on the public-only source branch
`codex/manager-legacy-reader-recovery-20261018`, based on published Manager 0.5.1
commit `8fae47cbc41cd01b0ed2ec3128a36db4495952e7`. The isolated checkout is
`.tmp/release-work/manager-051-20261018/public-landing`. It preserves the unrelated
private development checkout. Candidate work/evidence is retained in
`.tmp/release-work/manager-legacy-reader-20261018`; these are local evidence paths,
not runtime dependencies or public release URLs.

Latest local source checkpoint: `fac81655640c9358ecf41fa587e8ba2a12b25881`,
following the initial 35-file source cohort. Source inventory SHA256:
`e5aaa93fcfc9350ef3dc4211df90f4bd01767344664b1e7174691e5ae45ad3a4`.
Earlier R7 `build-r4` passed both freezes, compiled-source checks and exact package
readback. Final R8 `build-r5` and bounded native evidence are retained below.

The candidate version is Manager **0.6.0-alpha.1**. Reader 0.2.2 and public Reader
0.3.1 remain unchanged. Their existing signed release envelopes and the exact
signed 0.2.2 standalone Root are reused; no new signature is generated. The
existing acquisition, settings writer, staging, recovery, authenticated control,
native process adapter, retained executor and progress components remain owners.

Within that source cohort:

| Boundary | Owner | Focused evidence |
| --- | --- | --- |
| Selection-only preparation and stale guards | `core/encyclopedia_legacy_handoff.py` | `tests/test_encyclopedia_legacy_handoff.py` |
| Fixed bootstrap admission and original Root request | `core/encyclopedia_legacy_host.py`; Manager `bootstrap_entry.py` | `tests/test_legacy_reader_protocol.py`, `tests/test_legacy_reader_rpc.py` |
| Review, cancellation and explicit close/open | `suite_core/manager/legacy_reader_handoff_ui.py` | `suite_core/tests/test_legacy_reader_handoff_ui.py` |
| Original non-killing Job, birth reconciliation, output drain and return | `suite_core/manager/legacy_reader_supervisor.py`; shared Windows native adapter | `tests/test_legacy_reader_supervisor.py`, `tests/test_legacy_reader_birth_recovery.py`, `tests/test_legacy_reader_job_policy.py` |
| Exact signed old Root package inclusion | `tools/build_manager_distribution.py` | `tests/test_manager_legacy_bootstrap_package.py` |

## Authority and recovery contract

An authenticated Manager request prepares only the saved Reader connection.
Explicit commit records a fixed deployment-local settings authority. The original
Manager must exit normally and fully drain before its lease is released and the
old standalone Root starts. The original outer supervisor retains its process
and non-killing Job until every descendant and output worker settles. A fresh
ordinary Manager admission follows. No PID discovery/adoption, fabricated health,
copied healthy journal, detached retry or force termination grants success.

Legacy-origin installations use the shared Reader settings store for both 0.2.2
and 0.3.1, preserving the Reader connection and catalog bytes through update and
rollback. Fresh 0.3.1
keeps its existing launch route. Cancellation removes only that request's newly
created authority pointer; unknown settings and catalogs are preserved. An
uncertain native birth stays retained; explicit cancellation is available only
for the positively identified original child that has never been resumed.

Product fit: this restores an existing Reader's update/recovery path through
reused signed installation and ownership services while preserving catalog
authority, recoverable previous code and ordinary process closure.

## Current evidence boundary

The exact stock standalone 0.2.2 launcher passed synthetic catalog browsing,
ordinary Close, saved healthy state and complete original native retirement.
All 29 catalog files, 201 Root files and 208 Reader inventory members remained
unchanged. This seed-only experiment is explicitly not Manager integration.

The source checks passed 261 tests, followed by 171 focused checks after the
handoff presentation and last-member/output-drain race fixes. The final
documentation-only source revision reuses byte-identical runtime/test evidence.
Real Win32 invalid-image and suspended-before-resume failure reconciliation also
passed. Fourteen light/dark dialog captures passed bounded source-component
heuristic review and the journey evidence validator. The canonical acquisition
journey remains partial; no novice study or full packaged acceptance is claimed.

The first packaged run passed fresh public Reader 0.3.1 install, launch,
synthetic catalog/details, ordinary Close, saved healthy state and complete
original process retirement. A genuine Manager-owned 0.2.2 installation also
completed. After a verified cold program exchange preserving all 249 protected
Reader/Data/State files, its handoff preparation failed before sending a request:
`original_readiness_reply_required`. Startup readiness and legacy preparation
incorrectly shared one outstanding-reply slot. No legacy Reader launched, no
legacy healthy state was granted, and no update or rollback was attempted.

The replacement source gives legacy requests their own retained reply record,
preserves the startup receipt and permits dismissal only when preparation is
positively proven unsent. Uncertain sent requests remain held. All 178 selected
checks passed; sixteen light/dark source-component captures passed the bounded
review validator, including the new unsent-refusal state. This does not establish
packaged legacy acceptance.

Ordinary Close was unreachable in the failed first-run frozen build. A separately
reviewed stop proposal received explicit authority, but its safety recheck found
both original processes had already retired with exit code 1. It refused before
opening process handles; no stop was performed. The original observer proved
empty Job membership, output drain and complete physical retirement. The cause
of abnormal exit is unconfirmed. The failed fixture is preserved.

The corrected R2 retry used two new synthetic roots. Fresh public 0.3.1 install,
ordinary Manager restart, Reader catalog/details, ordinary Reader Close and saved
healthy state passed on 2026-10-19. A genuine Manager-owned 0.2.2 installation
then passed legacy handoff and healthy Close, actual public 0.3.1 update and
healthy Close, and confirmed rollback with usable 0.2.2 catalog/details. Catalog
browsing used explicit folder selection after each launch; automatic catalog
restoration is not claimed.

Final automatic return after rollback was interrupted by
`retained_process_image_unavailable`: image observation was unavailable before
closure was positively confirmed. The exact Win32 cause is uninstrumented.
Check closure verified complete original native retirement and enabled ordinary Close; no forced termination was performed.
The last outer Root exited 1. This is usable real update/rollback evidence, not
full automatic-return acceptance. All scopes physically retired, all 29 catalog
files per root and protected unknown settings remained intact. Evidence is pinned
in `native-evidence-r2/BOUNDED-R2-RESULT.json`; R1 abnormal-exit evidence is retained.

The R7 source correction permits only that exact image-query failure followed by
positive exit on the same retained handle and an exact frozen verified identity.
Foreign identities, a still-live process and other observation failures remain
held. Original Job, output EOF and worker-retirement gates are unchanged. The
review distinguishes startup from return failures, provides an explicit next
action and hides unavailable cancellation. All 204 selected checks, reproducible
source export/readback and twelve inspected
light/dark return-review captures pass. The bounded source-component receipt
passes the journey validator; the full journey remains partial. Both final
freezes and package readback pass. The sealed `native-packet-r3/REVIEW.json`
covered the approved bounded regression in the two physically retired R2 roots.
Ten program files changed per root while all 280 fresh-root and 516 legacy-root
Reader/Data/State files remained exact. The R3 fresh Reader catalog, ordinary
Close and full outer retirement passed. Restored 0.2.2 catalog/details and
ordinary Close passed, but automatic Manager return again raised the image-query
error. Visible Check Reader closure succeeded; ordinary review Close then fully
retired the original outer scope with exit 1. No forced termination occurred.
The R7 packaged return review correctly named the return phase and exposed only
available actions. `native-evidence-r3/BOUNDED-R3-RESULT.json` retains the result.

R8 keeps the shared native identity check strict. Only the legacy supervisor
retains an exact image-query failure as pending for one fixed two-second interval,
requiring the original retained handle, exact Job, cached birth witness and
expected program. It grants no identity, readiness, health, closure or restart.
The existing worker rechecks; a matching live observation or positively signaled
exit resolves uncertainty. Mismatches and other native errors hold immediately;
persistent uncertainty enters the existing guarded review without extending the
deadline. Original Job membership, EOF and worker retirement remain mandatory.
A single queued closure-progress phase preserves its elapsed timer. Repeated
unsignaled image failures, eventual positive exit, fixed deadline, foreign-witness
rejection and no readiness inference pass deterministic regressions. The source
cohort passes 214 checks plus ten shared progress checks, export/reexport and
privacy/inventory readback. Both inspected progress themes and the bounded
component review validator pass. Final R8 `build-r5` passes both freezes,
compiled-source checks and exact package readback. The approved sealed
`native-packet-r4/REVIEW.json` legacy-only retry exchanged eight backed-up program
files in the physically retired synthetic root, preserving all 539 Reader/Data/
State files byte for byte. Restored 0.2.2 opened its catalog/details, closed
normally and automatically returned to a distinct ordinary Manager admission.
The returned Manager displayed the healthy 0.2.2 connection, closed normally and
its whole original scope fully retired with exit 0. Final program inventory,
all 29 catalog files, sentinel and unknown settings remain exact. No closure
review or forced termination was needed. The transient closing progress window
retired during capture reacquisition; the exact pending identity phase remains
source-component evidence. `native-evidence-r4/BOUNDED-R4-RESULT.json` seals the
functional pass; full novice journey acceptance remains explicitly incomplete.

R3 also showed Manager returning to its 1200x800 geometry after fresh Reader
Close, moving Reader actions below the visible viewport. The capture is retained
against UI-06; app behavior versus automation activation is not yet isolated.

New-user review remains active. Recovery under Details does not name the target
version clearly; this is retained against UI-06 rather than claimed as completed
novice acceptance. An early return-progress capture looked clipped, but a later
stable capture wrapped fully; persistent clipping is unproven. The published
0.5.1 scope remains unchanged. No new publication is authorized.

The main checkout's navigation validator reports 643 preexisting untracked or
ineligible targets, including earlier Manager/Organizer work. The new contract
link resolves correctly and adds no validator errors; those unrelated files
were not staged or changed. The public source diff passes `git diff --check`
with `core.whitespace=cr-at-eol` for its preserved CRLF source files.


## October 19 Manager UI audit continuation

The R14 UI build completed fresh public Reader 0.3.1 installation, native catalog
and details, ordinary Close and saved healthy state. Legacy 0.2.2 handoff,
explicit synthetic catalog selection, ordinary Close and automatic distinct
Manager return also passed. Applications and maximized geometry were restored
before tool activation; activating the window itself restored normal geometry.
Three original scopes fully retired with exit 0, without forced termination.
The actual native diagnostics destination picker produced a verified runtime-only
ZIP; guarded Ollama setup Save kept access off and Cancel preserved exact bytes.
Servers refresh/progress settled visibly; native cancellation was not established
because sampling finished before cancellation, so cancellation remains source evidence.

The consolidated repeat update stopped safely at immutable_version_already_exists
because the preceding rollback retained the public 0.3.1 package directory. Reader
0.2.2 remained selected. This run does not establish updated UI transaction acceptance.
Evidence is retained under manager-ui-workflows-20261019/native-evidence-r2,
including CONSOLIDATED-R2-RESULT.json and the retired original-scope receipts.

The follow-up adapts the existing staging engine to verify and reuse exact retained
signed package bytes for an explicitly reviewed repeat update or reinstall after
Undo. It preserves authenticated current/prior journals, supported upgrades,
root/native admission, stale guards, archive/inventory verification, original files
and recovery. Changed/unlisted payload files hold before transaction writes.
The same owned batch fixes a clipped enabled Save connection button using shared
measured sizing, confines Ollama informational hints while preserving real errors,
and gives an absent Reader the admitted Find reader route from Dependencies.
Current exported source R17 passed 381 affected checks with exact source readback.
Actual source-entry and packaged UI/transaction checks remain separate gates.

The shared legacy connection authority selects the Reader executable. The stock
legacy Reader required explicit catalog selection through its Folder picker;
automatic catalog reopening is not claimed. All catalog bytes remained unchanged.
The public 0.5.1 scope and publication authority remain unchanged. UI-06 acceptance
and this broader Manager workflow review remain incomplete pending current evidence.
