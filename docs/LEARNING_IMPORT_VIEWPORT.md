# Readable expanded import options

H11 Plan complete;H11A source layout implemented,Evaluate partial.
Date:2026-10-31. [Frozen criteria](LEARNING_IMPORT_VIEWPORT_PLAN.json) and
[partial review](patches/LRN-01H11A-source-review.json). Full LRN/G/H stay open.

The main import review now uses120pxminimums for both tables and a stock
noncollapsing splitter. This follows existing ModelWorkspace table minima and
ImageDataEditor/Ingest noncollapsing splitter patterns. No new component,
workflow,store,controller or hidden import action. The specific G65B1 cramped
expanded-choice-table finding is corrected for the tested supported source states;
UI-06's integrated generation/concept redesign and its reviews are untouched.

The four baseline cases failed:expanded choice viewport35pxat13px/row could not
show3rows,and explicit splitter collapse reached0px. Three stock constructor
calls made both tables readable,but actual Windows geometry exposed an offscreen
footer:frame[340,281,1220,873]outside1920x1032workarea. Local position correction
on existing disclosures initially undershifted26px,including after queueing.
Rather than guessing an offset,a bounded trace compared both Qt APIs:Widget
frame847pxand complete Windowframe873px simultaneously. The helper now uses
the complete Windowframe,falling back only without a window handle. It shifts
an overflowing frame into the current workarea without resizing or saving
settings. Receiver-owned0mscallbacks run after disclosure layout;hidden/closed
owners return immediately. Existing context-owned QTimer patterns are reused.

Final6focused cases pass:both-theme visible options/details/Help/return,
both-theme minimum-collapse attempts,queued Close,and an independent Widget-vs-
Window mismatch regression. Final Windows run passes4cases/8inspected captures.
Both viewports are92pxat20px/row with options/details open. Decorated frame873px
for options and960pxwith exact details fits the1032pxworkarea in both themes.
Selection of choice3and step2,review/options and footer remain intact. Closing
disclosures retains the grown window instead of automatically shrinking it;
additional table space stays on screen. No full old reading/progress/guard or
corpus matrix was replayed. All baseline and three native bounds failures remain
retained;the failed RESULT files were emitted before the uncaught assertion hook,
so empty errors fields are not treated as success. Logs/case counts/geometry
establish their failure. Only final visual04 is accepted as clean current capture.

Source proof removes the five constructor statements,the local position helper
and QTimer import and obtains the exact prior module AST. Every guard,lifetime,
worker,operation callback,leaf and data method is unchanged. Help bodies,all79
topics/rev61/72contexts and shipped snapshot remain byte-exact. Two-file source-
copy inverse/forward recovery passes;this is not model/receipt/data recovery.
Current pins and geometry:`.tmp/lrn-full/h11/source-proof.json`,
`visual04/RESULT.json`,`visual-review.json`,`recovery.json` and linked receipt.

The supplied acquisition/Ready/source-not-read scene is a layout fixture,not
actual approval,verification,download or readiness. An injected organization
projection avoids registry/model reads. Actual Models entry,smaller displays,
all fonts/scales/accessibility,independent novice/editorial comprehension,
broader options density,native/package/private/source composition and real
recovery remain unqualified. C3A,retained fixtures and Local Only are untouched.
No actual source/model/receipt/import/provider/Fast/native recovery operation,
real profile/preferences,Root/Reader/probe/reset or deployment/export/push/CI.

Product fit:keep exact choices and consequences visible beside expert options,
using stock Qt while preserving selection and all canonical import/recovery
authority. Source checkpoint only;no runnable version bump or release claim.
Next:continue dependency-safe LRN work using retained queue/ownership evidence;
do not repeat unchanged geometry or settled blocked trials.
