from datetime import datetime
from sqlalchemy.orm import Session
from ..models import Transaction, Category
from ..schemas import TransferCreate, TransferOut
from . import account_service

_TRANSFER_CATEGORY_NAME = "__transfer__"


def _get_transfer_category(db: Session) -> Category:
    cat = (
        db.query(Category)
        .filter(Category.name == _TRANSFER_CATEGORY_NAME, Category.kind == "system")
        .first()
    )
    if not cat:
        cat = Category(name=_TRANSFER_CATEGORY_NAME, kind="system", parent_id=None)
        db.add(cat)
        db.flush()
    return cat


def create(db: Session, data: TransferCreate) -> TransferOut:
    from_row = account_service.get_by_name(db, data.from_account)
    if not from_row:
        suggestions = account_service.fuzzy_names(db, data.from_account)
        raise ValueError(f"unknown_account:{data.from_account}:{','.join(suggestions)}")

    to_row = account_service.get_by_name(db, data.to_account)
    if not to_row:
        suggestions = account_service.fuzzy_names(db, data.to_account)
        raise ValueError(f"unknown_account:{data.to_account}:{','.join(suggestions)}")

    from_acc, from_bal = from_row
    to_acc, to_bal = to_row
    from_bal = float(from_bal or 0)
    to_bal = float(to_bal or 0)

    cat = _get_transfer_category(db)
    occurred = data.occurred_at or datetime.now()

    # Debit side: money leaves from_account
    debit = Transaction(
        occurred_at=occurred,
        kind="transfer",
        amount=data.amount,
        account_id=from_acc.id,
        category_id=cat.id,
        note=data.note,
        is_credit=False,
    )
    db.add(debit)
    db.flush()

    # Credit side: money arrives at to_account, linked back to debit
    credit = Transaction(
        occurred_at=occurred,
        kind="transfer",
        amount=data.amount,
        account_id=to_acc.id,
        category_id=cat.id,
        note=data.note,
        is_credit=True,
        transfer_pair_id=debit.id,
    )
    db.add(credit)
    db.flush()

    # Cross-link debit → credit
    debit.transfer_pair_id = credit.id
    db.commit()

    return TransferOut(
        debit_tx_id=debit.id,
        credit_tx_id=credit.id,
        from_account=from_acc.name,
        to_account=to_acc.name,
        amount=data.amount,
        occurred_at=occurred,
        from_balance_after=from_bal - data.amount,
        to_balance_after=to_bal + data.amount,
    )


def delete(db: Session, tx_id: int) -> bool:
    """Delete a transfer pair by either leg's id."""
    tx = db.get(Transaction, tx_id)
    if not tx or tx.kind != "transfer":
        return False
    pair_id = tx.transfer_pair_id
    pair = db.get(Transaction, pair_id) if pair_id else None

    # Clear cross-references first to avoid FK constraint violations
    tx.transfer_pair_id = None
    if pair:
        pair.transfer_pair_id = None
    db.flush()

    db.delete(tx)
    if pair:
        db.delete(pair)
    db.commit()
    return True
