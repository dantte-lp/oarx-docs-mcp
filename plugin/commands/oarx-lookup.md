---
description: Look up ObjectARX class or function documentation by name
argument-hint: Class or function name (e.g., AcDbLine, acedCommand, vl-cmdf)
---

Look up documentation for the specified ObjectARX class or function.

## Steps

1. Call the `lookup_class` MCP tool with the provided class/function name
2. If results are found, present them as structured documentation:
   - Class/function name and guide source
   - Full documentation text
   - If multiple chunks, combine them in logical order
3. If no exact match, call `search_docs` with the name as a semantic query (limit=5)
4. Present the best matching results with relevance scores
5. Suggest related lookups if the class has obvious parent classes or related functions
