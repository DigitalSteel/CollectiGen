# Qualification profile/preflight — C3A1H

Implementation and offline checks complete, 2026-10-27. **All nine frozen G check
groups pass. Native execution stays disabled.** The retained native fixtures and
shared Windows caches were not changed or used by this work.

## Implemented candidate and scope

The new qualification directory is
`.tmp/suite06-c3a1h-profile-20261027-1`. Its profile_preflight.py builds an explicit
environment from the pinned baseline, derives SystemDrive from the independently
queried system Windows directory, compares SystemRoot/WINDIR and the existing
system PATH/COMSPEC controls, and binds all five profile variables to the proposed
fresh host. Even read-only query helpers use that new binding rather than the
settled native profile. It does not create those directories.

Stock GetSystemWindowsDirectoryW, ExpandEnvironmentStringsW and
SHGetKnownFolderPath(FOLDERID_ProgramData, KF_FLAG_DONT_VERIFY) supply path strings.
Fresh project-Python helpers avoid the one-process known-folder ambiguity found
in F. No CREATE, INIT, folder-set or registry-write API is called. Python-side
audit guards deny writes, directory mutation, registry mutation, network and
further process starts inside query helpers. This is not a native syscall
sandbox or a first-write observation mechanism.

The pure Windows path classifier rejects unresolved tokens, relative/drive-
relative paths, UNC/device paths, traversal, alternate streams, reserved names,
wildcards and trailing-dot/space aliases. It compares the expanded and queried
common root against the frozen C:\ProgramData descriptor, and uses structural
containment for Microsoft/Windows/Caches. Querying the common-root path does not
admit broad ProgramData contents access. No shared cache was opened, enumerated,
hashed, copied, decoded, backed up, restored or cleaned.

The new owned_root_profiled.py candidate is adapted from the pinned creator.
Its diff changes only the planned fresh target, explicit profile/path imports and
inputs, system-directory validation, SystemDrive entry and offline hold gate.
AST comparison reverses the two admitted preflight changes and matches the base
function. The complete original dispatch, image witness, original handle/wait,
one-shot/no-retry guards and terminal exit tail remain byte-identical.
The supervisor candidate was syntax/AST reviewed, never imported or executed.
An unconditional native-execution hold remains before the original launch path.

## Nine-group evidence

Final command: project `.venv/Scripts/python.exe -B` running the new qualification
directory's run_checks.py. **9 groups passed, 0 failures/errors, 2.192 seconds.**
Logs and results are immutable inputs pinned by
[the receipt](patches/SUITE-06D2D2C3A1H-preflight.json).

| G check group | Actual evidence |
| --- | --- |
| 1 — exact environment/pins | Exact baseline plus SystemDrive and fresh profile rebinding; ambient poison ignored; foreign system directory and unexpected environment keys refused. Interpreter and three system API DLL hashes retained. |
| 2 — missing variable | Fresh original query returns S_OK with literal %SystemDrive% path; missing drive and unresolved results refused. |
| 3 — corrected fresh query | C:\ProgramData expansion/query agree; QUERY_VALIDATED. Wrong HRESULT, expansion and known-folder results refused. No create/set API. |
| 4 — synthetic override | Synthetic ProgramData/ALLUSERSPROFILE alone do not redirect the known folder; with actual SystemDrive it resolves to real common root. Proposed synthetic common directory remains absent. |
| 5 — negative paths | 24 negative cases plus a valid case-insensitive cache descendant: tokens, relative/drive-relative, UNC/device, traversal, alternate streams, reserved names, wildcards, wrong common root, sibling and prefix-collision paths. |
| 6 — authority split | Missing common-cache, native/metadata/download/install authority and fresh host stay held. Even synthetic all-true inputs cannot enable launch in H. Unknown/non-boolean authority values refused. Both helper environments bind fresh profile paths. |
| 7 — base lifecycle | Exact original tail plus preflight AST comparison; hard native hold present. No supervisor execution used as a regression test. |
| 8 — preservation | Full 655-file settled host and 80-file subject/control readback before/after; retained launcher/profile/receipt pins and directory sets unchanged. Fresh target remains absent. |
| 9 — no side-effect upgrade | Only project-Python stock query helpers and pure classifier checks started. No Qt/archived app or observer imported/launched. Query audit guards and API flags retained; no native preparation, cache operations or registry changes. |

The first nine-group run passed before self-review added reserved-name/alias
coverage. A second passed that refinement; the final run also qualifies fresh
profile rebinding for query helpers. Earlier query results/logs remain retained
and are not substituted for final-source evidence. No unexplained same-input
failure/pass retry occurred. New checks were run because the candidate changed.

## Readiness and remaining gates

The measured offline result contains these distinct levels:

- QUERY_VALIDATED
- COMMON_SCOPE_NOT_ADMITTED
- NATIVE_AUTHORITY_NOT_ADMITTED
- FRESH_HOST_NOT_PREPARED
- NATIVE_NOT_EXECUTED

Both launch_ready and native_execution_enabled are false. The candidate cannot
turn the previous single-trial approval into new shared-cache, acquisition,
installation or native-launch authority. The [G common-cache proposal](NATIVE_WINDOWS_PROFILE_CORRECTION_PLAN.md)
still requires a future exact trial decision. Pure path readiness is not runtime
confinement, actual cache-write evidence, catalog refusal or G6 qualification.

The proposed native target remains absent:
`D:/CollectiGen-Dev/.tmp/release-work/suite06d2d2c3a-profile-qualified-native-20261027-1`.
The old settled host and retired failed fixture are not retry targets. No source
subject/control was recovered or selected, and no profile, settings or owner
record in either retained native host was edited.

**Next C3A1I: prepare only the fresh original-host static inputs under the planned
target.** Reuse E's stock signature/staging/manifest owners and independent
archives, with exclusive/reparse-safe fresh-target checks and the exact H profile
specification. Verify original Root201/Reader208 bytes, original metadata/trust,
absent Root/Data/Apps/State and empty fresh profile directories. Pin static
candidate/profile/closure and actual QUERY_VALIDATED plus remaining holds.
Do not execute the supervisor, seed installed context/cache/Apps, launch native
code, download or access shared caches. C3A then separately owns any native trial
decision and its common-cache consequences. This result authorizes none of them.

## Review and product fit

Reviewed the candidate/helper diff and the frozen check boundaries. The affected
direct consumer is the future qualification creator; product runtime, services,
UI and dependencies did not change. No version bump, packaging/full-suite/CI
claim, public-source export or push applies. Documentation structural checks,
pin readback and owned diff checks accompany the actual offline result; no
product UI journey was exercised. Product fit: qualify normal Windows path
resolution while keeping original lifecycle, cache privacy and catalog authority
distinct from launch readiness. No further native trial was started.
