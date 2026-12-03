---
tags: [meta, ai/maintained]
noPublish: true
name: Evidence from the basemap
POV: modern
---
# Evidence from the basemap

The native MapV4 canvas is 14,400 × 14,400 pixels, north up. Each 40-pixel main square spans 24 miles. Each 10-pixel fine square spans 6 miles. The gridded and grid-free exports use the same coordinates. The helper reads the live Photoshop master and caches its coast, lake, river, relief and optional vegetation layers in four-pixel cells, about 2.4 miles across. The next query rebuilds the cache after the master changes. Named queries use the world locator in the Gazetteer note’s map block. A v2 pin selects an exact native pixel. A quoted world square in v1 or v2 selects its center.

Map coverage varies across Taelgar and by feature. An accurate coastline can border country where the relief and rivers have barely been drawn. Use a blank area as evidence of absence only when coverage of that feature at that scale is known. Otherwise describe what the region establishes and leave local ridges, channels and cover open. Distances reported by the helper end at the nearest **mapped** feature.

| Reading | What it supports |
| --- | --- |
| Land, sea, lake, distance to drawn water | Coast and lake polygons distinguish surfaces. A land cell can also contain a river. Distances are straight lines to the nearest drawn feature. Whole drainages may be unmapped. River stage, catchment, flow direction and floodplain width need separate evidence. |
| Latitude and sea exposure | Latitude comes from the shared map geometry. The equator is at native y = 11,199.5, with 140 pixels per degree. Sample quadrants 50–150 km away. At least 60% sea and 60% mainland opposite supports a broad sea-facing direction. Mixed coasts, islands and the map edge can leave direction open. |
| Hills and mountains | Read the shapes on the local terrain sheet and follow their relation to a named range, plateau, divide, gap or river. One summit can be higher than a hillside covered in small marks. The legacy JSON field `relief` measures the density of ink on the topography layer across about 60 miles. It supplies no ranking of heights or ruggedness. Use the regional descriptions, mapped landforms and established journeys for vertical context. Plateau tops can look smooth. |
| Drawn vegetation | After a blind habitat judgment, `--vegetation` reveals ink at the cell and in its neighborhood. Open ground includes savanna, grassland and deep desert. Tree marks range from sparse woodland through upland pines to jungle. Empty cells can fall between symbols or in country whose vegetation has never been drawn. Look for independent evidence of open ground before counting a blank as a habitat match or miss. |

The continental charts share a 1780 × 1376 inner frame. Convert diagram coordinates to native pixels with `x = 608.7 + 7.6845 × u` and `y = 1426.7 + 7.6849 × v`. Median alignment error across 39 terrain patches was three native pixels. The sketched limits of regional influences are much less precise. A point in a gap or overlap needs a reading of the air supply across the surrounding terrain.

On the [[Climate Maps#Prediction maps|circulation maps]], blue water, pale land and dark hill and mountain symbols come from MapV4. Drawn vegetation is hidden. Arrows show where air or water travels. Winds are named for where they originate. In the Northern Hemisphere, air circulates clockwise around a high and counterclockwise around a low.

%%^povNotes:v1%%
Temporal coverage: the MapV4 geography used for modern point predictions.
%%^End%%
