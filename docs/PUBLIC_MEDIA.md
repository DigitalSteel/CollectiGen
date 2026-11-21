# Public documentation media

This is the versioned public-media contract for `DOC-01`. The retained
v0.96.0-alpha.1 workflow screenshots use the complete synthetic Qt visual matrix.
The v0.100.0-alpha.1 About image uses a fresh targeted synthetic capture to match
the current application version.
No user library, Local Only image,
caption, tag, generator payload,
username, credential, or real machine-owned image was used.

## Included assets

| Asset | Purpose | Theme |
| --- | --- | --- |
| `media/v0.96.0-alpha.1/ingest-workflow.png` | Explain evidence, optional local AI, review states, and preparation scope in Ingest. | Light |
| `media/v0.96.0-alpha.1/dataset-training.png` | Show a selected synthetic image's exact training-profile projection decisions. | Dark |
| `media/v0.96.0-alpha.1/dataset-dark.png` | Demonstrate dark-theme parity and labelled Image Knowledge, Training TXT, and Metadata health. | Dark |
| `media/v0.100.0-alpha.1/about-dark.png` | Record the current version-matched identity, schema versions, license summary, and optional-model disclosures. | Dark |

Every Markdown use of these images supplies useful alt text and a separate
caption where context benefits from it. Canonical alt text, captions, dimensions,
SHA-256 values, source-view names, theme, synthetic-fixture status, and license
are recorded in their versioned manifests:
[`retained v0.96 workflow media`](media/v0.96.0-alpha.1/media.json) and [`current candidate About media`](media/v0.100.0-alpha.1/media.json). The retained workflow images document their own v0.96 candidate; they are not evidence that a v0.100 package has been built.
The v0.98.0-alpha.1 About artifact remains retained with its original manifest as
historical evidence. It is not the current candidate image and does not make a
v0.100.0-alpha.1 distributable available.

## Privacy and content-safety review

The selected Ingest and Dataset cards use simple generated color fields and
synthetic names. They contain no human or sensitive pixels. The About dialog has
no image-library context. Views containing absolute development paths, transient
test-user paths, stale application versions, private evidence, or unexplained
redaction-like presentation are excluded even when their underlying fixture is
synthetic.

Both light and dark application themes are represented. The visual matrix also
checks color-blind and high-contrast states, but this small public set does not
duplicate every test view. Text labels, borders, and status copy remain the
meaningful indicators; the captions do not infer state from color alone.

## Rebuild and verification

For a justified complete public-media refresh or final release gate, use the
development interpreter from the repository root:

```powershell
$visualRun = "logs\qt_ui_visuals\v0.100.0-alpha.1-full-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
.\.venv\Scripts\python.exe qt_visual_test.py --full --output $visualRun
.\.venv\Scripts\python.exe tools\Build-PublicMedia.py --source-root $visualRun
```

The first command creates an isolated synthetic user-data/cache boundary and
must finish with a passing full report and zero layout issues. The second command
selects the reviewed views, decodes and re-encodes each PNG without textual,
EXIF, ICC, or other ancillary metadata, verifies the result is metadata-free,
and writes the versioned manifest.

When only the version text in About changed, regenerate and build only that
view:

```powershell
$visualRun = "logs\qt_ui_visuals\v0.100.0-alpha.1-public-about-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
.\.venv\Scripts\python.exe qt_visual_test.py --public-about --output $visualRun
.\.venv\Scripts\python.exe tools\Build-PublicMedia.py --source-root $visualRun --asset about-dark.png
```

Choose a new output directory for every run; the visual runner refuses to
overwrite an existing run. The targeted report must be passing, synthetic, privacy-safe, contain no layout
issues, and declare exactly the requested source screens with no unrelated or
missing captures. It must also match the current application version, relevant
source fingerprint, and visual-runner hash while recording the Git revision. A
partial build preserves every unchanged asset and carries
its prior report provenance forward while recording the new report on each
regenerated asset. Full reports remain valid when a complete refresh is
actually warranted.

After any UI, brand, wording, layout, or theme change that can affect a
published view, regenerate only the affected views into the appropriate
application-version directory, inspect every regenerated image, update its alt
text/caption when meaning changed, update the public-source allowlist, and rerun
the focused documentation/privacy checks. Vocabulary, reviewed defaults,
relationships, and other data-only changes require no visual run. A version-
string-only change requires at most the targeted About/version capture above;
do not run the seven-page or full visual matrix, or copy unrelated unchanged
screenshots, solely because the application version advanced. Do not overwrite
an older version's media to make it resemble a later release.

The screenshots and original CollectiGen documentation are licensed under
CC-BY-SA-4.0. The application logo shown inside About follows the project scope
recorded in [Brand identity](BRAND_IDENTITY.md) and [License scopes](../LICENSES.md).
