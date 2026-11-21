# SUITE-11 routing and platform dispositions

Planning/evaluation complete 2026-10-28 against 8ec60f0c. No candidate is applied
and no backend, application, Linux host or network endpoint is executed.

Product fit: reuse exact existing backend connection and generation ownership;
keep optional resource observations distinct from execution, sharing, fit and
scheduling authority. Avoid a second resolver or an unqualified platform claim.

## Separate dispositions

| Proposal | Evidence and current owner | Disposition |
| --- | --- | --- |
| Shared metadata routing | metadata_binding.py and metadata_setup.py use ExistingBackend/SharedBackendResolver; manager_ollama_runtime.py and manager_ollama_service.py consume the same operation/admission contracts | **Adopt existing source disposition.** These consumers and routing source match SUITE-03/R17 pins. Do not reapply or rename merely because the module ends in candidate. |
| Swarm image translation interface | swarm_translation.py exposes bounded wire request/result/evidence translation. core/generation_execution.py::SwarmLocalAdapter separately owns current managed-local generation compatibility/execution | **Narrow to existing pure interface; defer runtime consumer integration.** No missing consumer requirement is established that warrants replacing the generation adapter. Interface fixtures do not grant inference or network authority. |
| Linux resource extension | local_resources.py still defaults to windows_metrics. The proposal patch passes stock forward context check and fails reverse check; parser source matches SUITE-03 but is not R17-qualified | **Explicitly defer platform integration.** No admitted Linux target or target-host evidence is available. Keep candidate unapplied and Linux support unclaimed. |

SharedBackendResolver.resolve accepts only backend.metadata, requires explicit
endpoint_network_allowed, exact typed owner/backend identity and unambiguous
configured registration, and validates the existing client binding. It does not
read another app's settings or grant cross-app permissions. The Swarm read route
reuses the registered client's immutable operation receiver, binding, limits and
session. Adoption is not inference readiness or evidence that every possible
consumer is integrated.

The translation interface's HostPolicy is supplied by a trusted host, not derived
from response/request assertions. Current SwarmLocalAdapter already handles
managed-local compatibility and request execution. No automatic migration,
duplicate transport/session or global scheduler is justified by a candidate
filename. A future accepted consumer needs one explicit owner, concrete unmet
requirement, existing transport/identity mapping, frozen request/result lineage
and independent stale/cancel/recovery tests before implementation. No such new
consumer is accepted here; GEN-09 and its family-specific acceptance stay open.

Linux's candidate uses bounded /proc/stat and /proc/meminfo parsing, conservative
unknown states and explicit proc-visible scope. Those observations are not
cgroup allocation limits, reservations, capacity or workload admission. Windows
inspection and patch applicability cannot establish Linux runtime correctness.
Before any later platform child is accepted, identify an authorized Linux host,
exact source/artifact and bounded read scope; define real sampling/unknown/error,
freshness/cancellation and unchanged Windows-reader checks. No remote worker,
SSH access, platform install or host discovery follows from this disposition.

## Evidence, completion and next item

The [receipt](patches/SUITE-11-plan.json) pins all inspected sources/contracts,
the SUITE-03 comparison, and patch-check results. Seven relevant current source
pins match that adoption audit: four metadata/runtime consumers, shared routing,
local resources and the Linux parser. The Linux parser's historical audit marks
it non-R17; no acceptance is transferred. No pytest, source mutation, candidate
execution, fixture access or native probe occurred. The stock patch checks are
read-only and leave canonical resource-provider bytes unchanged.

SUITE-11's required proposal dispositions are complete. There is no accepted
missing integration requiring an implementation child; deferred proposals retain
their explicit prerequisites instead of generating speculative work. Next
independent item: FLOW-01 collection-version-to-Trainer handoff planning. C3A,
08C, 07B application acceptance and 10B distribution prerequisites remain held.
