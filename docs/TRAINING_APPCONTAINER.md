# Windows restricted training-process foundation

## Scope and product fit

**Current product direction, clarified by the user on 2026-09-08:** processing
stays local while normal internet access supports setup and user-chosen work.
The [accepted local-processing contract](#accepted-local-processing-contract)
supersedes mandatory network isolation as a product admission gate. The restricted
policies below remain historical/internal experiments with their original
evidence, authorization and exact-cleanup requirements; do not adopt their
firewall or zero-network controls for ordinary managed training.

This internal TRN-04 foundation prepares offline training by reusing the shared
process owner, GPU coordination, bounded verification, opaque logs and recovery.
It preserves Image Knowledge, installed resources, source bytes and the user's
resource, automation and launch choices. It adds no application training entry
point and does not change adapter admission or offline-readiness flags.

The versioned policy is `windows-appcontainer-zero-capabilities-v1`. Its evidence
covers generated fixtures and an explicitly supplied public Python runtime on
Windows. The generated component-loading integration below extends that finite
evidence; learned components and complete offline behavior retain separate gates.

## Creation and permission boundaries

`AppContainerWorkspace` creates an unused local directory and its runtime,
input and run directories exclusively. An existing directory cannot be adopted.
The controller populates only this new staging area with authorized software and
generated inputs. The internal profile API refuses replaced workspace identities,
plans outside its run root, redirected paths and hard-linked staging files.
The recursive ACL precheck defaults to 20,000 entries; explicitly inventoried
staging may supply a bound up to 200,000. The ACL walk itself does not replace
the separate complete software inventories or byte-copy checks.

A unique per-run Windows AppContainer profile is created with **zero
capabilities**. Creating this profile changes per-user OS storage and registry
state. It is not a memory-only sandbox. Existing profiles are never adopted;
no firewall rules, loopback exemptions, installed-runtime permissions or library
permissions are changed. Only newly owned staging receives inherited read/execute
access. The owned process work directory receives writable access and a low
mandatory integrity label. ACL read-back checks every ACE; directory identities
are checked again. The controller and SYSTEM retain access.

Creation uses the documented `SECURITY_CAPABILITIES` process attribute alongside
the existing atomic Job Object assignment and explicit standard-handle list.
No connected socket or privileged broker handle is supplied. The parent checks
the suspended root token for the exact profile SID, zero capabilities and low
integrity, then checks it again before resuming. A mismatch stops the owned tree.
Ordinary descendants inherit the AppContainer token and Job membership; a bounded
observation API verifies live owned tokens on demand. This is not continuous
verification of every possible process or externally mediated operation.

Synchronous controller input-verifier helpers retain the ordinary controller
token in the same Job. They run before creation, before resume and after exit;
they are trusted controller code, not trainer payload. The AppContainer does not
restrict these helpers. Existing sterile environment construction is reused;
TEMP/TMP, home and caches point to owned work directories. APPDATA and LOCALAPPDATA
point to the newly created profile's SDK-provided folder.

The relevant Windows contracts are Microsoft's
[AppContainer launch guide](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer),
[process creation attributes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute)
and [security descriptor updates](https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-setnamedsecurityinfow).
The low label uses `LABEL_SECURITY_INFORMATION`, rather than requesting a
general audit SACL update.

## Profile lifecycle and recovery

One cross-process lease covers profile creation, launch and cleanup. An in-process
owner guard also prevents cleanup between Job creation and process start, when a
Job can legitimately have zero active processes. Cleanup refuses a live owner or
active named Job. Each profile admits only one Job owner; retry requires a fresh
workspace and profile. Closing a successfully created AppContainer Job terminates any
remaining tree and observes zero active processes before releasing the profile
owner. An unobservable stop retains the owner and profile for recovery.

The exclusively written reservation identifies a random new profile name, process
owner, workspace filesystem identity and exact plan fingerprint. Copied receipts
cannot bypass the original workspace's lease. The creation receipt binds its SID and the
reservation hash. Receipts are flushed and read back. Cleanup validates the exact
caller-supplied receipt hash, schema, reservation, derived SID and stopped Job,
then writes a durable delete intent before calling the SDK. A final receipt
records successful deletion. The SDK documents that deleting an absent profile
succeeds, allowing retry after a crash or failed terminal write; see
[DeleteAppContainerProfile](https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-deleteappcontainerprofile).
Only that exact receipt-bound profile name is retried.

A terminal cleanup receipt is idempotent. Missing, torn, substituted or stale
ownership records remain held; they are never reconstructed by scanning user
profiles. If creation succeeds but its creation receipt cannot be persisted, the
reservation remains for explicit recovery review. No automatic deletion is
claimed for that ambiguous creation window. SDK cleanup success is not a claim
that the controller independently enumerated every registry key or storage file.
Owned copied runtime, inputs, logs and partial work remain available for review;
profile deletion does not delete the qualification workspace.

## Generated qualification and limits

The native gate is opt-in through `COLLECTIGEN_TEST_APPCONTAINER_RUNTIME`, naming
an explicitly authorized public Python directory. It copies that runtime into
new staging; it never grants access to or modifies the installed directory.
Run `tests/test_training_appcontainer.py` with the project interpreter. Ordinary
test runs without this input skip native profile mutation and retain the pure
validation checks. Native qualification remains required when this boundary
changes; a skipped gate is not a pass.

The generated fixture calls Winsock through ctypes, without Python audit hooks.
Four live controller endpoints provide IPv4/IPv6 TCP/UDP positive controls.
The restricted root and an ordinary child attempt the same numeric loopback
operations. The parent verifies every observed live Job member's token, confirms
the fixture root and child are among them, and checks that the listeners receive
no restricted connection or datagram. Input reads and work writes succeed;
generated read-only input writes and reads of an ungranted generated file fail.

On the qualification host, filtered TCP attempts reach the bounded two-second
timeout and UDP sends can return success without delivery. These are recorded
honestly: socket return codes or timeout alone are not proof of network denial.
Positive controls and listener observations establish only the tested finite
loopback result. They do not prove all destinations, DNS, broker-mediated traffic,
host-policy variations, malicious code, native dependency compatibility or a
whole trainer's offline behavior. No external traffic or DNS lookup is needed.

Additional generated checks cover cancellation, observer failure, token rejection
before root execution, active-owner and recovery contention, stale receipts,
hard-link refusal and a disk fault after SDK deletion but before the terminal
receipt. Evidence and exact source hashes are retained under
`.tmp/trn-04-offline/evidence-01.json`. This automated internal milestone needs no
UI/manual test or alpha build. The parent roadmap item remains open.

## Complete generated component loading

`ContainedRestrictedLoadingService` connects the existing source preflight,
software inventories, stable SDXL loader, process owner, native observation and
profile recovery. It is an internal generated-only qualification service; the
trainer preview does not consume its result or gain launch authority.

The contained staging helper copies the explicitly authorized environment and
base Python into new owned directories. Each copy verifies source handles and
bytes, destination read-back, complete membership and a fresh original inventory.
The pinned public source snapshot is checked against the preflight's exact file
sizes and hashes. Generated base and VAE tensors are streamed before restricted
execution; selected weights, tokenizer caches, images and user stores are never
inputs. Original software is neither patched nor granted permissions.

The copied base interpreter runs with `-I -S -B`, using the staged environment's
explicit site-packages path. This avoids relocating a virtual-environment
launcher or running site customization and `.pth` startup code. The existing
ACL traversal default remains 20,000 entries; this integration supplies the
explicit inventory count within an absolute 200,000-entry bound. Runtime and
component inputs receive read/execute access, and only the owned process work
directory receives write access. Native read-only open controls run before the
Python audit guard. The guard remains a supplementary defense.

After complete base loading and explicit VAE override, the same inverse layout,
dtype and 5,026 tensor-value checks must pass, along with missing-base,
missing-VAE, incompatible-layout, changed-identity and decoder-failure controls.
No forward pass, optimizer or training step runs. A bounded exclusive-file
barrier binds the request nonce, checks and parent native observation; packets
reject partial, repeated, noncanonical, linked and oversized content. The parent
observes live Job-member tokens at that boundary and retains both root checks.
The existing native protocol's `parser_ready` field names the transport phase;
for this probe it occurs after generated loading. The module-path observation
still does not measure loaded memory, manual mappings, drivers or later loads.

Completion requires all three staged-input verification receipts, a stopped
process tree, native-result binding, exact profile creation/deletion receipts,
fresh full original software checks and final source/metadata reinspection.
The final canonical report is checked against that parent-derived evidence and
read back. Interrupted copies remain owned partial work; retry uses a fresh
workspace. Active or uncertain process ownership retains the profile for the
existing recovery path. A held probe emits only fixed phase/type and audit
categories, never exception messages or selected file paths.

Passing this finite experiment sets only
`generated_model_loading_in_appcontainer_verified`. Selected learned-model
compatibility, forward passes, whole-runtime identity, complete offline behavior
and execution readiness remain false. Trusted generated loading cannot prove a
malicious interpreter's behavior or the quality of learned outputs. Earlier
finite loopback evidence remains applicable to the foundation; this loading
experiment adds no DNS, remote-destination or broker-mediated network claim.

The full generated qualification passed on 2026-09-08 in 1,387.57 seconds on the
qualification host, including fresh copies and all verification. It staged
61,832 software files and 119 generated/source input files, and observed two
restricted processes with 401 modules: 315 matched staged software inventories;
86 outside-root modules remain unverified. Both read-only controls, all loading
checks, original rechecks and profile deletion passed. The final controller also
rejects Boolean wire versions that compare equal to integers in Python; the
retained native packets were revalidated under that stricter comparison.

This fresh-copy experiment is an explicit setup/qualification operation. Future
launch integration must keep staging and inventory work outside the UI thread,
show progress/cancellation/recovery and reuse staging only with separately
qualified freshness and permission checks. The elapsed time is not a per-image
workflow benchmark or a promise of ordinary launch speed.

`tools/qualify_restricted_loading.py` reproduces the experiment without importing
the application's user-data initializer. Supply authorized public software,
an existing control directory and a new report filename. Running it creates and
deletes an owned per-user Windows AppContainer profile as described above:

```powershell
& .\.venv\Scripts\python.exe tools\qualify_restricted_loading.py --source D:\Tools\kohya_ss\sd-scripts --environment D:\Tools\kohya_ss\.venv --python-base D:\Tools\Python311 --work-root .tmp\restricted-probes --report .tmp\restricted-loading.json
```

Source-bound native and synthetic evidence is retained in
`.tmp/trn-04-restricted-loading/evidence-01.json`. This internal milestone is
Unreleased, needs no manual/UI test, and does not produce a new alpha build.

## Least-privileged loading policy and startup hold

The opt-in policy `windows-lpac-zero-capabilities-v1` adds the documented
`ALL_APPLICATION_PACKAGES` process-creation opt-out to the existing atomic Job,
explicit standard handles and zero-capability AppContainer. It grants no network,
registry, COM or other capability. Ordinary AppContainer loading keeps its original
profile; the stricter mode never falls back to it.

The parent verifies the exact package SID, zero capabilities and low integrity.
It also uses `AccessCheck` on a query-only duplicate of the owned token and two
fixed in-memory security descriptors. The ordinary `ALL_APPLICATION_PACKAGES`
grant must be denied and the exact owned package grant must be allowed. This
functional predicate is recorded as
`all-packages-denied-exact-package-allowed-v1`; it does not claim to enumerate
every internal LPAC token property. The duplicate is never used for impersonation,
passed to the child or retained after the checks. No real object or ACL is changed.
The ordinary-AppContainer native control must satisfy the opposite shared-access
result. The suspended root and pre-resume checks stay separate from the existing
two normal-token checks; every observed live member must satisfy the same predicate.

Microsoft's [LPAC launch contract](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer),
[AccessCheck API](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-accesscheck)
and [token duplication API](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-duplicatetokenex)
define these mechanisms. On the qualification host, Win32 and native queries of
`TokenIsLessPrivilegedAppContainer` return invalid-parameter/information-class
errors; successful process creation alone therefore cannot prove the token mode.
No unsupported query result is silently accepted.

Read-only `NetworkIsolationGetAppContainerConfig` snapshots check only whether the
owned SID has a loopback exemption. Required order: before creation, while the
root is suspended, before resume, at the generated loading barrier and after a
successful stopped-tree exit. Exempt, missing, malformed, oversized or unavailable
results hold loading. The SDK array is bounded at 4,096 entries; other identities
are never converted to text or retained. Normal cleanup frees every returned SID
and the array using the SDK-prescribed process heap. An oversized native count
frees only the array and holds loading rather than dereferencing an unbounded
buffer; nested allocations from that invalid SDK response may remain until the
controller exits. See the [SDK query and cleanup example](https://learn.microsoft.com/en-us/windows/win32/api/networkisolation/nf-networkisolation-networkisolationgetappcontainerconfig).
There is no exemption setter, firewall change or external network request.

A successful full run would require schema 2 and
`generated-sdxl-lpac-loading-v1`, all five ordered snapshots, two functional root
checks and one check per observed member, bound to the exact process fingerprint
and SID hash. Policy source bytes and the policy identifier enter the process
input/preview binding. The legacy report cannot satisfy this request. The receipt
explicitly retains the trusted, unchanged host-policy assumption and false
`broker_isolation_verified`, `offline_execution_verified` and `execution_ready`.
Finite snapshots cannot detect every between-check policy change, malicious host,
driver, privileged external broker or unobserved process. LPAC narrows ordinary
shared access; it does not prove all DNS or broker-mediated traffic is impossible.

**Current native result: startup held, full LPAC loading unqualified.** On Windows
build 26200 with the explicitly authorized public Python 3.11.14 runtime, ordinary
AppContainer runs a minimal built-in-only ready-marker command successfully.
LPAC passes its suspended and pre-resume package-access controls, then exits with
`0xC0000022` before that marker. This localizes the hold to interpreter startup
before the generated command reaches readiness; it does not identify the denied
dependency or prove that no earlier native initialization ran. The process tree
stops and exact profile deletion passes. A prior generated root/child fixture
fails at the same startup boundary. No capabilities, host grants, installed ACL
changes, training source or learned resources were used to work around it.

The minimal native test uses `COLLECTIGEN_TEST_APPCONTAINER_RUNTIME` and the
explicit expected outcome `COLLECTIGEN_TEST_LPAC_STARTUP=access_denied` on this
host (`ready` is the default). Passing that test verifies the hold and recovery,
not LPAC loading readiness. The generated root/child shared-file gate additionally
requires `COLLECTIGEN_TEST_LPAC_READY=1` after successful minimal startup; it remains
skipped here and must not be counted as passing. After startup and that gate pass,
`tools/qualify_restricted_loading.py --least-privileged` requires the complete
generated component experiment with all inherited staging/loading/native/recovery
gates. Do not repeat that expensive experiment while minimal startup is held.

Source-bound evidence is retained in `.tmp/trn-04-lpac/evidence-01.json`. This is an
independently useful automated policy and compatibility checkpoint. TRN-04 remains
open, v0.95.0-alpha.1 stays Unreleased, and no alpha build or manual/UI review is
implied. Earlier complete ordinary-AppContainer evidence remains distinct.


## Generated activation-context compatibility controls

The 2026-09-08 diagnosis isolates a native startup operation without granting
broader permissions. Bounded root-only debugger events for the authorized public
Python copy show `python311.dll` mapped before the LPAC exit `0xC0000022`.
Parent-side read/execute AccessCheck succeeds for the selected public DLL files;
eight Windows DLLs also load in generated static and dynamic controls in both modes.
Those observations do not identify a failed file/registry open or prove complete
dependency compatibility. A generated native launcher can load Python's DLL in
ordinary AppContainer; LPAC returns Win32 access denied from `LoadLibraryW`.

The public DLL contains a manifest. Generated `CreateActCtxW` controls reproduce
access denied even with a dependency-free manifest, while a real child `CreateFileW` read
of the same generated file succeeds. The bounded Windows debug message from the
generated activation process identifies `BasepCreateActCtx` / `BasepSxsCreateStreams`.
That is an observed failing activation operation, not proof that Common Controls,
registry permissions, COM, a specific service or a particular DLL is the cause.

The durable regression fixture uses generated PE32+ x64 bytes with separate RX
code/RW data, NX, ASLR and only three kernel32 imports. It performs either a
read-only file open or manifest activation and returns zero or `GetLastError`.
It needs no compiler, installed trainer, copied interpreter, debugger, private
inputs or network requests. All paths are absolute and bound to newly generated
files; manifest and executable bytes enter the existing selected-input checks.
Each manifest includes the required generated root assembly identity. The cases
compare dependency-free/Common Controls manifests, implicit/explicit owned
assembly directories, ordinary/LPAC roots and a missing-file negative control.
The qualification host passes nine cases / 18 exact profile create/delete pairs:
ordinary activation succeeds, LPAC activation returns 5, reads succeed and missing
reads return 2. Explicit owned assembly probing does not remove the hold.

Set `COLLECTIGEN_TEST_LPAC_ACTIVATION=access_denied` only to verify this expected
hold; choose `ready` to require successful activation. The gate otherwise skips
explicitly. Each run enforces exact token/policy controls, the first three ordered
exemption checks, unchanged generated bytes, stopped Job ownership and SDK cleanup.
There is no live loading barrier, descendant qualification or complete policy
receipt. `full_lpac_loading_verified`, `offline_execution_verified` and
`execution_ready` stay false. Test counts overlap diagnostic experiments; the
retained source-bound evidence distinguishes them at
`.tmp/trn-04-startup/evidence-01.json`.

The [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format),
[CreateActCtxW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createactctxw),
[ACTCTXW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-actctxw),
[application-manifest schema](https://learn.microsoft.com/en-us/windows/win32/sbscs/application-manifests)
and [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew)
define the fixture mechanisms. The
[debug event contract](https://learn.microsoft.com/en-us/windows/win32/api/debugapi/nf-debugapi-waitfordebugevent)
governs the separate exploratory root-only trace. No global tracing, host/installed
ACL change, exemptions, capability grant or production runtime patch was applied.

### Authorized capability comparison

The user authorized the proposed generated-only comparison on 2026-09-08.
`tests/training_capability_fixture.py` supplies the separate
`generated-lpac-capability-comparison-v1` diagnostic profile; no production owner,
zero-capability policy or loading-report schema changes. Only the empty set,
`registryRead`, `lpacCom`, and the ordered pair are admitted. Test the pair only
when neither singleton resolves activation. No network capability, host/installed
permission change, exemption, download or live training is part of this comparison.

`DeriveCapabilitySidsFromName` supplies application and service-group SID arrays.
The fixture uses only the exactly validated named application SID, copies its
bytes into owner-held buffers and frees the SDK allocations. Those buffers and
creation attributes remain alive through attribute-list deletion. Each native
observation bounds the `TOKEN_GROUPS` buffer, entries and embedded SID pointers;
it requires the exact expected capability set, enabled attributes without deny-only
or unsupported bits, the exact package identity, low integrity and the existing
functional LPAC predicate. Actual observed attributes and public capability SIDs
are retained. Controller helpers keep their existing separate role. The diagnostic
owner verifies both suspended/pre-resume roots, three ordered exemption snapshots,
stopped Job ownership, unchanged generated inputs and exact SDK profile cleanup;
it cannot qualify live descendants or issue a complete loading-policy receipt.

On Windows build 26200, the generated matrix has these outcomes:

| Process profile | File read / missing file | Three manifest activation variants | Minimal copied Python startup |
| --- | --- | --- | --- |
| Ordinary AppContainer, no capabilities | Success / error 2 | All succeed | Earlier qualified control |
| LPAC, no capabilities | Success / error 2 | All return access denied (5) | Earlier startup hold (`0xC0000022`) |
| LPAC plus `registryRead` | Success / error 2 | All succeed | Exit 0; exact generated ready marker |
| LPAC plus `lpacCom` | Success / error 2 | All return access denied (5) | Not attempted; activation still held |
| LPAC plus both capabilities | Not attempted | Unnecessary: singleton succeeds | Not attempted |

The activation variants are dependency-free implicit probing, dependency-free
explicit owned assembly directory, and Common Controls with explicit owned
assembly directory; every manifest has its generated root assembly identity.
Twenty generated process controls and one public Python startup have verified
tree stop and profile deletion. Python staging is copied without transformation;
selected executable/DLL inputs and their original public files retain their hashes.
This minimal startup does not requalify the full copied environment, trainer,
learned resources, descendants, CUDA, all registry access or broker behavior.
`registryRead` is sufficient among the compared profiles on this host, not proof
of the exact registry key, a universally minimal permission or output quality.
`offline_execution_verified` and `execution_ready` remain false.

Set `COLLECTIGEN_TEST_LPAC_CAPABILITIES=1` to run the generated matrix explicitly.
An explicitly selected `COLLECTIGEN_TEST_APPCONTAINER_RUNTIME` enables the additional
minimal startup only for an activation-successful profile. Omitting that runtime
leaves a visible empty startup result; it must not be counted as qualified.
The matrix always retains observed outcomes, including a hold, rather than treating
comparison completion as runtime readiness. Pure guards reject unapproved/duplicate
capability sets and missing, substituted, disabled or unexpected token attributes.
Final provenance and reports are retained in `.tmp/trn-04-capabilities/evidence-01.json`.

Microsoft's [derivation API](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-derivecapabilitysidsfromname),
[LPAC launch contract](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer),
[token-group layout](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_groups)
and [attribute lifetime](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute)
define the mechanisms. Any adopted profile still needs a distinct versioned
contract plus generated loading, file, direct-network, broker, host-policy and
recovery qualification. No successful startup automatically grants execution or
broader capabilities. The existing zero-capability profile remains unchanged.

## Registry-read generated loading candidate

`core/training_registry_policy.py` supplies the explicit
`windows-lpac-registry-read-candidate-v1` qualification owner. It derives, copies
and retains only the reviewed `registryRead` application capability through
process-attribute deletion. Its SID is independently pinned. Derivation shape,
exact capability count/SID, enabled attributes, owned package identity, low
integrity and functional LPAC predicate must match; substitutions fail closed.
Existing ordinary and zero-capability owners remain separate.

The service requires both `least_privileged=True` and `registry_read=True`;
the standalone command uses `--least-privileged --registry-read`. Invalid
combinations fail before software inspection. Schema 3 and
`generated-sdxl-lpac-registry-read-loading-v1` require the candidate's complete
five-boundary receipt and exactly matching root/member tokens. They cannot be
replaced by schema 1/2. The candidate identifier and policy/source bytes enter
the process preview/input binding. SDK profile-creation/deletion receipts remain
ownership evidence, not capability, loading or offline attestations.

The full generated-SDXL attempt on 2026-09-08 **held before model loading** on
Windows build 26200 with public Python 3.11.14 and the pinned kohya environment.
Fresh complete software copies and generated inputs reached `import_torch`,
which raised PermissionError. The process exited 2; all three staged-input
verification receipts, stopped-tree evidence and exact SDK profile cleanup pass.
There is no full-loading report or native-ready observation. A recorded denied
`subprocess.Popen` attempt is incidental: its guard exception is caught by
Python's platform detection, and is not the later plain PermissionError.

Bounded follow-up comparisons isolate the next gate:

- An inert generated DLL has exact read/load success and missing-DLL error 126
  in ordinary and registry-read profiles. It has no entry point or imports and
  cannot establish initialization of a real Python extension.
- Direct `LoadLibraryExW` with Torch's flags loads all 38 selected public Torch
  DLLs in both profiles. Individual asmjit, c10 and c10_cuda controls also pass
  with and without three adjacent public Microsoft runtime DLLs. Native DLL
  mapping alone does not import Torch or execute a Python extension initializer.
- An unchanged copied-package import with the existing Python guard locates
  PermissionError/10013 at the `typing_extensions` deprecation helper's import
  of `asyncio.coroutines`, reached from `torch.cuda.memory`.
- Fresh copied public standard libraries for Python 3.11.14 and 3.14.5 import
  `socket`, `_overlapped` and `asyncio.coroutines` in the ordinary profile.
  The candidate imports `socket` but fails both later imports with 10013.
  No Python guard or package is required to reproduce that smaller hold.

The observed failure is consistent with CPython's native initialization path:
[`initialize_function_pointers` in the upstream source](https://github.com/python/cpython/blob/main/Modules/overlapped.c)
creates a TCP socket to obtain Winsock extension pointers and returns the socket
error if creation fails. This source explanation is an inference supporting
the measured import results; it is not a trace of every native instruction.
The two tested Python versions do not establish a working upgrade route.
`test_native_registry_stdlib_import_compares_ordinary_and_exact_candidate` uses
explicit `COLLECTIGEN_TEST_REGISTRY_ASYNCIO=access_denied` or `ready` expectations
with the public-runtime and registry qualification opt-ins. Host-dependent
outcomes must be selected deliberately; neither is portable training readiness.

Generated root/child controls independently pass: ordinary shared-package access
is denied in the candidate, owned input reads/work writes succeed, input writes
and ungranted reads fail, and active-owner cleanup/recovery is refused. Cancellation
and observer failure stop the owned tree and delete its exact profile. Four live
parent listeners receive the unrestricted positive controls; IPv4/IPv6 TCP/UDP
socket creation returns WSAEACCES (10013) in both candidate processes with no
parent-observed delivery. Ordinary silent-filtering expectations remain separate.
These are finite, host-specific file/direct-socket and recovery observations.

`.tmp/trn-04-registry-loading/evidence-01.json` binds sources, diagnostics, test
reports, journals and exact cleanup receipts. No network/COM capability, broker
grant, host/installed ACL change, runtime patch, download or learned resource is
introduced. Full loading, `broker_isolation_verified`, `offline_execution_verified`
and `execution_ready` remain unqualified/false. Existing preview holds and
v0.95.0-alpha.1 remain; this internal checkpoint needs no manual UI review.
The tooling run has one known unrelated HEAD failure: the existing tooltip test
is absent from the named suites. `.tmp/trn-04-registry-loading/tooling-baseline.json`
confirms the unchanged error and correct mapping of the new registry test.

## Runtime compatibility route decision

**2026-09-08, researched; generated-only experiment subsequently authorized.** The selected public
trainer source at catalog revision `6721028c79ee85a78b3a06dfd8954dae310a1cce`
imports asyncio independently of Torch. A read-only AST/hash check confirms
unconditional module-level imports of `library.args` in `sdxl_train_network.py`,
`train_network.py` and `library/train_util.py`; `library/args.py` itself imports
`asyncio`. All four files match the reviewed source catalog. The selected public
environment has `typing_extensions` 4.14.0 and Torch 2.7.0+cu128, whose metadata
requires `typing-extensions>=4.10.0`.

[typing_extensions 4.16.0](https://pypi.org/project/typing-extensions/4.16.0/)
and the [upstream deprecation helper](https://github.com/python/typing_extensions/blob/main/src/typing_extensions.py)
provide a package-update candidate: the inspected upstream helper checks ordinary
functions without eagerly importing asyncio. This suggests a route past the
observed Torch decorator trigger, not verified compatibility of the release wheel.
It cannot remove the pinned trainer's independent asyncio import. Neither a
package-only update nor the two tested Python versions supplies a demonstrated
end-to-end remedy. Do not repeat full staging merely to advance this same hold.

`.tmp/trn-04-compatibility-route/source-audit.json` binds the four source hashes,
catalog, installed public package versions, prior native evidence and audit script.
It also records nine WFP management exports available on Windows build 26200.
No WFP function was invoked: export presence proves neither access rights nor
effective policy. No package was acquired/changed, capability granted, network
policy inspected/changed or private data accessed for this decision.

| Route | Disposition and boundary |
| --- | --- |
| Package-only update | Reviewed; insufficient for the pinned trainer. A future exact-hash loader diagnostic would need acquisition authority and must not imply training readiness. |
| Versioned trainer/package adaptation | Possible separate decision to remove or defer unnecessary async imports, followed by source identity and compatibility qualification; no source/runtime patch is accepted or made here. |
| LPAC with per-sandbox Windows Filtering Platform blocks | Recommended bounded experiment below. Preserves an unmodified public runtime and the native Windows route, but adds a capability and scoped host policy; compatibility and containment remain unproven. |
| Another runtime/virtualized environment | Broader platform, installation and GPU qualification. Not selected for this bounded native-runtime gate; network isolation settings alone do not prove CUDA or trainer support. |

### Proposed generated-only WFP experiment

Hypothesis: retain LPAC file isolation and `registryRead`, grant only the additional
`internetClient` capability to a fresh test sandbox, and use WFP traffic blocks
to permit socket initialization while denying communication. Whether that exact
capability set resolves `_overlapped` is still a test outcome. Microsoft's
[filtering conditions](https://learn.microsoft.com/en-us/windows/win32/fwp/filtering-condition-identifiers-)
define `FWPM_CONDITION_ALE_PACKAGE_ID` as an AppContainer SID. Its
[ALE layers](https://learn.microsoft.com/en-us/windows/win32/fwp/ale-layers)
provide IPv4/IPv6 connect, receive/accept and listen authorization points. These
are `FWPM_LAYER_ALE_AUTH_CONNECT_V4/V6`,
`FWPM_LAYER_ALE_AUTH_RECV_ACCEPT_V4/V6` and
`FWPM_LAYER_ALE_AUTH_LISTEN_V4/V6`. Bind/socket creation alone is not a success
criterion for communication. Exact package matching, layer applicability and
effective blocks must be demonstrated, not inferred from successful API calls.

The experiment must reuse the existing workspace, exact-token, Job Object,
bounded observer, inventory and recovery services under a distinct candidate
policy/evidence identity. Before any native policy write, implement and verify
the ownership plan, bounded state transitions and fault handling with synthetic
backends. Native execution then follows this order:

1. Create a fresh generated workspace/profile and durable ownership intent with
   its exact SID and fresh WFP object GUIDs. Install only package-scoped blocks
   transactionally, with exact read-back and bounded deadlines, before creating
   or resuming any capability-bearing payload. Reject missing, mismatched,
   redirected or unscoped policy; no permissive fallback or broad rule discovery.
2. Use owned persistent WFP objects with compatible provider/sublayer lifetimes.
   Microsoft's [object lifetime rules](https://learn.microsoft.com/en-us/windows/win32/fwp/object-management)
   delete dynamic-session objects when the controller/session ends. Dynamic-only
   blocks therefore cannot protect the interval while an orphaned Job is stopping.
   Record ownership before installation and verify persistence after a separate
   owner exits. Before every launch or recovery, reconcile durable intent with
   exact persistent objects, including after controller/host interruption; repeat
   required policy read-back before a payload starts or cleanup proceeds.
   Do not change existing firewall rules, default policy, services,
   loopback exemptions, installed ACLs or unrelated WFP objects.
3. Check exact LPAC/package/low-integrity and `registryRead` + `internetClient`
   tokens in root and observed child, Job membership, staged-input immutability
   and existing file controls. Prove minimal unmodified public Python
   `_overlapped`/asyncio imports before staging the complete generated loader.
4. Require live unrestricted positive controls and parent-observed absence of
   candidate IPv4/IPv6 TCP/UDP loopback delivery from root and child. Exercise
   applicable connect, receive/accept and listen paths, not just socket creation.
   Socket initialization may succeed; attempted communication must remain blocked.
   AppContainer can independently deny loopback, so no delivery alone cannot
   qualify WFP. Require evidence attributable to the exact owned filters, scoped
   only to the test sandbox; a path masked by another restriction remains
   unqualified. Do not collect unrelated host traffic to obtain that evidence.
   Do not remove blocks from a live capability-bearing payload or
   add loopback exemptions to manufacture a positive control.
5. Exercise cancellation, deadline, observer/controller failure, partial install,
   stale/missing receipts and recovery. Keep blocks until the full owned Job is
   confirmed stopped; then delete only exact verified owned filters, their owned
   dependencies and the exact profile. Uncertain ownership or stopped-tree state
   retains the blocks and an actionable recovery record and prevents another
   launch. No cleanup by display-name search or deletion of unrelated policy.
6. Only after these gates pass, run unchanged already-authorized public software
   with generated component fixtures. Report finite native/loading evidence under
   the new policy; do not transfer readiness from the registry-only candidate.

The user separately authorized this experiment on 2026-09-08, including the
additional capability and scoped host WFP writes/read-back/owned recovery with
elevation where required. That authorization does
not authorize downloads, a new service/driver, learned resources, actual training,
production policy adoption or a release. BFE shutdown, administrator policy
changes, DNS/service brokers and remote-destination behavior remain explicit
qualification limits; do not stop security services or send external probes as
part of the loopback experiment. Six direct-traffic filters alone do not prove
whole-trainer offline isolation or protection against privileged host changes.

Product fit: pursue guided offline training with the existing process/staging and
recovery services, while preserving Image Knowledge, installed resources and
the user's acquisition and launch authority. No UI or readiness flag changes.

## Authorized LPAC and WFP candidate

`core/training_wfp.py` and `core/training_wfp_policy.py` implement the distinct
`windows-lpac-wfp-generated-candidate-v1` experiment. Each fresh profile has
exactly `registryRead` and `internetClient`, low integrity and LPAC. Before any
payload starts, an exclusive profile lease binds a durable ownership intent to
one new persistent sublayer and six persistent package-SID block filters. No
provider, driver, service, global logging option or existing rule is changed.
Transactional read-back requires every condition, layer, action, ownership field
and current filter identity to match. Windows' observed indexing flags and
sublayer weight are requested explicitly; differences remain errors.

Cleanup verifies the exact stopped named Job before and inside the transaction,
deletes only the six owned filters and sublayer, and verifies their absence
before deleting the profile. Active/unknown Jobs and ambiguous ownership retain
the rules. Transaction-abort or event-handle cleanup failures require reconnecting
before exact recovery. Recovery takes an explicit workspace and intent hash;
it never searches the host for similarly named objects.

The generated native controls on Windows build 26200 demonstrate:

- Unmodified public Python 3.11.14 imports `_overlapped` and `asyncio.coroutines`
  successfully in both root and child. Owned input reads succeed; input writes
  and ungranted file reads fail; software inventories remain unchanged.
- Four live unrestricted IPv4/IPv6 TCP/UDP positive listeners succeed and receive
  no candidate delivery. Sixteen exact owned-filter events attribute both roles'
  TCP connect, UDP send, TCP listen and inbound UDP attempts across all six
  layers. UDP send can return success before asynchronous classification drops
  its packet; the return code is not treated as delivery.
- Cancellation, deadline expiry and deliberate observer failure stop the full
  owned tree while rules remain installed, then remove all exact owned objects.
  Separate abrupt-controller tests, with and without a live root/child payload,
  verify persistence through owner loss and stopped-tree-first recovery.

`core/training_wfp_events.py` reads only existing BFE events prefiltered by one
fresh generated executable, event type, protocol, exact port and short attempt
window. Event collection must already be enabled. Exact returned identity,
timestamps and loopback scope are checked; absence or another filter is a hold.
The observed LISTEN records omit `PACKAGE_ID_SET` and have a null package SID.
Only those exact currently verified owned LISTEN filters can supply the package
identity through their sole package-SID condition, with TCP, local port and exact
loopback bind also checked. The result records that inference separately from
header-SID evidence. This is observed build behavior, not an SDK guarantee.
Microsoft documents the [drop filter identity](https://learn.microsoft.com/en-us/windows/win32/api/fwpmtypes/ns-fwpmtypes-fwpm_net_event_classify_drop2),
[populated header flags](https://learn.microsoft.com/en-us/windows/win32/api/fwpmtypes/ns-fwpmtypes-fwpm_net_event_header2)
and [conditions required for an action](https://learn.microsoft.com/en-us/windows/win32/api/fwpmtypes/ns-fwpmtypes-fwpm_filter_condition0).
The current experiment additionally requires the observed loopback flag; future
hosts lacking it remain held. TCP accept beyond the blocking LISTEN layer is
masked and remains unqualified.

The reusable `tools/qualify_wfp_controls.py` requires explicit public software,
a fresh work directory and acknowledgement of separate WFP authorization. Its
`controls`, `cancel`, `deadline`, `observer-failure` and deliberate
`controller-crash` modes retain bounded generated reports and recovery evidence.
The crash mode deliberately exits without cleanup and must be paired with exact
recovery. The native pytest gates require `COLLECTIGEN_TEST_WFP_NATIVE=1`; the
live-payload crash also requires explicit `COLLECTIGEN_TEST_WFP_RUNTIME`.

Generated loading has a separate opt-in, `--least-privileged --wfp-candidate
--acknowledge-authorized-wfp`, and schema 4 profile
`generated-sdxl-lpac-wfp-loading-v1`. It binds full staged software/generated inputs,
the exact WFP intent/install/deletion records, five ordered policy observations,
root/member tokens and the existing native loading barrier. Other candidate
schemas cannot substitute for it. All selected-resource, broker, offline and
execution readiness flags remain false. Detailed source-bound evidence is kept
in `.tmp/trn-04-wfp/evidence-01.json`; this is an internal qualification milestone,
with no application launch action, manual UI check or new alpha distribution.

The full generated SDXL run passed in **1,194.61 seconds** on 2026-09-08.
`loading-01/result.json` binds schema 4, 2,513 generated base tensors, 248 VAE
override tensors and 5,026 tensor-value checks. It verifies staged interpreter
identity, denied model/runtime writes, three input-verification receipts, all
five policy boundaries and exact rule/profile deletion. The native barrier
observes the Python process and its console host: 315 selected-software module
mappings match their inventories; 86 other mappings retain the existing explicit
unverified scope. Selected learned weights, forward passes, training, output
quality and whole-runtime identity are not established by this result.

Independent review found an observer-close exception could bypass later cleanup.
`_close_owned` now guarantees the cleanup sequence through nested `finally`
blocks and preserves chained failures. Six focused fault cases cover observer,
policy, profile/backend failures and an active owner. The successful call order
and receipt values are unchanged; the full run's original source snapshot and
digest remain separately retained from final source fingerprints. The final
provenance-bound live-controller test and generated controls also pass.

Two tooling assertions expose unrelated committed omissions: a semantic-size
audit is absent from the public manifest, and breast-size/tooltip tests lack
suite mappings. `.tmp/trn-04-wfp/tooling-baseline.json` compares HEAD metadata and
verifies all WFP additions are explicitly mapped. Their `UX-01` maintenance
disposition remains separate from this qualification; no release gate is waived.

## Offline guarantee decision

**Read-only audit, 2026-09-08; subsequently superseded by the user's
[local-processing clarification](#accepted-local-processing-contract).** At this
audit checkpoint, the remaining offline gate
needs a defined trust boundary before another native experiment. The successful
schema-4 loading and direct-traffic controls remain valid within their recorded
scope. No DNS leak or broker bypass has been reproduced, and this audit neither
adopts the candidate nor changes a readiness flag.

### Evidence and test limits

Microsoft describes [Windows name resolution](https://learn.microsoft.com/en-us/windows-server/networking/dns/queries-lookups#dns-client-service-resolver)
as a request to DNS Client, which can consult its cache and send a server query.
Its [WFP proxy documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/network/using-proxied-connections-tracking)
defines a package SID for the associated AppContainer and original-application
tracking for redirected connections. That documented proxy mechanism does not
establish package attribution for arbitrary service requests. The reviewed
sources do not establish which package identity Dnscache presents for this
candidate. Treating broker traffic as unqualified is a conservative inference,
not an observed escape or a claim that Windows cannot enforce it.

An apparently local DNS fixture is not automatically confined to its listener:
[DNS_QUERY_REQUEST3](https://learn.microsoft.com/en-us/windows/win32/api/windns/ns-windns-dns_query_request3)
normally uses the supplied custom servers, but a matching Name Resolution Policy
Table (NRPT) rule overrides them. A generated name, explicit loopback server and
no-recursion flag alone therefore do not establish no off-host traffic. A
read-only absence check would still depend on effective-policy coverage and an
unchanged host during the request. No host resolver policy, DNS cache, service
traffic or private data was inspected in this audit, and no native DNS query ran.

The documented [DNS_QUERY_NO_WIRE_QUERY option](https://learn.microsoft.com/en-us/windows/win32/dns/dns-constants)
restricts a query to the local cache. That could measure API access, but cannot
demonstrate denial of a wire query. Similarly, an explicitly permitted generated
IPC broker could demonstrate conditional mediation, without establishing access
to a real Windows service. A missing nonce at a listener could mean the operation
was masked before reaching the layer under test. Do not promote any of these
results to complete broker isolation.

Disposition: retain this finding under TRN-04's existing execution-policy gate,
not a separate application bug. More copies of the generated loading test or
unattributed loopback failures cannot resolve the trust-boundary decision.

### Accepted local-processing contract

**User decision, 2026-09-08.** Users will normally be online. CollectiGen should
use the internet to set up local processing and obtain required files or data.
Do not firewall the app or trainer, require users to disconnect, impose a blanket
ban on supported network features, or make comprehensive DNS/broker isolation a
prerequisite for managed training. The earlier native-versus-isolation proposal
below is superseded; no further approval of that proposal is needed.

1. Use a reviewed native trainer in its own environment with normal connectivity.
   Compute on the user's GPU/CPU where the specific adapter supports it; the first
   SDXL LoRA implementation remains scoped to one local GPU. Keep explicit
   input/configuration identities, shared GPU
   coordination, process-tree ownership, cancellation and exact recovery. Reuse
   the existing process services without selecting an AppContainer/WFP network
   restriction merely because processing is local. Do not weaken file/output
   preservation, stale-input checks or collision handling.
2. Use canonical Setup and installed-resource services to acquire tools,
   dependencies, models and data from the internet. A user's chosen automatic
   setup policy may authorize fetching missing requirements and continuing
   preparation without repeated per-file questions. Record source, version,
   license, size/hash, progress and completion; preserve installed environments
   with transactional staging, cancellation and recovery. Materialize and verify
   the required local inputs before launching the computation that needs them.
3. Keep installed local workflows usable when disconnected, with offline import
   available. Missing uncached requirements may wait for a connection or local
   import; they need not cause a dead end when authorized online acquisition is
   available. Network loss during acquisition must preserve resumable/recoverable
   work. Do not claim universal offline support for an online integration.
4. Treat supported network features as user choices, not automatically prohibited
   options. Downloads, remote tracking, artifact sharing and remote checkpoint
   retrieval have different data and credential scopes. Disclose the destination,
   purpose and information involved; apply the user's explicit configuration or
   applicable saved authority. Unsupported integrations remain unavailable until
   qualified. Internet access alone does not authorize uploads or cloud processing,
   expose ambient credentials, or override [Local Only rules](../PRIVACY.md).
5. Separate local execution, operation with installed resources while disconnected,
   acquisition and optional network integrations in versioned capability evidence.
   Preserve old `offline_execution_verified`/`broker_isolation_verified` values
   and schema-4 loading receipts as recorded. Do not repurpose a generated sandbox
   receipt to admit a different production runtime. Verify the native path and
   its actual supported capabilities before enabling launch.

Future `TRN-06` work may place training on another machine the user controls or
across qualified workers/clusters. It must define host selection, execution and
data-transfer authority, resources, cancellation and recovery before support is
offered. Network access for setup does not silently move computation to a hosted
service. The first TRN-04 adapter remains single-machine.

The remaining model compatibility, numerical/GPU, actual training, verified
artifact/lineage, responsive UI and alpha gates still apply. This decision adds
no application launch action or implemented downloader, and grants Codex no new
downloads, private/learned-resource reads, actual training or publication authority.
Historical tests retain exact owned-rule cleanup and recovery; no host policy
is changed by this documentation update.

Product fit: internet-assisted setup makes local training approachable through
shared Setup, resource and job/recovery services, preserving Image Knowledge,
lineage, manual/automatic choices and user data-sharing authority.

### Superseded native execution proposal

**Historical proposal, superseded by the accepted contract above.** The following
recommendation and its numbered gates are retained as discussion history, not
current implementation requirements:
qualify a reviewed, pinned native trainer and supported recipe for operation
without an internet connection. Trust the reviewed software and supported
Windows platform; retain LPAC, exact package-scoped WFP blocks and process/input
controls as defense in depth. Do not promise containment of arbitrary hostile
native code or every possible shared-service request.

This proposal changes the current requirement to establish general broker/OS
offline isolation before native admission. It does not authorize network use
by training, weaken the [Local Only rules](../PRIVACY.md), approve arbitrary
trainer plugins, or turn existing diagnostic reports into launch evidence.
An optional online gathering or Setup choice still grants no training upload,
tracking, remote-resume or resource-download permission.

If accepted, implement and verify this concrete boundary before admission:

1. Give operational offline support and measured traffic controls distinct,
   versioned capabilities. Keep `broker_isolation_verified` and the existing
   `offline_execution_verified` false unless their stronger claims are
   established. A future operational capability needs its own schema and
   acceptance evidence. Existing schema-4 receipts remain immutable
   generated-loading evidence; no old false flag is reinterpreted as a pass.
2. Admit only the exact reviewed trainer/runtime/model/method tuple and effective
   recipe. Resolve all resources locally, reject remote identifiers and custom
   executable modules and disable uploads and remote logging/resume. Construct
   an explicit allowlisted environment; omit proxy, remote-service and credential
   variables without inspecting or recording their ambient values. Preserve the
   current missing-resource hold.
3. Qualify the complete supported path, including cold/incomplete caches and
   missing resources, in a separately approved disconnected test environment.
   Independently establish and record the disconnected condition for the full
   run. Observe generated-only network attempts where safely attributable;
   unexpected requests fail the recipe. A success demonstrates that the exact
   tuple completed in that recorded environment, not absence of attempted
   communication or broader containment. Pair it with source and negative-path
   review; no warm-cache or loading-only readiness shortcut.
4. Retain exact policy/token/input checks, stopped-tree recovery and explicit
   acquisition/launch authority. Hold on known policy drift or unavailable
   checks. A trusted, unchanged host is an assumption, not protection against
   administrator changes or a compromised platform. Reuse the existing process,
   staging and resource services; qualify reusable staging before ordinary UI use.
5. Complete selected-resource, numerical/GPU, training, artifact verification,
   lineage and UI/release gates. The first alpha must state the actual offline
   capability and any unqualified boundary plainly; it cannot claim an air gap.

### Historical alternatives and decision scope

| Route | Benefit | Remaining cost or limitation |
| --- | --- | --- |
| Proposed native contract | Reuses the working unchanged trainer and existing ownership/recovery services; aligns with goal-led local GPU setup. | Requires approval of the explicit trusted-software/platform boundary and fresh operational offline qualification. It does not establish comprehensive broker isolation. |
| Separate execution environment with networking unavailable below guest services | Can put the trainer and its DNS/service processes behind one disconnected boundary. | New platform/installation, GPU, persistence, mapped-data and recovery qualification. No particular VM or CUDA configuration is accepted or proven here. |
| Reviewed Python/trainer modification to avoid the network capability | Could revisit the registry-only LPAC candidate. | Pinned `library.args` imports asyncio; the observed Torch/typing_extensions path also reaches it. A fork or shim needs new runtime, distribution and compatibility evidence; removing an import alone does not prove broker isolation. Not recommended for the first adapter. |

[Windows Sandbox configuration](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file)
offers disabled networking and separate vGPU and mapped-folder controls. Its
defaults include networking and clipboard sharing; writable mappings persist
changes on the host. These documented features do not establish PyTorch/CUDA
training support. A separate-environment proposal must explicitly qualify GPU
compute and recovery, disable unnecessary sharing and bind only approved inputs
and outputs. This audit installs, starts and configures no such environment.

At the audit checkpoint, the requested decision was whether to adopt the proposed native trust boundary
or retain stronger service-inclusive containment as a prerequisite. Approval of
either route would authorize its contract/implementation work, not downloads,
host-wide policy changes, private data or learned-weight reads, actual training,
publication or release. Those actions retain their existing narrow authority.

Product fit: turn image knowledge and reviewed datasets into practical guided
local training through shared Setup, resources, staging and process ownership,
while preserving user automation choices, Image Knowledge, lineage, Local Only
privacy and recovery. Avoid making beginners configure a new virtualized GPU
stack unless that boundary is deliberately selected and qualified.

## Next integration gate

The registry-only candidate still cannot initialize `_overlapped`/asyncio. The
[authorized LPAC/WFP candidate](#authorized-lpac-and-wfp-candidate) resolves that
minimal import hold and passes finite causal loopback, recovery and full generated
SDXL loading controls. These are diagnostic results. The user accepted
[local processing with normal connectivity](#accepted-local-processing-contract),
so further broker/network-isolation qualification is not a prerequisite.
Qualify the reviewed native runtime through the existing process owner without
imposing the experimental firewall. Preserve lifecycle/recovery and input/output
checks, then connect admitted
recipe/component identities through the existing
services. Selected learned resources still require separate authorization and
compatibility evidence. Actual training, mixed precision, U-Net behavior, output
verification, launch UI and alpha distribution retain their separate gates.
