# savvy_pocket — 功能規格

> 版本：v0.3（Phase 1-3 已完成）  
> 日期：2026-05-10  
> 對標：Money Pro（https://money.pro/tw/guide）

---

## 1. Vision & Non-Goals

### Vision

打造一個 **AI-native 個人記帳系統**。使用者用中文自然語言輸入，Hermes / Claude Code 解析語意後呼叫結構化 API 或 CLI 完成記帳。

> 「今天午餐牛肉麵 180」 → 一句話進帳簿。  
> 「五月餐飲花多少？」 → 一句話查報表。

### 設計信念

1. **AI 是介面**：Telegram、Claude Code、CLI 都是入口；LLM 負責理解語意。
2. **服務本身是純 CRUD / report API**：後端不持 LLM API key，不直接解析自然語言。
3. **資料屬於本地**：SQLite DB 存在 `~/.hermes/savvy_pocket.db`，不雲端化。
4. **Docker Hermes 是 consumer**：`hermes-gateway` / `hermes-webui` 不內嵌 savvy_pocket，只透過 host API 呼叫。

### Non-Goals

| 不做 | 原因 |
|------|------|
| 雲端同步、跨裝置即時同步 | 單人本機使用；以備份處理資料安全 |
| 手機原生 App | Telegram 已是行動入口 |
| 股票即時報價 / 投資組合追蹤 | 範圍過大，暫以手動資產帳戶處理 |
| 銀行 API 直連 | 台灣 Open Banking 不成熟；改以 CSV/OFX 匯入 |
| 多人共享帳本 | 單人使用，不處理權限與 multi-tenant |
| 內建 AI 理財建議 | 不是核心記帳需求 |

---

## 2. 使用情境

### UC-1：Telegram 一句話記帳

```
User: 早餐豆漿 35
Bot: 已記錄 餐飲/早餐 / $35 / 現金
```

Hermes gateway 在 Docker container 內收到訊息後，透過 `SAVVY_POCKET_URL=http://host.docker.internal:8765` 呼叫 host 上的 FastAPI。

### UC-2：Claude Code / CLI 批次操作

```bash
savvy add --account 現金 --category 餐飲/午餐 --amount 180 --note 牛肉麵
savvy ls --month 2026-05 --account 玉山卡
savvy balance
```

Claude Code 也可直接呼叫 REST API：`http://127.0.0.1:8765`。

### UC-3：報表與回顧

```
User: 五月份總共花多少？分類前五名？
Bot: 2026-05 支出、收入、淨額與分類佔比
```

### UC-4：匯入銀行 / 信用卡資料

```bash
curl -X POST "http://127.0.0.1:8765/import?format=csv" --data-binary @transactions.csv
curl -X POST "http://127.0.0.1:8765/import?format=ofx&account=活存" --data-binary @statement.ofx
```

---

## 3. Domain Model

### 3.1 Accounts（帳戶）

| Type | 範例 | 狀態 |
|------|------|------|
| `payment` | 現金、活存、悠遊卡 | 已支援 |
| `credit_card` | 玉山卡、中信卡 | 已支援 |
| `asset` | 股票、房屋、車 | 已支援 |
| `liability` | 房貸、車貸、學貸 | 已支援 |

欄位：`name`、`type`、`currency`、`opening_balance`、`archived_at`。

### 3.2 Categories（分類）

- 二層階層分類：例如 `餐飲/午餐`。
- `kind`：`income`、`expense`、`system`。
- `__transfer__` 為系統分類，用於轉帳，不納入收支報表。

### 3.3 Transactions（交易）

支援三種交易：

| kind | 說明 |
|------|------|
| `expense` | 支出，餘額扣款 |
| `income` | 收入，餘額加款 |
| `transfer` | 轉帳，以兩筆 transaction pair 表示 |

轉帳設計：
- 轉出方：`kind='transfer'`、`is_credit=False`
- 轉入方：`kind='transfer'`、`is_credit=True`
- 兩筆以 `transfer_pair_id` 互相連結

餘額計算：
- `income` 加
- `transfer + is_credit=True` 加
- 其他扣

### 3.4 Tags（標籤）

交易與標籤為多對多。用於跨分類查詢，例如 `出差`、`家用`、`報帳`。

### 3.5 Budgets（預算）

已支援：
- period：`month`、`quarter`、`year`
- rollover flag
- `/budgets/usage` 回傳本期使用狀況
- 使用率包含直接子分類

### 3.6 Scheduled（排程交易）

