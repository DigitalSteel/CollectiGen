# Organizer core import acceptance boundary

`SUITE-04` Plan exit, October 25, 2026. Priority and completion remain in
[ROADMAP.md](ROADMAP.md); this contract freezes one host boundary and its checks.
It does not qualify a runnable application or change the facade/API.

Product fit: start and close the existing Organizer through its canonical native
owners, keeping settings, catalog admission and recovery intact. Reuse existing
Qt/profile/package tools; no new launcher, import engine or process supervisor.

## Selected entry and reuse

The selected host is `suite_core.media_organizer.__main__.cli_main` and `main`,
through `entry.load_native_runtime`, `run_startup`, recovery composition and
`qt_main._start_application`. The real `TagManagerWindow` and required AppState
owners must resolve through the existing lazy `core` facade. A bare core import,
fake `StartupRuntime`, fake base window or injected completed startup is not proof.

The facade bytes match qualified R17 Manager source. Reuse that exact Manager
cohort and the differential facade/error tests; do not repeat Manager acceptance
or redesign lazy exports. The current Organizer entry differs from that cohort.
Its source, dependency selection and packaging identity must be pinned anew.

Existing tools and their limits:

| Existing owner | Reuse | Limit |
| --- | --- | --- |
| `suite_core/tests/test_media_organizer_startup.py` | Factory restoration, admission/Close holds, source path and missing-runtime behavior | Doubles/source inspection; not real startup |
| `tests/test_organizer_startup_profile.py` | Explicit runtime admission, unchanged default runtime, dependency-factory forwarding | Source seams; not installed-runtime proof |
| `tests/organizer_synthetic_shell.py::synthetic_shell_admission` | Generated native knowledge schema, stock guarded loader and scoped constants | Synthetic source fixture; no personal profile or production catalog enrollment |
| `suite_core/tests/test_organizer_encyclopedia_actual_dataset_controls.py` | Actual AppState/shell fixture precedent | Does not by itself execute this source startup entry |
| `tools/test_suites.py` and stock Qt/QTest | Owned subprocess/check evidence and finite GUI observation/Close | Keep original cleanup failures explicit; no automatic replay |
| `tools/organizer_freeze_inputs.py` | Refresh finite assessed source inputs, explicit startup leaves, public inventory checks | Needs a reviewed finite assessment; reports `runnable: false`; not a freezer/build or dependency discovery engine |
| `tools/build_component_package.py::assemble_organizer_interpreter` | Original Organizer interpreter/package assembly and shipping admission | Inert packager tests are not actual runnable package proof |

## SUITE-04A — Actual source entry

Dependencies: completed `SUITE-03` disposition and this frozen plan. Implement a
single opt-in acceptance recipe, preferring the existing fixtures/test helpers.
New tests are task-owned. Edit a native owner only for a reproduced in-scope
failure, preserving other dirty hunks and documenting the exact before/after.

Acceptance:

1. Pin the current facade, entry/recovery/native startup owners, selected runtime
   and test source before execution. Establish an explicit generated profile and
   synthetic schema using the stock isolation/guarded-loader path before native
   imports. No default personal profile, existing library or Local Only reads.
2. Enter the selected real source startup route with the actual native loader,
   AppState and shell. Leave store admission, dependencies, factory ownership,
   startup recovery and shared close logic intact. Required-owner resolution
   must be observed, not simulated by replacing the loader or base window.
3. Observe the visible Organizer identity/ready shell, then ordinary Close and
   returned startup exit. Retain saved synthetic settings/reopen read-back,
   restored window export, source-path restoration and worker/owner cleanup.
   No image scan, catalog edit or backend/model execution is needed.
4. Verify the required-runtime failure branch and its generic repair guidance,
   original exception/return contract and factory restoration. Reuse matching
   existing error evidence where valid. An isolated injected missing dependency
   proves error handling only; do not uninstall a dependency or claim a real
   missing-runtime incident. Repair/download/subprocess retry must not run.
