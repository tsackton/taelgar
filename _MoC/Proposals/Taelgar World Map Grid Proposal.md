---
tags: [meta, status/check/ai]
---
# Taelgar World Map Grid Proposal

> [!info] Design proposal · 2 December 2026
> Decide which grid defines a Taelgar world-map address and how to recover existing locators. The weather review can continue at its intended regional scale. For new point-specific weather work in the meantime, use native MapV4 X/Y where the location is known.

## The problem

Photoshop and Taelgarverse Core give the same world-hex address to different pieces of terrain. The October map rebuild called for regular flat-topped hexes 40 native pixels high, a scale of 0.6 miles per native pixel, and continuity with existing vault addresses. The Photoshop grid has slightly narrower columns than mathematically regular hexes of that height. Core kept the regular geometry and reused the Photoshop numbering. The implementation notes explicitly accepted the drift. The compatibility problem comes from accepting the same unqualified locator in both grids. [Original map specification](https://github.com/msackton/taelgarverse-core/blob/aa7036af70d229fc18cbec5a0bb887a56c354061/docs/taelgar-map-baseline-spec.md#L112-L129) · [Implemented design](https://github.com/msackton/taelgarverse-core/blob/89acad1f0911aa04f04889c3af3f13c89738e7cd/docs/map-baseline-progress.md#L152-L170)

The saved MapV4 `hex-grid/hex-grid` layer repeats every 207 pixels across six columns and every 160 pixels down four rows. The regular grid spans about 207.85 pixels across the same six columns. The difference accumulates eastward. The saved Photoshop grid-line mask matches a repeat of its native 207 × 160 tile across the entire 14,400 × 14,400 master. This gives us a compact exact source for the lines. Cell lookup still needs to be registered against the printed numbering. [Core grid calculation](https://github.com/msackton/taelgarverse-core/blob/89acad1f0911aa04f04889c3af3f13c89738e7cd/src/map-core.mjs#L9-L12)

In the weather review, [[Haldrenn]] (`12.11.C24`) and [[Cleenseau]] (`12.10 I.14`) exposed the mismatch. Their Core-derived sample points were about 16 and 15 miles east of the same-address Photoshop cell centers, respectively. Both Gazetteer values appear in Git before the October rebuild. These checks establish a difference in resolution for two locators. They leave the intended exact town coordinates and the scale of the vault-wide problem open.

## What should agree

A world address should identify the same area when read in Photoshop, stored in the Gazetteer, clicked or copied in Obsidian or on the website, passed to the exporter, or resolved by the climate helper. Cropping and zooming change the view. The underlying native coordinates stay attached to the terrain. A grid toggle that looks right while copy, crop, or lookup still use another grid would leave the problem in daily use.

Use native Photoshop X/Y as the underlying frame for exact points. Core already saves `mapLocation.x` and `mapLocation.y` when a town is pinned. Its hex label is derived from those values. The ruler uses pixel coordinates and the map scale. A locator by itself identifies an area. Its center can be useful for sampling that area, while placing a town or river source precisely requires more evidence. [Town placement](https://github.com/msackton/taelgarverse-core/blob/89acad1f0911aa04f04889c3af3f13c89738e7cd/src/map-location.mjs#L8-L21) · [Measurement configuration](https://github.com/msackton/taelgarverse-core/blob/89acad1f0911aa04f04889c3af3f13c89738e7cd/src/map-core.mjs#L135-L144)

## Possible vault errors

[[Metadata Specification#Map Metadata Specification|Map metadata]] allows a `map: world` locator for a settlement or other feature and separate endpoint entries for roads and waterways. It has no field for which grid supplied the locator. A valid-looking value can therefore have two plausible positions. Git dates can narrow the possibilities. A value entered after the Core rebuild could still have been read from Photoshop.

| Record | Possible effect | Evidence for recovery |
| --- | --- | --- |
| Gazetteer settlement, crossing, or other point with only a world hex | The intended cell can be correct on one map and put the feature on different terrain in a tool. | A labeled source map, the locator’s edit history, or a confirmed position on the master. |
| Road endpoints and river sources and outlets | Endpoints can shift across a bank, coast, or divide. Two endpoints in the same note may have different provenance. | Trace the named course and each endpoint independently. Retain blanks and record uncertain endpoints for review. |
| Native X/Y with a cached or copied hex label | The stored point is recoverable. An address copied to another note or used on its own can resolve elsewhere. | Use the saved X/Y and find any independent uses of the old label. |
| Hex-only crops, fine slash addresses, and coordinates in prose or handouts | A crop may show a different extent, and a copied reference can silently acquire a new meaning. | Check the generating tool, source map or crop, and the original use. Keep historical quotations searchable with their original wording. |

A locator can also be wrong in both grids because it was transcribed incorrectly or placed on the wrong feature. Where the two interpretations fail to fit the source, review the feature instead of assuming the grid change explains the discrepancy. The two weather examples are enough to motivate a focused audit. The number of affected records is unknown.

## Options and tradeoffs

| Option | Benefits | Costs and decisions |
| --- | --- | --- |
| **Use Photoshop’s coarse grid in Core.** Make the current MapV4 grid authoritative for blocks and 24-mile hexes. | Established Photoshop addresses keep their meaning. Native map artwork and saved pixel positions provide the common frame. | Core needs a calibrated lookup for the drawn cells, including edge ownership and crop bounds. Steps to neighboring cells vary slightly in measured distance. Core-generated hex-only references need a compatibility pass. |
| **Use Core’s regular grid in Photoshop.** Replace Photoshop’s grid overlay and labels with a registered export of Core’s geometry. | Keeps regular cells, simple geometric formulas, and the current Core hierarchy. Both tools can show the same generated grid. | Every address taken from the old drawn grid needs conversion or provenance. Existing labeled maps and handouts would need to be regenerated or identified as historical sources. |
| **Use two explicitly identified readers during the transition.** Choose one world grid for new work and retain the other reader for converting older records. | Lets us inspect each value in its original grid and convert it through native X/Y without moving a verified point. | Requires identifying the source of each affected value. Ambiguous input needs a review path. The compatibility reader serves historical material, with one authoritative grid for new addresses. |

The proposed starting point is Photoshop for the coarse grid, with generated finer zoom levels where they help. The current hierarchy provides four levels of slash addresses down to roughly half a mile. Its seven children have logical parents and can cross the parent outline. One option is to make a fine address’s prefix match the Photoshop cell containing the point, then define the finer cells within that footprint. Another is to keep the existing slash grid readable as a versioned historical format and offer X/Y for precise placement while a new subdivision model is worked out. Either decision needs examples near cell edges and an explicit policy for already-copied slash addresses. [Subdivision behavior](https://github.com/msackton/taelgarverse-core/blob/89acad1f0911aa04f04889c3af3f13c89738e7cd/docs/map-baseline-progress.md#L172-L209)

## Pilot and migration cost

1. **Verify the map first.** Use the native grid mask and label layer to calibrate block and cell lookup. Build fixtures from Photoshop at widely separated points, tile seams, cell edges and corners, and the boundary of a regional crop.
2. **Agree on the coordinate contract.** Use the same calibrated mapping in the viewer, Python exporter, and climate helper. Check pixel-to-address lookup, address-to-cell geometry, selection outlines, copied addresses, and crop coverage against the Photoshop fixtures. Define a shared rule for points on a boundary.
3. **Pilot a read-only vault audit.** Start with Haldrenn, Cleenseau, a river with both endpoints recorded, a road, and a Core-generated crop or copied slash locator if one can be found. Record the original value, both candidate locations, the evidence for the intended location, and the proposed action. Use Git history to support provenance checks and the master or documented maps to confirm geography.
4. **Review the migration separately.** Convert entries with known provenance through native pixels. Retain source values and precision where needed, show ambiguous entries for review, and check cross-references before changing the default used by shared tools. If an older source identifies only an area, retain that precision in the migrated record.

A Photoshop-matched visual overlay is a small first step. The exporter already supports extracting a single layer. A rough estimate for the shared coarse-grid conversion and tests is one to three development days, subject to a pilot. The fine-grid decision, vault audit, manual review of ambiguous placements, and rollout are additional work. The number and provenance of hex-only records will determine most of the migration cost. [Single-layer export](https://github.com/msackton/taelgarverse-core/blob/89acad1f0911aa04f04889c3af3f13c89738e7cd/docs/map-baseline-progress.md#L41-L55)

## Decisions for discussion

- Should Photoshop define the 24-mile and block addresses, with native X/Y stored for confirmed exact locations?
- What should a fine address promise about its parent, and how important is compatibility with existing slash addresses?
- Which uses should the pilot prioritize before choosing a vault migration rule?
