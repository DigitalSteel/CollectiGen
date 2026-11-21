# UI-06 goal-entry prototype for review

The user approved this direction on 2026-09-23. A bounded populated-Models
Start presentation is now implemented; the rest remains a proposal, not a
claim that all journeys pass. It uses the existing Models registry, model
import/recovery services, Rules editors and rule authorities. The current
[journey contract](UI_JOURNEYS.json) and
[usability audit](UI_USABILITY_AUDIT_2026-09-23.md) hold the open evidence.

## Models: choose the task before its mechanism

```text
Models
  What would you like to do?
  [Add models I already have]  [Choose models for a task]  [Manage storage]

  Add models I already have
    [One model file]  [A folder of models]  [An existing SwarmUI installation]
    Registration keeps files where they are; type and family are declarations.
    Next: inspect one file, preview a folder, or read the enrolled SwarmUI source.

  Browse registered models  [Search] [Filters] [Customize view…]
```

The populated Models Start now reveals the file/folder/SwarmUI choices after
**Add Models I Already Have**, with direct Browse, Planning and Storage routes.
Task-specific entries still bypass Start. The selected goal reveals only its
first decision and consequence. The current
model browser, folder review, provider acquisition, exact identity, storage and
recovery remain accessible through the same authority, not copied into a new
wizard store. The existing empty-state three-choice panel is a small first-use
slice of this proposal; it is not the populated-state redesign.

For a folder, the checked count **across every filter and page**, the
current-filter checked count, mixed type/family assignments, and held or
excluded files now lead into a final exact-scope review before bulk
registration. Type means what the file does; family
means its architecture/version. Detection is advisory. Optional organization
is a separate choice after file selection, requiring an explicit Images/Video
decision, saved destination readiness, exact source-to-destination preview
and a separate apply action. Keep Fast copies and SwarmUI folder sharing behind
advanced review.

## Rules & Automation: goal first, expert inventory one click away

```text
Rules & Automation
  What would you like to change?
  [Build training captions] [Screen incoming tags] [Flag conflicts]
  [Adjust automatic behavior]                 [Browse all rules…]

  Selected goal: Screen incoming tags
    Suppress future TXT, metadata or AI suggestions for a known tag.
    Confirmed image facts are not deleted.
    [Add screening rule]  [Existing screening rules]  [Customize…]

  Status / migration / recovery and active stop controls remain visible.
```

Keep this chooser **inside the existing Rules tab** and preserve the existing
Settings navigator, rule trees, editors and stores. Map captions to the
existing merge-rule inventory, incoming-tag screening to ignore rules,
conflicts to the existing diagnostic inventory/editor, and automatic behavior
to the existing settings section. `Browse all rules…` is the advanced route;
it must not be a separate authority. The chosen goal scopes both the visible
inventory and action targets. Clear or restore selection on a goal change so
a hidden selected rule can never be edited or deleted. Deep links and search
must reveal the relevant goal before focusing a rule. Do not call the page's
image-batch Undo a rule-edit undo.

The bounded goal entry is implemented with the existing inventories and editor.
Synthetic shell-entry captures and focused tests now cover the chooser, scoped
screening Add, visible failed-Save retry with the same draft, saved readback,
expert browse and conflict loading/retry. Reopen/cancel and changed-rule
reconciliation remain for the connected screening journey. Other rule types
can cross Automation and System Knowledge save authorities and need a separate
transactional correction before claiming equivalent failed-save recovery.

## Consistency and acceptance boundary

Both sections use the same order as the clearer Dashboard/Generate/Training
starts: goal → current scope/readiness → one next action → optional detail →
visible result/recovery. Advanced access stays one labeled step away, and
switching between guided and expert views never creates a second record or
discards deliberate choices. Departures are task-specific: Models needs
type/family and file-state review; Rules needs to preserve mixed rule
authorities and selection safety.

The user approved this direction; compare each bounded production slice with
the current 1080p novice and expert states. Continue real entry → decision →
saved result → cancel/stale recovery for Models folder/SwarmUI import and an
incoming-tag screening rule. Synthetic captures and component tests do not
substitute for first-time-user comprehension or live model execution.
