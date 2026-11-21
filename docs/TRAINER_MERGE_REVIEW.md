# Trainer Merge independent contract review

TRN-12A / BUG-331, 2026-11-03. Private source-component scope only.

## Assessment and frozen correction

The [file contract](TRAINER_MERGE_CAPABILITY_CONTRACT.md) requires an independent
review before UI consumption. A read-only gpt-6-sol/medium reviewer examined
family/format interpretation, file/stale authority, memory/disk bounds, provenance,
interruption and disabled production admission. Coordinator source review confirms
the finding: all input metadata was copied to prepared/completion and embedded
portable provenance, so absolute paths in arbitrary metadata escaped the stated
path-free boundary. No actual model or private metadata was inspected.

Contain within the existing inspector/preflight: reuse the canonical training
configuration machine-local path predicate for both metadata keys and values.
Refuse path-bearing inputs before any output reservation, with a generic issue
that does not echo the offending key/value. Do not redact or discard unknown
metadata, invent a local receipt store, modify originals or silently retry.
Unknown portable metadata and HTTPS source URLs continue through exact provenance.
The reused predicate matches committed HEAD; unrelated configuration edits are
preserved and excluded. It detects supported drive/UNC/POSIX path spellings,
including embedded JSON strings; it is not universal secret/content scanning.

Owned code: only `core/training_merge_files.py` import and inspector guard plus
`tests/test_training_merge_portability.py`. Existing original Merge tests and
production capability holds remain unchanged. This source fix does not establish
native Anima/Krea compatibility, licensing, precision/scale/quality or UI support.

## Review disposition and final validation

The reviewer found the other documented component boundaries aligned at source
level: exact input reinspection, deliberate preflight fingerprint, exclusive new
bundle creation/read-back, bounded F32/linear math, untrusted family declarations,
retained partial evidence and read-only incomplete recovery. This is not hostile
concurrency, power-loss, native-loader, installed-resource or packaged proof.

One final phase runs five path-refusal cases and one lossless URL/unknown-metadata
case plus the directly affected existing Merge component module. The latter is
invalidated by the new inspector guard; its rerun is affected regression coverage,
not a repeated unchanged qualification campaign. The graph uses exact committed
dependencies and candidate Merge leaf; namespace-only package initialization
avoids unrelated application startup. No production/default data tree is copied.
Retain source/results and review findings in [the receipt](patches/TRN-12A-evidence.json).
Then run scoped documentation, bug-status, affected navigation and diff checks.

TRN-12A closes only this independent review and portability correction. The
TRN-12 parent stays incomplete for checkpoint mapping, production precision/scale,
goal-led UI and native/package/quality acceptance. Next UI work may consume the
corrected component contract but must preserve all production-disabled cells.
No installed deployment is admitted: this disconnected private source patch has
no qualified deployment target/rollback artifact. No public export, push or CI.

Product fit: retain complete model provenance and originals without copying
machine-local paths into a portable component result. No actual private/default/
Local Only data, model runtime, Root/Reader, probe, C3A or retained fixture activity.

## Source closure correction within final validation

The adopted baseline called an uncommitted shared-reader max_bytes extension.
The clean graph exposed that dependency in 13 cases. Merge now reuses committed
Training `_read(limit=...)` for its bounded stable input and receipt reads; the
other owner's shared-reader changes remain untouched and excluded. One new
size-bound refusal case covers that substitution. Retain the 56 initial passes;
only 13 failed cases plus this new case run after correction. The initial runner
also blocked stdlib OS identity during JUnit finalization; prewarming that read
before the process guard corrected reporting. Original logs remain retained.

## Final functional result

69 initial cases produced 56 passing markers and 13 failures; source collection
order and the original log retain the per-node mapping. After the bounded-reader
correction, only those 13 failures plus one new size-limit case ran: 14 passed
in 0.76 seconds. Thus 70 distinct cases are covered, with 56 passes reused.
No passing case was rerun. Original failed logs and generated evidence remain.
The five original Merge files were adopted only after explicit bounded source
handoff; other dirty shared-reader/configuration/process work is unchanged.
