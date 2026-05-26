from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..db import get_db
from ..schemas import ScheduledCreate, ScheduledUpdate, ScheduledOut
from ..services import scheduled_service

router = APIRouter(prefix="/scheduled", tags=["scheduled"])


@router.get("", response_model=list[ScheduledOut])
def list_scheduled(active_only: bool = False, db: Session = Depends(get_db)):
    return scheduled_service.get_all(db, active_only=active_only)


@router.post("", response_model=ScheduledOut, status_code=201)
def create_scheduled(data: ScheduledCreate, db: Session = Depends(get_db)):
    return scheduled_service.create(db, data)


@router.patch("/{sched_id}", response_model=ScheduledOut)
def update_scheduled(sched_id: int, data: ScheduledUpdate, db: Session = Depends(get_db)):
    result = scheduled_service.update(db, sched_id, data)
    if not result:
        raise HTTPException(404, "排程不存在")
    return result


@router.post("/run-due", summary="手動觸發到期排程")
def run_due_now(db: Session = Depends(get_db)):
    results = scheduled_service.run_due(db)
    return {"processed": len(results), "results": results}
