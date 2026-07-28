---
name: doubao-search
description: Search the web through Volcengine Doubao Search Custom API / 火山引擎联网搜索 Custom 版. Use when Codex needs Chinese-first current web search, ByteDance/Doubao search results, image search, recent Chinese news, domestic sources, or a Tavily-like web_search fallback backed by Volcengine.
---

# Doubao Search

## Overview

Use this skill to call Volcengine Search Infinity / Doubao Search Custom API as a Tavily-like `web_search` source. Prefer it for Chinese/domestic web queries, recent China news, ByteDance ecosystem topics, and cases where Tavily quota is exhausted or less suitable for Chinese sources.

## Local CLI

Run the bundled Python client:

```bash
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/doubao_search.py search "query" --count 10
```

Common options:

```bash
# Web search, returns normalized JSON with query/results.
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/doubao_search.py search "今天 AI 热点" --count 5

# Recent-only filters.
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/doubao_search.py search "火山引擎 联网搜索" --time_range OneWeek
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/doubao_search.py search "618 电商政策" --time_range 2026-06-01..2026-06-20

# Image search.
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/doubao_search.py search "豆包 logo" --search_type image --count 5

# More authoritative web results.
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/doubao_search.py search "国务院 最新政策" --auth_level 1
```

Output is JSON. Normalized result fields include `title`, `url`, `snippet`, `summary`, `siteName`, `publishTime`, `content`, `logoUrl`, and `rankScore` when the upstream returns them.

## Search Routing Policy

Apply this routing policy when choosing between Doubao Search and Tavily:

| Query type | Source mix |
| --- | --- |
| 中文国内问题 | Doubao 70% + Tavily 30% |
| 海外技术问题 | Tavily 80% + Doubao 20% |
| 投资关键结论 | Call both Doubao and Tavily, then cross-validate before stating conclusions |

Operational rules:

- For Chinese/domestic questions, lead with Doubao Search for source discovery and use Tavily to catch non-mainland or global corroboration.
- For overseas technical questions, lead with Tavily for documentation, GitHub, standards, and English web coverage; use Doubao as a secondary check for Chinese translations or local discussions.
- For investment-critical conclusions, never rely on one search backend. Compare source dates, issuer credibility, and whether both engines independently support the same claim. If they conflict, report the conflict instead of forcing a conclusion.
- Keep source provenance visible in the answer: label findings as `Doubao`, `Tavily`, or `Both`.

Use the router helper when the classification is not obvious:

```bash
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/search_router.py "问题文本"
```

## Credentials

The search API key is separate from the regular Ark / Agent Plan model API key.

Key lookup order:

1. `--api_key`
2. `DOUBAO_API_KEY`
3. `ASK_ECHO_SEARCH_INFINITY_API_KEY`
4. `/root/.openclaw/secrets.local.json` key `doubao_search_api_key`
5. `/root/.openclaw/secrets.local.json` key `ask_echo_search_infinity_api_key`

Default base URL is `https://open.feedcoopapi.com`. Override with `--base_url` or `DOUBAO_BASE_URL`.

The local CLI follows the public Search Custom HTTP shape used by community MCP clients. For official MCP integration, use the UVX config below.

## MCP

For OpenClaw MCP, use the official Volcengine MCP server. It supports `stdio` by default and can also run `sse` or `streamable-http` when started manually. Authentication can use either Volcengine AK/SK or `ASK_ECHO_SEARCH_INFINITY_API_KEY`.

```bash
openclaw mcp set mcp-server-askecho-search-infinity '{
  "command": "uvx",
  "args": [
    "--from",
    "git+https://github.com/volcengine/mcp-server#subdirectory=server/mcp_server_askecho_search_infinity",
    "mcp-server-askecho-search-infinity"
  ],
  "env": {
    "VOLCENGINE_ACCESS_KEY": "",
    "VOLCENGINE_SECRET_KEY": "",
    "ASK_ECHO_SEARCH_INFINITY_API_KEY": "<your Search Infinity API key>"
  }
}'
openclaw mcp reload
```

Generate the same config locally:

```bash
python3 /root/.openclaw/workspace/skills/doubao-search/scripts/doubao_search.py mcp-config
```

On this OpenClaw host, prefer the local wrapper so the API key stays in `secrets.local.json` instead of `openclaw.json`:

```bash
openclaw mcp set mcp-server-askecho-search-infinity '{
  "command": "/root/.openclaw/workspace/skills/doubao-search/scripts/run_official_mcp.sh",
  "args": []
}'
openclaw mcp reload
```

Typical MCP tool schema:

```json
{
  "name": "web_search",
  "arguments": {
    "query": "search query, 1-100 chars",
    "count": 10,
    "searchType": "web",
    "timeRange": "OneWeek",
    "authLevel": 0
  }
}
```

`searchType` is `web` or `image`. `timeRange` is `OneDay`, `OneWeek`, `OneMonth`, `OneYear`, or `YYYY-MM-DD..YYYY-MM-DD`. `authLevel` is `0` or `1`.

## Official Skill

Volcengine also publishes an official skill:

```bash
npx skills add https://skills.volces.com/skills/bytedance/agentkit-samples -s byted-web-search
```

Use that official skill directly when the host supports `npx skills add`. Keep this `doubao-search` skill as the local OpenClaw wrapper and operational notes.

## Fallback

If Doubao Search returns an auth, quota, or service error, report it and fall back to Tavily/AnySearch only when the user accepts the source tradeoff. Do not silently mix sources in the same result set unless the user asks for cross-source comparison.
