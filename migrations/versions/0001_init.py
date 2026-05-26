"""init schema

Revision ID: 0001
Create Date: 2026-05-10
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("currency", sa.String(10), nullable=False, server_default="TWD"),
        sa.Column("opening_balance", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("archived_at", sa.DateTime, nullable=True),
        sa.CheckConstraint("type IN ('payment','credit_card','asset','liability')", name="ck_account_type"),
    )
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("parent_id", sa.Integer, sa.ForeignKey("categories.id"), nullable=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("archived_at", sa.DateTime, nullable=True),
        sa.CheckConstraint("kind IN ('income','expense')", name="ck_category_kind"),
        sa.UniqueConstraint("parent_id", "name", "kind", name="uq_category"),
    )
    op.create_index("idx_categories_parent", "categories", ["parent_id"])
    op.create_table(
        "transactions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("occurred_at", sa.DateTime, nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("account_id", sa.Integer, sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("category_id", sa.Integer, sa.ForeignKey("categories.id"), nullable=False),
        sa.Column("payee", sa.String(200), nullable=True),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.Column("transfer_pair_id", sa.Integer, sa.ForeignKey("transactions.id"), nullable=True),
        sa.Column("budget_id", sa.Integer, nullable=True),
        sa.Column("scheduled_id", sa.Integer, nullable=True),
        sa.CheckConstraint("kind IN ('expense','income','transfer')", name="ck_tx_kind"),
        sa.CheckConstraint("amount > 0", name="ck_tx_amount"),
    )
    op.create_index("idx_tx_occurred", "transactions", ["occurred_at"])
    op.create_index("idx_tx_account", "transactions", ["account_id"])
    op.create_index("idx_tx_category", "transactions", ["category_id"])
    op.create_table(
        "tags",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
    )
    op.create_table(
        "transaction_tags",
        sa.Column("transaction_id", sa.Integer, sa.ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.Integer, sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade():
    op.drop_table("transaction_tags")
    op.drop_table("tags")
    op.drop_index("idx_tx_category", "transactions")
    op.drop_index("idx_tx_account", "transactions")
    op.drop_index("idx_tx_occurred", "transactions")
    op.drop_table("transactions")
    op.drop_index("idx_categories_parent", "categories")
    op.drop_table("categories")
    op.drop_table("accounts")
