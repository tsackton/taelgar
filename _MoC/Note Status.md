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

`status/check` indicates that a page has details that may be incorrect and need to be checked.

- `check/errors`: indicates the page has some factual errors that need to be corrected. *Should usually have a comment indicating what needs to be checked.*
- `check/name`: indicates the name is not settled and might change; if the name is of the format `~(name)~` that always implies `status/check/name` even if the tag is not present. 

The Taelgar note linter preserves `status/check/name` as independent human-review state. It never uses the tag as evidence for `Metadata:names:v1` or as the basis of a name-metadata finding.

- `check/ai` marks an agent-created or agent-edited note awaiting human review. Even a one-word body edit on an ordinary note qualifies. A human can instead designate a note to be kept in generated form using the [[Note Categorization#AI tags|AI tag family]]. Routine edits to designated notes skip this review flag.
- `check/lint`: indicates the Taelgar Note Linter found issues to correct on this page; see the lint block for more. 
- `check/mike`, `check/tim`: indicates the page is staged for review and might have questions about what is canonical. *Should usually have a comment indicating what needs to be checked.*
- `check/fact`, `check/minor`, and other `check` tags: indicate some additional thing needs checking, usually a minor detail or internal consistency check. 

### gameupdate

`status/gameupdate` indicates that a page was correct at one point, but game events have intervened and this note is now out of date. 

Subtags define the relevant campaign:
`adma`: [[Addermarch Campaign]]
`clee`: [[Cleenseau Campaign]]
`dufr`: [[Dunmari Frontier Campaign]]
`gl`: [[Great Library Campaign]]
`chasm`: Into the Chasm mini-campaign

### review

A generic tag for "this page needs some kind of review", so treat with caution! If the page has specific factual or continuity errors, or needs to be verified/reviewed by a specific person, use a more specific `check` tag. Typically pages with status/review should have a top-line comment indicating what warrants the tag. 

### wip

`status/wip` is specifically reserved for pages with a particular format (e.g., region pages, species pages, history of X pages), where someone started reformatting and cleaning up but didn't finish. Does not necessarily imply anything additional by itself. 

### stub

`status/stub` should be reserved for pages with no detail, and can be removed from any page with complete headers and at least a minimal amount of content. 

### cleanup

`status/cleanup` is a legacy tag used for various kinds of "this note needs to be cleaned up" things. Might imply `gameupdate` or `wip` depending on the context, but should not imply errors. 
