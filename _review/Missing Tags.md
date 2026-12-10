# Pages with No Page Type

Excludes pages in assets and pages in `_` directories. Includes campaigns. 

See [[_vault/Note Categorization]] for the list of well-known tags. When changing that list, please update the data-query here.

```dataview
TABLE split(file.path,"/",1)[0] as Folder, length(file.inlinks) as Backlinks
From !"Worldbuilding" and !"assets" and !"AGENTS" and "!_sessions"
WHERE !startswith(file.folder, "_") and (
!contains(tags, "object") and 
!contains(tags, "background") and 
!contains(tags, "person") and 
!contains(tags, "power") and 
!contains(tags, "place") and  
!contains(tags, "creature") and 
!contains(tags, "meta") and 
!contains(tags, "group") and 
!contains(tags, "session-note") and
!contains(tags, "story") and
!contains(tags, "event") and 
!contains(tags, "source") and 
!contains(tags, "ancestry")
)
```

