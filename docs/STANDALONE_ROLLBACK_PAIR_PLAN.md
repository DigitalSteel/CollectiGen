# SUITE-06D2D: standalone code/data rollback-pair contract

Plan complete, 2026-10-26 America/New_York. **No rollback pair is admitted.**
This preserves the completed-Pack workflow and its recovery evidence while
reusing the existing root verifier, Reader staging/integrity services and native
inverse admission. Planning does not authorize a binary launch or a data write.

## Exact candidate custody

[Frozen inputs](patches/SUITE-06D2D-plan.json) pin accepted public
ae0950ea0393fc71ef4498682f1f9422fa6289b1, existing public trust SHA256
ef58994610d2684cbfbb97ddb29b171d27e4d76aa51339a11a0964367a97b826,
raw root/Reader manifests/signatures and owner sources. Both retained signatures
reverify with those owners. This is historical metadata evidence; current remote
asset availability has not been rechecked, and signatures do not prove binaries.

| Role | Exact candidate archive | Bytes | SHA256 |
| --- | --- | ---: | --- |
| Original root 0.2.2-alpha.1 | TagEncyclopedia-a.0.2.2-windows-x64.zip | 45775990 | d92b98ec283d67e9e0a88a276fbe0979a01689b1839bbadbccab7b62dff2a1e4 |
| Installed Reader 0.3.1-alpha.1 | TagEncyclopediaReader-0.3.1-alpha.1-windows-x64.zip | 45908104 | 84293ad7d04c7354dd8e180296db5564815f0e34b32c2c29d9bfb04beee1815b |

Both exact known canonical local paths remain absent. The root checksum sidecar
is also unacquired. Its name must be the root archive basename plus .sha256 and
its complete content must equal the authenticated hash, two spaces, basename and
LF or CRLF (106/107 bytes). Both permitted content hashes, retained GitHub asset
IDs, URLs, metadata/inventory hashes and exact local paths are in the receipt.
No other release, source/notices archive or alternative asset is selected.

The two archives total 91684094 bytes; the sidecar metadata lists 107 bytes.
Existing wheel/environment approvals grant no archive/sidecar download authority.
The prospective owned custody target is
D:\CollectiGen-Dev\.tmp\release-work\suite06d2d1-archive-custody-20261026-1,
absent at planning. No broad dist, user installation, catalog or Local Only scan
was used to look for substitutes.

## D2D1: acquire and verify static archive custody

This is the next narrow implementation, after explicit authority for only the
two exact archives and root checksum sidecar. Recheck release/asset IDs and raw
signed metadata against frozen pins before downloading. Refuse missing, renamed,
replaced or differently sized assets; do not fall back to another release. Use
the existing scoped stock HTTPS download/redirect policy and bounded lengths,
partial files, cancellation, final hash checks and atomic cache admission. No
installer, catalog connection or application process is started in D2D1.

Retain exact original archive bytes under separate custody from fresh extraction
directories and all held reports. Materialize the retained raw metadata using
the verifier's required basenames without changing bytes. For the root, invoke
tools/verify_encyclopedia_root_release.py::verify_root_release with archive,
manifest, signature, sidecar, trust, fresh destination/report, expected version
0.2.2-alpha.1, channel beta, exact basename and frozen trust hash. Its bounded
PE, archive policy and directory/inventory readback must pass. The report remains
execution_qualified=false; neither native startup nor pair compatibility follows.

For Reader, reuse verify_component_release with the explicit component/version/
channel/Windows-x64 binding, release_contract.verify_artifact and the existing
frozen-payload extract_component_archive / verify_directory services. Bind the
signed portable_manifest_sha256 before directory readback. Do not call
stage_and_activate or the Reader install/recover controller during static work.
Pin extracted executable images, full inventories and the original entrypoint's
relative layout/configuration. Preserve root/Reader envelope distinctions.

