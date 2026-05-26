# savvy_pocket — 實作架構

> 版本：v0.3（Phase 1-3 已完成）  
> 日期：2026-05-10  
> 對應 spec：`./spec.md`

---

## 1. Topology

目前採用「host API + Docker consumers」架構，不新增 `savvy-pocket` Docker service。

```
┌─────────────┐
│  Telegram   │
└──────┬──────┘
       │ message
       ▼
┌────────────────────┐
│ hermes-gateway     │
│ Docker container   │
└─────────┬──────────┘
          │ HTTP
          │ SAVVY_POCKET_URL=http://host.docker.internal:8765
          ▼
┌────────────────────┐        ┌────────────────────┐
│ Host FastAPI app   │◄───────┤ Claude Code / CLI  │
│ uvicorn :8765      │ HTTP   │ 127.0.0.1:8765     │
└─────────┬──────────┘        └────────────────────┘
          │ SQLAlchemy
          ▼
┌────────────────────────────┐
│ SQLite WAL                 │
│ ~/.hermes/savvy_pocket.db  │
└────────────────────────────┘
```

`hermes-webui` 也帶有同一個 `SAVVY_POCKET_URL`，如其 agent/tool 流程需要呼叫 savvy_pocket，會走同一個 host API。

### 核心決策

- **所有入口共用同一個 host API**：Telegram、Hermes WebUI agent、Claude Code、CLI 都打同一個 `uvicorn` process。
- **DB 單一來源**：預設 DB 是 `~/.hermes/savvy_pocket.db`。
- **不新增第三個 Docker service**：避免多一份 API lifecycle 與可能的 DB 路徑分歧。
- **Hermes tool 使用實體檔 copy**：Docker container 只 mount `hermes-agent`，host-only symlink 會在 container 內失效。

---

## 2. Runtime Components

| Component | 位置 | 職責 |
|-----------|------|------|
| FastAPI app | host：`/Users/oriole/Documents/AI/savvy_pocket/app` | REST API、seed、scheduled runner |
| SQLite DB | host：`~/.hermes/savvy_pocket.db` | 單一帳本資料 |
| CLI | host：`cli/savvy.py` | 終端機操作，透過 API 呼叫 |
| Hermes tool | `hermes_agent/tools/savvy_pocket_tool.py` | Docker gateway 內載入，HTTP 呼叫 API |
| hermes-gateway | Docker | Telegram gateway / agent runtime |
| hermes-webui | Docker | Web agent UI |

---

## 3. 目錄結構

```
savvy_pocket/
├── app/
│   ├── config.py
│   ├── db.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── routers/
│   │   ├── accounts.py
│   │   ├── budgets.py
│   │   ├── categories.py
│   │   ├── fx.py
│   │   ├── imports.py
│   │   ├── reports.py
│   │   ├── scheduled.py
│   │   ├── transactions.py
│   │   └── transfers.py
│   └── services/
│       ├── account_service.py
│       ├── budget_service.py
│       ├── category_service.py
│       ├── fx_service.py
│       ├── import_service.py
│       ├── report_service.py
│       ├── scheduled_service.py
│       ├── transaction_service.py
│       └── transfer_service.py
├── cli/
│   └── savvy.py
├── hermes_tool/
│   ├── savvy_pocket_tool.py
│   └── install.sh
├── migrations/
│   └── versions/
│       ├── 0001_init.py
│       └── 0002_v2.py
├── scripts/
│   └── backup.sh
├── seeds/
│   └── default_categories.yaml
├── tests/
├── README.md
├── spec.md
└── arch.md
```

---

## 4. Database

### 4.1 Tables

目前 schema 有 8 張表：

| Table | 說明 |
|-------|------|
| `accounts` | 帳戶：payment / credit_card / asset / liability |
| `categories` | 階層分類：income / expense / system |
| `transactions` | 收支與轉帳交易 |
| `transaction_tags` | transaction-tag 多對多 |
| `tags` | 標籤 |
| `budgets` | 預算 |
| `scheduled` | 排程交易 |
| `fx_rates` | 匯率 |

### 4.2 Balance Formula

餘額不存 current balance，查詢時計算：

```python
case(
    (Transaction.kind == "income", Transaction.amount),
    (
        (Transaction.kind == "transfer") & (Transaction.is_credit == True),
        Transaction.amount,
    ),
    else_=-Transaction.amount,
)
```

### 4.3 Transfer

轉帳以兩筆 `transactions` 表示：

- debit side：`is_credit=False`
- credit side：`is_credit=True`
- `transfer_pair_id` 互相連結

刪除轉帳時需先清空 pair FK，再刪兩筆，避免 FK constraint 順序問題。

### 4.4 Migration Notes

Alembic revisions：

| Revision | 內容 |
|----------|------|
| `0001` | V1 基礎 schema |
| `0002` | budgets、scheduled、fx_rates、`transactions.is_credit` |

既有 Phase 1 DB 若已有 V2 表但缺 `is_credit`，需要：

1. 備份 DB
2. `ALTER TABLE transactions ADD COLUMN is_credit BOOLEAN`
3. `uv run alembic stamp head`

目前 `~/.hermes/savvy_pocket.db` 已修復並 stamp 到 `0002`。

### 4.5 WAL / Pragmas

連線時設定：

- `PRAGMA journal_mode=WAL`
- `PRAGMA foreign_keys=ON`
- `PRAGMA synchronous=NORMAL`

---

## 5. Configuration

