# Final Close caller custody correction

The user authorized caller-only source reconciliation after checkpoint961a44fa.
The final Boolean drain guard now runs after existing page/scan vetoes and before
settings persistence, event unsubscription, task cancellation, preparation and
queued-action cleanup. False or unconfirmed drain refuses Close, retaining those
owners and explaining that the user can deliberately try Close again after drain.
True performs the original cleanup once. There is no automatic Close replay.

## Frozen outcome and final evaluation

Six first-run focused cases pass: False/None retention, True cleanup, explicit
False-to-True retry, and stock Qt Close/warning in light/dark. The two inspected
warning captures clearly describe the retained window and next action. The Qt
harness uses the exact closeEvent AST on a generic QWidget with inert owners;
it does not construct MainWindow/Root, AppState, readers, jobs or real libraries.
The component tests verify callback and queued-item identities and cleanup order.
Only the final caller ordering changes. Earlier page/scan gate AST is unchanged;
prior detached producer/caller and page evidence is reused without recampaign.

Exact inverse proofs restore every byte of the dirty MainWindow preimage and
manifest preimage. The committed candidate starts at clean HEAD and includes
only this caller correction and one new test inclusion row. The excluded dirty
AppState Metadata work retains its exact SHA. The old late-guard reference patch
remains historical evidence, not the corrected admission-ready patch.

The previous admission added an unchecked QO despite an existing completed QO.
This correction is uniquely FLOW-04B1R2B2QO1; historical completed QO stays intact.
QO1's source deliverable is complete; global native/actual-worker custody and
parent acceptance remain open. No independent new defect was observed.

## UI review and boundaries

Coordinator New User Workflow heuristic: the existing stock warning states why
Close stopped, that the window remains open, and when to retry. OK acknowledges;
it does not imply completion or replay. The closest mature comparison is the
existing page-level Close veto/warning pattern. No new command or clutter is added.
These are small generated warning captures, not full-shell 1080p acceptance.
Original MainWindow entry, actual editor/job drain, physical retirement, native
focus, DPI/AT and independent novice acceptance remain untested and incomplete.

Source-only checkpoint: no deployment, installed artifact, runtime rollback,
package/export/push/CI or version qualification. Exact source inverse is the local
recovery boundary; no claim of a qualified deployed rollback artifact. C3A stays
blocked; retained fixtures and private/default/Local Only data remain untouched.
Next action: the existing authorized queue may select independent source work;
actual global-close acceptance requires its separately bounded host/owner evidence.
Product fit: retain pending callbacks/actions during refused Close by reusing the
canonical Boolean drain, stock warning and original cleanup authority.

## Organizer runtime delivery — November 3, 2026

The completed caller-only correction is now delivered in
[Organizer a.0.4.8](https://github.com/DigitalSteel/CollectiGen/releases/tag/collectigen.media-organizer/v0.4.8-alpha.1),
public source `f9e832457aa4dd62690f533c0e84f2850fe95bdd`. Six exact packaged
caller/stock Qt warning cases, original idle startup/save/reopen/Close, signed
archive/source correspondence, stale update refusal, authenticated prior rollback
and anonymous published-asset/feed checks pass. AppState and all earlier Close
gates remain byte/AST unchanged; unrelated private MainWindow work is untouched.
[Delivery evidence](patches/REL-02P1-QO1-organizer-delivery.json) retains the exact
source/artifact identities and limits. Inert-owner refusal tests do not qualify
actual active editor/reader/job retirement, native focus or the full parent.
Original source-only statements above describe that earlier checkpoint. C3A
remains blocked; fixtures and installed/default/private data remain untouched.
