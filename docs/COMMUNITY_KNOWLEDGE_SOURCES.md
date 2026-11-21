# Community knowledge sources

CollectiGen can use public community vocabulary as attributed evidence while keeping its own generator-neutral taxonomy authoritative. Community popularity or a model author's wording must never silently replace reviewed local or shipped knowledge.

Roadmap status and priority are tracked under `KM-*` and `SRC-*` in [ROADMAP.md](ROADMAP.md). This document defines source policy and build rules rather than a separate backlog.

## Current compiled layer

`tools/Build-CommunityKnowledge.py` compiles a compact default layer from:

- the SmilingWolf WD selected-tag vocabulary, used for exact known tag names, broad source types, and observation counts;
- the Danbooru community wiki export, used for aliases, character and series identities, alternate costumes, and narrowly mapped tag groups;
- an optional local dataset cache, used only to calculate aggregate character-tag tendencies.

The source exports are analysis inputs and are not bundled. Generated defaults contain reusable names, classifications, provenance, and aggregate counts only. They contain no image paths, source images, prompts, captions, wiki bodies, or per-image evidence. The SmilingWolf repository and `selected_tags.csv` are published under Apache-2.0; the specific `kierarkia/danbooru-wiki-2026` dataset used here is marked WTFPL version 2. Required copies and attribution are recorded in `THIRD_PARTY_NOTICES.md` and `licenses/`.

Example maintainer build:

```powershell
.\.venv\Scripts\python.exe tools\Build-CommunityKnowledge.py `
  --selected-tags logs\wd_selected_tags.csv `
  --wiki logs\danbooru_wiki_2026.jsonl `
  --dataset-cache data\cache\dataset_696741ef59f7cf71.sqlite3
