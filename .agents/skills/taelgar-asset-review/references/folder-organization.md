# Folder Organization

Follow the shared scope in [SKILL.md](../SKILL.md). Run commands from the vault root.

## Scope and classification

For folder organization, scan images **and audio** by default. Use `--media images`
or `--media audio` only for an explicitly narrower review. All of `assets/` is eligible, including
already categorized folders, except `assets/_incoming/` and
`assets/pc-references/`. Notes in those excluded folders still count as references
to other assets.

Apply this hierarchy:

- Any regular-page reference wins. Objects, people, places, and other ordinary
  reference pages inside Campaigns count as regular pages.
- Campaign-only references include session notes, their generated/source
  components, and campaign landing pages. Destination: `assets/campaign/`
  (singular).
- DM-only references come from `_DM_` and `_dm_notes`. Destination: `assets/dm/`.
- Worldbuilding-only references come from Worldbuilding, including chats.
  Destination: `assets/worldbuilding/`.
- No local reference or filename mention: `assets/_unlinked/`.
- Mixed special-category uses stay outside the exclusive folders. Ordinary or
  mixed-use assets discovered in an exclusive folder return to `assets/`.
  Regular assets already in other useful subfolders stay there.

The scanner distinguishes classification from move safety. Its `held` entries
identify path-dependent links, unknown filename mentions, code/config consumers,
duplicate names, drawing dependencies, existing destinations, symlinks, or moves
that would expose Git-ignored material. Describe these to the user and resolve
them through separately authorized work. Never promote a held entry into
`moves`, strip its safeguards, or invent a different destination to bypass them.

## Scan and review

Keep JSON proposals and receipts **outside the vault and searched code trees**,
in a private scratch directory. They can contain private DM reference paths.
Do not create an Obsidian asset-index note: its links would contaminate the next
scan, and the user prefers folder previews for visual review.

The scanner checks vault notes, scripts and Obsidian plugin code, plus the source
and configuration of the current publisher, `taelgarverse-core`. It looks for
Core beside the vault and then in `~/RPGs/taelgarverse-core`. Set
`TAELGARVERSE_CORE` or pass `--core-root` to select another checkout. Use
`--consumer-root` for additional active consumers. If the scanner cannot locate
Core, report that Core references and publication eligibility are unchecked.

Run the read-only scan from the vault root.

```sh
python3 -B _tools/Scripts/find_misplaced_images.py \
  --output /private/tmp/taelgar-asset-review/potential-moves.json
```

Present counts by destination and the concrete files under review. For each
proposed or held move, the JSON records publication eligibility at both paths.
The check uses Core's supported media types, directory rules and inherited
`.nopublish` markers. Call out both gains and losses of eligibility. A gain
means the website can include the asset in a future publication.

Show a PNG and SVG with the same stem in the same folder together whenever
either comes up for review. Show each file's destination or why it stays in
place. Each proposed move can be approved independently. Explain blockers on
held files. Source paths and line numbers in the proposal explain the
classification without exposing private DM prose in a shared report.

Facilitate review in the user's preferred surface. Offer to open the relevant
folder in Finder for icon/gallery previews. When discussing individual images,
inspect and show the actual files with absolute image paths. For audio, use the
actual clip when playback would help. Let the user choose batch size and focus;
do not force a lengthy one-file-at-a-time questionnaire.

Support decisions to move, keep in place, or defer. Keeping a file is a decision
for this batch; do not create a permanent exclusion rule unless asked. Requests
to rename, replace, convert, or delete asset files are outside this skill's workflow:
record the requested follow-up in chat and obtain the necessary separate scope.

## Approval and application

Show the proposed source/destination pairs and get explicit approval for that
batch before moving anything. Existing approval for the exact displayed batch
is sufficient; do not ask again. Approval to create the scripts or skill is not
approval to move newly discovered assets.

After approval, use the original proposal. Pass each approved source with
`--source` for a subset. Omit `--source` only when the user approved every
proposed move. The command writes one receipt beside the proposal by default.
The standalone dry run is optional. If the scan used an explicit Core path,
supply the same checkout through `--core-root` or `TAELGARVERSE_CORE`.

```sh
python3 -B _tools/Scripts/move_assets.py /private/tmp/taelgar-asset-review/potential-moves.json \
  --apply --source assets/example.webp
```

The reference scan belongs to the review step. Apply the approved batch from
that proposal during the same review. The mover checks the selected paths and
file contents, rechecks the reviewed publication eligibility, refuses overwrites
and Git-ignored file exposure, preserves basenames, and verifies the
destinations. Refresh the proposal if eligibility or file contents change.
Checksums allow timestamp-only changes. On transfer failure the mover attempts
to restore completed moves. Inspect any `recovery-required` receipt before
further mutations.

## Verification and handoff

Read the receipt and confirm the exact approved files reached their destinations.
Review the scoped changes and report counts, preserved contents, held/deferred
files, and any incomplete checks. Do not stage, commit, or deploy unless asked.

For campaign images, bare `Image:` fields in canonical session recaps are real
references even though they are not wikilinks. The generator preserves these
names in image embeds. Core can resolve a unique bare filename after a move
between eligible folders. A move into an excluded folder removes the asset from
that lookup on the next publication. A replacement with a different filename
does not satisfy the old recap assignment. Check current filenames rather than
assuming a missing image is caused by directory layout.

When Core consumer code or publication rules change, verify the affected lookup
or publication behavior against that checkout using isolated fixtures.

The user handles ordinary image renames in Obsidian. Their testing confirmed that
plain recap `Image:` values appear as Unlinked mentions and can be linked there
immediately before a rename. Plain YAML `image:` values do not appear as Unlinked
mentions, but quoted wikilinks in those properties do update on rename. Use the
[frontmatter image repair workflow](frontmatter-image-repair.md) for those properties. Do not silently convert recap fields
or rename asset files. Leaflet maps and generated audio names remain separate
cases because plugin state, website settings, or clip-generation fields may
contain additional filename dependencies.
