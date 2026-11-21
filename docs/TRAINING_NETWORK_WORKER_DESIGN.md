# User-controlled training workers: first execution boundary

TRN-06A, planning deliverable, 2026-11-03. No remote training support is enabled.
The parent [TRN-06](ROADMAP.md) remains open. Related agent/model delegation
research remains outside this bounded training-job design.

## Decision and comparison

Start with one complete reviewed job on one explicitly selected Windows worker.
This is a design choice, not a measured speed or feasibility claim. Reuse the
existing Windows trainer containment and recovery boundary on that worker;
do not pretend a controller-side Windows Job contains a remote process.

| Mode | Useful result | First boundary / remaining evidence |
| --- | --- | --- |
| One whole job on one worker | Use another machine without splitting the model | Selected design; exact adapter/runtime, worker identity, transfer, ownership and returned result must be qualified |
| Independent jobs on several workers | Separate experiments can use separate machines | Later extension; each job needs its own resource reservation, input/output identity and recovery; no automatic redistribution |
| One distributed model across workers | Potentially divide one training workload | Separate version-specific research; no support inferred from local training or SSH |

Manual package export/verified transfer is the smallest initial transport proof.
Do not build a scheduler, worker pool, persistent agent, new tensor engine or
generic remote shell API for the first pilot. Stock SSH/SFTP can carry explicit
files and invoke a selected command, but cannot alone prove original trainer
ownership, cancellation, idempotent launch or verified output registration.

## Reuse and exact gaps

| Existing owner | Reuse | Gap that remains on another machine |
| --- | --- | --- |
| `core/training_package.py::TrainingPackageService` | Reviewed immutable dataset/caption/config inputs and verification | Target path binding and independent arrival verification; local paths cannot be trusted remotely |
| `core/training_configuration.py::TrainingConfiguration` | User choices, limits and loss-aware adapter configuration | Exact worker's adapter/device/precision/offline-resource applicability |
| `core/training_process.py::TrainingProcessService` | Prepared process identity, original owned tree, journal and recovery | These run on the selected worker; local controller cancellation cannot substitute |
| `core/training_execution.py::TrainingExecutionService` | Existing result verification and finish/recovery ownership | Returned remote evidence needs local stale/read-back and lineage review before existing registration |
| Setup, model/resource workspace and shared jobs | Existing explicit choices, inventory authority and progress | Worker-specific enrollment and capacity; no global discovery or second registry |

The broad MOD-01/DATA-01 parents remain incomplete; their bounded existing
resource/package contracts inform this design, not remote readiness. TRN-04,
PERF-03 and OFF-01 completion does not qualify another OS, adapter or GPU.
Anima, Krea 2, SDXL and CPU/GPU variants each need their own exact admission.
The first worker profile is Windows to minimize process-owner differences;
Linux is a later profile, not unsupported in principle or silently qualified.

## Enrollment and preview

Before contact, select one user-controlled endpoint/port and account, verified
host-key fingerprint, intended worker root, exact adapter/runtime and resource
budget. The user handles credentials; private keys do not enter CollectiGen
job bundles, logs or source. Use an existing configured SSH client and trusted
known-host entry, with no agent forwarding or interactive credential prompt in
managed work. Changed/unknown host identity stops before transfer or execution.
No install, service configuration, firewall rule or credential change is implied.

After separate bounded host-contact authority, inspect only selected runtime and
resource paths. Bind OS/architecture, Python/trainer versions and source hashes,
device/driver/backend/precision, RAM/VRAM, disk quota/free space and existing work.
Recheck capacity before launch. Unsupported/unknown combinations remain export-only;
a CPU or GPU being present is not proof the selected trainer can use it.

Preview exact dataset/caption/model/config bytes and hashes, licenses, destination,
estimated transfer/storage, allowed cache retention, output names, budgets and
recovery consequences. Ordinary connectivity or user control of a machine does
not authorize data transfer. Local Only is refused unless a separate explicit
processing-zone and exact transfer decision permits that workload under
[PRIVACY.md](../PRIVACY.md); a backup destination is not a processing worker.
The first pilot uses generated data only. No private/default resource inspection.

## Job and transfer contract

The reviewed handoff binds a unique job ID, worker identity, adapter/runtime
inventory hashes, input/config hashes, resource limits, destination and output
policy to one confirmation fingerprint. Local and worker paths are separate
bindings. Reject absolute/traversal/link/redirection entries in portable bundles;
retain unknown compatible metadata, exact captions and original raw evidence.

Transfer into a newly reserved job directory. Verify sizes and full hashes on
arrival before making inputs ready; no training from partial uploads. Recheck
inputs/runtime immediately before launch using the worker's original process
owner. A verified content cache may avoid a transfer only after rehash and access/
license/zone checks. Never overwrite or evict another job's inputs automatically.

