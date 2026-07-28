#!/usr/bin/env python3
"""Route search questions between Doubao Search and Tavily."""

from __future__ import annotations

import argparse
import json
import re


INVESTMENT_RE = re.compile(
    r"(投资|股票|港股|美股|A股|财报|估值|目标价|买入|卖出|持仓|基金|ETF|债券|期权|earnings|valuation|stock|shares|equity|price target|10-k|10-q)",
    re.IGNORECASE,
)
TECH_RE = re.compile(
    r"(api|sdk|github|python|javascript|typescript|rust|go|java|kubernetes|docker|linux|openai|anthropic|mcp|cursor|codex|bug|error|stack trace|RFC|PEP|docs|documentation)",
    re.IGNORECASE,
)
CHINA_RE = re.compile(
    r"[\u4e00-\u9fff]|(中国|国内|大陆|北京|上海|深圳|广州|杭州|政策|抖音|头条|火山|豆包|A股)",
    re.IGNORECASE,
)


def classify(query: str) -> dict[str, object]:
    is_investment = bool(INVESTMENT_RE.search(query))
    is_tech = bool(TECH_RE.search(query))
    is_china = bool(CHINA_RE.search(query))

    if is_investment:
        return {
            "route": "investment_cross_check",
            "mix": {"doubao": 50, "tavily": 50},
            "actions": [
                "Call Doubao Search",
                "Call Tavily",
                "Cross-validate dates, issuer credibility, and claim consistency",
            ],
            "reason": "投资关键结论必须双源交叉验证",
        }

    if is_tech and not is_china:
        return {
            "route": "overseas_technical",
            "mix": {"tavily": 80, "doubao": 20},
            "actions": ["Lead with Tavily", "Use Doubao as secondary check"],
            "reason": "海外技术问题优先英文技术资料与官方文档",
        }

    if is_china:
        return {
            "route": "chinese_domestic",
            "mix": {"doubao": 70, "tavily": 30},
            "actions": ["Lead with Doubao Search", "Use Tavily for corroboration"],
            "reason": "中文国内问题优先国内搜索覆盖",
        }

    return {
        "route": "general_balanced",
        "mix": {"tavily": 60, "doubao": 40},
        "actions": ["Use Tavily first", "Use Doubao when Chinese/local context may matter"],
        "reason": "未命中特定策略，采用通用均衡策略",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Choose Doubao/Tavily search mix for a query")
    parser.add_argument("query")
    args = parser.parse_args()
    print(json.dumps(classify(args.query), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
