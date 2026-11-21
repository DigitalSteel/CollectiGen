# FLOW-04B1R2B2QL observation refusal guidance

2026-10-28; base `bc8ce741`; source candidate only; parent Q stays partial.
Product fit: preserve the image draft and give a consistent explicit next action
when preparation or observation refuses to proceed, retaining the exact reason.

## Reuse and exact boundary

QI already supplies the required stock FooterMessageBox warning summary and More
Status disclosure for failed worker reads. QL extracts that presentation into one
small local helper and routes the existing preparation, draft/snapshot mismatch,
policy mismatch and delivery-revalidation refusals through it. It changes no guard,
exception class, request, decision, dispatch, staging or writer logic. Raw reasons
stay verbatim, including existing review-again wording. The shared guidance adds
source resolution and preserving unsaved edits before reopening changed sources.

Only paths before staging mutation use the helper. Cancellation remains the
ordinary cancellation notice. The continuation exception still asks the user to
inspect pending changes before saving; it does not promise no change. No automatic
retry, repair, reload or new controller is introduced. Scope and check mapping were
frozen before source edits; the existing footer satisfies this presentation gap.

## Verification and review

Fifteen focused observation/revalidation cases pass per theme: light 18.75s, dark
15.95s. New preparation failure evidence verifies no worker dispatch, clean draft,
unchanged sidecar/image and visible summary/expanded reason. The changed live
binding case now inspects the same recovery disclosure and unchanged pending state/
sidecar. Existing cases retain explicit retry, scope/Save/reopen, final-read waits,
cancellation, stale participant holds, pending-draft preservation and QK's saved-ID
discriminator. The snapshot/policy comparison call sites are statically reviewed;
no additional claim of independent native execution for each guard is made.

Reviewer heuristic inspected light preparation summary/details and dark changed-
binding expanded details at 1920x1080. Summary and reason fit; review/Close controls
stay reachable. Existing preference-failure/footer disclosure is the mature
comparison. No new owned clipping/confusion observed. These are prepared source
components, not a full novice/advanced study, actual object recognition, ordered
keyboard/scaling, global owner shutdown or packaged visible acceptance.

No shared theme, shell or navigation changed, so no new seven-page smoke trigger.
There is no full-suite or deployment claim. Scratch forward/inverse reproduces
candidate and original source bytes exactly; receipt pins sources, artifacts and
recovery. Existing private/mixed native closure still holds deployment/export/CI;
no application version or public push claim. Source helper/test files were clean
at entry; unrelated mixed editor work remains untouched.

Next: Q actual preview/occurrence recognition, then ordered keyboard/scaling and
application-wide owner shutdown; Save custody remains S. C3A, retained fixtures,
Root/Reader/probes, Local Only and shared caches stayed untouched. Other active
chat work is in a different project. SUITE-07B visible no-probe, SUITE-08C relay
and SUITE-10B immutable export/actor holds remain. Codex is up_to_date
26.1023.51421/build22530.
