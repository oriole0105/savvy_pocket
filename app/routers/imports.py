from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..schemas import ImportResult
from ..services import import_service

router = APIRouter(prefix="/import", tags=["import"])


@router.post("", response_model=ImportResult)
async def import_transactions(
    request: Request,
    format: Literal["csv", "ofx"] = Query("csv", description="匯入格式"),
    account: str = Query(default=None, description="CSV/OFX 未指定帳戶時使用"),
    dry_run: bool = Query(False, description="只解析不寫入"),
    db: Session = Depends(get_db),
):
    content = (await request.body()).decode("utf-8-sig")
    return import_service.import_text(
        db,
        content,
        format,
        default_account=account or settings.default_account,
        dry_run=dry_run,
    )
