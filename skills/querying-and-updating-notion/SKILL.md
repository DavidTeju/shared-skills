---
name: querying-and-updating-notion
description: |
  REQUIRED before ANY Notion operation. Determines whether to use MCP tools or direct API.
  Use when: (1) about to use ANY Notion MCP tool (notion-search, notion-fetch, notion-update-page,
  notion-create-pages), (2) user asks to query, update, create, or organize Notion content,
  (3) need to list all items in a database (MCP CANNOT do this - only API can), (4) bulk
  updating 5+ pages (API is faster), (5) updating page icons/covers (only API supports this),
  (6) MCP search returns incomplete results, (7) user mentions "Notion" in any capacity.
  Covers: MCP vs API decision matrix, when MCP fails, property update formats, content editing
  approaches, hybrid workflow pattern, bulk operation scripts, API setup. CRITICAL: MCP cannot
  list database items - this is a common failure mode. Always check this skill first.
author: Claude Code
tags: [notion, mcp, api, database, bulk-operations, tooling, required-skill]
user-invocable: false
---

# Notion Tooling Instructions

## Problem

Claude Code has Notion MCP tools exposed in context, leading to defaulting to MCP for all
Notion operations. However, MCP has significant gaps that require using the direct Notion
REST API instead. Knowing when to use which tool is critical for efficient Notion automation.

## Context / Trigger Conditions

Use this skill when:

- Working with Notion databases or pages
- Need to list/query all items in a database
- Performing bulk updates on multiple pages
- Deciding between MCP tools and direct API calls
- MCP search returns incomplete results
- Need to update page icons or cover images

## Core Decision Matrix

| Task                                  | Use API | Use MCP | Why                                                 |
| ------------------------------------- | ------- | ------- | --------------------------------------------------- |
| **List ALL database items**           | ✅      | ❌      | MCP cannot do this - only has semantic search       |
| **Filter by property values**         | ✅      | ❌      | API has `POST /databases/{id}/query` with filters   |
| **Bulk property updates (10+ pages)** | ✅      | ⚠️      | API is scriptable, faster for bulk                  |
| **Semantic/AI search**                | ❌      | ✅      | MCP has embedding-based search, API is keyword-only |
| **Targeted content edits**            | ⚠️      | ✅      | MCP uses snippet matching, API needs block IDs      |
| **Update icon/cover**                 | ✅      | ❌      | MCP doesn't expose this                             |
| **Create rich content**               | ⚠️      | ✅      | MCP uses markdown, API needs verbose JSON. Load `notion-style-matching` for formatting. |
| **Search within page content**        | ❌      | ✅      | API only searches titles                            |

## 2025+ Data Sources Model & API-Created Views (verified 2026-06)

The API was upgraded (version `2025-09-03`+, current `2026-03-11`): a **database** is now a
container holding one or more **data sources**, and rows live under a data source, not the
database directly. Pass `Notion-Version: 2026-03-11`.

- **Create DB:** `POST /v1/databases` with `parent: {type:"page_id"}`, `title`, and
  `initial_data_source: {properties:{...}}`. Response returns the database `id` AND
  `data_sources: [{id, name}]` — capture the data source id.
- **Create row:** `POST /v1/pages` with `parent: {type:"data_source_id", data_source_id}`.
  Property *value* shapes are unchanged (`select:{name}`, `multi_select:[{name}]`, etc.).
- **Views ARE creatable via API** (contrary to older lore — this was the stale belief that
  burned a build): `POST /v1/views`. Required: `data_source_id` (what it shows) PLUS exactly
  one of `database_id` / `view_id` / `create_database` (where it lives). Omitting the location
  400s with *"Exactly one of database_id, view_id, or create_database must be provided."*
  Supports `filter`, `sorts`, and `configuration.group_by: {type, property_id, sort:{type:"manual"}}`
  at creation. Get `property_id`s via `GET /v1/data_sources/{id}`.

So a full DB + rows + grouped/filtered views can be built end-to-end via API, no UI step.
**Always verify API capability against official docs before claiming something "can't be done" —
Notion ships fast and memory goes stale.**

## Solution: The Hybrid Approach

### First: Assess the Task

Before using any Notion tool, ask:

1. Do I need ALL items from a database? → **Use API**
2. Am I updating 5+ pages? → **Consider API script**
3. Do I need to find something by meaning/context? → **Use MCP search**
4. Am I editing specific text in page content? → **Use MCP**

### API for Database Queries

When you need all items or filtered lists, use the direct API:

