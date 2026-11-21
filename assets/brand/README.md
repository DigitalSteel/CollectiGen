# CollectiGen brand assets

Roadmap owner: [`BRAND-01`](../../docs/ROADMAP.md).

The product owner approved the **Facet Loop / Gallery Loom hybrid A** direction
on 2026-08-02. The mark depicts a structured collection loop around a tall
image-shaped opening, with one outward-released diamond representing a new
reusable result. Its four independently curved ribbons, crisp white diagonal
separators, and restrained blue tonal transitions preserve the approved
concept's connected, woven appearance. It intentionally
avoids a camera, robot, brain, magic wand, literal
Tag, content-sensitive imagery, or third-party mark.

Concept exploration used OpenAI image generation without third-party input
images. The approved concept's actual silhouette and proportions were used as a
direct visual tracing reference, then reduced to deliberately editable Bézier
ribbon paths and deterministic SVG gradients authored specifically for
CollectiGen. No raster is embedded in the master asset and the generated concept
image is not distributed. No external logo, icon library, or stock artwork was
incorporated.

`collectigen-mark.svg` is the editable primary source. The dark-background and
monochrome SVGs retain identical geometry. `Build-BrandAssets.py` renders the
checked-in transparent PNG sizes, creates the multi-frame Windows ICO, strips
incidental authoring metadata by rebuilding every raster, and records hashes in
`assets.json`.

Original scripts remain under AGPL-3.0-or-later and original documentation
under CC-BY-SA-4.0 as described in [`LICENSES.md`](../../LICENSES.md). The
CollectiGen name and mark retain the trademark reservation stated there;
distribution of these files with the application does not grant broader rights
to imply endorsement or source identity.