5. Retain actual JUnit, source hashes and focused synthetic captures. Apply the
   existing UI review to inspected startup/ready/error/Close states with explicit
   source/component limits. A package/native-DPI or novice study claim is outside
   this child. Independent UI findings return to their existing owners.

Do not broaden this child into `SUITE-07` hosted Encyclopedia editing, first
library adoption, a metadata/model recipe, a new runtime or a full-suite run.
Stop after proportional checks pass. A timeout/crash/uncertain cleanup retains
the exact owner/evidence and blocks dependent execution; no blind retry, force
kill or larger timeout without new discriminating evidence.

## SUITE-04B — Matching package closure

Dependency: `SUITE-04A` source entry passes and its exact source/owner identities
are retained. Reuse an existing explicitly admitted Organizer runtime and stock
builder. Before build, bind the finite source assessment, runtime profile/root,
shipping descriptor, module version and public-source inventory to those inputs.

The source preparer is not a freezer: independently check string-directed owners
and the actual assembly/import closure. Missing public registrations, private
maintainer-only leaves, stale assessments, unavailable runtime or absent shipping
authority are concrete blockers. Do not copy a missing private file, borrow
another component's interpreter, use a fake DLL/package to claim readiness or
change managed dependencies to make the gate pass.

Acceptance is one matching isolated package/extracted target: actual startup to
the ready shell, normal Close and complete owner cleanup; exact settings/profile
saved-state and relocation read-back; intended dependency-unavailable behavior;
and package inventory/runtime/import checks for the selected entry. Record source,
runtime, package, extraction and original-owner identities plus the verified
rollback/recovery artifact before any intended local deployment. A prior GitHub
version alone is not recovery proof. Preserve failed evidence and source-only
results if infrastructure is unavailable.

This child qualifies that entry and its required closure. It does not distribute,
sign, tag, activate optional models, test private catalogs or qualify all Organizer
features. Publication uses the existing allowlisted export and exact qualification
workflow under the user's standing authority; the shared dirty checkout is never
the publication source.

## Completion and continuation

`SUITE-04A` and `SUITE-04B` must each retain their own source/component versus
package evidence. `SUITE-04` remains incomplete until both selected boundaries
pass. Independent gaps are deduplicated under existing roadmap/bug owners; they
are not added retrospectively as another whole-host campaign. One safe blocked
boundary is preferable to a falsely passing fixture or repeated refactor loop.

Planning evidence and exact inspected source hashes:
`.tmp/hourly-suite04-20261025-0736/PLAN.json`. No application checks, runtime
changes, native startup, deployment or publication occurred during planning.

## SUITE-04A source result — 2026-10-25

The opt-in `tests/test_organizer_source_startup_acceptance.py` passed actual
Organizer source `main`/native-loader/AppState startup and ordinary Close in
4.16 s. Three existing path/error probes passed in 0.34 s. The isolated fixture
uses the existing generated schema and stock profile binding before storage
imports, with separate generated default/profile and user/cache roots as required
by `startup_write_root`. No native loader, AppState, base window or startup
completion is substituted. The existing observed-QApplication pattern supplies
only test timers and font/size observation. App execution denies network,
subprocess repair and private application data access.

Saved synthetic settings read back with AppSettings; the sentinel, window export,
original source paths and legitimate stock dependency activation are preserved.
The entry's own source marker is removed. Jobs and Qt pool are drained with zero
active workers. Dark Opening/ready 1080p frames are readable after stock Segoe UI
font admission and a real layout tick. No actual CLI/restart, full library journey,
package/native-DPI or novice study is inferred. Error guidance remains separately
qualified by injected source probes. Whole first-library review stays partial.

Early observer/guard failures, an overstrict whole-sys.path assertion, unreadable
font captures and premature layout capture remain failed/unqualified evidence.
The first original held test used an identity-checked initial-thread WM_QUIT
request for settlement, with no process kill; this is never ordinary-Close proof.
Final source execution returned normally and produced actual JUnit. No application
source changed. Evidence: `.tmp/hourly-suite04a-20261025-0806`.

