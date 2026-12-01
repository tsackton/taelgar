---
tags: [status/check/ai]
---
# Note Status
*last update: Dec 1st 2026*

linterDmOwners:: "mike", "tim", "player", "joint", "schwartz", "kong", "eric", "isaac", "none"
linterDmNotes:: "none", "color", "important"
linterLocalDmReviewOwners:: "tim", "joint", "none"

The `linter*` fields above are the machine-readable validator vocabulary. `linterLocalDmReviewOwners` identifies the ownership values for which this vault can perform its local `_DM_` evidence scan; it is an operational subset, not a restriction on valid ownership values.

An important component of a note (page) is its status, which encompasses completeness, accuracy, potential for future invention, and related topics. Note status is currently captured in two ways: using DM frontmatter, and using status tags. These are meant to work together. 

## DM Frontmatter

To facilitate cross-campaign sharing of information in Taelgarverse, two pieces of DM frontmatter are used:

### **dm_notes**

This is a human judgment about whether useful information remains only in non-shared, non-public DM sources—such as DM folders, paper notes, or someone's head—and is not already captured in the shared or public record for the page. There are three valid values of dm_notes:

- **none** means no useful information remains exclusively in private sources; it does not mean that no private notes, links, or mentions exist;
- **color** implies there are non-shared notes that might add color, but nothing that is fundamentally important to reusing the note;
- **important** implies that there are significant missing details that might make additional invention around this topic complicated in the absence of discussion. 

*dm_notes should only be used for private, non-shared information.* The existence or number of private notes, links, or mentions is not determinative. If all useful information is already captured in the shared or public note or its shared backlinks, dm_notes should be "none", even if private sources contain many links or duplicate details. The dm_notes frontmatter, however, does not distinguish between private, non-shared digital notes (e.g., for Dunmar or Into the Chasm or other campaigns we both are in), old paper notes from high school, and simply unrecorded invention in someone's head.

A note can have `dm_notes: none` when all useful private information is already recorded in `SECRET` blocks in that note. Use `color` or `important` when useful private information remains elsewhere.

### **dm_owner**

This is intended to reflect the degree to which a particular person has plans for a thing, or has ideas that might constrain the direction of the thing, implying that they should be consulted regarding any planning involving the note. 

Valid values are mike, tim, player, joint, schwartz, kong, eric, isaac, or none. Typically, `joint` has been used inconsistently and might require some rethinking. 

## Status Tags

Status tags track open work on a page’s completeness or accuracy. A canonical reference page with no status tags should be usable as it stands. Research and brainstorming retain their own evidentiary status after review.

### check

Use the following `status/check/*` tags for open reviews.

- `check/errors`: indicates the page has some factual errors that need to be corrected. *Should usually have a comment indicating what needs to be checked.*
- `check/name`: indicates the name is not settled and might change; if the name is of the format `~(name)~` that always implies `status/check/name` even if the tag is not present. 

The Taelgar note linter preserves `status/check/name` as independent human-review state. It never uses the tag as evidence for `Metadata:names:v1` or as the basis of a name-metadata finding.

- `check/ai` marks an agent-created or agent-edited note awaiting human review. Even a one-word body edit on an ordinary note qualifies. A human can instead designate a note to be kept in generated form using the [[Note Categorization#AI tags|AI tag family]]. Routine edits to designated notes skip this review flag.
- `check/lint`: indicates the Taelgar Note Linter found issues to correct on this page; see the lint block for more. 
- `check/mike`, `check/tim`: indicates the page is staged for review and might have questions about what is canonical. *Should usually have a comment indicating what needs to be checked.*
- `check/metadata` marks a specific metadata value awaiting human confirmation, whoever entered it. For a frontmatter-only edit, add the tag when an agent independently chooses a value. Skip adding it when the user approved the values, approved an exact rule that determines them, or explicitly accepted the agent’s judgment for the batch. Clear it after a human has reviewed the outstanding values. A note can also have `status/cleanup/metadata` for separate work still to do.

### gameupdate

Use `status/gameupdate/<campaign ID>` when play established a material change and a human decided to update the article later. Record the event and its source in a short `%%` comment so the task survives replacement of the Lint block. Each campaign tag needs its own reason. For an older tag with no recorded reason, confirm what update was intended.

Use the ID from [[Campaign Registry]]. Examples include `adma` for [[Addermarch Campaign]], `clee` for [[Cleenseau Campaign]], `dufr` for [[Dunmari Frontier Campaign]], `grli` for [[Great Library Campaign]], and `chasm` for Into the Chasm.

A session can prompt a re-lint of affected notes. An older `POV` helps identify candidates. When lint finds a later material change, the human can update the article, defer the update with this tag, or keep the earlier snapshot. Completing the update or choosing to keep the snapshot closes that campaign’s task. See [[Taelgar Note Linter#Status disposition]].

### review

Use `status/review` for an editorial decision that the more specific check tags do not cover. In a short `%%` comment below the title and information callout, name the question and what would settle it. For example, identify which parts of a character backstory need a decision about adoption into a realm’s history. Close the review when the question is answered.

### wip

`status/wip` is specifically reserved for pages with a particular format (e.g., region pages, species pages, history of X pages), where someone started reformatting and cleaning up but didn't finish. Does not necessarily imply anything additional by itself. 

### stub

Use `status/stub` when the note lacks the detail needed to identify its subject and give useful context. A single sentence can be enough for a minor subject. Judge the note by what a reader still needs to know.

### cleanup

Use cleanup tags for a specific improvement someone intends to make. A note can be usable and still have cleanup work outstanding.

- `status/cleanup/text` tracks a prose polish or revision.
- `status/cleanup/image` tracks a wanted illustration or a change to an existing image.
- `status/cleanup/map` tracks a wanted map or a change to an existing map.
- `status/cleanup/metadata` tracks an outstanding edit to metadata, such as adding campaign information or reconstructing a person’s travel dates.
- `status/cleanup/whereabouts` tracks work specifically on the `whereabouts` field.

Completing a cleanup task closes it. If an entered metadata value still needs confirmation, use `status/check/metadata` under the approval rule above.
