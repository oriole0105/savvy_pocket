"""savvy — CLI for savvy_pocket accounting service."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from typing import Optional

import httpx
import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(name="savvy", help="savvy_pocket 個人記帳 CLI", no_args_is_help=True)
account_app = typer.Typer(help="帳戶管理", no_args_is_help=True)
category_app = typer.Typer(help="分類管理", no_args_is_help=True)
budget_app = typer.Typer(help="預算管理", no_args_is_help=True)
scheduled_app = typer.Typer(help="排程交易管理", no_args_is_help=True)
fx_app = typer.Typer(help="匯率管理", no_args_is_help=True)
app.add_typer(account_app, name="account")
app.add_typer(category_app, name="category")
app.add_typer(budget_app, name="budget")
app.add_typer(scheduled_app, name="scheduled")
app.add_typer(fx_app, name="fx")

console = Console()
BASE_URL = "http://127.0.0.1:8765"


def api(method: str, path: str, **kwargs):
    try:
        r = httpx.request(method, f"{BASE_URL}{path}", timeout=5, **kwargs)
        r.raise_for_status()
        return r.json()
    except httpx.ConnectError:
        console.print("[red]❌ savvy_pocket 服務未啟動。請執行 uv run uvicorn app.main:app --port 8765[/red]")
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        data = e.response.json()
        console.print(f"[red]❌ {data.get('detail', e.response.text)}[/red]")
        if data.get("did_you_mean"):
            console.print(f"[yellow]你是說：{', '.join(data['did_you_mean'])}？[/yellow]")
        sys.exit(1)


# ── add ───────────────────────────────────────────────────────────────────────

@app.command("add")
def add_transaction(
    amount: float = typer.Option(..., "--amount", "-a", help="金額（正數）"),
    kind: str = typer.Option("expense", "--kind", "-k", help="expense / income"),
    account: str = typer.Option("現金", "--account", "-c", help="帳戶名稱"),
    category: str = typer.Option(..., "--category", "-cat", help="分類路徑，如 餐飲/午餐"),
    note: Optional[str] = typer.Option(None, "--note", "-n"),
    payee: Optional[str] = typer.Option(None, "--payee", "-p"),
    tag: Optional[str] = typer.Option(None, "--tag", help="多個以逗號分隔"),
    date_str: Optional[str] = typer.Option(None, "--date", "-d", help="YYYY-MM-DD，預設今天"),
    output_json: bool = typer.Option(False, "--json", help="輸出原始 JSON"),
):
    payload = {
        "amount": amount, "kind": kind, "account": account,
        "category": category, "note": note, "payee": payee,
        "tags": [t.strip() for t in tag.split(",")] if tag else [],
    }
    if date_str:
        payload["occurred_at"] = date_str + "T12:00:00"
    data = api("POST", "/transactions", json=payload)
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    sign = "💸" if kind == "expense" else "💰"
    console.print(f"{sign} [green]已記錄[/green] {data['category']['full_path']} / ${data['amount']:,.0f} / {data['account']['name']}")
    if data.get("today_category_total"):
        console.print(f"   今日 {data['category']['full_path']} 累計 ${data['today_category_total']:,.0f}")


# ── ls ────────────────────────────────────────────────────────────────────────

@app.command("ls")
def list_transactions(
    month: Optional[str] = typer.Option(None, "--month", "-m", help="YYYY-MM"),
    from_date: Optional[str] = typer.Option(None, "--from"),
    to_date: Optional[str] = typer.Option(None, "--to"),
    category: Optional[str] = typer.Option(None, "--category"),
    account: Optional[str] = typer.Option(None, "--account"),
    tag: Optional[str] = typer.Option(None, "--tag"),
    limit: int = typer.Option(30, "--limit"),
    output_json: bool = typer.Option(False, "--json"),
):
    params: dict = {"limit": limit}
    if month:
        y, m = int(month[:4]), int(month[5:7])
        import calendar
        _, last_day = calendar.monthrange(y, m)
        params["from"] = f"{month}-01"
        params["to"] = f"{month}-{last_day:02d}"
    if from_date:
        params["from"] = from_date
    if to_date:
        params["to"] = to_date
    if category:
        params["category_prefix"] = category
    if account:
        params["account"] = account
    if tag:
        params["tag"] = tag

    data = api("GET", "/transactions", params=params)
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("ID", style="dim", width=6)
    table.add_column("日期", width=12)
    table.add_column("類型", width=6)
    table.add_column("金額", justify="right", width=10)
    table.add_column("帳戶", width=10)
    table.add_column("分類", width=16)
    table.add_column("備註", width=20)
    for tx in data:
        dt = tx["occurred_at"][:10]
        sign = "💸" if tx["kind"] == "expense" else "💰"
        table.add_row(
            str(tx["id"]), dt, sign,
            f"${tx['amount']:,.0f}", tx["account"]["name"],
            tx["category"]["full_path"],
            tx.get("payee") or tx.get("note") or "",
        )
    console.print(table)
    console.print(f"共 {len(data)} 筆")


# ── balance ───────────────────────────────────────────────────────────────────

@app.command("balance")
def balance(output_json: bool = typer.Option(False, "--json")):
    data = api("GET", "/reports/balance")
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("帳戶", width=14)
    table.add_column("類型", width=12)
    table.add_column("餘額", justify="right", width=14)
    for acc in data["accounts"]:
        color = "green" if acc["balance"] >= 0 else "red"
        table.add_row(acc["name"], acc["type"], f"[{color}]${acc['balance']:,.2f}[/{color}]")
    console.print(table)
    console.print(f"[bold]總計：${data['total_balance']:,.2f}[/bold]")


# ── report ────────────────────────────────────────────────────────────────────

@app.command("report")
def report(
    month: Optional[str] = typer.Option(None, "--month", "-m", help="YYYY-MM，預設本月"),
    top_n: int = typer.Option(5, "--top"),
    output_json: bool = typer.Option(False, "--json"),
):
    params = {"top_n": top_n}
    if month:
        params["month"] = month
    data = api("GET", "/reports/monthly", params=params)
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    console.print(f"\n[bold]📊 {data['month']} 月報[/bold]")
    console.print(f"  收入 ${data['total_income']:,.0f}   支出 ${data['total_expense']:,.0f}   "
                  f"{'[green]結餘' if data['net'] >= 0 else '[red]赤字'} ${abs(data['net']):,.0f}[/]")
    if data["top_expense_categories"]:
        console.print("\n支出分類：")
        for i, c in enumerate(data["top_expense_categories"], 1):
            bar = "█" * int(c["percentage"] / 5)
            console.print(f"  {i}. {c['category']:<12} ${c['amount']:>8,.0f}  {c['percentage']:5.1f}%  {bar}")
    if data["top_income_categories"]:
        console.print("\n收入分類：")
        for i, c in enumerate(data["top_income_categories"], 1):
            console.print(f"  {i}. {c['category']:<12} ${c['amount']:>8,.0f}  {c['percentage']:5.1f}%")


# ── account sub-commands ──────────────────────────────────────────────────────

@account_app.command("ls")
def account_ls(output_json: bool = typer.Option(False, "--json")):
    data = api("GET", "/accounts")
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    table = Table(header_style="bold cyan")
    table.add_column("ID"), table.add_column("名稱"), table.add_column("類型"), table.add_column("餘額", justify="right")
    for a in data:
        color = "green" if a["balance"] >= 0 else "red"
        table.add_row(str(a["id"]), a["name"], a["type"], f"[{color}]${a['balance']:,.2f}[/{color}]")
    console.print(table)


@account_app.command("add")
def account_add(
    name: str = typer.Argument(...),
    type_: str = typer.Option("payment", "--type", help="payment/credit_card/asset/liability"),
    opening_balance: float = typer.Option(0.0, "--balance"),
    currency: str = typer.Option("TWD", "--currency", help="幣別代碼，如 TWD/JPY/USD"),
):
    data = api("POST", "/accounts", json={"name": name, "type": type_, "opening_balance": opening_balance, "currency": currency})
    console.print(f"✅ 帳戶 [{data['name']}]（{data['currency']}）已建立")


# ── category sub-commands ─────────────────────────────────────────────────────

@category_app.command("ls")
def category_ls(output_json: bool = typer.Option(False, "--json")):
    data = api("GET", "/categories")
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    for cat in data:
        icon = "💸" if cat["kind"] == "expense" else "💰"
        console.print(f"{icon} {cat['name']}")
        for child in cat.get("children", []):
            console.print(f"    └ {child['name']}")


@category_app.command("add")
def category_add(
    name: str = typer.Argument(...),
    kind: str = typer.Option("expense", "--kind", help="income/expense"),
    parent_id: Optional[int] = typer.Option(None, "--parent-id"),
):
    data = api("POST", "/categories", json={"name": name, "kind": kind, "parent_id": parent_id})
    console.print(f"✅ 分類 [{data['full_path']}] 已建立")


# ── transfer ──────────────────────────────────────────────────────────────────

@app.command("transfer")
def do_transfer(
    from_acct: str = typer.Option(..., "--from", help="轉出帳戶"),
    to_acct: str = typer.Option(..., "--to", help="轉入帳戶"),
    amount: float = typer.Option(..., "--amount", "-a"),
    note: Optional[str] = typer.Option(None, "--note"),
    date_str: Optional[str] = typer.Option(None, "--date", "-d", help="YYYY-MM-DD"),
    output_json: bool = typer.Option(False, "--json"),
):
    payload = {"from_account": from_acct, "to_account": to_acct, "amount": amount, "note": note}
    if date_str:
        payload["occurred_at"] = date_str + "T12:00:00"
    data = api("POST", "/transfers", json=payload)
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    console.print(f"🔁 [green]轉帳完成[/green]  {data['from_account']} → {data['to_account']}  ${data['amount']:,.0f}")
    console.print(f"   {data['from_account']} 餘額: ${data['from_balance_after']:,.2f}")
    console.print(f"   {data['to_account']} 餘額: ${data['to_balance_after']:,.2f}")


# ── trend ─────────────────────────────────────────────────────────────────────

@app.command("trend")
def show_trend(
    months: int = typer.Option(6, "--months", "-m"),
    output_json: bool = typer.Option(False, "--json"),
):
    data = api("GET", "/reports/trend", params={"months": months})
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    table = Table(header_style="bold cyan", show_header=True)
    table.add_column("月份", width=10)
    table.add_column("收入", justify="right", width=12)
    table.add_column("支出", justify="right", width=12)
    table.add_column("結餘", justify="right", width=12)
    for m in data["months"]:
        color = "green" if m["net"] >= 0 else "red"
        table.add_row(m["month"], f"${m['income']:,.0f}", f"${m['expense']:,.0f}",
                      f"[{color}]${m['net']:,.0f}[/{color}]")
    console.print(table)


# ── budget sub-commands ───────────────────────────────────────────────────────

@budget_app.command("ls")
def budget_ls(output_json: bool = typer.Option(False, "--json")):
    data = api("GET", "/budgets/usage")
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    table = Table(header_style="bold cyan")
    table.add_column("分類", width=14), table.add_column("期間", width=8)
    table.add_column("預算", justify="right", width=10), table.add_column("已用", justify="right", width=10)
    table.add_column("剩餘", justify="right", width=10), table.add_column("使用率", justify="right", width=8)
    for b in data:
        color = "red" if b["over_budget"] else ("yellow" if b["percentage"] > 80 else "green")
        table.add_row(
            b["category"], b["period"],
            f"${b['budgeted']:,.0f}", f"${b['spent']:,.0f}",
            f"[{color}]${b['remaining']:,.0f}[/{color}]",
            f"[{color}]{b['percentage']:.1f}%[/{color}]",
        )
    console.print(table)


@budget_app.command("set")
def budget_set(
    category: str = typer.Argument(...),
    amount: float = typer.Option(..., "--amount", "-a"),
    period: str = typer.Option("month", "--period", help="month/quarter/year"),
    rollover: bool = typer.Option(False, "--rollover"),
):
    data = api("POST", "/budgets", json={"category": category, "amount": amount, "period": period, "rollover": rollover})
    console.print(f"✅ 預算設定：{data['category']} {data['period']} ${data['amount']:,.0f}")


# ── scheduled sub-commands ───────────────────────────────────────────────────

@scheduled_app.command("ls")
def scheduled_ls(output_json: bool = typer.Option(False, "--json")):
    data = api("GET", "/scheduled")
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    table = Table(header_style="bold cyan")
    table.add_column("ID", width=5), table.add_column("名稱", width=16)
    table.add_column("頻率", width=8), table.add_column("下次", width=12)
    table.add_column("模式", width=8), table.add_column("內容", width=30)
    for s in data:
        active_icon = "✅" if s["active"] else "⏸"
        table.add_row(
            str(s["id"]), f"{active_icon} {s['name']}",
            f"{s['interval']}x{s['freq']}", s["next_due"][:10],
            s["mode"], s["template_summary"],
        )
    console.print(table)


@scheduled_app.command("add")
def scheduled_add(
    name: str = typer.Option(..., "--name"),
    amount: float = typer.Option(..., "--amount", "-a"),
    category: str = typer.Option(..., "--category"),
    account: str = typer.Option("現金", "--account"),
    kind: str = typer.Option("expense", "--kind"),
    freq: str = typer.Option("monthly", "--freq"),
    start: str = typer.Option(..., "--start", help="YYYY-MM-DD"),
    mode: str = typer.Option("auto", "--mode"),
    note: Optional[str] = typer.Option(None, "--note"),
):
    payload = {
        "name": name,
        "freq": freq,
        "interval": 1,
        "start_date": start,
        "mode": mode,
        "template": {"amount": amount, "kind": kind, "account": account, "category": category, "note": note},
    }
    data = api("POST", "/scheduled", json=payload)
    console.print(f"✅ 排程 [{data['name']}] 建立，下次執行：{data['next_due'][:10]}")


@scheduled_app.command("pause")
def scheduled_pause(sched_id: int = typer.Argument(...)):
    data = api("PATCH", f"/scheduled/{sched_id}", json={"active": False})
    console.print(f"⏸ 排程 [{data['name']}] 已暫停")


@scheduled_app.command("resume")
def scheduled_resume(sched_id: int = typer.Argument(...)):
    data = api("PATCH", f"/scheduled/{sched_id}", json={"active": True})
    console.print(f"▶️  排程 [{data['name']}] 已恢復")


@scheduled_app.command("run")
def scheduled_run():
    data = api("POST", "/scheduled/run-due")
    console.print(f"⚡ 觸發完成：{data['processed']} 個排程")
    for r in data.get("results", []):
        console.print(f"   [{r['name']}] {r['status']}")


# ── fx sub-commands ───────────────────────────────────────────────────────────

@fx_app.command("ls")
def fx_ls(output_json: bool = typer.Option(False, "--json")):
    data = api("GET", "/fx-rates")
    if output_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    table = Table(header_style="bold cyan")
    table.add_column("日期"), table.add_column("貨幣對"), table.add_column("匯率", justify="right")
    for r in data:
        table.add_row(r["rate_date"], f"{r['from_currency']}→{r['to_currency']}", f"{r['rate']:.4f}")
    console.print(table)


@fx_app.command("set")
def fx_set(
    from_currency: str = typer.Option(..., "--from"),
    to_currency: str = typer.Option("TWD", "--to"),
    rate: float = typer.Option(..., "--rate"),
    rate_date: Optional[str] = typer.Option(None, "--date", help="YYYY-MM-DD，預設今天"),
):
    from datetime import date as _date
    d = rate_date or _date.today().isoformat()
    data = api("POST", "/fx-rates", json={"rate_date": d, "from_currency": from_currency, "to_currency": to_currency, "rate": rate})
    console.print(f"✅ 匯率設定：{data['from_currency']}→{data['to_currency']} = {data['rate']} ({data['rate_date']})")


if __name__ == "__main__":
    app()
