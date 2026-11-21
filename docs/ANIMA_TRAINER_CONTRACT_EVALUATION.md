# Anima package-to-trainer golden contract

FLOW-02 assessment and FLOW-02A test-only implementation, 2026-11-03.
This is source-component qualification, not a training or model-quality claim.

## Selected target and dependency decision

Select Anima Base v1.0 DiT-only LoRA through the existing sd-scripts adapter,
revision `6721028c79ee85a78b3a06dfd8954dae310a1cce`. Keep Anima Aesthetic/Turbo,
full tuning, Krea 2 RAW training and Krea 2 Turbo inference distinct.
The dated [gap plan](ANIMA_KREA2_TRAINING_GAP_PLAN.md) supplies retained discovery,
not current upstream verification or authority to upgrade/download/run anything.

FLOW-02 consumes the worker-facing package manifest, training-role image/caption
artifacts and settings. That boundary exists in `core/training_package.py`,
`core/training_anima.py::AnimaTrainingService._preview` and the unchanged
`core/training_anima_worker.py`. Completing normal Dataset UI/native continuity
under FLOW-01 is not a technical prerequisite for checking this pure boundary.
No other owner's dirty package/configuration changes are adopted or qualified.

Source assessment finds existing synthetic tests already cover exact resource
roles, trial versus normal admission, per-epoch accumulation, partial worker
flags, finite changed output and retained-run recovery. Reuse that evidence;
do not repeat those cohorts or reconstruct a new trainer. The missing narrow
contract was full emitted argv paired with exact staged dataset semantics.

## Frozen implementation and final checks

FLOW-02A owns only `tests/test_training_anima_contract_golden.py` plus this report,
its evidence receipt and exact roadmap/navigation additions. No production edits.
Five new cases: two bounded resolution/rank/accumulation/repeat profiles, plus
same-length image, caption and manifest corruption refusals. Use the original
stdlib-only worker loaded directly from its exact source file. Do not call
`execute`, import a model runtime or use a fake trainer callback.

Each positive case checks two valid generated PNGs and distinct UTF-8 captions,
training-only staging with absent holdout artifacts, parsed TOML, complete ordered
argv, distinct base/Qwen/VAE path roles, BF16/DiT-only/text-cache flags and exact
source read-back. Negative cases hold before dataset TOML/output/trainer entry.
Partial staging may remain after refusal; it is not an atomic rollback claim.
The hand-authored fixture is the worker-consumed manifest subset; this does not
qualify canonical package creation, caller admission or normal launch.

One final validation phase runs those five cases in a new isolated source graph,
then scoped documentation, affected navigation and owned diff checks. Source
and result identities are retained in [the receipt](patches/FLOW-02A-evidence.json).
Existing native/Anima/cache/UI tests are not rerun. No version or user-facing
release note changes are appropriate for a test-only contract addition.

## Remaining execution and recovery boundaries

The worker emits an existing argument set; no pinned upstream trainer is executed
here. Frozen LLM adapter behavior, trainer acceptance of every flag, actual cache
semantics, performance, hardware fit, quality, usable weight loading and installed
runtime validity remain with TRN-10/TRN-11 and their exact admission evidence.
No new on-disk text-cache scheme or dropout support is invented. A new dropout
or recipe option requires cache invalidation and adapter qualification first.
Krea remains research-only here: exact trainer/weights/encoder/VAE/tokenizer,
licensing and hardware evidence from the gap plan must be resolved before launch.

FLOW-02 planning closes by selecting one exact existing target and producing its
bounded implementation/evaluation child. FLOW-02A closes only its five source
criteria. Broader TRN/MOD/FLOW-01 parents retain their actual acceptance status.
Next training work uses an exact reviewed runtime/package boundary under TRN-10
or a separately admitted TRN-11 comparison; do not rerun these golden cases as a
substitute for model execution or silently widen recipes.

Product fit: make model-specific training translation reproducible from exact
image/caption evidence while preserving resource, execution and recovery authority.
No private/default/Local Only data, installed model inspection, process or GPU
launch, Root/Reader, C3A, retained fixture, deployment or publication is included.

## Final result

All five new cases passed on their first execution (0.50 seconds). The exact
worker/test graph, JUnit, log and generated artifacts are retained under
`.tmp/flow02-anima-golden/final-validation/`. No passing cases were rerun.

A separate canonical-producer check now verifies a generated Anima
package through the stock package reader, stages the exact training
image and caption bytes, and checks the dataset TOML and the worker's
resource and settings arguments. The package stays byte-identical and
the output directory stays empty. The test supplies the worker contract
from the verified package and synthetic resource paths. Caller admission,
installed trainer execution, model loading and signed delivery remain open.

The same synthetic fixture now passes through the actual Anima trial preview
and preparation service. The worker consumes the emitted contract, which binds
the canonical package fingerprint and manifest digest to the selected settings.
A same-size caption edit is rejected both by a fresh preview and when replaying
the previous preview. This check substitutes synthetic resource identities and
runtime readiness and stops before launch. All 13 Anima component tests passed.
