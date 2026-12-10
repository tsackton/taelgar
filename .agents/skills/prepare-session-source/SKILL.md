---
name: prepare-session-source
description: Create a prepared Taelgar session bundle from a transcript, authored narrative, or raw session notes. Verify source configuration, metadata, and applicable speaker mappings. Sole owner of new bundle creation. Stops at a ready bundle; transcript processing and session-note preparation are separate requests.
---

# Prepare Session Source

## Overview

Prepare the maintained step-0 session bundle for the Taelgar session pipeline.
This skill owns bundle creation and stops at a prepared bundle. Its job is to create or update the source prep YAML and any applicable speaker mapping JSON, show them to the user for verification, and then run `python .agents/skills/prepare-session-source/scripts/prepare_source.py` only after explicit approval. Preparing a batch does not authorize transcript processing or session-note preparation. It is an independent workflow, not a stage owned by session-note-prep.

## Required Context

Start by gathering or inferring:

- primary written source path, or the recording/transcript path, usually under `/Users/tim/Documents/RPGs/sessions/recordings/`
- campaign ID from `_tools/Config/campaign-registry.json`
- campaign bundle directory from its index note
- session number and real-world date
- in-world `drStart`, `drEnd`, `drStartTime`, and `drEndTime`
- participant roster path
- for transcripts, speaker mapping strategy: existing mapping JSON, new mapping JSON, or `--interactive-speakers`

Preserve unspecified in-world dates as blank/null. In particular, do not default a missing `drEnd` to `drStart` or require the user to settle it here when the transcript can establish it later. Later chronology review can propose a supported end date. Never change an existing `drStart` or `drEnd` without approval of the proposed value.

If the user gives only a recording directory, inspect it read-only to find the likely transcript source.
Prefer `*.transcript.vtt` as `sourcePath` when present.
The `.m4a` recording with the same stem is inferred by `prepare_source.py` and will become `sourceAudioPath` in the manifest; add `sourceAudioPath` to the config only when inference is not obvious or the user wants an explicit path.

## Discovery

For a numbered session, resolve the destination before drafting the config. From the vault root run:

```sh
python _tools/Scripts/session_bundles.py clee 12.4
```

The command prints the proposed vault-relative destination for review. An existing folder wins, including one with only raw sources. A new session uses the shared prefix of the campaign’s numbered folders. When no prefix is established or several are in use, ask which to use and pass it as `--prefix` to the preview and preparation commands. Preparation can also prompt in an interactive terminal. The YAML records the campaign ID and session number. Preparation resolves the destination from those fields on every run. A duplicate session number needs correction before preparation.

Read existing nearby configs before drafting:

```bash
find /path/to/vault/_sessions/<registered-bundle-directory-name> -maxdepth 2 -type f \
  \( -name '*source-prep.yaml' -o -name '*speaker-mappings.json' -o -name '*participants.yaml' \)
```

Use the latest prior session as the model for:

- source-prep filename pattern, for example `feywild-ep04-source-prep.yaml`
- speaker-mapping filename pattern, for example `feywild-ep04-speaker-mappings.json`
- participant roster path
- a possible `drStart` anchor when the session continues directly; leave an unknown `drEnd` blank

Do not invent dates, session numbers, player identities, or in-world dates.
Ask the user to confirm required identity or source information that cannot be inferred from the new recording path, filename, existing configs, or prior bundle manifests. In-world dates may remain unknown for the later chronology review.

Use three digits for the whole number in the folder name (more when needed). Quote point session numbers in the YAML, for example `sessionNumber: '12.10'`. Preserve the suffix verbatim: `cleenseau-012.1` and `cleenseau-012.10` identify distinct sessions.

## Written sources

For a written account or played email use `sourceType: narrative`. Use `raw_notes` for rough or mixed session notes. Select the primary source for `sourcePath` and register any supplements in `supplementalSources`. Reuse the campaign participant roster. For authored email turns use paragraph units where appropriate. Review the prep YAML and run the same preparation command with only `--config`. Speaker mappings, recording paths, and transcript statistics apply only to recordings. [Generate legacy recap](../generate-legacy-recap/SKILL.md) can use the resulting written bundle.

## Draft Files

Draft the source-prep YAML and, if using a mapping file, the speaker mapping JSON. The campaign's registered session directory is a convenient place to keep them.

