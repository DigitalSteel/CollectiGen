# FLOW-04B1R2B2QP foreground correction

2026-10-28; source base `df584594`. Source candidate, not a runnable release or full
Q acceptance. Product fit: open exact fact-review choices without foreground
lifecycle serialization, preserving complete native evidence and recovery.

## Reuse and change

The existing frozen LifecycleEnvelope, LifecycleEntry and typed references contain
immutable tuples/strings. NativeObservationRequest retains those original typed
Tag/Category envelopes. Mutable image, relevant catalog, graph, policy and identity
values still detach during preparation. Current request equality still detects
replacement of lifecycle/current bindings. Full serialization, original JSON
validation and snapshot construction move to the admitted worker. Cancellation is
checked around conversion/result return. No validator/bound was weakened.

NativeRefinementSnapshot keeps its complete canonical payload, fingerprint and
full-payload equality. Construction prepares an immutable per-instance FrozenPayload
of inputs, occurrences and source identity for its review methods. Decoded views
remain fresh objects; no mutable shared cache or evidence pruning was introduced.
The original synchronous capture also constructs the projection. Full worker cost
remains; this isolates foreground work, not total wall time for every catalog.

## Checks and limitations

QS previously measured 428.17 ms preparation and 201.58 ms choice projection at
20,004 Tags. Fresh generated enrolled profiles now exercise the actual editor
start/delivery path, current-request compare, widget restoration, choice planning
and original dialog construction:

| Theme | Request preparation maximum | Actual foreground delivery maximum | Snapshot bytes |
| --- | --- | --- | --- |
| Dark | 8.55 ms | 15.79 ms | 3,858,645 |
| Light | 10.12 ms | 16.55 ms | 3,858,645 |

Two deliveries/four preparations per theme pass the existing 250 ms maximum.
Host load is uncontrolled; these samples are not p95/end-to-end timings. Scale
checks intercept modal exec to exclude human decision time. They are component
coverage, not a visible journey. Large-payload foreground decoding is forbidden
and every delivered snapshot equals a complete original native capture, including
unknown fields, lifecycle, participants and editor dependencies. Sidecar/image
bytes and pending state remain unchanged; normal editor Close passes. The sparse
graph, one Category and two occurrences do not qualify dense/full refresh or IO.

- Core: 29 cases, 1.93s; original parity, immutable/detached views, lifecycle
  replacement, unknown fields, changed participants/default pair, cancellation
  and original admission thread ownership pass.
- Editor: 16 cases/theme, dark 17.82s; light combined with one scale case 23.19s.
  Explicit retry, stale results, decision ordering, Cancel/Close drain, scoped
  Stage/Undo and original Save/reopen regressions pass.
- Scale: one case/theme; dark 6.23s. Final runs add full 20k original capture parity.
  Initial instrumentation passed. A new test first assigned a read-only codec
  property; corrected to its internal replacement seam. Failure log retained.
- Direct planner/dialog consumers: 71 cases pass, 1.86s; complete snapshot
  constructors and existing modifier/scope semantics remain compatible.
- Planner selects core-smoke/relation-native with a conservative full-checkpoint
  flag. Direct-consumer review justifies these focused checks: no startup,
  generation, shared scheduler or broad core API changed. This ledger is partial
  evidence, not full-suite/cache or release qualification.

Selected dark/light review captures were inspected. The existing dialog explains
retaining the original, exact occurrence and pending Save; Add Specific is primary
and Keep/Skip/Cancel remain visible. No layout/copy changed. Closest mature workflow
remains retired-identity image review. Existing F1 hierarchy/occurrence/refusal and
light selected-chip findings remain under Q; this does not close its journey receipt.

Navigation validation reports 683 existing diagnostics in the shared maps; a
read-only comparison removing only our added row produces the same 683. No new
path/symbol diagnostics were introduced. Global map validation remains incomplete
for unrelated untracked references; the owned row and documentation audit pass.

## Recovery and next action

The native snapshot foundation is preexisting untracked shared work. Only this
small delta is committed as a guarded patch; receipt pins original and tested
candidate byte hashes. Scratch forward apply reproduces candidate bytes; inverse
restores original content. Git autocrlf differs from original LF, so exact recovery
uses the retained original byte backup after candidate-hash/content guards. Initial
line-ending assertions and failed inverse attempt were retained. Never apply or
restore against changed source. No native fixture or installed target is involved.

Public export/deployment remains blocked by unqualified mixed native dependency
closure. No private checkout/incomplete foundation was pushed. This is not an
approved runnable checkpoint: version/public What's New stay unchanged; Unreleased
records the source candidate. Full refresh/preferences, F1, ordered keyboard/theme/
scaling and owner shutdown/Close remain Q; Save stays S. Observation does not imply
atomic staging freshness or first-write safety. Next: measure existing full related
refresh/preference-write costs and freeze only demonstrated corrections.

C3A, retained fixtures, failed startup, Root/Reader/probes, Local Only and shared
caches were untouched. Codex check: up_to_date 26.1023.50603/build22391. No competing
active owner was found. Selection bypassed blocked native/package dependents to
resume the ready, measured QP gap.
