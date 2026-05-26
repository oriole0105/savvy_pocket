"""
Hermes tool: savvy_pocket integration.
Exposes 3 tools: savvy_add_transaction, savvy_query_transactions, savvy_monthly_report.

Install: run hermes_tool/install.sh to symlink this file into hermes-agent/tools/
"""
import json
import os
import sys

import requests

# Avoid import error if registry isn't available (e.g. during testing)
try:
    sys.path.insert(0, os.path.expanduser("~/Documents/AI/hermes-agent"))
    from tools.registry import registry
    _REGISTRY_AVAILABLE = True
except ImportError:
    _REGISTRY_AVAILABLE = False
    registry = None

API_BASE = os.getenv("SAVVY_POCKET_URL", "http://127.0.0.1:8765")
_TIMEOUT = 8


def _call(method: str, path: str, **kwargs) -> str:
    try:
        r = requests.request(method, f"{API_BASE}{path}", timeout=_TIMEOUT, **kwargs)
        return r.text
    except requests.ConnectionError:
        return json.dumps({"error": "savvy_pocket_offline", "detail": "savvy_pocket 服務未啟動，請先執行 uvicorn app.main:app --port 8765"})


def _check() -> bool:
    try:
        return requests.get(f"{API_BASE}/health", timeout=2).ok
    except Exception:
        return False


# ── handlers ──────────────────────────────────────────────────────────────────

def _add_transaction(args: dict) -> str:
    return _call("POST", "/transactions", json=args)


def _query_transactions(args: dict) -> str:
    params = {}
    if args.get("from"):
        params["from"] = args["from"]
    if args.get("to"):
        params["to"] = args["to"]
    if args.get("category_prefix"):
        params["category_prefix"] = args["category_prefix"]
    if args.get("account"):
        params["account"] = args["account"]
    if args.get("tag"):
        params["tag"] = args["tag"]
    params["limit"] = args.get("limit", 50)
    return _call("GET", "/transactions", params=params)


def _monthly_report(args: dict) -> str:
    params = {}
    if args.get("month"):
        params["month"] = args["month"]
    if args.get("top_n"):
        params["top_n"] = args["top_n"]
    return _call("GET", "/reports/monthly", params=params)


# ── schemas ───────────────────────────────────────────────────────────────────

_ADD_SCHEMA = {
    "name": "savvy_add_transaction",
    "description": (
        "新增一筆收支記錄到 savvy_pocket。"
        "自然語言範例：『今天午餐牛肉麵 180』→ kind=expense, amount=180, category=餐飲/午餐。"
        "『老闆給薪水 60000 入活存』→ kind=income, amount=60000, account=活存, category=薪資。"
        "帳戶不存在時會回傳 did_you_mean 供修正。"
    ),
    "input_schema": {
        "type": "object",
        "required": ["amount", "kind", "account", "category"],
        "properties": {
            "amount": {"type": "number", "description": "金額，正數"},
            "kind": {"type": "string", "enum": ["expense", "income"]},
            "account": {"type": "string", "description": "帳戶名稱，如『現金』、『玉山卡』、『活存』"},
            "category": {"type": "string", "description": "分類路徑，格式『父/子』或單層，如『餐飲/午餐』、『交通』"},
            "occurred_at": {"type": "string", "description": "ISO 8601 或 YYYY-MM-DD；省略 = 今天"},
            "payee": {"type": "string", "description": "商家或付款對象"},
            "note": {"type": "string"},
            "tags": {"type": "array", "items": {"type": "string"}, "description": "標籤，如 ['出差', '報帳']"},
        },
    },
}

_QUERY_SCHEMA = {
    "name": "savvy_query_transactions",
    "description": (
        "查詢 savvy_pocket 交易明細。"
        "範例：『五月份餐飲』→ from=2026-05-01, to=2026-05-31, category_prefix=餐飲。"
        "『這週玉山卡刷了什麼』→ from=本週一, account=玉山卡。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "from": {"type": "string", "format": "date", "description": "YYYY-MM-DD"},
            "to": {"type": "string", "format": "date"},
            "category_prefix": {"type": "string"},
            "account": {"type": "string"},
            "tag": {"type": "string"},
            "limit": {"type": "integer", "default": 50},
        },
    },
}

