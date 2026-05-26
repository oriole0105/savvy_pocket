from datetime import datetime, date
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..models import Transaction, Category, Account
from ..schemas import MonthlyReport, CategoryBreakdown, BalanceReport, TrendReport, MonthSummary, NetWorthReport
from . import account_service
from .fx_service import get_rate


def monthly(db: Session, month: str, top_n: int = 5) -> MonthlyReport:
    year, mon = int(month[:4]), int(month[5:7])
    from_dt = datetime(year, mon, 1)
    to_dt = datetime(year + 1, 1, 1) if mon == 12 else datetime(year, mon + 1, 1)

    rows = (
        db.query(
            Transaction.kind,
            Category.name,
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("cnt"),
        )
        .join(Category, Transaction.category_id == Category.id)
        .filter(
            Transaction.occurred_at >= from_dt,
            Transaction.occurred_at < to_dt,
            Transaction.kind.in_(["income", "expense"]),  # exclude transfers
        )
        .group_by(Transaction.kind, Transaction.category_id)
        .all()
    )

    total_income = sum(float(r.total) for r in rows if r.kind == "income")
    total_expense = sum(float(r.total) for r in rows if r.kind == "expense")

    def make_breakdown(kind: str) -> list[CategoryBreakdown]:
        subset = sorted([r for r in rows if r.kind == kind], key=lambda r: float(r.total), reverse=True)
        total = sum(float(r.total) for r in subset)
        return [
            CategoryBreakdown(
                category=r.name,
                amount=float(r.total),
                percentage=round(float(r.total) / total * 100, 1) if total else 0,
                count=r.cnt,
            )
            for r in subset[:top_n]
        ]

    return MonthlyReport(
        month=month,
        total_income=total_income,
        total_expense=total_expense,
        net=total_income - total_expense,
        top_expense_categories=make_breakdown("expense"),
        top_income_categories=make_breakdown("income"),
    )


def balance(db: Session) -> BalanceReport:
    accounts = account_service.get_all(db)
    total = sum(a.balance for a in accounts)
    # Multi-currency: convert each account to TWD
    total_twd = 0.0
    for a in accounts:
        if a.currency == "TWD":
            total_twd += a.balance
        else:
            rate = get_rate(db, a.currency, "TWD")
            if rate:
                total_twd += a.balance * rate
            else:
                total_twd += a.balance  # fallback: assume 1:1
    return BalanceReport(accounts=accounts, total_balance=total, total_balance_twd=round(total_twd, 2))


def net_worth(db: Session, month: str | None = None) -> NetWorthReport:
    """Return net worth using asset and liability account types."""
    if not month:
        month = date.today().strftime("%Y-%m")
    accounts = [a for a in account_service.get_all(db) if a.type in ("asset", "liability")]

    assets = sum(a.balance for a in accounts if a.type == "asset")
    liabilities = sum(abs(a.balance) for a in accounts if a.type == "liability")

    assets_twd = 0.0
    liabilities_twd = 0.0
    for a in accounts:
        balance_twd = a.balance
        if a.currency != "TWD":
            rate = get_rate(db, a.currency, "TWD")
            if rate:
                balance_twd = a.balance * rate
        if a.type == "asset":
            assets_twd += balance_twd
        else:
            liabilities_twd += abs(balance_twd)

    return NetWorthReport(
        month=month,
        assets=round(assets, 2),
        liabilities=round(liabilities, 2),
        net_worth=round(assets - liabilities, 2),
        assets_twd=round(assets_twd, 2),
        liabilities_twd=round(liabilities_twd, 2),
        net_worth_twd=round(assets_twd - liabilities_twd, 2),
        accounts=accounts,
    )


def trend(db: Session, months: int = 6) -> TrendReport:
    """Return income/expense/net for the last N months including current month."""
    today = date.today()
    from dateutil.relativedelta import relativedelta

    summaries = []
    for i in range(months - 1, -1, -1):
        ref = today - relativedelta(months=i)
        month_str = f"{ref.year}-{ref.month:02d}"
        report = monthly(db, month_str, top_n=0)
        summaries.append(MonthSummary(
            month=month_str,
            income=report.total_income,
            expense=report.total_expense,
            net=report.net,
        ))
    return TrendReport(months=summaries)
