# Optional SwarmUI inventory companion

Repository implementation candidate, version 0.1.0. **Not installed or live
qualified.** The normal stock SwarmUI connection and generation path does not
require this companion. Installation Review makes one optional bounded request;
absence, denial, malformed output or stale identity leaves that section unavailable.

Product fit: the existing Setup Installation Review gains clearer runtime identity
evidence through the existing loopback transport and non-persistent report. This
adds no model, library, lifecycle, backup, update or generation authority. It reuses
the mature read-only report rather than adding another setup workflow.

## Contract and authority

`CollectiGenReadOnlyInventory` is a session-required POST API route registered with
`ReadServerSettings`, `isUserUpdate: false`. The handler additionally checks
`ReadServerSettings`, `ReadServerInfoPanels`, and `ViewBackendsList`. Both socket
addresses and the Host hostname must be loopback; mapped IPv4 loopback is accepted.
Origin, Forwarded, X-Forwarded-* and X-Real-IP headers are refused. A trusted local
reverse proxy could strip headers; this is peer and session authorization, not
proof of the ultimate human origin or transport-level process attestation.

The only input after upstream session removal is a 32-character lowercase hex
nonce. No request path, target, command, filesystem query, configuration, prompt,
image or log is accepted. The handler rejects reported Content-Length above 4096,
but upstream parses the request **before** the handler. Missing/chunked lengths
therefore rely on upstream request-receive limits; the nonce check does not bound
framework parsing. The client sends only its existing session and fresh nonce.

Schema `collectigen.swarm.inventory.v1` has exact keys. Responses are bounded to
64 KiB, 64 loaded extensions and 64 backends, with 256-character scalar strings and
2048-character paths. Control/format characters are rejected. Exceeding any bound
or detecting changed collection membership rejects the entire observation. The
report is a short observation of mutable public fields, not a transactionally
atomic host snapshot. It does not serialize any host object or backend settings.

Returned facts:

- Canonical `Utilities.LoopPreventionID` (the same server-incarnation token used by
  GetNewSession), this process's PID and UTC start time, and UTC observation time.
- Absolute current public `Program.DataDir`, `Program.SettingsFilePath` and
  `Program.Backends.SaveFilePath` values. Relative values remain **unavailable**:
  the current working directory does not prove their original resolution base.
  These are effective public fields, distinct from configured DataPath settings,
  initial-launch snapshots, resolved symlink/file identities and verified backup
  targets. No path is opened, enumerated, hashed or followed.
- Currently loaded extension names, optional reported versions, and loaded
  assembly module IDs. Versions may be populated by upstream Git metadata and
  are **not proof of loaded source bytes**. The companion overrides its own default
  metadata hook to avoid Git probing. It does not invoke other metadata hooks.
- Backend IDs, reported type/status/enabled values and loaded wrapper module IDs.
  These identify host wrappers; native engine versions remain unavailable. No
  model names, URLs, backend settings or job information are returned.

The Python consumer checks exact schema/version/API pin, nonce, exact enrolled
server ID, nonempty GUIDs, PID/start time, UTC freshness (30 seconds past, at most
5 seconds future), item/string/byte budgets and duplicate identities. It accepts
no partial authoritative result. Unknown fields cause rejection. API pin describes
the source contract used to author this companion; it is **not a claim that the
running host bytes match that commit**. Source identity stays null. Existing
saved-connection stale guards discard the full report if enrollment changes.
No report is persisted by this path. Paths are displayed locally, never consumed
as recovery targets. Existing stop/exclusive-writer, update and backup/rollback
guards are unchanged. This endpoint cannot qualify memory measurements.

## Pinned public API provenance

All source references use SwarmUI commit
`d8be0f949b602495616d15574b7b8a9504e4b711`; no installed runtime was inspected for
this implementation.

- [Extension lifecycle and metadata](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Core/Extension.cs):
  `Extension.OnInit`, `PopulateMetadata`, `ExtensionName`, `Version`.
