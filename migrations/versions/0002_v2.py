"""V2: budgets, scheduled, fx_rates; transactions.is_credit

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-10
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # transactions: add is_credit for transfer direction
    with op.batch_alter_table("transactions") as batch:
        batch.add_column(sa.Column("is_credit", sa.Boolean, nullable=True))

    op.create_table(
        "budgets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("category_id", sa.Integer, sa.ForeignKey("categories.id"), nullable=False),
        sa.Column("period", sa.String(10), nullable=False),   # month | quarter | year
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("rollover", sa.Boolean, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("archived_at", sa.DateTime, nullable=True),
        sa.CheckConstraint("period IN ('month','quarter','year')", name="ck_budget_period"),
        sa.UniqueConstraint("category_id", "period", name="uq_budget"),
    )
    op.create_index("idx_budget_category", "budgets", ["category_id"])

    op.create_table(
        "scheduled",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("template_json", sa.Text, nullable=False),  # JSON matching TransactionCreate fields
        sa.Column("freq", sa.String(10), nullable=False),     # daily | weekly | monthly | yearly
        sa.Column("interval", sa.Integer, nullable=False, server_default="1"),
        sa.Column("next_due", sa.DateTime, nullable=False),
        sa.Column("mode", sa.String(10), nullable=False, server_default="'auto'"),  # auto | remind
        sa.Column("active", sa.Boolean, nullable=False, server_default="1"),
        sa.Column("last_run_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.CheckConstraint("freq IN ('daily','weekly','monthly','yearly')", name="ck_sched_freq"),
        sa.CheckConstraint("mode IN ('auto','remind')", name="ck_sched_mode"),
    )
    op.create_index("idx_sched_next_due", "scheduled", ["next_due", "active"])

    op.create_table(
        "fx_rates",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("rate_date", sa.String(10), nullable=False),  # YYYY-MM-DD
        sa.Column("from_currency", sa.String(10), nullable=False),
        sa.Column("to_currency", sa.String(10), nullable=False),
        sa.Column("rate", sa.Numeric(18, 8), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("rate_date", "from_currency", "to_currency", name="uq_fx_rate"),
    )
    op.create_index("idx_fx_date", "fx_rates", ["rate_date"])


def downgrade():
    op.drop_index("idx_fx_date", "fx_rates")
    op.drop_table("fx_rates")
    op.drop_index("idx_sched_next_due", "scheduled")
    op.drop_table("scheduled")
    op.drop_index("idx_budget_category", "budgets")
    op.drop_table("budgets")
    with op.batch_alter_table("transactions") as batch:
        batch.drop_column("is_credit")