Activation: set `COLLECTIGEN_ORGANIZER_STARTUP_OUTPUT` to a fresh absolute `.tmp`
directory and run the single test in a fresh project interpreter with a fresh
`.tmp` pytest `--basetemp`. Do not collect it after storage-bound tests. Existing
output/profile paths are never reused. `SUITE-04B` is now ready; the parent remains
incomplete until matching package/runtime closure is qualified.

## SUITE-04B input preflight — 2026-10-25

The retained published a045 packet already uses the original interpreter-portable
builder with `organizer-image` and `Start_MediaOrganizer.bat`. Its source/notices
supplement records the bundled interpreter/runtime validation route. A new
PyInstaller installation or a switch to a frozen executable is not justified by
the stale current development manifest's executable-shaped entrypoint.

The stock `organizer_freeze_inputs.py` prepared 763 registered public source files
from a lossless path/hash projection of the retained a045 assessment. Sixty-one
rows differ from that baseline. All prepared hashes, four actual source-entry
owner pins and 16 planned source/tool identities were checked. No source owner,
shared manifest or old qualification artifact was changed. The prepared tree
remains explicitly non-runnable and is not a complete current import assessment.

The current a046 source manifest lacks the builder's typed runtime/profile and
launcher fields. The earlier admitted descriptor/asset cohort is a045 and cannot
be relabelled as qualified a046. Before assembly, freeze one isolated matching
current source, component/version, shipping assets and admitted runtime cohort.
If current source closure needs observation, extend the existing source-startup
recipe with bounded repository-module pins; do not create another import engine
or copy the whole shared tree. Classify missing public registrations explicitly.
The source preparer's retained dynamic-import observations are absent.

Its four generic blocker strings are standing requirements, not newly measured
absence of Pillow/runtime or a mandate to install a freezer. Existing runtime
identity/availability still needs exact binding; neither the project venv nor old
runtime success substitutes for it. No runtime was installed, repaired or run,
and no package was assembled/deployed/published during this preflight.

Evidence: `.tmp/hourly-suite04b-20261025-0836/PREPARATION_RESULT.json`, parent
assessment pins, current preflight metadata and the prepared source inventory.
`SUITE-04B` and its parent remain incomplete. The next narrow outcome is the exact
admitted input cohort; preserve this preparation instead of repeating it without
changed inputs.

## SUITE-04B extracted evaluation — 2026-10-25

The existing runtime passed hash/policy validation with zero issues. Stock source
preparation unions the retained 763 public paths with six loaded startup leaves
observed by the source recipe (380 observed, 769 prepared). All copied hashes and
owner pins match; this remains a finite selected-entry assessment, not all-feature
closure. The source observation passed in a fresh process (1 test, 3.74 s).

The isolated 56-asset capsule retains 48 unchanged approved inputs and eight
current metadata/document assets. Typed shipping admission is
`1eb811a40d2c98981a2f10a44ffe66b4288e250b3bfb6dc02c0dac58d4ed63be`.
The original interpreter assembler produced 4514 files, 369183868 bytes. Source
receipt SHA256 is `4d67eecaa673264d41ad9f34fb1a8a96dc0b0692cfbfb31cf8aa88db77b8a038`;
the assembled runtime manifest is
`a871d18d79537b86bd2e2e398327c0cf8f2404171673eed462f9775f1037274e`.
Stock package SHA256 is
`65637eccc81ed62c34d4fed65ed5cf1a9e0d7c247d390b2deebf918af9d1967d`.
All 4515 extraction members were hash-verified. No application source or shared
module manifest changed, and no managed runtime was repaired.

