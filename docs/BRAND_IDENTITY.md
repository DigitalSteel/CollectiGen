# CollectiGen visual identity

This is the implementation and usage contract for roadmap item `BRAND-01` in
[`ROADMAP.md`](ROADMAP.md). Roadmap status and priority remain canonical there.

## Approved direction

The product owner approved the **Facet Loop / Gallery Loom hybrid A** direction
on 2026-08-02. Four broad segments form a tall rounded collection loop around a
portrait-shaped opening. Crisp white diagonal joins separate the independently
curved ribbons while preserving an interwoven workflow rather than four isolated
tiles. One outward-released diamond represents generation and a verified result
returning to the library. Restrained blue
tonal transitions are part of the approved primary appearance. The symbol may be paired with the
live-text name **CollectiGen** and approved tagline **Collect. Identify.
Organize. Generate.**; neither is baked into small icon artwork.

## Canonical assets and palette

- `assets/brand/collectigen-mark.svg` is the editable master for light and
  neutral backgrounds, using restrained transitions from deep navy `#062D7C`
  through accessible blue to bright blue `#08A1E9`.
- `assets/brand/collectigen-mark-dark.svg` uses light-blue transitions from
  `#70C7FF` through `#F4F8FF` on dark backgrounds while preserving the exact
  geometry.
- `assets/brand/collectigen-mark-monochrome.svg` is the one-color fallback in
  `#0B4F8A`; consumers may recolor the complete silhouette when required.
- Generated transparent PNGs and `collectigen.ico` are derived artifacts, never
  independent masters. Run
  `.\.venv\Scripts\python.exe tools\Build-BrandAssets.py` to rebuild them and
  add `--check` for non-mutating verification.

Keep clear space of at least one released-diamond width around the mark. Do not
stretch, rotate, replace the approved tonal transitions, add shadows, remove or
widen the white diagonal seams, flatten the ribbon curves, rearrange segments,
recolor only one segment outside these
variants, place imagery inside the opening, or combine it with an unapproved
slogan. Use live text for the name and tagline so typography
remains accessible, translatable where appropriate, and crisp.

## Application and release use

The primary ICO identifies the Qt application window, taskbar, and Alt-Tab
surface. About uses the primary transparent raster at 112 logical pixels with
smooth aspect-preserving scaling in both light and dark themes; the pale
dark-background variant remains available for contexts where the primary mark
cannot retain sufficient contrast. This does not replace the functional **Tag
Manager** workspace label. The portable package includes the
canonical asset directory plus `CollectiGen.ico`; there is currently no
installer or standalone executable resource to patch. README and future public
media use the SVG with meaningful alt text. High-contrast presentation must
retain a text label and may use the monochrome variant rather than relying on
color alone.

The provenance and trademark boundary are recorded beside the source in
[`assets/brand/README.md`](../assets/brand/README.md). No publication, account,
domain, or release action is authorized by this asset integration.
