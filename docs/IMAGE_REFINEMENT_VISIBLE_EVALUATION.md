# FLOW-04B visible source baseline

2026-10-28; tested checkout HEAD `3a4302a5`. This is a partial source-component
evaluation, not full journey, ordinary startup, packaged or user acceptance.
Product fit: reuse the public Image Editor and canonical refinement/native-store
services to add a verified detail while preserving exact occurrence, original
facts, raw evidence, Undo and sidecar save authority.

## Result and evidence

The existing five native-editor tests and two review-dialog tests passed serially
in dark (7 passed, 6.25 seconds) and light (7 passed, 4.67 seconds). No application
or test source changed. Fresh generated stores, images and isolated profiles were
used through the genuine prepared-context public ImageDataEditor seam. The
runner, current source, captures and XML results are pinned in
[the partial receipt](patches/FLOW-04B-partial-review.json).

The connected positive test exercises visible Review Details, explicit exact
occurrence and boots selection, Add Specific, Undo, repeat, Save Changes and a
fresh editor reload. It asserts that only object 1 gains white boots, object 2
retains white footwear, no global white boots fact is invented, sidecar bytes stay
unchanged before Save, and original raw evidence/image bytes survive. Four stale
participant cases assert refusal before staging for tags, categories,
relationships and consumer policy. Their captured dialogs precede the mutation;
they do not establish visible refusal comprehension. The extra dialog controls
cover Keep Original and historical hold/manual choice at component level.

## Actual visual review and remaining criteria

Reviewer heuristic inspected exactly four captures: dark pending at 1920x1080,
dark and light selected review at 820x560, and light saved/reopened at 1920x1080.
Other retained captures are pinned but unreviewed. This is not a novice study.
The review dialog clearly explains keeping the original, exact occurrence,
pending changes and Undo; Add Specific is primary and Keep/Skip/Cancel secondary.
It follows the existing related-Tag review decision layout. The root pending
state distinguishes Unsaved changes and Save Changes; reopened state shows
No Changes to Save. These observations do not qualify uninspected states.

FLOW-04B-F1 (medium, owned follow-up): the pending root emphasizes Set Context
beside Review Details, and scoped additions appear under the image-wide confirmed
Tag heading. Verify whether a first-time reader can recover the occurrence and
find the intended Review Details action; do not infer misunderstanding from the
capture alone. FLOW-04B-F2 (low, owned follow-up): Feedback appears in the light
selected dialog but not the inspected dark one. Confirm timing/layout cause
before proposing a correction. These are review findings, not confirmed defects;
the bounded backlog search found no exact existing owner to supersede here.

Still unqualified: complete ordered light/dark start/decision/completion/recovery
review; visible stale refusal; connected Keep/Skip/Cancel no-op branches; keyboard
and supported scaling; delayed observation/save responsiveness, phase/activity,
elapsed, cancellation and failure/retry. The tiny generated image is an authority
fixture, not evidence that a human can visually identify footwear. No delay was
introduced or measured beyond whole-test duration. The stock journey validator
must report this receipt incomplete; that is an acceptance gap, not a test pass.

## Next bounded action

FLOW-04B1: reuse this passing baseline, inspect the existing observation/save and
review-state owners, then add only missing synthetic visible-state/delay coverage
and evaluate F1/F2. Freeze affected paths/checks before any code change. Capture
the stale refusal and Keep/Skip/Cancel outcomes, deliberate delayed feedback and
normal editor Close; review both themes against `image-review-specific-detail`.
If evidence demonstrates a defect, assign its smallest correction before claiming
acceptance. Do not repeat the unchanged baseline merely to accumulate passes.

C3A, retained native fixtures, failed Refresh Libraries route, Root/Reader trials
and diagnostic probes remain untouched. The independent source seam does not fix
or waive those holds. Selection also retains FLOW-02's package dependency, 07B's
application qualification hold, 08C's diagnostic relay hold and 10B distribution
hold. Codex update check was up_to_date, 26.1023.50603/build22391. No deployment,
version bump or public push is appropriate for this evidence-only checkpoint.
