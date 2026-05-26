from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..db import get_db
from ..schemas import BudgetCreate, BudgetUpdate, BudgetOut, BudgetUsage
from ..services import budget_service

router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.get("", response_model=list[BudgetOut])
def list_budgets(db: Session = Depends(get_db)):
    return budget_service.get_all(db)


@router.post("", response_model=BudgetOut, status_code=201)
def create_budget(data: BudgetCreate, db: Session = Depends(get_db)):
    return budget_service.create(db, data)


@router.patch("/{budget_id}", response_model=BudgetOut)
def update_budget(budget_id: int, data: BudgetUpdate, db: Session = Depends(get_db)):
    result = budget_service.update(db, budget_id, data)
    if not result:
        raise HTTPException(404, "預算不存在")
    return result


@router.get("/usage", response_model=list[BudgetUsage])
def budget_usage(db: Session = Depends(get_db)):
    return budget_service.get_usage(db)
