# Recent Changes

Browse recent commits and working-tree changes to notes. Committed notes use the latest commit date on this branch’s first-parent history. The commit subject can help distinguish a lore edit from a lint pass. Staged, unstaged, and untracked notes use their local modification time. For additions, see [[Recently Created]].

The default is the last 14 local calendar days. **Notes** can include Worldbuilding chats and emails. Filter by commit size to find smaller changes. The count includes all Markdown files changed in the commit across the vault, counting each rename once. When Git is unavailable, the view labels local modification times from Obsidian, including changes brought in by sync or checkout.

```dataviewjs
await dv.view("_tools/Scripts/view/recent-activity", {kind: "modified"});
```
