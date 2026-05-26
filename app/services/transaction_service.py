from datetime import datetime, date, timezone
from sqlalchemy import select, func, case, and_, or_
from sqlalchemy.orm import Session, joinedload
from ..models import Transaction, Account, Category, Tag, TransactionTag
from ..schemas import (
    TransactionCreate, TransactionUpdate, TransactionOut,
    AccountSummary, CategorySummary, TransactionQuery,
)
from . import account_service, category_service


def create(db: Session, data: TransactionCreate) -> TransactionOut:
    # resolve account
    row = account_service.get_by_name(db, data.account)
    if not row:
        suggestions = account_service.fuzzy_names(db, data.account)
        raise ValueError(f"unknown_account:{data.account}:{','.join(suggestions)}")
    acc, balance_before = row
    balance_before = float(balance_before or 0)

    # resolve / create category
    cat = category_service.get_or_create_by_path(db, data.category, data.kind)

    occurred = data.occurred_at or datetime.now()
    tx = Transaction(
        occurred_at=occurred,
        kind=data.kind,
        amount=data.amount,
        account_id=acc.id,
        category_id=cat.id,
        payee=data.payee,
        note=data.note,
    )
    db.add(tx)
    db.flush()

    # tags
    _sync_tags(db, tx, data.tags)

    db.commit()
    db.refresh(tx)

    balance_after = balance_before + (data.amount if data.kind == "income" else -data.amount)
    today_total = _today_category_total(db, cat.id, data.kind, occurred.date())

    return _to_out(tx, balance_after, today_total)


def get_list(db: Session, q: TransactionQuery) -> list[TransactionOut]:
    stmt = (
        db.query(Transaction)
        .options(joinedload(Transaction.account), joinedload(Transaction.category), joinedload(Transaction.tag_links).joinedload(TransactionTag.tag))
        .order_by(Transaction.occurred_at.desc())
    )
    if q.from_date:
        stmt = stmt.filter(Transaction.occurred_at >= datetime.combine(q.from_date, datetime.min.time()))
    if q.to_date:
        stmt = stmt.filter(Transaction.occurred_at <= datetime.combine(q.to_date, datetime.max.time()))
    if q.account:
        stmt = stmt.join(Account).filter(Account.name == q.account)
    if q.category_prefix:
        stmt = stmt.join(Category).filter(
            or_(
                Category.name.startswith(q.category_prefix),
                Category.name == q.category_prefix,
            )
        )
    if q.tag:
        stmt = stmt.join(TransactionTag).join(Tag).filter(Tag.name == q.tag)

    rows = stmt.offset(q.offset).limit(q.limit).all()
    return [_to_out(tx, _account_balance(db, tx.account_id)) for tx in rows]


def get_by_id(db: Session, tx_id: int) -> Transaction | None:
    return db.query(Transaction).options(
        joinedload(Transaction.account), joinedload(Transaction.category),
        joinedload(Transaction.tag_links).joinedload(TransactionTag.tag)
    ).filter(Transaction.id == tx_id).first()


def update(db: Session, tx_id: int, data: TransactionUpdate) -> TransactionOut | None:
    tx = get_by_id(db, tx_id)
    if not tx:
        return None
    if data.amount is not None:
        tx.amount = data.amount
    if data.kind is not None:
        tx.kind = data.kind
    if data.account is not None:
        row = account_service.get_by_name(db, data.account)
        if not row:
            raise ValueError(f"unknown_account:{data.account}")
        tx.account_id = row[0].id
    if data.category is not None:
        cat = category_service.get_or_create_by_path(db, data.category, tx.kind)
        tx.category_id = cat.id
    if data.occurred_at is not None:
        tx.occurred_at = data.occurred_at
    if data.payee is not None:
        tx.payee = data.payee
    if data.note is not None:
        tx.note = data.note
    if data.tags is not None:
        _sync_tags(db, tx, data.tags)
    tx.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(tx)
    return _to_out(tx, _account_balance(db, tx.account_id))


def delete(db: Session, tx_id: int) -> bool:
    tx = db.get(Transaction, tx_id)
    if not tx:
        return False
    db.delete(tx)
    db.commit()
    return True


# ── helpers ───────────────────────────────────────────────────────────────────

def _sync_tags(db: Session, tx: Transaction, tag_names: list[str]):
    # remove existing
    for link in list(tx.tag_links):
        db.delete(link)
    db.flush()
    for name in tag_names:
        tag = db.query(Tag).filter(Tag.name == name).first()
        if not tag:
            tag = Tag(name=name)
            db.add(tag)
            db.flush()
        db.add(TransactionTag(transaction_id=tx.id, tag_id=tag.id))


def _account_balance(db: Session, account_id: int) -> float:
    row = account_service._balance_query(db, account_id).first()
    return float(row.balance or 0) if row else 0


def _today_category_total(db: Session, cat_id: int, kind: str, d: date) -> float:
    result = db.query(func.sum(Transaction.amount)).filter(
        Transaction.category_id == cat_id,
        Transaction.kind == kind,
        func.date(Transaction.occurred_at) == d.isoformat(),
    ).scalar()
    return float(result or 0)


def _to_out(tx: Transaction, balance_after: float, today_total: float | None = None) -> TransactionOut:
    cat_path = category_service.full_path(tx.category)
    return TransactionOut(
        id=tx.id,
        occurred_at=tx.occurred_at,
        kind=tx.kind,
        amount=float(tx.amount),
        account=AccountSummary(id=tx.account_id, name=tx.account.name, balance_after=balance_after),
        category=CategorySummary(id=tx.category_id, name=tx.category.name, full_path=cat_path),
        payee=tx.payee,
        note=tx.note,
        tags=tx.tags,
        created_at=tx.created_at,
        today_category_total=today_total,
    )
