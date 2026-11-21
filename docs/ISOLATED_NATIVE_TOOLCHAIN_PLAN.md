# SUITE-06D2C: isolated offline native toolchain

Plan complete, 2026-10-26. **No environment was created or installed.** This
prepares repeatable native build admission while preserving the existing project
and retained build environments. It reuses stock venv, pip and the existing
`admit_current_toolchain` guard; it introduces no package-copying installer.

## Frozen inputs and authority

[Exact input receipt](patches/SUITE-06D2C-plan.json) records ten local wheel
archives, byte lengths, SHA256 values, tags, interpreter and driver identities.
Fresh inspection found all ten archives. Their versions match the declared
toolchain, and all eight active Requires-Dist edges close under Windows AMD64
CPython 3.14.7 with no extras. This is metadata evidence, not execution evidence.
The nine existing installed versions still match; Pillow remains absent there.

The retained interpreter launcher matches the declared 255200-byte SHA256
9b7bffc26240463c965a2a2a5fada1d8e741c21c25cd2e977728c339b82d9977.
Its base executable is C:\Python314\python.exe, separately pinned in the receipt.
Pillow's previously approved cache is unchanged at 7237707 bytes, SHA256
fdafc9cce40277e0f7a0feabce0ee50dd2fa1800f3b38015e51296b5e814048d.
No additional download is needed or authorized by this plan.

Evidence is retained under .tmp/suite06d2c-plan-20261026-2335:
OBSERVED_NATIVE.json, INTERPRETER.json, OFFLINE_INPUTS.json and
offline-requirements.txt. The lock uses exact local file URLs and one hash per
wheel; its SHA256 is
4e89e6e7c2d6c30ebf2cce617bf7a09c035c1e92d4e7bae9e07778915bb7ad3d.
Project pip 26.2.1 advertises stock --python support for a pip-free target.

**Separate authority is required to create and install into the target.** The
human's earlier Pillow approval covers caching/hash verification only. D2C1 owns
the following implementation after that authorization. Neither retained nor
project environments may be modified. No production activation or build is
included in this admission step.

## Exact implementation boundary

Fresh target:
D:\CollectiGen-Dev\.tmp\release-work\encyclopedia-toolchain-d2c-20261026-1\venv.
Its enclosing encyclopedia-toolchain-d2c-20261026-1 directory is absent at planning.
Fail closed if it exists, if any ancestor is a reparse point, or if the resolved
target leaves the named workspace boundary. Never reuse a preexisting environment.

Before writing, rehash the receipt, lock, ten archives, retained/base interpreter,
project interpreter and pip driver sources. Recheck versions, architecture, tags,
dependency closure and installed metadata. Retain a before inventory and hashes
of both existing environments outside the target. Refuse drift; do not repin to
silence a failure. Record command arguments, exit codes and output in the evidence
directory. Establish owned target custody only after the absence/path checks.

Planned stock commands, **not executed** (PowerShell, workspace cwd):

```powershell
$native = 'C:\Users\digit\Documents\Codex\2026-10-05\task-5\windows-native-build-acquisition-alpha1\isolated-build-env\Scripts\python.exe'
$target = 'D:\CollectiGen-Dev\.tmp\release-work\encyclopedia-toolchain-d2c-20261026-1\venv'
$lock = 'D:\CollectiGen-Dev\.tmp\suite06d2c-plan-20261026-2335\offline-requirements.txt'
& $native -I -B -m venv --copies --without-pip $target
# Stop unless creation passed and target launcher hash/size match the declared interpreter.
& 'D:\CollectiGen-Dev\.venv\Scripts\python.exe' -I -B -m pip --isolated --python "$target\Scripts\python.exe" install --no-index --only-binary=:all: --require-hashes --no-deps --no-cache-dir --no-compile --disable-pip-version-check -r $lock
# Stop on any failure. No automatic retry, alternate index, bootstrap or dependency fallback.
```

Direct file URLs avoid wheelhouse candidate selection. --no-deps is justified
only by the frozen complete ten-wheel dependency closure; do not omit Pillow.
No ensurepip download, custom copying of site-packages, .pth borrowing, global
installation or PYTHONPATH bridging is allowed.

