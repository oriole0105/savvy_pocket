from datetime import datetime, timezone
from difflib import get_close_matches
from sqlalchemy import select, func, case
from sqlalchemy.orm import Session
from ..models import Account, Transaction
from ..schemas import AccountCreate, AccountUpdate, AccountOut


def _balance_query(db: Session, account_id: int | None = None):
    """Returns a query mapping account_id → current_balance.
    Transfer credit side (is_credit=True) adds to balance; all other non-income subtract.
    """
    q = (
        db.query(
            Account.id.label("account_id"),
            (Account.opening_balance + func.coalesce(
                func.sum(
                    case(
                        (Transaction.kind == "income", Transaction.amount),
                        ((Transaction.kind == "transfer") & (Transaction.is_credit == True), Transaction.amount),
                        else_=-Transaction.amount,
                    )
                ),
                0,
            )).label("balance"),
        )
        .outerjoin(Transaction, Transaction.account_id == Account.id)
        .group_by(Account.id)
    )
    if account_id:
        q = q.filter(Account.id == account_id)
    return q


def get_all(db: Session, include_archived: bool = False) -> list[AccountOut]:
    bal_sub = _balance_query(db).subquery()
    rows = (
        db.query(Account, bal_sub.c.balance)
        .join(bal_sub, Account.id == bal_sub.c.account_id)
        .filter(Account.archived_at.is_(None) if not include_archived else True)
        .all()
    )
    return [_to_out(acc, float(bal or 0)) for acc, bal in rows]


def get_by_name(db: Session, name: str) -> tuple[Account, float] | None:
    bal_sub = _balance_query(db).subquery()
    row = (
        db.query(Account, bal_sub.c.balance)
        .join(bal_sub, Account.id == bal_sub.c.account_id)
        .filter(Account.name == name)
        .first()
    )
    return row  # (Account, balance) or None


def fuzzy_names(db: Session, name: str) -> list[str]:
    all_names = [r[0] for r in db.query(Account.name).all()]
    return get_close_matches(name, all_names, n=3, cutoff=0.5)


def create(db: Session, data: AccountCreate) -> AccountOut:
    acc = Account(
        name=data.name,
        type=data.type,
        currency=data.currency,
        opening_balance=data.opening_balance,
    )
    db.add(acc)
    db.commit()
    db.refresh(acc)
    return _to_out(acc, data.opening_balance)


def update(db: Session, account_id: int, data: AccountUpdate) -> AccountOut | None:
    acc = db.get(Account, account_id)
    if not acc:
        return None
    if data.name is not None:
        acc.name = data.name
    if data.archived is True:
        acc.archived_at = datetime.now(timezone.utc)
    elif data.archived is False:
        acc.archived_at = None
    db.commit()
    db.refresh(acc)
    row = _balance_query(db, acc.id).first()
    return _to_out(acc, float(row.balance or 0) if row else 0)


def _to_out(acc: Account, balance: float) -> AccountOut:
    return AccountOut(
        id=acc.id,
        name=acc.name,
        type=acc.type,
        currency=acc.currency,
        opening_balance=float(acc.opening_balance),
        balance=balance,
        archived_at=acc.archived_at,
    )