```

The generated files are `community_tags.json`, `characters.json`, `series.json`, and `outfits.json` under `data/defaults/`. Rebuilds must pass duplicate-ID, alias-collision, category, concept, series, character, and outfit reference checks before promotion.

## Resolution and confidence rules

One canonical character record represents one character. A multi-character caption is not an alias for either person; an image with two known characters receives two character assignments.

Identity resolution prefers, in order: an exact canonical name, a reviewed alias, normalized generator spelling such as underscores, and a series-aware phrase such as “character from series.” Plain-language character mentions and distinctive learned tag bundles may create review questions. They do not silently assign an identity. Ambiguous spellings and fuzzy matches remain visible review work rather than creating duplicate canonical records.

Character tag tendencies are separate from a character's required/default tags. A tendency records aggregate observations, sample size, rate, lift, and a conservative confidence bound. Trait-only identity suggestions require multiple distinctive matches, adequate samples, strong lift, useful coverage, and separation from the next candidate.

## Fine-category assessment

Danbooru's documented tag types are Artist, Character, Copyright, General, and Meta/utility concepts. Its General type intentionally covers most visual facts, so it cannot directly own CollectiGen's finer generator-neutral categories. CollectiGen performs that semantic assessment and retains the community source only as attributed evidence.

The current reviewed compiler uses narrow groups as evidence: jobs normally map to Occupation / Role; family relationships to Subject Relationship; real-world locations to Scene / Location; and board games, cards, flowers, and doors/gates normally to Objects. Reviewed per-tag exceptions handle members that cross those defaults. Existing narrow groups cover such areas as hair, eyes, clothing, pose, composition, and lighting. Broad mixed pages—including food, technology, audio, verbs/gerunds, and sexual-act collections—remain uncategorized or become review evidence unless a section-specific rule can distinguish their meanings. A page title or link neighborhood alone is never enough to activate a category, conflict, or safety decision.

The July 2026 audit found 5,131 uncategorized tags in the 10,929-record local store and 5,102 in the 10,865-tag shipped community layer. Reviewed group mappings plus individual semantic exceptions assigned 69 additional shipped tags, leaving 5,033 deliberately uncategorized in the shipped layer and 5,062 locally after adding 29 local-only/unmatched records. Exceptions correct mixed members such as `playing games` to Action, `flower bracelet` to Clothing / Accessories, `opening door` to Action, and `pov doorway` to Composition. Generated defaults use the previous shipped layer as their reproducible baseline; a synchronized seed value is not mistaken for a reviewed local override, while explicit local review provenance remains authoritative.

This policy intentionally favors fewer high-quality automatic assignments over a large misleading cleanup. `KM-03` may propose section-aware candidates from existing attributed local evidence with source URL, source version, reason, confidence, and review status. An explicit cached `SRC-01` lookup may contribute another attributed observation, but `KM-03` does not crawl public providers. Approved decisions belong to CollectiGen's layered defaults; rejected and ambiguous evidence remains reviewable and does not silently change local knowledge.

The current local runtime consumes those observations through a schema-v1
`tag_meaning_evidence.json` inbox under user data. Records must provide a stable
observation ID, exact Tag identity, concise definition, source kind and label,
URL/page/version identity, retrieval time, and current/stale/unavailable state;
optional community guidance and confidence remain attributed ranking evidence.
The inbox is deliberately read-only from this workflow: imports and an eventual
explicit `SRC-01` lookup may populate it, but **Find New Knowledge…** never
fetches or crawls a source. Conflicting summaries stay separate in Review
Center, and only the explicitly selected concise reviewed summary is saved.
Review and accepted provenance retain at most 50 detailed source observations
per summary plus the full supporting count and exact evidence-set fingerprint;
additional raw observations remain in the bounded local inbox.

The first bounded `KM-04` Meaning & Usage cohort on 2026-08-11 evaluates the
effective layered vocabulary rather than recounting duplicate raw layers. Its
baseline contains 11,681 live Tags, 2,710 effectively Uncategorized Tags, and
2,638 exact wiki matches. The reviewed cohort covers the 50 highest-observation
Uncategorized matches plus six family anchors, and a companion audit separates
22 occupation/role Tags that had shared the stable Apparel > Uniform category.
Across both cohorts, 78 exact wiki pages were verified against the licensed
export's published SHA-256; shipped data retains only concise paraphrased
Meaning & Usage notes, source/version/page identity, and review provenance.
Seventy-three Category corrections reduce the effective Uncategorized count to
2,660, while ambiguous modifier families and unreviewed meanings remain held
for later cohorts. The checked audit inputs under
`tools/tag-semantic-audits/` distinguish review scope from runtime authority;
compiled notes and Categories live in the Tag defaults and compiled typed
relationships live in the canonical relationship store.

The second bounded cohort on 2026-08-11 uses the same effective-layer and exact
source rules for the next 50 ranked Uncategorized Tags, then closes the directly
encountered flower, apron, and scrunchie modifier families with 25 companions
and ten reviewed anchors. Its 85 note decisions and 75 Category corrections
bring cumulative audited notes to 163 and reduce effective Uncategorized Tags
to 2,585. Ten explicit holds retain negative review evidence where a tempting
relationship would hurt image identification or generation reuse—for example,
`mouth hold` is not the hand-only `holding`, a printed musical note does not
prove audible music, and `crossover` requires source-identity context. Ten
identity comparisons also retain related but separately promptable meanings;
no exact or near-name pair justified a stable-ID merge. The compiler resolves
every reviewed endpoint and refuses an active audited relationship that
contradicts a hold.

The third and fourth bounded cohorts continue that same deterministic source
and effective-layer policy. Together they add 171 reviewed notes and 145
Category changes, bringing cumulative audited coverage to 334 Tags and reducing
effective Uncategorized Tags to 2,445. Immediate families such as halo, rose,
outline, cup, paper, serafuku, floor, and facial hair retain separately useful
generic and specific identities for image identification, training projection,
and generation prompts. Exact modifier composition is activated only where the
compound Tag already exists in the shipped vocabulary. Sixty-three cumulative
identity comparisons currently preserve distinct meanings and produce no merge
candidate; 46 cumulative holds retain negative evidence where visual similarity,
word overlap, or incomplete context would create an unsafe implication. The
complete-vocabulary reconciliation remains required after semantic coverage is
complete.

Semantic coverage is also the prerequisite for deciding whether a Tag belongs
in the active vocabulary at all. The final `KM-04` pass must distinguish a
useful canonical identity from a true alias or duplicate, an ambiguous label
that needs a precise split or compatibility-only routing, and a meaningless or
accidental record that should be retired. Those decisions require direct source
and graph evidence; rarity or an unfamiliar name is not enough.
Compatibility-only and retired identities remain resolvable for historical
imports and reviewed Image Knowledge, but are excluded from automatic
identification, related suggestions, training projection, and generation
prompts. Physical deletion remains governed by the recoverable `BUG-049`
lifecycle rather than being performed as vocabulary cleanup.

CollectiGen's subject-matter vocabulary is scoped to fictional AI-created
content, never real people or real events. A Tag whose depicted meaning alludes
to non-consent is therefore defined as a fictional fantasy or consensual-
non-consent (CNC) scenario classification. That wording describes only the
fictional scenario presented by the image; it never infers a creator's or
depicted person's actual consent, proves a crime, or converts a real-person
event into acceptable content. Content sensitivity and legal-safety boundaries
remain independent, conservative gates: the fantasy/CNC qualifier is not a
legal clearance, must never soften minor sexual-content handling, and cannot
override any prohibited-content or jurisdictional restriction. Ambiguous
evidence stays unconfirmed instead of being upgraded to a non-consent Tag.

The first completed coverage snapshot is not final approval of its accumulated
decisions. `KM-04` requires a separate sanity-check pass that reruns the whole-
vocabulary reports, compares related families in their complete context, and
looks for missed records, inconsistent notes or Categories, duplicate or
invalid identities, unsafe relationship paths, and incomplete modifier policy.
Representative identification, suggestion, training, and generation paths must
be rechecked after corrections, with reasons recorded for changes and
deliberate exceptions.

The fifth bounded cohort extends cumulative coverage to 434 reviewed Tags. It
reviews the next 50 ranked Uncategorized Tags, 35 immediate companions, and
seven graph anchors, then adds eight exact-source missing Tags only after
canonical-name, alias, and stable-ID collision checks. Those additions are
`mirror selfie`, `conductor baton`, `gyaruo`, `chapter number`, `twig`,
`two-sided capelet`, `two-sided gloves`, and `two-sided headwear`; they carry
concise reviewed meanings, Categories, stable IDs, and source provenance rather
than copied wiki bodies. The live vocabulary grows to 11,689 while effective
Uncategorized falls to 2,373. Thirty-eight safe Broader Tag decisions improve
related-Tag and prompt round trips. Seventy-six cumulative holds and 98 identity
comparisons retain negative evidence; none currently justify a merge. This
cohort adds no Allowed Details or modifier values because no exact reviewed
composition family can be enabled without inventing unsupported Tags.

The sixth bounded cohort extends cumulative coverage to 545 reviewed Tags. It
reviews the next 50 ranked Uncategorized Tags, 51 immediate companions, and 12
graph anchors, then adds ten exact-source missing Tags only after canonical,
alias, and stable-ID collision checks. The live vocabulary grows to 11,699 while
effective Uncategorized falls to 2,305. Fifty-three safe Broader Tag decisions,
four value-scoped Allowed Details policies, and 17 exact compositions improve
related-Tag suggestions, training projection, and reversible generation prompts.
The reviewed detail families are deliberately narrow: bowtie color/pattern,
white wrist cuffs, and glass bottles. One hundred fifteen cumulative holds and
135 identity comparisons preserve visual, contextual, subtype, homonym, and
near-name distinctions; none currently justify a merge. Deprecated or ambiguous
generic source pages such as `scribble`, `penetration`, and `ottoman` are not
promoted into the shipped vocabulary.

The seventh bounded cohort extends cumulative coverage to 688 reviewed Tags. It
reviews the next 50 ranked Uncategorized Tags, 93 immediate semantic-family
companions, and 18 graph anchors, then adds eleven collision-free exact-source
Tags. The live vocabulary grows to 11,710, effective Uncategorized falls to
2,203, and blank or boilerplate notes fall to 10,558. Seventy-eight new
Broader Tag decisions and 11 reviewed Also Means groups preserve the difference
between ancestry and non-parent facts such as playing an instrument necessarily
showing an instrument and exact threesome compositions establishing participant
counts. Four value-scoped color policies and 28 exact compositions cover
hakama, suits, bodysuits, and camisoles without creating missing color compounds.
One hundred sixty-one cumulative holds and 189 identity comparisons preserve
object/medium, contextual, garment-form, season, franchise, and homonym
distinctions; none currently justify a merge. This remains partial coverage,
and the absence of a merge candidate is a reviewed result rather than an
assumption that later complete-graph reconciliation cannot find one.

The eighth bounded cohort extends cumulative coverage to 868 reviewed Tags. It
reviews the next 50 ranked Uncategorized Tags, 130 immediate semantic-family
companions, and 17 previously reviewed graph anchors, then adds 23 collision-
free exact-source Tags. The live vocabulary grows to 11,733, effective
Uncategorized falls to 2,106, and blank or boilerplate notes fall to 10,401.
Ninety-seven new Broader Tag decisions and 11 reviewed Also Means groups encode
safe facts such as a mountainous horizon establishing a horizon without
automatically adding a prominent mountain, and a stomach bulge establishing its
reviewed body-region and penetration context without equating it to inflation.
Four value-scoped policies and 19 exact compositions cover sash color/pattern,
veil color, and bag color without creating missing compounds. Two hundred eight
cumulative holds and 268 identity comparisons preserve visual, contextual,
material/content, action/object, garment, pose, phase, and display-function
distinctions; none currently justify a merge. Because the product goal is still-
image identification, related-Tag suggestion, training projection, and useful
generation prompts, source concepts requiring video audio such as audible speech
and audible music remain outside this cohort rather than becoming false image
facts.

The ninth bounded cohort extends cumulative coverage to 1,083 reviewed Tags. It
reviews the next 50 ranked Uncategorized Tags, 101 immediate semantic-family
companions, and 20 previously reviewed graph anchors, then adds 64 collision-
free exact-source Tags. The live vocabulary grows to 11,797, effective
Uncategorized falls to 2,002, and blank or boilerplate notes fall to 10,250.
One hundred thirteen new Broader Tag decisions and 19 reviewed Also Means groups
encode safe reusable facts without treating contextual association as ancestry.
Four value-scoped policies and 34 exact compositions cover robe, mask, and
butterfly colors plus large syringes. Two hundred fifty-seven cumulative holds
and 345 identity comparisons preserve visual, contextual, phase, subtype, and
evidence-authority distinctions; none currently justify a merge. Connection,
canon, and franchise-state concepts are retained for trusted identity/source
context but not treated as facts recoverable from pixels alone. The ambiguous
`dripping` page remains a documented deprecated router, and deprecated generic
`open` and `medium` pages are not promoted merely to complete modifier syntax.

The tenth bounded cohort extends cumulative coverage to 1,242 reviewed Tags. It
reviews the next 50 ranked Uncategorized Tags, 70 immediate semantic-family
companions, and 24 previously reviewed graph anchors, then adds 39 collision-
free exact-source Tags. The live vocabulary grows to 11,836, effective
Uncategorized falls to 1,927, and blank or boilerplate notes fall to 10,130.
Fifty-eight new Broader Tag decisions and 16 reviewed Also Means groups encode
safe subtype and necessary-content facts without turning object proximity,
costume, canonical identity, or event context into ancestry. One value-scoped
policy and three exact compositions cover black, brown, and white corsets.
Two hundred ninety-six cumulative holds and 393 identity comparisons preserve
object/action, role/outfit, species/trait, participant, outcome, cause, cultural,
franchise, and image-production distinctions; none currently justify a merge.
Draph and Miqo'te therefore require trusted franchise identity rather than
generic horns, ears, tails, or markings, while jaggy lines, aliasing, pixel art,
and oekaki remain distinct generation and training concepts.

The eleventh bounded cohort extends cumulative coverage to 1,376 reviewed Tags.
It reviews the next 50 ranked Uncategorized Tags, 45 immediate semantic-family
companions, and 30 previously reviewed graph anchors, then adds 39 collision-
free exact-source Tags. The live vocabulary grows to 11,875, effective
Uncategorized falls to 1,860, and blank or boilerplate notes fall to 10,035.
Seventy-four new Broader Tag decisions and ten reviewed Also Means groups encode
safe subtype and necessary-content facts without treating material, cause,
costume, role, franchise, placement, or narrative associations as ancestry.
Four value-scoped policies and 24 exact compositions cover reviewed armband,
buruma, and overalls colors or materials while keeping their modifier values
composition-only under `BUG-115`. Three hundred thirty-five cumulative holds
and 444 identity comparisons preserve visible count, object/action, broad/
specific, symbol/effect, object/medium, material/creature, and contextual
distinctions; none currently justify a merge. Lower-evidence palette completion
remains outside this evidence cohort and belongs to reviewed template generation
under `AUT-07` rather than lexical manufacture.

The twelfth bounded cohort extends cumulative coverage to 1,498 reviewed Tags.
It reviews the next 50 ranked Uncategorized Tags and 72 direct semantic-family
companions, then adds 16 collision-free exact-source Tags. The live vocabulary
grows to 11,891, effective Uncategorized falls to 1,786, and blank or
boilerplate notes fall to 9,929. Forty-five new Broader Tag decisions, three
necessary-fact Also Means groups, two value-scoped policies, and ten exact
compositions cover sandwich arrangements, phone forms, robots, censoring,
sculpture, low tables, colored skies, fans, and other observed families.
Composition values remain non-standalone under `BUG-115`: `gold bracelet`
supports `bracelet` without manufacturing detached `gold`, and `orange sky`
supports `sky` without manufacturing detached `orange`. Three hundred sixty-
seven cumulative holds and 512 pairwise identity reviews preserve contextual
and visual distinctions. The source explicitly treats `machinery` as an
ambiguous legacy label while `machine` carries the useful generic meaning, so
that pair becomes the first merge candidate; no identity is merged until the
existing recoverable comparison workflow is deliberately completed.

The thirteenth bounded cohort extends cumulative coverage to 1,654 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 106 direct
semantic-family companions, then adds 53 collision-free exact-source Tags. The
live vocabulary grows to 11,944, effective Uncategorized falls to 1,715, and
blank or boilerplate notes fall to 9,826. The additions cover reusable snow-art,
utensil, spider-lily, leggings, watercraft, role, headwear, bath, celestial,
laboratory, expression, legwear, plant, symbol, death-state, focus, and rope
identities; ambiguous `postcard`, whose source combines a physical object and a
postcard-style composition, is deliberately not added.

Seventy-three reviewed Broader Tags and six necessary-fact groups support useful
search and suggestion paths without equating contextual neighbors. Four narrowly
value-scoped Allowed Details policies and 28 exact color compositions cover
spider lilies, leggings, headdresses, and ropes. Composition values remain
non-standalone under `BUG-115`: `black leggings` supports `leggings` without
manufacturing detached `black`, and `red rope` supports `rope` without
manufacturing detached `red`. Twenty-five new holds preserve source distinctions
such as a road sign without a visible road, maid headwear without a maid role,
an empty quiver without arrows, imminent assault without a completed act, and a
puddle without a universal liquid or weather cause. Forty-nine pairwise identity
reviews add no merge candidate; `machinery` / `machine` remains the sole pending
candidate for the later recoverable identity workflow.

The fourteenth bounded cohort extends cumulative coverage to 1,734 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 30 direct
semantic-family companions, then adds four collision-free exact-source Tags:
`very hairy`, `shaved body`, `haze`, and `paint on body`. The effective
vocabulary grows to 11,948 Tags, effective Uncategorized falls to 1,655, and
blank or boilerplate notes fall to 9,750. Twenty-four new Broader Tag decisions
and seven necessary-fact groups cover body hair, bleeding, locks, person-contact
poses, citrus, antlers, dialogue symbols, geta, weapons, planets, instruments,
paint, food, and shawls. One gold-material policy and the exact `gold chain`
composition are enabled without making the composition value a standalone
suggestion.

Forty-three new holds preserve image-identification and prompt boundaries where a
related concept is not a necessary image fact. A toilet does not establish a
bathroom, a dancer costume does not establish active dancing, reindeer antlers
do not prove a reindeer, a spacesuit does not prove an astronaut, and a rubber
duck does not prove a living duck. Bodypaint, accidental paint on a body, and
ambiguous body markings remain separate because their source and intended
training meanings differ. Thirty pairwise identity reviews add no merge
candidate; `machinery` / `machine` remains the only pending candidate for the
recoverable comparison workflow. All 1,734 exact pages and 700 ranked Tags pass
pinned-source validation.

The fifteenth bounded cohort extends cumulative coverage to 1,810 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 25 direct
semantic-family companions, then adds the collision-free `shikishi (object)`
identity to distinguish a depicted board from shikishi as the image medium. The
effective vocabulary grows to 11,949 Tags, effective Uncategorized falls to
1,596, and blank or boilerplate notes fall to 9,675. Ambiguous `cartridge` and
deprecated `foot up` remain documented compatibility routers rather than being
silently redirected to one of several precise meanings.

Twenty-four new Broader Tag decisions and five necessary-fact groups cover
halos, fishing tools, ammunition, clothed animals, armor, species, claws, gags,
weapons, hair, symbols, constellations, city lights, injury, instruments, food,
dialogue insets, sheaths, costume variants, tools, and material composition. A
single latex-material policy and exact `latex bodysuit` composition recover the
useful base while `BUG-115` suppresses detached material suggestions.
Thirty-eight new holds preserve the difference between related context and a
necessary depicted fact; equipment does not prove its action, costume does not
prove role, franchise identity cannot be reconstructed from one generic trait,
and an object does not prove its common user or setting. Twenty-six identity
reviews add no merge candidate, leaving `machinery` / `machine` as the sole
pending recoverable comparison. All 1,810 exact pages and 750 ranked Tags pass
pinned-source validation.

The sixteenth bounded cohort extends cumulative coverage to 1,871 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 11 direct family
companions, adding five collision-free exact identities for `water lily flower`,
`lotus leaf`, `stained glass (medium)`, `medicine`, and `lunar eclipse`. The
effective vocabulary grows to 11,954 Tags, effective Uncategorized falls to
1,544, and blank or boilerplate notes fall to 9,619.

Twenty-two new Broader Tag decisions and three necessary-fact groups preserve
searchable bases for objects, garments, anatomy, plants, food, actions, and
scene facts. Four value-scoped color policies and exact compositions cover `red
moon`, `black garter straps`, `red umbrella`, and `red bandana`; `BUG-115` keeps
the color value composition-only rather than suggesting it as a detached image
fact. Twenty-seven new holds distinguish visible necessity from association:
a contrail need not retain its airplane in frame, a personality label does not
manufacture one facial expression, prayer cannot be inferred from hand pose
alone, and humiliation does not universally entail embarrassment or bullying.
Eighteen identity reviews add no merge candidate, leaving `machinery` /
`machine` as the sole pending recoverable comparison. All 1,871 exact pages and
800 ranked Tags pass pinned-source validation.

The seventeenth bounded cohort extends cumulative coverage to 1,930 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and nine direct family
companions, adding collision-free `aircraft carrier` and `figure (medium)`
identities. The effective vocabulary grows to 11,956 Tags, effective
Uncategorized falls to 1,492, and blank or boilerplate notes fall to 9,562.

Twenty new Broader Tag decisions and four necessary-fact groups preserve
searchable bases for tools, insignia, text symbols, garments, objects, plants,
actions, and representation layers. The exact `grey border` composition reuses
the existing border color policy; `BUG-115` keeps `grey` composition-only rather
than suggesting a vague detached color fact. Thirty new holds distinguish
association from visible necessity: shoulder rank does not prove a specific
uniform, a stethoscope does not prove one occupation, a chainsaw does not prove
weapon use, and residual spills or scratches do not manufacture their preceding
actions. Fifteen identity reviews add no merge candidate, leaving `machinery` /
`machine` as the sole pending recoverable comparison. All 1,930 exact pages and
850 ranked Tags pass pinned-source validation.

The eighteenth bounded cohort extends cumulative coverage to 1,991 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 11 direct family
companions, adding collision-free `crustacean` and `burnt` identities. The
effective vocabulary grows to 11,958 Tags, effective Uncategorized falls to
1,440, and blank or boilerplate notes fall to 9,503.

Twenty-five new Broader Tag decisions and seven necessary-fact groups preserve
searchable bases for plants, tools, species, garments, symbols, food, armor,
transformation, and representation state. Exact `purple umbrella` and `pink
pajamas` compositions retain their bases while `BUG-115` prevents detached
color suggestions. Diagonal stripe direction stays in the exact bowtie Tag
because the generic striped modifier would produce weaker training and
generation language. Thirty-nine new holds prevent equipment from proving its
action, clothing from proving role, a physical symbol from proving its common
context, or a character state from broadening into an entire scene. Twenty-one
identity reviews add no merge candidate, leaving `machinery` / `machine` as the
sole pending recoverable comparison. All 1,991 exact pages and 900 ranked Tags
pass pinned-source validation.

The nineteenth bounded cohort extends cumulative coverage to 2,069 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 28 direct family
companions, adding eight collision-free exact identities for `playing with
hair`, `playing with another's hair`, `twirling hair`, `tucking hair`, `male on
futa`, `flower head`, `human head`, and `swing set`. The effective vocabulary
grows to 11,966 Tags, effective Uncategorized falls to 1,379, and blank or
boilerplate notes fall to 9,433.

Thirty-eight new Broader Tag decisions and six necessary-fact groups preserve
searchable bases for devices, hair actions, vessels, creator marks, machines,
composition, animals, equipment, garments, relationships, comics, furniture,
footwear, reproductive diagrams, ritual objects, and replacement-head forms.
Exact `pink border`, `blue border`, `white romper`, and `white garter straps`
compositions retain their bases while `BUG-115` prevents detached color
suggestions. Forty-five new holds keep equipment from proving role or action,
containers from proving contents, intensity from proving non-consent, broad
pairings from proving dominance, and artificial costume anatomy from becoming
natural anatomy. Thirty-nine identity reviews add no merge candidate, leaving
`machinery` / `machine` as the sole pending recoverable comparison. All 2,069
exact pages and 950 ranked Tags pass pinned-source validation.

The twentieth bounded cohort extends cumulative coverage to 2,137 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 18 direct family
companions, adding 13 collision-free exact identities for `flaming eyes`,
`taunting`, `whisking`, `computer keyboard`, `digital piano`, `battery`,
`immobilization`, `pillory`, `stocks`, `coral reef`, `object and
personification`, `vehicle and personification`, and `cropped head`. The
effective vocabulary grows to 11,978 Tags, effective Uncategorized falls to
1,325, and blank or boilerplate notes fall to 9,377.

Twenty new Broader Tag decisions and 14 necessary-fact groups preserve
searchable bases for facial hair, instruments, animals, historical themes,
food, anatomy, sleeping, weather, actions, weapons, symbols, vessels, cases,
and armor. Exact `white snake` retains its `snake` base while `BUG-115`
prevents detached `white` suggestions. Forty-seven new holds keep equipment
from proving action, containers from proving contents, symbols from proving a
depicted subject or context, and representation-layer records from collapsing
into their physical-object counterparts. Thirty-eight identity reviews add no
merge candidate, leaving `machinery` / `machine` as the sole pending
recoverable comparison. All 2,137 exact pages and 1,000 ranked Tags pass
pinned-source validation. Museum and natural-history corroboration confirms
the reviewed object and organism boundaries for tokkuri, linked-ring mail
armor, and coral colonies; the pinned vocabulary source remains authoritative
for exact Tag usage.

The twenty-first bounded cohort extends cumulative coverage to 2,213 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 26 direct family
companions, adding 13 collision-free exact identities for `fine art`, `cameo
(jewelry)`, `field radio`, `brushing own hair`, `window shutter`, `sake
barrel`, `hannya`, `flying saucer`, `countdown timer`, `countdown illustration`,
`science babies`, `gambling`, and `watering`. The effective vocabulary grows
to 11,991 Tags, effective Uncategorized falls to 1,270, and blank or
boilerplate notes fall to 9,314.

Thirty-three new Broader Tag decisions and seven necessary-fact groups preserve
searchable bases for objects, animals, equipment, garments, food, actions,
interfaces, scenes, annual themes, hypothetical offspring, and armor. Exact
`blue tunic` retains its `tunic` base while `BUG-115` prevents detached `blue`
suggestions. Seventy-seven new holds keep garments from proving roles or
actions, interfaces from proving physical objects, containers from proving
contents, and homonyms from collapsing into one identity. The source's
decorative `frilled cuffs` is therefore explicitly blocked from the restraint
meaning of `cuffs`, while character `cameo` remains separate from cameo
jewelry. Twenty-nine identity reviews add no merge candidate, leaving
`machinery` / `machine` as the sole pending recoverable comparison. All 2,213
exact pages and 1,050 ranked Tags pass pinned-source validation. Museum and
Smithsonian evidence corroborates the carved-relief cameo, ceremonial scepter,
and Chinese-zodiac boundaries; the pinned vocabulary source remains
authoritative for exact Tag usage.

The twenty-second bounded cohort extends cumulative coverage to 2,295 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 32 direct family
companions, adding 13 collision-free exact identities for prehistoric animals,
transparent clothing, notable real-person source identity, viewer insertion,
Final Fantasy XI Humes, trick-or-treating, power-symbol pupils, human-dog
restraint, tabletop play, parties, slipping, and spanking states. The effective
vocabulary grows to 12,004 Tags, effective Uncategorized falls to 1,217, and
blank or boilerplate notes fall to 9,245. The pinned source explicitly marks
`arachnid` ambiguous and `vehicle` obsolete, both with zero posts, so neither
vague umbrella is added to the active vocabulary.

Thirty-two new Broader Tag decisions and 12 necessary-fact groups preserve
searchable bases without confusing physical manga or markers with artwork
media, real-person source identity with insertion composition, fake facial hair
with natural hair, a livestream with a watercourse, or before/during/after
spanking states. Two Allowed Details policies and five exact Modifier Values
retain blue, green, and purple fire plus black and white garter belts while
`BUG-115` prevents detached color suggestions. Eighty-two new holds and 29
identity reviews add no merge candidate, leaving `machinery` / `machine` as the
sole pending recoverable comparison. All 2,295 exact pages and 1,100 ranked Tags
pass pinned-source validation. [NIOSH respirator guidance](https://www.cdc.gov/niosh/ppe/php/community-respirators-masks/types-of-respirators-and-masks.html)
corroborates the half-mask filtering boundary, the [IEC graphical-symbol
program](https://tc3.iec.ch/tc-activity/graphical-symbols-for-use-on-equipment/)
corroborates equipment-state symbol use, and [Japan Post's postcard
reference](https://www.post.japanpost.jp/service/standard/two/type/index_en.html)
corroborates the distinct New Year postcard identity; the pinned vocabulary
source remains authoritative for exact Tag usage.

The twenty-third bounded cohort extends cumulative coverage to 2,355 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and ten direct family
companions, adding collision-free `blunt sidelocks` and `wiping` identities.
The effective vocabulary grows to 12,006 Tags, effective Uncategorized falls to
1,165, and blank or boilerplate notes fall to 9,187. Ambiguous generic `light`
and zero-observation `slit` labels are deliberately excluded as semantic
anchors.

Twenty-seven new Broader Tag decisions and two necessary-fact groups preserve
searchable bases without confusing depicted ink with artwork medium, implied
relationships with visible interaction, screens with monitors, sealed condom
packets with exposed condoms, or symbols with physical objects. Three new
Allowed Details policies and five exact Modifier Values retain purple
neckerchiefs and ascots, white umbrellas, green tunics, and red crosses while
`BUG-115` prevents detached color suggestions. Fifty-five new holds and 22
identity reviews add no merge candidate, leaving `machinery` / `machine` as the
sole pending recoverable comparison. All 2,355 exact pages and 1,150 ranked Tags
pass pinned-source validation. [DENSO WAVE's QR Code reference](https://www.qrcode.com/en/about/index.html)
corroborates the two-dimensional module and corner-marker structure; the
[ICRC emblem reference](https://www.icrc.org/en/our-emblems) confirms that the
red cross is a legally defined protective or indicative emblem rather than
generic proof of a nurse; the [National Library of Medicine prosthesis
vocabulary](https://meshb-prev.nlm.nih.gov/record/ui?ui=D001186) corroborates an
artificial-leg replacement; and the [U.S. Navy law-of-naval-operations
manual](https://www.jag.navy.mil/documents/5771/NWP_1-14M.pdf) corroborates the
military-ship boundary without requiring active combat. The pinned vocabulary
source remains authoritative for exact Tag usage.

The twenty-fourth bounded cohort extends cumulative coverage to 2,426 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 21 direct family
companions, adding collision-free `iv stand`, `ear cleaning`, `cotton swab`,
and `fainted` identities. The effective vocabulary grows to 12,010 Tags,
effective Uncategorized falls to 1,114, and blank or boilerplate notes fall to
9,120. The source-declared ambiguous zero-post `stepping` label is deliberately
excluded as an active semantic anchor.

Twenty-two new Broader Tag decisions and two necessary-fact groups preserve
searchable bases without flattening franchise youkai into traditional folklore,
ear tools into cleaning actions, unconsciousness into sleep, or stuffed animals
into living species. One new Allowed Details policy and two exact Modifier
Values retain blue tabards and blue pajamas while `BUG-115` prevents detached
color suggestions. Sixty-one new holds and 24 identity reviews add no merge
candidate, leaving `machinery` / `machine` as the sole pending recoverable
comparison. All 2,426 exact pages and 1,200 ranked Tags pass pinned-source
validation. The [NCI intravenous-infusion definition](https://www.cancer.gov/publications/dictionaries/cancer-terms/def/intravenous-infusion)
corroborates the bag/tube/vein delivery boundary; [Yamaha's grand-piano
history](https://hub.yamaha.com/pianos/p-history/evolution-of-the-modern-piano-from-dulcimer-to-disklavier/)
corroborates horizontal acoustic construction; the [FTC textile
guidance](https://www.ftc.gov/business-guidance/resources/threading-your-way-through-labeling-requirements-under-textile-wool-acts?os=app)
corroborates `spandex` as the U.S. term for elastane fiber; [Gibson's Les Paul
reference](https://www.gibson.com/en-US/Page/gibson-les-paul) corroborates the
specific guitar family; and the [Unicode names
list](https://www.unicode.org/charts/nameslist/n_2600.html) corroborates the
Female/Venus sign identity without fixing one contextual meaning. The pinned
vocabulary source remains authoritative for exact Tag usage.

The twenty-fifth bounded cohort extends cumulative coverage to 2,501 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 25 direct family
companions, adding twelve collision-free identities across symbols, anatomy,
actions, plants, devices, mascot vocabulary, and companion roles. The effective
vocabulary grows to 12,022 Tags, effective Uncategorized falls to 1,064, and
blank or boilerplate notes fall to 9,057. Ambiguous `mascot`, `berry`, and
`ornament` records remain explicit non-generative compatibility routers.

Twenty-nine new Broader Tag decisions and 12 necessary-fact groups preserve
searchable bases without flattening object/action, anatomy homograph, injury,
material, architecture, garment-state, or representation-layer distinctions.
The exact `red border` Modifier Value completes its existing color policy while
`BUG-115` prevents detached color suggestions. Sixty-six new holds and 24
identity reviews add no merge candidate, leaving `machinery` / `machine` as the
sole pending recoverable comparison. All 2,501 exact pages and 1,250 ranked Tags
pass pinned-source validation. The [U.S. Army M4A1
reference](https://cpeground.army.mil/Equipment/Equipment-Portfolio/PM-MBCT-Lethality-Portfolio/M4A1-Carbine/)
corroborates the M4-family 5.56 mm carbine boundary; the [Government of Japan
Setsubun reference](https://www.gov-online.go.jp/eng/publicity/book/hlj/html/201402/201402_09_en.html)
corroborates the bean-throwing and oni ritual context; [Kew's ginkgo
profile](https://www.kew.org/plants/ginkgo-tree) corroborates the fan-shaped
leaf and whole-tree distinction; and [SIG Sauer's official
history](https://www.sigsauer.com/history) corroborates the firearm-manufacturer
identity without selecting one weapon class. The pinned vocabulary source
remains authoritative for exact Tag usage.

The twenty-sixth bounded cohort extends cumulative coverage to 2,599 reviewed
Tags. It reviews the next 50 ranked Uncategorized Tags and 48 direct family
companions, adding 25 collision-free identities across plants, blades, music,
analog audio, publication art, lasers, wiping actions, camping, notation,
flowers, serving objects, slings, pressure and sound effects, and expressive
steam. The effective vocabulary grows to 12,047 Tags, effective Uncategorized
falls to 1,009, and blank or boilerplate notes fall to 8,984. Ambiguous
`visible air` and `kigurumi` remain explicit non-generative compatibility
routers, while deprecated `fume` and zero-observation ambiguous `student` and
`number` are not promoted.

Forty-seven new Broader or necessary-fact relationships preserve searchable
bases without flattening brands into products, publications into their internal
art, similar weapons or slings, software and architectural windows, visible
effects, or subject relationships. The exact `yellow border` composition reuses
the reviewed border-color policy while `BUG-115` prevents detached color
suggestions. Ninety-seven new holds and 26 identity reviews add no merge
candidate, leaving `machinery` / `machine` as the sole pending recoverable
comparison. All 2,599 exact pages and 1,300 ranked Tags pass pinned-source
validation. [Nike's Swoosh history](https://about.nike.com/en/magazine/nike-swoosh-logo-history)
corroborates the brand-mark boundary; [Kew's cacti reference](https://www.kew.org/sites/default/files/2019-09/CITESandCacti_full.pdf)
corroborates water-storing succulent tissue and typical spines; [The Met's
crossbow reference](https://www.metmuseum.org/art/collection/search/33739)
corroborates the mounted bow, stock, release mechanism, and bolt; the [College
of Arms Union Flag specification](https://www.college-of-arms.gov.uk/resources/union-flag-approved-designs)
corroborates its combined cross-and-saltire design; [Kew's Convallaria
record](https://powo.science.kew.org/taxon/urn%3Alsid%3Aipni.org%3Anames%3A533487-1/general-information)
corroborates lily-of-the-valley identity; and the [Library of Congress disc-
phonograph history](https://www.loc.gov/collections/edison-company-motion-pictures-and-sound-recordings/articles-and-essays/history-of-edison-sound-recordings/history-of-the-edison-disc-phonograph)
corroborates groove-and-stylus playback. The pinned vocabulary source remains
authoritative for exact Tag usage.

The twenty-seventh bounded cohort deliberately increases the ranked selection
from 50 to 100 Tags while retaining the same exact-source and deterministic
review boundary. It extends cumulative coverage to 2,699 reviewed Tags and
assigns concise identification and prompt meanings plus reviewed Categories to
all 100 selected records. Effective Uncategorized falls from 1,009 to 909 and
blank or boilerplate notes fall from 8,984 to 8,884; the effective vocabulary
remains 12,047 because this cohort does not add speculative companion Tags.

Thirty-nine new Broader or necessary-fact relationships preserve safe semantic
bases such as `sunflower field` to `flower field`, `halberd` to `polearm`, and
`pasta` to `noodles`. The exact `black umbrella` and `brown border` Modifier
Values preserve color as object-scoped composition, and `BUG-115` keeps those
colors out of detached related-Tag suggestions. Ninety-three new holds retain
negative evidence where a usual context is not necessary: a coffin need not
contain a corpse, a helicopter need not be flying or military, a detective need
not be police, a moon ornament is not the celestial moon, and a robot animal is
not a biological animal. Seventeen identity reviews preserve useful subtype,
homograph, and representation boundaries. No merge candidate is added, leaving
`machinery` / `machine` as the sole pending recoverable comparison. All 2,699
exact pages and 1,400 ranked Tags pass pinned-source validation.

The enlarged cohort is a throughput change, not a narrowing of audit scope.
The remaining exact Uncategorized candidates are the first-pass queue only.
After that queue, `KM-04` reviews already categorized semantic families for
misplaced Tags, boilerplate or misleading notes, incomplete safe relationships,
unsafe associations, modifier gaps, duplicate identities, and questionable
vocabulary existence. The final whole-vocabulary pass then reruns deterministic
health reports and representative identification, suggestion, training, and
generation outcomes before completion can be claimed.

The twenty-eighth bounded cohort reviews the next 100 exact-source
Uncategorized Tags and extends cumulative coverage to 2,799. Effective
Uncategorized falls from 909 to 809 and blank or boilerplate notes fall from
8,884 to 8,784. The vocabulary remains 12,047 because no speculative companion
records are added. Notes explicitly distinguish what appears inside a depicted
medium from what characterizes the overall image: `pornography` requires an
in-world erotic work, `video game` requires in-world game content, `fake
magazine cover` is a mock overall layout, and `through medium` crosses a
represented page, screen, painting, or similar boundary.

Fifty-six new Broader or necessary-fact relationships retain searchable bases,
including `iphone` to `smartphone`, `butterfly net` to `hand net`, `battle rifle`
to `rifle`, and `fake magazine cover` to `magazine cover`. The exact `black
bandeau` composition receives a narrow one-value color policy, and `BUG-115`
suppresses the detached modifier suggestion. Ninety-three new holds prevent
usual locations, tools, actions, roles, emotions, materials, and symbolic
interpretations from becoming image facts. Fifteen identity reviews preserve
subtypes, homographs, and representation layers. Exact source definitions show
that `torpedo tubes` and `torpedo launcher` both denote the same torpedo-
launching device, so that pair becomes a merge candidate for the recoverable
comparison workflow; no automatic merge occurs. All 2,799 exact pages and 1,500
ranked Tags pass pinned-source validation.

The twenty-ninth bounded cohort reviews the next 100 exact-source
Uncategorized Tags and extends cumulative coverage to 2,899. Effective
Uncategorized falls from 809 to 709 and blank or boilerplate notes fall from
8,784 to 8,684. The vocabulary remains 12,047 because no speculative companion
records are added. The source identifies `messy` and `leg hold` as ambiguous
routers, so their notes direct users to precise visible conditions and their
holds prevent automation. `Truth` remains a subjective message theme,
`native american` requires trusted identity or named cultural context rather
than stereotypes, and `objectification` means depicting a character as an
inanimate object rather than sexual objectification.

Thirty-five new Broader relationships retain searchable bases such as `haniwa
(statue)` to `statue`, `kanabou` to `spiked club`, `m1911` to `handgun`, and
`camcorder` to `video camera`. Five exact color compositions cover `black
scales`, `blue bandana`, `white bandeau`, `blue shawl`, and `black babydoll`.
The `bandana` and `bandeau` policies expand to their newly reviewed colors,
while narrow `scales`, `shawl`, and `babydoll` policies preserve composition-
only values; `BUG-115` prevents detached modifier suggestions. Eighty-six new
holds preserve negative evidence where common context, equipment, action,
stereotype, interpretation, or vague parent is not a necessary image fact. Ten
identity reviews retain useful boundaries and add no merge candidate, leaving
`machinery` / `machine` and `torpedo tubes` / `torpedo launcher` pending the
recoverable comparison workflow. All 2,899 exact pages and 1,600 ranked Tags
pass pinned-source validation.

The thirtieth bounded cohort reviews the next 100 exact-source Uncategorized
Tags plus exact companion base `sarong`, extending cumulative coverage to
3,000. Effective Uncategorized falls from 709 to 609 and blank or boilerplate
notes fall from 8,684 to 8,583. The effective vocabulary remains 12,047 after
cross-layer identity deduplication. The
source explicitly distinguishes `pixelated` mixed rendering from whole-image
pixel art and mosaic censoring, `rocket` from military missile, `invisible man`
sexual composition from in-world invisibility, and `spoken expression` from
emoji or character-head bubble contents. Subjective `symbolism`, brand and
faction identity, and hidden implied sexual actions retain review-only evidence
boundaries.

Forty-one new Broader relationships and one necessary bicycle entailment retain
safe search paths such as `glock` to `handgun`, `wrapped candy` to `candy`,
`inline skates` to `roller skates`, and `koi` to `fish`. Five exact color
compositions add blue and pink umbrellas, two-tone sports bra, and blue and
white sarongs. The umbrella policy expands while narrow sports-bra and sarong
policies keep values composition-only; `BUG-115` prevents detached modifier
suggestions. Eighty-five holds preserve negative evidence where common setting,
tool, action, brand, faction cue, interpretation, or broad class is not a
necessary image fact. Nine identity reviews retain useful boundaries and add no
merge candidate, leaving `machinery` / `machine` and `torpedo tubes` / `torpedo
launcher` pending the recoverable comparison workflow. All 3,000 exact pages
and 1,700 ranked Tags pass pinned-source validation.

The thirty-first bounded cohort reviews the next 100 exact-source Uncategorized
Tags plus the exact companion base `backpack`, extending cumulative coverage to
3,101. Effective Uncategorized falls from 609 to 509. A deterministic current
recount reports 8,482 blank or boilerplate notes and 12,047 effective Tags after
cross-layer identity deduplication. The
source distinguishes the depicted `nib pen (object)` from `nib pen (medium)` as
an artwork technique, `seal (animal)` from unrelated seal homographs, rounded
natural `cobblestone` from rectangular sett paving, and partial `power suit`
exoskeletons from body-enclosing power armor. `Stain` remains an ambiguous
compatibility router rather than replacing precise surface-and-substance Tags;
masochism, sadism, abuse, and torture require their own visible or trusted
context instead of being inferred from injury or props.

Thirty-five new Broader relationships and three necessary-fact entailments
retain safe search paths such as `wakizashi` to `short sword`, `paper crane` to
`origami`, `unworn backpack` to `backpack`, and `gun to head` to `gun`. Part-of
or contextual guesses such as `windowsill` to `window`, `wallpaper (object)` to
`wall`, and partial `power suit` to full `power armor` are deliberately absent.
Three exact color compositions add red track suit, orange jumpsuit, and black
male swimwear. Narrow Allowed Details policies keep those colors bound to their
garments, and `BUG-115` prevents detached color suggestions. Eighty-nine holds
preserve negative evidence where common setting, tool, role, brand, emotion,
intent, participant, or optional component is not a necessary image fact. Nine
identity reviews retain useful boundaries and add no merge candidate, leaving
`machinery` / `machine` and `torpedo tubes` / `torpedo launcher` pending the
recoverable comparison workflow. All 3,101 exact pages and 1,800 ranked Tags
pass pinned-source validation.

The thirty-second bounded cohort reviews the next 100 exact-source
Uncategorized Tags without adding companion vocabulary, extending cumulative
coverage to 3,201. Effective Uncategorized falls from 509 to 409, blank or
boilerplate notes fall from 8,482 to 8,382, and the effective vocabulary remains
12,047. Visible facts such as `sand castle`, `nail bat`, `Nintendo DS`, and
`multiple torii` are separated from narrative or participant-context labels
such as `motherly`, `good end`, `public use`, `futasub`, `josou seme`, and
`meta`. The source identifies `legband` as an ambiguous legacy router; its note
now tells new annotation to choose a precise thigh strap, thigh belt, thighlet,
garter, or jewelry construction instead.

Forty-three new Broader relationships and two necessary-fact entailments retain
safe search paths such as `bishop (chess)` to `chess piece`, `through screen` to
`through medium`, `double amputee` to `amputee`, and `skirt flip` to `skirt`.
The exact red-bandeau composition extends the existing bandeau Allowed Details
policy, while `BUG-115` prevents detached red suggestions. `Frilled umbrella`
retains its umbrella base without manufacturing a detached `frilled` tag for
which the pinned source has no exact record. Eighty-nine holds preserve negative
evidence where common props, emotions, settings, participants, roles, brands,
or narrative cues are not necessary image facts. Twelve identity reviews retain
useful boundaries and add no merge candidate, leaving `machinery` / `machine`
and `torpedo tubes` / `torpedo launcher` pending the recoverable comparison
workflow. All 3,201 exact pages and 1,900 ranked Tags pass pinned-source
validation.

The thirty-third bounded cohort reviews the next 100 exact-source
Uncategorized Tags without adding companion vocabulary, extending cumulative
coverage to 3,301. Effective Uncategorized falls from 409 to 309, blank or
boilerplate notes fall from 8,382 to 8,282, and the effective vocabulary remains
12,047. The source distinguishes concrete labels such as `angora rabbit`,
`combat knife`, `snow rabbit`, `bokken`, and `wataboushi` from contextual or
narrative labels such as `prank`, `body switch`, `out of character`,
`chuunibyou`, and `holomyth`. Cultural meaning, intent, complete-group identity,
and source-only recognition remain review-dependent rather than becoming facts
from a single prop, shape, costume, or participant.

Forty-three new Broader relationships and three necessary-fact entailments
retain safe search paths such as `h&k ump` and `p90` to `submachine gun`, `snow
rabbit` to `snow sculpture`, `bokken` to `sword`, and `lying on water` to both
its visible pose and setting. The exact `red carpet` composition adds a narrow
carpet color policy while `BUG-115` suppresses detached red. `Red star` retains
its reviewed star-symbol base but is not represented as a reusable modifier
composition because the canonical base name would not reproduce that exact
compound. Ninety-one holds preserve negative evidence where common props,
settings, emotions, brands, optional components, or narrative cues are not
necessary image facts. Ten identity reviews retain useful boundaries and add no
merge candidate, leaving `machinery` / `machine` and `torpedo tubes` / `torpedo
launcher` pending the recoverable comparison workflow. All 3,301 exact pages
and 2,000 ranked Tags pass pinned-source validation.

The thirty-fourth bounded cohort reviews the next 100 exact-source
Uncategorized Tags without adding companion vocabulary, extending cumulative
coverage to 3,401. Effective Uncategorized falls from 309 to 209, blank or
boilerplate notes fall from 8,282 to 8,182, and the effective vocabulary remains
12,047. The source distinguishes concrete objects, actions, anatomy, media
treatments, roles, and named artifacts from inferred intent, narrative state,
or source context. Explicitly deprecated or ambiguous labels such as `psychic`,
`wood`, `pilot suit`, and `flippers` remain compatibility vocabulary whose notes
route new annotation toward precise powers, materials or objects, garments, and
anatomy or footwear meanings rather than creating automatic inference paths.

Forty-five new Broader relationships and three necessary-fact entailments
retain safe search paths such as `mg42` to `machine gun`, `knight (chess)` to
`chess piece`, `holographic monitor` to both `monitor` and `hologram`, and
`sexual coaching` to its required group-sex context. `Fur cuffs` retains its
safe cuff base without detaching fur as an independent suggestion. One hundred
holds preserve negative evidence where common props, participants, settings,
brands, likely uses, emotions, or narrative causes are not necessary image
facts. Twelve identity reviews retain useful boundaries and add no merge
candidate, leaving `machinery` / `machine` and `torpedo tubes` / `torpedo
launcher` pending the recoverable comparison workflow. All 3,401 exact pages
and 2,100 ranked Tags pass pinned-source validation.

The thirty-fifth bounded cohort reviews the next 88 positive-observation exact-
source Uncategorized Tags plus 12 exact zero-observation compatibility records,
extending cumulative
coverage to 3,501. Effective Uncategorized falls from 209 to 109, blank or
boilerplate notes fall from 8,182 to 8,082, and the effective vocabulary remains
12,047. This reaches the low-observation tail, where the source explicitly
labels `washing`, `turret`, `hand over face`, `hand gesture`, `hoop`, `kerchief`,
`ad`, `band`, `bilingual`, `bolt`, `breast milk`, `breast poke`, `carton`,
`coffee cup`, and `daisy` as ambiguous or redirect vocabulary. Their notes
preserve historical interpretation while directing new annotation toward exact
meanings; none gains automatic semantic expansion merely because it exists.

Forty-two new Broader relationships and one necessary-fact entailment retain
safe search paths such as `musket` to `firelock`, `variable fighter` to
`aircraft`, `watercolor pencil (medium)` to both component media, and `super
soaker` to `water gun`. Exact orange-goggles and black-wristband compositions
retain their bases while detached colors remain suppressed. Ninety-four holds
preserve negative evidence where props, participants, settings, brands,
components, likely causes, or narrative interpretations are not necessary image
facts. Twelve identity reviews add `black blindfold` / `blindfold` and `carrying
bag` / `holding bag` as merge candidates without changing stable identities;
all four candidates remain pending the recoverable comparison workflow. All
3,501 exact pages and 2,188 ranked Tags pass pinned-source validation.

The thirty-sixth bounded cohort explicitly reviews the remaining 28 exact-
source effectively Uncategorized records, all with zero observations, as a
compatibility-tail set rather than popularity-ranked evidence. The pinned pages
distinguish useful visible meanings such as `headlight`, `polka dot legwear`,
`ribbed legwear`, `white towel`, and `white wristband` from ambiguous or
deprecated routers such as `dialogue box`, `digital media player`, `gym`,
`mouse`, `nail`, `tall`, `topless`, and `walther`. Their notes preserve
historical interpretation while directing new annotation toward precise visible
meanings and suppressing unsupported automatic expansion.

The same exact source identifies three missing canonical destinations required
for recoverable redirect review:
[`donut`](https://safebooru.donmai.us/wiki_pages/donut),
[`mechabare`](https://safebooru.donmai.us/wiki_pages/mechabare), and
[`plugsuit (evangelion)`](https://safebooru.donmai.us/wiki_pages/plugsuit_%28evangelion%29).
They are added with source aliases and concise image/prompt meanings.
`doughnut` / `donut`, `mechanical parts` / `mechabare`, and `plugsuit` /
`plugsuit (evangelion)` are merge candidates only; no stable identity changes
until the recoverable comparison workflow is deliberately reviewed. Three new
Broader relationships retain safe bases, two exact color compositions keep
their object/accessory bases without detaching `white`, 31 holds preserve
negative evidence, and eight identity reviews document the boundaries. All
3,532 exact pages and 2,188 ranked Tags pass pinned-source validation.

The first already-categorized semantic-family cohort reviews all 46 shipped
Ribbon-category Tags together, rather than assuming their existing placement or
generic notes are correct. The pinned definitions distinguish ribbon strips from
bow shapes, laces, strings, straps, bands, and threaded ribbon trim; distinguish
where a ribbon is worn from the neighboring garment or anatomy; and separate
visible restraint from sexual interpretation. Thirteen Category corrections
move body-state, pose, hairstyle, neckwear, holding, and garment-specific
concepts to their proper semantic families while retaining true ribbon types
and placements under Ribbon.

The source page for [`ribbon-trimmed legwear`](https://safebooru.donmai.us/wiki_pages/ribbon-trimmed_legwear)
is a zero-post broad router that directs use to exact socks or thighhighs. The
licensed export contains live pages for
[`ribbon-trimmed socks`](https://safebooru.donmai.us/wiki_pages/ribbon-trimmed_socks)
and [`ribbon-trimmed thighhighs`](https://safebooru.donmai.us/wiki_pages/ribbon-trimmed_thighhighs),
so those two missing canonical visual identities are added while the broad
record remains available only for historical compatibility and cannot choose an
exact garment automatically. The reviewed family adds 37 Broader relationships,
ten necessary-fact groups, three narrow Allowed Details policies, 17 scoped
Modifier Values, 25 holds, and nine identity reviews. `Frilled ribbon` resolves
to canonical `ribbon` and `frills` facts because the source has no standalone
`frilled` Tag. All 3,580 exact pages and 2,188 ranked Tags pass pinned-source
validation.

The second already-categorized semantic-family cohort reviews the complete
70-Tag Hair Ornament browsing family. Sixty-seven not-yet-reviewed shipped
records receive concise identification and prompt meanings; the previously
reviewed `hair tie` and `limiter (tsukumo sana)` records remain unchanged. The
source's strict generic [`hair ornament`](https://safebooru.donmai.us/wiki_pages/hair_ornament)
identity is decorative, while hair bows, ties, ribbons, clips, pins, sticks,
scrunchies, beads, and bobbles can also secure hair. They remain easy to browse
together without adding a false automatic path among every family member.
`Hair tie in mouth` moves to Holding and necessarily resolves to the exact hair-
tie and mouth-hold facts.

The current source still distinguishes the visual criteria for
[`hair bow`](https://safebooru.donmai.us/wiki_pages/hair_bow) and
[`hairclip`](https://safebooru.donmai.us/wiki_pages/hairclip), but now deletes
and aliases the pinned source's formerly clasp-free
[`hairpin`](https://safebooru.donmai.us/wiki_pages/hairpin) identity to
`hairclip`. The pair therefore becomes a recoverable merge candidate without
rewriting historical Image Knowledge. The high-observation exact
[`sphere hair ornament`](https://safebooru.donmai.us/wiki_pages/sphere_hair_ornament)
is the one obvious missing active family identity added in this pass. By
contrast, the shipped `spaceship hair ornament` record has no live exact page
in the pinned export and its current page is deleted, so the audit records it
for the final compatibility-only or recoverable-retirement disposition rather
than inventing a meaning.

Sixty-five new Broader relationships and one necessary-fact group preserve
safe search and suggestion bases. Shape, animal, food, celestial, and other
motif words remain part of their compound ornament identities: the cohort adds
no Allowed Details or Modifier Values that could suggest a detached `star`,
`animal`, or `food` fact or emit it independently into training or generation
text. Twenty-two holds and 12 identity reviews preserve these distinctions.
All 3,648 exact pages and 2,188 ranked Tags pass pinned-source validation.

The third already-categorized semantic-family cohort reviews all 42 shipped
Gloves-category Tags together with 11 neighboring exact concepts whose names or
construction can be mistaken for generic gloves. Fifty-one still-unreviewed
shipped records receive concise identification and prompt meanings, and 23
obvious exact missing identities are added. The source's generic
[`gloves`](https://safebooru.donmai.us/wiki_pages/gloves) identity requires
separate openings for the fingers. Mittens, oven mitts, boxing gloves, baseball
mitts, bridal gauntlets, armored gauntlets, hand wraps, and finger cots therefore
remain distinct when their construction changes what an image depicts or what a
generation prompt should request. `Baseball mitt`, `bridal gauntlets`, and
`yugake` move into the Gloves family; action, holding, armor, biting, cutout,
and other neighboring concepts retain more precise Categories.

Forty-six Broader relationships and 18 necessary-fact groups provide safe
search and suggestion paths. `Glove in mouth` resolves to `gloves` plus `mouth
hold`, `holding gloves` resolves to `holding` plus `unworn gloves`, and `frilled
gloves` resolves to `gloves` plus `frills`. Conversely, generic `gloves` is not
inferred from `no gloves`, `boxing gloves`, or `spiked gauntlets`. Four narrow
Allowed Details policies and 21 scoped Modifier Values cover reviewed color,
material, pattern, and state compounds while keeping detached `black`, `lace`,
`two-tone`, `see-through`, and similar values out of related suggestions and
independent training or generation text. `Two-tone gloves` first retains the
more specific `multicolored gloves` parent, then reaches generic `gloves` on the
next safe relationship step.

The deprecated `santa gloves` router remains available for historical
interpretation but cannot silently emit red, white, or a complete Santa costume.
The mixed `cat paws` identity remains unchanged pending an evidence-backed split
review between humanoid cat-paw hands and cat-themed paw gloves. Forty holds and
23 identity reviews preserve these and other material, length, finger-coverage,
wear-state, action, and neighboring-equipment boundaries. No new merge candidate
is added. All 3,722 exact pages and 2,188 ranked Tags pass pinned-source
validation.

The fourth already-categorized semantic-family cohort reviews the complete
Footwear and Boots families together because their useful boundaries depend on
comparison. The exact pages distinguish shoes below the ankle, durable boots
above it, open sandals, soft indoor slippers, high-top sneakers, and specialized
heels or platforms. Eighty-one still-unreviewed shipped records receive concise
identification and prompt meanings, and 29 exact missing identities are added,
including work boots, cross-laced footwear, platform and pointy types, open-toe
and winged types, footwear-adjustment and removal actions, holding states, shoe
loss, single sandal, and unworn slippers. Eighteen existing Category corrections
move socks, footwear bows, shoelaces, slippers, sneakers, shoes, actions, and
holding states to their precise browsing families.

Current official attire guidance deprecates broad unspecified routers such as
[`black footwear`](https://safebooru.donmai.us/wiki_pages/black_footwear) in
favor of exact footwear types. The audit therefore preserves `black footwear`,
`platform footwear`, `pointy footwear`, `toeless footwear`, `winged footwear`,
and `holding footwear` only for compatibility; none may choose shoes, boots,
sandals, or slippers automatically. `Black footwear` is not merged with `black
shoes`. High tops remain sneakers rather than boots, a footwear bow implies a
bow without choosing a footwear type, shoe soles remain distinct from bare
anatomical soles, and no-shoes states do not assert absent or off-frame objects.

Sixty Broader relationships and 13 necessary-fact groups retain only safe exact
paths. `High heel boots` resolves to both boots and high heels; `holding shoes`
resolves to holding plus unworn shoes; `adjusting shoe` resolves to adjusting
footwear plus shoes; and a visible lost shoe remains unworn shoes. Three narrow
Allowed Details policies and three scoped Modifier Values cover black shoes,
black boots, and leather boots without detaching `black` or `leather` into
related suggestions, training text, or generation prompts. Fifty-six holds
and 24 identity reviews preserve neighboring types, ambiguous broad routers,
source-empty candidates, and non-necessary visual associations. No new merge
candidate is added. All 3,832 exact pages and 2,188 ranked Tags pass pinned-
source validation.

The fifth already-categorized semantic-family cohort reviews 111 exact pages
from the complete Hat category plus the current
[`tag group:headwear`](https://safebooru.donmai.us/wiki_pages/tag_group%3Aheadwear)
type, action/state, and accessory boundaries. Seventy-six still-unreviewed
shipped records receive concise image and prompt meanings, and 35 active exact
missing identities are added. Thirty-three existing Category corrections keep
true hat types together while moving orientation and wear states to Headwear or
On Head, actions to Action or Adjusting, holding and missing states to their
exact families, and rigid hard and pith helmets away from ordinary hats.

The source explicitly defines [`bowl hat`](https://safebooru.donmai.us/wiki_pages/bowl_hat)
as an actual bowl worn on the head, not a bowler-hat subtype, so its safe facts
are `bowl` plus `object on head`. Hard hats and pith helmets are rigid helmets.
Miniature hats retain recognizable hat form but do not collapse into full-size
top or witch hats; fascinators remain light decorative headpieces rather than
functional hats. Animal and motif headwear remains scoped to the compound:
decorative ears, wings, flowers, food, fruit, butterflies, leaves, skulls,
crescents, and stars do not become detached anatomy, objects, animals, food, or
scene facts.

Ninety-two Broader relationships and 12 necessary-fact groups preserve safe
type, state, object, and action paths. Two narrow Allowed Details policies and
13 Modifier Values cover the twelve active color-plus-hat identities and large
hat without detaching colors or size into suggestions or independent training
or generation text. Fifty-five holds and 25 identity reviews preserve nearby
constructions, roles, themes, actions, and attachment targets. The shipped
`cabbie hat` record has no exact source page, while the current exact
[`newsboy cap`](https://safebooru.donmai.us/wiki_pages/newsboy_cap) definition
names cabbie hat as the same identity, so that pair becomes the ninth
recoverable merge candidate without changing either stable record. Sixty
source-less, low-evidence, or newly specialized group names remain queued for
the final evidence-backed existence disposition instead of being added merely
because they appear in a browsing list. All 3,943 exact pages and 2,188 ranked
Tags pass pinned-source validation.

The sixth already-categorized semantic-family cohort reviews 100 exact pages
from the complete direct Tail family plus the current
[`tag group:tail`](https://safebooru.donmai.us/wiki_pages/tag_group%3Atail)
count, color, type, ornament, action, pose, and miscellaneous boundaries.
Seventy-three still-boilerplate shipped records receive concise image and
prompt meanings, and 27 active exact missing identities are added. Six existing
Category corrections move the tail-shaped sex object `anal tail` out of
appearance, move [`tri tails`](https://safebooru.donmai.us/wiki_pages/tri_tails)
and [`quad tails`](https://safebooru.donmai.us/wiki_pages/quad_tails) to Hair
Style, place wrapping and raised states with their actions/poses, and place
`tail ring` with Ring jewelry.

The source distinguishes one
[`forked tail`](https://safebooru.donmai.us/wiki_pages/forked_tail) that divides
partway from [`two tails`](https://safebooru.donmai.us/wiki_pages/two_tails)
with independent origins. It also distinguishes ordinary
[`multiple tails`](https://safebooru.donmai.us/wiki_pages/multiple_tails) from
[`extra tails`](https://safebooru.donmai.us/wiki_pages/extra_tails) relative to
a known character's normal design. `Missing tail` records absence and therefore
cannot suggest a present tail. Ghost lower bodies and arthropod abdomen forms
remain browsable Tail-family concepts without manufacturing an ordinary lower-
back appendage. The exact zero-post `animal tail` source page only says to use
`tail`; because no effective `animal tail` stable record exists, the audit does
not create a redundant router merely to merge it. Source-less shipped `long
tail` and `hedgehog tail` records remain queued for final existence review.

Seventy-two Broader relationships and 21 necessary-fact groups preserve safe
type, count, ornament, action, and pose paths. Three narrow Allowed Details
policies and 17 Modifier Values cover twelve tail colors,
multicolored/striped/two-tone patterns, and large/short size without detaching
modifier fragments into suggestions or independent training/generation text.
Thirty-eight holds and 19 identity reviews preserve species, costume, count,
anatomy, attachment, pose, and explicit-content boundaries. The earlier Ribbon
cohort's `tail ribbon` hold is refined because the complete Tail source lists it
as a tail ornament; it still does not imply `bow` unless a bow shape is visible.
No merge candidate is added. All 4,043 exact pages and 2,188 ranked Tags pass
pinned-source validation.

The seventh already-categorized semantic-family cohort inspects the complete
direct Wings family and reviews 72 exact pages across the current
[`tag group:wings`](https://safebooru.donmai.us/wiki_pages/tag_group%3Awings)
anatomy, construction, type, color, pattern, count, placement, damage, ornament,
pose, action, and false-wing boundaries. Forty-six still-boilerplate shipped
records receive concise image and prompt meanings, and 26 active exact missing
identities are added. `Winged helmet` moves from generic Clothing Accessories
to Armor; wing collars, ornaments, spread poses, hair shapes, alternate designs,
drawn composition, piercings, censoring, and missing anatomy remain in the
Categories that describe what the Tag actually denotes.

The source explicitly separates functional
[`detached wings`](https://safebooru.donmai.us/wiki_pages/detached_wings) from
nonfunctional [`fake wings`](https://safebooru.donmai.us/wiki_pages/fake_wings)
and flat [`drawn wings`](https://safebooru.donmai.us/wiki_pages/drawn_wings).
Likewise, actual [`head wings`](https://safebooru.donmai.us/wiki_pages/head_wings)
differ from wing-shaped hair and headwear ornaments. Missing wings record
character-relative absence and cannot suggest present anatomy. Ankle and leg
wing pages permit anatomical, detached, drawn, or garment-attached forms, so
they retain their precise placement identities without guessing a generic wing
or exact footwear fact. Species-like designs, elemental or plant materials,
supernatural roles, emotions, and censor context remain scoped to their compounds
unless the image independently establishes them.

Fifty-eight Broader relationships and six necessary-fact groups preserve safe
wing, insect-wing, helmet, ornament, pose, hug, piercing, and censor paths.
Three narrow Allowed Details policies and 15 Modifier Values cover twelve wing
colors, multicolored/two-tone patterns, and torn state without detaching values
into related suggestions or independent training/generation text. Gradient,
transparent, miniature, and oversized forms retain safe broad relationships but
do not receive incompatible modifier composition where no reusable standalone
value Tag exists. Forty-four holds and 20 identity reviews preserve anatomy,
construction, placement, count, type, state, and symbolic boundaries.

The source-less shipped `large wings` record and exact active
[`oversized wings`](https://safebooru.donmai.us/wiki_pages/oversized_wings)
page use the same body-scale threshold, so they become the tenth recoverable
merge candidate without changing either stable ID. `Large wings` remains
boilerplate pending that comparison rather than receiving a source-backed claim
it does not have. All 4,115 exact pages and 2,188 ranked Tags pass pinned-source
validation.

The eighth already-categorized semantic-family cohort reviews 80 exact pages
across the complete unresolved Animal Ears and Ears families plus their direct
anatomy, state, placement, accessory, action, absence, and alternate-design
neighbors. Fifty-nine still-boilerplate shipped records receive concise image
and prompt meanings, and 21 active exact missing identities are added.
Twenty-three Category assignments or corrections place piercings, bows,
headwear, hairbands, headphones, interactions, drawn overlays, missing anatomy,
and alternate designs by what they visibly denote rather than their shared ear
word.

The source defines [`animal ears`](https://safebooru.donmai.us/wiki_pages/animal_ears)
as visible animal-like ears on humanoid characters whether real or fake, while
excluding expected ears on ordinary animals. That broad visual identity is safe
for source-backed species forms and visible fake ears, but
[`drawn ears`](https://safebooru.donmai.us/wiki_pages/drawn_ears) remain flat
composition and [`no animal ears`](https://safebooru.donmai.us/wiki_pages/no_animal_ears)
records character-relative absence. `Extra ears` means human ears plus one real
animal-ear pair; `multiple animal ears` means several real animal-ear pairs;
implied hidden human ears remain non-visible evidence. Natural droopy or fully
floppy construction stays distinct from normally upright ears lowering on one
or both sides.

Headwear, hairbands, hoods, and headphones with decorative ears retain fake-ear
and exact accessory facts without creating real anatomy. Animal-ear piercings,
ear bows, ear scrunchies, and ear chains retain their exact placement or
construction. Species-like forms do not manufacture a complete animal or
character role, and ear posture does not select an emotion. The sprawling
earring-motif vocabulary and low-evidence lexical combinations remain separate
families or explicit existence candidates rather than being admitted through
word overlap.

Forty-seven Broader relationships and 17 necessary-fact groups preserve safe
species, state, accessory, piercing, action, and alternate-design paths. One
narrow Allowed Details policy and Modifier Value compose
[`long pointy ears`](https://safebooru.donmai.us/wiki_pages/long_pointy_ears)
without emitting detached `long`. Fifty-one holds and 24 identity reviews
preserve species, anatomy, construction, posture, count, attachment, injury,
and interaction boundaries. The exact zero-post `pokemon ears` page contains
only a direction to `animal ears`, so the pair becomes the eleventh recoverable
merge candidate without changing either stable ID. All 4,195 exact pages and
2,188 ranked Tags pass pinned-source validation.

The ninth already-categorized semantic-family cohort reviews 112 exact pages
across the unresolved Expression family and established missing emotion,
smile, blush, eye, mouth, punctuation-face, reaction, role, composition, and
action neighbors. Seventy-six still-boilerplate shipped records receive concise
image and prompt meanings, and 36 active exact missing identities are added.
Fifty Category assignments or corrections move eye-only forms to Eyes,
mouth and eyebrow anatomy to Face, `turn pale` to Skin, breathing and suppressed
laughter to Action, the full `tehepero` construction to Pose, repeated
expressions to Composition, `color drain` to Effects, the classic drawn smiley
symbol to Text, and interaction control to Occupation / Role.

The source distinguishes a visible construction from the emotion it may
suggest. A round [`:o`](https://safebooru.donmai.us/wiki_pages/%3Ao) mouth does
not by itself prove surprise; [`> <`](https://safebooru.donmai.us/wiki_pages/%3E_%3C)
eyes can accompany happiness, pain, embarrassment, or sadness; raised brows,
blush, heavy breathing, and wavy mouths likewise retain only their visible
facts until the image supports an emotional interpretation. Conversely, an
emotion such as anger, embarrassment, arousal, or sadness does not manufacture
one common facial cue. Compound faces safely retain components only when the
source defines them: wink-and-mouth forms retain exactly one closed eye plus
their mouth form, `sad smile` retains sadness plus smile, and `crazy grin`
retains crazy eyes plus a tooth-showing grin.

The same boundary protects training and generation output. A suction-shaped
`:>=` mouth can occur around a nonsexual object and cannot confirm fellatio;
`assertive female` describes visible control or initiation in an interaction
rather than a detached gender, position, or fetish; and affectionate
`afterglow` does not prove a specific prior act, orgasm, or continuing visible
arousal. Face-local `turn pale`, character- or panel-local `color drain`, and
image-wide `monochrome` remain distinct. A classic drawn `smiley face` remains
a symbol rather than a character smile, typed emoticon, or standardized emoji.

Twenty-eight Broader relationships and 26 necessary-fact groups preserve the
safe component paths. Seventy-seven holds and 23 identity reviews preserve
shape, emotion, severity, cause, symbol, scope, and action boundaries. No
modifier policy is added: the standalone `light` Tag means illumination, so it
cannot safely compose the established subtle `light smile` or faint
`light blush` identities. The exact active `x mouth` definition overlaps the
source-less shipped `:x` record, making that pair the twelfth recoverable merge
candidate without changing either stable ID. Source-less `=3` stays under
existence review, and deprecated `>o<` stays a compatibility identity distinct
from its separately useful components. All 4,307 exact pages and 2,188 ranked
Tags pass pinned-source validation.

The tenth already-categorized semantic-family cohort reviews 81 exact pages
across the unresolved Eyes family and established missing iris, pupil, sclera,
anatomy, count, alignment, prosthetic, effect, expression, text, object, and
action neighbors. Forty-four still-boilerplate shipped records receive concise
image and prompt meanings, and 37 active exact missing identities are added.
Forty-seven Category assignments or corrections use the existing Pupils,
Sclera, Looking, Effects, Missing Bodypart, Expression, Text, Action, Objects,
Covering, Alternate, and Makeup branches when an eye-related Tag principally
describes one of those meanings.

The source separates visible eye structure from a state it may suggest.
[`empty eyes`](https://safebooru.donmai.us/wiki_pages/empty_eyes) can accompany
many emotional, mental, physical, or supernatural conditions without proving
one; [`x x`](https://safebooru.donmai.us/wiki_pages/x_x) likewise does not
prove death, unconsciousness, or fatigue. [`bags under
eyes`](https://safebooru.donmai.us/wiki_pages/bags_under_eyes) do not establish
sleepiness or exhaustion, [`bulging
eyes`](https://safebooru.donmai.us/wiki_pages/bulging_eyes) do not establish
surprise, and a [`sideways
glance`](https://safebooru.donmai.us/wiki_pages/sideways_glance) does not fix
the character's scene-relative gaze direction. Blindness requires depicted
evidence rather than a canonical fact or one common eye convention.

Base-preserving relationships are retained where the meaning is necessary.
[`rainbow eyes`](https://safebooru.donmai.us/wiki_pages/rainbow_eyes),
[`gradient eyes`](https://safebooru.donmai.us/wiki_pages/gradient_eyes), and
[`two-tone eyes`](https://safebooru.donmai.us/wiki_pages/two-tone_eyes) are
specific multicolored-eye constructions; a visibly [`missing
eye`](https://safebooru.donmai.us/wiki_pages/missing_eye) leaves a one-eyed
subject; and glass or single mechanical eyes are specific artificial eyes.
Color remains scoped to the complete eye or pupil identity. `blue eyes` can be
useful for recognition, search, training selection, and generation without
turning detached `blue` into an independent image fact; the same rule protects
rainbow eyes and colored pupils.

Nineteen Broader relationships and two necessary-fact groups preserve these
safe paths. Seventy-two holds and 35 identity reviews preserve structure,
color, count, alignment, cause, state, species, and source-relative boundaries.
The source-less `fiery eye` overlaps the exact active `flaming eye` identity,
while the [`aqua eyes`](https://safebooru.donmai.us/wiki_pages/aqua_eyes)
definition explicitly includes teal irises covered by the source-less shipped
`teal eyes` record; both pairs become recoverable merge candidates without
changing stable IDs. Animated-only `blinking`, deprecated generic `big eyes`,
and series-specific eye systems are not added to this still-image family.
Source-less large-, oval-, and pale-blue-eye names remain explicit existence
decisions. All 4,388 exact pages and 2,188 ranked Tags pass pinned-source
validation.

The eleventh already-categorized semantic-family cohort reviews 67 exact pages
across the unresolved Face family and established missing lip, nose, mouth,
teeth, brow, saliva, shadow, silhouette, expression, cosmetic-object, and
mouth-focus neighbors. Thirty-nine still-boilerplate shipped records receive
concise image and prompt meanings, and 28 active exact missing identities are
added. Thirty-nine Category assignments or corrections place each meaning by
its observable role rather than treating every face-local term as generic Face.

The source distinguishes visible structure from likely interpretation. A
[`red nose`](https://safebooru.donmai.us/wiki_pages/red_nose) does not establish
cold, intoxication, illness, or a clown accessory; a
[`nosebleed`](https://safebooru.donmai.us/wiki_pages/nosebleed) does not prove
arousal or injury; and [`shaded
face`](https://safebooru.donmai.us/wiki_pages/shaded_face) is an expressive
upper-face convention distinct from tangible darkness that hides the face.
Likewise, [`mouth drool`](https://safebooru.donmai.us/wiki_pages/mouth_drool)
is a stylized mouth-outline dip rather than physical saliva, while a
[`saliva trail`](https://safebooru.donmai.us/wiki_pages/saliva_trail) is a
visible connecting strand without automatically proving a kiss.

Colored lips form one narrowly reviewed composition family. The twelve exact
color identities can preserve `lips` for organization and search while the
detached color remains filtered from image suggestions, training text, and
generation prompts. Color alone does not establish lipstick: natural
pigmentation, cosmetics, stains, stylization, and lighting can overlap. Other
Broader and necessary-fact paths retain only visible anatomy or required
components, such as exact nose forms to `nose`, excessive nosebleed to
`nosebleed`, and a [`sneer`](https://safebooru.donmai.us/wiki_pages/sneer) to
its defined smile and disdain components.

Thirty-three Broader relationships, six necessary-fact groups, one Allowed
Details policy, and twelve Modifier Values preserve these safe paths. Sixty-two
holds and 20 identity reviews protect cause, emotion, species, action,
accessory, cosmetic, color-scope, and composition boundaries. The source-less
shipped `big nose` record overlaps exact
[`large nose`](https://safebooru.donmai.us/wiki_pages/large_nose) and becomes a
recoverable merge candidate without changing either stable ID. Generic
`eyebrows`, ambiguous `pouty lips`, source-less `lion nose`, and unsupported
neighbors remain explicit existence or identity decisions. All 4,455 exact
pages and 2,188 ranked Tags pass pinned-source validation.

The twelfth already-categorized semantic-family cohort reviews the 100 highest-
observation unresolved exact Pose records, two direct muscle-display
companions, and 33 exact missing posture, gesture, restraint, interaction,
sexual-position, viewpoint, and weapon identities. The 135 decisions distinguish
what can be seen from likely emotion, intent, role, relationship, or scene
interpretation, and place 58 meanings outside generic Pose when their principal
observable role is Action, Sitting, Sex, Composition, Body anatomy, In, Hair
Style, Gun, or Weapon.

Lexical resemblance is not treated as semantic evidence. The source defines
[`arm cannon`](https://safebooru.donmai.us/wiki_pages/arm_cannon) as a gun that
covers or replaces an arm, while [`flexing`](https://safebooru.donmai.us/wiki_pages/flexing)
is the action of displaying muscles and [`biceps`](https://safebooru.donmai.us/wiki_pages/biceps)
is visible upper-arm anatomy. The added
[`double biceps pose`](https://safebooru.donmai.us/wiki_pages/double_biceps_pose)
is therefore a specific flexing pose that necessarily displays biceps, not an
alias or neighbor of the weapon. This boundary keeps image suggestions and
training or generation text from turning a pose into a weapon or vice versa.

Thirty Broader relationships and 23 necessary-fact groups retain only required
components, such as exact sitting or split forms, bound body-part variants,
count-specific gestures, and visible support or viewpoint facts. One hundred
twenty-one holds and 47 identity reviews prevent unsupported emotion, intent,
occupation, species, sex, camera, or adjacent-pose expansion. Five source-less
ownership or word-order labels become recoverable merge candidates against
their exact reviewed destinations without changing either stable identity.
Other source-less labels remain explicit existence decisions for the later
whole-vocabulary reconciliation. All 4,590 exact pages and 2,288 ranked Tags
pass pinned-source validation.

The thirteenth already-categorized semantic-family cohort reviews the next 100
highest-observation unresolved exact Pose records, six direct shipped count
companions, and 24 exact missing contact, gesture, glass-contact, heart-hand,
clothing-lift, and anatomy identities. The 130 decisions keep visible posture,
contact, count, and object facts separate from inferred emotion, intent,
consent, relationship, role, cause, and motion. Fifty-six meanings move to
Action, Sex, Kissing, Laying, Holding, Adjusting, Food, Shapes, Clothing
Accessories, Grabbing, or Lifting when those branches better describe the
principal observable fact.

This cohort treats visual construction as more important than tempting words.
A [`finger gun`](https://safebooru.donmai.us/wiki_pages/finger_gun) is a hand
gesture and never establishes a real gun. A
[`pillow hug`](https://safebooru.donmai.us/wiki_pages/pillow_hug) safely
specializes object hugging but does not become a person-to-person hug. A
[`condom in mouth`](https://safebooru.donmai.us/wiki_pages/condom_in_mouth)
retains the visibly required condom and mouth-hold facts without manufacturing
oral sex, invitation, or use state. Likewise, exact
[`bunny ears prank`](https://safebooru.donmai.us/wiki_pages/bunny_ears_prank)
is a V sign behind another person's head and remains separate from the two-hand
self-imitation in [`rabbit pose`](https://safebooru.donmai.us/wiki_pages/rabbit_pose).

Twenty-five Broader relationships and 17 necessary-fact groups retain only
required posture, exact sex-position, mouth-held object, visible-symbol,
clothing-lift, shared-object, count, and body-contact paths. One hundred thirty
holds and 26 identity reviews protect against unsupported interpretation and
neighbor expansion. Source-less `bunny pose` overlaps exact `rabbit pose` and
becomes a recoverable merge candidate without changing either stable ID. All
4,720 exact pages and 2,388 ranked Tags pass pinned-source validation.

The fourteenth already-categorized semantic-family cohort completes all 90
remaining exact live or documented Pose records, including six zero-observation
ambiguous legacy routers, and adds 26 exact missing bow, hug, hand-contact,
gesture, accessory, theme, support, and yoga identities. The 116 decisions keep
observable posture, action, contact, count, composition, object, and symbol
facts separate from emotion, intent, consent, role, relationship, cause, or
neighboring pose inference.

The ambiguous `arm between legs`, `hands on own breasts`, `hands on ass`,
`hands in hair`, `hand on leg`, and `hand on forehead` records remain available
to resolve historical vocabulary but carry no automatic relationship path for
identification, suggestions, training output, or generation prompts. Exact
visual constructions retain their useful distinctions: [`flower eyepatch`](https://safebooru.donmai.us/wiki_pages/flower_eyepatch)
requires a worn accessory, while [`flower over eye`](https://safebooru.donmai.us/wiki_pages/flower_over_eye)
does not; [`one arm handstand`](https://safebooru.donmai.us/wiki_pages/one_arm_handstand)
is a specific handstand; and [`pigeon pose`](https://safebooru.donmai.us/wiki_pages/pigeon_pose)
necessarily contains yoga and split geometry without implying flexibility or
pain.

Nineteen Broader relationships and 32 necessary-fact groups retain required
whole-tag facts. One hundred sixteen holds and 35 identity reviews preserve
count, ownership, body-region, motion, intent, and context boundaries. The 16
source-less shipped Pose identities remain explicit existence or recoverable
merge decisions rather than receiving invented definitions. All 4,836 exact
pages and 2,472 ranked Tags pass pinned-source validation.

The fifteenth already-categorized semantic-family cohort completes all 89
unresolved exact Scene Location records, reviews seven central existing indoor,
outdoor, natural, road, station, and amusement-setting companions, and adds 23
exact missing retail, worship, transport, agricultural, lodging, and industrial
locations. The 119 decisions distinguish a visibly established place from
activity, occupation, residents, culture, mood, weather, viewpoint, and objects
that often occur there but are not required.

Relationships retain whole-setting meaning rather than detaching tempting
words. [`ocean`](https://safebooru.donmai.us/wiki_pages/ocean) safely contributes
water and outdoors. [`floating island`](https://safebooru.donmai.us/wiki_pages/floating_island)
contributes island and sky but not a detached `floating` suggestion that could
attach to the wrong subject. [`Tokyo (city)`](https://safebooru.donmai.us/wiki_pages/tokyo_%28city%29)
contributes city without automatically asserting the broader Japan theme, while
the exact [`Mount Fuji`](https://safebooru.donmai.us/wiki_pages/mount_fuji)
landmark necessarily contributes mountain, volcano, and Japan. A visible ferris
wheel remains a ride object and does not establish the wider amusement-park
setting by itself.

Thirty-two Broader relationships and 50 necessary-fact groups preserve only
required setting, structure, water, indoor/outdoor, landmark, and venue-subtype
facts. One hundred nineteen holds and 36 identity reviews retain distinctions
among shore and beach; water bodies; fields, meadows, and rice paddies; shops;
food and nightlife venues; towers; settlements; worship buildings; and ports,
harbors, docks, and piers. All 4,955 exact pages and 2,561 ranked Tags pass
pinned-source validation.

The sixteenth already-categorized semantic-family cohort completes all 165
exact-source unresolved Holding records, including five zero-observation legacy
routers, and adds 20 highest-observation exact missing garment, hair,
instrument, food, weapon-position, body, and detached-head holding identities.
The 185 decisions distinguish a visibly held object from using, carrying,
wearing, ownership, hand count, intent, and associated activity.

This cohort deliberately separates semantic truth from current projection
utility. [`holding sword`](https://safebooru.donmai.us/wiki_pages/holding_sword)
visibly requires a sword, and [`holding guitar`](https://safebooru.donmai.us/wiki_pages/holding_guitar)
requires a guitar, but neither automatically emits the generic `holding`
umbrella. That broader concept remains useful for category organization and
search; emitting it through the present one-size-fits-all related-suggestion
path would add redundant training or generation text. A future search-versus-
training specificity policy may expose it differently without changing the
confirmed detailed fact.

One hundred fifty-nine necessary-object relationships preserve exact held
objects. One hundred eighty-five explicit holds and 30 identity reviews retain
ownership, count, worn-versus-unworn, gentle-versus-forceful contact, body state,
weapon versus musical bow, and object subtype distinctions. Ambiguous `holding
leg`, `holding head`, `holding hair`, and `holding clothes` remain resolvable for
history but emit no automatic suggestion or output. Source-less `holding
eyewear`, `holding fireball`, and `holding helmet` remain explicit existence
decisions rather than receiving invented definitions. All 5,140 exact pages and
2,721 ranked Tags pass pinned-source validation.

The seventeenth already-categorized semantic-family cohort completes the
exact-source Appearance / Body boundary with 152 resolvable unresolved direct
records, four misplaced body companions, 18 exact missing identities, and three
concepts validated from local, Civitai, or combined evidence. The 177 meanings distinguish a visible body trait or
anatomical structure from focus, viewpoint, pose, active contact, sex, exposure,
garment construction, object, drawing error, and internal-organ depiction.
Exact wiki matching is a repeatable coverage method, not the boundary of the
vocabulary or its sole semantic authority. Source-less, newly coined,
generator-specific, specialist, and cross-community concepts remain eligible
when reviewed examples or other versioned evidence establish a stable visual
rule; each decision records the evidence that actually supports it.

Body-part prominence remains a separate visual fact from mere presence:
[`feet`](https://safebooru.donmai.us/wiki_pages/feet) and
[`legs`](https://safebooru.donmai.us/wiki_pages/legs) move to Subject Focus,
while anatomical details such as [`collarbone`](https://safebooru.donmai.us/wiki_pages/collarbone),
[`kneepits`](https://safebooru.donmai.us/wiki_pages/kneepits), and
[`linea alba`](https://safebooru.donmai.us/wiki_pages/linea_alba) remain
Anatomy. `Stomach (organ)` is added as a distinct internal organ rather than
collapsing into the external abdominal `stomach` identity. `Perspective` moves
to Composition, `open hand` and `open hands` to Pose, and `vaginal` to Sex Acts.

Fifty-eight necessary-fact groups retain only required body parts, objects,
states, and action bases. Four narrow Allowed Details policies and six Modifier
Values compose small/large testicles, large clitoris, large feet, and long/short
legs without emitting detached size or length. Thus `large feet` can suggest
`feet` for search and organization, but not standalone `large` for training or
generation. Thirty-two holds and 38 identity reviews block unsafe exposure,
viewpoint, contact, action, count, state, and garment inferences.

The source explicitly deprecates `breast hold`, `unfastened`, and generic
`neck`; they remain resolvable but silent compatibility records rather than
active suggestion authorities. Exact `neck focus` and `bad neck` are added so
the reviewed alternatives are available. A reviewed adult fictional example
and user clarification establish `womb window` as a bounded lower-abdominal
viewing/access feature and `mechanical womb` as a distinct artificial gestation
system that may be body-integrated or a separate engineered chamber. They can
co-occur with the separately reviewed `embedded penetrable sex toy`, but
penetrable function does not establish gestation or a window. These decisions
use per-decision evidence provenance containing only a concise abstract; the
example image, its local path, and its hash are not retained. Source-less
`6 arms` remains an existence decision. All 5,314 exact
pages and 2,735 ranked Tags pass pinned-source validation.

The eighteenth already-categorized semantic-family cohort reviews all 18
unresolved shipped See-Through and Transparent Object records and adds four
missing hollow-body, transparent-body, translucent-body, and x-ray-glasses
identities. The category hierarchy now records scope instead of shared wording:
body material, garment material, non-body object material, imaging composition,
in-world capability, eyewear device, and empty-body state remain distinct.

[`x-ray`](https://safebooru.donmai.us/wiki_pages/x-ray) is the broad audience-
facing reveal of an interior through an otherwise opaque exterior.
[`x-ray vision`](https://safebooru.donmai.us/wiki_pages/x-ray_vision) instead
requires an in-world character or device performing the seeing, and
[`x-ray glasses`](https://safebooru.donmai.us/wiki_pages/x-ray_glasses) is the
specific eyewear device. Route phrases from the reviewed models remain
compositions such as `x-ray` plus `vaginal`, `anal`, or the exact oral act; they
do not become redundant compound aliases.

[`see-through body`](https://safebooru.donmai.us/wiki_pages/see-through_body)
describes a light-transmitting body material. `Transparent body` preserves clear
internal or background detail, while `translucent body` diffuses and obscures
detail. [`Hollow body`](https://safebooru.donmai.us/wiki_pages/hollow_body)
describes an empty interior and can occur with or without either material.
`Womb window` remains a bounded access/viewing feature; `see-through womb`
requires visibility through body material without that port.
`See-through breasts` remains compatibility-only because reviewed usage
conflicts between transparent breast tissue and breasts visible beneath sheer
clothing; those meanings resolve to scoped body or clothing tags instead.

Garment-specific tags retain the reviewed `see-through clothes` parent, but
[`see-through silhouette`](https://safebooru.donmai.us/wiki_pages/see-through_silhouette)
moves to Composition because backlighting can reveal only an outline through
otherwise nontransparent fabric or a curtain. Bare `see-through` is too vague
for unattended use and remains a silent compatibility/search umbrella.
`See-through clothing` and `see-through clothes` become a recoverable merge
candidate. Model-only abbreviations and misspellings remain provenance rather
than global aliases. All 5,327 exact pages and 2,735 ranked Tags pass pinned-
source validation.

The reviewed generator evidence includes the user-selected Civitai models for
[embedded penetrable devices](https://civitai.red/models/294077/embedded-penetrable-sextoy),
[route-specific x-ray sex presentation](https://civitai.red/models/494435/x-ray-vaginal-anal-and-oral-lora-or-ponyxl-and-illustrious),
[x-ray glasses](https://civitai.red/models/9224/x-ray-glasses),
[general x-ray sex composition](https://civitai.red/models/3938/x-ray-hentai-25),
[transparent and translucent bodies](https://civitai.red/models/430316/x-ray-or-see-through-body-concept-or-tranlucent-slime-mechanical-parts-skeleton-and-artificial-vagina),
[see-through silhouettes](https://civitai.red/models/11130/see-through-silhouette),
[see-through clothes](https://civitai.red/models/156205/see-through-clothes-sdxl),
[hollow or see-through bodies](https://civitai.red/models/900659/hollowsee-through-body-illustrious),
and [slime-body transparency](https://civitai.red/models/593933/see-throughbody-slime-ver).

The nineteenth already-categorized semantic-family cohort reviews the complete
source-backed Shirt boundary: 59 exact shipped records, current multi-source
evidence for `black undershirt`, and 17 exact missing types, materials,
constructions, layering states, and actions. Seventy-five new decisions replace
generic notes with visible criteria and prompt distinctions. `Frilled shirt
collar` moves from Shirt to Collar because it can be attached to a blouse or
dress as well as a shirt; `adjusting shirt` and `shirt behind neck` enter the
exact Adjusting and Lifting families.

Sixty-five Broader relationships and nine necessary-fact groups preserve safe
garment, print, pattern, layering, and action bases. Six narrow Allowed Details
policies and 24 Modifier Values cover twelve source-backed shirt colors, denim,
seven reusable patterns, tight and torn state, long length, and black
undershirt. These composition slots never suggest a detached color, material,
pattern, state, or length fact. More specific entailments remain independently
meaningful where appropriate: `college shirt` necessarily includes a printed
shirt, `shirt under sweater` includes both garments, and `frilled shirt collar`
includes frills. Chiffon often being sheer does not establish see-through
fabric, and garment type does not establish occupation, activity, wearer, or
location.

The exact [`shirt under shirt`](https://safebooru.donmai.us/wiki_pages/shirt_under_shirt)
and [`layered shirt`](https://safebooru.donmai.us/wiki_pages/layered_shirt)
pages describe the same two-shirts-worn-in-layers construction. A compatibility
record is added so historical source spelling resolves, but it remains silent
and becomes the twenty-third recoverable merge candidate rather than competing
with `layered shirt` in new annotation or output. Conversely, the source calls
`shirt under dress` ambiguous and redirects among pinafore-dress, skirt-set,
and vest constructions, so no broad record is added. Source-less generated
`black striped shirt`, `blue striped shirt`, and `magenta shirt` remain explicit
existence decisions; lexical composition alone does not activate them. All
5,401 exact pages and 2,735 ranked Tags pass pinned-source validation.

The twentieth already-categorized semantic-family cohort reviews the complete
source-backed Dress boundary: all 66 unresolved direct Dresses records, ten
dress-specific concepts previously filed under neighboring action, accessory,
material, or uniform Categories, and 32 missing general constructions,
materials, patterns, silhouettes, cultural forms, and actions. The reviewed
[Dress index](https://safebooru.donmai.us/wiki_pages/dress) defines a dress as
one garment joining a bodice to a skirt and explicitly distinguishes it from a
separate skirt. `Dress removed`, generic `side slit`, `skirt basket`, and
`turtleneck dress` therefore move to Missing Apparel, Clothing Modifications,
Holding, and Dresses respectively instead of remaining accidental dress types
or neckwear.

The reviewed identity boundary preserves useful generation distinctions.
[`China dress`](https://safebooru.donmai.us/wiki_pages/china_dress) owns qipao,
cheongsam, and Chinese-dress wording; `vietnamese dress` owns áo dài wording.
`Gown` owns the ball-gown alias but remains distinct from the longer evening-
specific `evening gown` and shorter semi-formal
[`cocktail dress`](https://safebooru.donmai.us/wiki_pages/cocktail_dress).
`Nightgown` owns common night-dress spellings, while
[`negligee`](https://safebooru.donmai.us/wiki_pages/negligee) remains its more
specifically delicate, often sheer intimate subtype. These aliases resolve
historical and generator vocabulary without manufacturing duplicate live Tags.

Eighty-two Broader relationships and 21 necessary-fact groups retain exact
garment, material, style, and action facts. Five narrow Allowed Details policies
and 28 Modifier Values cover thirteen colors, denim and latex, nine reusable
patterns, tight and torn state, and long and short length. The composition slots
never suggest detached values: `black dress` yields `dress`, not `black`, and
`denim dress` yields `dress`, not `denim`. `Gold dress` remains a useful exact
identity but is excluded from the color slot because the current standalone
`gold` value is material-scoped. Fifty-two holds prevent style from inventing
events, actions, locations, nationalities, occupations, anatomy, or wearer
intent. Source-indexed but insufficiently clear `cake dress`, `feather dress`,
and `half-dress` stay in existence review. Cumulative pinned-export coverage
reaches 5,506 exact pages and 2,735 ranked Tags; current external evidence
supports `dress removed`, `sideless dress`, and `vietnamese dress`.

The twenty-first already-categorized semantic-family cohort reviews the complete
source-backed Skirt boundary: 54 unresolved direct records, ten skirt-specific
records already filed in neighboring Categories, and 50 exact missing garment,
material, pattern, outfit, layering, action, and cultural identities. The
reviewed [Skirt index](https://safebooru.donmai.us/wiki_pages/skirt) defines a
skirt as a separate waist-hung garment and explicitly says not to tag a dress as
`skirt`. `Belt skirt` therefore moves to Belts because it consists of belts worn
as a covering; `skirt around one leg` moves to Clothes Pull because it is partly
removed; `skirt set` and `skirt suit` move to coordinated Clothing; and
`petticoat` and `tutu` join the Skirt family.

Community wording sometimes differs from ordinary fashion terminology. Exact
[`circle skirt`](https://safebooru.donmai.us/wiki_pages/circle_skirt) means a
skirt or dress skirt visibly spread into a disk because of design or pose; it
does not merely mean fabric cut as a circle. [`Half-skirt`](https://safebooru.donmai.us/wiki_pages/half-skirt)
covers one leg, [`high-low skirt`](https://safebooru.donmai.us/wiki_pages/high-low_skirt)
has a shorter front, and [`showgirl skirt`](https://safebooru.donmai.us/wiki_pages/showgirl_skirt)
has the front completely open. [`Overall skirt`](https://safebooru.donmai.us/wiki_pages/overall_skirt)
has a bib and suspenders, while [`suspender skirt`](https://safebooru.donmai.us/wiki_pages/suspender_skirt)
lacks the bib and a pinafore dress has an attached bodice. These boundaries are
useful both for recognizing images and for generating the intended garment
rather than a nearby silhouette.

Seventy-nine Broader relationships and 27 necessary-fact groups retain only
required garments, materials, patterns, layers, constructions, and action
bases. Five narrow Allowed Details policies and 28 Modifier Values compose
twelve colors, denim, fur, latex, leather, ten reusable patterns, torn state,
and long length without emitting the detached value. Cross-garment `circle
skirt`, `showgirl skirt`, `skirt cutout`, and shorts-under-skirt labels do not
emit generic `skirt`, because the exact source also permits a dress. `Upskirt`
remains a viewpoint rather than garment movement, `under skirt` remains a
physical position, and wet fabric does not manufacture transparency.

Fifty-three holds and 28 identity reviews preserve garment-versus-dress,
integrated-versus-layered bottom, length, pattern, material, outfit, action,
viewpoint, exposure, wearer, and cultural boundaries. Exact `skirt bow` records
an attached bow; source-less `bow skirt` is not merged merely because its words
are reversed. Along with `black pleated skirt`, `dark blue skirt`, and nine
other unsupported compounds, it remains an explicit existence decision. All
5,620 pinned exact pages and 2,735 ranked Tags pass source validation, alongside
16 decisions with explicit local, external, or combined evidence provenance.

The twenty-second already-categorized semantic-family cohort reviews the
complete Pants boundary: 33 unresolved direct records, seven pants-specific
records filed in neighboring Categories, and 32 exact missing garment,
material, pattern, outfit, layering, state, viewpoint, and action identities.
The reviewed [Pants index](https://safebooru.donmai.us/wiki_pages/pants)
defines pants as a lower-body garment divided around both legs and currently
aliases `slacks` and `trousers`. Shorts, footless close-fitting leggings,
variable-use bloomers, and open-seat protective chaps therefore remain distinct
visual structures. `Chaps` moves to Bottoms, coordinated `pant suit` moves to
Clothing, and `torn jeans` moves to Pants. Wearer gender remains a separate
image fact instead of being embedded into the pant-suit garment identity.

Construction and state remain more important than tempting word overlap.
Capri pants are cut below the knee, while pants rolled up are temporarily
shortened. A single pantsleg lacks one leg by design, while pants around one leg
are partly removed. Crotchless pants remain one connected garment, whereas
chaps use two separate protective legs and expose both crotch and seat.
Downpants is a camera view into the rear waistband; pants lift adjusts clothing
upward; pants pull moves it downward. Parachute pants retain the source's fitted
1980s nylon meaning rather than the modern loose harem-pants usage sometimes
attached to the name. These distinctions improve both recognition and the
ability to request the intended silhouette or state during generation.

Fifty-seven Broader relationships and seven necessary-fact groups retain only
required garments, materials, layers, outfit components, and adjustment bases.
Six narrow Allowed Details policies and 24 Modifier Values compose twelve
colors, latex, leather, seven reusable patterns, torn pants, white bloomers, and
torn jeans without independently suggesting the detached modifier value. The
maximal Image Knowledge graph may still retain true broader garment facts;
training profiles decide whether a target vocabulary benefits from emitting
those broader Tags.

Thirty-nine holds and 12 identity reviews preserve garment, length, fit,
construction, action, viewpoint, wearer, occupation, scene, and exposure
boundaries. The shipped source-less `hand down pants` label has neither an
exact pinned page nor a current Pants-index identity, so it moves to
Uncategorized and stays in existence/identity review rather than receiving an
invented meaning or merge with `hand in panties`. Thirteen source-less missing
compounds likewise remain uncreated. All 5,689 pinned exact pages and 2,735
ranked Tags pass source validation, alongside 19 decisions with explicit local,
external, or combined evidence provenance.

The twenty-third already-categorized semantic-family cohort reviews the
complete Shorts boundary: 36 unresolved direct records, four shorts-specific
records filed in neighboring Categories, and 44 missing garment, material,
pattern, sport, layering, action, state, and skin-mark identities. The reviewed
[Shorts index](https://safebooru.donmai.us/wiki_pages/shorts) defines shorts by
incomplete leg coverage and currently aliases `short pants`. `Short shorts`
therefore moves from generic Bottoms into Shorts and follows its current
[length boundary and aliases](https://safebooru.donmai.us/wiki_pages/short_shorts):
roughly a two-inch-or-shorter inseam, with `booty shorts`, `hot pants`,
`hotpants`, and `minishorts` resolving to the same identity. Micro shorts remain
smaller, close-fitting, and often panty-like rather than being merged with that
length class.

Construction matters more than the shared word `shorts`. Current
[Bike Shorts](https://safebooru.donmai.us/wiki_pages/bike_shorts) guidance
covers both cycling and general compression shorts and confirms `biker shorts`,
`spandex shorts`, and the otaku-space `spats` spelling, while loose
[Gym Shorts](https://safebooru.donmai.us/wiki_pages/gym_shorts) use straight
waist and hem lines. Dolphin shorts require curved side notches; buruma are
tight brief-cut Japanese athletic bottoms; basketball shorts use a longer roomy
sport-specific cut; and boxing shorts use recognizable trunks and waistband
styling. Bib cycling shorts include an integrated shoulder bib, overall shorts
include a front overall bib, and suspender shorts attach straps directly at the
waist. None of these garments alone establishes an athlete, sport event,
activity, complete uniform, or wearer identity.

Layer and movement identities preserve direction and garment type. Bike shorts
under shorts, panties under shorts, pantyhose under shorts, leggings under
shorts, pants under shorts, and a bikini bottom under shorts each retain their
exact inner layer. Panties over bike shorts reverses that relationship. Shorts
pull moves a garment down, shorts aside moves it sideways, shorts around one
leg is a narrower partial-removal state, and adjusting shorts need not expose or
remove anything. Shorts tan is a skin-mark identity rather than proof that
shorts or swimwear remain in the image. Hoodie hiding shorts explicitly retains
the concealed garment and must never suggest bottomless, no pants, or nudity.

Sixty Broader relationships and 22 necessary-fact groups retain only valid
garments, sport-use classes, layers, actions, and skin marks. Seven narrow
Allowed Details policies and 29 Modifier Values cover thirteen shorts colors,
denim and latex, nine reusable patterns, torn shorts, and the reviewed blue,
purple, striped, and torn bike-shorts compositions. The compound never emits a
detached modifier: `black shorts`, `denim shorts`, and `torn shorts` suggest the
useful garment base, not `black`, `denim`, or `torn`. The earlier direct
`denim shorts` to `denim` entailment is removed because the typed composition
now preserves that material for structured search and projection without making
an unscoped image suggestion. True broader garment facts may remain in maximal
Image Knowledge; the selected training profile still decides whether a target
vocabulary benefits from emitting them.

Forty-eight holds and 17 identity reviews preserve garment length, fit,
construction, sport purpose, layering direction, movement, exposure,
transparency, and wetness boundaries. The source-less zero-observation `dark
blue shorts` record and the exact-source but deprecated ambiguous `legwear under
shorts` record move to Uncategorized and remain excluded from suggestion and
training paths. Deprecated or uncertain missing labels such as `beige shorts`,
`lace-up shorts`, `shorts over legwear`, and `shorts under shorts`
remain explicit existence decisions rather than new vocabulary. All 5,768
pinned exact pages and 2,735 ranked Tags pass source validation, alongside 24
decisions with explicit local, external, or combined evidence provenance.

The twenty-fourth already-categorized semantic-family cohort reviews the
complete Panties boundary: 16 unresolved direct records, 49 panties-specific or
structurally adjacent records filed in neighboring Categories, three earlier
family anchors needing Category correction, and 62 missing garment, color,
pattern, material, state, layer, displacement, action, placement, and theme
identities. Current [Panties guidance](https://safebooru.donmai.us/wiki_pages/panties)
defines the garment as crotch-covering underwear with no substantial leg
section and confirms `pantsu` as an alias. The dedicated Panties Category now
contains that no-leg garment family; boyshort panties remain short-legged
underwear rather than an implication of conventional panties, and bikini
bottoms remain swimwear.

Construction terms are deliberately compositional instead of interchangeable.
Generic [`thong`](https://safebooru.donmai.us/wiki_pages/thong) describes a
narrow back across underwear and swimwear, while current
[`thong panties`](https://safebooru.donmai.us/wiki_pages/thong_panties)
identifies panties with that back. A g-string reduces the back to literal
strings, a c-string uses a flexible strapless C-shaped frame, a T-back has a
recognizable T-shaped rear, string panties may retain full-sized panels, and
backless panties omit the rear panel. Highleg describes elevated leg openings;
high-waist describes waistband height; micro describes overall coverage. These
boundaries let identification and generation request an exact silhouette
without treating related lingerie names as synonyms.

Visibility and movement preserve the observed mechanism. [`Pantylines`](https://safebooru.donmai.us/wiki_pages/pantylines)
are outlines through tight opaque clothing; panties visible through clothes
show the inner garment itself through a transparent outer layer; see-through
panties describe transparency of the underwear fabric; panty peek exposes only
a small actual edge; and pantyshot is an unintended fuller view beneath a skirt
or dress. Panty pull moves the garment down, panties aside moves it sideways,
panty lift stretches it away from the body, and adjusting panties need not
remove or expose anything. Exact ankle, foot, thigh, one-leg, finger, tail,
head, face, mouth, breast, penis, and layering identities retain their observed
placement without manufacturing nudity, wearer gender, a sexual act, or a
removal cause.

Seventy-one Broader relationships and 47 necessary-fact groups retain only
required garments, constructions, layers, positions, and actions. Four narrow
Allowed Details policies and 29 Modifier Values compose thirteen colors, fur,
lace, latex, satin, eleven reusable patterns, and torn state. The compound never
emits a detached value: `black panties`, `lace panties`, `camouflage panties`,
and `torn panties` suggest the useful garment base rather than `black`, `lace`,
`camouflage`, or `torn`. Multi-property `black lace panties`, `black striped
panties`, `black frilled panties`, and `yellow striped panties` instead preserve
their two exact garment facts; the current single-value composition contract
does not pretend that either detached fragment is a complete image fact.

Sixty-two holds and 23 identity reviews preserve garment, material, pattern,
layering, visibility, placement, action, cause, wearer, and theme boundaries.
The exact but deprecated `hand in panties` router and source-less `hand down
panties` remain non-projecting compatibility or existence records until the
owner-specific concepts are selected. Source-less `panties removed` likewise
emits nothing and becomes the twenty-fourth recoverable merge candidate with
the established `unworn panties` identity. Twenty-one other ambiguous,
deprecated, reversed, or insufficiently supported labels remain explicit
existence decisions instead of new vocabulary. All 5,874 pinned exact pages and
2,735 ranked Tags pass source validation, alongside 45 cumulative decisions
with explicit local, external, or combined evidence provenance.

The twenty-fifth already-categorized semantic-family cohort completes the Bra
and remaining Underwear boundary with 154 decisions: every remaining unresolved
direct record, adjacent athletic-top, lingerie, fundoshi, visibility, movement,
placement, and wearer-context records, and 95 source-backed missing identities.
Current [Bra guidance](https://safebooru.donmai.us/wiki_pages/bra) identifies a
conventional breast-supporting undergarment, so the exact `bra` identity safely
specializes [Underwear](https://safebooru.donmai.us/wiki_pages/underwear).
Colors, materials, patterns, construction, damage, wetness, removal, and
placement retain that garment base without manufacturing wearer gender,
exposed anatomy, cleavage, nudity, or an alluring presentation.

[Sports bras](https://safebooru.donmai.us/wiki_pages/sports_bra) are deliberately
different. They are tight athletic support tops commonly usable as outerwear,
not conventional underwear by definition, so neither `sports bra` nor its
color, pattern, transparent, torn, lift, or pull compounds imply `bra` or
`underwear`. This distinction matters to both identification and generation: a
prompt for a sports bra should not silently introduce lingerie, while a model
observation of one should not become a false underwear fact. A conventional
bra, bikini top, bandeau, crop top, bustier, corset, and sports bra remain
separate silhouettes and use contexts even when several can support or cover
the breasts.

Construction and visibility retain their observable mechanisms. A
[cupless bra](https://safebooru.donmai.us/wiki_pages/cupless_bra) has intentionally
open cups, while a [shelf bra](https://safebooru.donmai.us/wiki_pages/shelf_bra)
supports from below with the breasts otherwise uncovered. `Bralines` are the
outline of a bra through tight opaque clothing; `bra visible through clothes`
shows the inner garment through transparent outer clothing; and `see-through
bra` describes transparent bra fabric. `Bra peek`, `bra slip`, `bra lift`, `bra
pull`, absence, unfastening, and complete removal likewise remain different
image facts instead of aliases or inferred causes.

[Lingerie](https://safebooru.donmai.us/wiki_pages/lingerie) remains an Underwear
presentation umbrella rather than an automatic consequence of every bra or
pair of underwear. `Cat lingerie` specializes that outfit identity, while
briefs, boxer briefs, boxers, bikini briefs, and jockstraps specialize generic
underwear without selecting wearer gender. `Male underwear` is retained only
when the source or reviewed context explicitly supplies that wearer-context
identity; garment cut and color alone do not establish `1boy`, male anatomy, or
who is wearing it. This preserves useful source vocabulary without turning a
clothing classifier into a gender classifier.

[`Fundoshi`](https://safebooru.donmai.us/wiki_pages/fundoshi) remains general
Clothing because the traditional wrapped garment may function as underwear,
swimwear, or festival clothing. Its black, red, wet, construction, pull, and
aside compounds preserve fundoshi identity but do not choose one of those
contexts or infer a wearer. `Organic bra` and `claw bra` instead describe
anatomical breast coverings and belong to Body; `polka dot swimsuit` belongs to
Swimsuit. These placements favor what an image actually depicts over lexical
similarity to the word “bra” or the Category where a community import happened
to arrive.

One hundred nineteen Broader relationships and 26 necessary-fact groups retain
only required garments, constructions, visibility, movements, placements, and
actions. Ten narrow Allowed Details policies and 63 Modifier Values compose
reviewed colors, materials, patterns, and states for bras, sports bras, explicit
male-underwear context, and fundoshi. Modifier composition remains available to
structured search, exact reconstruction, and future maximal-compatible training
projection, but it is not a Related-Tag edge: `black bra`, `lace bra`, `black
sports bra`, and `black fundoshi` suggest their useful garment base, never the
context-free fragments `black` or `lace`. Training profiles may later suppress
a redundant broad garment for a target vocabulary without deleting either
confirmed fact from maximal Image Knowledge.

Forty-three holds and 36 identity reviews preserve garment, anatomy,
construction, transparency, outline, action, absence, displacement, wearer,
role, and presentation boundaries. Source-less `beltbra` remains a silent
Uncategorized compatibility record and becomes the twenty-fifth recoverable
merge candidate with supported `belt bra`; stable IDs remain unchanged until
that comparison workflow runs. Fifteen other ambiguous, deprecated, narrow, or
insufficiently supported identities remain explicit existence decisions rather
than guessed vocabulary. All 6,013 pinned exact pages and 2,735 ranked Tags pass
source validation, alongside 60 cumulative decisions with explicit local,
external, or combined evidence provenance.

The twenty-sixth already-categorized semantic-family cohort completes the
Swimsuit, Bikini, and One-piece boundary with 166 decisions: every unresolved
direct record in those Categories, adjacent movement, layering, protection,
component, transparency, and wetness records, and 68 missing identities.
Current [Swimsuit guidance](https://safebooru.donmai.us/wiki_pages/swimsuit)
defines the broad bathing garment, while [Bikini guidance](https://safebooru.donmai.us/wiki_pages/bikini)
requires a separate top and brief-like bottom with the midriff prominently
exposed, and [One-piece swimsuit guidance](https://safebooru.donmai.us/wiki_pages/one-piece_swimsuit)
requires one connected crotch-and-torso garment.

CollectiGen adds the observable umbrella `two-piece swimsuit` and independently
observable `bikini top` and `bikini bottom` identities from the reviewed family
definitions. This is a deliberate improvement over treating every component as
a full set: top-only, bottom-only, component pull, lift, aside, untied, unworn,
and one-leg states stop at the appropriate component. A complete bikini safely
rolls up through two-piece swimwear, while a tankini keeps its more covering
tank-style top and a one-piece remains connected. This structure benefits image
identification, related suggestions, and generation prompts without relying on
lexical fragments.

Similar silhouettes do not erase garment use or wearer boundaries. A bikini
top is swimwear rather than a bra; a bikini bottom is swimwear rather than
panties; a slingshot swimsuit remains its own community class rather than a
one-piece; a rash guard is a protective watersports shirt; and bikini armor is
armor. `Sports bikini` remains non-projecting because documented usage includes
both literal beach-volleyball swimwear and sports-bra-plus-buruma track
uniforms. Swim briefs, trunks, jammers, and legskin now imply only swimwear:
their cuts cannot manufacture `male swimwear`, `1boy`, anatomy, or composition
focus. Explicit male-swimwear source context remains valid when actually known.

Visibility and state remain scoped to the garment. `See-through bikini` and
`see-through one-piece swimsuit` preserve their construction and the necessary
transparent-clothing fact without inferring nipples, genitals, nudity, or
wetness. Wet, torn, taut, shiny, layered, under-clothes, over-clothes, cover-up,
pull, lift, aside, tug, adjustment, and theft concepts retain their documented
mechanism rather than collapsing into exposure or removal. Complete-set color
compounds preserve the useful bikini or one-piece base but do not suggest the
detached context-free color. Maximal Image Knowledge may retain both a true
specific garment and its true broader class for search; a named training
projection later decides whether emitting both helps its target vocabulary.

One hundred thirty-three Broader relationships and 24 necessary-fact groups
retain only supported garments, components, layers, and actions. Two narrow
Allowed Details policies and 28 Modifier Values compose fourteen reviewed
colors each for complete bikinis and one-piece suits. Twenty-one holds and 25
identity reviews preserve construction, component, wearer, action, visibility,
and context boundaries. Zero-observation `bikini lift` and `highleg swimsuit`,
unsupported `o-ring swimsuit`, and unqualified `front zipper swimsuit` remain
silent Uncategorized compatibility records. The last is the twenty-sixth
recoverable merge candidate with the supported Realise design; stable identity
comparison remains required before any merge. All 6,173 pinned exact pages and
2,735 ranked Tags pass source validation, alongside 66 cumulative decisions
with explicit local, external, or combined evidence provenance.

The twenty-seventh already-categorized semantic-family cohort completes every
unresolved direct Composition and Background record, plus adjacent blur, crop,
and generic-pattern anchors. Its 170 decisions include 37 collision-free
additions grounded in the current [Image Composition index](https://safebooru.donmai.us/wiki_pages/tag_group%3Aimage_composition)
and [Backgrounds index](https://safebooru.donmai.us/wiki_pages/tag_group%3Abackgrounds).
Those indexes are evidence catalogs rather than the application taxonomy: 37
additions receive reviewed homes and 51 existing outliers move to Camera Angle,
Camera Effects, Image, Text, Color Theme, Print, Subject Count, Subject Focus,
Objects, Lighting, Comic Layout, Artstyle, or Artist/Watermark according to what
the record actually means. A literal
arch, open door, or mass of ice is not a background type merely because it may
appear behind a character. `Tegaki` is historical source provenance and must
not be inferred from visual style or emitted as an ordinary generation token.

Contextual details remain contextual. Specific background patterns may roll up
to `patterned background`, but they do not suggest detached `polka dot`,
`gingham`, star, flower, animal, weapon, or color Tags. `Fake transparency` is a
visible grey-white checkerboard baked into the pixels, so it may retain the
broader checkered-background fact but never actual alpha transparency. A photo,
screenshot, collage, comic panel, 3D render, sketch, or realistic-looking
background does not make the whole image photographic, captured, collaged,
comic, rendered, unfinished, or realistic. This is why the cohort adds no
Allowed Details or Modifier Values even though many names have lexical
modifier shapes.

The review deliberately preserves useful broad Image Knowledge where the fact
is still clear. `Night sky` safely entails the complete `night` and `sky` facts;
`dark blue gradient background` entails full blue-background and gradient-
background facts; `light blue background` remains a pale specialization rather
than being erased into blue. `Multicolored background` remains a broad unresolved
arrangement for search, while a training profile can prefer colorful, gradient,
or two-tone output when supported. Only `starry background` is demoted to a
silent compatibility router because the wording cannot distinguish drawn star
symbols from actual celestial stars.

CollectiGen also keeps `male pov` as a visible specialization of generic `pov`,
symmetric with `female pov`, instead of adopting the community alias that treats
male as the unmarked case. The distinction requires viewer-owned anatomy,
clothing, or another clear first-person cue; it never manufactures `1boy`,
`1girl`, genitals, breasts, hands, or the gender of the depicted foreground
subjects. This is a product-level improvement for balanced image identification
and controllable generation while generic POV remains available when viewer
gender is not visible. The alias-history evidence remains attributed through
the reviewed external [generation-tag database](https://huggingface.co/datasets/NEXTAltair/genai-image-tag-db/viewer/default/parquet_danbooru?p=6),
and current model/prompt evidence supports retaining background-only realism and
dark-gradient controls without promoting either source into semantic authority.

Forty-nine Broader relationships and four necessary-fact groups encode only
these safe paths; 29 holds and 16 identity reviews record the nearby paths that
must remain decisions. All 6,339 pinned exact pages and 2,735 ranked Tags pass
source validation, alongside 70 cumulative decisions with explicit local,
external, or combined evidence provenance. The effective graph now contains
25,179 relationships and 12,902 Tags; 6,029 notes still need later categorized-
family review before the separate whole-vocabulary sanity pass.

The twenty-eighth already-categorized semantic-family cohort completes the
unresolved Subject Count, Subject Focus, Subject Relationship, and Interspecies
boundary with 124 decisions and 46 collision-free additions. The maintained
[Character Count index](https://safebooru.donmai.us/wiki_pages/tag_group%3Acharacter_count)
distinguishes focused countable characters from insignificant background
people; the [Focus Tags index](https://safebooru.donmai.us/wiki_pages/tag_group%3Afocus_tags)
distinguishes visible presence from compositional emphasis; and the
[Family Relationships index](https://danbooru.donmai.us/wiki_pages/tag_group%3Afamily_relationships)
provides the reviewed kinship inventory. Family facts require trusted identity
or narrative context and are never manufactured from age, resemblance,
clothing, or apparent familiarity.

CollectiGen intentionally adds `female focus` as the symmetric counterpart to
male and other focus even though the source community historically treated
female subjects as an unmarked default. It also adds `5others`, 13 maintained
focus identities, and 30 indexed family relationships. Exact subject counters
remain exact Image Knowledge and do not automatically expand into vaguer
`multiple girls`, `multiple boys`, `multiple others`, or `multiple characters`
suggestions. Those broader facts may still be retained when independently
known for search and organization, while a training profile decides which
level best serves its target vocabulary.

Ordinary language and community model usage diverge around `interspecies`.
The maintained [Interspecies definition](https://safebooru.donmai.us/wiki_pages/interspecies)
uses it for romantic or sexual pairings between different human-like species,
excludes basically-human kemonomimi, and separates ordinary-animal interaction
as bestiality. Redefining that established token for neutral co-presence would
therefore contaminate existing model prompts. CollectiGen instead adds the
canonical neutral fact `mixed species`: two or more supported species are
present, with no implied interaction, romance, sex, or bestiality. Exact neutral
participant combinations such as `animal with human` may imply mixed-species
composition only. `Kemonomimi with human` no longer implies interspecies, and
`furry with furry` does not assert different species because both furry
characters may share one.

The pass also corrects a safety-sensitive identity. `Child on child` is restored
as the visible canonical name for the explicit tag, not a neutral two-child
composition. The ambiguous `child with child` wording remains searchable only
as a legacy alias. An old promoted override had erased the community record's
reviewed explicit/minor-content classification; the audited default now
restores it and records that content-sensitive meaning plainly.
The semantic compiler can reproduce reviewed sensitivity corrections, remove a
stale inline implication, and compile scoped Contrary Values rather than
depending on unrelated hand-edited graph records.

Twenty-five audited constraints complete female, male, and other-gender counts
through `5` and `6+`, complete solo contradictions, distinguish solo from solo
focus, and preserve gender-focus and shared-bathing boundaries. Twenty-eight
Broader paths and 65 necessary-fact groups support safe identification without
detached or interpretive suggestions. Twenty-nine holds and 18 identity
reviews preserve count versus focus, neutral presence versus interaction,
family evidence, bathing versus sex, height versus overall scale, and yuri,
bisexual-female, and futanari-female distinctions. `Background characters` /
`people` and deprecated `mixed bathing` / `mixed-sex bathing` become the
twenty-seventh and twenty-eighth recoverable merge candidates; neither is
silently merged.

All 6,447 pinned exact pages and 2,735 ranked Tags pass source validation,
alongside 86 cumulative decisions with explicit local, external, or combined
evidence provenance. Cumulative coverage reaches 6,533 decisions across 65
cohorts and 1,270 reviewed additions. The effective vocabulary contains 12,948
Tags; 5,952 notes still need later categorized-family review before the
separate whole-vocabulary sanity pass. Deterministic compilation reports 25,296
Tag relationships, including 34 compiled Contrary Values.

The twenty-ninth already-categorized semantic-family cohort completes the
unresolved Species boundary with 106 decisions: all 97 unresolved direct
records plus nine maintained missing counterparts or parent identities. The
review uses the indexed [Legendary Creatures](https://safebooru.donmai.us/wiki_pages/tag_group%3Alegendary_creatures),
[Monster Girl](https://safebooru.donmai.us/wiki_pages/monster_girl), and
[Monster Boy](https://safebooru.donmai.us/wiki_pages/monster_boy) conventions
as evidence catalogs, then assigns each concept by what an image identifies.
The effective Species Category contains 139 records and no placeholder notes.

Species identity, anatomy, body plan, scale, and role remain separate facts.
`Cyclops` belongs to Eyes because one centered anatomical eye defines it even
for a robot. `Giant`, `giantess`, `giant male`, `mini person`, `minigirl`, and
`miniboy` belong to Body because relative scale—not biological kind—defines
them. `Witch` and `wizard` are magic-user roles, while `animalization` is a
transformation theme. Deprecated [`human`](https://safebooru.donmai.us/wiki_pages/human),
[`kemonomimi`](https://safebooru.donmai.us/wiki_pages/kemonomimi),
[`spirit`](https://safebooru.donmai.us/wiki_pages/spirit), and `asian`, plus
unsupported `devil girl` and `white tiger girl`, remain non-projecting
compatibility or existence-review vocabulary instead of pretending an
ambiguous word is a visible species fact.

Thirty-two Broader paths and six necessary-fact paths retain useful exact
hierarchy without guessing a design. A `dark elf` remains an elf; an `arachne`
is both the spider-bodied specialization of spider girl and necessarily a taur;
a mermaid remains merfolk and a monster girl. Conversely, a bear girl need not
show bear ears, a raccoon girl need not expose every stereotypical marking and
appendage, and broad kemonomimi does not select animal ears or a transformation
mode. The unsupported white-tiger compound no longer manufactures tiger girl,
ears, tail, stripes, and white fur. These removed implications are important to
both identification and training: confirmed broad Image Knowledge may remain
searchable, but only independently visible or logically necessary traits should
be projected as training facts or related suggestions.

One Allowed Details policy and two Modifier Values compose only `red oni` and
`blue oni` with the oni base. The scoped color can support exact reconstruction
and generation prompting without becoming a detached `red` or `blue`
suggestion. Thirty-four holds and 21 identity reviews preserve boundaries among
minor animal-person traits, substantial monster-person anatomy, taur body
plans, mythic identities, roles, transformations, and setting context. `Devil`
/ `demon` and `devil girl` / `demon girl` become recoverable merge candidates;
stable IDs remain unchanged until history is compared.

All 6,551 pinned exact pages and 2,735 ranked Tags pass source validation,
alongside 88 cumulative decisions with explicit local, external, or combined
evidence provenance. Cumulative coverage reaches 6,639 decisions across 66
cohorts and 1,279 reviewed additions. The effective vocabulary contains 12,957
Tags, 107 effectively Uncategorized records, and 5,855 notes still needing
later categorized-family review. Deterministic compilation reports 25,333 Tag
relationships: 20,494 Other Names, 3,036 Broader Tags, 979 Also Means groups,
152 Allowed Details policies, 638 Modifier Values, and 34 Contrary Values.

The thirtieth already-categorized semantic-family cohort completes every direct
Objects record whose note was still blank or boilerplate: 138 decisions, of
which 125 have exact pages in the pinned export and 13 are source-less shipped
identities. The review treats Objects as physical things or materials rather
than a catch-all for any noun. The source's separate sport and object forms for
[`basketball`](https://safebooru.donmai.us/wiki_pages/basketball) and
[`basketball (object)`](https://safebooru.donmai.us/wiki_pages/basketball_%28object%29),
and likewise volleyball, move the sport contexts to Theme while retaining the
balls as Objects. Chess, mahjong, shogi, tarot, and Duel Monsters likewise
describe a game, imagery, or franchise context rather than one guaranteed
physical item. Energy balls, magic restraints, and magic symbols are visible
Effects; the sun is a Scene element; petals resting on liquid are Composition;
ambiguous red liquid and lotion are Fluid; bamboo shoot is Food; and gag
constructions plus condom packaging are Sex Objects. The ambiguous
legacy words `club`, `lights`, and `phone screen` cannot select one stable image
fact and therefore remain searchable but silent in Uncategorized.

Object presence never silently becomes a scene or action. A soccer ball does
not establish a soccer match; a riding crop or whip does not establish striking,
horses, bondage, or consent; a national flag does not establish subject
nationality or current location; and a tickle machine does not prove that it is
running or that its context is sexual. The same discipline preserves broad
Image Knowledge for search while letting a training profile emit only the most
useful supported vocabulary. Heart-shaped boxes, pillows, and balloons safely
retain both their object and heart-shape facts, but no romance or holiday is
invented. Color is scoped similarly: the five exact black, blue, green, red,
and white feather identities compose the reviewed `feathers` base with Color
Modifier Values, so the complete compound can be reconstructed without ever
suggesting detached `white` merely because `white feathers` is present.

The source-less records receive explicit evidence boundaries rather than
definitions inferred from wording alone. A public
[`backpack removed` example](https://safebooru.org/index.php?id=4304947&page=post&s=view)
shows the associated backpack still present but unworn. Public `stuffed bunny`
examples co-tag it as a stuffed animal and toy, supporting the same visible
identity as stuffed rabbit. The maintained
[`Poke Ball Legends` item reference](https://www.serebii.net/itemdex/pokeballlegends.shtml)
supports the older Legends-era capture-ball subtype. A mainstream
[`tickle machine` example](https://comicbook.com/anime/news/my-hero-academia-sir-nighteye-tickle-torture-anime/)
and current independent usage establish a machine designed to tickle without
making either sexual or coercive context universal. `Blinds` / `window blinds`,
singular `feather` / `feathers`, and `stuffed bunny` / `stuffed rabbit` become
recoverable merge candidates. Seven other low-evidence constructions remain
explicit existence-review records with deliberately narrow observable notes.

Ninety-five reviewed semantic paths, one Allowed Details policy, five Modifier
Values, 67 holds, and 15 identity reviews encode these boundaries. Cumulative
coverage reaches 6,905 decisions across 68 cohorts, including 170 decisions
with explicit local, external, or combined evidence. The effective vocabulary
remains 13,010 Tags; 5,642 notes still need later categorized-family review.
Deterministic compilation reports 25,502 Tag relationships: 20,494 Other Names,
3,174 Broader Tags, 987 Also Means groups, 154 Allowed Details policies, 659
Modifier Values, and 34 Contrary Values.

The thirty-first already-categorized semantic-family cohort completes every
direct Clothing Accessories record whose note was still blank or boilerplate:
120 decisions, of which 119 have maintained exact pages and one is a source-less
shipped identity. The maintained
[`Accessories`](https://safebooru.donmai.us/wiki_pages/tag_group%3Aaccessories)
group treats fashion accessories as wearable or attached details, while also
listing families such as bags, jewelry, headwear, and eyewear that CollectiGen
can place more precisely. Ninety-five Category corrections therefore move bags,
cases, portable devices, loose ornaments, and ritual objects to Objects;
protective helmets and forearm guards to Armor; crowns, wreaths, and other
headwear to Headwear; and jewelry, neckwear, belts, socks, footwear, garment
construction, symbols, facial marks, and expression into their semantic
branches.

Category names do not override inherited meaning. The current Eyewear category
has `glasses` as its effective base, so putting goggles, monocles, eyepatches,
scouters, or head-mounted displays there would falsely assert ordinary glasses.
Only `bespectacled` and pince-nez use that branch because their maintained
meanings necessarily include glasses; other eye equipment remains under broad
Accessories while exact relationships such as diving mask or ski goggles to
goggles remain available. The source likewise distinguishes a forehead
[`circlet`](https://safebooru.donmai.us/wiki_pages/circlet), an atop-the-head
[`tiara`](https://safebooru.donmai.us/wiki_pages/tiara), ceremonial
[`crown`](https://safebooru.donmai.us/wiki_pages/crown), and fallback decorative
[`headpiece`](https://safebooru.donmai.us/wiki_pages/headpiece), so those names
remain separate identities rather than one merged ornament.

Relationship projection stays scoped to what the compound guarantees. A bag
charm remains a charm attached to a bag and a cellphone charm remains attached
to a phone, supporting broad Image Knowledge and search while allowing a
training profile to emit the more informative compound. Maintained
[`blush stickers`](https://safebooru.donmai.us/wiki_pages/blush_stickers)
describe stylized cheek marks that can be permanent decorations; they do not
necessarily establish blush, adhesive material, makeup, or embarrassment. The
2026-09-09 screenshot-driven review therefore withdraws the guaranteed blush
relationship while preserving the complete Tag identity and user image decisions.
The same review separates `arm up` / `arms up` (hands at roughly eye level or
higher) from `hand up` / `hands up` (below eye level), retaining one-versus-both
counts and removing automatic cross-height relationships. These are distinct
pose labels, not redundant facts to merge. Salute and raised-fist gestures
also lack a guaranteed below-eye height, so their lower-hand implications are
withdrawn while valid salute and fist-pump subtype paths remain.
The authorized `BUG-212` follow-up also withdraws `sitting split -> sitting`
and `^q^ -> tongue out`: the recorded stomach-lying and drool-mouth alternatives
do not establish those targets. Retain `sitting split -> split` and independently
supported sitting/tongue-out relationships. This conservative correction changes
no Tag identity, meaning, category, personal override or confirmed image fact.
Flower
bracelets, star stickers, heart o-rings, animal bags, and print bowties retain
their complete visual identities without automatically suggesting detached
flower, star, heart, animal, or print Tags. No new Allowed Details or Modifier
Values are justified, because none of these compounds establishes a reusable
dimension whose value should be suggested independently.

The stable `barefoot sandals (jewelry)` record adopts the maintained `barefoot
sandals` wording while preserving its old qualified name as an alias; its note
keeps decorative foot jewelry separate from sole-bearing sandals, generic
barefoot state, anklets, and toe rings. The community source aliases `keychain`
to `charm (object)`, but CollectiGen keeps the identities separate because
key-bearing hardware and a decorative hanging charm provide useful different
visual structure for identification and generation. Source-less `feather
armlet` has no maintained exact page, current public Tag, or public examples and
therefore becomes searchable but non-projecting Uncategorized compatibility
vocabulary pending evidence rather than receiving `armlet` and `feathers`
relationships from its words alone.

Seventy-eight reviewed semantic paths, 76 holds, and 20 identity reviews encode
these boundaries. Cumulative coverage reaches 7,025 decisions across 69
cohorts, including 171 decisions with explicit local, external, or combined
evidence. The effective vocabulary remains 13,010 Tags; 5,522 notes still need
later categorized-family review and 82 records are effectively Uncategorized.
Deterministic compilation reports 25,581 Tag relationships: 20,495 Other Names,
3,247 Broader Tags, 992 Also Means groups, 154 Allowed Details policies, 659
Modifier Values, and 34 Contrary Values.

The thirty-second already-categorized semantic-family cohort completes all 129
direct blank or boilerplate records in the structural Apparel umbrella and its
general Clothing child. The maintained
[`Attire`](https://donmai.moe/wiki_pages/tag_group%3Aattire) group distinguishes
garments, styles, patterns, traditional clothing, and garment states, while
CollectiGen's hierarchy additionally separates accessories, uniforms, armor,
footwear, headwear, swimwear, and precise garment families. Apparel therefore
remains the useful structural umbrella and Clothing remains its general-garment
child; collapsing them would discard hierarchy rather than remove duplication.
Ninety-eight Category corrections move roles, uniforms, underwear, wraps,
outerwear, armor, masks, garment modifications, effects, and the Western theme
to their semantic homes.

The pass applies visible-evidence discipline rather than inferring a wearer from
their clothing. Hanbok, hanfu, Ainu, Arabian, Egyptian, German, Greek, Korean,
and Japanese garments do not manufacture nationality, ethnicity, religion, era,
location, or mythology. Gakuran and prison clothes can preserve a uniform
identity without proving student or prisoner status; a surgical mask does not
prove illness or medical occupation; a fetish outfit does not prove bondage.
Role Tags such as ballerina, miko, nun, priest, and waitress move to Occupation /
Role, while their garments remain distinct identities usable when only clothing
is visible.

Pattern composition is deliberately asymmetric. `Argyle clothes`, `checkered
clothes`, `multicolored clothes`, and `striped clothes` now have reviewed
`clothes` plus pattern structure for organization, reconstruction, and
generator-aware projection, but Related Tags do not suggest the detached
pattern value or the vague `clothes` base. This preserves the maximal compound
in Image Knowledge without teaching image-wide color or pattern claims and lets
training profiles omit an unhelpful broad ancestor. Exact broad paths remain
only where they improve identification, such as torn bodysuit to bodysuit,
horned mask to mask, breast bondage to bondage, and gakuran to school uniform.

Six source-less records receive explicit evidence-based treatment. Current
public usage supports `clothes removed`, `horned mask`, and the correctly spelled
`pelvic curtain aside`; the last replaces misspelled `pelvic curtain asside`
while retaining the old spelling as an alias. `Egyptian attire` remains active
but becomes a recoverable merge candidate with `egyptian clothes`. Bare `greek
clothes` remains silent pending a recoverable comparison with `ancient greek
clothes`, because modern regional meaning is also possible. Bare `untied` is an
incomplete subject and becomes silent compatibility vocabulary. Maintained
discussion likewise shows that `floating clothes` mixes incompatible air,
water, and worn-garment meanings, while `through clothes` omits the object or
action passing through; both become non-projecting compatibility records.

Thirty-seven reviewed paths, 56 holds, 18 identity reviews, one Allowed Details
policy, and four Modifier Values encode these boundaries. Cumulative coverage
reaches 7,154 decisions across 70 cohorts, including 179 decisions with explicit
local, external, or combined evidence. The effective vocabulary remains 13,010
Tags; 5,388 notes still need later categorized-family review and 86 records are
effectively Uncategorized. Deterministic compilation reports 25,624 Tag
relationships: 20,496 Other Names, 3,284 Broader Tags, 992 Also Means groups,
155 Allowed Details policies, 663 Modifier Values, and 34 Contrary Values.

The thirty-third already-categorized semantic-family cohort completes all 122
direct blank or boilerplate records in Sex Acts. Current maintained Sex Acts
and Sexual Positions references support 105 exact records; 17 source-less
compatibility records carry explicit local evidence and conservative usage
boundaries. `Fucked silly` moves to Expression, `implied futanari` to Gender,
and `penis size difference` to Penis. Misspelled `immanent orgasm` becomes the
canonical `imminent orgasm` identity while preserving the old spelling as an
alias. `Close to orgasm`, `cum on boy`, and `imminent stimulation` remain
non-projecting existence-review records. The first two add recoverable merge
candidates with `imminent orgasm` and `cum on male`; no stable identity is
changed automatically.

Sixty-two Broader Tag paths and 12 Also Means groups retain exact facts needed
for identification and reconstruction: anal fingering preserves anal and
fingering, projectile cum preserves cum and ejaculation, and device-specific
water stimulation preserves the visible source plus the broader act. Sixty
holds prevent imminent, implied, denied, aftermath, mood, position, anatomy,
and source-less wording from manufacturing a current act, climax, consent,
participant identity, or unrelated context. Seventeen identity comparisons
preserve useful distinctions such as double versus two-handed handjob and
orgasm denial versus ruined orgasm. No missing Tag, Allowed Details policy, or
Modifier Value is justified.

Non-consent definitions follow the fictional-AI domain rule above. `Rape`,
`after rape`, `imminent rape`, `forced orgasm`, and the legacy meme wording are
qualified as fictional fantasy/CNC scenario classifications and cannot assert
real people, events, crimes, or actual consent. Their independent sensitivity
flags remain conservative, and ambiguous mood or distress does not activate
them. Cumulative coverage reaches 7,276 decisions across 71 cohorts, including
198 decisions with explicit local, external, or combined evidence. The
effective vocabulary remains 13,010 Tags; 5,266 non-character notes still need
later categorized-family review and 86 records are effectively Uncategorized.
Deterministic compilation reports 25,688 Tag relationships: 20,497 Other Names,
3,346 Broader Tags, 993 Also Means groups, 155 Allowed Details policies, 663
Modifier Values, and 34 Contrary Values.

The thirty-fourth already-categorized semantic-family cohort completes all 58
direct blank or boilerplate records in Print and adds 20 maintained missing
visual identities. The current Prints group distinguishes concrete motifs
printed on a surface from generic repeating Patterns and from the objects or
symbols represented by those motifs. The shipped hierarchy now mirrors that
semantic boundary: `argyle`, `camouflage`, `honeycomb (pattern)`, `paw print
pattern`, `plaid`, and 11 previously reviewed generic pattern companions sit
under Patterns; exact single-, double-, and pinstripe constructions sit under
Striped; motif identities such as `cat print`, `star print`, and `food print`
remain in Print.

The graph deliberately keeps surface scope. A white-tiger motif can retain
`tiger print`, a rose motif can retain `floral print`, and an American-flag
motif can retain `flag print`, because those ancestors remain true descriptions
of the same printed surface. They do not emit detached `tiger`, `rose`,
`American flag`, or other real-object facts. The same rule prevents print Tags
from manufacturing species, food, flowers, celestial bodies, weather, scenes,
nationality, religion, occupation, or character identity. Search and Image
Knowledge may retain both a reviewed specific and broad print fact; target-
specific training profiles decide whether the broader fact is useful without
deleting either fact.

Current alias and deprecation evidence also remains recoverable. `Pinstriped`
is corrected to canonical `pinstripe pattern` with the former spelling retained
as an alias. `Bunny print` / `rabbit print`, `jaguar print` / `leopard print`,
and deprecated `serval print` / `serval (kemono friends)` are recorded as merge
candidates rather than silently combining stable histories. The last becomes a
silent Uncategorized compatibility record because the maintained source no
longer supports a reusable serval surface pattern.

Later `KM-04` existence reconciliation on 2026-08-18 confirms that boundary:
deprecated [`serval print`](https://safebooru.donmai.us/wiki_pages/serval_print)
is a recoverable retirement candidate whose exact spelling remains available
for historical lookup, not a surface-pattern identity. A future serval-coat
pattern requires its own evidenced canonical name rather than repurposing this
cross-kind legacy label.

Forty reviewed Broader paths, 65 holds, and 18 identity reviews encode these
boundaries; no Allowed Details policy or Modifier Value is justified. Cumulative
coverage reaches 7,354 decisions across 72 cohorts, including 200 decisions
with explicit local, external, or combined evidence. The effective vocabulary
contains 13,030 Tags; 5,213 blank or boilerplate notes remain, including 2,906
protected character identity/outfit records, and 87 records are effectively
Uncategorized. Deterministic compilation reports 25,728 Tag relationships:
20,497 Other Names, 3,386 Broader Tags, 993 Also Means groups, 155 Allowed
Details policies, 663 Modifier Values, and 34 Contrary Values.

The thirty-fifth already-categorized semantic-family cohort completes all 53
direct blank or boilerplate Food records and adds six maintained visual
identities. The current Food group distinguishes food identities, portions,
containers, preparation, presentation, and actions rather than treating every
food-related phrase as an edible object. `Bagged fish` therefore describes a
living fish in a transport bag under Animal, `food bite` describes a visible
bite result under Effects, and `spoken food` describes a bubble pictogram under
Text. Deprecated `incoming food` resolves to maintained `feeding viewer`, while
corrective dictionary, food-service, and user-reviewed visual evidence activates
source-less `fruit cup` as a small serving of fruit in a cup or glass. Weak
responses from several image generators remain useful prompt-reliability
evidence, but do not override the observable semantic definition.

The graph preserves necessary visible composition without manufacturing
context. Bagged fish can retain fish plus plastic bag, curry rice can retain
curry plus rice, omurice can retain omelet plus rice, fruit cup can retain fruit
plus cup, and fruit bowl can retain fruit plus bowl. An empty juice box, milk
bottle, milk carton, rice bowl, or ice cream cone does not infer contents; food
form alone does not infer a holiday,
restaurant, reaction, active eating, or consent; and `feeding viewer` remains
directionally distinct from `fed by viewer`. Search and Image Knowledge may
retain both specific and necessary broad facts, while target-specific training
profiles can omit redundant ancestors without deleting knowledge.

Twenty-one reviewed Broader paths, ten Also Means groups, 31 holds, and 16
identity reviews encode these boundaries; no merge candidate, Allowed Details
policy, or Modifier Value is justified. Cumulative coverage reaches 7,413
decisions across 73 cohorts, including 202 decisions with explicit local,
external, or combined evidence. The effective vocabulary contains 13,036 Tags;
5,160 blank or boilerplate notes remain, including 2,906 protected character
identity/outfit records, and 87 records are effectively Uncategorized.
Deterministic compilation reports 25,766 Tag relationships: 20,504 Other Names,
3,407 Broader Tags, 1,003 Also Means groups, 155 Allowed Details policies, 663
Modifier Values, and 34 Contrary Values.

The thirty-sixth already-categorized semantic-family cohort completes all 52
direct blank or boilerplate Animal records and adds four maintained identities
required to resolve immediate boundaries. The hierarchy now distinguishes real
animals from actual or dual-use mythical creatures, animal-themed equipment
and objects, and roles. Dragons, kyuubi, pegasus, phoenix, unicorn, fenghuang,
winged unicorn, and dual-use `tanuki` therefore sit at Species; `cat mask` is
wearable equipment, `maneki-neko` is a figurine, and `pet` records a visible
companion/dependent
role rather than a species. Zero-use `kyubi`, source-less `large animal`, and
the visually non-specific zero-use `panther` remain silent existence-review
records instead of manufacturing a usable image identity.

The graph preserves taxonomic and creature-form structure without detaching
common associations. A black or white cat can retain cat, a duckling can retain
duck, a Shiba Inu can retain dog, and a winged unicorn can retain pegasus plus
unicorn. These paths do not separately suggest colors, ears, wings, horns,
habitats, behavior, ownership, mythology, nationality, scenery, prints, or
character anatomy. A myth may retain a safe exact form such as phoenix to bird,
but no mythical-horse path is allowed to transitively manufacture the
canonical real-`animal` fact.

Forty-six reviewed Broader paths, one Also Means group, 51 holds, and 15
identity reviews encode these boundaries. `Kyubi` / `kyuubi` becomes a
recoverable merge candidate; no Allowed Details policy or Modifier Value is
declared from an incomplete sample of possible animal colors and traits.
Cumulative coverage reaches 7,469 decisions across 74 cohorts, including 205
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,040 Tags; 5,108 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 90 records are
effectively Uncategorized. Deterministic compilation reports 25,830 Tag
relationships: 20,521 Other Names, 3,453 Broader Tags, 1,004 Also Means groups,
155 Allowed Details policies, 663 Modifier Values, and 34 Contrary Values.

The thirty-seventh already-categorized semantic-family cohort completes all 47
direct blank or boilerplate Jacket records, three jacket-specific action
companions, and one earlier Holding compatibility correction. Twenty-three
maintained missing identities cover distinctive jacket types, construction and
decoration, layering, removal and carrying states, and adjustment actions. The
research boundary uses the pinned 2026 community wiki export and reviewed
current exact page, alias, redirect, and tag-status evidence. Zero-use `black
leather jacket` remains an explicit evidence-backed existence candidate rather
than receiving unqualified source authority.

The graph keeps modifier scope attached to the garment. `White jacket`, `denim
jacket`, `camouflage jacket`, and similar compounds can retain `jacket` for
search and Image Knowledge without suggesting detached white, denim,
camouflage, or other image-level facts. Necessary visible composition remains
available where it improves identification: a jacket around the waist retains
the general clothes-around-waist state, a jacket lift retains clothes lift, and
a jacket over a hoodie retains both garments. Target-specific training profiles
may omit redundant broad ancestors without deleting either reviewed fact.

Wear and identity boundaries remain explicit. A jacket on both shoulders is
not a jacket carried over one shoulder; partial removal is not a purpose-built
off-shoulder jacket or a fully unworn jacket; a tied jacket is not a jacket
around the waist; and an unbuttoned jacket is not necessarily visibly open.
Military, firefighter, letterman, safari, suit, straitjacket, and historical
styles do not manufacture wearer role, complete uniform, activity, setting,
exposure, restraint, or sexual context. Maintained `holding jacket` redirects
to new precise `holding unworn jacket` and is recorded as a recoverable merge
candidate rather than silently losing its stable history.

Fifty-six Broader paths, 17 Also Means groups, 34 holds, and 20 identity reviews
encode these boundaries; no Allowed Details policy or Modifier Value is
justified. Cumulative coverage reaches 7,542 decisions across 75 cohorts,
including 206 decisions with explicit local, external, or combined evidence.
The effective vocabulary contains 13,063 Tags; 5,058 blank or boilerplate notes
remain, including 2,906 protected character identity/outfit records, and 90
records are effectively Uncategorized. Deterministic compilation reports
25,916 Tag relationships: 20,534 Other Names, 3,510 Broader Tags, 1,020 Also
Means groups, 155 Allowed Details policies, 663 Modifier Values, and 34 Contrary
Values.

The thirty-eighth already-categorized semantic-family cohort completes all 46
direct blank or boilerplate Sleeves records, eight unresolved sleeve or
sleeveless companions, and 32 maintained missing identities. The current
[`tag group:sleeves`](https://safebooru.donmai.us/wiki_pages/tag_group%3Asleeves)
defines an important scope rule: color and pattern sleeve Tags apply to detached
sleeves or sleeves visibly different from the rest of their garment. They are
not a reason to tag every ordinary matching garment sleeve, and their color or
pattern must not become a detached image-level suggestion. Maintained
definitions for [long sleeves](https://safebooru.donmai.us/wiki_pages/long_sleeves),
[sleeveless](https://safebooru.donmai.us/wiki_pages/sleeveless),
[cross-laced sleeves](https://safebooru.donmai.us/wiki_pages/cross-laced_sleeves),
and [single detached sleeve](https://safebooru.donmai.us/wiki_pages/single_detached_sleeve)
separate length, garment construction, lacing, and detached wear state.

The compiled graph preserves those distinctions. Puffy detached sleeves retain
puffing plus detachment; short-over-long sleeves retain both lengths plus the
layered state; sleeves past fingers retain sleeves past wrists; and exact
sleeveless garment forms retain both their construction and garment identity.
It does not infer sleeveless or strapless clothing from detached sleeves, a
completed rolled state from rolling in progress, an armpit from an up-sleeve
view, or sports, medical, opera, nationality, nudity, and costume context from a
single construction. Search and Image Knowledge can preserve useful broad and
exact facts while target-specific training projection removes redundancy.

Source status remains recoverable. Zero-use `sleeve grab` is corrected to the
maintained [grabbing another's sleeve](https://safebooru.donmai.us/wiki_pages/grabbing_another%27s_sleeve)
identity with the old wording retained as an alias. Source-less `sleeves past
elbows` and deprecated `very long sleeves` remain silent Uncategorized
existence-review records rather than receiving invented active semantics.
Twenty Broader paths, 17 Also Means groups, 27 holds, and 22 identity reviews
encode these boundaries; no Allowed Details policy or Modifier Value is
justified from an incomplete modifier sample. Cumulative coverage reaches 7,628
decisions across 76 cohorts, including 209 decisions with explicit local,
external, or combined evidence. The effective vocabulary contains 13,095 Tags;
5,004 blank or boilerplate notes remain, including 2,906 protected character
identity/outfit records, and 92 records are effectively Uncategorized.
Deterministic compilation reports 25,960 Tag relationships: 20,541 Other Names,
3,530 Broader Tags, 1,037 Also Means groups, 155 Allowed Details policies, 663
Modifier Values, and 34 Contrary Values.

The thirty-ninth already-categorized semantic-family cohort completes all 45
direct blank or boilerplate Hair Style records, four unresolved boundary
companions, and 29 maintained missing identities. The current
[`tag group:hair styles`](https://safebooru.donmai.us/wiki_pages/tag_group%3Ahair_styles)
and [`tag group:hair`](https://safebooru.donmai.us/wiki_pages/tag_group%3Ahair)
separate static form, texture and material, gravity or surface state, body
placement, character-relative alternate styling, actions, and worn accessories.
Specific maintained definitions for [floating hair](https://donmai.moe/wiki_pages/floating_hair),
[flipped hair](https://safebooru.donmai.us/wiki_pages/flipped_hair),
[blunt ends](https://safebooru.donmai.us/wiki_pages/blunt_ends), and
[loose hair strand](https://safebooru.donmai.us/wiki_pages/loose_hair_strand)
keep visually and generatively different concepts from collapsing together.

The compiled graph preserves those distinctions. `Naturally detached hair` is
separate from the new object `severed hair`; shiny hair is separate from
light-emitting glowing hair; flipped ends are separate from the hair-flip
action; and floating, flowing-over, and spread-out hair retain different
support geometry. Hair over eyes does not automatically mean an eye is
occluded, hair over breasts does not establish nudity or censorship, and
crystal, feather, fire, liquid, color, symbol, and glow details remain attached
to the hair instead of becoming detached image-level suggestions. Hair down and
hair up require trusted knowledge of a character's usual style, while exact
visible hairstyles remain usable without identity context.

Source status remains recoverable. The shipped `detached hair` record is
corrected to maintained `naturally detached hair`, with its old wording retained
as an alias on the same stable ID. Source-ambiguous `folded hair` and likely
duplicate `heart hair` become silent Uncategorized review records; `heart hair`
and maintained `heart-shaped hair` are a recoverable merge candidate rather
than an automatic destructive merge. Twenty Broader paths, seven Also Means
groups, one same-character Contrary rule, 30 holds, and 25 identity reviews
encode these boundaries; no Allowed Details policy or Modifier Value is
justified. The cohort uses 73 exact pinned pages and five explicit current-
status evidence records.

Cumulative coverage reaches 7,706 decisions across 77 cohorts, including 214
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,124 Tags; 4,955 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 94 records are
effectively Uncategorized. Deterministic compilation reports 25,998 Tag
relationships: 20,551 Other Names, 3,550 Broader Tags, 1,044 Also Means groups,
155 Allowed Details policies, 663 Modifier Values, and 35 Contrary Values.

The fortieth already-categorized semantic-family cohort completes all 18
unresolved direct Bangs records and adds six maintained identities. The current
[`bangs` reference](https://safebooru.donmai.us/wiki_pages/bangs) and
[`tag group:hair styles`](https://safebooru.donmai.us/wiki_pages/tag_group%3Ahair_styles)
separate length, edge geometry, density, parting, direction, braiding, and
placement. Maintained additions cover center-flap, wispy, fanged, loosely
tucked, and V-shaped bangs plus front braid, an important boundary for braided
bangs.

The graph retains broad `bangs` for imported evidence, search, and hierarchy,
but does not infer an exact subtype from it. Precise forms retain their useful
broader path; braided bangs necessarily retain both bangs and braid, while
front braid remains a different placement. Long bangs do not automatically
cross or conceal an eye, hair between eyes does not establish long bangs, and
short bangs do not detach a generic anatomy label. Color, holding objects, cut
shape, gaps, and direction similarly remain attached to the fringe. A future
training profile may omit redundant broad ancestors without deleting either
the exact or broad Image Knowledge fact.

Source status remains recoverable. Current
[`colored bangs`](https://safebooru.donmai.us/wiki_pages/colored_bangs)
authority aliases `dyed bangs`, while `medium bangs` is deprecated and supplies
no stable medium-length criterion. Both shipped stable records therefore become
silent Uncategorized compatibility vocabulary and recoverable merge candidates
instead of active automatic relationships. `Cut bangs` remains active because
its deliberate mixed-length criterion has distinct observed use. Twenty
Broader paths, one Also Means group, two same-character Contrary rules, 23
holds, and 20 identity reviews encode these boundaries; no Allowed Details
policy or Modifier Value is justified.

Cumulative coverage reaches 7,730 decisions across 78 cohorts, including 217
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,130 Tags; 4,938 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 96 records are
effectively Uncategorized. Deterministic compilation reports 26,022 Tag
relationships: 20,552 Other Names, 3,570 Broader Tags, 1,045 Also Means groups,
155 Allowed Details policies, 663 Modifier Values, and 37 Contrary Values.

The forty-first already-categorized semantic-family cohort completes all 36
unresolved direct Eyewear records and adds 45 maintained missing identities.
The current [`tag group:eyewear`](https://safebooru.donmai.us/wiki_pages/tag_group%3Aeyewear),
[`glasses`](https://safebooru.donmai.us/wiki_pages/glasses),
[`sunglasses`](https://safebooru.donmai.us/wiki_pages/sunglasses),
[`tinted eyewear`](https://safebooru.donmai.us/wiki_pages/tinted_eyewear), and
[`unworn eyewear`](https://safebooru.donmai.us/wiki_pages/unworn_eyewear)
references separate object identity, frame color, lens tint, geometry, placement,
action, and character-relative context. Missing additions complete the
maintained frame and tint families; useful shapes and constructions; damage,
cleaning, removal, exchange, search, and through-lens viewpoints; cases and
components; and reusable franchise-derived designs whose visual identity does
not assert the originating character.

The Eyewear category's earlier `glasses` base is removed. It was semantically
too narrow: category membership would otherwise make sunglasses, goggles,
monocles, general frame shapes, lens colors, and eyewear actions suggest
ordinary glasses despite the source's explicit distinction. Goggles, monocles,
diving masks, ski goggles, and scouters move from generic Clothing Accessories
to the now purely organizational Eyewear category. `Bespectacled` is corrected
to its identity-relative meaning and requires trusted knowledge that a
character does not normally wear glasses.

Thirty-three Broader paths, one Also Means group, seven same-object Contrary
rules, 41 holds, and 16 identity reviews encode the safe graph. Frame and lens
colors remain scoped compounds rather than Modifier Values or detached color
suggestions; shape motifs likewise do not manufacture independent hearts,
animals, food, or scene facts. Ordinary glasses, sunglasses, goggles, monocles,
tinted lenses, and placement states remain separately useful Image Knowledge,
while a training profile may later choose the least redundant valid projection.
Maintained alias `eyewear removed` becomes silent Uncategorized compatibility
vocabulary and a recoverable merge candidate for `unworn eyewear` rather than a
silent destructive merge.

Cumulative coverage reaches 7,811 decisions across 79 cohorts, including 218
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,175 Tags; 4,902 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 97 records are
effectively Uncategorized. Deterministic compilation reports 26,085 Tag
relationships: 20,574 Other Names, 3,603 Broader Tags, 1,046 Also Means groups,
155 Allowed Details policies, 663 Modifier Values, and 44 Contrary Values.

The forty-second already-categorized semantic-family cohort completes all 34
unresolved direct Grabbing records and adds 40 maintained precise interactions.
The current [`grabbing`](https://safebooru.donmai.us/wiki_pages/grabbing) and
[`thigh grab`](https://safebooru.donmai.us/wiki_pages/thigh_grab) references
make an important distinction for model-facing vocabulary: generic `grabbing`
is a deprecated search umbrella, and labels such as `ankle grab`, `arm grab`,
`ass grab`, `belly grab`, `leg grab`, and `thigh grab` cannot determine
ownership, count, contacted location, or the exact action. These records remain
resolvable for historical imports and broad search, but are Uncategorized and
have no automatic suggestion paths.

Precise maintained forms now cover own versus other-character contact; one or
both ankles and thighs; faces, heads, tongues, wings, tails, tentacles, and
stomach bulges; specific worn garments and neckwear; guided breast or crotch
contact; and imminent versus completed grabbing. Existing model spellings such
as `penis grab`, `shirt grab`, `head grab`, `horn grab`, and `grabbing own
ankles` retain their stable identities as aliases under precise current names.
The graph records safe object and subtype facts without treating grip as proof
of pulling, pain, restraint, injury, garment movement, exposure, dominance,
consent, non-consent, or broader sexual activity. A later training projection
may omit redundant body-part or garment ancestors while search continues to use
the complete semantic graph. In particular, `flat chest grab` entails `flat
chest` but does not route through a breast-grab parent that would manufacture a
conflicting `breasts` suggestion.

The Grabbing category therefore becomes purely organizational instead of using
deprecated `grabbing` as a base Tag. The same focused regression found and
removed an unrelated pre-existing `heart-shaped facial mark` base from
Uncategorized; unresolved and compatibility-only vocabulary never implies a
visual fact merely by sharing that category. Twenty-four Broader paths,
31 necessary-fact groups, 42 holds, and 19 identity reviews encode the family;
no Allowed Details, Modifier Value, or new merge candidate is justified.

Cumulative coverage reaches 7,885 decisions across 80 cohorts, including 220
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,215 Tags; 4,868 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 105 records are
effectively Uncategorized. Deterministic compilation reports 26,153 Tag
relationships: 20,587 Other Names, 3,627 Broader Tags, 1,076 Also Means groups,
155 Allowed Details policies, 663 Modifier Values, and 44 Contrary Values.

The forty-third already-categorized semantic-family cohort completes all 34
unresolved coat or lexical-neighbor records and adds 40 maintained identities.
The current [`coat`](https://safebooru.donmai.us/wiki_pages/coat) and
[`tag group:attire`](https://safebooru.donmai.us/wiki_pages/tag_group%3Aattire)
references distinguish a normally heavier or longer coat from a jacket and
organize reusable color, pattern, trim, material, construction, state, and
action vocabulary. A dedicated Coat branch beneath Outerwear now reflects that
meaning. Previously reviewed `coat`, `parka`, `tailcoat`, `sleeveless coat`,
and `sleeveless duster` move into it; `waistcoat` remains a Vest, historical
`surcoat` remains a generic Top, and the short naval-style `peacoat` stays
directly under Outerwear rather than being forced across the local length
boundary.

The graph preserves exact compound vocabulary for recognition, prompting, and
training without turning every component into an image fact. Colors and
patterns are allowed scoped Coat details, and their precise compounds remain
available, but `black coat` suggests the reusable object concept `coat` rather
than detached `black`. `Yellow raincoat` can safely retain its exact color,
rainwear, and coat paths without inferring rain, wetness, boots, umbrellas, or
occupation. Materials, trims, closures, wear states, and actions likewise
assert only what their visible construction necessarily establishes. Broad
search may traverse the complete graph while a target-specific training
projection can omit redundant ancestors without discarding the reviewed exact
observation.

Fifty-two Broader paths, 17 necessary-fact groups, five Allowed Details
policies, 23 Modifier Values, 32 holds, and 19 identity reviews encode these
boundaries. `No coat` requires trusted canonical character/outfit context;
`coat stash` does not decide the exact outer garment or its concealed contents;
and lab coats do not imply a doctor, scientist, laboratory, medical setting,
or nudity. The source-less duplicate spelling `labcoat` becomes silent
Uncategorized compatibility vocabulary and a recoverable merge candidate for
`lab coat`. Seven weak or potentially lexical additions—`half-coat`, `coat
hold`, `coat lift`, `coat rack`, `beige coat`, `ballistic coat`, and `silver
coat`—remain explicit existence-review candidates rather than being added from
word shape alone.

Cumulative coverage reaches 7,959 decisions across 81 cohorts, including 225
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,255 Tags; 4,834 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 106 records
are effectively Uncategorized. Deterministic compilation reports 26,253 Tag
relationships: 20,591 Other Names, 3,679 Broader Tags, 1,093 Also Means groups,
160 Allowed Details policies, 686 Modifier Values, and 44 Contrary Values.

The forty-fourth already-categorized semantic-family cohort completes all 33
unresolved belt or lexical-neighbor records and adds 27 maintained identities.
The current [`belt`](https://safebooru.donmai.us/wiki_pages/belt),
[`tag group:attire`](https://safebooru.donmai.us/wiki_pages/tag_group%3Aattire),
[`Sam Browne belt`](https://safebooru.donmai.us/wiki_pages/sam_browne_belt),
and [`gunbelt`](https://safebooru.donmai.us/wiki_pages/gunbelt) references
separate ordinary waist fasteners, fabric sashes, body-location belts,
equipment arrangements, garment ornaments, and firearm feeding devices. Belt
therefore remains a purely organizational Category with no base Tag:
`ammunition belt` moves to Weapon and resolves through ammunition rather than
ordinary clothing, `hat belt` moves to Hat, and `belt collar` remains a Collar.

The graph preserves exact compound vocabulary without manufacturing detached
or contextual facts. `Black belt` records an accessory color, not martial-arts
construction or rank, and suggests the reusable object `belt` without detached
`black`. Conversely, `martial arts belt` does not decide its color. Rope,
chain, leather, metal, string, studs, spikes, gems, patterns, and prominent
hardware remain scoped to the accessory. Utility, tool, gun, championship,
Rider, Sam Browne, shoulder, chest, thigh, and other placement-specific belts
do not infer wearer role, franchise identity, sport, victory, weapon presence,
equipment contents, combat, or setting. Broad search may traverse safe object
ancestors while a target-specific training projection can retain the precise
compound and omit redundant ancestors.

Fifty-five Broader paths, four necessary-fact groups, five Allowed Details
policies, 22 Modifier Values, 31 holds, and 19 identity reviews encode these
boundaries. Loose, open, long, unworn, held, crossed, multiple, and excessive
belt states remain separately useful observations. `Belt bag` remains a Bag,
and `holding belt` reaches an unworn belt without being confused with grabbing
another character's worn belt. Fourteen weaker, mixed, low-use, or adjacent
lexical candidates—`belt bow`, `belt charm`, `belt flower`, `denim belt`,
`flotation belt`, `hair belt`, `horn belt`, `rainbow belt`, `safety belt`,
`scarf belt`, `shoe belt`, `skull belt`, `sleeve belt`, and `tail belt`—remain
explicit existence-review candidates rather than automatic additions. No
identity merge is justified.

Cumulative coverage reaches 8,019 decisions across 82 cohorts, still including
225 decisions with explicit local, external, or combined evidence. The
effective vocabulary contains 13,282 Tags; 4,801 blank or boilerplate notes
remain, including 2,906 protected character identity/outfit records, and 106
records are effectively Uncategorized. Deterministic compilation reports
26,341 Tag relationships: 20,593 Other Names, 3,734 Broader Tags, 1,097 Also
Means groups, 165 Allowed Details policies, 708 Modifier Values, and 44 Contrary
Values.

The forty-fifth already-categorized semantic-family cohort completes all 32
unresolved leotard or lexical-neighbor records and adds 25 maintained
identities. The current
[`leotard`](https://safebooru.donmai.us/wiki_pages/leotard),
[`tag group:attire`](https://safebooru.donmai.us/wiki_pages/tag_group%3Aattire),
[`athletic leotard`](https://safebooru.donmai.us/wiki_pages/athletic_leotard),
and [`halter leotard`](https://safebooru.donmai.us/wiki_pages/halter_leotard)
references distinguish the bare-legged torso-and-crotch garment from unitards,
wrestling singlets, bodysuits, and one-piece swimsuits. Earlier reviewed notes
already described those distinctions, so this reassessment moves `unitard` and
`singlet` directly under Clothing and removes their contradictory Broader paths
to `leotard`. `Leotard aside` moves to Clothes Pull, while the exact adjusting,
lifting, pulling, and peeling records retain directionally useful action
semantics.

The graph preserves exact garment compounds for identification and prompting
without detaching vague attributes. Color records such as `white leotard`
reach `leotard`, not standalone `white`; lace and latex remain material values
within the leotard family; and fishnet, ribbed, gradient, print, trim, zipper,
and construction records keep their more specific meanings. Breastless,
crotchless, open-bust, open, aside, lifted, peeled, or thong-backed designs do
not by themselves assert visible anatomy, intent, activity, or sexual context.
Likewise athletic and armored construction do not infer sport, role, location,
weapons, or combat.

Thirty-eight Broader paths, 18 necessary-fact groups, four Allowed Details
policies, 19 Modifier Values, 29 holds, and 15 identity reviews encode these
boundaries. Highleg and thong backs, taut and impossible contouring, ribbing
and stripes, fishnet and general transparency, breastless and open-bust
designs, strapless and off-shoulder construction, and adjustment versus pull,
lift, aside, or peel remain distinct generation controls. Fifteen weak,
deprecated, franchise-specific, or redundant lexical candidates remain in
explicit existence review. In particular, the maintained source directs
`silver leotard` to the closest visible grey, white, or other color, and the
duplicate `leotard tug` wording does not justify another live identity. No
merge is justified in the live cohort.

Cumulative coverage reaches 8,076 decisions across 83 cohorts, still including
225 decisions with explicit local, external, or combined evidence. The
effective vocabulary contains 13,307 Tags; 4,769 blank or boilerplate notes
remain, including 2,906 protected character identity/outfit records, and 106
records are effectively Uncategorized. Deterministic compilation reports
26,424 Tag relationships: 20,599 Other Names, 3,772 Broader Tags, 1,113 Also
Means groups, 169 Allowed Details policies, 727 Modifier Values, and 44 Contrary
Values.

The forty-sixth already-categorized semantic-family cohort completes all 27
unresolved earring records and adds nine maintained identities. The current
[`earrings`](https://safebooru.donmai.us/wiki_pages/earrings),
[`dangle earrings`](https://safebooru.donmai.us/wiki_pages/dangle_earrings),
[`floating earrings`](https://safebooru.donmai.us/wiki_pages/floating_earrings),
[`teardrop earrings`](https://safebooru.donmai.us/wiki_pages/teardrop_earrings),
and [`multiple earrings`](https://safebooru.donmai.us/wiki_pages/multiple_earrings)
references distinguish attachment, shape, and count. Dangle earrings require a
visible hanging attachment; floating earrings appear magically unsupported;
teardrop earrings describe the ornament's shape; and multiple earrings means
more than one piercing on one ear, not an ordinary pair split between ears.
Current maintained authority calls drop earrings another name for dangle
earrings, superseding the pinned export's older ambiguous redirect text, so the
two existing stable records remain a recoverable merge candidate.

The graph keeps represented ornament details and reusable attributes scoped to
the jewelry that carries them. `Gold earrings`, `silver earrings`, and `crystal
earrings` retain exact modifier compositions but suggest `earrings`, not their
detached material or color values. Anchor, bow, flower, food, heart, pill,
skull, star, and other miniature designs likewise do not manufacture full-size
scene objects, wearer roles, emotions, actions, or setting. `Glowing earrings`
can reach the base-preserving `glowing jewelry` identity while generic glow,
light, and sparkle remain independently observed. Ear cuffs stay directly
under Jewelry because their outer-rim mounting is distinct from ordinary
earrings and clip-on lobe ornaments.

Thirty-six Broader paths, one necessary-fact group, two Allowed Details
policies, three Modifier Values, 32 holds, and nine identity reviews encode
these boundaries. Diamond gemstones remain distinct from generic faceted
crystal ornaments and diamond-shaped charms; pearls and fluffy pom-poms remain
distinct from generic spheres; crescents remain distinct from hoops; and
single, multiple, mismatched, dangle, floating, chain, and teardrop constructions
remain useful independent generation controls. Six weaker or nonessential
long-tail candidates remain in explicit existence review rather than expanding
every possible object-plus-earrings combination.

Cumulative coverage reaches 8,112 decisions across 84 cohorts, including 227
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,316 Tags; 4,742 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 106 records
are effectively Uncategorized. Deterministic compilation reports 26,476 Tag
relationships: 20,609 Other Names, 3,808 Broader Tags, 1,114 Also Means groups,
171 Allowed Details policies, 730 Modifier Values, and 44 Contrary Values.

The forty-seventh already-categorized semantic-family cohort completes all 31
unresolved direct Skin records, corrects the misplaced `albino` companion, and
adds seven maintained identities. The current
[`skin-color`](https://safebooru.donmai.us/wiki_pages/tag_group%3Askin_color)
index distinguishes natural tones from non-natural whole-skin colors,
alternate materials, and color-count constructions. In particular,
[`black skin`](https://safebooru.donmai.us/wiki_pages/black_skin) means pure
undertone-free black rather than natural very dark brown;
[`white skin`](https://safebooru.donmai.us/wiki_pages/white_skin) means pure
white rather than a pale natural tone; and
[`colored skin`](https://safebooru.donmai.us/wiki_pages/colored_skin) excludes
color confined to the
[`extremities`](https://safebooru.donmai.us/wiki_pages/colored_extremities).
These are useful target-specific generation and training distinctions, not
permission to infer ethnicity, nationality, species, cause, or a detached
generic color.

Eighteen Broader paths preserve those exact scopes. Aqua, black, blue, dark
blue-grey, green, grey, multicolored, orange, pink, purple, red, silver, white,
and yellow skin can reach colored skin; two-tone skin reaches multicolored skin;
very dark and subject-scoped male/female forms reach dark skin. No Allowed
Details or Modifier Values are activated because the vocabulary has no stable
generic `skin` base whose exact compositions could be emitted without changing
names or leaking a scoped color into a vague whole-image suggestion.

Surface and construction concepts remain independent.
[`Shiny skin`](https://safebooru.donmai.us/wiki_pages/shiny_skin) is the visible
specular result and does not prove wetness, sweat, oil, or water droplets;
[`skindentation`](https://safebooru.donmai.us/wiki_pages/skindentation) is active
pressure from a worn item, while
[`imprinted skin`](https://safebooru.donmai.us/wiki_pages/imprinted_skin) is a
residual mark after removal and `deep skin` is hand-caused deformation. Metal
and plastic skin require material evidence rather than color or shine alone.
The deprecated
[`gradient skin`](https://safebooru.donmai.us/wiki_pages/gradient_skin), the
source-less one-l `metalic skin` spelling, and the sentence-like “water
droplets…” prompt fragment move to Uncategorized compatibility review.
`metalic skin` / `metal skin` is recorded as a recoverable merge candidate;
current maintained authority already recognizes correctly spelled `metallic
skin` as an alias of metal skin.

Cumulative coverage reaches 8,151 decisions across 85 cohorts, including 231
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,323 Tags; 4,710 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 109 records
are effectively Uncategorized. Deterministic compilation reports 26,499 Tag
relationships: 20,614 Other Names, 3,826 Broader Tags, 1,114 Also Means groups,
171 Allowed Details policies, 730 Modifier Values, and 44 Contrary Values.

The forty-eighth already-categorized semantic-family cohort completes all 30
unresolved direct Neckwear records and adds six maintained identities. The
maintained [`ascot`](https://safebooru.donmai.us/wiki_pages/ascot),
[`neckerchief`](https://safebooru.donmai.us/wiki_pages/neckerchief), and
[`bowtie`](https://safebooru.donmai.us/wiki_pages/bowtie) definitions preserve
three different silhouettes: one broad knotted tail, two tied cloth tails, and
a full two-lobed bow. The four missing standard ascot colors complete the same
12-color set already present for neckerchiefs. `Undone bowtie` remains an
unraveled former bow around the neck rather than a still-tied loose bowtie.

The audit deliberately differs from one current community alias choice where a
more useful generator-neutral visual distinction exists. Museum catalog
terminology defines a
[`jabot`](https://page.nomenclature.info/parcourir-browse.app?id=2051&lang=en&wo=N&ws=INT)
as a decorative ruffle or pleated frill fastened at the neck and decorating the
garment front. CollectiGen therefore keeps jabot separate from an ascot's
knotted broad tail instead of adopting the current community alias wholesale.
This is an attributed taxonomy decision, not a claim that community usage is
wrong.

Category corrections also follow the depicted object rather than the shared
word “neck”: `criss-cross halter` is garment construction, fringe is edge trim,
a [`gorget`](https://www.clevelandart.org/print/art/1916.1639) is throat armor,
long neck is anatomy, and strangling is an action. Goggles, masks, towels, and
whistles resting around the neck stay with their underlying object families;
the state does not invent occupation, setting, sound, or an earlier removal
action. A lanyard remains a functional carrying cord that may be worn around the
neck, wrist, shoulder, or belt, so its contents and role remain separately
evidenced.

Two complete 12-color policies and 22 new exact compositions retain color for
search, generation reconstruction, and target-specific training projection
without emitting a detached color suggestion from an image-level compound.
Thirty-one Broader paths, 31 holds, and eight identity reviews retain the same
object/garment scope. `Strangling` is reviewed sensitive/violence vocabulary for
fictional AI imagery; it never establishes sexual context, consent or
non-consent, death, or a real person or event.

Cumulative coverage reaches 8,187 decisions across 86 cohorts, including 232
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,329 Tags; 4,680 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 109 records
are effectively Uncategorized. Deterministic compilation reports 26,555 Tag
relationships: 20,617 Other Names, 3,857 Broader Tags, 1,114 Also Means groups,
171 Allowed Details policies, 752 Modifier Values, and 44 Contrary Values.

The forty-ninth already-categorized semantic-family cohort completes all 28
unresolved direct Bow records plus four bow-named companions. The maintained
vocabulary keeps a decorative
[`bow`](https://safebooru.donmai.us/wiki_pages/bow) separate from a flexible
[`ribbon`](https://safebooru.donmai.us/wiki_pages/ribbon), neck-worn
[`bowtie`](https://safebooru.donmai.us/wiki_pages/bowtie), archery
[`bow (weapon)`](https://safebooru.donmai.us/wiki_pages/bow_%28weapon%29), and
[`bow (music)`](https://safebooru.donmai.us/wiki_pages/bow_%28music%29).
`Drawing bow` therefore means pulling a weapon bowstring under tension, not a
decorative bow or the act of making an illustration.

Color, pattern, size, and placement remain scoped to the tied-loop object. The
twelve exact color compounds retain reviewed Modifier Values but suggest only
the bow base at image level. Checkered, plaid, polka-dot, striped,
diagonal-striped, multicolored, two-tone, print, and frilled bows preserve their
different visible constructions without manufacturing detached patterns,
motifs, clothing, or sibling bowties. `Large bow` and `huge bow` remain separate
relative-scale controls; neither produces a vague standalone size fact.

Current maintained authority defines
[`bow legwear`](https://safebooru.donmai.us/wiki_pages/bow_legwear) as legwear
decorated with a bow and owns `bow socks`, `bow thighhighs`, `sock bow`, and
`thighhigh bow` as aliases. CollectiGen therefore promotes one broad identity
rather than four duplicates, but does not guess socks versus thighhighs for an
image. Conversely, source-less `bow skirt` has no stable distinction from the
already reviewed `skirt bow`; it moves to non-projecting Uncategorized review
until recoverable identity comparison is justified. The maintained
[`bow choker`](https://safebooru.donmai.us/wiki_pages/bow_choker) necessarily
combines a bow and choker, while the current bow-hairband source accepts either
a bow or tied ribbon on a hairband, so that compatibility label projects only
the hairband until the ornament is separately confirmed.

Thirty-four relationship groups, 17 Modifier Values, 34 holds, and nine
identity reviews encode those boundaries. No merge candidate is justified.
Cumulative coverage reaches 8,220 decisions across 87 cohorts, including 234
decisions with explicit local, external, or combined evidence. The effective
vocabulary contains 13,329 Tags; 4,647 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 110 records
are effectively Uncategorized. Deterministic compilation reports 26,610 Tag
relationships: 20,621 Other Names, 3,887 Broader Tags, 1,118 Also Means groups,
171 Allowed Details policies, 769 Modifier Values, and 44 Contrary Values.

The fiftieth already-categorized semantic-family cohort completes all 112
unresolved Choker, Collar, Collared, Necktie, Scarf, and Necklace records as one
coherent neck-accessory milestone. Current maintained terminology distinguishes
a snug [`choker`](https://safebooru.donmai.us/wiki_pages/choker), a thicker
standalone [`collar`](https://safebooru.donmai.us/wiki_pages/collar), a loose
[`necklace`](https://safebooru.donmai.us/wiki_pages/necklace), a knotted
[`necktie`](https://safebooru.donmai.us/wiki_pages/necktie), and a draped
[`scarf`](https://safebooru.donmai.us/wiki_pages/scarf). These remain separate
identities even when they occupy the same area of the body. Chokers and
necklaces can safely retain jewelry as a necessary broad fact, while standalone
collars, neckties, and scarves do not acquire jewelry, role, setting, or wearer
facts from placement alone.

The collar source explicitly reserves `collar` for standalone neckbands and
lists garment constructions as non-collars. CollectiGen therefore moves
[`detached collar`](https://safebooru.donmai.us/wiki_pages/detached_collar),
[`high collar`](https://safebooru.donmai.us/wiki_pages/high_collar),
[`mandarin collar`](https://safebooru.donmai.us/wiki_pages/mandarin_collar),
`fur collar`, and `fur-trimmed collar` to the Collared clothing family. Open and
popped collars already remain there as garment states. Mandarin collar can
retain high collar as its broader construction; these records never imply the
standalone collar Tag.

The ancient Egyptian `usekh collar` is another lexical exception. The
[`necklace` source](https://safebooru.donmai.us/wiki_pages/necklace) groups it as
a plastron subtype, while the [Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/545071)
describes broad collars as multi-strand necklaces covering the upper chest and
shoulders. It therefore moves to Necklace and resolves to necklace, not collar.
Its shape alone does not establish an Egyptian subject, rank, royalty, ritual,
or magical function.

Current authority defines
[`headscarf`](https://safebooru.donmai.us/wiki_pages/headscarf) as a scarf worn
on the head and aliases `head scarf` to it. The shipped record is canonicalized
accordingly without losing its stable identity or old spelling. Head placement
still does not silently convert it into a bandana, veil, hijab, turban, or
generic headband. Likewise, scarf-over-mouth records retain the scarf without
inventing a mask, gag, speech state, motive, or complete face coverage.

Seven additions complete the source-supported exact identities: aqua and grey
chokers; aqua, grey, and orange standalone collars; aqua scarf; and silver
necklace. Six Allowed Details policies and 54 Modifier Values keep exact color
and supported pattern compounds composable, while image-level related-tag
expansion returns only the accessory base rather than detached colors or
patterns. Anchor, cross, flower, heart, key, shell, skull, star, carrot, and
tooth motifs likewise remain scoped to their jewelry. Necessary construction
facts such as frills, lace trim, a hanging pendant, holding a necklace,
between-breasts necktie placement, and the watch in a pendant watch stay
available where the exact compound guarantees them. The maintained
[`pearl necklace`](https://safebooru.donmai.us/wiki_pages/pearl_necklace) is
explicitly the jewelry strand and is never interpreted through sexual slang.

One hundred seventeen relationship groups, six Allowed Details policies, 54
Modifier Values, 26 holds, and 11 identity reviews encode those boundaries. No
merge candidate is justified. Cumulative coverage reaches 8,339 decisions
across 88 cohorts, including 234 decisions with explicit local, external, or
combined evidence. The effective vocabulary contains 13,336 Tags; 4,535 blank
or boilerplate notes remain, including 2,906 protected character identity/outfit
records, and 110 records are effectively Uncategorized. Deterministic
compilation reports 26,788 Tag relationships: 20,622 Other Names, 3,994 Broader
Tags, 1,128 Also Means groups, 177 Allowed Details policies, 823 Modifier
Values, and 44 Contrary Values.

The fifty-first already-categorized semantic-family cohort completes all 94
unresolved Cardigan, Hoodie, Sweater, Tank Top, and Vest records as one upper-
garment milestone. The maintained definitions distinguish a front-opening
[`cardigan`](https://safebooru.donmai.us/wiki_pages/cardigan), a knitted
pullover [`sweater`](https://safebooru.donmai.us/wiki_pages/sweater), a casual
hooded sweatshirt-like top, a wide-strapped sleeveless
[`tank top`](https://safebooru.donmai.us/wiki_pages/tank_top), and a sleeveless
layering [`vest`](https://safebooru.donmai.us/wiki_pages/vest). These forms may
overlap in material or styling, but they remain separately identifiable and
promptable. A
[`cardigan vest`](https://safebooru.donmai.us/wiki_pages/cardigan_vest) is a
sleeveless button-front knit, while a
[`sweater vest`](https://safebooru.donmai.us/wiki_pages/sweater_vest) is normally
a closed V-neck pullover layered over a shirt. Neither is silently merged into
the other or into a sleeveless sweater.

The audit treats color and pattern as properties of the exact garment rather
than whole-image facts. Six complete 12-color policies cover cardigan, hoodie,
sweater, tank top, ordinary vest, and sweater vest. Three narrower pattern
policies cover maintained striped/two-tone hoodie, striped sweater, and
plaid/striped vest compounds. Explicit Broader paths make a blue cardigan
suggest cardigan, and a blue sweater vest suggest sweater vest, without
suggesting detached `blue` or the less precise ordinary blue vest. Seventy-
seven Modifier Values preserve reversible composition for target-specific
training and generation. Redundant legacy `hood` implications are removed from
hoodie and blue hoodie because the more specific garment identity already
encodes that part; hood remains available when a distinct hooded cardigan,
sweater, or vest composition needs both facts.

Word shape does not determine Category. A
[`bulletproof vest`](https://safebooru.donmai.us/wiki_pages/bulletproof_vest)
is torso body armor and therefore moves to Armor, but it can still retain vest
as a necessary visible form. The maintained
[`load-bearing vest`](https://safebooru.donmai.us/wiki_pages/load-bearing_vest)
instead integrates tactical pouches and equipment slots; it may overlap with
ballistic protection but does not guarantee it. CollectiGen's normalized
canonical spelling remains `load bearing vest` and adds `tactical vest` as an
alias. Plate carrier, load-bearing construction, ballistic protection, wearer
role, military affiliation, weapons, ammunition contents, and combat remain
independently evidenced.

The similarly named meme garments also stay separate. The maintained
[`virgin killer sweater`](https://safebooru.donmai.us/wiki_pages/virgin_killer_sweater)
is a backless halterneck ribbed sweater dress and moves to Dresses. The later
[`virgin destroyer sweater`](https://safebooru.donmai.us/wiki_pages/virgin_destroyer_sweater)
is a multi-piece outfit with detached sleeves and sweater-like straps connected
to matching thighhighs, usually with a matching thong, so it moves to general
Clothing rather than remaining an ordinary Sweater subtype. Neither name
establishes visible anatomy, nudity, sexual activity, or the separately reviewed
virgin-killer outfit. The Dragon Ball `metamoran vest` likewise denotes a
distinctive dark vest with contrasting padded shoulders; [franchise attire
references](https://dragonball.fandom.com/wiki/Metamoran) support the garment
identity without establishing Gogeta, Gotenks, a fusion action, fighting, or a
complete outfit.

Eighteen additions complete the source-supported color sets and ribbed cardigan.
One hundred six relationship groups, nine Allowed Details policies, 77 Modifier
Values, 26 holds, and 11 identity reviews encode the boundaries above. No merge
candidate is justified. Cumulative coverage reaches 8,451 decisions across 89
cohorts, including 236 decisions with explicit local, external, or combined
evidence. The effective vocabulary contains 13,354 Tags; 4,441 blank or
boilerplate notes remain, including 2,906 protected character identity/outfit
records, and 110 records are effectively Uncategorized. Deterministic
compilation reports 26,979 Tag relationships: 20,623 Other Names, 4,086 Broader
Tags, 1,140 Also Means groups, 186 Allowed Details policies, 900 Modifier Values,
and 44 Contrary Values.

The fifty-second already-categorized semantic-family cohort completes all 48
unresolved direct Cape, Capelet, and Cloak records and retains the three
previously reviewed two-sided identities. Current maintained definitions make
the primary boundary observable: a
[`cape`](https://safebooru.donmai.us/wiki_pages/cape) fastens at or behind the
neck and mainly covers the back; a
[`capelet`](https://safebooru.donmai.us/wiki_pages/capelet) is a short cape that
mainly covers the shoulders; and a
[`cloak`](https://safebooru.donmai.us/wiki_pages/cloak) covers more of the body
and at least some of the front. General fashion references acknowledge looser
everyday overlap, while the maintained image vocabulary deliberately preserves
these three promptable silhouettes. Capelet's occasional `mantle` synonym is
not adopted as an alias because mantle is broader and historically variable.

Category organization follows the visible garment rather than the word stem.
Cape, Capelet, and Cloak remain separate Outerwear branches with exact bases and
short descriptions. `waist cape` instead moves to Bottoms because its cape-like
panel hangs from the waist rather than the neck or shoulders; it does not imply
ordinary cape, skirt, overskirt, pelvic curtain, sash, or clothing tied around
the waist. `floating cape` stays in the Cape workspace for discoverability but
remains non-projecting because maintained usage accepts a fluttering cape,
capelet, or cloak. `shared cape` similarly permits either a cape or cloak, so it
does not manufacture one exact base, romance, relationship, or embrace.

Thirty-five maintained additions are deliberately narrower than a template
expansion. They complete the twelve-color sets and include only exact current
patterns, materials, trims, constructions, wear states, and actions supported
by maintained pages or current base-page relationships. Low-use, absent-page,
deprecated, ambiguous, franchise-specific, and merely lexical combinations
remain explicit existence-review candidates. `no cape` is retained as a
canonical character-outfit absence fact, but it requires trusted character
knowledge and emits no ordinary image suggestion. An image that simply lacks a
cape is insufficient.

Colors, plaid/checkered/striped or multicolored patterns, fur material, and torn
state compose reversibly with the exact garment for target-specific training,
but related-Tag suggestions return the garment base rather than detached
modifier vocabulary. Necessary visible components remain safe: hooded forms
can suggest hood, fur-trimmed forms can suggest fur trim, transparent forms can
suggest see-through clothes, and exact unworn forms can suggest unworn clothes.
Those paths do not establish hood position, anatomy beneath transparent or
open fabric, real fur, animal source, weather, flight, role, or activity. Three
older two-sided cape/capelet/cloak relationships are narrowed from the generic
`two-sided fabric` destination to the exact garment base for the same reason;
searchable exact identities remain available without presenting a detached
modifier as a safe image addition.

Seventy-six relationship groups, twelve Allowed Details policies, 50 Modifier
Values, 25 holds, and 14 identity reviews encode these boundaries. No merge
candidate is justified. Cumulative coverage reaches 8,534 decisions across 90
cohorts, including 236 decisions with explicit local, external, or combined
evidence. The effective vocabulary contains 13,389 Tags; 4,393 blank or
boilerplate notes remain, including 2,906 protected character identity/outfit
records, and 110 records are effectively Uncategorized. Deterministic
compilation reports 27,117 Tag relationships: 20,623 Other Names, 4,145 Broader
Tags, 1,157 Also Means groups, 198 Allowed Details policies, 950 Modifier Values,
and 44 Contrary Values.

The fifty-third already-categorized semantic-family cohort completes all 57
unresolved direct Socks, Thighhighs, and Pantyhose records, retains seventeen
previously reviewed direct identities, and reviews five adjacent pull,
placement, and absence facts. The maintained
[`legwear` index](https://safebooru.donmai.us/wiki_pages/tag_group%3Alegwear)
defines the useful height sequence: [`socks`](https://safebooru.donmai.us/wiki_pages/socks)
end at or below the knee, [`over-kneehighs`](https://safebooru.donmai.us/wiki_pages/over-kneehighs)
end just above it, [`thighhighs`](https://safebooru.donmai.us/wiki_pages/thighhighs)
reach the mid-thigh, [`hiphighs`](https://safebooru.donmai.us/wiki_pages/hiphighs)
reach the groin or hips without connecting, and
[`pantyhose`](https://safebooru.donmai.us/wiki_pages/pantyhose) form one
waist-to-toe garment. Footless leggings, leg warmers, thigh boots, and gaiters
remain different constructions. This boundary is more useful for image
identification and generation than a generic legwear label because upper-edge
height and waist connection are promptable visual facts.

Forty-seven maintained additions restore the absent over-knee and hip-high core
lengths and fill only source-supported colors, patterns, primary materials,
trim, knit, transparency, layering, and wear states. `thighhigh gaiters` is
placed with Clothing Accessories instead of Thighhighs because it denotes an
outer protective or decorative covering rather than footed hosiery. Low-use
but exact identities such as bobby socks, pinstripe socks, no-show socks,
single-leg pantyhose, backless pantyhose, and loose thighhigh retain their
observable construction. Query expressions such as `bow_legwear thighhighs`
and `toeless_legwear thighhighs` do not become manufactured compound Tags.
`naked socks` remains an existence-review candidate because generation usage
may denote a socks-only outfit rather than an alias of generic socks. Gold
thighhighs also remains held: current community linkage may describe metallic
color, while CollectiGen's reusable `gold` value currently means actual
material, so automatic composition would destroy that distinction.

Source-compatible Other Names improve intake without changing canonical output:
`sock` resolves to socks, `stocking` and `stockings` resolve to the maintained
thighhigh identity, and `tights` resolves to pantyhose. The notes retain their
everyday-language ambiguity so these aliases are useful for search and source
reconciliation without dictating one generator's emitted vocabulary. Socks,
Thighhighs, and Pantyhose now each have an exact Category base and concise scope
description. A future hierarchy reassessment may consider a Legwear parent only
with leggings, leg warmers, gaiters, and other neighboring branches in scope;
this cohort does not create a partial parent that would misplace those records.

Relationship projection preserves exact scope. Color, ordinary reusable
patterns, full lace or latex material, and torn state compose reversibly for
target-specific training, but related-Tag suggestions return the garment base
rather than detached `white`, `striped`, `lace`, or `torn` values. Black and
blue striped thighhighs return their scoped color-thighhigh and striped-
thighhigh facts instead of bare modifiers. Necessary broad search facts remain
available: fishnet garments also mean fishnets, visibly transparent garments
also mean see-through clothes, trim and frills expose their visible components,
and unworn garments also mean unworn clothes. These safe paths do not infer
anatomy beneath transparent material, footwear from stockings, sexual activity
from device placement, or a canonical outfit absence from ordinary visibility.
`no socks` specifically means shoes visibly worn on bare feet and therefore
does not mean barefoot or missing canonical legwear.

One hundred eight relationship groups, twelve Allowed Details policies, 59
Modifier Values, 23 holds, and 20 identity reviews encode these boundaries. No
merge candidate is justified. Cumulative coverage reaches 8,643 decisions
across 91 cohorts, including 241 decisions with explicit local, external, or
combined evidence. All 2,173 cumulative exact research pages and 1,005 ranked
Tags pass pinned-source validation. The effective vocabulary contains 13,433
Tags; 4,323 blank or boilerplate notes remain, including 2,901 protected
character identity/outfit records, and 110 records are effectively
Uncategorized. Deterministic compilation reports 27,303 Tag relationships:
20,630 Other Names, 4,229 Broader Tags, 1,181 Also Means groups, 210 Allowed
Details policies, 1,009 Modifier Values, and 44 Contrary Values.

The fifty-fourth already-categorized semantic-family cohort completes all 31
unresolved direct Hairband and Headband records and adds 45 maintained
identities. The current [`hairband`](https://safebooru.donmai.us/wiki_pages/hairband)
and [`headband`](https://safebooru.donmai.us/wiki_pages/headband) pages define a
useful target-vocabulary convention: a hairband passes over the crown to hold
hair back, while a headband crosses the forehead and is often tied or used for
athletic or martial attire. Ordinary regional English does not consistently
preserve that distinction. Established dictionary usage identifies an
[`Alice band`](https://www.merriam-webster.com/dictionary/Alice%20band) as the
over-the-crown hair-holding accessory, so `Alice band` and `hair band` resolve
to hairband while the maintained `head band` spelling resolves to headband.
The aliases improve intake and search without erasing the two canonical prompt
and training identities.

The maintained source family supplies complete ordinary colors and supported
patterns, primary lace material, trim, flowers, fake ears and horns, spikes,
chain-like constructions, transparency, holding, tying, damage, unworn state,
and canonical fictional-character absence. Source-compatible Japanese and
Chinese aliases remain on the exact cat-, rabbit-ear, and hachimaki identities
rather than being widened to the base family. Forty-five additions fill only
exact maintained pages with distinct visible meaning. One-post asymmetrical and
internally ambiguous mismatched hairbands, the zero-use braided form, explicitly
deprecated beige hairband, and unsupported lexical headband combinations stay
in existence review instead of being manufactured from word templates.

Placement and construction prevent several tempting merges. Chain hairband is
an over-the-crown band, chain headband crosses the forehead, and head chain is
delicate draped jewelry. Animal-ear hairband and animal-ear headband both use
fake attachments but retain that same crown-versus-forehead boundary. Lace as
the primary band material remains distinct from lace limited to trim, gathered
frills remain distinct from lace, and a Lolita hairband does not automatically
establish a maid headdress or complete Lolita outfit. Forehead protector moves
from Headband to general Headwear because its protective plate may attach to
cloth, form an all-metal band, or appear without a visible support; it therefore
does not imply headband, ninja, armor, material, or one engraved village emblem.
[`Hachimaki`](https://safebooru.donmai.us/wiki_pages/hachimaki) and mongkhon
retain their exact Japanese and Muay Thai cultural constructions without
inferring nationality, wearer role, occasion, fighting, or emotion.

Relationship projection remains deliberately scoped. Exact colors, ordinary
patterns, lace, and torn state compose reversibly for target-specific training,
but related-Tag suggestions return hairband or headband rather than detached
color, pattern, material, or state values. Gold hairband remains an exact
non-compositional identity because the community description permits gold or
other golden material while CollectiGen's reusable `gold` endpoint requires
actual or explicitly represented gold. Visible frills, trim, fake ears, fake
horns, spikes, flowers, transparency, holding, and unworn state expose only
their necessary broad facts. Winged hairband does not suggest anatomical wings;
chain-like bands do not require a separate chain object; fake-ear accessories
do not suggest real ears; and cultural headbands do not imply activities or
people.

Seventy-two relationship groups, seven Allowed Details policies, 39 Modifier
Values, 20 holds, and 17 identity reviews encode these boundaries. No merge
candidate is justified. Cumulative coverage reaches 8,719 decisions across 92
cohorts, including 243 decisions with explicit local, external, or combined
evidence. All 2,254 cumulative exact research pages and 1,036 ranked Tags pass
pinned-source validation. The effective vocabulary contains 13,478 Tags;
4,292 blank or boilerplate notes remain, including 2,901 protected character
identity/outfit records, and 110 records are effectively Uncategorized.
Deterministic compilation reports 27,432 Tag relationships: 20,641 Other Names,
4,281 Broader Tags, 1,201 Also Means groups, 217 Allowed Details policies, 1,048
Modifier Values, and 44 Contrary Values.

The fifty-fifth already-categorized semantic-family cohort completes all 26
unresolved direct Kimono records plus the adjacent kimono-lift and kimono-pull
actions, and adds 20 maintained identities. The current
[`kimono`](https://safebooru.donmai.us/wiki_pages/kimono) index anchors the
family as Japanese wrap-front robes while preserving casual yukata, formal
furisode, outer uchikake, bridal shiromuku, and their more specific
constructions. `Kosode` resolves to kimono as source-compatible intake rather
than becoming another canonical training label. Color-specific yukata labels
likewise resolve to the maintained color-kimono identities only where the
current source family explicitly treats them as aliases.

Construction and use remain separate visible facts. The current
[`layered kimono`](https://safebooru.donmai.us/wiki_pages/layered_kimono) page
describes the multi-robe Heian construction, while
[`right-over-left kimono`](https://safebooru.donmai.us/wiki_pages/right-over-left_kimono)
records reversed closure without automatically asserting a corpse, ghost,
funeral, or error. [`Open kimono`](https://safebooru.donmai.us/wiki_pages/open_kimono),
[`sideless kimono`](https://safebooru.donmai.us/wiki_pages/sideless_kimono),
`naked kimono`, lifting, and pulling retain distinct state or action meanings;
none guarantees exact exposed anatomy, intent, or undressing. Transparent
fabric remains see-through clothing rather than an x-ray view.

Maintained missing identities fill useful prompt and training boundaries.
[`Funeral kimono`](https://safebooru.donmai.us/wiki_pages/funeral_kimono) is
plain black mourning wear, while
[`shiroshouzoku`](https://safebooru.donmai.us/wiki_pages/shiroshouzoku) is an
all-white ritual or burial ensemble and shiromuku remains bridal outerwear.
[`Susohiki`](https://safebooru.donmai.us/wiki_pages/susohiki) and
[`hiki furisode`](https://safebooru.donmai.us/wiki_pages/hiki_furisode) preserve
different trailing constructions. [`Juban`](https://safebooru.donmai.us/wiki_pages/juban)
is a kimono undergarment, [`han'eri`](https://safebooru.donmai.us/wiki_pages/han%27eri)
is its visible decorative collar, and
[`karaginu mo`](https://safebooru.donmai.us/wiki_pages/karaginu_mo) is a complete
Heian court ensemble. Garment identity does not automatically assert wearer
role, nationality, historical period, occasion, or activity.

Relationship projection follows the search-versus-training boundary. Exact
colors and supported reusable patterns, transparency, damage, hem length,
trims, layers, and actions expose only necessary kimono-scoped or visible broad
facts; detached modifiers and contextual guesses are suppressed. Gradient
kimono has no compatible standalone `gradient` Tag, and `pinstripe kimono`
does not exactly compose from the maintained `pinstripe pattern` spelling, so
neither manufactures a reversible modifier path. Gradient kimono safely
suggests kimono; pinstripe kimono exposes the necessary scoped `striped kimono`
and exact `pinstripe pattern` facts.
Six low-use, empty, or template-like candidates—including backless kimono,
kimono dress, gold kimono, and no kimono—remain in existence review.

Forty-seven relationship groups, four Allowed Details policies, 22 Modifier
Values, 24 holds, and 20 keep-separate identity reviews encode these
boundaries. No merge candidate is justified. Cumulative coverage reaches 8,767
decisions across 93 cohorts, including 243 decisions with explicit local,
external, or combined evidence. All 2,310 cumulative exact research pages and
1,062 ranked Tags pass pinned-source validation. The effective vocabulary
contains 13,498 Tags; 4,269 blank or boilerplate notes remain, including 2,901
protected character identity/outfit records, and 110 records are effectively
Uncategorized. Deterministic compilation reports 27,525 Tag relationships:
20,661 Other Names, 4,314 Broader Tags, 1,215 Also Means groups, 221 Allowed
Details policies, 1,070 Modifier Values, and 44 Contrary Values.

The fifty-sixth already-categorized semantic-family cohort completes all 29
unresolved direct Hair records plus `alternate hair color` and adds 22
maintained identities. The current
[`hair color`](https://safebooru.donmai.us/wiki_pages/tag_group%3Ahair_color)
index anchors the ordinary colors and distinguishes multicolored layouts such
as colored inner hair, colored tips, gradients, rainbows, split color, streaks,
and two-tone hair. Hair-color Tags describe any substantial visible region of
scalp hair rather than only a predominant color, so multicolored hair can
correctly retain each constituent color for identification and training.

Layout remains explicit. [`Colored inner hair`](https://safebooru.donmai.us/wiki_pages/colored_inner_hair)
places another color beneath the outer layer; [`colored tips`](https://safebooru.donmai.us/wiki_pages/colored_tips)
changes abruptly at the ends; [`gradient hair`](https://safebooru.donmai.us/wiki_pages/gradient_hair)
changes gradually; and [`split-color hair`](https://safebooru.donmai.us/wiki_pages/split-color_hair)
divides two colors left-to-right. Two-tone describes exactly two substantial
colors but not their layout. Streak-color additions preserve narrow differently
colored locks as both streaked hair and the exact scoped hair color, while
generator-compatible aliases such as `blue streaked hair` resolve to canonical
`blue streaks` without changing emitted training vocabulary.

Optical and anatomical boundaries are likewise narrow.
[`See-through hair`](https://safebooru.donmai.us/wiki_pages/see-through_hair)
requires solid hair areas to transmit light; gaps between locks, an eye merely
drawn through obscuring hair, liquid material, and x-ray views are insufficient.
[`Arm hair`](https://safebooru.donmai.us/wiki_pages/arm_hair) and
[`leg hair`](https://safebooru.donmai.us/wiki_pages/leg_hair) are body-region
hair and therefore move to Body, with separate sparse and thick subtypes.
[`Ahegao`](https://safebooru.donmai.us/wiki_pages/ahegao) moves from Hair to
Expression and exposes only its necessary rolled eyes, open mouth, and extended
tongue. The expression can be performed or used outside a visible sex act, so
it does not establish orgasm, arousal, activity, cause, or consent.

The exact source-less compound `gradient streaked purple hair` has no stable
rule separating gradient, streaked, and purple hair. It remains recoverable but
silent Uncategorized compatibility vocabulary pending existence or retirement
review. Silver and platinum-blonde hair likewise remain uncreated review
candidates because current evidence does not yet justify treating either as a
distinct color, a metallic/material concept, or an alias. By contrast, official
[NovelAI character-creation guidance](https://docs.novelai.net/en/image/tutorial-charactercreation/)
supports useful scoped light/dark hair-color syntax, so dark and light green
join the already shipped shade vocabulary without allowing a detached color
suggestion.

Forty-nine relationship groups, one Allowed Details policy, 17 Modifier Values,
15 holds, and 20 keep-separate identity reviews encode these boundaries. No
merge candidate is justified. Cumulative coverage reaches 8,819 decisions
across 94 cohorts, including 254 decisions with explicit local, external, or
combined evidence. All 2,351 cumulative exact research pages and 1,083 ranked
Tags are covered by the pinned-source contract. The effective vocabulary
contains 13,520 Tags; 4,239 blank or boilerplate notes remain, including 2,906
protected character identity/outfit records, and 111 records are effectively
Uncategorized. Deterministic compilation reports 27,624 Tag relationships:
20,693 Other Names, 4,349 Broader Tags, 1,229 Also Means groups, 222 Allowed
Details policies, 1,087 Modifier Values, and 44 Contrary Values.

The fifty-seventh already-categorized semantic-family cohort completes all 23
protected reusable Color values and all 14 unresolved direct Color Theme
records, then adds ten maintained palette identities. The current
[`colors`](https://safebooru.donmai.us/wiki_pages/tag_group%3Acolors) index
separates single-color dominance, low- and high-chroma palettes, partial
coloring, color-wheel relationships, filters, techniques, and comparative
palette concepts. CollectiGen preserves that useful visual structure while
making the app's component-versus-image scope explicit.

Protected values such as `white`, `dark blue`, `silver`, `multicolored`, and
`two-tone` exist only to compose a reviewed Base Tag. A white flower, blue
hair, or silver necklace can therefore remain precise for identification,
search, generation, and target-specific training without suggesting or
exporting the bare modifier. A single-color theme is different: the maintained
[`white theme`](https://safebooru.donmai.us/wiki_pages/white_theme) and
[`grey theme`](https://safebooru.donmai.us/wiki_pages/grey_theme) definitions
require that color to dominate the overall image and explicitly exclude
greyscale. Local objects, backgrounds, lighting, highlights, exposure, and
neighboring hues do not establish a theme.

The missing palette additions retain stable visual rules.
[`Saturated`](https://safebooru.donmai.us/wiki_pages/saturated) means broadly
high chroma; [`neon palette`](https://safebooru.donmai.us/wiki_pages/neon_palette)
adds bright, often shiny or glowing, overall cool electronic colors. The latter
safely exposes saturated and cool-colors facts, but neither implies any
electronic setting or detached object color.
[`Cool colors`](https://safebooru.donmai.us/wiki_pages/cool_colors) and
[`warm colors`](https://safebooru.donmai.us/wiki_pages/warm_colors) use
neighboring multi-hue regions of the color wheel and therefore specialize
[`analogous colors`](https://safebooru.donmai.us/wiki_pages/analogous_colors).
They do not choose a single dominant theme.
[`Triadic colors`](https://safebooru.donmai.us/wiki_pages/triadic_colors)
requires three roughly evenly spaced hues, while `colorful` only requires
deliberate emphasis on many distinct colors.

Chromatic and tonal contrast remain separate. The maintained
[`complementary colors`](https://safebooru.donmai.us/wiki_pages/complementary_colors)
page defines strongly opposing hues and explicitly aliases legacy `color
contrast`; `high contrast` instead describes sharply separated light and dark
values. The legacy record remains recoverable but silent as one merge candidate
rather than creating duplicate training identities. `Vibrant colors` remains a
separate broad generator-facing phrase for vivid, bright or lively color and
does not automatically expand to saturated, colorful, or neon palette.

Comparative palette concepts also stay narrow.
[`Palette swap`](https://safebooru.donmai.us/wiki_pages/palette_swap) shows
essentially the same character or object in versions differing only in color.
[`Reverse palettes`](https://safebooru.donmai.us/wiki_pages/reverse_palettes)
requires two represented palettes to exchange their major color assignments.
`Multiple theme colors` requires trusted knowledge of two or more characters'
established theme colors plus repeated, balanced representation across the
image; visible color variety alone is insufficient. Current `primary colors`
and `gradient theme` group links do not provide live stable definitions, so
they remain uncreated existence-review candidates rather than guessed facts.

Later `KM-04` existence reconciliation on 2026-08-18 supersedes only that
creation status. Reviewed current examples support canonical [`primary
colors`](https://safebooru.donmai.us/posts?tags=primary_colors) for the
traditional red-yellow-blue image-wide palette and [`gradient
theme`](https://safebooru.donmai.us/posts?tags=gradient_theme) for a smooth
color transition distributed across the composition or repeated major
elements. Their stricter notes and Automation holds preserve the original
warning against inferring either identity from incidental local colors or a
component-only gradient.

Three relationship groups, no new Allowed Details or Modifier Values, 46
holds, and 35 identity reviews encode these boundaries. One recoverable merge
candidate is recorded but not applied. Cumulative coverage reaches 8,866
decisions across 95 cohorts, including 279 decisions with explicit local,
external, or combined evidence. All 2,373 cumulative exact research pages and
1,105 ranked Tags are covered by the pinned-source contract. The effective
vocabulary contains 13,530 Tags; 4,202 blank or boilerplate notes remain,
including 2,906 protected character identity/outfit records, and 112 records
are effectively Uncategorized. Deterministic compilation reports 27,630 Tag
relationships: 20,696 Other Names, 4,351 Broader Tags, 1,230 Also Means groups,
222 Allowed Details policies, 1,087 Modifier Values, and 44 Contrary Values.

The fifty-eighth already-categorized semantic-family cohort completes every
unresolved direct Pupil and Sclera record, corrects the eye-specific placement
of `no sclera` and `clock eyes`, and adds 20 maintained identities. The current
[`eyes tags`](https://safebooru.donmai.us/wiki_pages/tag_group%3Aeyes_tags)
index separates iris, pupil, and sclera color; pupil size and geometry; symbols
that replace pupils; eye-component absence; and whole-eye stylization. Those
parts are independently visible, so identically colored irises, pupils, and
sclera remain different training and generation concepts. The Eyes, Pupils,
and Sclera Category summaries now preserve those boundaries without treating
Category membership as an image fact.

Relative properties retain their reference. [`Bright pupils`](https://safebooru.donmai.us/wiki_pages/bright_pupils)
means pupils lighter than the surrounding iris, while `white pupils` is one
specific bright color. Constricted and dilated pupils are contrary only for the
same eye at the same moment and do not establish fear, surprise, lighting,
drugs, or another cause. Ordinary `black pupils` is non-discriminating because
maintained color guidance treats black as the standard pupil appearance; the
scraped record therefore remains silent compatibility vocabulary. Source-less
`large pupils` has no observable boundary from maintained `dilated pupils` and
is likewise silent as a recoverable merge candidate rather than being deleted.

Symbol location is exact. The maintained
[`symbol-shaped pupils`](https://safebooru.donmai.us/wiki_pages/symbol-shaped_pupils)
definition requires the symbol itself to replace the pupil; `symbol in eye`,
text, reflections, and whole eyes shaped like symbols remain separate. Twenty-
eight exact symbol-pupil identities safely expose that broad parent but never
detach a heart, clock, gear, power symbol, animal, emotion, power, or character
identity. This also corrects the older `power symbol-shaped pupils` path: it now
suggests `symbol-shaped pupils`, not an unscoped `power symbol` scene fact.

Sclera semantics follow the same component rule. Exact black, blue, green,
orange, pink, purple, red, and yellow sclera specialize broad `colored sclera`;
the broad Tag does not guess a color. [`Mismatched sclera`](https://safebooru.donmai.us/wiki_pages/mismatched_sclera)
requires different sclera colors between the eyes and does not imply
heterochromia or mismatched pupils. `No sclera` means there is no separately
visible sclera component; it does not establish no pupils, blank eyes, solid
eyes, or missing eyeballs. `Colored sclera` and `no sclera` are contrary only
for the same eye object, allowing different eyes or subjects to retain their
own reviewed facts.

Thirty-eight relationship groups, two scoped contrary-value groups, 18 holds,
and 13 identity reviews encode these boundaries. One merge candidate is
recorded but not applied. Cumulative coverage reaches 8,918 decisions across
96 cohorts, including 283 decisions with explicit local, external, or combined
evidence. All 2,421 cumulative exact research pages and 1,153 ranked Tags are
covered by the pinned-source contract. The effective vocabulary contains
13,550 Tags; 4,170 blank or boilerplate notes remain, including 2,906 protected
character identity/outfit records, and 114 records are effectively
Uncategorized. Deterministic compilation reports 27,677 Tag relationships:
20,703 Other Names, 4,389 Broader Tags, 1,230 Also Means groups, 222 Allowed
Details policies, 1,087 Modifier Values, and 46 Contrary Values.

The fifty-ninth already-categorized semantic-family cohort completes every
unresolved direct Horns and Horn Style record, adds exact horned-headwear and
horn-ring boundaries, and adds sixteen maintained identities. The current
[`horns`](https://safebooru.donmai.us/wiki_pages/horns) index separates colors,
count, species-like forms, geometry, construction, condition, placement,
accessories, actions, and headwear. CollectiGen therefore keeps Horns as the
anatomy and horn-local appearance family while Horn Style holds shape,
direction, count, size, construction, condition, and placement; neither
Category implies a species, folklore identity, character type, cause, power,
or removable accessory.

Species-like names remain visual forms rather than identity facts. Maintained
guidance distinguishes mostly upright
[`goat horns`](https://safebooru.donmai.us/wiki_pages/goat_horns) from the
commonly curled ram form of
[`sheep horns`](https://safebooru.donmai.us/wiki_pages/sheep_horns), while
[`curled horns`](https://safebooru.donmai.us/wiki_pages/curled_horns) curl into
a circle rather than merely bending in an arc. `Cow horns`, `dragon horns`,
`giraffe horns`, `demon horns`, and `oni horns` likewise identify visible
design conventions only. The maintained
[`demon horns`](https://safebooru.donmai.us/wiki_pages/demon_horns) page aliases
`devil horns`; because the shipped vocabulary already owns both stable names,
the legacy devil record becomes silent and enters recoverable merge review
instead of losing history or silently taking the alias.

Asymmetry is factored by observable dimension. Broad `asymmetrical horns`
covers a difference in length, color, or design; maintained
[`uneven horns`](https://safebooru.donmai.us/wiki_pages/uneven_horns) means the
same design at different lengths, while
[`mismatched horns`](https://safebooru.donmai.us/wiki_pages/mismatched_horns)
means different colors or designs. These remain distinct for identification,
training, and generation even when one image legitimately qualifies for more
than one. Single versus multiple, small versus huge, and forward versus
backward direction are contrary only for the same character or horn object,
not across a multi-character image.

Attachment and composition remain exact. Maintained
[`horns through headwear`](https://safebooru.donmai.us/wiki_pages/horns_through_headwear)
requires real horns or antlers to pass through an item; built-in horned
headwear instead specializes fake horns. Horn bows, ribbons, and rings retain
their bow, ribbon, or jewelry identities while also exposing the scoped horn-
ornament fact. Twelve exact color compositions plus multicolored and striped
horns use reviewed modifier relationships, but consumers suppress the detached
color or pattern value. Black-tipped and gradient layouts, glow, fire,
mechanical, crystal, tree-like, and see-through construction remain exact Tags
rather than being flattened into vague scene facts.

Fifty-three semantic groups, three scoped contrary-value groups, two Allowed
Details policies, fourteen modifier compositions, 31 holds, and ten identity
reviews encode these boundaries. One merge candidate is recorded but not
applied. Cumulative coverage reaches 8,969 decisions across 97 cohorts,
including 284 decisions with explicit local, external, or combined evidence.
All 2,471 cumulative exact research pages and 1,203 ranked Tags are covered by
the pinned-source contract. The effective vocabulary contains 13,566 Tags;
4,130 blank or boilerplate notes remain, including 2,906 protected character
identity/outfit records, and 115 records are effectively Uncategorized.
Deterministic compilation reports 27,760 Tag relationships: 20,714 Other
Names, 4,440 Broader Tags, 1,232 Also Means groups, 224 Allowed Details
policies, 1,101 Modifier Values, and 49 Contrary Values.

The sixtieth already-categorized semantic-family cohort completes every
unresolved direct Headwear, Hood, and Animal Hood record and adds thirty
maintained identities. The current
[`hood`](https://safebooru.donmai.us/wiki_pages/hood) definition treats a hood
as a head-and-neck covering that may be separate or attached to another
garment. CollectiGen therefore does not infer hoodie, jacket, cloak, costume,
role, or raised-versus-lowered state from the broad hood Tag. `hood up` and
`hood down` remain explicit contrary states only for the same hood object.

The current
[`animal hood`](https://safebooru.donmai.us/wiki_pages/animal_hood) index
defines a whole hood made to resemble an animal and maintains species-specific
designs. That differs from
[`animal ear hood`](https://safebooru.donmai.us/wiki_pages/animal_ear_hood),
which requires attached fake ears but not a complete animal face or shape.
The cohort moves `cat hood` into Animal Hood and adds thirteen supported
animal designs, but none emits a real animal, natural ears or horns, humanoid
species, character identity, or complete costume. Bear versus panda, cat
versus fox or tiger, dog versus wolf, and mouse versus hamster remain useful
visual and generation distinctions even when a design is stylized.

Construction and layering remain exact. `hair through hood` specializes hair
through headwear without choosing a hairstyle; `horned hood` uses artificial
horns and stays distinct from real horns through fitted openings; `hat over
hood` requires both worn items; and frilled, fur-trimmed, ribbon-trimmed,
see-through, and two-sided hoods retain only their necessary scoped facts.
Transparency never implies x-ray, a transparent body, or transparency beyond
the item. Two visible hood surfaces differ from a generic multicolor layout.

Twelve exact hood colors plus multicolored hood use reversible modifier
composition, while consumers suppress the detached reusable value. Broader
Headwear color and pattern Tags remain useful intake and organization facts
without a generic live `headwear` base, so they do not manufacture modifier
combinations. `headwear removed` has no reliable current visual definition;
it becomes silent compatibility vocabulary rather than being equated with
visible unworn headwear, absent usual headwear, or an item-specific action.

Forty-nine semantic groups, one scoped contrary-value group, two Allowed
Details policies, thirteen modifier compositions, 30 holds, and ten identity
reviews encode these boundaries. No merge candidate is recorded. Cumulative
coverage reaches 9,037 decisions across 98 cohorts, including 284 decisions
with explicit local, external, or combined evidence. All 2,538 cumulative
exact research pages and 1,271 ranked Tags are covered by the pinned-source
contract. The effective vocabulary contains 13,596 Tags; 4,097 blank or
boilerplate notes remain, including 2,906 protected character identity/outfit
records, and 116 records are effectively Uncategorized. Deterministic
compilation reports 27,825 Tag relationships: 20,714 Other Names, 4,478
Broader Tags, 1,243 Also Means groups, 226 Allowed Details policies, 1,114
Modifier Values, and 50 Contrary Values.

The sixty-first already-categorized semantic-family cohort completes every
unresolved direct On Head and Animal on Head record and adds four maintained
identities. The source vocabulary gives the deceptively broad
[`on head`](https://safebooru.donmai.us/wiki_pages/on_head) Tag a specific
meaning: a character, creature, or other animate subject atop another subject's
head. Nonliving items instead use
[`object on head`](https://safebooru.donmai.us/wiki_pages/object_on_head).
CollectiGen preserves that split so a precise food, towel, eyewear, or bucket
placement does not manufacture an animate occupant, while `on head` does not
guess a person, animal, object, conventional headwear, or balance action.

Occupant type remains exact. [`Person on head`](https://safebooru.donmai.us/wiki_pages/person_on_head)
and [`animal on head`](https://safebooru.donmai.us/wiki_pages/animal_on_head)
specialize the animate branch, while bird, cat, and rabbit placements preserve
their visible living-animal identities. The broad animal placement also accepts
animal-shaped stuffed toys under its maintained community meaning, so it does
not emit detached `animal` or `stuffed animal` facts. `Chibi on head` retains
chibi appearance without guessing whether the occupant is a person or animal.

Nonliving placement uses a parallel hierarchy. [`Food on head`](https://safebooru.donmai.us/wiki_pages/food_on_head)
specializes object on head; fruit and cake specialize that food placement and
retain their exact object identities. Leaf, towel, bucket, eyewear, and mask
placements retain their necessary item without implying eating, bathing,
drying, mess, costume, adjustment, or intentional balance. The maintained
[`flower on head`](https://safebooru.donmai.us/wiki_pages/flower_on_head)
meaning is different: a flower literally grows from the head, so it retains a
flower fact but does not roll up to a detached object or hair ornament.

Wear position and contact count remain generation-relevant. Eyewear or goggles
directly on the head stay distinct from the same item resting on separate
headwear. [`Diving mask on head`](https://safebooru.donmai.us/wiki_pages/diving_mask_on_head)
specializes goggles on head without inferring underwater location or diving
activity. One hand and both hands touching headphones remain different poses,
and neither establishes listening, music, adjustment, or closed eyes.

Interpersonal contact remains literal rather than narrative.
[`Head on head`](https://safebooru.donmai.us/wiki_pages/head_on_head) is a
head-rest relationship but does not imply affection, romance, hugging, or
height difference. `Breasts on head` retains visible breasts without
automatically becoming breast smother, face-to-breasts contact, a sexual act,
or a consent classification. Source-less `leg on head` and `legs on head` have
no recoverable distinction among count, contact, restraint, self-pose, or
interpersonal placement; both therefore become silent compatibility vocabulary
instead of receiving invented training meanings.

Thirty-six semantic groups, 21 holds, and 14 identity reviews encode these
boundaries. No Allowed Details, Modifier Values, Contrary Values, or merge
candidate is justified. Cumulative coverage reaches 9,064 decisions across 99
cohorts, including 284 decisions with explicit local, external, or combined
evidence. All 2,563 cumulative exact research pages and 1,296 ranked Tags are
covered by the pinned-source contract. The effective vocabulary contains
13,600 Tags; 4,074 blank or boilerplate notes remain, including 2,906 protected
character identity/outfit records, and 118 records are effectively
Uncategorized. Deterministic compilation reports 27,861 Tag relationships:
20,714 Other Names, 4,496 Broader Tags, 1,261 Also Means groups, 226 Allowed
Details policies, 1,114 Modifier Values, and 50 Contrary Values.

The sixty-second already-categorized semantic-family cohort completes the
broader On Category. These Tags encode a support or contact relationship with
an exact target, not a universal pose. [`On bed`](https://safebooru.donmai.us/wiki_pages/on_bed),
[`on chair`](https://safebooru.donmai.us/wiki_pages/on_chair),
[`on bench`](https://safebooru.donmai.us/wiki_pages/on_bench), and similar
furnishing placements therefore retain the visible furnishing but do not guess
sitting, lying, standing, sleeping, room identity, or intent. Exact arm contact
likewise keeps [`arm on knee`](https://safebooru.donmai.us/wiki_pages/arm_on_knee)
and [`arm on thigh`](https://safebooru.donmai.us/wiki_pages/arm_on_thigh)
separate while both specialize the already reviewed arm-rest pose.

Surface boundaries remain useful for identification and generation.
[`On floor`](https://safebooru.donmai.us/wiki_pages/on_floor) describes resting
on an indoor constructed floor, while
[`on ground`](https://safebooru.donmai.us/wiki_pages/on_ground) covers outdoor
ground without choosing grass, dirt, sand, snow, or pavement. The maintained
[`on grass`](https://safebooru.donmai.us/wiki_pages/on_grass) page routes to
`on ground` plus `grass`; CollectiGen preserves the intake phrase but emits the
two independently meaningful facts. [`On roof`](https://safebooru.donmai.us/wiki_pages/on_roof)
and [`on rooftop`](https://safebooru.donmai.us/wiki_pages/on_rooftop) remain
separate for sloped or non-walkable roof support versus a flat walkable roof.
Railing, fence, wall, windowsill, ladder, stairs, rock, counter, desk, stool,
and table placements retain the visible support target without inferring
leaning, climbing, falling, or an exact posture.

Vehicle relationships use the exact visible vehicle. Maintained car, bus,
train, truck, van, motorcycle, scooter, and boat placements entail only that
vehicle identity; they do not imply driving, motion, road or water location,
ownership, or passenger posture. Broad
[`on vehicle`](https://safebooru.donmai.us/wiki_pages/on_vehicle) remains
searchable compatibility vocabulary but is silent for suggestions and training
output. [`On water`](https://safebooru.donmai.us/wiki_pages/on_water) remains a
direct water-surface relationship rather than a synonym for swimming, walking
on water, partial submersion, a float, or boat support.

Posture is separated from the support-target Category. [`On one knee`](https://safebooru.donmai.us/wiki_pages/on_one_knee)
moves to Pose and specializes kneeling without implying a proposal, prayer,
injury, or reverence. [`Standing on person`](https://safebooru.donmai.us/wiki_pages/standing_on_person)
specializes the broad on-person relationship and retains standing, but does not
manufacture trampling, injury, dominance, sexual context, or consent framing.
Source-less `on liquid` has no stable boundary among support, floating, and
locomotion, while source-less `on one leg` appears to be naming drift toward
the maintained `standing on one leg`. Both stay silent; the latter receives one
recoverable merge candidate for later review rather than an automatic merge.

Thirty-three semantic groups, 24 holds, and 16 identity reviews encode these
boundaries. No Allowed Details, Modifier Values, or Contrary Values are
justified. Cumulative coverage reaches 9,104 decisions across 100 cohorts,
including 286 decisions with explicit local, external, or combined evidence.
All 2,601 cumulative exact research pages and 1,332 ranked Tags are covered by
the pinned-source contract. The effective vocabulary contains 13,616 Tags;
4,050 blank or boilerplate notes remain, including 2,906 protected character
identity/outfit records, and 121 records are effectively Uncategorized.
Deterministic compilation reports 27,894 Tag relationships: 20,714 Other Names,
4,501 Broader Tags, 1,289 Also Means groups, 226 Allowed Details policies,
1,114 Modifier Values, and 50 Contrary Values.

The sixty-third already-categorized semantic-family cohort completes the
body-support placement cluster. The former exact-name Category labels hid
several different relationship types behind a derived base. Arm Support /
Perching, Material on Face, Hand Support / Surface, Lap Support / Contact, and
Shoulder Support / Contact now retain stable Category IDs but expose no generic
base. This matters because the maintained [`on lap`](https://safebooru.donmai.us/wiki_pages/on_lap)
Tag means an animal or fictional creature on someone's lap—not every hand,
person, body, head, or object supported there—and maintained
[`on shoulder`](https://safebooru.donmai.us/wiki_pages/on_shoulder) means an
animal, creature, or person occupant rather than every garment or body-part
contact at a shoulder.

Occupant type remains exact. Animal on arm, hand, lap, or shoulder means a real
animal resting or perching without establishing grip, petting, training, or
motion. Bird, cat, butterfly, rabbit, and snake placements preserve their
visible species identities. Pokemon and generic creature placements stay
outside the real-animal branches, while person on shoulder supplies the broad
human occupant for the maintained
[`sitting on shoulder`](https://safebooru.donmai.us/wiki_pages/sitting_on_shoulder)
and standing-on-shoulder postures. Chibi on shoulder retains rendering style
without deciding whether the occupant is a person or animal.

Lap meanings remain deliberately non-interchangeable. Animal on lap narrows
the community umbrella to real animals; cat and bird provide exact species,
while creature and Pokemon retain fictional-creature identity. A person
[`sitting on lap`](https://safebooru.donmai.us/wiki_pages/sitting_on_lap), a
body [`lying on lap`](https://safebooru.donmai.us/wiki_pages/lying_on_lap), a
head-only lap pillow, a hand on the lap, and an object on the lap are different
training geometries. Book on lap specializes object on lap without implying
reading, an open book, writing, or holding.

Surface materials preserve their scopes. [`Food on face`](https://safebooru.donmai.us/wiki_pages/food_on_face)
keeps visible residue without manufacturing eating or messiness; cream and
rice provide exact food types. [`Paint splatter on face`](https://safebooru.donmai.us/wiki_pages/paint_splatter_on_face)
retains paint but remains distinct from intentional facepaint or makeup. Food
on hand and melted chocolate on hand likewise describe visible hand-surface
material rather than a held food item.

Shoulder count and ownership are generation-relevant. The maintained zero-post
[`hands on shoulders`](https://safebooru.donmai.us/wiki_pages/hands_on_shoulders)
page explicitly routes to five exact own/another-person and one-/two-shoulder
geometries, so the shorthand becomes silent. Both hands on one of another
person's shoulders remains distinct from one hand on each of both shoulders.
Head on one's own shoulder, head on another person's shoulder, arm contact,
both legs on another person's shoulders, sitting, standing, a two-shoulder
carry, and a garment draped across shoulders all remain separate. Shirt and
haori placements retain the garment identity without becoming capes, shawls,
off-shoulder construction, or partially removed clothing.

Source-less `on arm`, `on hand`, `foot on another's shoulder`, and `leg on
another's shoulder` have no stable boundary among support, markings, material,
holding, or body contact and therefore remain silent. Source-less `legs on
shoulders` is also silent, but its fully qualified maintained counterpart
[`legs on another's shoulders`](https://safebooru.donmai.us/wiki_pages/legs_on_another%27s_shoulders)
supports one recoverable merge candidate; no merge is applied automatically.

Fifty-four semantic groups, 34 holds, and 18 identity reviews encode these
boundaries. No Allowed Details, Modifier Values, or Contrary Values are
justified. Cumulative coverage reaches 9,150 decisions across 101 cohorts,
including 297 decisions with explicit local, external, or combined evidence.
All 2,639 cumulative exact research pages and 1,369 ranked Tags are covered by
the pinned-source contract. The effective vocabulary contains 13,637 Tags;
4,025 blank or boilerplate notes remain, including 2,906 protected character
identity/outfit records, and 127 records are effectively Uncategorized.
Deterministic compilation reports 27,948 Tag relationships: 20,714 Other Names,
4,529 Broader Tags, 1,315 Also Means groups, 226 Allowed Details policies,
1,114 Modifier Values, and 50 Contrary Values.

The sixty-fourth already-categorized semantic-family cohort establishes the
first focused fur-marking vocabulary. `Spotted fur` describes repeated visible
spots on fur or an animal-like coat. `Rosette markings` narrows that structure
to dark ring-shaped clusters with lighter centers; leopard rosettes ordinarily
retain a mostly unspotted center, while jaguar rosettes commonly contain one or
more internal spots. `Cheetah spots` remain solid round or oval marks rather
than open rosettes. These distinctions follow the official
[Panthera wild-cat comparison](https://panthera.org/blog-post/wild-cats-101-jaguars-vs-leopards),
[Panthera spot guide](https://panthera.org/sites/default/files/science-documents/Panthera_MatchTheSpots.pdf),
and [Cheetah Conservation Fund markings reference](https://cheetah.org/learn/about-cheetahs/).

The species words qualify the visible pattern, not the depicted subject's
identity. None of these Tags automatically asserts leopard, jaguar, or cheetah
species; an animal-print garment or other applied surface; bodypaint or a bare-
skin marking; a facial tear mark; or exact yellow and black colors. A new
Rosette Markings child Category provides browsing structure beneath Markings
but deliberately has no Category base, so Category membership alone produces
no related-Tag or training fact. Five exact Broader Tag paths retain only the
observable coat hierarchy, while five holds and four identity reviews preserve
the species, print, body-surface, and color boundaries. No Allowed Details,
Modifier Values, Contrary Values, or merge candidate is justified.

Cumulative coverage reaches 9,155 decisions across 102 cohorts, including 302
decisions with explicit local, external, or combined evidence. All 2,639
cumulative exact research pages and 1,369 ranked Tags remain covered by the
pinned-source contract. The effective vocabulary contains 13,642 Tags; 4,025
blank or boilerplate notes remain, including 2,906 protected character
identity/outfit records, and 127 records are effectively Uncategorized.
Deterministic compilation reports 27,953 Tag relationships: 20,714 Other Names,
4,534 Broader Tags, 1,315 Also Means groups, 226 Allowed Details policies,
1,114 Modifier Values, and 50 Contrary Values.

The first second-pass existence reconciliation reviews the 43 live
non-character records that earlier cohorts explicitly deferred and that still
had blank or boilerplate notes. This is an existence and identity pass rather
than a popularity pass: every record now either denotes an image-grounded,
generation-relevant observation or is marked as silent compatibility
vocabulary. The maintained
[`arm around another's back`](https://safebooru.donmai.us/wiki_pages/arms_around_another%27s_back?z=1)
identity fills the one obvious canonical gap and makes the shortened `arm
around back` form unnecessary as an independent concept. Current relationship
wording likewise keeps one-arm and two-arm waist poses ownership-explicit.

Actions use the maintained visible-action form. The community
[hair group](https://safebooru.donmai.us/wiki_pages/tag_group%3Ahair) and
[verb/gerund guide](https://safebooru.donmai.us/wiki_pages/tag_group%3Averbs_and_gerunds)
support `tucking hair` and `twirling hair`, leaving the reversed noun phrases
as compatibility inputs. A still image can establish an unworn hat but usually
cannot prove that someone previously removed it, so `hat removed` points toward
the state-based `unworn hat`. The maintained
[holding vocabulary](https://safebooru.donmai.us/wiki_pages/holding) similarly
supports the exact hand-held forms `holding removed eyewear` and `holding
unworn helmet`; their broad scraped counterparts are merge candidates rather
than separate training identities. The deleted
[`spaceship hair ornament`](https://safebooru.donmai.us/wiki_pages/spaceship_hair_ornament)
page supplies no stable construction, so that legacy label remains silent.

Observable compounds remain available without projecting their components out
of scope. Black knee boots retain black-boots and knee-boots facts; black
pleated skirt retains black-skirt and pleated-skirt facts; striped-shirt colors
remain attached to the garment. Dark blue skirt, magenta shirt, and pale blue
eyes keep their base garment or eye-color relationship without emitting a
detached color. `Long tail` becomes a reviewed Tail size/length Modifier Value,
while exact six-arm anatomy remains a count-qualified form of extra arms.
Fennec-fox and hedgehog ear or tail forms preserve visible morphology without
asserting the whole species. Participant-relative poses preserve geometry but
do not manufacture sex, restraint, violence, or intent.

Twenty-three legacy or ambiguous labels are therefore effectively
Uncategorized and non-projecting. Five new identity reviews record recoverable
merge candidates for `arm around back`, the two reversed hair-action phrases,
`hat removed`, and `oval-shaped eyes`; the two revised holding decisions bring
the cumulative merge-candidate increase to seven. No merge is applied
automatically. Fourteen semantic groups, 14 holds, and one Modifier Value encode
the active boundaries. Cumulative coverage reaches 9,199 decisions across 103
cohorts, including 346 decisions with explicit local, external, or combined
evidence. The effective vocabulary contains 13,643 Tags; 3,982 blank or
boilerplate notes remain, chiefly in the protected character identity/outfit
backlog, and 150 records are effectively Uncategorized. Deterministic
compilation reports 27,968 Tag relationships: 20,714 Other Names, 4,544 Broader
Tags, 1,319 Also Means groups, 226 Allowed Details policies, 1,115 Modifier
Values, and 50 Contrary Values.

The ninth large already-categorized second-pass cohort completes 97 remaining
placeholder-note records across body fur, anthropomorphic/furry/feral body
types, general appearance, braid, ponytail, bun, sidelock, hair-length and
hair-absence, beard, makeup, and wings families. Current Danbooru wiki and alias
records support maintained spellings and exact constructions such as
[`donut hair bun`](https://danbooru.donmai.us/wiki_pages/donut_hair_bun),
[`very long braid`](https://danbooru.donmai.us/wiki_pages/very_long_braid), and
[`striped fur`](https://danbooru.donmai.us/wiki_pages/striped_fur). Maintained
alias evidence demotes legacy `doughnut hair bun`, `long braid`, `multiple arms`,
`red lipstick`, `ugly man`, and `large wings` to compatibility-only resolution
pending recoverable identity review. Source-less `no hair` and plural `fur
tufts` likewise remain silent duplicate candidates rather than competing prompt
identities.

The cross-community [furry](https://e621.net/wiki_pages/furry),
[feral](https://e621.net/wiki_pages/feral),
[anthropomorphic](https://e621.net/wiki_pages/anthropomorphic), and
[fur tuft](https://e621.net/wiki_pages/fur_tuft) definitions support boundaries
that word overlap alone cannot supply. `Furry hybrid` describes one
anthropomorphic animal body combining recognizable species traits; it does not
mean several characters of different species or an interspecies relationship.
A general fur tuft is distinct from animal-ear fluff, an ear-tip tuft, and a
neck ruff. Bare `fur` remains ambiguous among body covering, clothing material
or trim, furry body type, and unusual fluffiness, so the anatomical Category is
renamed **Body Fur** and uses exact `body fur` as its Base.

Colors and treatments remain scoped to the thing they describe. Exact `black
fur`, `striped fur`, and `gradient fur` may retain the broader body-fur fact but
never emit detached `black`, `striped`, or `gradient` image facts. Eyeshadow and
eyeliner receive only the six exact color compositions present in the reviewed
vocabulary. Seventy-three semantic groups, 16 holds, and 23 identity reviews
encode those and neighboring hairstyle, makeup, body-state, and fictional-role
boundaries. Cumulative coverage reaches 9,971 decisions across 112 cohorts;
the effective vocabulary contains 13,684 Tags, 214 effectively Uncategorized
records, and 3,251 blank or boilerplate notes. Deterministic compilation reports
28,408 relationships: 20,726 Other Names, 4,918 Broader Tags, 1,351 Also Means
groups, 235 Allowed Details policies, 1,131 Modifier Values, and 47 Contrary
Values.

The tenth large already-categorized second-pass cohort completes 92 remaining
placeholder-note records across armor, uniforms and roles, sailor and police
attire, chef headwear, jewelry and rings, headphones, limb wraps, crop and tube
tops, mittens, and reusable materials. Ninety records have exact current
Danbooru wiki identities. The source-less bare `cotton` and `plastic` records
remain generator-neutral material values under a stricter local evidence rule:
color, softness, shine, or transparency alone cannot prove a material. Four
maintained sailor-collar identities add aqua, yellow, multicolored, and gradient
treatments; the first two have exact current pages, while the latter treatments
are supported by maintained usage and the public sailor-collar group rather
than a standalone definition.

Roles and garments are separated deliberately. The maintained
[`sailor`](https://danbooru.donmai.us/wiki_pages/sailor) identity is an
occupational seafarer and does not mean a serafuku. Police role identities do
not guarantee a police hat, badge, weapon, restraint, or complete uniform, and
a badge or uniform does not prove a genuine role. Attached
[`sailor collar`](https://danbooru.donmai.us/wiki_pages/sailor_collar), sailor
shirt, sailor hat, police badge, police hat, and chef hat therefore move to
their actual garment or accessory families. The remaining school-garment
container becomes **Sailor-Style Uniforms** without a generic Base.

The source guidance also separates nearby material and construction meanings:
[`lace`](https://danbooru.donmai.us/wiki_pages/lace) is a primary openwork
fabric rather than frills or edge-only lace trim;
[`satin`](https://danbooru.donmai.us/wiki_pages/satin) describes weave and
luster rather than silk fiber content; and
[`leather`](https://danbooru.donmai.us/wiki_pages/leather) remains distinct from
latex. Deprecated ambiguous `cloth`, deprecated `black uniform`, and the
noncanonical zero-use `black crop top` stay searchable for historical input but
do not project related suggestions or training tokens. No identity pair in this
cohort is sufficiently equivalent for merge review.

Colors remain scoped to exact visible objects. Armor accepts only the four
reviewed black, blue, red, and white compositions; `gold armor` does not reuse
the material-scoped gold value because its maintained meaning includes paint,
plating, and actual gold. Sailor collars accept thirteen reviewed color values,
tube tops two, and mittens three. Seventy-one semantic groups, four Allowed
Details policies, 22 Modifier Values, 28 holds, and 18 identity reviews encode
these boundaries. Cumulative coverage reaches 10,067 decisions across 113
cohorts; the effective vocabulary contains 13,688 Tags, 217 effectively
Uncategorized records, and 3,159 blank or boilerplate notes: 2,906 protected
character records and 253 remaining non-character records. Deterministic
compilation reports 28,505 relationships: 20,726 Other Names, 4,987 Broader
Tags, 1,353 Also Means groups, 239 Allowed Details policies, 1,153 Modifier
Values, and 47 Contrary Values.

The eleventh large already-categorized second-pass cohort completes 62 remaining
placeholder-note records across framing and viewpoint, in/under spatial
relations, exact interiors and outdoor settings, scene elements, low light,
darkness, shade, shadow, day phases, and furniture. Fifty-nine records have exact
current Danbooru wiki identities. Source-less `bust shot`, `hands entering
frame`, and `in teacup` receive explicit local reviews: the first stays an
ambiguous compatibility input, while the latter two retain stable visible
composition meanings without inferring POV, ownership, or sculpture.

The maintained [image-composition
group](https://safebooru.donmai.us/wiki_pages/tag_group%3Aimage_composition)
separates viewpoint from framing extent. **Viewpoint & Framing** therefore holds
`from above`, `from behind`, `from below`, and `from outside` beside cowboy,
wide, and very-wide shots without treating camera position as subject size,
gaze, body exposure, or activity. `Very wide shot` is a strict specialization of
`wide shot`; `bust shot` remains silent because its head-and-shoulders,
upper-chest, waist-up, and sculptural readings are not stable enough for
unattended image identification or generation.

Spatial and location facts preserve their endpoints. Exact in-container Tags
retain the visible box, bucket, cup, teacup, food, bathtub, or tree, and exact
under relationships do not infer posture, hiding, sexual intent, or consent.
[`In water`](https://safebooru.donmai.us/wiki_pages/in_water) remains a
deprecated unresolved router: living subjects use `submerged` or `partially
submerged`, while the added `immersed` and `partially immersed` identities
describe objects. Vehicle cabins and `underwater` move to Location rather than
inheriting the building-oriented `indoors` or pose-oriented `under` fact.

Nearby lighting concepts remain deliberately separate. [`Dark`](https://safebooru.donmai.us/wiki_pages/dark)
means poor illumination; [`darkness`](https://safebooru.donmai.us/wiki_pages/darkness)
means an active elemental or supernatural obscuring phenomenon; shade is a
sheltered lighting region; shadow is a darker projection; and `drop shadow` is
a graphic offset duplicate. None automatically manufactures nighttime, mood,
black color, smoke, magic, or a detached broad light Tag. Dawn and dusk retain
their safe twilight hierarchy, while evening remains broader and silent.

Furniture construction likewise remains explicit. The deprecated [`beach
chair`](https://safebooru.donmai.us/wiki_pages/beach_chair) input routes review
to either a rigid reclining `lounge chair` or the added folding fabric-sling
`deck chair`; it never chooses between them automatically. `Invisible chair`
is a seated unsupported pose, and wheelchair presence does not imply an
occupant, disability, injury, age, or medical setting. Thirty-five semantic
groups, 31 holds, and 19 pairwise identity reviews encode these boundaries; no
Allowed Details policy, modifier composition, merge candidate, or detached
training value is added. Cumulative coverage reaches 10,132 decisions across
114 cohorts; the effective vocabulary contains 13,691 Tags, 221 effectively
Uncategorized records, and 3,097 blank or boilerplate notes: 2,906 protected
character records and 191 remaining non-character records. Deterministic
compilation reports 28,540 relationships: 20,726 Other Names, 5,012 Broader
Tags, 1,363 Also Means groups, 239 Allowed Details policies, 1,153 Modifier
Values, and 47 Contrary Values.

## Reviewed theme, style, quality, and reusable-modifier boundary

The twelfth large categorized `KM-04` / `BUG-007` checkpoint resolves all 44
remaining placeholder-note records across theme and mood, art and realism
style, surface appearance, striped patterns, shapes and symbols, length, and
size. Art Style & Medium now owns visible movements, production appearances,
and deliberate imitation; Realism & Rendering owns realism levels; and Theme &
Mood owns genre, narrative premise, aesthetic, and affect. A physical `anchor`
is an Object while `anchor symbol` remains a graphic identity. Image Quality is
a separate evaluation and negative-prompt boundary rather than a narrative
theme.

[`Photorealistic`](https://safebooru.donmai.us/wiki_pages/photorealistic)
retains the broader `realistic` appearance, but neither implies a photograph,
CGI, or provenance. [`Cyberpunk`](https://safebooru.donmai.us/wiki_pages/cyberpunk)
retains science fiction and `dark fantasy` retains fantasy; those useful search
hierarchies do not license detached broad training tokens. CGI does not prove
3D, AI generation, or realism. Cute, creepy, dark aesthetic, lewd, and uncanny
remain broad presentation labels that cannot manufacture anatomy, age, acts,
sensitivity, lighting, palette, defects, or source identity.

Surface, stripe, shape, length, and size vocabulary is scoped. `Glossy`,
`shiny`, `iridescent`, `neon`, `long`, `short`, `large`, `small`, and stripe
color or orientation are meaningful only with the reviewed subject they
qualify. Iridescent and neon may be matte, so their stale global conflicts with
`dull` were removed. Exact stripe variants retain the broad striped pattern for
search but do not detach color or pattern values into training output.
`Metalic` is a compatibility-only misspelling and a recoverable merge candidate
for `metallic luster`.

Low quality is a broad subjective evaluation useful for filtering and negative
prompting, not positive concept training. Its incorrect `lowres` and `low
resolution` aliases were removed, and a distinct `low resolution` identity now
preserves measurable resolution evidence. The corrupted `80???` and `90???`
aliases were also removed while the valid decade-style identities remain.
Eight semantic groups, 33 holds, 14 pairwise identity reviews, and four scoped
contrary policies encode these boundaries. Cumulative coverage reaches 10,177
decisions across 115 cohorts; the effective vocabulary contains 13,692 Tags,
222 effectively Uncategorized records, and 3,053 blank or boilerplate notes:
2,906 protected character records and 147 remaining non-character records.
Deterministic compilation reports 28,547 relationships: 20,723 Other Names,
5,020 Broader Tags, 1,363 Also Means groups, 239 Allowed Details policies, 1,153
Modifier Values, and 49 Contrary Values.

## Remaining non-character semantic boundary

The thirteenth large categorized `KM-04` / `BUG-007` checkpoint resolves all
147 remaining non-character placeholder-note records. The cohort spans
age-relative portrayals, canonical alternates, reaction symbols,
biting/kissing/licking and pulling, blood, absent anatomy, intimate anatomy and
objects, wet/dirty states, vehicles, and the last source identities. Mixed
organizational Categories have no vague Base Tag, while exact family members
retain their own image-identifiable meaning.

Broad labels such as `teen`, `young`, and `missing limb` remain compatibility
vocabulary rather than positive training concepts. `Aged up` and `aged down`
describe a visible departure from a known canonical baseline rather than
ordinary age identity. Canonical alternate-form Tags remain separate from
gender presentation and do not infer anatomy. Reaction symbols describe the
drawn mark or stylized eyes, not a universal emotion. Wet/dirty compounds,
intimate anatomy, sexual objects, and blood retain only their visible subject;
they do not detach qualifiers or infer use, acts, consent, cause, injury, death,
gore, role, or setting. `Child` no longer implies broad `young`, and ordinary
child presence never implies sexualized or explicit preadolescent vocabulary.

The damaged `k|da (league of legends)` identity remains a searchable
compatibility record beside the maintained `k/da (league of legends)` identity.
It joins `ear biting` / `biting ear`, `glove biting` / `biting glove`, and `lip
biting` / `biting own lip` in recoverable merge review; no destructive merge is
applied. Eighty reviewed semantic paths, 36 holds, 14 identity reviews, and two
same-character contrary policies encode the cohort. Cumulative coverage reaches
10,324 decisions across 116 cohorts. The effective vocabulary contains 13,692
Tags, 230 effectively Uncategorized compatibility records, and 2,906 blank or
boilerplate notes, all protected character identities or outfits. Deterministic
compilation reports 28,627 relationships: 20,722 Other Names, 5,095 Broader
Tags, 1,367 Also Means groups, 239 Allowed Details policies, 1,153 Modifier
Values, and 51 Contrary Values. Protected-character note coverage, deliberate
merge decisions, and the final complete-vocabulary sanity reconciliation remain
open.

## Protected character and outfit semantic boundary

The protected-character `KM-04` / `BUG-007` checkpoint replaces the last 2,906
blank or boilerplate notes. Stable-ID or exact normalized-name matching links
2,628 Character Identity records and 127 Character Outfit records to typed
Character Knowledge. Their notes identify the source, owner, or broader
character when known and explicitly separate exact identity from named outfit,
component garment, visible trait, pose, and art style. This preserves useful
search context without making a character name sufficient evidence for a
particular outfit or making one shared garment sufficient evidence for an exact
character.

The remaining 151 community records have no exact typed owner. One hundred
thirty are generic or named cosplay, costume, uniform, alternate-design, armor,
or swimsuit concepts and move to ordinary visual Categories. Cosplay describes
the imitation and does not turn its wearer into the imitated identity; a named
uniform requires its recognizable design and does not alone infer occupation,
affiliation, activity, or setting. `mod3 (girls' frontline)` describes the
source's upgraded design state and belongs to Alternate rather than Character
Identity by itself.

Eight obvious duplicate character spellings remain searchable, non-projecting
compatibility records beside their maintained identities and enter recoverable
merge review. No stable record or image evidence is deleted or rewritten. The
cohort adds no Tag-to-Tag broader relationship merely to mirror typed Character
Knowledge ownership: source, character, outfit, and variant authority stays in
the typed bridge instead of being flattened into suggestion edges.

Cumulative coverage reaches 13,230 decisions across 117 cohorts. The effective
vocabulary contains 13,692 Tags, 238 effectively Uncategorized compatibility
records, and zero blank or boilerplate notes. Deterministic compilation remains
at 28,627 relationships: 20,722 Other Names, 5,095 Broader Tags, 1,367 Also
Means groups, 239 Allowed Details policies, 1,153 Modifier Values, and 51
Contrary Values. Deliberate merge decisions and the final whole-vocabulary
sanity reconciliation remain open.

## Whole-vocabulary sanity accounting

The first post-coverage `KM-04` / `BUG-007` sanity gate accounts for all 13,692
live Tags rather than assuming that semantic-decision counts equal effective
vocabulary counts. Of those records, 13,230 resolve through reviewed decisions,
461 are generated Copyright/Series source identities, and one is the reviewed
Hair foundation identity. Fourteen canonical-name corrections replace fourteen
superseded decision spellings one-for-one. The checked inventory fails on an
unexplained live record, unresolved correction or merge endpoint, duplicate
merge pair, blank or boilerplate note, malformed relationship, or unresolved
default-layer identity finding.

The inventory records 137 unique recoverable merge candidates and 514
existence-review names. All merge endpoints now resolve to live identities; no
merge is applied. Of the existence names, 134 are live compatibility records
and 380 remain deliberately unshipped candidates. Those counts describe review
queues, not evidence that a rare term is invalid or permission to create every
possible lexical combination.

This pass also separates compiler emission from saved authority. Six compilers
emit 28,624 relationship records, including 73 duplicate stable IDs where a
reviewed semantic record deliberately replaces an older compatibility
projection for the same source and kind. Explicit reconciliation produces
28,551 unique compiled defaults; eight independently managed records yield
28,559 saved relationships. Any duplicate without that exact reviewed
precedence now fails closed. `Female child` and `male child` retain the precise
broader `child` identity without emitting ambiguous `young`; `covering own
ears` no longer emits broad `covering`; and `spooning` emits canonical `lying`
rather than compatibility spelling `laying`. These are suggestion and training
quality corrections, not changes to Image Knowledge or raw generator evidence.

Deterministic accounting and the first graph-drift correction are complete. A
separate checked identity-reconciliation manifest disposes all 137 prior merge
candidates case by case: 95 true duplicate identities were approved, 27 remain
separate promptable meanings, and 15 ambiguous legacy labels remain
compatibility-only without a redirect. The
review deliberately preserves useful distinctions such as clasping hairclips
versus clasp-free hairpins, specific baozi versus the broader steamed-bun
family, teal versus aqua eyes, species-specific jaguar versus leopard rosettes,
and depicted decade versus rendering style. It also blocks broad or culturally,
ownership-, or age-ambiguous terms from manufacturing canonical facts. The
subsequent recoverable application ships all 95 donor tombstones and redirects,
preserves each former canonical spelling as a non-projecting Other Name, and
rebuilds the post-merge relationship graph without changing Image Knowledge or
user data.

## Hat-family existence reassessment

The first post-merge existence batch gives every one of the 60 candidates
carried by the Hat-family review an explicit outcome. Fifty-six become distinct
canonical concepts, `fez hat` becomes an Other Name of newly added `fez`,
`cabbie hat` and `hat removed` remain covered by their approved stable-ID merge
redirects, and existing `holding unworn helmet` is reused. The resulting 57 new
live Tags cover culturally specific and occupational headwear, visible hat
state or actions, animal-shaped hats, and scoped hat-ornament motifs.

The research uses object and costume evidence where the silhouette or
construction matters—for example the British Museum's cylindrical, wide-brim
[gat](https://www.britishmuseum.org/collection/object/A_As-6036), the V&A's
[hat collection](https://www.vam.ac.uk/collections/hats), the Horniman's
[tsunokakushi](https://www.horniman.ac.uk/object/2006.479.1/), the National Folk
Museum of Korea's
[paeraengi](https://folkency.nfm.go.kr/api/file/download/dictionary/281), and
the Smithsonian's
[campaign hat](https://americanhistory.si.edu/collections/object/nmah_468099).
Community pages and game databases remain supporting evidence for vocabulary-
specific identities such as Japanese kasa subtypes and the Deviruchi hat; they
do not override visible-concept and provenance review.

Fifty-six reviewed hierarchy or entailment records retain useful search and
generation structure, while 24 explicit holds keep context attached to the
same object. A gat does not establish a complete Korean outfit; a campaign hat
does not establish soldier or police identity; animal-shaped hats do not imply
that animal or its ears; and ornament motifs do not establish a character,
holiday, machine, or depicted object elsewhere in the image. Removing a helmet
does not by itself establish broader undressing. These boundaries also keep
target-specific training output from receiving detached facts.

Cumulative compilation is 13,287 decisions across 118 cohorts, with 2,076
reviewed additions, 5,246 holds, 2,542 identity reviews, and 137 merge
candidates. The effective vocabulary contains 13,654 live Tags—13,192 live
reviewed identities, 461 generated Copyright/Series identities, and one
foundation record—with zero placeholder notes and 28,716 valid saved
relationships. The deterministic audit now distinguishes 514 historical
existence-review candidates from the 60 explicit case-by-case dispositions in
this batch; 454 still lack that explicit record. This is one existence-family
milestone, not completion of the remaining reassessment or `KM-04`.

## Source-less and Headwear/Hood existence reassessment

The next case-by-case checkpoint closes two bounded queues. All 41 source-less
names previously researched in the second-pass existence cohort now have an
explicit result: 26 are already exact live identities and 15 are historical
spellings covered by approved merge redirects. The checkpoint also resolves
all 12 outstanding Headwear/Hood candidates rather than treating every
adjective-plus-object phrase as a Tag that must exist.

Maintained pages support three visually grounded additions. A
[boar hood](https://safebooru.donmai.us/wiki_pages/boar_hood) and an
[orca hood](https://safebooru.donmai.us/wiki_pages/orca_hood) are animal hoods
styled after those animals; neither establishes a real animal subject or the
wearer's species. A
[striped hood](https://safebooru.donmai.us/wiki_pages/striped_hood) has visible
parallel bands on the hood itself, so it entails both `hood` and `striped
headwear` and supplies the reviewed `striped` Hood pattern value. It does not
establish a tiger, a tiger-shaped hood, or striped clothing elsewhere.

Nine candidates are deliberately not added. The maintained `gold headwear`
and `silver headwear` pages identify ambiguous color/metal readings and direct
taggers toward visible color identities. No maintained exact page supports
`gradient headwear`, `gradient hood`, `plaid hood`, `polka dot hood`, `print
hood`, `two-tone hood`, or `fur hood`; the last is additionally ambiguous among
an all-fur hood, fur lining, and fur trim. These remain usable raw external
strings for provenance and future review, but they do not become canonical
System Knowledge or authorize combinatorial training captions.

Cumulative compilation is 13,290 decisions across 119 cohorts, with 2,079
reviewed additions, 5,249 holds, 2,542 identity reviews, and 137 merge
candidates. The effective vocabulary contains 13,657 live Tags—13,195 live
reviewed identities, 461 generated Copyright/Series identities, and one
foundation record—with zero placeholder notes and 28,720 valid saved
relationships. Of 514 historical existence candidates, 113 now have explicit
case-by-case dispositions. The remaining 401 comprise 82 already-live
identities and 319 unshipped names; they stay open for later family review
rather than being bulk-added or silently retired.

## Footwear existence and retirement reassessment

The Footwear checkpoint resolves all 25 candidates left after `black knee
boots` received its earlier already-present outcome. Maintained pages mark 23
live broad labels as deprecated routers: fourteen type-unspecified colors plus
`cross-laced footwear`, `fur-trimmed footwear`, `platform footwear`, `pointy
footwear`, `toeless footwear`, `two-tone footwear`, `winged footwear`, `holding
footwear`, and `santa boots`. The pages direct annotation to exact visible
forms such as boots, shoes, sandals, or slippers rather than treating a router
as useful training vocabulary. Examples include
[black footwear](https://safebooru.donmai.us/wiki_pages/black_footwear),
[platform footwear](https://safebooru.donmai.us/wiki_pages/platform_footwear),
[holding footwear](https://safebooru.donmai.us/wiki_pages/holding_footwear), and
[santa boots](https://safebooru.donmai.us/wiki_pages/santa_boots).

Because those 23 records are already live, the audit marks them as retirement
candidates rather than `do_not_add`. They remain searchable and retain stable
IDs, exact raw-import compatibility, relationships, and provenance until the
recoverable removal workflow can preview and verify each lifecycle change. No
Tag is deleted by this checkpoint, and retired vocabulary will not be erased
from raw evidence or silently rewritten in Image Knowledge.

The maintained [spats](https://safebooru.donmai.us/wiki_pages/spats) index
aliases that wording to `bike shorts`, matching the existing reviewed Other
Name. The deprecated
[winged footwear](https://safebooru.donmai.us/wiki_pages/winged_footwear) page
explicitly enumerates `winged slippers` alongside exact boot, shoe, and sandal
forms. That visible slippers-specific construction becomes the sole canonical
addition. It specializes `slippers`; decorative wings do not establish
anatomical `wings`, `flying`, or the broad deprecated router.

Cumulative compilation is 13,291 decisions across 120 cohorts, with 2,080
reviewed additions, 5,250 holds, 2,542 identity reviews, and 137 merge
candidates. The effective vocabulary contains 13,658 live Tags—13,196 live
reviewed identities, 461 generated Copyright/Series identities, and one
foundation record—with zero placeholder notes and 28,721 valid saved
relationships. Of 514 historical existence candidates, 138 now have explicit
case-by-case dispositions. The remaining 376 comprise 59 already-live
identities and 317 unshipped names.

## Animal Ears existence reassessment

The Animal Ears checkpoint resolves the 25 candidates left after `fennec fox
ears`, `hedgehog ears`, `fiery ears`, and `wing ears` received earlier
outcomes. Maintained pages support three scoped accessories—[animal ear
helmet](https://safebooru.donmai.us/wiki_pages/animal_ear_helmet), [spiked ear
piercing](https://safebooru.donmai.us/wiki_pages/spiked_ear_piercing), and
[rabbit ear
headphones](https://safebooru.donmai.us/wiki_pages/rabbit_ear_headphones)—plus
eighteen exact species-like ear forms. `rabbit ear hairband` is already present
with its maintained aliases, note, Category, relation, and context holds from
the Hairband audit.

The species-like Tags specialize `animal ears` for browsing without
establishing the full subject species or a species-girl identity. Examples
include [sea slug
ears](https://safebooru.donmai.us/wiki_pages/sea_slug_ears), whose apparent ear
forms are technically rhinophore-like appendages; [donkey
ears](https://safebooru.donmai.us/wiki_pages/donkey_ears), which the maintained
page distinguishes from shorter horse ears; and [gazelle
ears](https://safebooru.donmai.us/wiki_pages/gazelle_ears), which owns `oryx
ears` as an Other Name. The maintained [pikachu
ears](https://safebooru.donmai.us/wiki_pages/pikachu_ears) identity is instead
a fake-ear or animal-hood design modeled on Pikachu's ears. It does not identify
the wearer as Pikachu or emit detached yellow and black color facts.

Two candidates remain unshipped. The current [small
ears](https://safebooru.donmai.us/wiki_pages/small_ears) index has neither a
maintained definition nor matching examples, and reduced size has no stable
baseline across human and animal ear types. This differs from the maintained
`large ears` outlier identity and would produce noisy training labels without
additional evidence. The maintained [komainu
ears](https://safebooru.donmai.us/wiki_pages/komainu_ears) page explicitly
deprecates that source-themed label and directs annotation to the visible `dog
ears` or `lion ears` form.

Cumulative compilation is 13,313 decisions across 121 cohorts, with 2,102
reviewed additions, 5,271 holds, 2,545 identity reviews, and 137 merge
candidates. The effective vocabulary contains 13,680 live Tags—13,218 live
reviewed identities, 461 generated Copyright/Series identities, and one
foundation record—with zero placeholder notes and 28,747 valid saved
relationships. Of 514 historical existence candidates, 163 now have explicit
case-by-case dispositions. The remaining 351 comprise 58 already-live
identities and 293 unshipped names.

## Panties existence reassessment

The Panties checkpoint resolves the complete 21-name existence queue against
maintained pages and the already-reviewed garment graph. Eight exact visual
identities become canonical Tags: [argyle
panties](https://safebooru.donmai.us/wiki_pages/argyle_panties), [bat ear
panties](https://safebooru.donmai.us/wiki_pages/bat_ear_panties), [denim
panties](https://safebooru.donmai.us/wiki_pages/denim_panties), [mask
panties](https://safebooru.donmai.us/wiki_pages/mask_panties), [panties under
panties](https://safebooru.donmai.us/wiki_pages/panties_under_panties),
[pinstripe panties](https://safebooru.donmai.us/wiki_pages/pinstripe_panties),
[rainbow panties](https://safebooru.donmai.us/wiki_pages/rainbow_panties), and
[rabbit ear
panties](https://safebooru.donmai.us/wiki_pages/rabbit_ear_panties).

Argyle and denim use reviewed Modifier Value compositions so the pattern or
material remains scoped to the garment. Pinstripe specializes `striped panties`;
rainbow specializes `multicolored panties` only when the visible colors follow
chromatic order. Bat- and rabbit-ear panties specialize the garment without
creating anatomical ear, wing, species, or costume facts. Mask panties means
mouth masks repurposed as underwear, the inverse of a panty mask, while panties
under panties entails at least two distinct visible pairs. These relationships
support browsing and recognition without turning each ingredient into detached
training data.

Maintained routing makes [panty](https://safebooru.donmai.us/wiki_pages/panty),
[panty cap](https://safebooru.donmai.us/wiki_pages/panty_cap), and [panty
hose](https://safebooru.donmai.us/wiki_pages/panty_hose) Other Names of
`panties`, `panties on head`, and `pantyhose`. Seven ambiguous or deprecated
labels remain unshipped: beige, lavender, and silver panties route to an exact
visible supported color; `panties on face`, `panty cutout`, and `string bikini
panties` route to exact interaction, opening, or garment identities; and `panty
slip` has no maintained stable visual meaning. Ownership-ambiguous `hand down
panties` and deprecated `hand in panties` are recoverable retirement candidates
in favor of `hand in own panties` or `hand in another's panties`. The maintained
[panties removed](https://safebooru.donmai.us/wiki_pages/panties_removed)
redirect agrees with the already-approved recoverable merge into `unworn
panties`.

Cumulative compilation is 13,321 decisions across 122 cohorts, with 2,110
reviewed additions, 5,279 holds, 2,549 identity reviews, and 137 merge
candidates. The effective vocabulary contains 13,688 live Tags—13,226 live
reviewed identities, 461 generated Copyright/Series identities, and one
foundation record—with zero placeholder notes and 28,760 valid saved
relationships. Of 514 historical existence candidates, 184 now have explicit
case-by-case dispositions. The remaining 330 comprise 56 already-live
identities and 274 unshipped names.

## Explicit Civitai model lookup

Civitai is appropriate as a separate optional evidence lookup. Its model endpoints expose model tags, model type, mature-content state, versions, base models, trained/trigger words, creator identity, and license or usage fields. `SRC-01` accepts only a user-entered model/version ID or URL, or a deliberately selected local model hash. Useful applications include:

- associating trigger words with a model or LoRA version without treating them as ordinary visual tags;
- enriching generator-neutral model/version references and compatibility information;
- contributing content-sensitivity evidence; and
- explaining whether an explicitly identified local resource matches a dated public record.

Civitai data is not a semantic authority. Model titles, trigger words, descriptions, and user tags may be misspelled, promotional, generator-specific, or ambiguous. Lookup evidence must retain the Civitai model/version ID, fetch time, source URL, response/schema identity, and confidence; it must pass through canonical/alias resolution and review before changing reusable knowledge. Network use is opt-in, cached, rate-limited, cancellable, and safe-content-aware. The lookup never uploads images, Image Knowledge, prompts, library paths, filenames, telemetry, or an unconfirmed hash and never derives a request from a Local Only library.

An embedded Civitai marketplace, broad search, image browser, image downloader, and model downloader are reviewed but not planned. Users browse the complete provider in their browser; separately obtained resources return through existing model setup or **Add Images...** review. A generic multi-provider framework is likewise not planned until a distinct second provider demonstrates the need for one.

Sources: [Civitai REST API reference](https://github.com/civitai/civitai/wiki/REST-API-Reference), [Danbooru tag help](https://safebooru.donmai.us/wiki_pages/help%3Atags), official Danbooru group references for [verbs and gerunds](https://safebooru.donmai.us/wiki_pages/tag_group%3Averbs_and_gerunds), [locations](https://safebooru.donmai.us/wiki_pages/tag_group%3Alocations), [food tags](https://safebooru.donmai.us/wiki_pages/tag_group%3Afood_tags), [prints](https://safebooru.donmai.us/wiki_pages/tag_group%3Aprints), and [patterns](https://safebooru.donmai.us/wiki_pages/tag_group%3Apatterns), the maintained [animal print](https://safebooru.donmai.us/wiki_pages/animal_print), [pinstripe pattern](https://safebooru.donmai.us/wiki_pages/pinstripe_pattern), [jacket](https://safebooru.donmai.us/wiki_pages/jacket), and [jacket on shoulders](https://safebooru.donmai.us/wiki_pages/jacket_on_shoulders) definitions, the [licensed 2026 wiki dataset](https://huggingface.co/datasets/kierarkia/danbooru-wiki-2026), and the [SmilingWolf WD tagger v3 repository](https://huggingface.co/SmilingWolf/wd-swinv2-tagger-v3). See [third-party notices](../THIRD_PARTY_NOTICES.md).


### 2026-09-09 retirement correction

The maintainer's Asian Tag report prompted a review of all 60 retired concepts
(63 stored IDs, including three compatibility spellings). The
[reviewed correction cohort](../tools/tag-semantic-audits/km04_semantic_retirement_correction_20260909.json)
restores 43 useful broad, combined, or context-confirmed meanings and records
why 17 ambiguous or duplicate concepts remain retired. This supersedes the
active-removal outcome of the earlier Species and existence reviews while
retaining their original decisions as evidence. The 101 merge-donor IDs remain
unchanged. A broader fact need not choose an unknown subtype, and training
selection does not define what Image Knowledge may retain.

Asian and Egyptian now use Subject Background and require explicit context;
no appearance, nationality, anatomy, costume, or source inference is added.
Human, spirit, kemonomimi and the reviewed fictional group identities remain
available without manufacturing visible traits. Broad footwear, garment
construction, layering, actions and visual effects retain their independently
useful meanings. Greek clothes remains distinct from ancient Greek clothes;
its obsolete compatibility-only restriction is removed. Eleven exact consumer
policies retain confirmation and conditional projection boundaries.

Shipped restoration removes only the reviewed default tombstones and stale
retirement guidance. Existing personal removals are preserved; Removed
Vocabulary / Restore Selected uses the corrected complete records through the
existing backed-up, verified recovery workflow. No working library, Image
Knowledge, metadata or raw evidence is inspected or rewritten by this review.

Verification: 139 focused semantic, consumer-policy, default-sync and recovery
tests pass, including explicit restoration when a shipped default is active.
Semantic and relationship compiler checks pass. The generated-diff proof
preserves every prior provenance row, all 101 merge donors and all existing
relationships; additions are two existing aliases and one reviewed compound
entailment. Documentation and whitespace checks pass. The effective-vocabulary
audit still reports the pre-existing missing source-accounting entry for
`black rock shooter outfit`, reproduced against pre-change commit `d6607286`.
No additional manual behavior gate is needed for this bounded correction.
