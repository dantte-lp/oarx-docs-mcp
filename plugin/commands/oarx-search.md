---
description: Semantic search across ObjectARX 2026 documentation (22 guides, 89K+ chunks)
argument-hint: Search query (e.g., "create custom entity", "selection set filters")
---

Search the ObjectARX 2026 documentation for the given query.

## Steps

1. Call the `search_docs` MCP tool with the provided query and `limit=10`
2. Present results as a numbered list:
   - Title and guide name
   - Relevance score (percentage)
   - Key excerpt from the text (first 200 characters)
3. If results span multiple guides, group by guide for clarity
4. Suggest follow-up actions:
   - `lookup_class("ClassName")` for specific classes mentioned in results
   - Narrower `search_docs` with a guide filter for more targeted results
