from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional
from ..db import get_db
from ..schemas import TransactionCreate, TransactionUpdate, TransactionOut, TransactionQuery, ErrorResponse
from ..services import transaction_service, account_service

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.post("", response_model=TransactionOut, status_code=201)
def add_transaction(data: TransactionCreate, db: Session = Depends(get_db)):
    try:
        return transaction_service.create(db, data)
    except ValueError as e:
        parts = str(e).split(":")
        error_code = parts[0]
        bad_name = parts[1] if len(parts) > 1 else ""
        suggestions = parts[2].split(",") if len(parts) > 2 and parts[2] else []
        all_names = [a.name for a in account_service.get_all(db)]
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=error_code,
                detail=f"帳戶『{bad_name}』不存在",
                did_you_mean=suggestions or None,
                available=all_names,
            ).model_dump(),
        )


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    from_date: Optional[date] = Query(None, alias="from"),
    to_date: Optional[date] = Query(None, alias="to"),
    category_prefix: Optional[str] = None,
    account: Optional[str] = None,
    tag: Optional[str] = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
):
    q = TransactionQuery(
        from_date=from_date,
        to_date=to_date,
        category_prefix=category_prefix,
        account=account,
        tag=tag,
        limit=limit,
        offset=offset,
    )
    return transaction_service.get_list(db, q)


@router.patch("/{tx_id}", response_model=TransactionOut)
def update_transaction(tx_id: int, data: TransactionUpdate, db: Session = Depends(get_db)):
    try:
        result = transaction_service.update(db, tx_id, data)
    except ValueError as e:
        raise HTTPException(404, str(e))
    if not result:
        raise HTTPException(404, "交易不存在")
    return result


@router.delete("/{tx_id}", status_code=204)
def delete_transaction(tx_id: int, db: Session = Depends(get_db)):
    if not transaction_service.delete(db, tx_id):
        raise HTTPException(404, "交易不存在")
