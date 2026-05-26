import logging
from contextlib import asynccontextmanager
from pathlib import Path

import yaml
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI

from .config import settings
from .db import Base, SessionLocal, engine
from .routers import accounts, budgets, categories, fx, imports, reports, scheduled, transactions, transfers
from .schemas import AccountCreate
from .services.account_service import create as create_account, get_by_name
from .services.category_service import _get_or_create
from .services.scheduled_service import run_due

logger = logging.getLogger(__name__)

_scheduler = BackgroundScheduler()


def _seed(db):
    seeds_path: Path = settings.seeds_path
    if not seeds_path.exists():
        return
    with open(seeds_path) as f:
        data = yaml.safe_load(f)
    for kind, groups in data.items():
        for group in groups:
            parent = _get_or_create(db, group["name"], kind, parent_id=None)
            for child_name in group.get("children", []):
                _get_or_create(db, child_name, kind, parent_id=parent.id)
    db.commit()

    for acc_data in [
        AccountCreate(name="現金", type="payment"),
        AccountCreate(name="活存", type="payment"),
        AccountCreate(name="玉山卡", type="credit_card"),
    ]:
        if not get_by_name(db, acc_data.name):
            create_account(db, acc_data)


def _scheduled_job():
    db = SessionLocal()
    try:
        results = run_due(db)
        if results:
            logger.info("Scheduled job ran %d entries: %s", len(results), results)
    except Exception as e:
        logger.error("Scheduled job error: %s", e)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _seed(db)
    finally:
        db.close()

    _scheduler.add_job(_scheduled_job, "interval", hours=1, id="scheduled_runner", replace_existing=True)
    _scheduler.start()
    yield
    _scheduler.shutdown(wait=False)


app = FastAPI(
    title="savvy_pocket",
    description="AI-native personal accounting API",
    version="0.2.0",
    lifespan=lifespan,
)

app.include_router(accounts.router)
app.include_router(categories.router)
app.include_router(transactions.router)
app.include_router(transfers.router)
app.include_router(budgets.router)
app.include_router(scheduled.router)
app.include_router(fx.router)
app.include_router(reports.router)
app.include_router(imports.router)


@app.get("/health")
def health():
    return {"status": "ok", "version": "0.2.0"}