`tools/acceptance/organizer_package_probe.py` reuses the observed-QApplication
pattern with only bundled stdlib/PySide. Run it with the selected package's
`Runtime/python/python.exe -I -B`, absolute `--package`, fresh generated
`--profile` and fresh `--output`, all under the authorized repository `.tmp`.
It never adds the checkout to sys.path. It drives the actual module entry and
visible Skip for Now control, records target-widget frames, closes normally,
checks saved settings and drains original jobs/Qt workers. Network and subprocess
repair are blocked. Only exact stock read-only NVIDIA detection and the selected
package's ExifTool `-ver` are admitted; external-tool fallback remains a failure.
The source interpreter cannot substitute for this packaged execution.

Native probes a-e reached the shell and ordinary Close. Probe a's original
`passed: true` is invalidated by `PROBE_A_DISPOSITION.json`: a caught guard error
must not be hidden by process exit zero. The corrected oracle records blocked
events and uncaught callbacks; b-e correctly fail. Thirteen regression cases pass,
including blocked execution, uncaught callback, unsaved state and incomplete
cleanup despite exit zero. Probe d/e call stacks pinpoint three ExifTool `-ver`
attempts at `core/dependencies.py::_verify_exiftool`, outside the generated
workspace. Empty generated settings have no configured tool; canonical selection
falls through to system PATH (this machine resolves `C:\exiftool\exiftool.exe`)
instead of the package's admitted `Runtime/exiftool/exiftool.exe`. No external
ExifTool command was allowed. This is `SUITE-04B1`; do not widen the guard or rerun
unchanged inputs. All completed probes exit normally with zero original jobs/pool.

The inspected dark native onboarding/ready frames are readable. Setup clearly
offers guided setup; Skip for Now saves skipped onboarding and leaves a no-scan
status. The shell still shows its genuine component-check activity before Close.
The work area clamps the requested 1920x1080 shell to 1920x1060 logical pixels,
DPR 2; do not report exact 1080p or arbitrary-DPI acceptance. Onboarding has dense
guidance and scrollable library controls; this partial inspection cannot qualify
its complete first-library/advanced journey. No new UI implementation is included.
Saved-state reopening, relocation, selected-runtime absence and package recovery
remain open. No production deployment, signing, release, handoff candidate or
GitHub push occurred. Preserve this unsigned immutable archive and failed evidence
as internal qualification inputs; it is not a user-installable handoff.

Evidence root: `.tmp/hourly-suite04b-20261025-0906`, especially
`RUNTIME_BINDING.json`, `SOURCE_CLOSURE_DELTA.json`, `SHIPPING_ADMISSION.json`,
`ASSEMBLY_RESULT.json`, `PACKAGE_RESULT.json`, `EXTRACTION.json`, probe receipts,
`oracle.xml` and the evaluation ledger. Next: the frozen `SUITE-04B1` fix, then one
new matching package cohort and remaining B checks. B and parent SUITE-04 stay open.

## SUITE-04B1 runtime binding — 2026-10-25

Organizer `0.4.7-alpha.1` explicitly passes the admitted ExifTool path through
RuntimeSelection's existing dependency factory. DependencyService preserves valid
configured-tool precedence and ordinary full-app behavior; an absent selected tool
cannot borrow profile or system PATH tools. The stock Unicode compatibility
launcher receives the actual selected source. Guided Setup retains the same
factory during initial inspection/refresh; its benchmark readiness uses the stock
Setup queue service. No settings override, PATH widening, repair or tool copy.

The first focused test caught the wrong launcher argument and was fixed. A first
actual package still exposed Guided Setup's default-service construction; retain
that failed archive and result. The final changed cohort passes actual isolated
bundled entry, visible Skip for Now, saved generated settings and ordinary Close:
three bundled ExifTool version checks, one read-only GPU query, no blocked events
or uncaught callbacks, zero original jobs/Qt workers, no checkout on sys.path.
Every one of 4515 extracted member hashes and the original retained runtime
manifest remain unchanged afterward. Final archive SHA256:
`b7d08c2c35b05832b52bfaea67d05f9642bbfa64b3cf76b78c71b3be9184e22d`.
Source receipt SHA256:
`60a9173b6a18cd43efdf8d91efa06822b759b1d38ca7a976d9900cec4d7b308d`.
Final runtime manifest SHA256:
`f98d925fee2ddf784ae1cb502d831f9b6b43dc31964c94f0b51c5323d3ad82b3`.