Focused static refusals cover corrupted archive/sidecar, wrong trust/role/version,
extra or mutable members, aliases/reparse paths, stale metadata and reused output.
Use synthetic alterations, preserving acquired originals. Scoped cleanup must
verify exact owned absolute paths, custody and no reparse points; keep failed
reports outside any removed extraction, and preserve sibling sentinels. No
recursive removal of shared release-work or original user installations.

D2D1 ends with exact measured static receipts or a concrete hold. It does not
mark the pair safe. Failed evidence stays; another version requires a new bounded
candidate decision, not an automatic retry or download.

## D2D2: evaluate original-entry and schema-7 safety

Queued Evaluate boundary, dependent on D2D1 and a demonstrably contained native
layout. Before any launch, bind the exact original TagEncyclopedia.exe and
installed Reader image/inventory references to the static receipts. Prove that
all paths/configuration resolve solely into a fresh synthetic portable root;
cwd alone is not containment evidence. If compiled/default profile or catalog
resolution is unknown, hold before launch. Never borrow a real installed Data
directory, profile, model path or user catalog. Native/UI review uses the actual
original entry, startup/Close and retained visible/saved/recovery evidence under
the existing UI review contract, not an injected private handler alone.

Freeze the schema-2 code_only / migration=none boundary. The earlier candidate
read-contract set has twelve families, but **no explicit completed-inverse
schema-7 family**. It cannot certify schema-7 safety. Reuse current
core/catalog_admission.py::selected_completed_pack_inverse and
core/knowledge_pack.py's completed inverse/recovery owners only to construct and
verify disposable fixtures. Do not presume those current-source capabilities
exist in either historical binary or add a guessed compatibility identifier.

The fixture matrix includes enrolled baseline/complete, schema-7 pending inverse,
restored inverse, unknown fields, interrupted publication and stale/conflicting
receipts. For each, require either measured compatible read/recovery through the
exact original entry/Reader delivery, or explicit refusal before the first data
write. Assert receipt/catalog bytes, unknown fields, later corrections and source
receipts stay intact. Recovery must resume only the observed exact receipt;
no new inverse, replay, automatic retry, receipt deletion or format downgrade.
Check startup/Close and saved/reopen where the native path is admitted; record
untested visible states honestly.

Code rollback replaces only verified code/runtime/connection references using
the existing local transaction and stale guards. It never restores an old Data
snapshot or rewinds catalog/History bytes. Keep same-state and pending-state
sentinels, verify readback, and recover only the owned code transaction. The main
application's separate data-snapshot rollback protocol is not reused here.

An explicit safe refusal can close the safety evaluation but **does not admit a
usable rollback pair** for that state. If these historical binaries cannot read
or recover schema-7, preserve the exclusion and register the required replacement
pair under a separate child. Do not run an unsafe downgrade to manufacture proof.

## Remaining holds and completion boundary

Preserve the existing failed Root 0.2.2 / legacy Manager startup/update/rollback
exclusions and fresh Reader 0.3.1-only Manager qualification. This standalone
plan broadens none of them. Signing metadata, source revert or source-stage bytes
are not an available rollback artifact. Actual archives, original-entry custody,
code/data compatibility and native recovery remain unqualified. Fourteen final
source pins and normal production-profile/native/package gates remain separate.
C remains NOT_ADMITTED. Planning is complete; no application tests, download,
extraction, installation, native execution, deployment or public push ran.

## D2D1 static custody checkpoint — 2026-10-26 America/New_York

The human subsequently approved the exact two archives, root sidecar and static
checks. [Exact custody receipt](patches/SUITE-06D2D1-static-custody.json) supersedes
the missing-acquisition statements above as historical planning state. Current
release/asset identity and all retained signed metadata hashes matched before
binary acquisition. Both archives matched their exact lengths/hashes, and the
107-byte sidecar matched the permitted CRLF content hash. Original bytes remain
under the named owned custody target, separate from extracted directories.

