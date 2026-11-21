# SUITE-06D2B2T: producer timezone-source admission

Plan complete, 2026-10-26 America/New_York. Actual timezone admission remains
held. No wheel was downloaded, extracted or installed, and no environment was
created. This plan preserves exact release-date identity using the existing
producer and stock Python timezone support, with separate environment/recovery
custody from the admitted build toolchain.

## Reuse and observed blocker

Accepted public ae0950ea0393fc71ef4498682f1f9422fa6289b1 already routes
tools/build_component_package.py through
core/component_release_identity.py::validate_producer_source_identity.
That owner uses datetime.astimezone with builtin UTC or stock ZoneInfo for IANA
names; it refuses unavailable data. Keep this behavior and its exact literal
source/module/history/notes agreement. Do not add an offset table, registry-name
mapping, fallback to UTC, source-date relabeling or custom timezone adapter.

The admitted D2C1 Python 3.14.7 runtime reports TZPATH=[], no installed tzdata,
and ZoneInfoNotFoundError for America/New_York. No tzdata wheel exists in the
one known acquisition wheelhouse checked; no broader user cache was inspected.
The earlier project-runtime absence is therefore also a current blocker for the
selected native runtime. The stock [Python 3.14 timezone contract](https://docs.python.org/3.14/library/zoneinfo.html#data-sources)
uses the first-party tzdata package when system IANA data is unavailable.

## Exact prospective acquisition

[PyPI release metadata](https://pypi.org/project/tzdata/2026.5/) identifies this
non-yanked universal wheel, compatible with Python >=2, no declared dependencies:

- tzdata-2026.5-py2.py3-none-any.whl, 347996 bytes, Apache-2.0 metadata.
- SHA256 b683bd1b6659ddcd810ff02ad09ba821d4bf1065072805063eb35c49617905ac.
- Exact HTTPS URL, metadata response fields and local observations are frozen in
  [the input receipt](patches/SUITE-06D2B2T-plan.json).
- Prospective cache:
  D:\CollectiGen-Dev\.tmp\suite06d2b2t-plan-20261026\wheel-cache\tzdata-2026.5-py2.py3-none-any.whl.

Metadata is not acquired-wheel or license-content proof. After separate authority,
use the existing bounded HTTPS download path: exact URL/HTTPS host, refuse
unexpected redirects, enforce the exact byte limit, save a partial file, verify
length/hash before atomic cache admission. Inspect bounded ZIP paths, METADATA,
WHEEL, licenses and tzdata version/IANA_VERSION before installation. Preserve all
failure evidence; never execute an unverified wheel or silently select another
version. Do not infer that package version 2026.5 equals an IANA release name.

## Selected producer runtime and installation boundary

Use a **fresh separate producer venv**, copied from the admitted native 3.14.7
interpreter; its launcher must match the D2C1 declared byte/hash identity:
D:\CollectiGen-Dev\.tmp\release-work\encyclopedia-producer-b2t1-20261026-1\venv.
This target is absent at planning. The accepted producer/signature owners use
stdlib services; no freezer/Qt packages are needed for date admission. Smoke the
accepted producer import in this runtime before treating the full producer path
as executable. If another dependency is exposed, hold and identify it; no implicit
acquisition. Do not add tzdata to the ten-distribution D2C1 build environment,
the retained native environment or the project environment.

After separately authorized acquisition/create/install, reuse D2C1's stock path:

```text
<admitted-native-python> -I -B -m venv --copies --without-pip <fresh-producer-venv>
<project-python> -I -B -m pip --isolated --python <producer-python> install --no-index --only-binary=:all: --require-hashes --no-deps --no-cache-dir --no-compile --disable-pip-version-check -r <exact-local-file-URL-and-SHA256-lock>
```

The lock contains only the pinned tzdata wheel, written as exact UTF-8 LF bytes.
Pin the external driver and stock pip sources before/after. Set TEMP/TMP to an
owned scratch subdirectory outside the environment to avoid repeating the prior
sandbox temporary-cleanup ambiguity. Refuse existing/redirected/outside targets,
changed wheel/lock/interpreter, unexpected packages or package origins. Use only
the selected producer executable with -I/-B and a pinned explicit accepted source
path. Require stock TZPATH=[] so resolution comes from the pinned installed
tzdata resource, not ambient data; hold unexpected timezone paths rather than
changing global search configuration. Record tzdata package origin, version,
IANA_VERSION and exact America/New_York resource SHA256.

## Frozen implementation acceptance: B2T1

1. Verify exact acquisition bytes, wheel metadata/license/paths and one-package
   dependency closure; retain the API-metadata versus actual-wheel comparison.
2. Verify producer launcher/prefix/base/version/bitness, one exact installed
   distribution and pip check; import accepted stock producer and identity owner.
3. In that executable, test America/New_York winter/summer dates, March 8 spring
   transition and November 1 autumn fold in 2026, including both sides and both
   fold values. Record actual offsets and local timestamps against independently
   reviewed pinned IANA rules. UTC-to-local conversion must handle transitions;
   no hardcoded offset replaces ZoneInfo.
4. Exercise the actual source-identity validator with synthetic matching literal
   source/module/history/notes, positive local-date and UTC/local-midnight boundary
   cases. Refuse wrong day, naive stamp, unavailable zone and mismatched identity;
   keep UTC legacy behavior. Preserve failed evidence and hold before producer
   output on a date/admission mismatch. No real release or signing is exercised.
5. Verify D2C1, retained and project scoped before/after pins; scoped cleanup must
   remove only a synthetic owned target, preserve siblings and refuse wrong,
   redirected or unowned targets. Retain the real qualified producer venv.

This is runtime/date admission, not a freezer gate or public release. No app
version, source identity, production profile, installed artifact, signing key,
root/Reader rollback pair or release date is selected/changed by this plan.
Fourteen final source pins and other production/native/package gates remain open.
Parent C remains NOT_ADMITTED. Next narrow child SUITE-06D2B2T1 requires explicit
authority for this one wheel download and fresh producer environment installation.

## B2T1 execution checkpoint — 2026-10-26 America/New_York

The human subsequently approved the exact one-wheel download and isolated
installation. [Pinned execution receipt](patches/SUITE-06D2B2T1-producer-admission.json)
supersedes the pending-execution statements above as historical planning state.
The 347996-byte wheel matched its frozen SHA256. ZIP paths, sizes, metadata,
dependency absence and Apache license text passed inspection. Its package version
is 2026.5 and its actual IANA_VERSION is 2026e; neither was inferred from the other.
The installed America/New_York TZif resource matches the acquired wheel's SHA256
d7f2206b3a45989fc9ad63d558922532fa7352280d5f87176bf1db79cb1d1fa9.

The named fresh producer environment now contains exactly tzdata 2026.5, with the
declared native interpreter and package origin inside that target. Stock producer
import and pip check pass. TZPATH remains empty, so stock ZoneInfo resolves from
the pinned package. Pinned tzdata.zi rules were reviewed independently of the
conversion results: New York's final -5/u rule and the March Su>=8 and November
Su>=1 transitions justify the twelve frozen 2026 winter/summer, jump/fold and
midnight vectors. All twelve pass through the actual identity validator; both
explicit fold assignments pass. Six bad-date/naive/unknown-zone/module/history/
notes cases refuse. A separate -S subprocess proves missing-data refusal and
builtin UTC success without altering the installed package.

Ten preflight/failure-stop refusals, five recovery refusals and synthetic owned
cleanup pass; siblings survive and the real producer environment is retained.
Scoped inventories match for retained native (29 files), project (439 files) and
admitted build toolchain (42 files). Coverage is interpreter/config, distribution
metadata/RECORD/INSTALLER/direct_url and project pip sources, not all package bytes
or bytecode. Owned TEMP/TMP scratch was used and pip emitted no cleanup warnings.
The synthetic junction was removed after the checks; its destination survives.

Evidence is retained under .tmp/suite06d2b2t1-approved. This admits the isolated
runtime and synthetic date-validation boundary. It does not qualify the full
signed-baseline-to-archive producer route, actual release date/profile selection,
signing, freezer/build, product native/UI/package, deployment or rollback pairs.
C remains NOT_ADMITTED. Next narrow planning step is SUITE-06D2D's original-root/
Reader artifact and code/data rollback-pair contract; this approval grants no
additional archive downloads or installations.
