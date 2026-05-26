import csv
import html
import re
from datetime import datetime
from io import StringIO
from typing import Literal

from sqlalchemy.orm import Session

from ..config import settings
from ..schemas import ImportResult, ImportTransactionPreview, TransactionCreate
from . import transaction_service


_OFX_TAG_RE = re.compile(r"<(?P<tag>[A-Z0-9]+)>(?P<value>[^<\r\n]+)", re.IGNORECASE)


def import_text(
    db: Session,
    content: str,
    fmt: Literal["csv", "ofx"],
    *,
    default_account: str | None = None,
    default_expense_category: str = "未分類",
    default_income_category: str = "收入",
    dry_run: bool = False,
) -> ImportResult:
    account = default_account or settings.default_account
    previews = _parse_csv(content, account) if fmt == "csv" else _parse_ofx(
        content,
        account,
        default_expense_category,
        default_income_category,
    )

    errors: list[str] = []
    imported = 0
    if not dry_run:
        for idx, preview in enumerate(previews, start=1):
            try:
                transaction_service.create(db, TransactionCreate(**preview.model_dump()))
                imported += 1
            except ValueError as exc:
                errors.append(f"row {idx}: {exc}")

    return ImportResult(
        imported=imported,
        skipped=len(errors),
        dry_run=dry_run,
        transactions=previews,
        errors=errors,
    )


def _parse_csv(content: str, default_account: str) -> list[ImportTransactionPreview]:
    reader = csv.DictReader(StringIO(content.strip()))
    if not reader.fieldnames:
        return []

    rows: list[ImportTransactionPreview] = []
    for line_no, row in enumerate(reader, start=2):
        if not any((value or "").strip() for value in row.values()):
            continue
        try:
            rows.append(_csv_row_to_preview(row, default_account))
        except Exception as exc:
            raise ValueError(f"CSV line {line_no}: {exc}") from exc
    return rows


def _csv_row_to_preview(row: dict[str, str | None], default_account: str) -> ImportTransactionPreview:
    amount_raw = _first(row, "amount", "金額")
    if amount_raw is None:
        raise ValueError("missing amount")
    signed_amount = float(amount_raw)

    kind = (_first(row, "kind", "類型") or "").strip().lower()
    if not kind:
        kind = "income" if signed_amount > 0 else "expense"
    if kind not in ("expense", "income"):
        raise ValueError("kind must be expense or income")

    category = _first(row, "category", "分類")
    if not category:
        raise ValueError("missing category")

    return ImportTransactionPreview(
        amount=abs(signed_amount),
        kind=kind,
        account=_first(row, "account", "帳戶") or default_account,
        category=category,
        occurred_at=_parse_datetime(_first(row, "occurred_at", "date", "日期")),
        payee=_first(row, "payee", "商家"),
        note=_first(row, "note", "memo", "備註"),
        tags=_parse_tags(_first(row, "tags", "標籤")),
    )


def _parse_ofx(
    content: str,
    default_account: str,
    default_expense_category: str,
    default_income_category: str,
) -> list[ImportTransactionPreview]:
    rows: list[ImportTransactionPreview] = []
    for block in re.findall(r"<STMTTRN>(.*?)(?=<STMTTRN>|</BANKTRANLIST>|</CREDITCARDMSGSRSV1>|$)", content, re.DOTALL | re.IGNORECASE):
        fields = {m.group("tag").upper(): html.unescape(m.group("value").strip()) for m in _OFX_TAG_RE.finditer(block)}
        amount_raw = fields.get("TRNAMT")
        if not amount_raw:
            continue
        signed_amount = float(amount_raw)
        kind = "income" if signed_amount > 0 else "expense"
        payee = fields.get("NAME")
        memo = fields.get("MEMO")
        fitid = fields.get("FITID")
        note_parts = [part for part in [memo, f"FITID:{fitid}" if fitid else None] if part]
        rows.append(
            ImportTransactionPreview(
                amount=abs(signed_amount),
                kind=kind,
                account=default_account,
                category=default_income_category if kind == "income" else default_expense_category,
                occurred_at=_parse_ofx_datetime(fields.get("DTPOSTED")),
                payee=payee,
                note=" | ".join(note_parts) or None,
                tags=["import:ofx"],
            )
        )
    return rows


def _first(row: dict[str, str | None], *names: str) -> str | None:
    lower = {k.lower(): v for k, v in row.items() if k}
    for name in names:
        value = lower.get(name.lower())
        if value is not None and value.strip():
            return value.strip()
    return None


def _parse_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now()
    if len(value) == 10:
        return datetime.fromisoformat(value + "T12:00:00")
    return datetime.fromisoformat(value)


def _parse_ofx_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now()
    value = value.strip()
    if len(value) >= 8 and value[:8].isdigit():
        return datetime.strptime(value[:8], "%Y%m%d").replace(hour=12)
    return _parse_datetime(value)


def _parse_tags(value: str | None) -> list[str]:
    if not value:
        return []
    return [tag.strip() for tag in re.split(r"[;|]", value) if tag.strip()]