## Admission, refusal and recovery acceptance

After creation, verify sys.executable, sys.prefix, base prefix, version, bitness,
and the launcher SHA/size before installing anything. If --copies yields a
different launcher, retain failure and stop; no changing TOOLCHAIN.json to pass.
After install, require ten exact versions and unique metadata origins inside the
new environment; require no unexpected distributions, pip check success through
the same external driver, and import/freezer version smoke under the new Python.
Run the accepted public ae0950ea0393fc71ef4498682f1f9422fa6289b1 owner's
tools/encyclopedia_build/recipe_support.py::admit_current_toolchain against the
pinned D1 TOOLCHAIN.json/config. Pin the owner and inputs before invocation;
this guard checks the actual interpreter and installed distributions. Retain its
exact result. Source membership verification is a separate gate and cannot
substitute for this result or actual freezer execution.

Focused refusal checks must prove: preexisting/redirected/outside target denied
before writes; changed wheel or lock denied before installation; failed create,
install or actual guard prevents any build handoff; no network fallback occurs.
Use synthetic temporary paths for negative cases, never mutate a valid retained
wheel or existing environment. Verify the retained and project before/after
inventories are unchanged, apart from explicitly explained read-only evidence.

Recovery is limited to the newly owned encyclopedia-toolchain-d2c-20261026-1
directory after confirming its resolved absolute path, custody marker and absence
of reparse points. Preserve logs, inventories and failures outside it first.
Use native PowerShell -LiteralPath removal only for that verified owned target;
never remove shared release-work, an existing environment or cached wheels.
Exercise cleanup on a synthetic owned directory and prove sibling sentinels
survive. An uncertain ownership/path state is a hold, not permission to delete.

## Remaining admission boundaries

D2C1 is the next narrow implementation, pending separate target create/install
authority. It ends with actual guard/refusal/recovery evidence, not a product
release. Refresh fourteen stale runtime-source pins before a later actual build.
Actual root/profile/archive/CDN/rollback custody, freezer execution and visible,
saved-state, startup/Close, recovery and packaged qualification remain open.
C remains NOT_ADMITTED. This documentation-only plan needs no application tests,
application version increment or public-source push.

## D2C1 execution checkpoint — 2026-10-26 America/New_York

The human subsequently authorized this exact isolated offline installation.
[D2C1 admission receipt](patches/SUITE-06D2C1-toolchain-admission.json) supersedes
the pending-execution statements above as historical planning state. The named
fresh environment now exists with the declared interpreter and exactly ten
declared distributions, all originating inside that environment. Stock pip check,
the accepted source owner's actual toolchain guard, imports, a synthetic Pillow
save/read round-trip and PyInstaller version smoke pass. No freezer build ran.

Four actual stock-guard drift refusals, nine scoped preflight/failure-stop cases
and five guarded recovery refusals pass. Synthetic cleanup removed only its owned
directory and preserved its sibling sentinel. The real admitted environment is
retained. Before/after hashes match for 29 retained-environment and 439 project
files: interpreter/config, installed distribution metadata/RECORD/INSTALLER/
direct_url and project pip Python sources. This is scoped evidence, not an
all-package-byte or bytecode inventory.

Failures remain under .tmp/suite06d2c1-approved. Initial preflight caught generated
CRLF lock bytes before creation; the exact originally pinned LF bytes were
restored without repinning. A sandbox junction-creation denial was resolved by
narrow escalation for the synthetic redirect test; the junction was removed
afterward and its destination preserved. Windows PowerShell refused a -File test
invocation under its execution policy; the same guarded native commands passed
via -Command without changing any policy. Pip installation exited zero with
temporary-directory cleanup warnings. Those sandbox temporary leftovers were not
inspected/deleted, and installation was not repeated to conceal the warnings.

No new downloads, retained/project installation, app launch, UI acceptance,
product saved-state/recovery qualification, deployment, signing or public push
occurred. C remains NOT_ADMITTED. Next narrow planning boundary is SUITE-06D2B2T:
select the actual producer runtime and authoritative timezone source. This
approval grants no additional acquisition or installation. Fourteen final source
pins and actual profile/artifact/rollback/build/native/package gates remain open.
