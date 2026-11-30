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

[[Prediction circulation areas.svg|Summer circulation and regional outlines]] and [[Continental winter circulation.png|winter circulation]] use the same inner diagram. Solid outlines approximate regional influences. Dashed outlines locate adopted magical influences. Overlap and gaps deserve a physical reading of exposure at the point. Arrows show where air moves; winds are named for where they originate. The northern high turns winds clockwise and the northern low counterclockwise.

Marked views use the published continental pressure and wind artwork over live MapV4 coast, relief and water. Vegetation stays hidden. The summer and winter overlays in Maps are transparent exports of the corresponding continental-pressure v2 SVGs at 1900 × 1640, with the embedded basemap and white page background removed. Refresh an overlay when its authored circulation changes. Basemap edits use the ordinary MapV4 cache refresh. The numbered points follow query order and the legend identifies stops outside the chart.

The inner diagram spans 1780 × 1376. Convert diagram coordinates to native pixels with `x = 608.7 + 7.6845 × u` and `y = 1426.7 + 7.6849 × v`. Median alignment error across 39 terrain patches was three native pixels. The drawings of climate boundaries are much less precise. For seasonal processes consult the appropriate regional plate when a wind route or exposure is ambiguous.

| Feature to locate | Local plate |
| --- | --- |
| Nevos moisture, gaps and shelter | [[Nevos summer inflow.png]] |
| Nayan–Shrev margin and tropical maritime approaches | [[Southern summer moisture.png]] |
| Western summer ridge, fog and moisture in the forests | [[Western summer coast.png]] |
| Renewed winter storms east of the divide | [[Sentinel winter storms.png]] |
| Green Sea currents, mixing and coastal temperatures | [[Green Sea water circulation.png]] |

%% The geographic evidence comes from the MapV4 layered master. The seasonal plates reproduce the adopted continental and regional physical-model diagrams. %%

%%^povNotes:v1%%
Temporal coverage: the MapV4 geography used for modern point predictions.
%%^End%%