The stock root verifier passed, including PE/inventory/directory readback, with
201 measured files. The signed Reader envelope/artifact and stock frozen-policy
extraction/readback passed with 208 measured files. Both exact executable images,
full file inventories and metadata are pinned. The Reader's measured image path
is TagEncyclopedia/TagEncyclopedia.exe, not an assumed TagEncyclopediaReader.exe.
Its declarative module entrypoint and native launch/profile binding require
further evaluation; no file was renamed to fit the guess.

Forty-four stock root-verifier cases and twenty-two selected staging cases pass
using inert synthetic fixtures. These cover integrity, wrong roles/trust,
malicious/mutable/extra paths, stale/approval guards, interruption/recovery and
archive-contained Python remaining bytes. Separate cancellation/hash-failure
checks kept partial files without cache admission; guarded synthetic cleanup
preserved siblings and refused unowned/wrong targets. Every acquired archive and
all extracted file pins were rechecked unchanged. These counts are not a native
or product rollback gate.

Evidence remains under .tmp/suite06d2d1-static-20261026. Two initial wrapper holds
are retained: the verified Reader DTO has singular artifact, and the actual
historical image has the relative path above. Corrected wrapper reads resumed
without changing stock sources, repeating downloads or discarding failures.
Root verification was retained independently while Reader verification completed.

No acquired binary was launched, installed or activated. No catalog or Data was
accessed or written, and no rollback trial, signing, product deployment or public
push ran. Next D2D2 begins with read-only original-entry/profile containment; hold
before launch unless synthetic-only paths and applicable execution scope are
established. Static custody does not resolve schema-7 compatibility or the prior
Manager exclusions. The usable pair and parent C remain NOT_ADMITTED.

## D2D2A compiled prelaunch review — 2026-10-26 America/New_York

The bounded read-only child is complete; **parent D2D2 remains incomplete and
held before native execution**. [Exact static review](patches/SUITE-06D2D2A-static-review.json)
pins both images, stock PyInstaller readers, selected raw compiled modules and
the current trusted renderer/comparator. No archived application module was
imported or executed. This preserves the synthetic-only boundary and prevents
transferring current-source authority to an unqualified historical image.

Both normal entry scripts compare exactly under the stock compiled-code guard.
The root's normal profile also matches the current trusted renderer with its
exact historical public inputs. The Reader profile does not: its make_profile
has different bytecode, names and variables, including an extra local-package
delivery path using parse_local_reader_arguments, package/manifest/signature
locators and local_reader_first_install_only. Lexical/local-drive helpers match.
Matching entry wrappers alone therefore do not establish whole-profile or
transitive-import containment. No equality criterion was weakened to admit it.

Both images contain the same measured historical knowledge_pack and
catalog_admission modules. Their top-level compiled names lack the current
review_completed_knowledge_pack_import, undo_completed_knowledge_pack_import,
recover_completed_knowledge_pack_inverse, selected_completed_pack_inverse and
COMPLETED_PACK_UNDO_RECEIPT authority. This is a concrete source-transfer blocker,
not proof that the old application safely refuses schema-7 before writes.
Native schema-7, visible/saved/recovery and startup/Close criteria remain untested.

The initial project Python 3.13 metadata decoder correctly refused the archive's
different bytecode magic before unmarshalling application code. The already
admitted Python 3.14 interpreter matches archive magic 2b0e0d0a and performed
metadata decoding/disassembly without exec/importing archived modules. Input
dictionary ordering was normalized to the renderer's original sorted order
before the strict comparison; the remaining Reader mismatch is substantive.

Next D2D2B is a read-only trace of archived HOST declarations, the fixed Reader
role branch, extra local-package path and imports occurring before profile
binding. It must demonstrate synthetic-only paths or record the exact unresolved
call edge. No binary patch, guessed flag, renamed image or current-source shim
substitutes for the original native route. Do not launch before containment is
proven and the applicable native execution boundary is established. D2D2 and the
usable pair/C remain NOT_ADMITTED; no native acceptance is inferred from this child.

