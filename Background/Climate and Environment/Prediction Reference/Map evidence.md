---
tags: [meta, status/check/ai]
name: Map evidence
noPublish: true
POV: modern
---
# Map evidence

[[Climate at a point]] starts with the location on the layered MapV4 basemap. The native canvas is 14,400 × 14,400 pixels, with east to the right and north at the top. One main hex spans 40 pixels or 24 miles. The November 2026 gridded and grid-free PNG exports use this same frame. Seven terrain or settlement patches matched between the two exports without a pixel shift.

## What can be read at a point

| Kind of evidence | What the prediction can use |
| --- | --- |
| Drawn features | Closed coastline polygons and the lake layer distinguish land, sea and mapped inland water. The separate river, shoreline, lake and topography layers show whether an ink mark intersects the sampled cell. A river can cross a land cell. |
| Latitude and distance | The drawn equator is at native y = 11,199.5. The 15° N graticule gives 140 pixels per degree. Coast, lake and river distances are straight-line estimates to the nearest mapped feature. The extraction samples 4 × 4 native pixels per cell, about 2.4 miles. Tiny islands and narrow channels can change class within a cell. |
| Coastal exposure | Sample the area 50–150 km away to the NE, SE, SW and NW. Each quadrant reports the proportions of sea, mainland, island, lake and off-map area. A broad sea-facing direction requires at least 60% sea with at least 60% mainland in the opposite quadrant. Ambiguous directions remain open. A mapped landmass of at least 8 million km² counts as mainland for this comparison. |
| Relief | The relief index summarizes the density of drawn hill and mountain marks in a neighborhood about 60 miles across. A concentration of marks supports nearby rough terrain. A smooth patch could be a low plain or a high plateau. |
| Optional drawn cover | With cover enabled, the exact cell's wooded, open and wetland ink is reported alongside the neighborhood indices. A woodland icon can stand amid open ground. The amount of ink carries no measured canopy percentage, and an unmarked cell can fall between symbols in a forested district. Blind predictions omit both cover readings. |
| Unresolved | The map supplies no site elevation, pass height, slope aspect, river discharge, soil drainage or water temperature. It also leaves small streams, local shelter and most coastal currents unresolved. Distance to drawn water can overstate the distance to actual water in lightly mapped country. |

Darba at (4515, 7064) falls on mainland at 29.54° N, about 8 miles from the coast. Its 50–150 km southwest quadrant is 99% sea and its northeast quadrant entirely mainland. At (3996, 5288), the shore of [[Lake Valandros]] is about 4 miles away while the sea is about 299 miles away. The inland lake's depth and winter surface temperature remain open.

## Reading the seasonal diagrams

The seasonal charts share a 1780 × 1376 inner map. Read positions from that artwork before the chart applies its regional crop, display scale, heading or border. These equations convert a point in the chart to approximate native pixels.

```text
x = 608.7 + 7.6845 × diagram_x
y = 1426.7 + 7.6849 × diagram_y
```

Thirty-nine patches of relief artwork matched the PSB independently. The median displacement under this transform was 3 native pixels, with 90% within 6 pixels. The chart covers approximately native x = 609–14,287 and y = 1,427–12,001. Some native points lie outside that frame. A place label can sit scores of miles from its feature. Locate islands, valleys and mountain ranges from the shared geography. Use the arrows and shading to interpret the seasonal circulation across them. [[Seasonal circulation]]

The [[taelgar-world-map.png|labeled world map]] has a different crop. Its 11,329 × 9,419 pixels register close to one-for-one with the native master, with an offset of about (+2475, +1868). The Aveil map-lab registration in `taelgarverse-core/experiments/map-lab/aveil/exports/registration.json` records the full transform and a median match error of 1.25 native pixels. The shared core grid in `src/map-geometry.json` supplies the hex geometry.

For example, the [[Eastern Isles]] form a chain at the mouth of the Green Sea. The principal mapped islands run roughly from diagram y = 293 to 726 within x = 1412–1511. [[Irrla]] lies well west of the chain. The physical map locates the islands and exposed water. The adopted storm-zone interpretation comes from the circulation reference. Farther south, the labeled world map places [[Orekatu]] on the eastern promontory near diagram (1606, 1184). The label locates the realm generally. Its inland boundary remains open.

## Source layers

The extraction uses `coastline/coastline_VEC`, `rivers/rivers`, `rivers/lakes`, `topography` and the latitude graticule of `taelgar-basemap.psb`. The optional `forest`, `plains` and `swamp` layers supply the mapped cover observations. The flattened PNGs share the coordinates but combine artwork from multiple layers. Set `TAELGAR_MAP_PSB` to the local layered master to rebuild the geographic cache.