```python
import json
import urllib.request

API_KEY = 'your-notion-api-key'  # Store in .env
DATABASE_ID = 'your-database-id'

headers = {
    'Authorization': f'Bearer {API_KEY}',
    'Notion-Version': '2022-06-28',
    'Content-Type': 'application/json'
}

# Query with filters
payload = {
    "filter": {
        "and": [
            {"property": "Status", "status": {"equals": "To Do"}},
            {"property": "Category", "select": {"does_not_equal": "Work"}}
        ]
    },
    "page_size": 100
}

url = f'https://api.notion.com/v1/databases/{DATABASE_ID}/query'
# ... pagination handling for has_more/next_cursor
```

### API for Property Updates

API uses nested JSON structure:

```python
# Update Category (select) and Deadline (date)
payload = {
    "properties": {
        "Category": {
            "select": {"name": "Health"}
        },
        "Deadline": {
            "date": {"start": "2026-02-14"}
        }
    }
}

url = f'https://api.notion.com/v1/pages/{PAGE_ID}'
# PATCH request
```

### MCP for Search and Content Edits

MCP is superior for:

**Semantic Search:**

```
mcp__notion__notion-search with query="things about mental wellness"
→ Finds "therapy", "breathing exercises" even without exact keywords
```

**Targeted Content Edits:**

```json
{
  "page_id": "...",
  "command": "replace_content_range",
  "selection_with_ellipsis": "old text...end of section",
  "new_str": "new replacement text"
}
```

**Note:** If inserting links to other Notion pages, load `notion-page-link-syntax` - the URL format
differs between read (`{{url}}`) and write (`url`), and `<page>` MOVES pages while `<mention-page>` links.

### MCP for Verification

After API updates, use MCP fetch to verify (per CLAUDE.md instruction):

```
mcp__notion__notion-fetch with id="page-id"
→ Returns formatted markdown with updated properties
```

## Property Format Comparison

| Property Type | API Format                                         | MCP Format                                |
| ------------- | -------------------------------------------------- | ----------------------------------------- |
| Select        | `{"select": {"name": "Value"}}`                    | `"PropertyName": "Value"`                 |
| Multi-select  | `{"multi_select": [{"name": "A"}, {"name": "B"}]}` | `"PropertyName": "[\"A\", \"B\"]"`        |
| Date          | `{"date": {"start": "2026-02-14"}}`                | `"date:PropertyName:start": "2026-02-14"` |
| Checkbox      | `{"checkbox": true}`                               | `"PropertyName": "__YES__"`               |
| Number        | `{"number": 42}`                                   | `"PropertyName": 42`                      |

## Content Editing Comparison

### API Approach (Complex)

1. `GET /blocks/{page_id}/children` → Get all blocks with IDs
2. Find target block by searching text content
3. Extract block ID and type
4. Reconstruct full `rich_text` array with edits
5. `PATCH /blocks/{block_id}` with preserved annotations

Send only the changed block-body fields, not the complete GET response. For example,
patch `{"paragraph": {"rich_text": [...]}}` rather than echoing unrelated metadata.
The current API can return `paragraph.icon: null` but reject that same value in PATCH.
Preserve existing icons/colors by omitting unchanged fields; remove read-only
`plain_text` and `href` fields from rich-text payloads, then read the block back.

### MCP Approach (Simple)

1. Call `update-page` with `replace_content_range`
2. Provide start/end text snippet to match
3. Provide new text
4. Done - no block IDs needed

**WARNING:** If the page has child pages, load `notion-child-page-preservation` first - using
`replace_content` without preserving child page blocks will orphan or delete them.

## Linking to Assistant-Repo Files from Notion

**Never write a local filepath into Notion.** Notion gets read on phone and other devices
where `workspace/foo/README.md` is meaningless and unclickable. Always link to GitHub:

```
https://github.com/DavidTeju/personal_assistant_claude/blob/main/<path-from-repo-root>
```

Rules:

1. **Commit and push the file first.** An uncommitted file 404s. This is the common failure —
   you write the report, link it, and the link is dead because the commit never happened.
2. **The repo is private.** Femi is always signed in to GitHub, so the link works for him.
   Do *not* annotate links with "private repo" or "sign in to GitHub" caveats — it's noise.
3. **`curl` will return 404 on these URLs** even when the file exists, because curl is
   unauthenticated. Don't treat that as a broken link. Verify existence with:
   `gh api "repos/DavidTeju/personal_assistant_claude/contents/<path>?ref=main"`
4. Local `file:///...` and `obsidian://open?path=...` links are still correct when replying
   to Femi in the terminal. This rule applies specifically to content *stored in* Notion.

## Moving Pages Between Parents