Proposed states: reviewed → transferring → verifying → ready → running →
stopping/finished → returning → locally verified → eligible for deliberate
registration. Failed/interrupted and outcome-unknown are distinct retained states.
They are not successful finish. This is a semantic contract, not a new journal
schema or implementation; map it to existing process records before adding fields.

Reserve capacity per original job, not per SSH connection. Bind progress and logs
to job ID and sequence, preserve raw diagnostics within the approved zone, and
show last observed phase/time without inventing percentage/ETA. A replayed submit
must look up that same job; an ambiguous acknowledgement cannot create a second
run. No automatic retry, migration or fallback to a different model/worker.

## Cancellation, disconnection and return

Cancel requests the exact worker-owned job tree and retains acknowledgement plus
physical-drain evidence. Closing SSH, a timeout, missing heartbeat, a local ticket
ending or a visible Cancelled label is insufficient. Disconnect means unknown;
hold reuse of the job's reservation until the original worker reconciles its
journal and process identity. Controller restart reconnects to that job, not a
fresh launch. If the worker is unavailable, preserve the uncertainty and stop
dependent retries. Do not kill unrelated remote processes or release capacity
from a guessed PID; reboot/worker replacement needs identity reconciliation.

Return into a new local staging directory; verify complete result hashes, expected
artifact type/safe metadata, input/config/runtime identity, lineage and terminal
owned-process evidence. Preserve incomplete checkpoints/logs as recovery evidence,
not registered results. Only the canonical result owner may offer deliberate
registration after local verification and stale guards; transport completion or
a remote zero exit status is not sufficient. Never overwrite local originals.
Retain both ends' recovery evidence until verified return; deletion/cleanup is a
separate explicit policy and not a condition for calling an uncertain run stopped.

## Finite implementation and qualification plan

No code or trial runs in this planning child. Implement under a separately scoped
child only after mapping each gap above to existing owners and an admitted pilot.
Do not add remote UI or a general orchestration service before the stock path.

| Generated fault/compatibility case | Required observable outcome |
| --- | --- |
| Wrong host key/account, missing runtime or unsupported device | No transfer/launch; exact reason and export-only route |
| Truncated upload, wrong hash, traversal/link, insufficient disk | No input-ready marker or process; originals preserved |
| Cache content changed or runtime changed after review | Hold before launch; require a new exact review |
| Duplicate submit or lost submit acknowledgement | At most one original job; retained unknown outcome until reconciled |
| Cancellation before upload, during run, during return | Each phase preserves evidence; running capacity releases only after physical drain |
| Controller disconnect/restart, worker crash/reboot | Same job identity recovered or explicit unknown hold; no replay |
| Tampered/missing output, partial checkpoint, stale destination | No usable-result registration or overwrite |
| Successful generated no-op process and return | Exact saved/read-back receipt and lineage; no claim of training/model quality |
| First exact trainer/resource run | Separate real artifact, logs, cancel/recovery and measured resource evidence |

First source checks may simulate transport faults against generated directories
and an owned no-op process. They cannot establish network host control, real
trainer cancellation or model quality. Run one final scoped validation phase per
implementation milestone; fix only its criterion failures, retain failures and
avoid repeating passed local training campaigns. Actual pilot admission must
name time/storage/compute limits, expected outputs and rollback/recovery roots.

## Primary-source research and limits

Reviewed 2026-11-03, documentation only:

- [Microsoft OpenSSH key management](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement)
  describes key authentication and the Windows SSH tooling. It does not establish
  that this user's worker has a configured SSH service or authorize key access.
- [OpenSSH ssh manual](https://man.openbsd.org/ssh.1) documents remote command
  execution and agent-forwarding implications. The reviewed manual is OpenBSD's;
  exact Windows client/server version and command quoting require pilot checks.
- [PyTorch 2.14 torchrun](https://docs.pytorch.org/docs/2.14/elastic/run.html)
  documents distributed launch/rendezvous, restart behavior and equal local worker
  counts. That runtime is not asserted installed. Its capabilities do not qualify
  any CollectiGen trainer's distributed save/resume behavior. A cluster pilot must
  separately bind trainer, backend, network and checkpoint semantics.

Decision: pursue one complete job first, independent jobs later, and one-model
distributed training only with discriminating adapter/version evidence. No
performance, hardware fit, licensing or live compatibility claim follows here.
The concrete next action is an exact one-worker pilot admission: endpoint/account
and host identity, generated-only paths, selected installed adapter/runtime and
bounded run/transfer/recovery authority. No host was contacted in this design.

Product fit: extend existing collection-to-training packages and verified results
to user-chosen compute while preserving data locality, original process custody,
selection, resource identity and recoverability. C3A remains blocked, fixtures
untouched; no Root/Reader, private data, deployment, publication or new runtime.