_REPORT_SCHEMA = {
    "name": "savvy_monthly_report",
    "description": (
        "產出某月損益與分類佔比。"
        "範例：『五月花多少？分類前五名？』→ month=2026-05。"
        "省略 month = 本月。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "month": {"type": "string", "pattern": r"^\d{4}-\d{2}$", "description": "YYYY-MM；省略 = 本月"},
            "top_n": {"type": "integer", "default": 5},
        },
    },
}


_TRANSFER_SCHEMA = {
    "name": "savvy_transfer",
    "description": (
        "帳戶間轉帳。"
        "範例：『把 5000 從現金轉到活存』→ from_account=現金, to_account=活存, amount=5000。"
        "轉帳不計入收支報表。"
    ),
    "input_schema": {
        "type": "object",
        "required": ["from_account", "to_account", "amount"],
        "properties": {
            "from_account": {"type": "string", "description": "轉出帳戶名稱"},
            "to_account": {"type": "string", "description": "轉入帳戶名稱"},
            "amount": {"type": "number", "description": "金額，正數"},
            "occurred_at": {"type": "string", "description": "YYYY-MM-DD，省略 = 今天"},
            "note": {"type": "string"},
        },
    },
}

_BUDGET_CHECK_SCHEMA = {
    "name": "savvy_budget_check",
    "description": (
        "查詢目前各預算使用狀況。"
        "範例：『這個月餐飲還有多少預算？』→ 呼叫此 tool，找餐飲那筆。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {},
    },
}

_TREND_SCHEMA = {
    "name": "savvy_trend",
    "description": "查詢近 N 個月的收支趨勢。範例：『最近半年花費趨勢』→ months=6。",
    "input_schema": {
        "type": "object",
        "properties": {
            "months": {"type": "integer", "default": 6, "description": "幾個月，2-24"},
        },
    },
}


def _transfer(args: dict) -> str:
    return _call("POST", "/transfers", json=args)


def _budget_check(args: dict) -> str:
    return _call("GET", "/budgets/usage")


def _trend(args: dict) -> str:
    return _call("GET", "/reports/trend", params={"months": args.get("months", 6)})


# ── registration ──────────────────────────────────────────────────────────────

if _REGISTRY_AVAILABLE and registry is not None:
    registry.register(
        name="savvy_add_transaction",
        toolset="savvy-pocket",
        schema=_ADD_SCHEMA,
        handler=_add_transaction,
        check_fn=_check,
        description="新增一筆收支記錄。",
        emoji="💰",
        is_async=False,
    )
    registry.register(
        name="savvy_query_transactions",
        toolset="savvy-pocket",
        schema=_QUERY_SCHEMA,
        handler=_query_transactions,
        check_fn=_check,
        description="查詢交易明細。",
        emoji="🔍",
        is_async=False,
    )
    registry.register(
        name="savvy_monthly_report",
        toolset="savvy-pocket",
        schema=_REPORT_SCHEMA,
        handler=_monthly_report,
        check_fn=_check,
        description="產出月度損益報表。",
        emoji="📊",
        is_async=False,
    )
    registry.register(
        name="savvy_transfer",
        toolset="savvy-pocket",
        schema=_TRANSFER_SCHEMA,
        handler=_transfer,
        check_fn=_check,
        description="帳戶間轉帳。",
        emoji="🔁",
        is_async=False,
    )
    registry.register(
        name="savvy_budget_check",
        toolset="savvy-pocket",
        schema=_BUDGET_CHECK_SCHEMA,
        handler=_budget_check,
        check_fn=_check,
        description="查詢預算使用狀況。",
        emoji="📋",
        is_async=False,
    )
    registry.register(
        name="savvy_trend",
        toolset="savvy-pocket",
        schema=_TREND_SCHEMA,
        handler=_trend,
        check_fn=_check,
        description="近 N 月收支趨勢。",
        emoji="📈",
        is_async=False,
    )
