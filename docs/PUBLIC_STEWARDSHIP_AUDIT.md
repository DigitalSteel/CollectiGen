# Public stewardship audit

This audit implements the bounded evidence and decision record for roadmap item `REL-03`. It is not legal advice and does not itself apply a license, authorize a rename, accept contributions, create a funding account, change a repository or remote, or authorize publication.

## Current conclusion

The approved AGPL-3.0-or-later license for original application code has no identified incompatibility with the audited core runtime when every third-party component remains under its own terms. Python, pip, Pillow, and the audited optional open-source Python roots use permissive licenses. The Qt Core/GUI/Widgets path CollectiGen actually imports can use the LGPL-3.0-only option in this dynamically linked, replaceable-library arrangement, but the PySide6 Essentials wheel also conveys GPL-only Qt modules and Qt third-party code. ExifTool and its packaged Perl runtime retain their upstream license bundle.

On 2026-07-20 the user explicitly approved AGPL-3.0-or-later for original application code, CC-BY-SA-4.0 for original documentation and the copyrightable selection/arrangement/additions in compiled knowledge, continued optional JoyCaption acquisition under its separate Llama 3.1 terms with conservative attribution, and a best-effort public support/security policy with no response-time or service-level promise. `ALPHA-01` extends the maintained-version boundary to the latest public prerelease during alpha; after a stable release exists, only the latest stable release is maintained unless its release notes explicitly say otherwise. Canonical license texts, scope documentation, same-license inbound contribution terms, and final public support/reporting routes are now applied. The implementation-owned Qt attribution, optional-AI reproducibility, and Microsoft runtime package-redesign gates are complete. On 2026-07-20 the user also accepted the documented limits of the CollectiGen name screening and JoyCaption/Llama terms review without requiring outside counsel as a release gate. This is an owner risk decision, not a legal opinion.

## Approved project decisions

- Original application code: `AGPL-3.0-or-later`, with the canonical terms in `LICENSE`.
- Original prose/diagrams and original compiled-knowledge selection, organization, and additions: `CC-BY-SA-4.0`, with third-party material excluded and separately attributed.
- Contributions use the same applicable license as the material changed and grant no private relicensing right.
- Public support uses GitHub Issues and private vulnerability reports use GitHub's private reporting channel. During alpha, only the latest public prerelease is maintained; after a stable release exists, only the latest stable release is maintained unless its notes say otherwise. No response-time or service-level promise is made.
- **CollectiGen** and **“Collect. Identify. Organize. Generate.”** are approved for public use based on the recorded screening. The project does not claim ownership of `collectigen.com`, and optional professional clearance remains available as risk reduction rather than a release requirement.
- Optional JoyCaption support remains available without bundling model weights. Its source repository is Apache-2.0; the supported model uses the separate Llama 3.1 Community License and Acceptable Use Policy, is not called OSI open source, and receives **Built with Llama** attribution.
- Optional Florence-2 Base FT support is also unbundled and user-confirmed. The exact reviewed community conversion is identified as MIT-licensed and runs through native Transformers code without model-supplied Python execution.
- No funding link or paid edition is approved. Before either exists, approve the community/paid boundary recorded in `FUNDING.md`; this does not block a public release that has no funding link or paid offering.

## Owner-accepted legal-risk decisions

- The recorded exact-name and trademark-index screening found no indexed conflicting CollectiGen product, but it is not a comprehensive legal clearance opinion. The owner accepts that residual risk and does not require a trademark filing, outside legal review, or ownership of a particular domain or handle before publication.
- JoyCaption remains an optional, unbundled user-confirmed acquisition. Its Apache-2.0 source treatment and separate Llama 3.1 model terms are disclosed; the app retains the license and notice, links the Acceptable Use Policy, displays **Built with Llama**, and does not call the model weights OSI open source. The owner accepts this documented treatment without an additional outside legal confirmation gate.

## Completed implementation-owned gates