- [Loaded extension membership](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Core/ExtensionsManager.cs):
  `Extensions`, instance creation/registration and separate extension builds.
  `PrepExtension` requires the extension class name to match its `.cs` filename;
  the endpoint lives in a separate static class to preserve its route name.
- [API registration and dispatch](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/WebAPI/API.cs):
  `RegisterAPICall`, session resolution and permission enforcement; companion is
  never added to `SessionlessRoutes`.
- [API parameter wiring](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/WebAPI/APICallReflectBuilder.cs):
  exact `Task<JObject>` return, injected `HttpContext` and `Session`; injected
  `JObject` is cloned with `session_id` removed. The harness passes this already
  stripped object; it does not test Swarm's real dispatcher.
- [Read permissions](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Accounts/Permissions.cs):
  existing server-settings, server-info and backend-list permissions.
- [Server session identity](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/WebAPI/BasicAPIFeatures.cs)
  and [identity field](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Utils/Utilities.cs):
  `GetNewSession.server_id` uses `Utilities.LoopPreventionID.ToString()`.
- [Public active fields](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Core/Program.cs):
  `DataDir`, `SettingsFilePath`, `Extensions`, `Backends`.
- [Backend collection and save path](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Backends/BackendHandler.cs)
  and [wrapper fields](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Backends/AbstractBackend.cs):
  `AllBackends`, `SaveFilePath`, `BackendData.ID/AbstractBackend`,
  `HandlerTypeData.ID`, `Status`, `IsEnabled`.
- [Web middleware](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Core/WebServer.cs)
  and [extension build props](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/SwarmUI.extension.props):
  host HTTP context and normal net8.0 extension project layout. Actual host builds
  require `SwarmUI.dll`, the committed `SwarmUI.deps.props` and their dependencies.

## Validation and deployment boundary