## D2D2B fixed-role/path trace — 2026-10-26 America/New_York

The read-only trace is complete; full containment and parent D2D2 remain open.
[Pinned trace](patches/SUITE-06D2D2B-reader-trace.json) records exact bytecode,
HOST declarations, dispatch edges and a bounded Astra/high read-only consult.
Nothing archived was imported or executed, and no actual settings path was
resolved, opened or inspected.

The archived Reader entry fixes role='reader'. Its four HOST locators are
--encyclopedia-code-root, --encyclopedia-data-root, --encyclopedia-settings and
--encyclopedia-context-sha256. The hosted branch requires each exactly once,
rejects unknown Encyclopedia locators, binds Data to root/Data and settings to
Data/Encyclopedia/settings.json, and requires the actual image under
root/Apps/collectigen.tag-encyclopedia. It returns the typed profile at bytecode
offset 1408. Later child_binding calls admit_standalone_binding and checks the
original selected/program/context digest. Merely supplying four strings cannot
substitute for signed/enrolled installed state or the original root owner.

The extra local-package import is at offset 1482, guarded role='root' after the
hosted Reader return. It is not the active fixed Reader branch. The stricter
whole-profile mismatch from A remains true, but that root-only branch must not
be treated as a demonstrated side effect of the intended hosted Reader path.

There is also a distinct no-argument Reader route. make_profile returns None at
offset 618, not a successful hosted profile. The exact dispatch chain continues
through from_compiled_profile/start_compiled_control returning None, then
render_compiled_child(main, ()); with no HOST args and PROFILE=None it calls
main(argv=()). That renderer's default settings path is
QStandardPaths.AppLocalDataLocation / CollectiGenEncyclopedia/settings.json.
An unhosted launch therefore is not a synthetic-root containment proof. This is
an existing ordinary route, not a newly accepted product defect; do not change
it or try guessed settings flags as part of qualification. No such launch ran.

The consult reviewed the first pre-PROFILE application-import branch: archived
core is lazy, and the reviewed top-level acquisition/release/staging definitions,
decorators and regex construction showed no demonstrated user-data access.
It explicitly did not close the transitive graph. It identified the loader cut
pyiboot01_bootstrap -> pyimod02_importers.install and later _MEIPASS directory
reads. Primary review then compared bootstrap/importer/ctypes/pywin32 loader code
for both images with the trusted installed PyInstaller sources under the
unchanged strict comparator: all four match for both images. Both CArchives
declare pyi-contents-directory _internal. This establishes source identity, not
an observed native _MEIPASS/search root or complete import-side-effect proof.

Next D2D2C prepares one fresh synthetic original-entry layout and signed hosted
admission fixture using existing stock staging/enrollment owners. It must copy
verified code without changing D2D1 custody, retain exact _internal inventories,
pin process-scoped runtime/settings/search roots, and produce the original signed
Reader selection/context through stock services. No source shim, binary patch,
invented flag or manual fabricated context is allowed. Static custody extraction
is not an installed root/Apps layout. The fixture is not native acceptance: any
unresolved pre-profile import/runtime edge keeps actual execution held. Schema-7,
native/UI/saved/Close/recovery and usable pair/C criteria remain NOT_ADMITTED.

## C1 pre-enrollment fixture and original-issuer gate — 2026-10-26

[Exact fixture receipt](patches/SUITE-06D2D2C1-fixture.json) records the completed
static preparation child. Parent C remains incomplete: original signed installed
state and the hosted context have not been issued. The required order was
corrected before implementation, using stock source evidence rather than a fake
positive admission.

