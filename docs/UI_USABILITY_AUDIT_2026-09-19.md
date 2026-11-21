# Current UI usability audit — 2026-09-19

## Scope and evidence boundary

This bounded audit applies the goal-led review contract to the current Models
workspace first because the user identified it as the clearest offender and the
remaining Codex allowance was one percent. It inspected current source plus the
15 retained supported-1080p dark/light captures in
`.tmp/models-management-ui-v6/report.json`. Those captures still represent the
management layout: the later browser change only cancels deferred scrolling on
close, while the later workspace change connects an explicit artwork action.
Their source hashes are nevertheless no longer exact, so they are retained as
provisional layout evidence rather than fresh completion evidence. After the
bounded correction, four exact-source states were refreshed in
`.tmp/ui-usability-models-20260919/report.json`: Local Models, Provider Evidence,
Storage and Add Model Files. All four have zero geometry findings and were
visually inspected; they remain component/layout evidence, not journey proof.

The captures have zero recorded geometry issues, but the runner reaches many
states with direct tab/index selection and private helpers. They prove rendering
and component states, not discoverability or a complete user journey. No live
library, Local Only data, model execution, download or file mutation was used.

Focused verification passed the three directly affected checks for section
switching, single-file disclosure and the four-state 1080p capture (`3 passed`).
Six adjacent checks also passed for selection/draft preservation, saved layouts,
folder filtering, command search and busy-state navigation (`6 passed`).
The targeted documentation audit also passed with zero broken links or duplicate
paragraphs. A broader direct-module run reached all 80 test progress marks but
did not return a clean pytest completion summary after Qt teardown, so it is not
counted as passing evidence; the continuation should retain the focused results
and revisit the existing native teardown boundary only if a reproducible failure
appears before teardown.

## Findings and work to do

### P1 — Make Models lead with user goals (`MOD-01`, `UI-06`)

**Observed:** Local Models combines section tabs, a dense command ribbon, detail
tabs, browser layout/folder controls and bottom actions. "Verify Selected Model"
is visually primary while adding an existing model is split among Inspect File,
Review Known Folders, folder scanning and SwarmUI import. A first-time user must
translate implementation concepts into a route before acting.

**Do:** replace the default with a small goal-led start/empty-state layer:
"Add models I already have", "Choose models for a task", and "Manage storage or
recovery". Keep the registered-model browser directly available for returning
users. Each goal must return to the same selection, notes and registry authority;
do not create a second catalog or settings model. Reuse the mature Ingest pattern
of purpose, scope, readiness, consequence and one next action.

### P1 — Prove real user journeys instead of only UI states (`MOD-01`, `UI-06`)

**Observed:** `tools/model_workflow_visual.py` commonly uses `setCurrentIndex`,
private handlers and injected state. The retained evidence is broad and useful,
but cannot show that a user can find the right entry, understand the next action,
complete the goal and recover.

**Do:** implement the first `docs/UI_JOURNEYS.json` route,
`models-register-existing-model`, through visible application controls. Capture
ordered start, decision, completion and stale/interrupted recovery states. Add a
second route that opens expert assignment/details from the same draft and returns
without losing choices. Only then move its automation state beyond `planned`.

### P1 — Reduce default-surface control density (`MOD-01`, `UI-06`)

**Observed:** registration declarations, view mode, density, ordering, folder
navigation, descendant depth and relationship detail can appear together. Most
are valid expert tools, but collectively they compete with search, selection and
the next task.

**Do:** keep search, model selection and the relevant primary action visible.
Move view density/order/depth and raw identity options behind one discoverable
"Customize view" or "Details" disclosure, preserving current saved preferences.
Show family/type declarations only while inspecting or registering files. Provide
restore-to-default without changing registry data.

**Completed in this audit:** family/type declarations are now hidden during
ordinary browsing and reappear for single-file inspection or Add Model Files.

### P1 — Give each Models section its own orientation (`MOD-01`, `UI-06`)

**Observed:** Provider Evidence, Planning and Storage reused Local Models copy.
The Storage capture therefore instructed the user to add/register files while
showing storage controls and a largely empty body.

**Do:** explain each section's goal, authority and next action in plain language.
Storage should lead with set locations, organize, prepare Fast copies and recover;
Provider Evidence should lead with cached evidence and explicit network consent;
Planning should lead with a goal and reviewed recommendation.

**Completed in this audit:** the four section contexts now change with the active
ribbon group and state their specific authority and next action.

### P2 — Converge Models layout and language with mature sections (`UI-06`)

**Observed:** Models uses more simultaneous navigation layers and denser command
language than Ingest/Dataset. Terms such as SHA-256, declarations, retained
acquisition, exact identity and compatibility are accurate but often precede the
plain-language consequence. Storage also has substantial unused body space while
important goals remain in the ribbon.

**Do:** compare one fresh Models state beside current Ingest and Generate states.
Align section title/context placement, primary-action location, status/recovery
placement, spacing and empty-state behavior. Keep exact identity and recovery
details one disclosure away. Document only user-meaningful departures.

### P2 — Audit the remaining main sections with the same lens (`UI-06`)

**Observed:** this allowance-bounded pass did not claim a current all-sections
review. Historical full-app geometry evidence is useful but predates later UI
changes and does not test goal comprehension.

**Do:** continue in this order: Generate/Remix, Training/Dataset, Ingest, then
Metadata/Tags/Knowledge and Settings. For each section, sample the default,
populated, error/recovery and expert-disclosure states; compare its nearest mature
reference; record in-scope fixes and route other findings. Reuse exact-hash fresh
captures and rerun only affected states.

## Continuation checkpoint

1. **Completed:** finish and verify the small Models context/disclosure change
   recorded above.
2. **Next:** retain the four fresh affected captures. Add only the missing single-file
   inspection and Planning captures when that continuation changes or reviews
   those states; do not rerun the full matrix.
3. Implement the visible-control `models-register-existing-model` journey and
   retain its ordered evidence. Keep it `planned` until all required evidence
   exists.
4. Use that result to design the goal-led Models landing layer, then obtain the
   consolidated user workflow-direction review required by `UI-06`.
5. Resume the remaining-section audit in the order above when usage is available.

The safe stopping boundary after step 1 has been reached. No data model, registry
authority, storage action, acquisition or execution behavior changed in that
slice.