`app/config.py` 使用 `SAVVY_` prefix。

| Env | 預設 | 說明 |
|-----|------|------|
| `SAVVY_DB_PATH` | `~/.hermes/savvy_pocket.db` | 明確指定 DB |
| `SAVVY_PROFILE` | unset | 推導 profile DB |
| `SAVVY_HOST` | `127.0.0.1` | API host |
| `SAVVY_PORT` | `8765` | API port |
| `SAVVY_DEFAULT_ACCOUNT` | `現金` | 預設帳戶 |

Profile path：

```text
SAVVY_PROFILE=work -> ~/.hermes/savvy_pocket_work.db
```

若 `SAVVY_DB_PATH` 存在，優先使用 `SAVVY_DB_PATH`。

---

## 6. API Routers

| Router | Prefix | 說明 |
|--------|--------|------|
| `accounts.py` | `/accounts` | 帳戶 |
| `categories.py` | `/categories` | 分類 |
| `transactions.py` | `/transactions` | 收支 |
| `transfers.py` | `/transfers` | 轉帳 |
| `budgets.py` | `/budgets` | 預算 |
| `scheduled.py` | `/scheduled` | 排程 |
| `fx.py` | `/fx-rates` | 匯率 |
| `reports.py` | `/reports` | 月報、餘額、趨勢、淨值 |
| `imports.py` | `/import` | CSV / OFX 匯入 |

---

## 7. Hermes Integration

### 7.1 Tool File

Source：

```text
hermes_tool/savvy_pocket_tool.py
```

Installed copy：

```text
/Users/oriole/Documents/AI/hermes-agent/tools/savvy_pocket_tool.py
```

使用 copy，不使用 symlink，原因是 Docker container 內只 mount `hermes-agent`，symlink 到 `savvy_pocket` repo 的 host path 會失效。

### 7.2 Registered Tools

| Tool | Endpoint |
|------|----------|
| `savvy_add_transaction` | `POST /transactions` |
| `savvy_query_transactions` | `GET /transactions` |
| `savvy_monthly_report` | `GET /reports/monthly` |
| `savvy_transfer` | `POST /transfers` |
| `savvy_budget_check` | `GET /budgets/usage` |
| `savvy_trend` | `GET /reports/trend` |

### 7.3 Toolsets

`/Users/oriole/Documents/AI/hermes-agent/toolsets.py` 的 `_HERMES_CORE_TOOLS` 已加入 6 個 `savvy_*` tools，因此 `hermes-cli` 與 `hermes-telegram` 都可用。

### 7.4 Docker Compose

`/Users/oriole/Documents/AI/hermes-webui/docker-compose.yml` 只保留：

```text
hermes-webui
hermes-gateway
```

兩者 environment 都設定：

```env
SAVVY_POCKET_URL=http://host.docker.internal:8765
```

---

## 8. Startup

### 8.1 Host API

```bash
cd /Users/oriole/Documents/AI/savvy_pocket
uv run uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Health check：

```bash
curl http://127.0.0.1:8765/health
```

Expected：

```json
{"status":"ok","version":"0.2.0"}
```

### 8.2 Hermes Docker

```bash
cd /Users/oriole/Documents/AI/hermes-webui
docker compose up -d hermes-webui hermes-gateway
```

Gateway container connectivity check：

```bash
docker compose exec -T hermes-gateway python -c \
  'import urllib.request; print(urllib.request.urlopen("http://host.docker.internal:8765/health").read().decode())'
```

---

## 9. Import

`POST /import` accepts raw body, not multipart.

CSV：

```bash
curl -X POST "http://127.0.0.1:8765/import?format=csv" \
  --data-binary @transactions.csv
```

OFX：

```bash
curl -X POST "http://127.0.0.1:8765/import?format=ofx&account=活存" \
  --data-binary @statement.ofx
```

Dry run：

```bash
curl -X POST "http://127.0.0.1:8765/import?format=csv&dry_run=true" \
  --data-binary @transactions.csv
```

---

## 10. Backup

Manual script：

```bash
scripts/backup.sh
```

Defaults：

| Env | Default |
|-----|---------|
| `SAVVY_DB_PATH` | `~/.hermes/savvy_pocket.db` |
| `SAVVY_BACKUP_DIR` | `~/.hermes/backups` |
| `SAVVY_BACKUP_RETENTION_DAYS` | `30` |

---

## 11. Testing

Current suite：

```bash
uv run --extra dev python -m pytest tests/ -v
```

Current result：

```text
38 passed
```

Coverage includes:

- transaction CRUD
- transfer pair behavior
- budget usage
- scheduled jobs
- reports: monthly, balance, trend, net worth
- import: CSV, OFX, dry run
- profile config

---

## 12. Operational Gotchas

| Issue | Note |
|-------|------|
| Docker cannot use `127.0.0.1:8765` for host API | Use `host.docker.internal:8765` inside containers |
| Hermes tool must be regular file | Symlink target outside `hermes-agent` is broken inside Docker |
| Phase 1 DB may miss `is_credit` | Back up, add column, stamp Alembic head |
| API must be running on host | Scheme 2 intentionally keeps savvy_pocket outside Docker |
| `uv` may need user cache access | In sandboxed automation, run with approval if `/Users/oriole/.cache/uv` is blocked |

---

## 13. Future Work

- Web UI under `web/`
- Split transaction
- receipt OCR / attachments
- explicit import job history table
- token auth if API is ever exposed beyond localhost
