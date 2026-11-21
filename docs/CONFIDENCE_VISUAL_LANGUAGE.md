# Confidence and issue visual language

CollectiGen uses one status language across image cards, Knowledge, Review Center, and future automation previews.

- **Red — Problem:** a blocking error, confirmed serious issue, or confidence below 50%.
- **Orange — Needs review:** a strong concern or confidence from 50% through 74%.
- **Yellow — Uncertain:** incomplete information or confidence from 75% through 89%.
- **Green — High confidence:** reviewed/ready information or confidence of at least 90%.
- **Blue — Selection:** a thin outer outline marks every selected image; the stronger outer outline marks the single image currently open in the inspector. The nested status border remains unchanged.
- **Neutral — Not evaluated:** no trustworthy overall assessment has been calculated yet.

Knowledge organization uses explicit semantic labels alongside this palette:
**Needs category** means no category is assigned, **Category assigned** means the
category is usable but richer reusable concept/relationship knowledge is still
absent, and **Structured** means that reusable structure exists. **Category
assigned** does not mean the chosen category has low confidence. Color continues
to signal the remaining completeness/review state and is never the only cue.

Color is never the only signal. Compact cards include a short status label and detailed tooltip, tables include a status or confidence column, the gallery header reports the selection count, and batch membership remains available through click, Ctrl-click, Shift-click, and keyboard-accessible controls. Image context menus stay focused on item-specific editing, viewing, file-location/path, and deliberate rerun actions rather than duplicating selection controls.

Setup provides a color-blind accessibility toggle that composes with every existing theme. It uses a color-vision-safe palette and reinforces the four statuses with distinct double, dashed, dotted, and solid borders. The setting applies immediately and persists across launches.

## Interaction rule

Visible buttons are reserved for page-wide and bulk operations. Item-specific convenience actions belong in right-click context menus, double-click behavior, and keyboard shortcuts. Context-menu actions must not be the only way to complete an important workflow.

User-facing action buttons use concise Title Case labels such as **Move to
Library**, **Import All**, **Select All**, and **Clear Selection**. Keep labels to
one through four words whenever the action remains unambiguous; put scope,
consequences, estimates, and specialist detail in the surrounding state,
tooltip, preview, or confirmation rather than turning the button into a
sentence. Longer labels are allowed only when shortening them would conceal a
materially different action or safety boundary. Use an ellipsis when activating
the button opens a dialog that requires another decision. New UI must reuse an
established action label when the behavior is the same instead of introducing a
page-local synonym or inconsistent capitalization.

Controls that operate on the membership of a visible group—including **Select
All**, **Clear Selection**, **Check All**, and **Uncheck All**—belong together at
the top-left of that group. Keep them visually attached to the group header or
its selection summary, in a predictable select/check-then-clear/uncheck order,
and preserve keyboard and accessible-name equivalents. Do not place these
controls below the content, among item-specific actions, or at unrelated page
edges merely because space is available. The selection action should precede the
content it affects and stay consistent across pages.

Editable image cards take keyboard focus: Enter performs the same universal
editor handoff as double-click, Space performs the normal selection action, and
the Menu key or Shift+F10 opens the same item-specific menu. An inspector does
not repeat an **Edit image data** button merely to compensate for a broken card
interaction. Readiness-sensitive completion actions use the shared evaluated
state behind the border and must revalidate it; they never infer safety from the
color itself.

Content sensitivity is separate from confidence status. Images above the saved
**Show without blur** level keep their normal status border but blur the preview;
ratings selected under **Apply Blur** also blur regardless of that level. Rating
preferences never remove images from gallery paging or selection.
Rating classification must never open sidecars on the window thread. While a
background check is pending, protected unknown previews fail safely as blurred,
with explicit checking text or a tooltip, then refresh from the shared cache.
An intentional reveal remains session-scoped according to the saved preference
and never changes confirmed Image Knowledge.

## Automation rule

High-confidence automation may apply reversible improvements automatically. Orange, yellow, conflicting, and unsupported cases remain easy to filter and review. Every automated change must preserve its reason, checkpoint, and undo information.
