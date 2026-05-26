from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..db import get_db
from ..schemas import FxRateCreate, FxRateOut
from ..services import fx_service

router = APIRouter(prefix="/fx-rates", tags=["fx-rates"])


@router.get("", response_model=list[FxRateOut])
def list_fx_rates(db: Session = Depends(get_db)):
    return fx_service.get_all(db)


@router.post("", response_model=FxRateOut, status_code=201)
def upsert_fx_rate(data: FxRateCreate, db: Session = Depends(get_db)):
    return fx_service.upsert(db, data)
