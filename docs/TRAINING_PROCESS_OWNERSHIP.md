# Controlled trainer process ownership

**Owner:** `TRN-04`. **Status:** Internal process/recovery primitive qualified
with synthetic jobs on Windows, 2026-09-06. No real trainer is connected or
enabled. The read-only SDXL LoRA preview remains non-executable.

This milestone provides the recovery foundation for carrying a reviewed dataset
and recipe into local training. It reuses the shared `BackgroundJobManager`,
existing stable-file identity checks and the model registry's process-lock and
verified-publication pattern. Ordinary Image Knowledge, packages and model
registration stay under their existing authorities. There is no new page or
automatic training action.

## Process plan and admission

`TrainingProcessService.prepare()` creates an immutable in-memory plan for an
explicit command, selected input files and an unused child workspace within an
existing local job root. The fingerprint covers the run identity, exact command,
input SHA-256/file states, parent identity, preview fingerprint, timeout and log
bound. It validates before reservation and rechecks all selected input bytes
before creation, while the root process is suspended and after normal exit.
It does not infer additional files referenced by arguments, discover an
environment, load a model, or qualify an arbitrary command as a safe trainer.
Future adapters must supply their complete applicable input/runtime inventory.

Schema-2 plans additionally bind up to four explicitly selected software trees
to canonical inventory manifests that are themselves exact selected inputs.
They verify all file bytes and directory membership at all three launch/exit
boundaries; source, bytecode or native-library drift cannot hide behind unchanged
package versions. Both prelaunch passes share a 180-second verification budget;
post-exit verification gets a fresh bounded phase. Cancellation or expiry while
suspended stops the owned tree before releasing capacity. Existing schema-1
fingerprints and recovery remain compatible. Schema-2 recovery validates its
stored aggregate inventory receipt without re-reading a changed runtime.

During `execute()`, each of those three verification passes now runs in a helper
process inside the same Windows Job as the trainer. The controller performs no
selected-input filesystem reads while waiting: it checks cancellation, the
shared deadline and process state. A stuck selected-input
stat/open/read therefore cannot prevent the controller from requesting whole-job
termination. Helpers retain the same full-byte and membership checks. Both
schema-1 and schema-2 plans use this boundary without changing their fingerprints
or the existing recovery protocol.

This boundary assumes the app runtime, OS control APIs and owned journal volume
remain responsive. If Windows cannot confirm job death, recovery retains the
active receipt and GPU slot. Standalone source/software inspection and plan
preparation still use cooperative filesystem I/O before a trainer or GPU slot
exists; those preflight operations remain background-only and their containment
is separate remaining `TRN-04` work. No universal faulty-device recovery claim
or real-training readiness follows from this internal qualification.

The blocking internal `execute()` API requires that exact fingerprint. Its
caller must run it off the Qt thread; no current application action calls it.
This API precondition is not the future user's launch confirmation, installed
runtime qualification or permission to execute the read-only trainer proposal.

Admission reserves a GPU slot through the existing coordinator. Contention
returns held without creating a run. A stable process-lock file serializes
owners sharing the same job root across app instances. It does not arbitrate
other applications or independently chosen roots; the future application
integration must use one canonical private job root and assess outside GPU use.
CPU and I/O work retain their separate coordinator capacity.

## Contained creation and lifecycle

