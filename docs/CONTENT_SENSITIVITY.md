# Content sensitivity classification

CollectiGen supports libraries containing SFW, suggestive, and explicit material. Content handling should be optional and predictable. Confirmed structured knowledge remains authoritative for durable decisions, while current exact source rating evidence may conservatively protect a preview without becoming confirmed knowledge.

Roadmap status and priority are tracked under `KM-02`, `SAFE-01` through `SAFE-05`, and the ongoing `UX-01` contract in [ROADMAP.md](ROADMAP.md). The resolved gallery-cache correction is recorded as `BUG-038`, and the open editor save/reopen lifecycle correction is recorded as `BUG-072`, in the [bug backlog](BUG_BACKLOG.md); this document defines the content-handling contract rather than a competing backlog.

## Unified rating scale

Use the existing image-rating order everywhere:

1. `general`
2. `sensitive`
3. `questionable`
4. `explicit`

Tag classification is separate from semantic category. A tag remains an action, body feature, clothing item, or other normal knowledge entry while also carrying optional content-sensitivity information.

## Prohibited-content safety is not a rating

`prohibited` is not a fifth rating above `explicit`. Sensitivity describes how a user may want previews and exports handled; prohibited-content safety protects high-risk actions whose consequences can depend on consent, identity, jurisdiction, and destination. Consensual adult explicit content must not be presented as unlawful merely because it has the strongest sensitivity rating.

The safety layer exists to prevent high-severity abuse and accidental distribution, not to police morality. A built-in rule must therefore be narrow, reviewed, explainable, action-specific, correctable, and backed by primary legal or safety evidence. Ordinary violence, hate symbols, drugs, nudity, and consensual adult explicit content remain sensitivity or organization-policy concerns unless a separate narrow rule is approved. Scanning never silently deletes, reports, uploads, rewrites, or quarantines a file, and CollectiGen does not make a legal determination.

The initial enabled rule covers reviewed System Knowledge signals for sexual exploitation or prohibited sexual depictions involving minors. Its legacy flag spellings remain compatible. Future candidates—such as nonconsensual intimate imagery/identifiable-person sexual deepfakes or narrowly defined obscene animal-crush depictions—require separate action and jurisdiction review under `SAFE-05`; they are not enabled merely because this mechanism can represent them.

Authority remains typed:

- confirmed Image Knowledge matching a reviewed rule creates a confirmed operational restriction, but the editor can still correct a false classification;
- AI, imported, TXT, Metadata, or other unreviewed observations create only **Suspected safety issue — review required**;
- absence of a model finding never proves that an image is safe;
- a safety finding never silently changes `general`, `sensitive`, `questionable`, or `explicit`.

Every shared gallery card displays a small red flag at the upper-left when either safety state applies. The flag has a textual tooltip and accessible name, is not conveyed by color alone, and opens the ordinary image-data review path. Because the shared gallery policy spans named libraries, it can surface suspected files already visible in Network / Shared or Cloud Drive / Synced Folder collections.

Named-library moves run an exact destination preflight. A non-local destination holds unreviewed, unrated, over-policy, or suspected families and blocks confirmed prohibited signals. A Local Only destination accepts those same families specifically for review, so a user can relocate a cloud/shared finding inward without first treating it as confirmed or leaving it exposed. Apply rechecks the exact image hash and current policy; complete-family verified transfer, collision protection, journaling, recovery, and Undo remain mandatory.

## Tag knowledge

Tags may define:

- `minimum_rating`: the lowest image rating strongly implied by the tag when it is confirmed on an image;
- `content_flags`: reusable reasons such as nudity, sexual activity, fetish content, graphic violence, or gore;
- `classification_confidence`: confidence in the reusable classification;
- `classification_status`: reviewed, suggested, or intentionally unclassified;
- provenance recording who or what supplied and confirmed the classification.

Only obvious, reviewed reusable classifications should affect durable rating decisions. Ambiguous tags and unconfirmed AI observations remain reviewable evidence. For protective display only, an exact current rating tag read from a typed adjacent TXT or embedded Metadata tag field may raise the provisional display rating before confirmation; this narrow exception does not apply a reusable sensitivity classification from other unconfirmed tags.

## Image evaluation

An image's authoritative sensitivity for export and other durable decisions is the strongest supported value from:

- its confirmed structured rating tag;
- confirmed tags with a reviewed `minimum_rating`;
- trusted folder organization after its rating has been confirmed into structured image data;
- model rating evidence after user confirmation into structured image data.

Unconfirmed folder and model observations remain Review Center evidence and never control hiding or export directly. Conflicting evidence must be shown for review rather than silently choosing a lower rating.

