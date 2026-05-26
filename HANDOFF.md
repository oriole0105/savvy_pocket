# savvy_pocket — 開發交接計畫

> 給下一個接手開發者（ChatGPT / Claude Code）的完整說明。  
> 截至 2026-05-10，Phase 1 + Phase 2 + Phase 3 已完成，38/38 tests pass。

---

## 一、目前狀態

**savvy_pocket** 是一個 AI-native 個人記帳系統：

- 使用者用中文自然語言記帳。
- Hermes / Claude Code 負責把自然語言解析成結構化參數。
- savvy_pocket 後端只提供 REST API / CLI / 報表，不在 server 端跑 LLM。
- 資料庫是本機 SQLite：`~/.hermes/savvy_pocket.db`。

目前採用 **方案二：host API + Docker consumers**。

- `savvy_pocket` API 跑在 host：`http://127.0.0.1:8765`
- `hermes-gateway` / `hermes-webui` 跑在 Docker，但只作為 consumer。
- Docker 內透過 `http://host.docker.internal:8765` 呼叫 host API。
- **不要新增第三個 `savvy-pocket` Docker service。**
- **不要做 macOS launchd 安裝。**
- **不要把 API 併入 hermes-gateway container。**

---

## 二、技術棧

| 層級 | 技術 |
|------|------|
| 語言 | Python 3.12 |
| Web API | FastAPI + uvicorn |
| ORM | SQLAlchemy 2.0 |
| DB | SQLite（WAL 模式） |
| Schema | Pydantic v2 |
| Migration | Alembic |
| CLI | Typer + Rich |
| 背景排程 | APScheduler 3.x |
| 套件管理 | uv |

---

## 三、實際拓樸

```
Telegram
   |
   v
hermes-gateway container
   |
   | HTTP SAVVY_POCKET_URL=http://host.docker.internal:8765
   v
Host FastAPI app
   |
   v
~/.hermes/savvy_pocket.db
```

Claude Code / host CLI 則直接呼叫：

```text
http://127.0.0.1:8765
```

因此 Telegram、Hermes WebUI agent、Claude Code、CLI 都使用同一個 host API，也就是同一份 DB。

---

## 四、專案根目錄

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
├── arch.md
└── HANDOFF.md
```

---

## 五、資料庫與 migration

### Tables

```sql
accounts
categories
transactions
transaction_tags
tags
budgets
scheduled
fx_rates
```

### 關鍵欄位

`transactions.is_credit` 是轉帳方向欄位：

- `transfer + is_credit=True`：轉入，加餘額
- `transfer + is_credit=False`：轉出，扣餘額
- expense / income 舊資料若 `is_credit=NULL`，餘額公式仍正確

### 目前 DB 修復狀態

曾遇到既有 Phase 1 DB 有 V2 表但缺 `transactions.is_credit`，導致 API startup 失敗：

```text
sqlite3.OperationalError: no such column: transactions.is_credit
```

已修復：

- 備份：`~/.hermes/backups/savvy_pre_v2_repair_20260510.db`
- 已補欄位：`ALTER TABLE transactions ADD COLUMN is_credit BOOLEAN`
- Alembic 已 stamp：`0002`

接手後可驗證：

```bash
sqlite3 ~/.hermes/savvy_pocket.db 'PRAGMA table_info(transactions); SELECT * FROM alembic_version;'
```

預期看到 `is_credit` 欄位與 `0002`。

---

## 六、已完成 API

| Method | Path | 說明 |
|--------|------|------|
| GET | `/health` | 健康檢查 |
| GET/POST | `/accounts` | 帳戶列表、新增 |
| PATCH | `/accounts/{id}` | 改名、archive |
| GET/POST | `/categories` | 分類樹、新增 |
| GET/POST | `/transactions` | 查詢、新增 |
| PATCH/DELETE | `/transactions/{id}` | 修改、刪除 |
| POST/DELETE | `/transfers` `/transfers/{id}` | 轉帳新增、刪除 |
| GET/POST | `/budgets` | 預算 CRUD |
| PATCH | `/budgets/{id}` | 修改預算 |
| GET | `/budgets/usage` | 預算使用率 |
| GET/POST | `/scheduled` | 排程 CRUD |
| PATCH | `/scheduled/{id}` | 暫停/恢復/調整 |
| POST | `/scheduled/run-due` | 手動觸發 due jobs |
| GET/POST | `/fx-rates` | 匯率查詢、設定 |
| GET | `/reports/monthly` | 月報 |
| GET | `/reports/balance` | 帳戶餘額 |
| GET | `/reports/trend` | N 月趨勢 |
| GET | `/reports/net-worth` | 資產/負債淨值 |
| POST | `/import?format=csv|ofx` | CSV / OFX 匯入 |

---

## 七、Hermes 整合

### 已註冊 tools

位於 `hermes_tool/savvy_pocket_tool.py`，並已複製到：

```text
/Users/oriole/Documents/AI/hermes-agent/tools/savvy_pocket_tool.py
```

Tools：

| Tool name | 用途 |
|-----------|------|
| `savvy_add_transaction` | 新增收支 |
| `savvy_query_transactions` | 查詢明細 |
| `savvy_monthly_report` | 月報 |
| `savvy_transfer` | 帳戶轉帳 |
| `savvy_budget_check` | 預算使用狀況 |
| `savvy_trend` | N 月趨勢 |

### 重要：不要用 symlink

`hermes_tool/install.sh` 現在會 copy 實體檔，不再 symlink。

原因：Docker container 只 mount `hermes-agent` 到 `/opt/hermes`；如果 `tools/savvy_pocket_tool.py` 是指向 `savvy_pocket` repo 的 host symlink，container 內會找不到 target，導致 hermes-webui build 失敗。

### toolsets.py

`/Users/oriole/Documents/AI/hermes-agent/toolsets.py` 的 `_HERMES_CORE_TOOLS` 已加入：

```python
"savvy_add_transaction",
"savvy_query_transactions",
"savvy_monthly_report",
"savvy_transfer",
"savvy_budget_check",
"savvy_trend",
```

所以 `hermes-cli` 與 `hermes-telegram` 都能用。

### docker-compose

`/Users/oriole/Documents/AI/hermes-webui/docker-compose.yml` 只應有：

```text
hermes-webui
hermes-gateway
```

不要有 `savvy-pocket` service。

`hermes-webui` 和 `hermes-gateway` environment 都應包含：

```env
SAVVY_POCKET_URL=http://host.docker.internal:8765
```

驗證：

```bash
cd /Users/oriole/Documents/AI/hermes-webui
docker compose config --services
docker compose exec -T hermes-gateway python -c 'import os; print(os.environ.get("SAVVY_POCKET_URL"))'
```

---

## 八、啟動方式

### 1. 啟動 host API

```bash
cd /Users/oriole/Documents/AI/savvy_pocket
uv run uvicorn app.main:app --host 127.0.0.1 --port 8765
```

如果在 Codex 沙盒中執行，`uv` 可能需要讀寫 `/Users/oriole/.cache/uv`，需要 escalated permission。

### 2. 健康檢查

```bash
curl http://127.0.0.1:8765/health
```

預期：

```json
{"status":"ok","version":"0.2.0"}
```

### 3. 從 gateway container 檢查連線

```bash
cd /Users/oriole/Documents/AI/hermes-webui
docker compose exec -T hermes-gateway python -c \
  'import urllib.request; print(urllib.request.urlopen("http://host.docker.internal:8765/health", timeout=3).read().decode())'