已支援：
- freq：`daily`、`weekly`、`monthly`、`yearly`
- interval
- `mode='auto'`：到期自動建立交易
- `mode='remind'`：只回傳提醒
- APScheduler 每小時掃描 due jobs

### 3.7 FX Rates（匯率）

已支援手動設定與查詢匯率，用於帳戶餘額 TWD 換算。

### 3.8 Import（匯入）

已支援：
- CSV raw body 匯入
- OFX raw body 匯入
- `dry_run=true` 預覽不寫入

CSV 欄位支援：`date/occurred_at`、`amount`、`kind`、`account`、`category`、`payee`、`note`、`tags`。

### 3.9 Profiles（多帳本）

設定 `SAVVY_PROFILE=work` 時 DB 路徑為：

```text
~/.hermes/savvy_pocket_work.db
```

若同時設定 `SAVVY_DB_PATH`，以 `SAVVY_DB_PATH` 為準。

---

## 4. 功能矩陣

| 功能 | Phase 1 | Phase 2 | Phase 3 |
|------|:---:|:---:|:---:|
| 多帳戶 payment / credit_card | ✅ | | |
| 二層分類 + 預設分類 | ✅ | | |
| 收入 / 支出 CRUD | ✅ | | |
| 標籤 | ✅ | | |
| 月報 / 帳戶餘額 / 查詢 | ✅ | | |
| REST API + OpenAPI | ✅ | | |
| CLI (`savvy`) | ✅ | | |
| Hermes tools | ✅ | 擴充 | ✅ |
| 帳戶間轉帳 | | ✅ | |
| 預算 | | ✅ | |
| 排程交易 | | ✅ | |
| 多幣別 / 匯率 | | ✅ | |
| 趨勢報表 | | ✅ | |
| CSV / OFX 匯入 | | | ✅ |
| 資產 / 負債帳戶 + 淨值報表 | | | ✅ |
| 多 profile | | | ✅ |
| 備份腳本 | | | ✅ |

刻意未做：
- macOS launchd 安裝
- 第三個 `savvy-pocket` Docker service
- 把 API 併入 `hermes-gateway` container
- Web UI
- 密碼 / Touch ID 鎖

---

## 5. REST API

Base URL：`http://127.0.0.1:8765`

| Method | Path | 說明 |
|--------|------|------|
| GET | `/health` | 健康檢查 |
| GET/POST | `/accounts` | 帳戶列表、新增 |
| PATCH | `/accounts/{id}` | 改名、archive |
| GET/POST | `/categories` | 分類樹、新增 |
| GET/POST | `/transactions` | 查詢、新增 |
| PATCH/DELETE | `/transactions/{id}` | 修改、刪除 |
| POST/DELETE | `/transfers` `/transfers/{id}` | 新增/刪除轉帳 pair |
| GET/POST | `/budgets` | 預算列表/新增 |
| PATCH | `/budgets/{id}` | 更新預算 |
| GET | `/budgets/usage` | 預算使用率 |
| GET/POST | `/scheduled` | 排程交易列表/新增 |
| PATCH | `/scheduled/{id}` | 更新排程 |
| POST | `/scheduled/run-due` | 手動執行 due jobs |
| GET/POST | `/fx-rates` | 匯率查詢/設定 |
| GET | `/reports/monthly` | 月報 |
| GET | `/reports/balance` | 帳戶餘額 |
| GET | `/reports/trend` | N 月趨勢 |
| GET | `/reports/net-worth` | 資產/負債淨值 |
| POST | `/import?format=csv|ofx` | 匯入交易 |

---

## 6. Hermes Tools

目前註冊 6 個 tools：

| Tool | 說明 |
|------|------|
| `savvy_add_transaction` | 新增收支 |
| `savvy_query_transactions` | 查詢明細 |
| `savvy_monthly_report` | 月報 |
| `savvy_transfer` | 帳戶轉帳 |
| `savvy_budget_check` | 預算使用狀況 |
| `savvy_trend` | N 月趨勢 |

Docker gateway 使用：

```env
SAVVY_POCKET_URL=http://host.docker.internal:8765
```

所有 Hermes tool 都透過 host 上同一個 FastAPI process 存取同一份 DB。

---

## 7. Out-of-Scope

- 自動分類模型訓練
- 銀行 API 直連
- 收據照片 OCR attachment flow
- Split transaction
- Web UI
- Multi-tenant
- 內建雲端同步

---

## 8. 驗收狀態

截至 2026-05-10：

```text
38 passed
```

API、Hermes gateway container 到 host API 的連線，以及現有 DB schema repair 已驗證。

下一份請看 `arch.md`。
