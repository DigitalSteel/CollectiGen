# Native profile-path diagnosis — C3A1F

Evaluate complete, 2026-10-27. **The bounded launch profile omits SystemDrive,
which this Windows configuration needs to expand its ProgramData known folder.**
Fresh project-Python API probes reproduce the literal path seen during C3A's
stopped native trial. The precise original cache-writing process/call remains
unattributed: no native write-event trace was captured. No application fix or
new trial was performed.

## Retained evidence and machine contract

The [stopped trial](NATIVE_REFUSAL_TRIAL_RESULT.md) and its pinned PREFLIGHT.json
contain the actual child environment. It defines SystemRoot/WINDIR, system PATH,
COMSPEC, frozen/Qt controls and five synthetic profile directories, but omits
SystemDrive, ProgramData and ALLUSERSPROFILE. The creator constructs that explicit
environment without inheritance. The actual Root working directory was the
owned native Root. No archived application path inspected for this item names
SystemDrive or ProgramData directly; this absence does not cover all bundled
native/Windows libraries and is not a writer exclusion proof.

A read-only query of
`HKLM/SOFTWARE/Microsoft/Windows NT/CurrentVersion/ProfileList`, value ProgramData,
returns REG_EXPAND_SZ `%SystemDrive%\ProgramData`. Microsoft's
[ExpandEnvironmentStringsW contract](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-expandenvironmentstringsw)
states that undefined variables remain unexpanded. Windows documents
[ProgramData as a common known folder](https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid),
not an application-private profile directory.

## Discriminating stock API results

Four fresh project-Python helper processes used the exact retained environment,
changing only the named inputs below. Each called ExpandEnvironmentStringsW and
SHGetKnownFolderPath(FOLDERID_ProgramData) with KF_FLAG_DONT_VERIFY. No Qt or
archived application code was imported; no observer, directory-create, folder-set,
registry-write or native trial was started. Returned paths were inspected as
strings, not opened or enumerated. Helpers ran in the new diagnostic directory,
not a native fixture. Environment changes were private to these processes.

| Added inputs | Expanded registry template | Fresh known-folder API result |
| --- | --- | --- |
| None: original bounded profile | `%SystemDrive%\ProgramData` | `%SystemDrive%\ProgramData` |
| ProgramData = synthetic proposed-common-data path | `%SystemDrive%\ProgramData` | `%SystemDrive%\ProgramData` |
| SystemDrive = actual system drive C: | `C:\ProgramData` | `C:\ProgramData` |
| SystemDrive = C:, ProgramData and ALLUSERSPROFILE = synthetic path | `C:\ProgramData` | `C:\ProgramData` |

All queries returned S_OK. A success HRESULT alone therefore does not establish
an absolute or admitted path. The synthetic proposed-common-data path was never
created. The probe uses the documented
[query API](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shgetknownfolderpath)
and [non-verifying flag](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/ne-shlobj_core-known_folder_flag),
without CREATE or INIT.

The first experiment reused one process while changing its environment; the
known-folder result stayed at its first value. That sequential result is retained
but is not valid cross-case isolation. Fresh processes remove that ambiguity and
produce the matrix above. No repeated native or UI trial was needed.

## Diagnosis and limits

The confirmed harness gap is a missing core Windows expansion input, not proof
that Qt or Reader fabricated a literal folder name. The original environment can
make the standard known-folder API return a relative literal path. Interpreting
that relative path beneath the original Root working directory yields the prefix
seen in the retained ProgramData/Microsoft/Windows/Caches subtree. This is a
supported mechanism consistent with the finding, not a captured historical write
stack or identification of the writer. The API probes did not create the cache.

Adding ProgramData/ALLUSERSPROFILE alone does not redirect this machine's common
known folder. Adding SystemDrive removes the literal token but points at real
shared C:\ProgramData. It would silently expand the previously owned-path-only
trial's scope if treated as a complete containment fix. Do not fake SystemDrive,
change machine/user registry, move known folders, inject a picker, inherit the
whole ambient environment, or patch production Reader to hide a harness defect.
No observed result qualifies Windows known-folder redirection by environment.

## Smallest correction and next bounded item

**C3A1G — Plan the explicit Windows system-path profile correction/admission.**
Use the actual drive of the verified Windows system directory as the explicit
SystemDrive value; preserve bounded environment construction and original
native ownership. Specify a preflight that rejects unresolved percent tokens,
non-absolute results and unadmitted common-folder results, even on S_OK. Reuse
the stock read-only Windows queries and fresh-process checks rather than custom
folder redirection. Changes belong to the qualification launcher/profile only,
not application runtime, catalog services or the settled native host.

The planning deliverable must state whether ordinary common Windows cache access
is admitted for a future trial and its privacy/write boundaries, or name a
supported independently qualified stock isolation alternative if owned-path-only
scope is retained. Do not invent a new sandbox or observer. Common-folder path
queries do not authorize reading shared cache contents or capturing unrelated
processes. No native retry follows automatically from planning or from adding
SystemDrive; the settled fixture remains evidence, not a pristine launch target.

Exit criteria for a later implementation child: exact environment diff, source/
interpreter and profile pins, pure expansion/query checks for missing variable,
absolute and foreign/common paths, no inheritance/registry mutation, explicit
scope decision and unchanged retained fixture manifests. Package/native Close,
actual cache writes, pending refusal and G6 first-write qualification require
their own admitted execution evidence. This evaluation does not pass them.

## Verification and preservation

Codex restart verified as version 26.1023.50603/build 22391, up to date. The
overlapping roadmap owner was idle. All 26 retained trial evidence pins matched.
Complete readback before and after the API comparisons verifies all 655 settled
host files and 80 subject/control branch files unchanged. No native fixture,
catalog, profile, settings, owner receipt or failed historical fixture was changed.
Only diagnostic scripts/results outside the fixtures and this documentation were
written. No application version, build, release, public push or UI acceptance is
claimed. [The receipt](patches/SUITE-06D2D2C3A1F-diagnosis.json) pins the exact
probe source/results and source evidence. Product fit: qualify ordinary Windows
entry behavior without hiding path authority changes or weakening recovery and
catalog-safety criteria.
