---
tags: [meta, status/check/ai]
noPublish: true
name: Regional circulation lookup
POV: modern
---
# Regional circulation lookup

The helper matches a coordinate to these sketched areas. The summer and winter columns give the prevailing pattern. The last column selects an optional Earth rainfall comparison. Use [[Continental prediction index]] to find the regional passage from the system name, the point’s geography and any reported departure. At joins inspect both regional accounts. The reach of a storm, a monsoon surge or an enchanted forest can differ from the outline.

| System | Northern summer | Northern winter | Earth rainfall comparison |
| --- | --- | --- | --- |
| Continental background | The tropical rain belt and ocean highs shift north. Heated land can draw in maritime air wherever the coast and terrain offer a route inland. | Westerly storms reach farther south. Cold northern continental highs send occasional northerly or easterly outbreaks, and the tropical rain belt moves south. | geography |
| Southern western coast | The offshore high favors north to northwest winds and long dry spells. Shallow marine air can cool or fog exposed shores while inland valleys grow hot. | West to southwest winds bring fronts from the western ocean. Rain reaches lowlands and increases where air rises toward the mountains. | winter_wet |
| Northern western storm coast | Weaker ocean lows still reach the Slate Sea and exposed foothills. Westerly or northwesterly air brings showers between spells of fine weather. | Frequent lows alternate milder rain and thaw with colder showers or snow. Cold air crossing open water can bring further coastal snow after a low passes. | year_round |
| Western mountain rain shadow | Rain reaches the inland plains most readily in spring and early summer, when southwest flow passes around the southern Fiatara. Stronger mountain shelter leaves some basins much drier. | Continental highs favor cold, dry spells in sheltered country. Westerly flow descending from the mountains can bring sudden mild, drying winds even as the windward slopes receive snow. | geography |
| Nevos monsoon | West to southwest winds carry moisture inland. The northern branch enters the gap between the Chataans and Yuvanti. Farther south, air crosses the Nayan floodplains directly onto the western slopes. Active spells alternate with sunnier, hotter breaks. | Continental and northeasterly winds become more common as the trough weakens. Dry weather prevails inland, though western storms sometimes reach the coastal Chataan foothills. | summer_wet |
| Nevos monsoon margin | The Rudhan Heights and Yuvanti remove moisture from the inflow. Northern gaps and foothills receive rain more reliably than the sheltered basin. Strong incursions can bring several soaking days into the basin. Farther east more spells fade before reaching a given place. | Withdrawal of maritime inflow leaves the interior dry, with clear nights and marked day–night temperature differences. Rivers can carry water from wetter ground upstream. | geography |
| Sheltered Garamjala plateau | Behind the Yuvanti, little Nevos moisture survives the inland crossing. Occasional storms are more likely along the northwestern foothills than deep on the plateau. | The plateau remains arid as the monsoon withdraws. Elevation relieves some basin heat, and the Istaros carries water from its wider watershed through dry country. | dry |
| Istaros interior | Warm to hot in the upper lowlands. Country dries southward, though rivers carry water into arid reaches. Trace possible Gulf or Nevos inflow across intervening ridges and gaps. The reach of each and the local rainfall peak are uncertain. | Winters are relatively mild in the upper lowlands. Distinguish the floor from nearby uplands when judging cold. Winter rainfall across the interior is poorly constrained. | geography |
| Green Sea maritime inflow | East to northeast winds bring humid air through the Western Gulf into Sembara. Uplift over exposed foothills helps turn moist spells into thunderstorms or broader rain. | The summer supply weakens. Passing lows can draw fresh maritime air inland over colder ground, producing rain, sleet or snow between continental cold spells. | summer_wet |
| Northern Green Sea | In midsummer the northeastern ridge and Cymean trough favor east to northeast winds. These reinforce the westward coastal current and slow the eastward surface return offshore. Mild, damp air over the cold banks favors fog. Ridge breaks admit fronts and rain. | Westerlies and passing lows alternate with cold outbreaks. Open water feeds showers downwind. Swell can outlast the storm. Some sea ice reaches the Urskan coast while harbors generally retain open water. | geography |
| Southern Green Sea | Between the ocean ridge and the Great Desert heat low, recurrent easterlies supply moisture to sea-facing mountains. Coast orientation and shelter govern how much reaches the far slope. | The subtropical ridge extends over the southern basin. Winds can become light or variable near its axis, while disturbances still reach parts of the coast. | geography |
| Eastern ocean and island passages | The eastern ocean high expands north. Winds turn clockwise around it and ease near the ridge axis. Exposure to open water and uplift on island slopes shape the local cloud and rainfall. | The ridge retreats toward the southern basin, where passages near its axis can have light or variable winds. Farther north, passing lows bring changes of wind and rougher intervals between sheltered spells. | geography |
| Great Desert interior | Strong heating produces a surface low. Limited maritime access, mountain shelter in places and dry, stable air aloft keep most of the interior arid. | The heat low weakens. Occasional rain can reach the margins, while the broad interior retains its moisture deficit. | dry |
| Sentinel highlands | Green Sea moisture can reach exposed eastern foothills. The southern high country is generally dry, while northern and central snowfields and glaciers persist above much warmer valleys. | Western storms deposit snow on exposed slopes. Less moisture crosses the crest. Continental cold persists in sheltered northern and eastern basins, with cold air pooling in valleys. | geography |
| Southern tropical rain belt | As the belt moves north, humid, converging air extends seasonal rain onto its northern margin. It reinforces the Nevos wet season toward the Nayan and Shrev country. | The belt retreats south. Its northern margin has a drier season, while districts nearer the equator can still receive repeated rain. | summer_wet |
| Humid tropical coast | Humid air from warm tropical water can feed coastal showers and rain on exposed slopes. The summer position of the rain belt changes where air rises most readily. | Warm-water trades and local uplift can still supply rainfall when the convergence belt moves south. Rain remains dependable year-round in Orekatu’s inhabited jungle lowlands. The Drankor coast has its own unresolved seasonal maximum. | geography |

