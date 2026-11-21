# Qualified source inventory reconciliation

REL-02P1AR, 2026-11-05: metadata-only correction on the retained public source
branch. [Exact assessment and readback](patches/REL-02P1AR-source-inventory.json)
record the source, artifact and remaining publication-document identities.

Product fit: keep source inventories truthful for review and reproduction, using
the existing exporter schema and verifier without changing application behavior,
user data, resource choices, installed software or recovery authority.

## Frozen boundary and result

The parent public commit is
`53820205e7d8e0f72471fb57eae7bfbafe02f062`. The retained canonical verifier
reported 60 unlisted files and 19 hash/size mismatches. This is a source-branch
inventory finding, not a defect claim against immutable historical packages.

Targeted comparison with the already-qualified Organizer 0.4.23 application-source
asset, SHA-256
`d10953189b42cb5094ba4467f26f627c4bac85be17f67b8a3a96e8ee39b9fca2`,
proves 44 affected files match the published asset byte-for-byte. Only those
records were corrected: 26 missing rows and 18 stale hash/size rows. The source
file count increases by 26. All other manifest metadata remains unchanged.

Public commit `acc6b7fa4a9cb7a7853c12f65f8b1945063fcd64` changes only
`public-source.json`; application, test, documentation and reviewed-default bytes
are unchanged. The exact metadata inverse, canonical inventory and privacy checks
pass for the frozen correction. GitHub parent and file-blob readback match. No
Actions runs or status checks are present; CI is absent, not passed.

The canonical inventory now reports exactly 35 retained findings. The privacy
scan reports zero. No runtime test campaign was repeated for this metadata-only
change. The parent commit and original manifest provide an ordinary one-file
revert; no deployment or user-state recovery is needed.

## Remaining publication-document boundary: REL-02P1AR1

The remaining 34 missing entries are paired source/runtime release notes for
Organizer 0.4.7 through 0.4.23. The one mismatch is the repository landing README:
it intentionally describes the suite, while the source asset carries the
component's distributed startup README. Do not replace either with the other.
Absence from that application-source asset does not invalidate a published release
document; its publication owner supplies a different provenance join.

Ready bounded child, dependent on the completed AR classification: resolve those
35 exact publication documents against their existing public Git/release producer
and readback records, then correct only their inventory rows if the joins match.
Preserve the landing page, startup distinctions, qualification limits and immutable
historical notes. No link/body rewrite, new module, application version or binary
is included. Missing or contradictory joins remain explicit item-specific holds;
do not admit them by hashing an arbitrary working tree.

Single primary owner. Reuse `tools/public_source.py` verification and the existing
publication-document inventory mechanism. Freeze the exact document pins before
metadata edits. Final checks: exact 35-row inventory/count delta and inverse;
zero canonical inventory/privacy findings for the candidate if all joins resolve;
unchanged document/runtime bytes; exact public parent/file readback and applicable
CI. If a document really needs correction, record a separate scoped outcome before
editing its content. Source metadata has no standalone runtime delivery route;
actual consuming-host packages remain with REL-02P1 and their original gates.

This work does not resolve SUITE-10B's immutable-export/owned-helper admission,
native or private-source ownership, C3A, Root or Reader holds. It publishes no
module version or downloadable update and does not certify the whole suite.

## REL-02P1AR1 completion — 2026-11-05

[Exact publication evidence](patches/REL-02P1AR1-publication-inventory.json) resolves
all35remaining records. Seventeen runtime notes equal the published release bodies
under LF/final-newline normalization;their17source notices are exact producer blobs
from the same published release target commits. The landing README matches an
anonymous HTTP200 readback of the current default branch and its producer blob.

Public9f880ef2 changes only inventory metadata:35file records and34entries in
publication_document_paths. The application source count stays unchanged because
these are publication documents. All other manifest fields,source,document,default
and runtime bytes remain exact. Canonical inventory/privacy findings are0;the
metadata inverse,GitHub parent/blob readback and unchanged-byte checks pass. CI
has no runs/statuses,not a passing campaign. Original manifest/parent remain the
one-file rollback. No runtime checks or previous link/asset campaigns were rerun.

This closes AR1 metadata scope only. It creates no version,binary or installation
and does not replace actual host/signing/package/native/suite acceptance or the
SUITE-10B/private/C3A/Root/Reader boundaries. Return to the canonical independent
queue;inspect TRN-13A dependencies before selecting pure local source work,without
remote-worker execution or reopening unchanged metadata/native checks.