`tools/prepare_swarm_companion_loader.py` prepares source evidence for a later
normal `BuildExtension` qualification. Supply an explicit detached public-text
folder beneath `.tmp/swarm-companion-loader-inputs`; optional `--output` must be
a new child of the existing `.tmp/swarm-companion-loader-preparation` directory.
The tool verifies four pinned public text files and the three reviewed companion
source/project files. It never discovers an installed host, restores packages,
evaluates MSBuild or executes a loader. A complete source packet still reports
missing offline build inputs, fixture/containment qualification and execution
authorization. The project declares its ASP.NET framework requirement explicitly;
that reviewed project identity is separate from the previously executed DLL.
See the [source and loader boundary](../../../docs/GENERATION_ADAPTER_AUDIT.md#normal-companion-build-and-loader-preparation--2026-09-18).

Change-to-check map: extension source and contract -> SDK-only authored endpoint
and projection harness; Python parser and runtime review -> focused
`tests/test_swarm_companion_inventory.py` and `tests/test_swarm_runtime.py`.
Report remains the existing plain-text Qt report, with no Qt execution needed for
this integration. Root owns public-source, navigation and suite routing updates.

`tools/check_swarm_companion_contract.ps1` uses installed .NET 8 SDK/reference
packs and direct `csc`; it does not restore packages, download dependencies, read
installed Swarm assemblies or run `dotnet build`. Outputs and source hashes stay
under a unique `.tmp/swarm-companion-contract/` directory. The harness compiles the
**real authored endpoint and serializer** against clearly labelled synthetic
Swarm/Newtonsoft public API shapes and real installed ASP.NET reference assemblies.
It exercises registration, permissions, peer/host/forwarding/origin rejection,
nonce/content/item/string/byte bounds, membership-change rejection and projection.
This is useful source validation, **not real Swarm ABI or native qualification**.

After separate authorization, an offline direct-csc build against the existing
on-disk host assemblies passed with unchanged authored sources:

- SwarmUI assembly/file version `0.9.8.3`, reported product version
  `0.9.8.3+d8be0f949b602495616d15574b7b8a9504e4b711`, SHA-256
  `1a7908c4edd3424a50881d56ecba0a910840e7a2af1a452514de812cb8d2ad03`.
- Newtonsoft.Json assembly version `13.0.0.0`, file version `13.0.4.30916`,
  SHA-256 `a28c251dfe36d881e9e2462e171441b8b0ec156fe3f452602c9149b1b9efe05b`.
- Installed SDK `8.0.425` and .NET/ASP.NET reference packs `8.0.31`; only those
  reference packs and the two named host DLLs were compiler references. Dependency
  metadata declared `net8.0`; host/reference bytes were unchanged after compilation.
- The first strict run stopped at `CS1701`, Newtonsoft.Json's .NET 6 System.Runtime
  reference being unified with .NET 8. The successful run retained that warning
  visibly and kept all other warnings as errors. This does not prove runtime
  binding policy. No imports, package restores, host code or companion code were
  executed during this compilation; no files were installed into the host.

Evidence, compiler arguments, hashes and both outcomes are retained under task
`.tmp/swarm-companion-host/`; this qualifies the observed on-disk compilation
interface, not the active process or the real JSON/API dispatcher. The original
stub-only tests remain a distinct kind of evidence.

Before any installation, separately qualify normal host loading/startup, review the
installation/recovery scope, and obtain live-access authority. The project file describes the normal
`src/Extensions/CollectiGenReadOnlyInventory` layout but is not an installer.
No copy/build/install command is run automatically by CollectiGen. No claim is
made that this candidate loads successfully in the user's host, that startup
paths can always be resolved, or that native backend versions are available.

## Isolated real-assembly dispatch qualification

`tools/qualify_swarm_companion_host.ps1` defaults to **Prepare**: it only reads
allowlisted build metadata/assemblies and invokes direct offline `csc`. It does
not execute the fixture, companion, SwarmUI startup, imported build targets or
NuGet restore. `tests/fixtures/swarm_companion_host/Program.cs` is compiled against
real public APIs, without stubs. The first compile found the read-only
`MaxReceiveBytes` property; the fixture uses its public
`MaxNetworkRequestMegabytes` setting and a tighter 4096-byte Kestrel limit.

Each separately authorized execution is limited to one newly created
task-owned root, one owned child process and twelve requests to that process's
ephemeral IPv4 loopback listener. The child has a 75-second cancellation deadline;
the parent kills its retained process handle at 90 seconds and waits up to five
seconds for exit before releasing file pins. Unconfirmed exit is an explicit
cleanup failure, not a successful qualification. No other process is stopped.
There is no current-host endpoint, generation, GPU work or installed-host write.

Reviewed pinned-source side effects and deliberate limits:

- `Program.Main` is never called: no environment-file/settings loading, .NET
  installer check, backend start, extension discovery or normal host lifecycle.
  Static Program settings/collections are constructed in the synthetic process.
- `Utilities` has a static `./.git/refs/heads/master` probe and creates two dormant
  HTTP clients. The parent sets the new synthetic working directory **before
  process creation**, clears inherited environment, disables logging and creates
  no `.git`; this does not rely on JIT ordering. The fixture never uses those
  external HTTP clients. Its request client disables proxies and redirects.
- `SessionHandler` creates `synthetic-data/Users.ldb`, probes synthetic `Roles.fds`,
  creates default roles/shared user and schedules delayed old-session cleanup.
  Absolute DataDir is set before construction, DB backups are disabled and
  NoPersist makes delayed cleanup return. `GetUser` can still write synthetic
  user records despite NoPersist; this is expected and confined to the new root.
  Real sessions are created through `CreateSession(..., persist: false)` and
  resolved by the real API dispatcher; their IDs are never emitted.
- [Role.Stack](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Accounts/Role.cs)
  constructs a new RoleData and permission set for each user. Permission tests
  modify only those calculated per-user sets; the fixture checks non-aliasing
  against the other user and global role sets before changing them.
- `BackendHandler` registers built-in type/settings metadata and a dormant refresh
  callback, but no backend is loaded or initialized. AllBackends stays empty.
  Its LlamaSharp registration requires managed type metadata; no Llama/native
  model methods, native backend payloads or refresh callback are used.
- The real companion assembly is loaded with `AssemblyLoadContext`; public
  `PrepExtension` is given a forward-slash synthetic folder containing the exact
  class-named source file. The fixture checks FilePath and LoadedExtensionFolders,
  then calls only that extension's metadata override and OnInit registration.
  `BuildExtension`, `PrepExtensions`, private loader reflection and Swarm's normal
  extension load context are excluded. Normal full-loader/startup remains a gap.
- Only the companion URL is mounted. Real `API.HandleAsyncRequest` exercises JSON
  parsing, session lookup, route permission and reflected parameter injection.
  Upstream may serialize returned error objects with HTTP 200; the checks assert
  error shape and absence of inventory, rather than relying on the synthetic
  harness's direct-handler HTTP status. Valid, absent/invalid/denied session,
  missing additional permissions, Origin/Forwarded, arbitrary key, malformed
  nonce, GET and final valid response are the twelve request cases.

The fixed managed allowlist is SwarmUI, Newtonsoft.Json, FreneticUtilities, LiteDB,
SixLabors.ImageSharp, LLamaSharp and its metadata dependencies
CommunityToolkit.HighPerformance, Microsoft.Bcl.AsyncInterfaces,
Microsoft.Extensions.AI.Abstractions, Microsoft.Extensions.Logging.Abstractions,
and System.Numerics.Tensors. Exact package/runtime asset names must match the
reviewed dependency declarations. Only the first four are compiler references;
the rest support constructor/type metadata at future execution. No directory-wide
host inventory, native runtime assets, models or configuration files are copied.
Individual files cap at 16 MiB and the managed set at 64 MiB. Missing/unqualified
dependencies stop preparation; execution must not search the installed host for
additional DLLs. .NET/ASP.NET runtime versions are fixed to 8.0.31 for execution.

Execution requires a separately reviewed preparation SHA-256 supplied explicitly,
plus the execution authorization switch. The reader hashes the same bounded bytes
it parses, enforces exact field/path sets and rechecks source, runner, host,
companion and harness identities. Merely editing a manifest's claimed harness hash
cannot authorize different code. No-clobber copies read from locked source handles;
copied inputs remain read-locked through child exit. All directory ancestors are
checked for reparse points before writes/start and after execution. Directory
ancestry itself is not held by native directory handles: concurrent privileged
directory replacement between those checks remains outside this fixture's proof.
Do not describe the run as immutable or run it alongside a directory mutator.

Raw stdout/stderr is drained and discarded. Only bounded aggregate result fields,
own process/server/module identities and check counts are retained; no inventory
bodies, session credentials or raw exception text. Failures retain an allowlisted
stage, request/check count and error category in the same synthetic result file;
the parent reports that aggregate on nonzero exit. Missing/invalid diagnostics
produce an explicit unqualified process-exit summary. Synthetic policy tests execute
containment, ancestor redirection, metadata/preparation tamper, no-clobber and
read-lock checks without loading any host assembly. Passing policy tests and an
offline compile do not constitute real dispatch qualification. The coordinator
must review the concrete compiled preparation before requesting execution authority.

**Approved execution result:** the exact reviewed preparation was executed once.
All **12 requests and 45 checks passed** through the real SwarmUI dispatcher,
including session/permission rejection and successful public extension prep and
registration. The retained owned process exited with code 0 after Kestrel and
synthetic-session cleanup. No retry, current-host API access, normal startup,
installation, backend/model/GPU work or download occurred. The four owned source
hashes and preparation hash matched immediately after the run.

The retained packet is
`.tmp/swarm-companion-real-host/b58cba03ce3140ef9c4122356f123b1e/`:
`approved-run-outcome.json` records the observed parent outcome, and
`run-73981c09392f426f97546e424272f22a/execution-result.json` contains only the
aggregate checks and owned identities. Preparation SHA-256 is
`8366cb7df4e41fea659a1986052d0df9355db786b5e4e7e1833472e121e8623d`.
The 11 source-policy tests and offline compile remain separate supporting evidence.
Swarm's normal extension build/load context, whole-host startup, installation and
recovery on the user's existing host remain unqualified; this isolated pass does
not relax any lifecycle, update, backup or native-memory authority boundary.
