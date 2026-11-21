# Windows profile correction and common-cache scope — C3A1G

Plan complete, 2026-10-27. **Implement the missing SystemDrive input and a stock
read-only path preflight in the qualification launcher. Propose explicit ordinary
Windows common-cache access for a future admitted trial. No native execution or
shared-cache access is authorized or performed by this plan.**

## Frozen evidence and reuse decision

[C3A1F](NATIVE_PROFILE_PATH_DIAGNOSIS.md) reproduces the gap with four fresh
project-Python Win32 queries. The actual C3A environment omits SystemDrive.
The machine ProgramData registry template is `%SystemDrive%\ProgramData`.
The original environment returns that relative literal path on S_OK; an explicit
actual SystemDrive resolves it to C:\ProgramData. Setting synthetic ProgramData
and ALLUSERSPROFILE does not redirect that known-folder result. The original
cache writer is still unproven. Retained trial manifests identify three cache
files under the literal subtree; their names are not an exhaustive future
Windows-cache allowlist.

Reuse the exact original creator/preflight pattern, bounded environment, native
ownership and C3A1F's fresh-process stock APIs. The affected gap is in the
qualification profile, not evidence for replacing Reader's picker or changing
catalog admission. No registry redirection, invented SystemDrive, broad inherited
environment, injected transport, custom filesystem broker or new observer.
Existing environment variables alone are not a supported common-folder isolation
mechanism in the measured configuration.

## Exact proposed profile change

Create a new qualification candidate under
`.tmp/suite06-c3a1h-profile-20261027-1`; do not overwrite any retained launcher,
profile, evidence or native host. The base is the exact pinned
`.tmp/suite06-c3a-execution-admission-20261027/owned_root_ready.py`.
Only the proposed fresh target binding, explicit SystemDrive, read-only path
preflight and truthful readiness/hold output belong to the implementation child.
Original image witness, original process handle, no-argument Root, no retry,
no kill, original context/custody and terminal/drain semantics stay intact.

Proposed environment delta (a specification, not applied code):

```diff
 system = verified_absolute_windows_system_directory
 env = {existing explicit system/profile/runtime entries}
+env['SystemDrive'] = system.drive
```

On the measured machine the explicit value is C:. Resolve the system Windows
directory with stock GetSystemWindowsDirectoryW; compare it with the pinned expected
SystemRoot/WINDIR values and refuse disagreement. Derive the drive from that
verified Windows directory, not the project drive D:, current directory, an inherited
SystemDrive string or a hardcoded C:. Reject UNC, relative, token-bearing or
non-drive-qualified system roots before using their drive. Bind the system
directory/API library identities and interpreter in the implementation receipt.

Preserve SystemRoot, WINDIR, COMSPEC, bounded system PATH, frozen-runtime reset,
Windows Qt and fresh target-local APPDATA/LOCALAPPDATA/USERPROFILE/TEMP/TMP.
Do not add synthetic ProgramData/ALLUSERSPROFILE overrides: F showed they do not
redirect the common folder. Do not inherit unrelated Python, Qt, _PYI_, PATH,
proxy, profile or credential environment entries. This is a tested subset for
the immediate boundary, not proof that every Windows component needs no other
core variable; any additional need must have discriminating evidence.

The proposed later fresh native target is
`D:/CollectiGen-Dev/.tmp/release-work/suite06d2d2c3a-profile-qualified-native-20261027-1`.
This plan neither creates nor reserves it on disk. Before future preparation,
recheck absence, exclusive ownership, reparse ancestors and non-overlap. If it
already exists, stop rather than reuse/clean it. The settled `fresh-native-...-2`
and retired failed host remain unchanged evidence. The exact existing D subject
and recovered control remain the catalog inputs, subject to full pin readback.

## Common-cache scope decision

**Recommended scope for later explicit trial admission:** permit ordinary Windows
runtime/shell routines invoked by the exact approved Root/Reader/custody route
to use the machine's resolved ProgramData/Microsoft/Windows/Caches subtree.
For this machine that is `C:\ProgramData\Microsoft\Windows\Caches`. This is an
explicit common OS side-effect scope, not a private redirected fixture directory.
The user currently authorized planning only; the recommendation is not present
authority to run those processes or touch that subtree.

| Boundary | Proposed permitted behavior | Excluded behavior and evidence limit |
| --- | --- | --- |
| Path discovery | Read-only system-directory, expansion and ProgramData known-folder queries; inspect returned strings only. | No cache enumeration, payload read/hash/copy or implicit directory creation. Query S_OK is not admission. |
| Native fixture | Original enrollment/profile/settings/owner/cache/install writes only in a separately verified fresh host; exact approved package/metadata route. | No changes to either retained host or subject/control fixtures by this planning/implementation child. |
| Common OS cache | Incidental shell/runtime read/write/cache maintenance within the resolved Windows/Caches subtree during a separately admitted exact trial. | No agent-driven cache operations, broad ProgramData access, cleanup, backup/restore, database decoding or unrelated-process observation. |
| Catalog | Future single visible pending-subject admission/refusal attempt; exact byte/receipt readback. | No subject recovery, import/edit/defaults, real library or Local Only access. Current plan launches no catalog route. |
| Recovery | Original visible Cancel/Close, retained creator and original retirement/drain evidence. | No force stop or automatic retry; new process recovery needs its own exact authority. Never roll shared cache back by overwriting it. |