Thirty correctly isolated factory/onboarding cancellation checks pass; seven
selected runtime-policy checks and 74 registry/planner checks pass. The 28-test
runtime/oracle result overlaps this coverage. Early missing capture environment
and a deliberately mismatched owned-root environment are failed/refused evidence,
not product failures; the final invocation uses stock profile validation and all
required isolation variables. No full-suite or optional model execution is claimed.

Dark onboarding/ready native captures were inspected against the prior Organizer
shell. Action placement, no-scan status, setup recovery and dense guidance are
unchanged; shell remains 1920x1060 logical at DPR 2 after work-area clamp. Full
first-library, advanced/keyboard, deliberately delayed and other-scale states
remain untested. The packaged-visible review gate therefore stays incomplete.
Actual native JSON and focused source JUnit are distinguished in its receipt.

An incompatible-policy CLI validation safely exits 2 but reports the unavailable
full-profile lock path directly. It does not show repair guidance; this is the
independent `SUITE-04B2` error-boundary gap. Do not claim that negative check passed
the intended guidance criterion or silently add a runtime lock/dependency.

The applied implementation/version delta has exact pre/postimage pins in
`docs/patches/SUITE-04B1-runtime-exiftool.json`, with a stock reverse-apply check.
The private checkpoint preserves that delta instead of committing existing mixed
or untracked application baselines wholesale. It is already applied and tested
in the working source; it is not another unapplied architecture proposal. Private
HEAD alone does not reconstruct the 769-source cohort. Reapply only after every
preimage hash matches, using stock git apply --check; never replay over divergent
or already-patched source. Existing archive/runtime serve as immutable comparison
evidence, not an assumed production rollback guarantee.

Evidence: `.tmp/hourly-suite04b1-20261025-0947/EVALUATION.json`, source delta pins,
focused JUnit, final `guided-cohort` input/build/package/extraction/probe records and
partial review. No production deployment, user handoff, signing or GitHub push.
`SUITE-04B1`'s bounded functional acceptance is complete. `SUITE-04B` still owns
saved-state reopening, relocation, recovery and exact public-source qualification;
after `SUITE-04B2`, resume those gates without rebuilding unchanged inputs merely
to count progress.

The prior verified public R17 inventory still matches its retained SHA256. A
finite comparison against this tested cohort finds eight missing and 22 different
nonowned source files. An eight-file patch on that public baseline would not be
the tested package source. `PUBLIC_SOURCE_COMPARISON.json` retains the exact code
paths; do not transplant the native result or push those unrelated changes as part
of this fix. Parent B's exact allowlisted export qualification must resolve that
boundary before a clean source push. The public branch remains unchanged.

## SUITE-04B2 selected-runtime guidance — 2026-10-25

`RuntimeSelection.validate` now translates contract-loading file/data failures
into its existing OrganizerRuntimeError with selected profile/root, matching
package/profile advice and truthful repair availability. A command is shown only
when the script exists. An explicit request with missing tools refuses before
process launch. Raw exception text and
its chained traceback are suppressed. The catch is limited to the contract read;
existing interpreter admission, successful validation and invalid-runtime
handling remain intact. Actual nested malformed contract data justifies the
TypeError boundary; an unexpected RuntimeError remains an implementation failure.
No automatic repair, profile inference, PATH fallback or new runtime installation.

Component/version/notes are synchronized at `0.4.8-alpha.1`. Stock preparation
reuses the finite 769-source/56-asset cohort and existing admitted runtime. Stock
assembly produced 4514 payload files, 369188053 bytes. Source receipt SHA256:
`1ef3b47fad01c035f36f0c7ef7de3ded77fe737158a2ec3a64bf4fbec74afede`;
runtime manifest SHA256:
`afc5f6fac3c15d72b969b7647000b32e9493d1f818f40605c101d5fe5ce2f19e`.
Final unsigned archive SHA256:
`2db6a735b62bcfb05fdc5d6c01c59f49c2259a9ebee22b9f23f60a2bc05527ac`.

