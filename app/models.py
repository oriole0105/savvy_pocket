from datetime import datetime, timezone
from sqlalchemy import (
    Integer, String, Numeric, Text, DateTime, Boolean,
    ForeignKey, CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="TWD")
    opening_balance: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    transactions: Mapped[list["Transaction"]] = relationship(back_populates="account")

    __table_args__ = (
        CheckConstraint("type IN ('payment','credit_card','asset','liability')", name="ck_account_type"),
    )


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("categories.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    parent: Mapped["Category | None"] = relationship("Category", remote_side="Category.id", back_populates="children")
    children: Mapped[list["Category"]] = relationship("Category", back_populates="parent")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="category")

    __table_args__ = (
        CheckConstraint("kind IN ('income','expense','system')", name="ck_category_kind"),
        UniqueConstraint("parent_id", "name", "kind", name="uq_category"),
        Index("idx_categories_parent", "parent_id"),
    )


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("accounts.id"), nullable=False)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("categories.id"), nullable=False)
    payee: Mapped[str | None] = mapped_column(String(200), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now, onupdate=_now)

    # V2 fields
    transfer_pair_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("transactions.id"), nullable=True)
    budget_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("budgets.id"), nullable=True)
    scheduled_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("scheduled.id"), nullable=True)
    is_credit: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # only for transfer kind

    account: Mapped[Account] = relationship(back_populates="transactions")
    category: Mapped[Category] = relationship(back_populates="transactions")
    tag_links: Mapped[list["TransactionTag"]] = relationship(back_populates="transaction", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("kind IN ('expense','income','transfer')", name="ck_tx_kind"),
        CheckConstraint("amount > 0", name="ck_tx_amount"),
        Index("idx_tx_occurred", "occurred_at"),
        Index("idx_tx_account", "account_id"),
        Index("idx_tx_category", "category_id"),
    )

    @property
    def tags(self) -> list[str]:
        return [tl.tag.name for tl in self.tag_links if tl.tag]


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    transaction_links: Mapped[list["TransactionTag"]] = relationship(back_populates="tag")


class TransactionTag(Base):
    __tablename__ = "transaction_tags"

    transaction_id: Mapped[int] = mapped_column(Integer, ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[int] = mapped_column(Integer, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)

    transaction: Mapped[Transaction] = relationship(back_populates="tag_links")
    tag: Mapped[Tag] = relationship(back_populates="transaction_links")


# ── V2 Models ─────────────────────────────────────────────────────────────────

class Budget(Base):
    __tablename__ = "budgets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("categories.id"), nullable=False)
    period: Mapped[str] = mapped_column(String(10), nullable=False)   # month | quarter | year
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    rollover: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    category: Mapped[Category] = relationship()
    transactions: Mapped[list[Transaction]] = relationship(
        primaryjoin="Transaction.budget_id == Budget.id",
        foreign_keys="Transaction.budget_id",
    )

    __table_args__ = (
        CheckConstraint("period IN ('month','quarter','year')", name="ck_budget_period"),
        UniqueConstraint("category_id", "period", name="uq_budget"),
        Index("idx_budget_category", "category_id"),
    )


class Scheduled(Base):
    __tablename__ = "scheduled"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    template_json: Mapped[str] = mapped_column(Text, nullable=False)  # JSON of TransactionCreate fields
    freq: Mapped[str] = mapped_column(String(10), nullable=False)     # daily | weekly | monthly | yearly
    interval: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    next_due: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    mode: Mapped[str] = mapped_column(String(10), nullable=False, default="auto")  # auto | remind
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)

    __table_args__ = (
        CheckConstraint("freq IN ('daily','weekly','monthly','yearly')", name="ck_sched_freq"),
        CheckConstraint("mode IN ('auto','remind')", name="ck_sched_mode"),
        Index("idx_sched_next_due", "next_due", "active"),
    )


class FxRate(Base):
    __tablename__ = "fx_rates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rate_date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    from_currency: Mapped[str] = mapped_column(String(10), nullable=False)
    to_currency: Mapped[str] = mapped_column(String(10), nullable=False)
    rate: Mapped[float] = mapped_column(Numeric(18, 8), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)

    __table_args__ = (
        UniqueConstraint("rate_date", "from_currency", "to_currency", name="uq_fx_rate"),
        Index("idx_fx_date", "rate_date"),
    )
