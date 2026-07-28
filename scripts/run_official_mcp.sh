#!/usr/bin/env bash
set -euo pipefail

SECRET_FILE="${OPENCLAW_SECRETS_FILE:-/root/.openclaw/secrets.local.json}"

if [[ -z "${ASK_ECHO_SEARCH_INFINITY_API_KEY:-}" ]]; then
  ASK_ECHO_SEARCH_INFINITY_API_KEY="$(
    python3 - "$SECRET_FILE" <<'PY'
import json
import sys

path = sys.argv[1]
with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)
print(data.get("ask_echo_search_infinity_api_key", ""))
PY
  )"
  export ASK_ECHO_SEARCH_INFINITY_API_KEY
fi

exec uvx \
  --from "git+https://github.com/volcengine/mcp-server#subdirectory=server/mcp_server_askecho_search_infinity" \
  mcp-server-askecho-search-infinity "$@"