Ninety-five focused guidance, startup-boundary and registry/planner checks pass
in 26.14 seconds. Missing/unreadable files, malformed JSON, nested shapes and
invalid locks are covered without invoking repair. Existing positive repair tests
now create an explicit synthetic script while execution remains mocked; missing
tool refusal has its own no-spawn check. Earlier 20/94-test evidence
overlaps this final result and is not added to it. Registry audit passes routing
only; the navigation validator retains 643 unrelated pre-existing untracked-source
errors, with the affected references explicitly resolved.

Actual extracted bundled CLI validation reproduces the original unsupported
collectigen-core selection. It now exits 2 with selected profile/root and honest
unavailable-tool guidance, without raw file error or traceback. The supported organizer-image
validation exits 0; an explicit repair request also refuses with exit 2 because
this capsule contains no repair scripts. None of these invocations binds a writable application profile or
starts Qt. The archive and every one of 4515 extracted members remain unchanged.
These are CLI/refusal and runtime-admission proofs, not normal GUI startup/Close,
saved-state reopening, relocation or whole-package/user-journey acceptance.

The seven-path applied implementation/version/test-fixture delta is retained at
`docs/patches/SUITE-04B2-runtime-guidance.patch` with its JSON companion. Every
application preimage matches B1's retained postimage; the changed test preimage is
separately retained. A stock reverse-apply check passes.
This preserves mixed/untracked source baselines instead of staging them whole.
Private HEAD alone is not the tested source cohort. The prior qualified a047
archive remains recovery/comparison evidence; no production installation or user
profile was changed, and a prior archive is not assumed to restore user data.

The first a048 cohort's CLI receipt is explicitly invalidated for full guidance
acceptance: its displayed repair command named scripts not shipped in that capsule.
Its archive/receipt remain unmodified. `FIRST_COHORT_DISPOSITION.json` records the
failure. The corrected source/availability checks justify the second build;
no unchanged-input retry or repair-tool installation was performed. Actual repair
execution is unavailable and remains unqualified under the parent's recovery scope.

Evidence: `.tmp/hourly-suite04b2-20261025-1017/repair-aware`, especially `CLI_ACCEPTANCE.json`,
actual CLI logs, source/package/extraction receipts, `final-tests.xml` and the parent
evaluation ledger. No new independent gap was found. No public push, binary
release or signing: parent B still owns exact public-source qualification against
the retained public-baseline mismatch. `SUITE-04B2` is complete. The current queue
now selects `SUITE-04B3`: one guarded generated-profile reopen from one relocated
copy of this immutable archive, without rebuilding unchanged package inputs.

## SUITE-04B3 relocated saved-profile reopen — 2026-10-25

The existing packaged probe now accepts `--reopen-from RECEIPT` together with
`--reopen-receipt-sha256 SHA256`. Both are required. Admission checks the pinned
passed receipt, original generated profile path, unchanged settings and skipped
onboarding state before launch/output creation. Stdlib lstat checks reject
reparse/symlink ancestors and workspace escapes before following them; no core
storage import occurs before the real entry binds its profile. Fresh mode still
refuses existing profiles. Reopen additionally requires loaded and saved authority
and no repeated onboarding. Twenty-eight focused guard/oracle tests pass.

The prior B1 passed receipt SHA256 is
`67e8d35217236217f2546a23063fc8c2601e8907fb957d0b1da1df0b04a15297`.
Its original owner was retired. All 29 generated profile files were backed up and
hash-verified before use. The final a048 archive (SHA256
`2db6a735b62bcfb05fdc5d6c01c59f49c2259a9ebee22b9f23f60a2bc05527ac`)
was independently extracted into `Relocated Organizer`, including a space in the
new path. All 4515 extracted files and all 769 application source pins remain
unchanged; no application/package/runtime was edited or rebuilt.