EncyclopediaEnrollmentContext.validate_static requires sys.frozen and the actual
root/TagEncyclopedia.exe as sys.executable, then checks its image and trust pins.
compiled_enrollment_needed and DeploymentOwner.arm_standalone_enrollment require
fresh first-install state; an existing Apps/component or State enrollment marker
does not become fresh setup. Consequently, pre-populating Apps and hand-writing
origin/journal/selection/context bytes would violate the intended original-owner
route. Both archived images' validate_static and compiled_enrollment_needed code
strictly match these stock source functions. No guard was patched or relaxed.

The fresh named fixture has a stock disposable **outer** owner only. Its Root
contains the exact 201-file verified root payload; a separate inactive
ReaderCandidate contains the exact 208-file signed Reader payload. The actual
program Root has no synthetic activation marker. Root/Data, Root/Apps and
Root/State remain absent by deliberate baseline choice. The outer marker grants
synthetic ownership only, not original component/native enrollment authority.
Metadata/trust copies and a proposed per-child environment specification are
retained outside the code root. Nothing was installed or activated.

Stock source-Python validate_static and compiled_enrollment_needed both refused
with actual_first_install_bootstrap_required. Direct synthetic staging against
the program Root also refused its missing synthetic marker without creating
State. No sys.frozen/sys.executable spoof, current-source runtime shim, dummy
native subject or handwritten active transaction was used. These are expected
authority refusals, not failures to bypass.

Actual root/Reader static readback, reused-output/stale-trust/sidecar/reparse
refusals and guarded synthetic cleanup passed. Cleanup preserved siblings and
refused unowned/wrong/reparse targets. All fixture code and original image hashes
remain exact. The test junction was removed afterward. Evidence is retained at
.tmp/suite06d2d2c1-fixture-20261026. No native application, catalog, settings file,
Data write, download or public push occurred.

Next C2 evaluates genuine first-enrollment from the pinned native Root and the
original hosted Reader handoff, after admitting the owned runtime/path boundary.
Only that native route may create the active Apps/State/settings and original
four-HOST context. Proposed environment overrides are not proof of native Qt
known-folder or _MEIPASS resolution. Preserve the stock compiled normal transport;
do not invent a local-package flag or inject an opener into the historical Root.
No unapproved acquisition, catalog selection or schema-7 mutation belongs to
first-enrollment preparation. Genuine startup/visible/Close/readback evidence,
and any failure/recovery, must remain explicit. Parent C/D2D2 and pair qualification
remain open; this pristine fixture grants no native health or rollback safety.

## C2 prelaunch admission checkpoint — 2026-10-26 America/New_York

C2 is **Evaluate, prelaunch hold**, not native completion. The bounded
[receipt](patches/SUITE-06D2D2C2-prelaunch.json) pins the exact three-leaf review
and archived import edges. Backend-contracts and version strictly match trusted
code in both images; their reviewed import-time operations construct definitions
and constants. Reader payload-policy also matches. Root lacks that module and
its archived staging import table does not request it. The initial extractor's
missing-entry failure is retained explicitly; this historical graph difference
is not evidence of a missing runtime dependency or unsafe native behavior.

The existing native_qt_runner is fixed to different instrumented source113/134
fixtures. Its original-handle/witness pattern is useful, but its artifact and
settlement admission cannot be transferred to this historical image. The proposed
ProcessProfile is still not admitted: inherited PATH is unspecified, and the
stock build_environment is explicitly builder-only. No replacement launcher,
dummy native subject, cache adoption, download or acquired application execution
was introduced. All 201 Root and 208 ReaderCandidate file pins still match; actual
Root/Data, Apps and State remain absent. No application data or Local Only content
was inspected. This protects original enrollment and recovery authority while
advancing the synthetic qualification workflow.

Next action stays inside C2: review the exact Root pre-profile import/helper cut
and loader search-path construction, then bind an original creator-handle launch
to this fixture only when containment is admitted. Reuse the matched leaves;
do not repeat them or borrow the Reader graph. Loose Reader startup, arbitrary
completed-cache seeding and fabricated Apps/State remain excluded. Native startup,
runtime roots, original enrollment/context, visible/Close/saved/schema-7/recovery
and usable rollback pair remain untested. No public patch or CI was triggered.