- The core runtime now installs Pillow 12.3.0, PySide6 Essentials 6.11.2, and shiboken6 6.11.2 from an exact `--require-hashes` lock. The complete lock SHA-256 is bound by the component contract, and the official Essentials wheel SHA-256 is also recorded in the contract and attribution appendix.
- The official wheel omits Qt's build-time SBOM. The defensible downstream evidence path therefore combines a generated inventory of every exact wheel-RECORD-owned binary with a conservative appendix containing all 203 Qt 6.11.2 upstream attribution records and all 89 unique source `LICENSES` texts. It explicitly may over-attribute and does not claim unknown wheel build flags.
- `tools/optional-ai-profiles.json` records complete exact Windows x64/Python 3.13.15 wheel closures and SHA-256 hashes for WD CPU, WD NVIDIA CUDA, and the shared JoyCaption/Florence-2 NVIDIA CUDA caption runtime. Installs require all hashes and binary wheels; the official PyTorch CUDA index is used only for the exact caption-runtime Torch wheel. Required NVIDIA hardware is part of caption capability readiness, and unsupported machines stop before setup confirmation or acquisition. On 2026-08-31 a fresh isolated reconstruction under the release portable runtime installed all 39 exact distributions, passed inventory read-back, imports, and `pip check`, exposed ONNX TensorRT/CUDA/CPU providers, and exposed PyTorch CUDA 12.8. The wheel and pinned-model identities did not change, so the earlier representative model-inference evidence was re-reviewed rather than reading private model files for this patch-runtime refresh.
- All three closures installed with networking disabled and passed imports and `pip check`. The pinned WD revision produced matching synthetic-image results through CPU and CUDA providers. The pinned four-shard JoyCaption revision loaded in NF4 through PyTorch CUDA 12.8, and the pinned Florence-2 revision loaded offline in BF16 and produced a parsed local caption through the same reviewed runtime on an RTX 5060 Ti with driver 610.62.
- Public portable packages remove every reviewed Visual C++ runtime DLL copy from the core Python/PySide6 payload and declare Microsoft Visual C++ v14 Redistributable (x64) 14.44.35211.0 or newer as a system prerequisite. The launcher checks the complete reviewed DLL set before Python starts. CollectiGen neither downloads nor silently installs the prerequisite; offline recovery accepts only an explicit user-supplied installer after its Authenticode signature, Microsoft signer, original x64 installer identity, and minimum version pass verification.

The machine-readable versions, sources, licenses, exact model revisions, and state of each project decision live in `tools/public-components.json`. `tools/Audit-PublicComponents.py --release` fails if any required implementation or owner decision becomes unresolved.

## Current verification

On 2026-07-20 the original focused public-runtime, public-source, version/About, and Setup disclosure suite passed 48 tests. The REL-03 implementation follow-up passed its 35 focused dependency, component, removal, and public-source tests plus the complete 300-test private suite; exact offline installs and real model checks passed for all three supported optional profiles. A fresh sanitized working-tree export contained 207 allowlisted source files and 209 inventoried non-self files; its privacy scan, component audit, and focused tests passed. A fresh core-only runtime built from the new hash lock, and the package rebuilt from that sanitized export passed the bundled-interpreter clean-machine gate. The generated schema-2 inventory recorded four bundled Python distributions, 249 exact PySide6 Essentials/shiboken6-owned Qt binaries, 22 Microsoft runtime binaries, and the expected Qt wheel/source attribution hashes. That package predates the no-copy Microsoft prerequisite redesign and is retained only as input evidence. The no-copy working-tree follow-up passes 25 focused tests, the complete 301-test private suite, PowerShell/JSON structural checks, and the system-prerequisite check on the development host. A fresh one-way export from 210 allowlisted source files produced 212 inventoried non-self files and passed its privacy scan, structural component audit, and 25 focused tests. A newly downloaded isolated core runtime and no-archive clean package then passed bundled-interpreter startup, package inventory, and clean-machine verification. Its 289.2 MiB schema-2 payload inventories 3,822 files, four Python distributions, 249 exact PySide6 Essentials/shiboken6-owned Qt binaries, zero Microsoft runtime DLL copies, the 22 removed upstream copies, the reviewed system prerequisite, and only `README.md` under `Prerequisites`. The release audit passes with no pending component decisions after the owner accepted the two documented legal-risk decisions above. No user library or screenshot was inspected or copied.

## Public identity evidence

The user approved **CollectiGen** with **“Collect. Identify. Organize. Generate.”**
for public use on 2026-07-20. The same-day exact-name screen recorded:

- no exact CollectiGen product, company, or application in general web searches;
- no indexed exact-name GitHub repository;
- no indexed exact-name PyPI or npm package;
- no indexed `collectigen.com` or exact `@collectigen` result;
- no exact result in automated trademark-index searches.

