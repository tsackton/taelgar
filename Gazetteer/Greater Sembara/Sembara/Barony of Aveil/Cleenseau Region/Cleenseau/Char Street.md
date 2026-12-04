---
lintedAt: "2026-10-20T00:45:23-04:00"
lintVersion: "3.5"
displayDefaults: {defArt: ""}
tags: [place, status/check/lint, status/check/metadata, status/check/ai]
typeOf: road
name: Char Street
whereabouts: Cleenseau
POV: modern
---
# Char Street
> [!taelgar-header]
> (road, in Cleenseau)

Char Street is a narrow dirt track along the inside of [[Cleenseau|Cleenseau's]] southeastern wall, lined with small food stalls and shops.

%%^Metadata:names:v1%%
- {"name": "Char Street", "language": "unknown"}
%%^End%%

%%^Metadata:map:v2%%
locations:
  - map: world
    endpoints:
      - {locator: "141.153"}
      - {locator: "141.153"}
%%^End%%
%% Map review. 141.153. The article puts this lane along Cleenseau’s southeastern wall. I used the square of the walled town on the Cleenseau region map for both ends. %%

%%^povNotes:v1%%
Temporal coverage: broadly modern reference geography and institutions.
%%^End%%

%%^Lint%%
## Taelgar note lint

### Applied changes
- Added primary name metadata and supported temporal POV metadata.
- Added the required typed map skeleton without inventing positions.

### Validated judgments
- Char Street consists of ordinary English words; a pronunciation guide is unnecessary.

### Open findings

- [ ] **Warning — metadata.map_location_missing:** Both typed road-endpoint entries have blank world-map locators. Supply verified endpoint positions; the general location inside Cleenseau does not establish the two endpoint coordinates.
%%^End%%
