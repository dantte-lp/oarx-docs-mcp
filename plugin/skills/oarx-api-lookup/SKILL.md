---
name: oarx-api-lookup
description: Use when needing to find documentation for a specific ObjectARX class, function, or concept. Triggers on mentions of AcDb*, AcGe*, AcEd*, AcRx*, acdb*, aced*, vlax-*, vla-*, AutoLISP functions, or any Autodesk.AutoCAD.* .NET namespace.
---

# ObjectARX API Lookup

Look up ObjectARX 2026 documentation using the oarx-docs MCP server tools.

## MCP Tools Available

Three tools from the `oarx-docs` MCP server:

### lookup_class — Exact name match

Use when you know the class or function name:

```
lookup_class("AcDbLine")
lookup_class("AcDbLine", guide="arxref")
lookup_class("acedCommand")
lookup_class("vlax-ename->vla-object", guide="AutoCAD-AutoLISP-Reference")
```

Returns all documentation chunks for the matched class/function. Tries exact title match first, falls back to semantic search.

### search_docs — Semantic search

Use for conceptual queries or when you do not know the exact name:

```
search_docs("how to create a custom entity")
search_docs("polyline vertex iteration", guide="arxdev")
search_docs("transaction commit rollback", guide="arxmgd_dev", limit=5)
```

Returns ranked results with relevance scores.

### list_guides — Available guides

Returns all 22 documentation guides. Use to discover which guide covers your topic.

## Guide Selection

| Language | API Reference | Developer Guide |
|----------|---------------|-----------------|
| C++ | `arxref` | `arxdev` |
| .NET (C#) | `arxmgd` | `arxmgd_dev` |
| AutoLISP | `AutoCAD-AutoLISP-Reference` | `AutoCAD-AutoLISP` |
| ActiveX/VBA | `AutoCAD-ActiveX-Reference` | `AutoCAD-ActiveX` |
| JavaScript | `AutoCAD-JavaScript-Reference` | `AutoCAD-JavaScript` |
| DXF format | `AutoCAD-DXF` | — |
| Customization | — | `AutoCAD-Customization` |
| Migration | — | `arxmgr` |
| Interop (C++/.NET) | — | `arxiop` |

## Lookup Workflow

1. **Known class/function name** → `lookup_class("ExactName", guide="best_guide")`
2. **Concept or pattern** → `search_docs("description", guide="best_guide", limit=5)`
3. **Unsure which guide** → omit the `guide` parameter to search all 22 guides
4. **Need more context** → follow up with `lookup_class` on specific classes found in search results
