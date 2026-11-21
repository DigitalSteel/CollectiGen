# FLOW-01B visible baseline reconciliation

Bounded reconciliation completed 2026-10-28 against ffeb7d53. FLOW-01B and
FLOW-01 remain incomplete. The existing real Organizer shell test passed once
in 47.22 seconds with a fresh isolated synthetic profile. It exercises visible
collection creation/membership, review, failed draft-save retry, saved draft
reopen and canonical bound package export. The package result verifies the
original collection binding. No production source change was needed for that
baseline, and no Root/Reader/backend/model trial occurred.

Product fit: extend the existing Training route only where exact typed
preparation continuity is missing; preserve the single draft/package writers,
collection authority and user-selected export/privacy decisions.

## Concrete missing connection

Current visible Save Draft delegates to save_plan and CollectionTrainingDraftStore;
reopen restores its bound collection snapshot. The Dataset/Training/review and
workspace consumers do not call ProfileCompanionDraftStore.save_preparation or
reload_preparation. FLOW-01A qualifies those APIs independently; the passing
shell baseline does not connect a typed preparation companion to the delivered
package and reopened draft. A collection-bound draft is useful existing behavior,
but it is not evidence of that additional typed handoff. Do not replace it.

FLOW-01B1 owns the finite missing integration: use the existing reviewed exact
collection version and explicitly selected supported preparation profile, bind
the same reviewed package/intent evidence, save/read back the typed companion
through the canonical draft authority, and restore the exact companion/version
on deliberate saved-draft reopen. Preserve legacy drafts and resource/unsupported
profile holds. Do not silently pick a recipe, strip a binding, overwrite another
draft or register a run. Reuse core/collection_training_drafts.py,
core/training_profile_companions.py and current Dataset/Training review consumers;
freeze exact owned hunks after dependency inspection before implementation.
If accepted package identity needs an additive companion field, preserve unknown
fields and old schema compatibility; do not invent another exporter/store.

## Inspected source-component captures and findings

Five dark 1920x1080 captures were inspected in order: empty Training, collection
needing images, plan review, failed draft-save retry and reopened draft. Evaluation
is reviewer heuristic, not a novice user study. Closest reference is the existing
Training saved-draft/package route and the journey's Generate request landing.

The empty state has a clear single Manage Collections primary action. The empty
collection row explains zero saved images and offers Add Images in Dataset as
the relevant next step. The plan retains the collection name and frozen counts,
with evidence/details available separately. Save failure explicitly states the
plan remains and names Save Draft to retry; reopened state distinguishes current
evidence from the saved snapshot.

**B-HIER-01 (medium, in-scope, unresolved):** plan-review and failed-save states
say Review Permission or Save Draft is next, while Continue to Package retains
the strongest primary-action styling. The user must reconcile competing cues.
Retain legitimate preview/save branches, but align primary emphasis with the
current required/recovery action. Route this narrow hierarchy correction with
B1's affected review state rather than creating an unrelated UI redesign.

**Visual clutter:** the inspected default view keeps exact-details tabs disclosed
and a bounded candidate table; no blanket layout rewrite is justified. Repeated
bottom guidance and several action homes still require comparison during B1's
full review. These are heuristic observations, not full novice acceptance.
Keyboard/scaling beyond 1080p, light theme, package completion/recovery captures,
typed companion completion, deliberate slow-phase activity/elapsed/Cancel and
stale visible recovery are not reviewed. Six other baseline captures are retained
but uninspected. No delayed-feedback pass is inferred from the fast shell test.

## Evidence and next action

The [receipt](patches/FLOW-01B-reconciliation.json) pins source, runner, XML,
captures and findings. A partial New User Workflow review receipt is checked by
the stock journey gate; its expected incomplete result is retained. This is
source-component baseline evidence, not packaged acceptance or a normal-profile
launch. The synthetic test uses private handlers to prepare some state and direct
field assignment in the package dialog; those portions do not establish full
visible-control journey acceptance despite the successful export assertion.

Next bounded action: FLOW-01B1 typed companion integration and the scoped action
hierarchy finding, then FLOW-01B's full visible/saved/stale/Cancel/recovery and
novice review. No public push/deployment/version change applies to this
evaluation-only checkpoint. C3A, 08C, 07B application and 10B holds stay intact;
retained fixtures and shared caches were not accessed.