```

### 4. 重啟 Hermes

```bash
cd /Users/oriole/Documents/AI/hermes-webui
docker compose up -d hermes-webui hermes-gateway
```

---

## 九、Phase 3 已完成項目

| 項目 | 狀態 |
|------|------|
| Hermes toolsets.py 整合 | 完成 |
| Docker 方案二整合 | 完成 |
| CSV / OFX 匯入 | 完成 |
| 資產 / 負債帳戶 + 淨值報表 | 完成 |
| 多 profile DB path | 完成 |
| 備份腳本 | 完成 |
| spec.md / arch.md 更新 | 完成 |

刻意不做：

- macOS launchd 服務化
- 每日備份 launchd job
- 第三個 Docker service
- API 併入 gateway container
- Web UI

---

## 十、已知限制與 Gotcha

| 問題 | 說明 |
|------|------|
| `category_prefix` 只比對葉子節點 `name` | 用 `category_prefix="房租"` 而不是 `"居住"` |
| Budget 使用率只含一層子分類 | `budget_service.get_usage` 目前只取 direct children |
| Transfer 刪除順序敏感 | 需先清 `transfer_pair_id=None` 再刪兩筆 |
| Scheduled `next_due` 存 midnight | 避免午前比較失效 |
| Docker 內不能用 `127.0.0.1:8765` 連 host API | 用 `host.docker.internal:8765` |
| Hermes tool 不要 symlink | 需 copy 實體檔到 `hermes-agent/tools` |
| `uv run` 在沙盒可能被 cache 權限擋住 | 需要 escalated permission |

---

## 十一、快速驗證清單

```bash
# 1. 測試全過
cd /Users/oriole/Documents/AI/savvy_pocket
uv run --extra dev python -m pytest tests/ -v  # 預期 38 passed

# 2. 啟動 host API
uv run uvicorn app.main:app --host 127.0.0.1 --port 8765

# 3. host health
curl http://127.0.0.1:8765/health

# 4. gateway container health to host API
cd /Users/oriole/Documents/AI/hermes-webui
docker compose exec -T hermes-gateway python -c \
  'import urllib.request; print(urllib.request.urlopen("http://host.docker.internal:8765/health").read().decode())'

# 5. 確認沒有第三個 savvy-pocket service
docker compose config --services
```

---

## 十二、後續可能工作

- Web UI：Next.js，放 `web/`，純吃 REST API。
- Split transaction。
- 收據照片 OCR / attachment flow。
- 匯入 job history table。
- 如果 API 未來不只綁 localhost，再加 token auth。

---

> 詳細規格見 `spec.md`；架構與操作細節見 `arch.md`。