Protective gallery display uses that authoritative value plus the strongest exact normalized `general`, `sensitive`, `questionable`, or `explicit` tag in current typed adjacent TXT or embedded Metadata evidence. This provisional value may only increase preview protection. It must remain visibly unconfirmed, link to the normal review/correction path, and must not write or confirm Image Knowledge, change raw evidence, exclude an export, route or organize an image, trigger automation, or classify a reusable tag. Stale or replaced source caches do not qualify. When current exact source ratings conflict, protect at the strongest value and show the conflict for review; when source currentness cannot be established, retain the fail-safe unknown blur until checking or recovery completes. A deliberate review/correction can replace the provisional result, but an ordinary ignore must not silently lower protection without explaining that consequence.

## Interface behavior

Users can choose the highest rating that galleries show without blur and may select individual ratings for **Apply Blur**. Images above that level, explicitly selected ratings, and matching provisional source ratings remain present but blurred. A gallery card may be revealed individually from its right-click menu; that action then becomes **Hide Image Again**, which restores blur and clears only that image's remembered session reveal. Double-clicking or opening a full-size, editor, Automation, or other secondary preview keeps the same protection in place until the user chooses that preview's explicit **Reveal Temporarily** action. The local reveal is visibly indicated and resets when the image changes, the window reopens, or feedback captures it. Classification never restricts rules, editing, automation, or access to image data.

**Apply Blur** also offers **Unknown**, meaning **No dependable rating yet**. Unknown is a display state, not a fifth member of the four-level rating scale. It covers checking, missing, stale, unreadable, failed, or unresolved/conflicting rating evidence after the shared classifier cannot produce a safe current display rating. Its preference is persisted separately from selected rating values and never participates in rating ordering, **Show without blur**, exports, organization, automation, Image Knowledge, or System Knowledge. A current exact provisional TXT/Metadata rating is protected under that rating and is no longer unknown for display purposes, but remains unconfirmed for every durable decision. Existing profiles with any active protective-rating policy retain fail-safe unknown blur during migration unless the user deliberately disables it; the opt-out explains that unrated images may then be shown.

After a successful universal-editor save changes the effective protective rating
or its authority basis, the shared policy publishes the saved record for that
exact image immediately. Work started before the save cannot overwrite that
result, every live shared preview for the path leaves **Checking**, and an
existing preview-local reveal resets. A no-op or description-only save keeps a
fresh cached result. This bounded publication does not clear or rescan other
images and does not promote evidence or change export, organization,
automation, Image Knowledge, System Knowledge, or safety settings.

The current rating controls additionally:

- keep selected ratings in gallery paging while blurring their previews without changing the underlying image data;
- display a neutral sensitivity badge on non-general gallery cards;
- optionally remember intentional reveals until the application closes;
- let export profiles set the strongest rating they include.

Rating-aware Dataset caption exports write to a separate chosen folder, preserve source images and existing captions, and exclude the whole image when its effective reviewed rating is above the profile limit. Suggested or unreviewed classifications never exclude an image automatically. The default export limit remains `explicit`.

The Tag Encyclopedia exposes classification beside the tag's normal meaning.
Its **Sensitivity review** view compares local knowledge with the full shipped
reviewed layer and keeps ambiguous classifications in the category-and-tag
canvas. Deterministic maintenance scanning and selective backed-up safe fixes
use Tag Encyclopedia's **Knowledge Actions > Review Safe Fixes…** destination.
Intentionally unclassified
decisions are preserved rather than being filled again automatically.

Machine-specific image paths and per-image reveal choices remain local. Reviewed tag classifications are reusable knowledge and are eligible for promotion into application defaults.

The 2026-09-08 maintainer review sets `nude` to a `sensitive` minimum while
retaining its nudity flag, and `no panties` to `questionable`. `no nipples` is
explicitly `intentionally_unclassified` with no minimum or content flags: absent
nipple anatomy alone does not establish sexual content. The older semantic-audit
instruction for that rating is superseded so recompilation preserves the clear.
These are reusable minimums, not complete image ratings; stronger independent
evidence remains effective, and naturally unclothed or simplified creature
designs do not establish human-like nudity merely because they lack clothing.

The 2026-09-11 tagging/training review sets `cleavage cutout` to a `sensitive`
minimum with its `suggestive clothing` flag retained. Its guaranteed meaning is
the clothing opening and exposed cleavage, consistent with the base `cleavage`
Tag; nipple exposure and sexual activity remain separate facts. Stronger
independent evidence still raises the complete image rating. The canonical
semantic audit records the decision so regeneration preserves it.

The compiled default layer currently applies a narrow reviewed rule set only to unambiguous rating names, explicit anatomy or activity, sexual fluids, obvious nudity, sex-toy context, suggestive clothing, visible blood, and graphic violence. Context words such as `implied`, `covered`, `peek`, `after`, and `under clothes` lower the minimum rating where appropriate. Ambiguous community groups are not applied wholesale, and automated tests guard innocent phrases such as `same-sex bathing` and `blood bag` from keyword overmatching.
