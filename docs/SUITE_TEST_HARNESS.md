# CollectiGen suite test harness coverage

Owner: `QAHAR-01` in [ROADMAP](ROADMAP.md). This index reuses the existing
verification and acceptance tools; it is not another backlog or release gate.

## What is valid

`tools/suite-harness.json` maps 19 areas to named pytest suites, explicit harness
definitions, goal-led UI journeys, standalone component manifests, roadmap owners
and required evidence levels. `tools/suite_harness.py` validates that mapping using
the canonical `tools/test_suites.py` inventory and `tools/ui_journey_contract.py`.
It does not import application owners, inspect installed resources/live libraries,
launch applications, download models, contact providers or qualify releases.

The October 24, 2026 audit resolves all 28 previously unassigned test modules.
The current inventory has 1,077 canonical modules across 44 named suites, all
three declared standalone components and all 101 UI journeys. Harness regression
checks pass. These are registration and infrastructure results, not a claim that
all 1,077 modules or all application workflows ran successfully in this task.

Three unattended live-model recipe gaps are explicit: image generation, local-AI
workflows and Model Chat. Their present references are source/admission or
metadata-only harnesses, not live inference executors. They are registered gaps
under `QAHAR-02` through `QAHAR-04`, not completed hardware coverage.

The existing journey manifest honestly reports **95 partial and six planned**
routes, with zero declared passing routes. This work preserves those states.
Do not turn a valid registry, source fixture or build into native/packaged/visual
acceptance. Qualification records remain with their original owners and artifacts.

## Coverage areas

| Area ID | Scope |
| --- | --- |
| `manager` | Suite Manager discovery, connections, admitted install/update/recovery and original native ownership |
| `encyclopedia` | Reader/catalog startup, selected editing, defaults, root integrity and independent updates |
| `organizer` | Standalone Organizer, source entry, saved knowledge and hosted Encyclopedia handoffs |
| `library-preparation` | Ingest/Dataset selection, inventory, queues, preparation and training projections |
| `knowledge` | Tags, categories, identities, relationships, rules, native catalogs and Knowledge Packs |
| `history-storage` | Locations, moves, metadata, history, selective recovery and concurrency |
| `trainer` | Collections, plans/packages, adapters, experiments, checkpoints and Merge boundaries |
| `generation-image` | Requests, planning, regeneration, results and unreviewed Ingest return |
| `video` | Temporal data, decoding/playback, generation and separate video-training targets |
| `models-ai` | Resource identity, selected providers, acquisition, placement and local-AI readiness |
| `derivatives` | File formats, resolution, resizing, restoration, edits and derivative lineage |
| `shell-setup` | Shell, navigation, settings, startup, onboarding and dependency recovery |
| `automation-safety` | Rule ownership, review decisions, raw evidence and content/privacy safeguards |
| `learning` | Offline guidance, contextual Help and version-aware instructional search |
| `shared-foundations` | Capability contracts, inventories, physical resources, queues and cross-app coordination |
| `release` | Public source, licenses/trust, package closure, migrations, updates and recovery |
| `model-chat` | Chat, streaming/cancellation and direct-GGUF/owned-provider admission |
| `diagnostics` | Original error/outcome evidence, selected support export and sharing boundaries |
| `tooling` | Roadmap, test infrastructure, acceptance-driver and evidence integrity |

The catalog also assigns these cross-cutting aspects: function, persistence,
startup/shutdown, cancellation, concurrency, recovery, migration, offline/privacy,
visual/accessibility, scale/performance, packaging, updates, integrations, hardware
AI, lineage, security/licenses, cross-app behavior and diagnostics. Assignment is
accountability, not proof that every edge case or external configuration is tested.

## Choose the smallest appropriate run

Use the project interpreter, current instructions and synthetic fixtures.

```powershell
# Read-only routing/reference audit; no test or app execution.
.\.venv\Scripts\python.exe tools/suite_harness.py

# Machine-readable report, with pending evidence and limits retained.
.\.venv\Scripts\python.exe tools/suite_harness.py --json

# Inspect one area's source command, modules and additional gates.
.\.venv\Scripts\python.exe tools/suite_harness.py --area organizer --json

# Check canonical domain assignments independently.
.\.venv\Scripts\python.exe tools/test_suites.py validate

# Deliberate focused source-domain example; native tests remain opt-in.
.\.venv\Scripts\python.exe tools/test_suites.py run acceptance-harness
```

Area plans can contain many modules. They are domain inventories, not commands
to replay a broad suite for every patch. For an implementation, first use the
existing `tools/test_suites.py plan` and `checkpoint --owned-only` on exact owned
paths; choose focused checks under [TEST_MAINTENANCE](TEST_MAINTENANCE.md). Reuse
matching unchanged receipts, retain failures and name broader gates only when
their inputs or required contract change. The suite validator now selects all
domains from one discovered canonical inventory without changing membership.