The first managed-sandbox native run read the saved fields and closed, but failed
with a required-ExifTool prompt. It remains **unaccepted**. Direct read-only `-ver`
checks of both original and relocated tools (same executable SHA256) fail Windows
process creation with error 623 in that context; both exit 0 with ExifTool 13.59
on the intended host. This comparison justifies one host run, with the same
Python audit restrictions. The precise lower-level cause is not independently
traced; no security/environment setting, dependency, or product code was changed.
Host queries also emit Perl locale-fallback warnings; version success does not
qualify metadata writes, Unicode-write behavior or arbitrary execution contexts.

The actual host run reopens the same profile from the relocated interpreter,
preserves status/version/theme/active-library/library-profile values, repeats no
onboarding, and closes normally. Original jobs and Qt pool drain to zero and the
original process retires. Settings SHA256 remains byte-identical:
`1f3ec17bc9aa92f0e9e408948579db0023a8b5f71ad2253abb17321cc7a3bfe6`.
The backup and profile pre/post file manifests remain available; no restoration
was needed. This is a generated-profile recovery artifact, not user-data rollback
proof or permission to manipulate a live profile.

The inspected native dark Library dashboard presents Choose Libraries as its
primary next action and states that no library is included; missing storage
locations have explicit consequences. Returning without a wizard is the intended
skipped-setup branch. A separately labelled initial Preparing Dataset task is
visible with elapsed 0; this does not demonstrate a stall or full background
completion. Scope is 1920x1060 logical at DPR 2 after work-area clamp. Full
first-library, advanced/keyboard, delayed/error and other-scale review stays
partial; component JUnit and actual native JSON are labelled separately.

An audit callback records permitted process **attempts**, before successful
creation/results. Do not infer tool availability from the old query counters.
Source inspection also shows fresh mode can accept title readiness without
requiring its deferred onboarding branch. `QAHAR-05` owns the narrow observation/
receipt correction and actual fresh host check; Skip for Now remains a legitimate
incomplete-setup route. No fresh negative native run is claimed by this finding.

Evidence: `.tmp/hourly-suite04b3-20261025-1051`, especially `PROFILE_BEFORE.json`,
`PROFILE_AFTER.json`, `EXTRACTION.json`, context comparison records,
`MANAGED_RUN_DISPOSITION.json`, `probe-intended-host/RESULT.json`, focused JUnit,
visual findings/review and evaluation. B3 is complete at this bounded host level.
No production installation, user-data access, binary release or GitHub push.
After QAHAR-05, return to B's exact public-source qualification and remaining
recovery-scope disposition; retain this package instead of rebuilding it unchanged.

## QAHAR-05 fresh branch observation — 2026-10-25

Fresh mode now waits for the actual OnboardingDialog and visible Skip for Now
action, and requires its saved `skipped` status before Close/acceptance. A title-
ready record without the declared branch fails. Skip remains a valid incomplete-
setup route: `startup_outcome` is `setup_skipped`, required-component readiness is
`not_assessed`, and process counters are explicitly permitted attempts rather than
execution results. Existing reopen and legacy receipt boundaries are retained.

Thirty-two focused guard/oracle tests pass. One actual fresh host run reused the
same relocated a048 archive, observed onboarding, clicked its visible Skip,
read back saved skipped status and closed normally with zero original jobs/Qt
workers. Application inputs and package bytes are unchanged. There was no repair,
installation, library scan or model execution. The process retired normally.

The inspected native onboarding and returned Setup captures retain the prior
hierarchy, readable consequences and resumable guided-setup action. The source
logic changed only the observation gate; no product UI was changed. Full
first-library, advanced/keyboard, deliberately delayed and other-scale states
remain untested, and the full journey review stays incomplete. Native JSON and
focused component JUnit remain separately labelled.