**Critical gotcha:** `PATCH /pages/{id}` with a new `parent` field returns 200 OK but
**silently no-ops** — the page does not move. Use the dedicated move endpoint instead:

```python
# This does NOTHING (200 OK, no error, no move):
api('PATCH', f'/pages/{page_id}', {'parent': {'page_id': new_parent_id}})

# This actually moves the page:
api('POST', f'/pages/{page_id}/move', {'parent': {'page_id': new_parent_id}})
```

Both accept the same `{"parent": {...}}` body. Always re-fetch after move to verify —
the silent failure is the worst kind of bug to leave in a script.

## Recoloring Select Options

**Critical gotcha:** Notion API rejects color updates on existing select / multi-select
options, even when you supply the option's `id`. The error reads:

```
Cannot update color of select with id: <option-id>
```

Workaround when you need new colors on existing options:

1. Query the database and capture each row's current value for the property
2. PATCH the database with `{"PropertyName": null}` to drop the property
3. PATCH again to re-create the property with the desired colored options
4. Loop the saved rows and PATCH each to restore its value

Drop-and-recreate is the only path. Plan for the row-restore pass — a 50-row DB takes
~20 seconds at the standard 3 req/s rate limit.

## Images and galleries through the REST API

Verified October 6, 2026, with `Notion-Version: 2022-06-28`. Use this when the MCP connector
returns `401 API token is invalid`; `NOTION_API_KEY` in `~/scripts/.env` still works.

- Upload: `POST /v1/file_uploads` with `{filename, content_type}`, then a multipart `POST` of the
  file to `/v1/file_uploads/{id}/send`. Place it with an image block:
  `{"type":"image","image":{"type":"file_upload","file_upload":{"id":…},"caption":[…]}}`.
- Side-by-side screenshots: a `column_list` block whose `column` children each hold one image.
- An internal integration cannot create workspace-level pages. Create under a page it can already
  reach, and insert above existing child pages with the `after` field of
  `PATCH /v1/blocks/{id}/children`.
- Page mentions inside table cells are rich-text items of type `mention`. The API read them back
  with `plain_text` "Untitled" straight after creation, so compare the mention's page ID, not its
  text, when verifying.

## API Setup Requirements

1. Create Notion integration at https://www.notion.so/my-integrations
2. Get API key (starts with `ntn_` or `secret_`)
3. Share database/pages with the integration (Connections → Connect to)
4. Store API key securely (`.env` file, add to `.gitignore`)

## Verification

- API database query returns all expected items with pagination
- API property updates reflected when fetching page via MCP
- MCP search returns semantically relevant results
- MCP content edits preserve surrounding content
- After content updates, verify child pages still exist if they existed before (check for `<page>` blocks)

## Example: Bulk Task Organization

**Goal:** Update 67 tasks with categories and deadlines

**Approach:**

1. **API** - Query database for all To Do/Doing tasks (MCP can't list all)
2. **API** - Script to PATCH each page with Category and Deadline properties
3. **MCP** - Fetch sample pages to verify updates worked

```python
# Bulk update script pattern
for task in all_tasks:
    if task['needs_category'] or task['needs_deadline']:
        payload = {"properties": {}}
        if task['needs_category']:
            payload["properties"]["Category"] = {"select": {"name": assigned_category}}
        if task['needs_deadline']:
            payload["properties"]["Deadline"] = {"date": {"start": assigned_date}}

        # PATCH https://api.notion.com/v1/pages/{task['id']}
```

## Notes

- **Rate limits:** API allows ~3 requests/second (180/min). MCP has same limits.
- **Database sharing:** API integration must have database shared with it explicitly
- **MCP semantic search:** Works across workspace + connected apps (Slack, Drive, etc.)
- **API search:** Only matches page/database titles, not content
- **Block IDs:** API content edits need block IDs; these change if content is restructured

## Anti-Patterns

- ❌ Using MCP search repeatedly trying to find all database items
- ❌ Making 50+ individual MCP update calls when API script would be faster
- ❌ Using API block editing for simple text replacements
- ❌ Assuming MCP can do everything the API can
- ❌ Using `replace_content` on pages with child pages (see `notion-child-page-preservation`)
- ❌ Copying URL format from fetched content into write calls (see `notion-page-link-syntax`)

## References

- [Notion API Documentation](https://developers.notion.com/reference)
- [Notion MCP Supported Tools](https://developers.notion.com/docs/mcp-supported-tools)
- [Notion MCP Server GitHub - Issue #115](https://github.com/makenotion/notion-mcp-server/issues/115) - Database query gap
- [Notion MCP vs API Blog](https://www.notion.com/blog/notions-hosted-mcp-server-an-inside-look)