Direct registry requests from the development shell failed at the local TLS boundary,
so the negative indexed results are recorded only as preliminary evidence. They do not
prove that a domain, handle, package name, company name, or trademark is legally or
operationally available. A corrected official RDAP check also found that
`collectigen.com` is already registered and not project-owned, so the project will not
claim or depend on it. Broader jurisdictional searching or professional review remains
available as optional risk reduction. No account, reservation, purchase, filing,
repository rename, or remote change occurred here.

## Packaging and optional-install evidence

Portable packages generate `THIRD_PARTY_COMPONENTS.json` by inspecting the exact bundled interpreter. The audit compares every `resolved_packages` entry in the runtime manifest with installed distribution metadata and hashes every discovered license/notice file. It reads the installed wheel `RECORD` ownership and verifies each recorded SHA-256 before recording exact path, size, and digest evidence. The earlier core-only evidence package contained 249 Qt/PySide/shiboken binaries plus 22 Microsoft runtime binaries; the reviewed public-package redesign removes those Microsoft copies and fails if any remain. Python and ExifTool license artifacts are checked at their packaged paths; the repository supplies hash-locked LGPL/GPL copies and the Qt attribution appendix missing from the PySide6 wheels. The Qt implementation and Microsoft no-copy design now pass both structural and fresh clean-package verification.

Qt's official 6.11 documentation says its SBOM is tailored to the platform and build configuration, generated with the Qt build system, and installed in that Qt installation's `sbom` directory. The audited official PySide6 Essentials wheel has no such directory or license bundle. The package therefore does not pretend an unavailable upstream build SBOM exists: it identifies the exact wheel-owned binary set and packages the deliberately conservative full Qt 6.11.2 upstream attribution/license-text superset.

Optional Python packages and model weights are not part of the portable package. Setup names the source and terms before installation. A successful optional package install writes `data/optional-components/installed-components.json` with every exact installed distribution, license metadata field, and installed license/notice path, size, and SHA-256. The adjacent durable Python environment is excluded from application payload and core-runtime replacement, while its reviewed profiles are rebuilt transactionally from exact local distributions before any missing wheel is acquired. Every model download is pinned to the reviewed commit recorded in the contract; a local `tag-manager-model.json` marker records that commit and the evidence fingerprint uses it. Legacy model folders without a marker continue to work but keep a blank/unknown revision rather than claiming provenance they do not have.

The reviewed optional package roots use compatible open-source licenses except that NVIDIA CUDA/cuDNN components use separate proprietary terms. The exact supported closures and their compatibility evidence live in `tools/optional-ai-profiles.json`; the ordinary `requirements.txt` comments are descriptive and are not used for optional installation. Every approved installation retains the selected profile hash, complete locked requirements, distribution metadata, license files, and third-party notices produced by pip. Updating a root, transitive dependency, source index, target interpreter, or compatibility claim requires regenerating the contract and rerunning the offline install and model checks.

## Network and privacy boundary

`PRIVACY.md` is the public contract. The application has no telemetry or automatic evidence upload. Update checks, verified repair downloads, PyPI installs, ExifTool acquisition, and Hugging Face model downloads occur only after a visible user action or confirmation. Local inference does not send images, prompts, metadata, or Image Knowledge to those services.

## Evidence sources

- GNU AGPL/GPL compatibility guidance and license texts: <https://www.gnu.org/licenses/gpl-faq.html>, <https://www.gnu.org/licenses/agpl-3.0.html>, and <https://www.gnu.org/licenses/lgpl-3.0.html>
- Qt and Qt for Python licensing/source: <https://doc.qt.io/qtforpython-6/licenses.html>, <https://doc.qt.io/qt-6/licensing.html>, and <https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.11.2-src/>
- Python license: <https://docs.python.org/3.13/license.html>
- ExifTool license and distribution: <https://exiftool.org/forum/index.php?topic=4002.0> and <https://sourceforge.net/projects/exiftool/files/exiftool-13.59_64.zip/download>
- Package metadata: official PyPI pages and the official PyTorch CUDA wheel index named in `tools/public-components.json`
- Model and dataset cards/licenses: official Hugging Face repositories named in `tools/public-components.json`
- Trademark-search process: <https://www.uspto.gov/trademarks/search/federal-trademark-searching>