## C2 original native first loop — 2026-10-27 America/New_York

The prelaunch hold was discharged for this exact fixture using the pinned stock
loader/_internal layout, reparse/file pins, clean per-child environment and the
existing original-handle native witness. No archived code was injected or run as
source. The genuine frozen Root 0.2.2 opened first setup and found the exact signed
Reader 0.3.1 offer. Cancellation left it uninstalled. The user then explicitly
authorized the 45,908,104-byte package re-download into original Root cache and
installation in this fixture. Stock acquisition/enrollment wrote active/origin/
journal/settings; all 201 Root and 208 installed Reader file pins match.

Only explicit Open handed off to the original hosted Reader. It showed an empty
workspace; no catalog was selected. Reader normal_close/drained and no children
were observed before terminal Root settlement. Initial observations appeared held,
but later the original creator handle returned exit 0 and the original closed
receipt recorded standalone_closed, drained custody/no children; transaction is
healthy. No exact Close latency or cause is established. No forced termination,
PID takeover, rollback, cache cleanup or synthetic receipt was used. Retain the
UI-helper failures and initial incomplete observations with the final receipts.

[Native receipt](patches/SUITE-06D2D2C2-native.json), evidence
.tmp/suite06d2d2c2-native-20261026. Original archives/inactive candidate remain
unchanged. This proves the first original enrollment/context/Open/Close loop,
not saved reopen, failure recovery, schema7 safety or a usable rollback pair.
Earlier Manager0.2.2 startup/update/rollback exclusions are separate and unchanged.
Next native action is one saved reopen from the exact retired healthy fixture;
do not restart pristine enrollment or replay installation to obtain that proof.

The user's UI feedback is separately owned by SUITE-06U1/U1B/U2. The accepted
source-only stage-card changes were not substituted into this native fixture.


## C2 saved native reopen and Close — 2026-10-27

The exact retired fixture passed its saved continuation. Reused original
creator-handle supervision with only saved-state preflight replacing pristine
admission; Root201, ReaderCandidate208 and installed Reader208 code pins matched.
Original signed active/origin/transaction/settings and the prior retired owner
matched their retained hashes before launch. Clean per-child environment and
stock original no-argument Root were preserved. No other native owner window was
present; no process was adopted or force-stopped.

Original Root directly opened installed Reader0.3.1 through saved context,
origin_kind=reader, with the same installed identity and binding. Setup/enrollment
was not replayed, no package downloaded and no catalog selected. Native Reader
showed the expected no-database workspace. Initial occluded helper pixels were
rejected and not retained; foreground refresh supplied the correct owned capture
and accessibility tree. Its historical action density remains the existing U2
finding; current source presentation was not substituted into this binary.

Visible title-bar Close entered the original pending Close state. Original owner
then recorded normal_close/drained, no children/reservations, custody drained and
standalone_closed; the retained creator handle observed Root exit0. Postflight
all201/208 files and exact active/origin/transaction/settings hashes still match;
transaction is healthy. No exact latency, forced cleanup or causal diagnosis is
claimed. Native first enrollment and saved reopening are now separately proven.

[Saved-reopen receipt](patches/SUITE-06D2D2C2-saved-reopen.json) pins the images,
launch/preflight/exit/owner records and native capture/tree in
.tmp/suite06d2d2c2-reopen-20261027. Single native ready-state inspection does not
establish full theme/1080p/novice, recovery/schema7 or current-source packaged UI
acceptance. No usable rollback-pair or legacy Manager claim transfers.

Next C3 is Plan only: freeze one original-native recovery/refusal branch, exact
synthetic data and backup/admission/readback before a separate Evaluate child.
Reuse the static inverse/profile review; do not repeat successful installation
or invent another service. Product fit: a saved ordinary start/Close now has
original-owner proof while data, consent and recovery boundaries stay intact.