## Regional departures

| Effect | Prediction consequence |
| --- | --- |
| Enchanted forest moisture | Within the Crimson Forest and Elderwood, elven magic renews summer mist, canopy drip and soil moisture through the regional dry season. Winter recharge and humid shade also help keep the forest green. Ordinary summer rainfall retains its regional minimum. The magical effect weakens toward Highveil, and its precise limits remain open. |
| Eastern Isles storm zone | A recurring magical storm zone affects the outer side of the Eastern Isles. Allow for exceptional storms in that sector. Its seasons, footprint and intensity remain open, as does its influence on nearby winds. Use the regional circulation for ordinary conditions between storms. |

## Earth comparison settings

The helper reads the table below. Its medians and percentiles describe variation across 1970–2000 Earth land cells. A coastal orientation narrows the sample only when it has at least 20 cells in three geographic groups and the largest group supplies at most 80%. A rainfall subset may be sparse. These tests govern the Earth comparison; the regional account governs the Taelgar interpretation.

| Setting | Value | Meaning |
| --- | --- | --- |
| Latitude tolerance (degrees) | 2 | Compare the same signed latitude within this distance. |
| Coast-distance boundaries (km) | 30, 120, 300, 650, 1200 | Choose the band containing the point. The upper boundary belongs to the nearer band. |
| Wet-season ratio | 2 | In a summer-wet or winter-wet sample, the wet quarter receives at least this multiple of the opposite quarter's precipitation. |
| Dry annual precipitation (mm) | 300 | The dry sample falls below this total. Summer-wet and winter-wet samples start at this total. |
| Year-round monthly precipitation floor (mm) | 30 | In a year-round wet comparison every month meets this minimum. |
| Lowland sensitivity (m) | -500, 500 | When height is unknown, repeat the comparison with only lower-elevation Earth cells. |
| Upland sensitivity (m) | 1000, 2500 | Repeat with only Earth cells at these elevations. Both ranges are scenarios for the same coordinate. |
| Boundary uncertainty (diagram pixels) | 8 | Within roughly 37 miles of a sketched edge, show geographic comparison data and the alternative influences. The width describes uncertainty in the drawing. |

%% Sources: earlier Seasonal circulation and Climate at a point reference tables. The map labels identify the circulation rows. %%

%%^povNotes:v1%%
Temporal coverage: modern seasonal patterns and adopted regional departures.
%%^End%%
