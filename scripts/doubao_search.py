#!/usr/bin/env python3
"""CLI for Volcengine Doubao Search Custom API.

The client intentionally has no third-party dependencies so it can run in a
plain OpenClaw host. It normalizes the upstream response into a Tavily-like
JSON shape while preserving the original payload under `raw`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_BASE_URL = "https://open.feedcoopapi.com"
SEARCH_PATH = "/search_api/web_search"
DEFAULT_SECRETS_PATH = Path("/root/.openclaw/secrets.local.json")
TIME_RANGE_SHORTCUTS = {"OneDay", "OneWeek", "OneMonth", "OneYear"}
DATE_RANGE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})$")


def load_openclaw_secret(name: str, secrets_path: Path = DEFAULT_SECRETS_PATH) -> str | None:
    if not secrets_path.exists():
        return None
    try:
        data = json.loads(secrets_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    value = data.get(name)
    return value.strip() if isinstance(value, str) and value.strip() else None


def resolve_api_key(args: argparse.Namespace) -> str:
    candidates = [
        getattr(args, "api_key", None),
        os.environ.get("DOUBAO_API_KEY"),
        os.environ.get("ASK_ECHO_SEARCH_INFINITY_API_KEY"),
        load_openclaw_secret("doubao_search_api_key"),
        load_openclaw_secret("ask_echo_search_infinity_api_key"),
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    raise SystemExit(
        "Missing Doubao Search API key. Set DOUBAO_API_KEY, "
        "ASK_ECHO_SEARCH_INFINITY_API_KEY, or secrets.local.json:doubao_search_api_key."
    )


def validate_time_range(value: str | None) -> str | None:
    if not value:
        return None
    if value in TIME_RANGE_SHORTCUTS:
        return value
    match = DATE_RANGE_RE.match(value)
    if not match:
        raise SystemExit(
            "--time_range must be OneDay/OneWeek/OneMonth/OneYear or YYYY-MM-DD..YYYY-MM-DD"
        )
    start_text, end_text = match.groups()
    start = datetime.strptime(start_text, "%Y-%m-%d")
    end = datetime.strptime(end_text, "%Y-%m-%d")
    if start > end:
        raise SystemExit("--time_range start date cannot be after end date")
    return value


def build_payload(args: argparse.Namespace) -> dict[str, Any]:
    query = args.query.strip()
    if not query:
        raise SystemExit("query cannot be empty")
    if len(query) > 100:
        raise SystemExit("query must be 1-100 characters")

    search_type = args.search_type
    if search_type not in {"web", "image"}:
        raise SystemExit("--search_type must be web or image")

    max_count = 50 if search_type == "web" else 5
    if args.count < 1 or args.count > max_count:
        raise SystemExit(f"--count must be between 1 and {max_count} for {search_type} search")

    if args.auth_level not in {0, 1}:
        raise SystemExit("--auth_level must be 0 or 1")

    payload: dict[str, Any] = {
        "Query": query,
        "SearchType": search_type,
        "Count": args.count,
    }

    if search_type == "web":
        payload["NeedSummary"] = True
        time_range = validate_time_range(args.time_range)
        if time_range:
            payload["TimeRange"] = time_range
        if args.auth_level:
            payload["Filter"] = {"AuthInfoLevel": args.auth_level}

    return payload


def normalize_item(item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {"raw": item}

    def first(*names: str) -> Any:
        for name in names:
            if name in item:
                return item[name]
        return None

    return {
        "title": first("Title", "title"),
        "url": first("Url", "url"),
        "snippet": first("Snippet", "snippet"),
        "summary": first("Summary", "summary"),
        "siteName": first("SiteName", "siteName"),
        "publishTime": first("PublishTime", "publishTime"),
        "content": first("Content", "content"),
        "logoUrl": first("LogoUrl", "logoUrl"),
        "rankScore": first("RankScore", "rankScore"),
        "id": first("Id", "id"),
        "sortId": first("SortId", "sortId"),
        "raw": item,
    }


def normalize_response(query: str, payload: dict[str, Any], data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {"query": query, "results": [], "raw": data}
    result_obj = data.get("Result") if isinstance(data.get("Result"), dict) else {}
    raw_results = data.get("Results", data.get("results"))
    if raw_results is None:
        if payload.get("SearchType") == "image":
            raw_results = result_obj.get("ImageResults")
        else:
            raw_results = result_obj.get("WebResults")
    if raw_results is None:
        raw_results = []
    results = [normalize_item(item) for item in raw_results] if isinstance(raw_results, list) else []
    return {
        "query": query,
        "searchType": payload.get("SearchType"),
        "count": payload.get("Count"),
        "resultCount": result_obj.get("ResultCount", len(results)),
        "results": results,
        "raw": data,
    }


def post_json(url: str, api_key: str, payload: dict[str, Any], timeout: int) -> Any:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "X-Traffic-Tag": "openclaw_doubao_search_skill",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Doubao API error ({exc.code}): {detail[:1000]}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"Doubao API connection error: {exc}") from exc

    try:
        return json.loads(text) if text else {}
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Doubao API returned non-JSON response: {text[:1000]}") from exc


def cmd_search(args: argparse.Namespace) -> None:
    api_key = resolve_api_key(args)
    base_url = (args.base_url or os.environ.get("DOUBAO_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    payload = build_payload(args)
    data = post_json(f"{base_url}{SEARCH_PATH}", api_key, payload, args.timeout)
    output = data if args.raw else normalize_response(args.query, payload, data)
    print(json.dumps(output, ensure_ascii=False, indent=2))


def cmd_mcp_config(args: argparse.Namespace) -> None:
    search_key = args.search_key or "${ASK_ECHO_SEARCH_INFINITY_API_KEY}"
    config = {
        "command": "uvx",
        "args": [
            "--from",
            "git+https://github.com/volcengine/mcp-server#subdirectory=server/mcp_server_askecho_search_infinity",
            "mcp-server-askecho-search-infinity",
        ],
        "env": {
            "VOLCENGINE_ACCESS_KEY": args.access_key or "",
            "VOLCENGINE_SECRET_KEY": args.secret_key or "",
            "ASK_ECHO_SEARCH_INFINITY_API_KEY": search_key,
        },
    }
    if args.transport:
        config["args"].extend(["-t", args.transport])
    print(json.dumps(config, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Volcengine Doubao Search Custom API client")
    subparsers = parser.add_subparsers(dest="command", required=True)

    search = subparsers.add_parser("search", help="Run web/image search")
    search.add_argument("query")
    search.add_argument("--count", type=int, default=10)
    search.add_argument("--search_type", choices=["web", "image"], default="web")
    search.add_argument("--time_range")
    search.add_argument("--auth_level", type=int, choices=[0, 1], default=0)
    search.add_argument("--api_key")
    search.add_argument("--base_url")
    search.add_argument("--timeout", type=int, default=30)
    search.add_argument("--raw", action="store_true", help="Print upstream response without normalization")
    search.set_defaults(func=cmd_search)

    mcp_config = subparsers.add_parser("mcp-config", help="Print OpenClaw MCP server JSON")
    mcp_config.add_argument("--search_key")
    mcp_config.add_argument("--access_key")
    mcp_config.add_argument("--secret_key")
    mcp_config.add_argument("--transport", choices=["stdio", "sse", "streamable-http"])
    mcp_config.set_defaults(func=cmd_mcp_config)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