Common caches are shared, mutable and not transactionally recoverable by this
qualification runner. Do not snapshot or restore them: that risks another
process's work and exceeds scope. Exact future filenames and writer identities
are not qualified by the three retained synthetic files. Do not inspect shared
cache contents to discover whether they encode private names or other user data.
If a path or required side effect outside the proposed scope becomes apparent,
hold dependent actions and record the exact additional requirement.

This scope declaration and path preflight do not enforce a filesystem sandbox or
prove a complete runtime write set. Existing G6 remains unqualified. The narrower
refusal observed/final catalog bytes unchanged result remains distinct from
first-write safety and a usable rollback pair. If owned-path-only execution is
required instead, this plan offers **no qualified redirect/isolation alternative**;
keep native execution held rather than inventing a sandbox or silently pointing
SystemDrive at a fake drive. Broader stock isolation qualification would require
a separately selected scope, not an automatic extension of H.

## Read-only preflight contract

Run each environment case in a fresh project-Python query helper, before any
archived process. Use existing ExpandEnvironmentStringsW and
SHGetKnownFolderPath(FOLDERID_ProgramData, KF_FLAG_DONT_VERIFY). Do not pass
CREATE, INIT, SET or redirect the registry; do not call Qt or enumerate returned
folders. Free API-owned memory and retain HRESULT, raw strings and exact profile
identity. Microsoft's [expansion contract](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-expandenvironmentstringsw),
[known-folder API](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shgetknownfolderpath)
and [flag definitions](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/ne-shlobj_core-known_folder_flag)
and [system Windows directory query](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemwindowsdirectoryw) are the stock contract references; reuse F's already-read evidence.

Reject unresolved percent tokens, relative or drive-relative paths, UNC/device
paths, traversal and malformed drives even when HRESULT is S_OK. Compare raw
expansion and fresh known-folder results with the independently admitted machine
common-root descriptor; fail closed on mismatch. Derive Windows/Caches below
that common root using structural Windows path containment, not text-prefix
matching. Treat the common root as query-only; do not thereby admit its siblings
or the entire ProgramData tree for reads/writes. A machine whose registered common
root differs from this frozen descriptor needs a new explicit descriptor/scope
review; never create or repair its directory to make the check pass.

Return separate levels: QUERY_VALIDATED, COMMON_SCOPE_NOT_ADMITTED, FRESH_HOST_NOT
PREPARED and NATIVE_NOT_EXECUTED. Passing path checks without trial authority or
fresh original host readiness must not emit LAUNCH_READY. Preserve the original
owner's signature/image/pristine-layout gates; this profile gate supplements them.

## Change-to-check map and acceptance for H

Single-owner implementation: new disposable qualification profile/preflight
candidate and focused checks in the new H helper directory, plus plan/result
receipts and owned roadmap hunks. Direct consumer is the future original Root
creator. No product source, service contract, dependencies or shared UI change.
No public-source export or application version increment is needed for this
private qualification adapter. Any new durable tooling/entry point must be
separately justified and mapped; this plan does not require one.

| Check | Required result |
| --- | --- |
| Exact environment diff and pin | Actual drive from verified Windows directory; all retained entries preserved, no ambient inheritance. Pin base/candidate, interpreter and system API inputs. |
| Original missing-variable case | Fresh query reproduces literal/relative path and the classifier refuses it despite S_OK. |
| Corrected fresh-process case | Expansion and fresh known-folder query agree on the admitted absolute common root. No folder creation or contents read. |
| Synthetic ProgramData override | Remains insufficient to claim known-folder redirection; refusal/hold is explicit. |
| Pure negative-path cases | Unresolved token, relative, drive-relative C:foo, UNC/device, traversal, wrong drive/common root and sibling/prefix-collision paths fail. |
| Authority split | Correct common path with no common-cache trial admission returns hold; metadata/native/download/installation authority is not manufactured. |
| Base lifecycle regression | AST/diff review preserves original creator, image witness, mode/one-shot guards and no-kill semantics. Do not run the supervisor to prove equivalence. |
| Source/evidence preservation | Read back all 655 retained host and 80 branch files before/after the checks; original receipts and both retained launchers/profiles remain identical. Excluded historical fixture is never read. |
| No side-effect upgrade | Tests start only stock query helpers and pure classifier cases; no archived app, Qt, observer, native preparation, shared-cache operations or registry writes. |

H exits with an exact pinned profile/preflight candidate, meaningful positive/
refusal checks and an honest remaining-gate ledger. It does not create the next
native host, download/install, exercise native UI or pass G6/G9/G10. After H,
C3A separately handles fresh original-host preparation and exact trial admission,
including the proposed common-cache consequence. Old single-attempt approval
does not silently authorize another invocation with changed shared-write scope.
No manual testing request is needed to finish H's independent offline checks.

## Planning verification and product fit

Planning reuses F's frozen experimental results instead of rerunning APIs or
application tests. Validate exact source/evidence pins, the proposed descriptor/
check coverage, unique roadmap IDs/dependencies/status, links and owned diff.
There is no application/UI/packaging check trigger in this documentation-only
step. The accepted proposal and unresolved execution authority are distinct.
Product fit: restore normal Windows path expansion through stock APIs while
keeping common OS cache consequences, catalog authority and recovery evidence
explicit. Native fixtures remain untouched; no trial or source patch occurred.
