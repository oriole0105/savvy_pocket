from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from ..db import get_db
from ..schemas import TransferCreate, TransferOut, ErrorResponse
from ..services import transfer_service, account_service

router = APIRouter(prefix="/transfers", tags=["transfers"])


@router.post("", response_model=TransferOut, status_code=201)
def create_transfer(data: TransferCreate, db: Session = Depends(get_db)):
    try:
        return transfer_service.create(db, data)
    except ValueError as e:
        parts = str(e).split(":")
        bad_name = parts[1] if len(parts) > 1 else ""
        suggestions = parts[2].split(",") if len(parts) > 2 and parts[2] else []
        all_names = [a.name for a in account_service.get_all(db)]
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error="unknown_account",
                detail=f"帳戶『{bad_name}』不存在",
                did_you_mean=suggestions or None,
                available=all_names,
            ).model_dump(),
        )


@router.delete("/{tx_id}", status_code=204)
def delete_transfer(tx_id: int, db: Session = Depends(get_db)):
    if not transfer_service.delete(db, tx_id):
        raise HTTPException(404, "轉帳記錄不存在")
