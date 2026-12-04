Session-pipeline JSON Schemas live here.

The directory contains schemas for session artifacts:

- `session-manifest.schema.json`: `session.yaml` from `prepare-source`
- `speaker-stats.schema.json`: `speaker-stats.json` from `prepare-source`
- `normalized-transcript.schema.json`: `*.normalized.json` from `taelgar_utils.session.normalize`
- `cleanup-report.schema.json`: `<prefix>-cleanup-report.json` from `report_cleanup_diff.py`
- `session-corrections.schema.json`: `<prefix>-session-corrections.yaml` from `report_cleanup_diff.py`

Historical session bundles may also contain beats, beat contexts, and beat facts. Their schemas remain available as references for those files.

The YAML artifacts are listed here because JSON Schema can validate YAML data models too.