`--config` also accepts an absolute path to a source-prep YAML file outside the vault. Preparation uses the registry of the vault containing the config if it finds one. Otherwise it uses the vault containing `prepare_source.py`. The config's `campaign` and `sessionNumber` determine where the bundle goes. Preparation writes the generated `*-session.yaml` inside that bundle's `cleaned/` directory.

Use these filenames:

```text
<campaign-prefix>-epNN-source-prep.yaml
<campaign-prefix>-epNN-speaker-mappings.json
```

Starter files are available in [assets/source_prep_config.template.yaml](assets/source_prep_config.template.yaml) and [assets/participants.template.yaml](assets/participants.template.yaml).

The config should use this shape for transcript sessions:

```yaml
sourcePath: /absolute/path/to/GMT..._Recording.transcript.vtt
sourceType: transcript
campaign: feywild
sessionNumber: 4
realWorldDate: YYYY-MM-DD
drStart: YYYY-MM-DD
drEnd: YYYY-MM-DD
drStartTime:
drEndTime:

participantsPath: "/absolute/path/to/Taelgar/_sessions/<registered-bundle-directory-name>/<participants>.yaml"

transcriptFormat: auto
narrativeUnit: sentence
minSpeakerFraction: 0.01
```

For transcript sessions, `prepare_source.py` requires exactly one of:

- `--speaker-mappings /path/to/<campaign-prefix>-epNN-speaker-mappings.json`
- `--interactive-speakers`

Prefer a mapping JSON when a prior session already has stable speaker labels.
Use this shape:

```json
{
  "DM": ["Transcript Speaker Label"],
  "Character Name": ["Transcript Speaker Label", "Alternate Label"]
}
```

Before finalizing the mapping, inspect the new transcript's speaker labels, for example:

```bash
awk -F: '/^[A-Za-z][^:]{0,80}:/ {print $1}' /path/to/session.transcript.vtt | sort | uniq -c
```

Confirm any unmatched, new, or ambiguous speaker labels with the user.

## Verification Gate

Before running `prepare_source.py`, show the full prep YAML and any applicable speaker mapping for review:

```text
--- <source-prep.yaml path> ---
<complete YAML>

--- <speaker-mappings.json path> ---
<complete JSON>
```

Then state the exact command that will be run.
Ask the user for explicit confirmation.
Do not run the command until the user confirms.

## Run Command

Run from the Taelgar vault root using a Python environment with PyYAML installed.
WebVTT input also requires `webvtt-py`:

```bash
cd "/Users/tim/Library/Mobile Documents/iCloud~md~obsidian/Documents/Taelgar"
python .agents/skills/prepare-session-source/scripts/prepare_source.py \
  --config "/absolute/path/to/<campaign-prefix>-epNN-source-prep.yaml" \
  --speaker-mappings "/absolute/path/to/<campaign-prefix>-epNN-speaker-mappings.json"
```

Use `--interactive-speakers` instead of `--speaker-mappings` only when the user chose an interactive mapping pass.
Use `--force` only after the user explicitly confirms overwriting an existing bundle or partial output.

## Expected Output

For campaign `feywild` and session `4`, `prepare_source.py` writes:

```text
_sessions/feywild/lost-in-the-feywild-004/
  sources/
  cleaned/
    lost-in-the-feywild-004-session.yaml
    lost-in-the-feywild-004-source-prepared.md
    lost-in-the-feywild-004-speaker-stats.json
```

## Completion and recovery

Declare the bundle ready only after the command succeeds and the session YAML, prepared source, and applicable speaker-statistics JSON are present and readable. Parse the structured files, confirm the campaign/session identity and approved dates, and check that the manifest's referenced source and control files exist. Inspect the prepared source and speaker warnings before handing it off; an output directory alone is not proof of completion.

If the command fails or is interrupted, report the failed step or error, which outputs exist, and what remains incomplete. Preserve partial output and any existing downstream cleanup, beats, recaps, or human edits. Do not automatically delete the bundle or retry with `--force`. Inspect the partial state and propose the specific recovery or replacement needed; existing approval covers only its stated scope, and overwriting still requires the explicit approval above.

A ready source bundle completes this skill, not the downstream recap pipeline. After verification, report:

- files written by the command
- any warnings about unknown speakers
- the ready bundle root for later use by `process-transcript` or `session-note-prep`

Stop after that report unless the user has also requested downstream work. If
process-transcript referred a missing-bundle request here, resolve preparation
first; continue processing only when that continuation is within the user's
authorized request. Do not repeat approvals already supplied for the same setup.
