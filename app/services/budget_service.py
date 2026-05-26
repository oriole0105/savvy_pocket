from datetime import datetime, timezone, date
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..models import Budget, Transaction, Category
from ..schemas import BudgetCreate, BudgetUpdate, BudgetOut, BudgetUsage
from .category_service import get_or_create_by_path, full_path


def _period_range(period: str, ref: date | None = None) -> tuple[datetime, datetime]:
    """Return (from, to) datetimes for the current period relative to ref date."""
    ref = ref or date.today()
    if period == "month":
        from_dt = datetime(ref.year, ref.month, 1)
        if ref.month == 12:
            to_dt = datetime(ref.year + 1, 1, 1)
        else:
            to_dt = datetime(ref.year, ref.month + 1, 1)
    elif period == "quarter":
        q = (ref.month - 1) // 3
        from_dt = datetime(ref.year, q * 3 + 1, 1)
        end_month = q * 3 + 4
        if end_month > 12:
            to_dt = datetime(ref.year + 1, end_month - 12, 1)
        else:
            to_dt = datetime(ref.year, end_month, 1)
    else:  # year
        from_dt = datetime(ref.year, 1, 1)
        to_dt = datetime(ref.year + 1, 1, 1)
    return from_dt, to_dt


def create(db: Session, data: BudgetCreate) -> BudgetOut:
    cat = get_or_create_by_path(db, data.category, "expense")
    existing = db.query(Budget).filter(
        Budget.category_id == cat.id,
        Budget.period == data.period,
        Budget.archived_at.is_(None),
    ).first()
    if existing:
        existing.amount = data.amount
        existing.rollover = data.rollover
        db.commit()
        return _to_out(existing)
    budget = Budget(
        category_id=cat.id,
        period=data.period,
        amount=data.amount,
        rollover=data.rollover,
    )
    db.add(budget)
    db.commit()
    db.refresh(budget)
    return _to_out(budget)


def get_all(db: Session) -> list[BudgetOut]:
    rows = db.query(Budget).filter(Budget.archived_at.is_(None)).all()
    return [_to_out(b) for b in rows]


def update(db: Session, budget_id: int, data: BudgetUpdate) -> BudgetOut | None:
    b = db.get(Budget, budget_id)
    if not b:
        return None
    if data.amount is not None:
        b.amount = data.amount
    if data.rollover is not None:
        b.rollover = data.rollover
    if data.archived is True:
        b.archived_at = datetime.now(timezone.utc)
    elif data.archived is False:
        b.archived_at = None
    db.commit()
    return _to_out(b)


def get_usage(db: Session, ref_date: date | None = None) -> list[BudgetUsage]:
    budgets = db.query(Budget).filter(Budget.archived_at.is_(None)).all()
    result = []
    for b in budgets:
        from_dt, to_dt = _period_range(b.period, ref_date)
        # Include spending from parent category AND all direct children
        cat_ids = [b.category_id] + [c.id for c in (b.category.children or [])]
        spent = db.query(func.sum(Transaction.amount)).filter(
            Transaction.category_id.in_(cat_ids),
            Transaction.kind == "expense",
            Transaction.occurred_at >= from_dt,
            Transaction.occurred_at < to_dt,
        ).scalar() or 0
        spent = float(spent)
        budgeted = float(b.amount)
        remaining = budgeted - spent
        pct = round(spent / budgeted * 100, 1) if budgeted else 0
        cat_path = full_path(b.category) if b.category else str(b.category_id)
        result.append(BudgetUsage(
            id=b.id,
            category=cat_path,
            period=b.period,
            budgeted=budgeted,
            spent=spent,
            remaining=remaining,
            percentage=pct,
            rollover=b.rollover,
            over_budget=spent > budgeted,
        ))
    return result


def _to_out(b: Budget) -> BudgetOut:
    cat_path = full_path(b.category) if b.category else str(b.category_id)
    return BudgetOut(
        id=b.id,
        category_id=b.category_id,
        category=cat_path,
        period=b.period,
        amount=float(b.amount),
        rollover=b.rollover,
    )
