# Standalone root integrity verifier

SUITE-06D2A admits the existing `tools/verify_encyclopedia_root_release.py`
and `tests/test_encyclopedia_root_release_verification.py` into the accepted
component source cohort. It adds no new verifier or application capability.
The public 0.2.2 release already listed a dedicated root-verifier source asset;
that metadata establishes prior publication, not byte equality with this cohort.
The admitted helper/test are pinned by the stock `public-source.json` inventory.

Run the helper's `--help` for its required explicit local paths and expected
version, channel, basename and public trust SHA-256. There is no network fetch,
default trust selection, signing, application launch, installation or activation.
Inputs must be ordinary, unredirected local files. Output and report locations
must be fresh; retain a held report and any partial extraction as failure evidence.
Use only material authorized for inspection; this tool grants no private-data
access authority.

The helper reuses `release_contract` for signed root metadata and artifact
verification, the stock frozen payload policy and component staging extraction,
and exact inventory/directory readback. It checks Windows x64 PE headers
statically; it never loads executable code. Reader metadata and mutable data,
model/database files, aliases, unsafe paths and unexpected archive members are
refused. Main-application portable-package admission and Reader admission retain
their independent stricter contracts.

`ROOT_INTEGRITY_VERIFIED` always has `execution_qualified=false`. It proves
the selected bytes' bounded integrity only. It establishes neither native
startup/health nor a safe root/Reader rollback pair. A source revert restores
the prior code cohort; it must never restore user catalog or Data bytes.

The focused test module uses inert synthetic PE/archive bytes and the existing
disposable test-only signature fixture. Those signatures are not release signing.
Source admission does not qualify a real binary, packaged Undo, migration or
recovery. The helper and tests remain under the repository LICENSE, with no new
bundled dependency or notice obligation.

SUITE-06D2D's [standalone rollback-pair plan](STANDALONE_ROLLBACK_PAIR_PLAN.md)
binds the exact historical root/Reader candidates and missing archive custody.
Static acquisition/readback is D2D1; contained original-entry/schema-7 evaluation
is D2D2. The verifier's successful integrity report never grants either native
qualification or usable code/data rollback. Current Manager exclusions remain.

D2D1 subsequently acquired the explicitly approved Root 0.2.2/Reader 0.3.1
archives and root sidecar. The actual root verifier and Reader static readback
pass; [pinned custody results](patches/SUITE-06D2D1-static-custody.json) retain exact
images/inventories and synthetic refusal/recovery evidence. Both remain
execution_qualified=false. Native entry/profile containment and schema-7 pair
safety stay under D2D2; no acquired executable was launched or installed.
