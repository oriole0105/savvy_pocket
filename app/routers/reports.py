from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime
from ..db import get_db
from ..schemas import MonthlyReport, BalanceReport, TrendReport, NetWorthReport
from ..services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/monthly", response_model=MonthlyReport)
def monthly_report(
    month: str = Query(default=None, description="YYYY-MM，省略 = 本月"),
    top_n: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    if not month:
        month = datetime.now().strftime("%Y-%m")
    return report_service.monthly(db, month, top_n)


@router.get("/balance", response_model=BalanceReport)
def balance_report(db: Session = Depends(get_db)):
    return report_service.balance(db)


@router.get("/net-worth", response_model=NetWorthReport)
def net_worth_report(
    month: str = Query(default=None, description="YYYY-MM，省略 = 本月"),
    db: Session = Depends(get_db),
):
    return report_service.net_worth(db, month)


@router.get("/trend", response_model=TrendReport)
def trend_report(
    months: int = Query(6, ge=2, le=24, description="幾個月的趨勢，預設 6"),
    db: Session = Depends(get_db),
):
    return report_service.trend(db, months)
