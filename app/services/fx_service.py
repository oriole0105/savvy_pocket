from datetime import datetime, date
from sqlalchemy.orm import Session
from ..models import FxRate
from ..schemas import FxRateCreate, FxRateOut


def upsert(db: Session, data: FxRateCreate) -> FxRateOut:
    existing = db.query(FxRate).filter(
        FxRate.rate_date == data.rate_date.isoformat(),
        FxRate.from_currency == data.from_currency.upper(),
        FxRate.to_currency == data.to_currency.upper(),
    ).first()
    if existing:
        existing.rate = data.rate
        db.commit()
        return _to_out(existing)
    fx = FxRate(
        rate_date=data.rate_date.isoformat(),
        from_currency=data.from_currency.upper(),
        to_currency=data.to_currency.upper(),
        rate=data.rate,
    )
    db.add(fx)
    db.commit()
    db.refresh(fx)
    return _to_out(fx)


def get_all(db: Session) -> list[FxRateOut]:
    return [_to_out(r) for r in db.query(FxRate).order_by(FxRate.rate_date.desc()).limit(100).all()]


def get_rate(db: Session, from_currency: str, to_currency: str, ref_date: date | None = None) -> float | None:
    """Fetch the most recent rate on or before ref_date. Returns None if TWD→TWD (=1)."""
    from_currency = from_currency.upper()
    to_currency = to_currency.upper()
    if from_currency == to_currency:
        return 1.0
    date_str = (ref_date or date.today()).isoformat()
    row = (
        db.query(FxRate)
        .filter(
            FxRate.from_currency == from_currency,
            FxRate.to_currency == to_currency,
            FxRate.rate_date <= date_str,
        )
        .order_by(FxRate.rate_date.desc())
        .first()
    )
    return float(row.rate) if row else None


def _to_out(r: FxRate) -> FxRateOut:
    return FxRateOut(id=r.id, rate_date=r.rate_date, from_currency=r.from_currency,
                     to_currency=r.to_currency, rate=float(r.rate))