The Windows 10+ backend uses a named, non-inherited Job Object with kill-on-close
and no breakaway flag. It assigns membership as part of process creation using
`PROC_THREAD_ATTRIBUTE_JOB_LIST`, then retains the root suspended until selected
inputs and its running receipt are verified. This avoids a separate create/assign
interval in which owner termination could leave an unowned child.
[Microsoft's creation-attribute contract](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute)
documents this Windows 10+ facility.

Creation specifies the executable and quoted argument array directly, with no
shell, a private working directory, hidden startup, closed stdin and an explicit
inherited-handle list. The owner handle is excluded. Descendants created through
ordinary process creation remain in the job; termination covers the whole job.
The backend queries active process count before declaring it stopped.
[Microsoft's Job Object lifecycle](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)
also defines the relevant inheritance and destruction behavior.

The owner reserves the journal and active pointer before the first verifier, so
even an owner crash during early verification has recoverable evidence. A helper
borrows the existing Job handle; closing the helper does not close or detach the
trainer's Job. Before accepting a reply, the controller requires the helper to
exit and active process count to return to the previous value
(one suspended trainer before resume, zero before creation or after exit).
Unexpected helper descendants fail and terminate the whole Job. Helpers use the
app's Python with isolated/no-site/no-bytecode startup, load only the required
stdlib-based core modules, and never initialize the application or user stores.

Cancellation is termination, with no supported pause, graceful checkpoint save
or resume. The service polls cancellation/health at short bounded intervals and
throttles coordinator updates. Shutdown is recorded as interrupted. Unexpected
stdin prompts receive EOF; a deadline stops stalled processes. A root that exits
while descendants remain active after a short accounting/drain interval fails
and terminates them. GPU capacity stays held throughout. An exit code of zero
becomes **exited_unverified**, never a completed training result or registry write.

When termination cannot be observed, the GPU slot remains held and an active
receipt prevents another run at that root. The owner records its exact held
slot before releasing the root lock, so one concurrent recovery can reconcile
it. Recovery releases only that matching slot after fresh proof of tree death.
The future interface must expose this state and must not present coordinator
worker pause or an early shutdown return as proof that a trainer stopped.

Job Objects provide lifecycle containment, not a security sandbox. They do not
prove all possible launch mechanisms are contained, prevent arbitrary filesystem
writes by trusted code, or enforce network denial. Native GUI prompt behavior,
hostile runtime behavior and actual trainer cancellation remain qualification
gates; hidden startup is not a guarantee that a program can never show a window.

## Environment and private evidence

The child receives an allowlisted environment: Windows system paths, private
temporary, home and cache locations, Python isolation hints and telemetry opt-out.
It does not inherit proxy, token, credential or arbitrary parent variables.
The synthetic Python jobs additionally use isolated/no-site startup.

New schema-3 plans bind `environment_profile=local-processing-v1` to the preview
fingerprint, recovery projection and all three input-verifier phases as well as
the root process. This profile omits `HF_HUB_OFFLINE`, `HF_DATASETS_OFFLINE` and
`TRANSFORMERS_OFFLINE`. The ordinary Windows Job installs no firewall, network
policy or Python network/process denial. This leaves normal connectivity subject
to the machine's existing network configuration; it does not prove internet
availability or authorize a download, credential or user-data transfer.

Schema-1/2 plans retain their exact historical fingerprints, receipt fields and
`diagnostic-offline-v1` environment semantics. Unknown profiles, a local profile
substituted into an old plan, or a legacy profile substituted into schema 3 fail
validation before launch/recovery. Schema 3 supports zero to four inventory
bindings for the shared primitive; full native loading requires both selected
environment and base-Python inventories. Credential/proxy configuration for a
future supported online adapter remains a distinct user-controlled capability.

Unknown child output cannot be safely redacted by a generic regex. The reader
therefore hashes and counts at most the configured byte limit, discards raw
stdout/stderr and persists only an opaque digest/count/completeness summary.
Exceeding the limit fails and stops the tree. Summary write/read-back failures
also prevent success. A qualified adapter may later add a separately tested
structured/redacted progress format; arbitrary text does not gain that status.

The durable plan projection contains owned workspace identity, complete
plan/preview/command fingerprints, selected input hashes/sizes and bounds.
Raw arguments and selected input paths remain only in the in-memory plan.
Managed OS/unknown errors are sanitized; the service does not echo arbitrary
exception text into recovery evidence. All receipts remain private because even
owned workspace paths and fingerprints can identify local work. These rules
govern CollectiGen's evidence, not arbitrary files a future trainer might create.

Verifier requests are limited to 256 KiB and travel through a pagefile-backed
Windows memory mapping; no request file or selected-input paths are written.
Only its random mapping name, length and SHA-256 appear in helper arguments.
Mappings retain the creator token's Windows access permissions: this is local
in-memory transport, not confidentiality from other processes running with the
same account or permission to inspect the controller. No peer-process security
sandbox is claimed. The same mapping reserves a length-prefixed, at-most-4-KiB
reply, copied only after the helper and its descendants have exited. The
controller never reads the helper's synchronous output pipe: arbitrary stdout
cannot become evidence, and a helper blocked by output flooding reaches the
same cancellation/deadline path. This avoids depending on
[PeekNamedPipe](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-peeknamedpipe),
which Microsoft documents as potentially blocking on a synchronous handle in
a multithreaded app. A valid reply binds the nonce, phase, request hash and process-plan
fingerprint. Three distinct canonical phase receipts are read back, their ordered
hashes are committed to the terminal journal, and parser qualification verifies
them independently. Missing, modified, repeated or stale proof remains held.

## Reservation and recovery

The optional internal `running_observer` hook supports the
[parser-ready native observation](TRAINING_RUNTIME_QUALIFICATION.md#live-native-module-observation).
It runs only on the background owner and must remain bounded, using process
handles and memory rather than selected-file reads. Observer errors, cancellation
and expiry enter the existing whole-Job stop/recovery path. Successful process
exit requires its final exact receipt check; only then does the terminal journal
bind the native-observation artifact hash. The same hook also binds the
[contained preflight result](TRAINING_RUNTIME_QUALIFICATION.md#contained-standalone-preflight)
under its distinct `preflight_receipt_sha256` field. The optional cancellation
callback applies through verification and execution; it cannot bypass a held
process tree. The hook supplies no new user launch authority. Legacy process-plan
fingerprints and recovery stay compatible.

Each run reserves a fresh directory exclusively. Existing content is never
overwritten, cleaned up or adopted as its output. The run keeps separate
`events/` and `work/` directories. Append-only, sequential, hash-linked JSON
events are created exclusively, flushed and read back. Unknown, oversized,
partial, missing, reordered or changed events hold recovery rather than being
repaired by overwriting them. A small root-level active pointer is created
before process creation and blocks a new launch until exact reconciliation.

Normal terminal publication first records observed tree death and unverified
output status, then removes only the matching active pointer. Failures retain
the last valid evidence and every partial output. A crash after terminal
publication but before pointer removal is idempotently recoverable. A torn
receipt or unavailable/moved workspace remains held for deliberate restoration
or review; this milestone does not invent or automatically repair missing bytes.

`recover(destination, expected_tip)` addresses one exact known run. It takes the
same root lease, validates the recorded root and journal identity, queries the
named Job Object and refuses active or ambiguous state. It never kills a stored
PID, follows a PID to another process, restarts work, loads a checkpoint or
registers an output. A valid nonterminal journal becomes interrupted after the
tree is observed absent/stopped. Unknown state stays unchanged. Retry requires
a fresh reviewed plan and unused output workspace.

The internal [retained-state envelope](TRAINING_RUNTIME_QUALIFICATION.md#retained-state-recovery-and-pinned-resume-blockers)
now builds on this exact reconciliation. It verifies one explicitly selected
five-file state against a separately retained digest and post-save marker,
without deserializing optimizer/RNG data or granting resume. The separate
[generated continuation qualification](TRAINING_RESUME_QUALIFICATION.md) now
covers its exact diagnostic profile; application resume remains held.
The new immutable continuation companion checks the current prerequisite
contract before process reconciliation and payload inspection. It binds the
original writer and layout receipt; the owner must retain both returned digests
independently. Existing schema-1 state is never retrofitted. Process recovery
alone never adopts a checkpoint or starts a replacement job.

The [contained continuation hooks](TRAINING_RESUME_QUALIFICATION.md#contained-saveload-hooks-and-retained-journal)
add a separate bounded checkpoint hash chain and a controller-owned stopped-run
anchor. Every stopped outcome may retain a valid prefix, including cancellation,
failure and interrupted-owner recovery. A torn later record does not invalidate
an earlier anchored checkpoint. Retry verifies an existing identical anchor
without replacing it; selecting a checkpoint still requires its independently
retained anchor hash and exact entry. The original process journal and Job
ownership rules are unchanged, and application resume remains unavailable.

## Historical restricted root experiment

The historical [Windows AppContainer foundation](TRAINING_APPCONTAINER.md)
adds a zero-capability root creation attribute without changing ordinary
Job ownership or process-plan fingerprints. Trusted synchronous verifier
helpers retain the controller token in the same Job. Generated native
tests qualify root/observed-descendant tokens, finite loopback delivery,
file permissions and receipt-bound profile cleanup. This is not complete
trainer runtime or offline readiness. The linked contract owns the profile
lifecycle, persistent OS changes and remaining staging/compatibility limits.
The accepted local-processing contract uses the ordinary Job; AppContainer/WFP
qualification is not a production admission gate.

## Evidence and remaining gates

Generated-only tests exercise real contained Windows child processes, Unicode
paths, successful unverified exits, failures, stdin EOF, deadlines, excess logs,
descendants, cancellation/shutdown, owner `os._exit`, contention, input changes,
suspended-start faults, receipt/log disk faults, torn records, workspace loss,
stale recovery, retained GPU capacity and concurrent reconciliation. They verify
that synthetic secrets and private input names are absent from managed evidence.
These tests are distinct from model training, installed-parser compatibility,
offline proof, output quality and 10,000-image application flow measurements.

Schema-3 generated checks additionally cover the normal environment, local TCP
and owned child-process compatibility, retained file scope, altered environment
profiles and malformed recovery versions. The full native SDXL generated-loading
gate now consumes these same process/input/recovery services; its exact evidence
and remaining gates are recorded in
[native local loading](TRAINING_RUNTIME_QUALIFICATION.md#native-local-generated-loading).

The contained-verifier regressions additionally replace a selected input read
with a non-returning synthetic operation at every verification phase. Deadline
and cancellation tests prove controller progress, whole-job stop and no trainer
resume. Tests cover owner `os._exit` while the helper is blocked, unexpected
descendants, output flooding, invalid replies, altered phase receipts and held
capacity until exact recovery. These controlled faults do not emulate every
kernel or physical-device failure.

The [isolated parser tool](TRAINING_RUNTIME_QUALIFICATION.md) now reuses this
owner for four synthetic configuration round trips against the pinned installed
parser, with exact source and selected package-metadata identities, and can now
bind complete selected environment/base-Python software inventories and a
parent-observed parser-ready module snapshot. This adds no application training
entry point. Standalone inspection/preparation and final reinspection now use
this same owner with project-interpreter helpers and exact aggregate receipts.
The next `TRN-04` work closes remaining runtime and local-component/tokenizer
gates, then integrates
supported launch confirmation, process states, output reservation/configuration,
verified output publication/registration and recovery into the canonical
workflow. Real model loading/training retains separate explicit authority.
Full alpha, visual, compatibility, packaging and independent clean-install gates
remain required for the next distribution. This internal milestone is Unreleased.
