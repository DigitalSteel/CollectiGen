# FLOW-04B1R2B2QI failed-observation recovery guidance

2026-10-28; base `74a3cfe1`; source candidate only, Q/F1 remains partial.
Product fit: preserve the current draft and explain an explicit next action after
a failed read, without automatic retry or new recovery/write authority.

## Existing path and correction

The failed-observation outcome previously forwarded only the raw exception to the
footer. This branch runs before its staging continuation. QI reuses the existing
FooterMessageBox warning summary and More Status disclosure. The short summary
says no detail was added and asks the user to resolve the source issue. Details
retain the exact reason and explain that this review left the existing draft
unchanged, changed saved sources may require reopening after preserving edits,
and the next review starts explicitly by selecting the Tag and Review Details.
It does not perform source repair, reopen, save or retry on the user's behalf.

Other cancellation, binding-change and continuation-error messages remain separate;
QI does not claim that failures after staging preserve an unchanged draft. No
exception classification, worker logic, writer, admission rule or callback changed.
The plan/scope and planner preview were retained before source edits. Both owned
source/test files were clean at entry; the large mixed editor stays untouched.

## Checks, review and limitations

Six revalidation cases per theme pass: light 9.82s, dark 9.66s. They include the
post-decision wait, cancellation, native participant change, failed final read,
explicit retry and existing pending-draft cancellation. The failed-read test now
checks summary, exact reason, preservation/reopen guidance and the visible More
Status disclosure. It confirms no automatic retry before the explicit control and
unchanged sidecar bytes. The earlier light six-case pass remains retained; the
final run adds disclosure coverage, not a distinct test total.

Reviewer heuristic inspected final light collapsed and expanded guidance plus dark
expanded guidance at 1920x1080. The summary fits the footer and the expanded reason
and next action are readable. Existing review controls remain reachable. The
mature comparison is the original footer/disclosure and retained preference-failure
pattern; no new status panel or command home. No new owned visual defect observed.
This is prepared synthetic source evidence, not novice study, gallery entry,
original-host execution or packaged visible acceptance. Other refusal paths,
actual preview/occurrence recognition, full keyboard/scaling and application-wide
shutdown remain open. Local message content does not trigger a new shared-shell
smoke; QG's historical smoke is not relabelled as current full-source acceptance.

The receipt pins source and artifacts; scratch forward/inverse restores exact
preimage bytes. No installed target or user data changed. Existing private/mixed
native closure still blocks deployment/export/CI; no version or public push claim.
Next: remaining Q/F1 refusal paths and actual preview recognition, then ordered
keyboard/scaling/application-wide owner shutdown. C3A, retained fixtures,
Root/Reader/probes, Local Only and shared caches stayed untouched. Codex is
up_to_date 26.1023.50603/build22391; no competing active owner found.
