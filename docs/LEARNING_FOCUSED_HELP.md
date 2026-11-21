# LRN-01G3 — focused contextual F1 source routing

Frozen 2026-10-29; parent G/H and LRN-01 remain incomplete.

The current Root Help action always prefers the page header. Five explicit
inline Help buttons already own narrower instructions and exact Learning IDs,
but F1 while editing those sections does not select them. Reuse these buttons,
their existing guide cache and Library entry; add no title/text guessing or
alternate reading service.

One bounded outcome: explicitly associate each of those five scopes with its
existing Help button. Resolve the nearest bound ancestor of the focused widget
within the active page/window, preserving the current page fallback elsewhere.
Native dialog sources use one stock window F1 shortcut; Root keeps its existing
Help action as the sole dispatch. Hidden/disabled/deleted Help and focus outside
the active page/window cannot hijack routing. Do not change drafts or selection.

Owned source: components.py shared resolver/binding, main_window.py dispatch,
and the five producer bindings in automation_page.py, pages.py,
image_data_editor.py and library_move_dialog.py. Preserve all unrelated hunks.
Single coordinator; no delegated or native actor work. Checks: focused synthetic
QMainWindow/shared-dialog F1 events, nearest scope/fallback, disabled/hidden/
deleted/foreign focus, guide reuse, five exact source identities, visible
Library/article/return continuity, unchanged draft and scoped storage. AST-only
checks connect native producer/Root source seams; they are not native execution.
Reuse prior content, storage, pack, geometry and G2 lifetime evidence only where
inputs remain unchanged. Inspect affected dark/light source states and retain
the partial journey receipt. Broad native shell and package gates stay held.

No TagManagerWindow, ImageDataEditor, LibraryMovePreviewDialog, native Reader,
normal profile/shared cache, Local Only material, retained fixture or probe may
be instantiated or inspected as data. No deployment/export/push qualification.
Product fit: F1 reaches the relevant existing instructions while the user's
working draft, image authority and recovery decisions remain with their owners.

## Source result

The frozen source run passed 67 checks in 55.91 seconds, covering all five
producer identities in both themes, actual synthetic F1 dispatch and exact
Library history, nearest-scope/page fallback, deleted/disabled/hidden bindings,
foreign-window exclusion, one dialog shortcut, existing inline Help and guide
navigation, G2 completion safety and three existing Feedback regressions.
Forty source captures were inspected with zero geometry findings. Native
producer/Root joins have AST evidence only. The synthetic page/dialog layout is
a harness, not a claim about the actual native owning screen.

The first two failures were test assumptions: the original guide title includes
Help, and a newly inserted synthetic section had not yet become visible before
F1. Corrected expectations/render readiness pass; both failures and exact test
snapshots remain retained. No application workaround was introduced for them.

The [review receipt](patches/LRN-01G3-source-review.json) pins the actual tested
working sources and artifacts. The narrow patch applies to HEAD and reverses in
scratch; unrelated source differences are excluded from the commit. This is
source recovery, not native rollback. Native Root/owners, full contextual
inventory, package/source closure, deployment, public push and CI stay open.
Next independent action: audit the remaining explicit contextual coverage
against the original LRN-01 acceptance matrix before adding further bindings.
