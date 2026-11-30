---
tags: [meta, status/check/ai]
noPublish: true
name: Evidence from the basemap
POV: modern
---
# Evidence from the basemap

The native MapV4 canvas is 14,400 × 14,400 pixels, north up. Each 40-pixel main hex spans 24 miles. The gridded and grid-free exports use the same coordinates. The helper reads the live Photoshop master and caches its coast, lake, river, relief and optional vegetation layers in four-pixel cells, about 2.4 miles across. The next query rebuilds the cache after the master changes. Set `TAELGAR_MAP_PSB` only to select a different master. Named queries use the center of the world-map locator in the Gazetteer note's `Metadata:map:v1` block.

| Reading | What it supports |
| --- | --- |
| Land, sea, lake, distance to drawn water | Coast and lake polygons distinguish surfaces. A land cell can also contain a river. Distances are straight lines to the nearest drawn feature. Small channels can be absent; river stage, catchment, flow direction and floodplain width need separate evidence. |
| Latitude and sea exposure | The equator is at native y = 11,199.5, with 140 pixels per degree. Sample quadrants 50–150 km away. At least 60% sea and 60% mainland opposite supports a broad sea-facing direction. Mixed coasts, islands and the map edge can leave direction open. |
| Hills and mountains | Density of hill and mountain symbols over about 60 miles describes **jaggedness**. Dense marks locate rough country. A smooth high plateau and a low basin can look identical. Site elevation, pass height, slope aspect and drainage stay open unless a regional account or independent measurement supplies them. |
| Drawn vegetation | After a blind habitat judgment, `--vegetation` reveals ink at the cell and in its neighborhood. Open ground includes savanna, grassland and deep desert. Tree marks range from sparse woodland through upland pines to jungle. Empty cells can fall between symbols. |

The continental charts share a 1780 × 1376 inner frame. Convert diagram coordinates to native pixels with `x = 608.7 + 7.6845 × u` and `y = 1426.7 + 7.6849 × v`. Median alignment error across 39 terrain patches was three native pixels. The sketched limits of regional influences are much less precise. A point in a gap or overlap needs a reading of the air supply across the surrounding terrain.

On the [[Continental prediction index#Which map to open|circulation maps]], blue water, pale land and dark hill and mountain symbols come from MapV4. Drawn vegetation is hidden. Arrows show where air or water travels. Winds are named for where they originate. In the Northern Hemisphere, air circulates clockwise around a high and counterclockwise around a low.

%%^povNotes:v1%%
Temporal coverage: the MapV4 geography used for modern point predictions.
%%^End%%
