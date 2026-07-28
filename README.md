# Doubao Search Skill

Doubao Search Skill wraps Volcengine Search Infinity / Doubao Search Custom API as a Chinese-first web search capability for OpenClaw and other agent runtimes.

It provides:

- A Codex/OpenClaw-compatible `SKILL.md`
- A dependency-free Python CLI for web/image search
- A helper for routing queries between Doubao Search and Tavily
- A wrapper for the official Volcengine MCP server that keeps API keys outside `openclaw.json`

## Files

```text
.
├── SKILL.md
├── agents/openai.yaml
├── runtime.conf
└── scripts/
    ├── doubao_search.py
    ├── run_official_mcp.sh
    └── search_router.py
```

## Requirements

- Python 3.10+ for the local CLI
- `uvx` for the official Volcengine MCP server
- A Volcengine Search Infinity API key, usually exposed as `ASK_ECHO_SEARCH_INFINITY_API_KEY`

Install `uv` / `uvx` if needed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Deploy To OpenClaw

Clone or copy this repository into an OpenClaw skills directory:

```bash
mkdir -p /root/.openclaw/workspace/skills
git clone https://github.com/bluefish96666-lab/doubao-search-skill.git \
  /root/.openclaw/workspace/skills/doubao-search
```

Make scripts executable:

```bash
chmod +x /root/.openclaw/workspace/skills/doubao-search/scripts/*.py
chmod +x /root/.openclaw/workspace/skills/doubao-search/scripts/*.sh
```

Store your Search Infinity key securely:

```bash
jq '.ask_echo_search_infinity_api_key = "YOUR_KEY_HERE"' \
  /root/.openclaw/secrets.local.json > /tmp/secrets.local.json
mv /tmp/secrets.local.json /root/.openclaw/secrets.local.json
```

Add `doubao-search` to the desired OpenClaw agent `skills` allowlist in:

```text
/root/.openclaw/openclaw.json
```

Then validate and restart:

```bash
openclaw config validate
openclaw skills check
openclaw gateway restart
```

## Configure Official Volcengine MCP In OpenClaw

Use the local wrapper so the API key stays in `secrets.local.json`:

```bash
openclaw mcp set mcp-server-askecho-search-infinity '{
  "command": "/root/.openclaw/workspace/skills/doubao-search/scripts/run_official_mcp.sh",
  "args": []
}'

openclaw mcp reload
openclaw mcp probe mcp-server-askecho-search-infinity
```

The official MCP server exposes a `web_search`-style tool.

## Configure MCP In Other Agents

For Cursor, Claude Desktop, Codex, or any MCP-compatible client, use the official Volcengine MCP server directly:

```json
{
  "mcpServers": {
    "mcp-server-askecho-search-infinity": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/volcengine/mcp-server#subdirectory=server/mcp_server_askecho_search_infinity",
        "mcp-server-askecho-search-infinity"
      ],
      "env": {
        "VOLCENGINE_ACCESS_KEY": "",
        "VOLCENGINE_SECRET_KEY": "",
        "ASK_ECHO_SEARCH_INFINITY_API_KEY": "YOUR_KEY_HERE"
      }
    }
  }
}
```

Authentication can use either:

- `ASK_ECHO_SEARCH_INFINITY_API_KEY`
- Volcengine `VOLCENGINE_ACCESS_KEY` + `VOLCENGINE_SECRET_KEY`

## Use The Local CLI

Search:

```bash
python3 scripts/doubao_search.py search "今天 AI 热点" --count 5
```

Recent search:

```bash
python3 scripts/doubao_search.py search "火山引擎 联网搜索" --time_range OneWeek
```

Image search:

```bash
python3 scripts/doubao_search.py search "豆包 logo" --search_type image --count 5
```

Authoritative sources:

```bash
python3 scripts/doubao_search.py search "国务院 最新政策" --auth_level 1
```

## Search Routing Policy

This skill uses the following routing policy:

| Query type | Source mix |
| --- | --- |
| Chinese/domestic questions | Doubao 70% + Tavily 30% |
| Overseas technical questions | Tavily 80% + Doubao 20% |
| Investment-critical conclusions | Call both and cross-validate |

Use the helper:

```bash
python3 scripts/search_router.py "英伟达财报后还能买入吗 估值 风险"
```

## Security Notes

- Do not commit API keys.
- Prefer environment variables, MCP client secret storage, or `/root/.openclaw/secrets.local.json`.
- `openclaw.json` should contain command/config references, not raw API keys.

## Validation

Run:

```bash
python3 /root/.codex/skills/.system/skill-creator/scripts/quick_validate.py .
python3 scripts/doubao_search.py --help
python3 scripts/search_router.py "latest MCP docs"
```
