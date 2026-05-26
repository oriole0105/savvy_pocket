from datetime import datetime, date
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


# ── Accounts ──────────────────────────────────────────────────────────────────

class AccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    type: Literal["payment", "credit_card", "asset", "liability"] = "payment"
    currency: str = "TWD"
    opening_balance: float = 0.0


class AccountUpdate(BaseModel):
    name: Optional[str] = None
    archived: Optional[bool] = None


class AccountOut(BaseModel):
    id: int
    name: str
    type: str
    currency: str
    opening_balance: float
    balance: float
    archived_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ── Categories ────────────────────────────────────────────────────────────────

class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    kind: Literal["income", "expense"]
    parent_id: Optional[int] = None


class CategoryOut(BaseModel):
    id: int
    name: str
    kind: str
    parent_id: Optional[int] = None
    full_path: str
    children: list["CategoryOut"] = []

    model_config = {"from_attributes": True}


CategoryOut.model_rebuild()


# ── Transactions ──────────────────────────────────────────────────────────────

class TransactionCreate(BaseModel):
    amount: float = Field(..., gt=0)
    kind: Literal["expense", "income"]
    account: str = Field(..., description="帳戶名稱")
    category: str = Field(..., description="分類路徑，格式『父/子』或單層")
    occurred_at: Optional[datetime] = None
    payee: Optional[str] = None
    note: Optional[str] = None
    tags: list[str] = []

    @field_validator("occurred_at", mode="before")
    @classmethod
    def parse_date(cls, v):
        if v is None:
            return datetime.now()
        if isinstance(v, str) and len(v) == 10:
            return datetime.fromisoformat(v + "T12:00:00")
        return v


class TransactionUpdate(BaseModel):
    amount: Optional[float] = Field(None, gt=0)
    kind: Optional[Literal["expense", "income"]] = None
    account: Optional[str] = None
    category: Optional[str] = None
    occurred_at: Optional[datetime] = None
    payee: Optional[str] = None
    note: Optional[str] = None
    tags: Optional[list[str]] = None


class CategorySummary(BaseModel):
    id: int
    name: str
    full_path: str


class AccountSummary(BaseModel):
    id: int
    name: str
    balance_after: float


class TransactionOut(BaseModel):
    id: int
    occurred_at: datetime
    kind: str
    amount: float
    account: AccountSummary
    category: CategorySummary
    payee: Optional[str] = None
    note: Optional[str] = None
    tags: list[str] = []
    created_at: datetime
    today_category_total: Optional[float] = None

    model_config = {"from_attributes": True}


class TransactionQuery(BaseModel):
    from_date: Optional[date] = Field(None, alias="from")
    to_date: Optional[date] = Field(None, alias="to")
    category_prefix: Optional[str] = None
    account: Optional[str] = None
    tag: Optional[str] = None
    limit: int = Field(50, ge=1, le=500)
    offset: int = 0

    model_config = {"populate_by_name": True}


# ── Transfer ──────────────────────────────────────────────────────────────────

class TransferCreate(BaseModel):
    from_account: str = Field(..., description="轉出帳戶")
    to_account: str = Field(..., description="轉入帳戶")
    amount: float = Field(..., gt=0)
    occurred_at: Optional[datetime] = None
    note: Optional[str] = None

    @field_validator("occurred_at", mode="before")
    @classmethod
    def parse_date(cls, v):
        if v is None:
            return datetime.now()
        if isinstance(v, str) and len(v) == 10:
            return datetime.fromisoformat(v + "T12:00:00")
        return v


class TransferOut(BaseModel):
    debit_tx_id: int
    credit_tx_id: int
    from_account: str
    to_account: str
    amount: float
    occurred_at: datetime
    from_balance_after: float
    to_balance_after: float


# ── Budgets ───────────────────────────────────────────────────────────────────

class BudgetCreate(BaseModel):
    category: str = Field(..., description="分類路徑，如 餐飲 或 餐飲/午餐")
    period: Literal["month", "quarter", "year"] = "month"
    amount: float = Field(..., gt=0)
    rollover: bool = False


class BudgetUpdate(BaseModel):
    amount: Optional[float] = Field(None, gt=0)
    rollover: Optional[bool] = None
    archived: Optional[bool] = None


class BudgetUsage(BaseModel):
    id: int
    category: str
    period: str
    budgeted: float
    spent: float
    remaining: float
    percentage: float
    rollover: bool
    over_budget: bool


class BudgetOut(BaseModel):
    id: int
    category_id: int
    category: str
    period: str
    amount: float
    rollover: bool


# ── Scheduled ─────────────────────────────────────────────────────────────────

class ScheduledCreate(BaseModel):
    name: str = Field(..., description="排程名稱，如 每月房租")
    template: TransactionCreate = Field(..., description="交易模板")
    freq: Literal["daily", "weekly", "monthly", "yearly"] = "monthly"
    interval: int = Field(1, ge=1, description="每幾個 freq 執行一次")
    start_date: date = Field(..., description="第一次執行日期 YYYY-MM-DD")
    mode: Literal["auto", "remind"] = "auto"


class ScheduledOut(BaseModel):
    id: int
    name: str
    freq: str
    interval: int
    next_due: datetime
    mode: str
    active: bool
    last_run_at: Optional[datetime] = None
    template_summary: str  # human-readable summary of template

    model_config = {"from_attributes": True}


class ScheduledUpdate(BaseModel):
    active: Optional[bool] = None
    mode: Optional[Literal["auto", "remind"]] = None
    next_due: Optional[date] = None
    amount: Optional[float] = None


# ── FxRates ───────────────────────────────────────────────────────────────────

class FxRateCreate(BaseModel):
    rate_date: date
    from_currency: str = Field(..., min_length=3, max_length=10)
    to_currency: str = Field(..., min_length=3, max_length=10)
    rate: float = Field(..., gt=0)


class FxRateOut(BaseModel):
    id: int
    rate_date: str
    from_currency: str
    to_currency: str
    rate: float

    model_config = {"from_attributes": True}


# ── Reports ───────────────────────────────────────────────────────────────────

class CategoryBreakdown(BaseModel):
    category: str
    amount: float
    percentage: float
    count: int


class MonthlyReport(BaseModel):
    month: str
    total_income: float
    total_expense: float
    net: float
    top_expense_categories: list[CategoryBreakdown]
    top_income_categories: list[CategoryBreakdown]


class MonthSummary(BaseModel):
    month: str
    income: float
    expense: float
    net: float


class TrendReport(BaseModel):
    months: list[MonthSummary]


class BalanceReport(BaseModel):
    accounts: list[AccountOut]
    total_balance: float
    total_balance_twd: float  # converted to TWD if multi-currency


class NetWorthReport(BaseModel):
    month: str
    assets: float
    liabilities: float
    net_worth: float
    assets_twd: float
    liabilities_twd: float
    net_worth_twd: float
    accounts: list[AccountOut]


# ── Import ───────────────────────────────────────────────────────────────────

class ImportTransactionPreview(BaseModel):
    amount: float
    kind: Literal["expense", "income"]
    account: str
    category: str
    occurred_at: datetime
    payee: Optional[str] = None
    note: Optional[str] = None
    tags: list[str] = []


class ImportResult(BaseModel):
    imported: int
    skipped: int
    dry_run: bool
    transactions: list[ImportTransactionPreview]
    errors: list[str] = []


# ── Error ─────────────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    error: str
    detail: str
    did_you_mean: Optional[list[str]] = None
    available: Optional[list[str]] = None