Evidence: `.tmp/hourly-qahar05-20261025-1143`, especially `probe/RESULT.json`,
focused JUnit, source/package identity checks, review and evaluation. No new
independent gap was found. The next bounded item is `SUITE-04B4`: qualify the exact
allowlisted current source export, then push only if its publication checks pass.
No private checkout push, binary release or source-only full-feature claim.

## SUITE-04B4 exact source publication and parent disposition — 2026-10-25

The stock default-free component-source export pins all 769 final a048 packaged
application files byte-for-byte. Its 820 explicit input files yield 824 inventoried
files including stock export metadata. The first retained export fails one test
because the direct-source launcher is not a packaged-module input; 71 pass.
The next export explicitly includes that supporting launcher, without modifying
the package. Final notice review adds a source-scope companion explanation rather
than leaving a dangling SOURCE_DELIVERY link. The final export compiles all 780
Python files and passes 72 focused source tests from its own directory with an
external synthetic profile; no private code or PYTHONPATH fallback is used.
Pytest reports one harmless cache_dir option warning because cacheprovider is
deliberately disabled. Test output remains outside the exported tree.

Inventory/privacy checks and all 824 staged blob byte comparisons pass. The raw
Git whitespace check retains inherited exact-source/upstream warnings, including
Manager CRCRLF lines and upstream license spacing. They are not a clean check;
no application or upstream text was normalized for publication. Newly generated
source-scope documents have no whitespace findings. Full warning evidence is
retained. No new independent product defect was established by this export.

Public commit [78910223004405ec98e11a1cf74f9045fdace1af](https://github.com/DigitalSteel/CollectiGen/commit/78910223004405ec98e11a1cf74f9045fdace1af)
is pushed/read back on `codex/organizer-048-qualified-source-20261025` in the
verified DigitalSteel/CollectiGen repository. Its public-source.json SHA256 is
`710e070ed0c9bd5d112955c45784caba563c0002434b9f065da893076ed85c71`.
GitHub reports zero combined statuses, check runs and Actions runs for this exact
commit. This is absence of CI evidence, not CI success. The default branch is
unchanged; no tag, binary release or private history is published.

README, SOURCE_REQUIREMENTS and SOURCE_DELIVERY explicitly separate this source
checkpoint from a runnable distribution or complete binary corresponding-source
companion. Sixteen approved package inputs, including defaults/catalog resources
and the prerequisite executable, are omitted with hash/size identities; runtime
binaries are omitted with their pins/lock requirements. Existing notice summaries
refer to separately conveyed package/runtime inputs. No missing companion is
silently treated as supplied or admitted for a new release.

B's original recovery boundary requires verified recovery before intended local
deployment. This run reuses isolated generated targets, exact immutable archive
`2db6a735b62bcfb05fdc5d6c01c59f49c2259a9ebee22b9f23f60a2bc05527ac`,
verified 4515-member extraction and the 29-file pre-reopen profile backup. No
production deployment or user-data mutation occurred; production rollback and
actual runtime repair are not qualified. The missing-tool refusal is qualified,
not a successful repair. Together with A, B1/B2, B3 and QAHAR-05, this satisfies
the selected startup/Close, saved-state, relocation, dependency-error, package
identity and original cleanup boundary. SUITE-04B and SUITE-04 are complete only
at that scope. Full first-library journey, metadata writes, advanced/DPI states,
model/hardware execution, real repair and user acceptance remain separate.

Product fit: make one reproducible Organizer entry checkpoint using existing
export, runtime, profile and acceptance services, preserving private-data and
recovery boundaries. No app version bump: application bytes stay at Organizer
0.4.8-alpha.1; this is source qualification, not a new runnable checkpoint.
Evidence: `.tmp/hourly-suite04b4-20261025-1213`, especially final revision3 export,
QUALIFICATION.json, JUnit, STAGING.json and retained failure/whitespace records.
Next narrow action: SUITE-05 planning for one actual catalog transaction owner.
