# FLOW-04B1R2B2QE retained Close wording

2026-10-28; source base `5240ddb5`. Source candidate, not full Q acceptance.
Product fit: the preference owner's Close hint now describes waiting for publication
instead of suggesting that its native write will be interrupted.

## Stock binding and narrow change

WindowJobProgress already accepts an externally wired action and a physical-drain
guard. Its unconditional stop tooltip did not describe QPR's retained Close action.
The binding now accepts optional cancel_tooltip wording. Omission preserves the
existing generic stop wording and cancellation behavior. Explicit wording is held
through refresh and terminal cleanup, then the original control tooltip is restored.
An accepted later attachment also clears the previous override; a rejected active
attachment leaves the current action/hint alone. Late finish callbacks still check
task identity. No callback, cancellation flag, scheduler or writer behavior changes.

The preference owner supplies: Close this editor after recent-Tag saving finishes;
the write is not interrupted. The visible Close After Recent Tags label and its
existing drain/discard behavior are unchanged. This is a text-contract option on
the existing shared component, not a new progress component or alternate writer.

## Checks and review

- Progress UI/drain: 12 passed in 2.62s. Custom/default wording, repeated refresh,
  delayed-drain retention, rejected reattachment, restoration and a following
  default attachment pass. Existing real cleanup-drain tests remain in the run;
  the new hint unit also uses a controlled nonblocking guard for its combinations.
- Preference editor: 9 passed per theme, dark 14.95s and light 14.66s. During the
  real delayed native write, the exact non-interruption hint survives refresh;
  after settlement the original hint returns. Both Close routes, global cancel,
  explicit retry, unknown-result hold, local preferences and Undo remain covered.
- Shared main-page smoke ran serially after those tests: nine captures, zero
  reported layout issues. Its logical viewport is 1920x1040 with 2x physical PNGs.
  Generate/Setup progress surfaces were inspected for default presentation drift.
  This is not full navigation, keyboard/scaling or packaged acceptance.

The affected goal-led journey remains partial image-editor-detail-recent-preferences.
The mature shared footer/progress and image identity-repair patterns remain the
reference. Current owner-control labels and action placement are unchanged; tooltip
values/restoration are asserted rather than claiming a separate native popup pixel
acceptance. Existing F1 action hierarchy, occurrence guidance and QC-G1 selection
mark rendering remain open. No new independent visual finding was introduced.

## Ownership, recovery and remaining acceptance

The shared progress file contains unrelated queue-wait/ETA work. Only the owned
option/restoration diff is applied to a HEAD-derived index candidate. A scratch
inverse of that owned patch restores the exact preimage including unrelated work;
those hashes and the patch are retained in the task artifact directory. Other owned
source/test preimages are retained too. No installed target or user data changed.

Source/runner/capture identities and map comparison are pinned in the receipt.
The shared map retains 683 existing diagnostics; an otherwise identical baseline
using the original row has the same 683, with zero added diagnostics. Owned contract
references were reviewed without treating that global map result as a pass.
No public export/deployment/CI claim is made while native source dependency closure
is unqualified. This is not an approved runnable checkpoint, so version/public
What's New remain unchanged; Unreleased records the source correction. No repeat
of passing scale/native shutdown cases was needed for this wording-only boundary.

Q's full F1, ordered keyboard/scaling and application-wide owner shutdown remain
open; Save is S. Native observation is not atomic staging/first-write safety.
Next: existing F1 exact-occurrence/action hierarchy and glyph review. Codex check
was up_to_date 26.1023.50603/build22391; no competing active owner was found.
C3A, retained fixtures, failed original-host startup, Root/Reader/probes, Local Only
and shared caches stayed untouched.