`--require-journeys-passing` makes pending journey declarations fail explicitly.
It does not certify execution or qualify a release even when all declarations
eventually pass. The ordinary audit can pass while that stronger requirement
fails; this is deliberate and prevents a green inventory from hiding open work.
Likewise, `--require-executable-gates` fails for planning-only or missing live
recipes. Each gate declares its mode (source fixture, semantic driver, visual
runner, exact qualifier, producer, release gate or missing recipe). A hardware
gate cannot be labelled a source fixture. Tool names alone establish no execution
capability: the protected-video planner is inert, and the separate offline Wan
qualifier is restricted to its exact previously reviewed inputs and authority.

## Keep evidence levels distinct

| Level | Existing harness and acceptance boundary |
| --- | --- |
| Source/contracts | Named pytest suites; deterministic synthetic assertions and explicit optional-runtime skips |
| Actual source entry | Existing Organizer/hosted and connected Qt entry drivers, with explicit disposable profile and original job/drain checks |
| Native controls | [Process-bound acceptance harness](MANAGER_ACCEPTANCE_HARNESS.md), exact original supervisor/process/birth, finite stage and synthetic sentinel; no desktop input |
| Saved state/recovery | Canonical file/database writers with exact backups, stale guards, cancellation, restart and read-back; defer locked-file comparison until the proper owner settles |
| Visual/accessibility | Existing Qt visual runners and `UI_JOURNEYS.json`; pinned inspected states, primary-action clarity, delays, supported 1080p and required human interpretation |
| Exact packaged | Stock builders and qualification recipes; actual distributed artifact, startup/Close, dependency/import closure, trust, preservation and original native retirement |
| Hardware/model | Existing family-specific qualifiers with exact resources, inputs, settings, outcomes, memory and drain; doubles/metadata are insufficient |
| Scale/offline/privacy/release | Existing named scale and blocked/unavailable/recovery/export/license gates; synthetic data and source manifests rather than live/private libraries |

The native driver handles Qt controls and restricted standard file-dialog fields;
it does not inject an application test server or bypass user-facing transaction
admission. Screenshots, model quality, all third-party backends and every display
configuration are not inferred from accessibility success. GPU/model execution,
downloads, private data and publication retain their own authority boundaries.
SDXL, Anima, Krea 2, MiniMax H3, Wan2.2, LTX and Hunyuan generation/training paths
must retain separate exact-family/method qualification. External adapters remain
independent from optional CollectiGen-owned executors.

## Prevent future coverage drift

The audit fails for a new canonical test with no domain, an unowned named suite,
an unassigned or multiply owned UI journey, a new standalone component manifest
with no area, missing/unsafe harness paths, duplicate IDs, missing roadmap owners
or a cross-cutting aspect with no accountable area. Catalog fields cannot declare
a gate "passed"; executable/visual/release evidence must come from the original
validators and receipts. Adding an area is not permission to start a new lane.

Add new behavior to its owning roadmap item, test suite and applicable journey;
update only the affected catalog row. If a route is not implemented, keep it
planned/partial with a bounded next action rather than creating fake acceptance.
Pure contracts or release/tooling areas need not invent UI journeys. Conversely,
an existing journey cannot disappear merely because its component is modularized.

## Verification and remaining work

Final routing/reference regressions: 74 passed in 39.22 seconds; all 12 roadmap
checks also passed. The read-only
audit measured 0.82 seconds on this checkout; timings are observations, not a
performance guarantee. The source-only first attempt was interrupted to remove
repeated inventory discovery, and is not counted as a passing run.

Checkpoint consumer verification exposed a real failure-path gap: a Windows
cleanup refusal escaped before a timeout result was returned. The runner now
records `cleanup_unconfirmed`, the diagnostic child PID and error type, never
retries, and stops further checks. That PID is diagnostic information, not
authority to adopt or kill a process. All 44 checkpoint checks pass under valid
Windows process permissions, including actual timeout cleanup and simulated
denied/unfinished cleanup. The original sandbox permission failure is retained;
no successful drain is inferred from a failed cleanup command or from root exit.

All 29 modules in the newly registered domains collected successfully without
executing their test bodies. The global bug audit still reports the pre-existing
`BUG-317` nonstandard status under the Manager owner; comparison with the starting
backlog shows zero new status errors. That gate is not waived or called passed.

The unchanged accessibility driver retains the separately tested 17-check native
fixture and original Reader stage evidence; no production window or model was
started for this coverage task. Existing full `SUITE-02` update/rollback remains
open. Broader acceptance proceeds area by area under the linked roadmap owners,
not through another suite-wide refactor or an automatic full-run loop. All new
gaps found by execution must be triaged there, not hidden by this inventory.

Evidence applies to the tested shared source snapshot. Twenty existing named-suite
definitions and other referenced application work are outside this task's narrow
commit and remain uncommitted with their original owners. No clean-export,
distributed-package or GitHub publication validation is inferred from this audit.
