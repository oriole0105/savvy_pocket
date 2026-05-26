import json
from datetime import datetime, date, timedelta
from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session
from ..models import Scheduled
from ..schemas import ScheduledCreate, ScheduledUpdate, ScheduledOut
from . import transaction_service


def _next_due(current: datetime, freq: str, interval: int) -> datetime:
    if freq == "daily":
        return current + timedelta(days=interval)
    elif freq == "weekly":
        return current + timedelta(weeks=interval)
    elif freq == "monthly":
        return current + relativedelta(months=interval)
    else:  # yearly
        return current + relativedelta(years=interval)


def create(db: Session, data: ScheduledCreate) -> ScheduledOut:
    template_dict = data.template.model_dump()
    # Convert datetime fields to ISO strings for JSON storage
    if template_dict.get("occurred_at"):
        template_dict["occurred_at"] = None  # will be set at execution time

    s = Scheduled(
        name=data.name,
        template_json=json.dumps(template_dict, ensure_ascii=False),
        freq=data.freq,
        interval=data.interval,
        next_due=datetime.combine(data.start_date, datetime.min.time()),  # midnight → always fires on due date
        mode=data.mode,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return _to_out(s)


def get_all(db: Session, active_only: bool = False) -> list[ScheduledOut]:
    q = db.query(Scheduled)
    if active_only:
        q = q.filter(Scheduled.active == True)
    return [_to_out(s) for s in q.all()]


def update(db: Session, sched_id: int, data: ScheduledUpdate) -> ScheduledOut | None:
    s = db.get(Scheduled, sched_id)
    if not s:
        return None
    if data.active is not None:
        s.active = data.active
    if data.mode is not None:
        s.mode = data.mode
    if data.next_due is not None:
        s.next_due = datetime.combine(data.next_due, datetime.min.time().replace(hour=12))
    if data.amount is not None:
        tpl = json.loads(s.template_json)
        tpl["amount"] = data.amount
        s.template_json = json.dumps(tpl, ensure_ascii=False)
    db.commit()
    return _to_out(s)


def run_due(db: Session) -> list[dict]:
    """Process all overdue scheduled entries. Called by background worker."""
    now = datetime.now()
    due = db.query(Scheduled).filter(
        Scheduled.active == True,
        Scheduled.next_due <= now,
    ).all()

    results = []
    for s in due:
        tpl = json.loads(s.template_json)
        tpl["occurred_at"] = s.next_due.isoformat()

        if s.mode == "auto":
            try:
                from ..schemas import TransactionCreate
                from ..models import Transaction as TxModel
                tx_data = TransactionCreate(**tpl)
                tx_out = transaction_service.create(db, tx_data)
                # Link transaction back to this schedule (tx_out is Pydantic, use direct update)
                db.query(TxModel).filter(TxModel.id == tx_out.id).update({"scheduled_id": s.id})
                result = {"scheduled_id": s.id, "name": s.name, "status": "posted", "tx_id": tx_out.id}
            except Exception as e:
                result = {"scheduled_id": s.id, "name": s.name, "status": "error", "error": str(e)}
        else:
            result = {"scheduled_id": s.id, "name": s.name, "status": "remind"}

        s.last_run_at = now
        # Advance next_due: start from midnight of the current due date
        s.next_due = _next_due(datetime.combine(s.next_due.date(), datetime.min.time()), s.freq, s.interval)
        db.commit()
        results.append(result)

    return results


def _to_out(s: Scheduled) -> ScheduledOut:
    tpl = json.loads(s.template_json)
    summary = f"{tpl.get('kind','?')} ${tpl.get('amount','?')} {tpl.get('category','?')} @ {tpl.get('account','?')}"
    return ScheduledOut(
        id=s.id,
        name=s.name,
        freq=s.freq,
        interval=s.interval,
        next_due=s.next_due,
        mode=s.mode,
        active=s.active,
        last_run_at=s.last_run_at,
        template_summary=summary,
    )
