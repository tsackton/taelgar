# Circulation test fixture

The region names match the polygons in the bundled drawing. The values are
test inputs for selecting a rainfall comparison and exercising boundary cases.

| System | Northern summer | Northern winter | Earth rainfall comparison |
| --- | --- | --- | --- |
| Continental background | baseline | baseline | geography |
| Southern western coast | dry | wet | winter_wet |
| Northern western storm coast | wet | wet | year_round |
| Western mountain rain shadow | baseline | baseline | geography |
| Nevos monsoon | wet | dry | summer_wet |
| Nevos monsoon margin | baseline | baseline | geography |
| Sheltered Garamjala plateau | dry | dry | dry |
| Istaros interior | baseline | baseline | geography |
| Green Sea maritime inflow | wet | dry | summer_wet |
| Northern Green Sea | baseline | baseline | geography |
| Southern Green Sea | baseline | baseline | geography |
| Eastern ocean and island passages | baseline | baseline | geography |
| Great Desert interior | dry | dry | dry |
| Sentinel highlands | baseline | baseline | geography |
| Southern tropical rain belt | wet | dry | summer_wet |
| Humid tropical coast | baseline | baseline | geography |

| Effect | Prediction consequence |
| --- | --- |
| Enchanted forest moisture | Include the forest moisture overlay. |
| Eastern Isles storm zone | Include the storm overlay. |

| Setting | Value | Meaning |
| --- | --- | --- |
| Latitude tolerance (degrees) | 2 | Latitude window. |
| Coast-distance boundaries (km) | 30, 120, 300, 650, 1200 | Distance bands. |
| Wet-season ratio | 2 | Seasonal rainfall threshold. |
| Dry annual precipitation (mm) | 300 | Dry climate threshold. |
| Year-round monthly precipitation floor (mm) | 30 | Wet climate threshold. |
| Lowland sensitivity (m) | -500, 500 | Lower elevation band. |
| Upland sensitivity (m) | 1000, 2500 | Upper elevation band. |
| Boundary uncertainty (diagram pixels) | 8 | Boundary test distance. |
