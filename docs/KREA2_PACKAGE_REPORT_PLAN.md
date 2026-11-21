# MOD-02R3 Krea 2 package compatibility report

Frozen planning boundary, 2026-11-05. MOD-02R1 and MOD-02R2 establish source
semantics only; [the training comparison](KREA2_TRAINING_BOUNDARY.md) retains
the immutable upstream identities and unresolved resource/runtime gates.
MOD-02R3A may implement the source report below. This plan admits no trainer,
executable export, model acquisition, native trial or shipped capability.

Product fit: explain caption, item and setting losses before a training handoff,
using the verified package and resource registry while preserving exact knowledge,
split decisions and user authority over resources and recoverable execution.

## Reuse and ownership

Use `TrainingPackageService.verify` and `TrainingConfiguration`, with explicit
`ModelResourceRegistry` input. Existing `AdapterSetting` and `AdapterRequirement`
records already express requested/proposed settings and actionable requirements;
reuse their vocabulary/types where their contracts fit. Do not reuse the SDXL
recipe, emitted TOML or `TrainingAdapterPreview` as a Krea runtime identity.
`SdScriptsSdxlLoraPreviewService` deliberately guards SDXL 1.0; leave that guard
and its process/runtime contract unchanged. Its fresh verification and expected
manifest comparison provide the established pattern, not execution authority.

The smallest missing behavior is an in-memory Krea compatibility report. Neither
the SDXL-only preview nor the upstream folder reader explains this package's
sidecars and roles correctly. No new storage, package writer, updater or runner
is needed. TRN-01/TRN-04 remain the owners of package and execution adoption.

## MOD-02R3A source boundary

Single primary owner; no parallel agent work required. Proposed owned source:
`core/krea_training_compatibility.py` and its focused synthetic test module,
plus the existing public-source allowlist if needed and affected documentation.
Select a clean intended export before editing; never commit shared dirty source.
The consumer is a future explicit training handoff, not an automatic UI route.

Expose an inert service with an explicit `report(expected_package, registry)`
operation, progress and cancellation callbacks following the verifier pattern.
No constructor discovery or I/O. The operation reads only the explicitly supplied
package and exact registered resource evidence needed for the report. No global
model scan, network, source dataset reads, credentials or implicit installed paths.

Freshly verify the package; compare its fingerprint and complete manifest with
the expected result. Reject fabricated validity, invalid or stale evidence,
including changed sidecars, manifest inventory and cancellation. Preserve existing
verifier path, privacy and integrity guards. A report cannot grant new read scope.

Return immutable report records containing the exact package fingerprint and
manifest identity, upstream code/example revisions, item identities and caption
hashes, setting dispositions, resource requirements and ordered next actions.
Retain unknown manifest fields in the exact manifest evidence. Deterministic
ordering must make repeated reports on unchanged inputs comparable.
`execution_ready` is always false. No runnable command, staging files, trainer
configuration, output reservation or execution receipt is produced.

## Required explanations

| Input boundary | Required report behavior |
| --- | --- |
| Items/captions | Identify training items and exact caption text/hash. Explain that direct folder input opens TXT sidecars as images and does not consume per-image captions. Describe a future dataset-column staging requirement without writing it. |
| Roles/exposures | Preserve validation, holdout and excluded identities separately. Never silently merge them into training. Report effective exposure/weight differences; no invented equivalent sampler. |
| Geometry/tokens | Enumerate resolution, buckets, crop, upscale, transforms and token limits. Mark unproven mappings unresolved or unsupported; do not import SDXL defaults. Caption truncation or rewriting is never implicit. |
| Neutral settings | Account for every declared TrainingConfiguration field, including provenance, recommendations, adapter metadata and model guidance. Separate preserved evidence from proposed values, approximations, unsupported choices and unresolved mappings. Unknown future fields remain visible in manifest evidence. |
| Resources | RAW training target and optional Turbo validation are distinct exact identities. Missing revision/hash, companions, local registration or validation authority stay explicit requirements. Never infer interchangeability or use RAW fallback as qualified Turbo validation. |
| Output/recovery | Explain unused destination, exact stopped-run/checkpoint identity, strict missing-resume refusal and retention authority needed by a future runner. Do not inspect/reserve an output path or adopt upstream latest-to-fresh fallback. |
| External effects | Surface remote resource loading, tracking and Hub transfer as unresolved explicit opt-ins. Report-only work never invokes them. |

No recipe recommendation, training speed, hardware fit, output quality, tokenizer
behavior or produced LoRA compatibility is qualified by static source mapping.

## Frozen checks and exit

Change-to-check map: the new core report and direct verifier/registry consumers
need focused synthetic tests; unchanged SDXL preview checks are reused unless a
shared type changes. First inspect the existing test planner and owning tests.
Use disposable synthetic package/model fixtures, never a user's library or model.

One final validation phase must cover inert construction/no writes or network;
fresh invalid/stale package refusal; caption-sidecar mismatch; roles/exposures;
complete setting accounting; unresolved exact resource identities; cancellation;
determinism; unknown evidence preservation; and permanently false execution
readiness. Include a source-diff review proving the SDXL guard and all launch,
output and transfer paths unchanged. Audit affected documents and diff whitespace.
Rerun only failed or fix-invalidated checks. No UI/native/package campaign is
triggered by this unconnected core report; adding such a route expands the plan.

Source closure requires the report, meaningful focused checks, review and exact
allowlisted source identity. It does not close MOD-02 or establish packaged
delivery. Before a later user-facing adoption exits, bind the actual consuming
host and its versioned, signed updater-compatible assets and execute its named
qualification/recovery gates. Do not invent a standalone module or version for
this prerequisite. Research documents need no binaries. Existing C3A, Root,
Reader, private-source and native holds remain untouched.

Next narrow action: verify ownership of a clean public-source export, select
MOD-02R3A, and implement only this report. Any executable dataset translation or
runner must receive its own later frozen boundary after the report exposes gaps.
