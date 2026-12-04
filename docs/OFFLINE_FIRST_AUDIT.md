# Offline-first release audit

This document records the bounded release evidence for roadmap item `OFF-01`.
It does not create a separate backlog or extend the shipped network surface.
The authoritative acceptance criteria and dependency order remain in the
private maintainer roadmap.

## Product boundary

CollectiGen starts and performs ordinary local work without a connection.
Browsing, Image and System Knowledge, Metadata, editing, search, review,
automation, recovery, exports, the Learning Library, and already-installed AI
do not call a network service. A missing or damaged optional component or model
disables only its capability and points back to **Setup > AI Configuration >
Components & Downloads**.

Network access is limited to these explicit entry points:

| User action | Remote source | Local result and failure boundary |
| --- | --- | --- |
| Check for or prepare an application update | Configured GitHub Releases endpoint | Signed metadata and a verified portable package. A cancelled or interrupted download retains only resumable partial state and never changes the installed app. |
| Confirm application/runtime or optional-AI component setup | PyPI/files.pythonhosted.org, the reviewed PyTorch index, or the pinned SourceForge ExifTool artifact | Hash-locked packages or ExifTool staged before activation. Confirmed Setup acquisition is serialized; waiting work can be cancelled and failed work can be retried. |
| Confirm one reviewed AI model setup | The exact pinned Hugging Face revision shown in Setup | A staged model with exact revision, source, terms, required files, and completion record. Failure preserves the previous model. |
| Open public feedback | The user's browser and GitHub | The app copies only the locally reviewed text. It does not submit or upload the report. |

There is no telemetry, account, hosted image analysis, background update check,
startup fetch, implicit cloud-file hydration, or remote inference fallback.

## Offline transfer contract

Model weights and optional Python components are deliberately separate packs.
A complete offline AI setup on another supported machine may require both:

- an **Offline Model Pack** for each wanted model, including its exact reviewed
  revision, source, license, complete file inventory, sizes, and SHA-256 hashes;
- one **Offline AI Component Pack** containing the complete active reviewed
  Python profile union, its profile fingerprints, exact distribution records,
  retained license files, Python version, CPython/Windows platform tag, complete
  file inventory, sizes, and SHA-256 hashes.

Both exports are created and independently reread without network access.
Imports reject traversal, links, encryption, duplicate or unlisted files,
case-colliding Windows paths, unsupported identities, runtime incompatibility,
size mismatches, and hash damage. Replacement is staged and verified before an
atomic swap; failure leaves the active model or component environment intact.
Models and optional components remain excluded from the portable application
package because they are optional, large, hardware-specific, and separately
licensed.

## Supported local-AI matrix

The verified pack matrix covers all seven `AI-01` model identities:

- WD EVA02 Large v3, WD ViT Large v3, WD SwinV2 v3, WD ConvNeXt v3, and WD ViT v3;
- JoyCaption in the reviewed full-BF16 and NF4 paths;
- Florence-2 Base FT through native Transformers code.

Runtime loaders use only the selected local directory. JoyCaption passes
`local_files_only` through its pipeline model arguments and disables remote
code; Florence-2 applies both protections to its processor and model; WD loads
its local ONNX and CSV files directly. The existing public stewardship evidence
also records real offline profile reconstruction, WD CPU/CUDA agreement, a
pinned JoyCaption NF4 load/inference, and a pinned Florence-2 BF16
load/inference on the reviewed Windows/NVIDIA host.

## Verification matrix

| Required scenario | Evidence |
| --- | --- |
| Clean blocked-network start | `tests/test_offline_first.py` blocks socket and urllib entry points while constructing the complete seven-page Qt workspace. The final manual pass starts the portable candidate with Windows networking disabled. |
| Existing large cached library | `tests/test_evidence_query.py` verifies restart-safe offline querying of 10,000 cached records without a library reread or JSON fallback. Library-storage tests retain available local/cloud files and conservatively hold online-only files. |
| Installed local AI | Model-pack tests round-trip every supported identity while urllib, subprocess, and all WD/JoyCaption/Florence download methods are forbidden; JoyCaption BF16/NF4 and Florence tests verify local-only loader arguments and evidence behavior. Real pinned offline inference evidence is retained in `PUBLIC_STEWARDSHIP_AUDIT.md`. |
| Unavailable DNS/network | Application-update tests prove a no-write result; the complete startup test forbids network entry points; local feedback export remains offline. |
| Lost connection or cancellation during fetch | Model acquisition failure removes staging and preserves the active model; update interruption resumes from the partial byte; user cancellation retains only a resumable partial update. |
| Damaged or missing optional packs | Parametrized model-pack tests reject changed hashes and insufficient space for all seven supported identities while preserving the previous installation. Parametrized component-pack tests reject changed hashes and unlisted content for the WD CPU, WD CUDA, and JoyCaption profiles while preserving the active environment. Ordinary workspace startup does not depend on either pack. |
| Offline pack installation | Every supported model identity and synthetic exact WD CPU, WD CUDA, and JoyCaption optional-component profiles export, inspect, and import with network calls forbidden. |
| Cached source/provenance | Installed model evidence retains exact model/revision; pack manifests retain source, license, profile/runtime compatibility, completion, and file hashes. The persistent image-evidence index retains its local provenance and explicit freshness boundary across restart. |

No community-source adapter is shipped in this checkpoint, so there is no
remote community cache to label stale. `SRC-01` must inherit the architecture
contract for source, retrieval time, source version, and visibly
current/stale/unavailable cached observations when that optional adapter is
implemented; this audit does not claim that planned surface already exists.

All automated verification uses synthetic fixtures. No user library, Local Only
content, real prompt, or private model output is required or inspected.
The separate [installed local-AI evaluation](AI_BASELINE_EVALUATION.md)
defines the temporary user-reviewed quality, hallucination, content-safety,
speed, and memory gate that completes `AI-01`; it does not weaken this offline
pack contract.
