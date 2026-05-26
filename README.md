# savvy_pocket

AI-native 個人記帳系統。透過 Hermes/Telegram 或 Claude Code 自然語言輸入，自動記帳。

## 快速開始

```bash
cd /Users/oriole/Documents/AI/savvy_pocket

# 安裝依賴（需 uv）
uv venv && uv sync

# 本機啟動 API 服務（開發用）
uv run uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload

# CLI 安裝
uv pip install -e .
savvy --help
```

資料庫自動建立於 `~/.hermes/savvy_pocket.db`（首次啟動時）。設定 `SAVVY_PROFILE=work` 時會改用 `~/.hermes/savvy_pocket_work.db`；若同時設定 `SAVVY_DB_PATH`，則以 `SAVVY_DB_PATH` 為準。

## CLI 常用指令

```bash
# 新增支出
savvy add --amount 180 --category 餐飲/午餐 --account 現金 --note 牛肉麵

# 新增收入
savvy add --amount 60000 --kind income --account 活存 --category 薪資

# 查詢本月
savvy ls --month 2026-05

# 查詢帳戶
savvy ls --account 玉山卡

# 月報
savvy report

# 帳戶餘額
savvy balance

# 帳戶管理
savvy account ls
savvy account add 悠遊卡 --type payment

# 分類管理
savvy category ls
savvy category add 副業收入 --kind income
```

加 `--json` 可輸出機器可讀 JSON：

```bash
savvy balance --json
savvy ls --month 2026-05 --json
```

## Hermes (Telegram) 整合

```bash
# 1. 安裝 Hermes tool 檔案到 hermes-agent/tools/
./hermes_tool/install.sh

# 2. hermes-agent/toolsets.py 需讓 hermes-telegram / hermes-cli 載入：
#    savvy_add_transaction, savvy_query_transactions, savvy_monthly_report,
#    savvy_transfer, savvy_budget_check, savvy_trend

# 3. 確認 savvy_pocket 服務在跑（port 8765）

# 4. 重啟 hermes-gateway
cd ~/Documents/AI/hermes-webui && docker compose restart hermes-gateway
```

完成後 Telegram 即可：
```
你：今天午餐牛肉麵 180
Bot：💸 已記錄 餐飲/午餐 / $180 / 現金
```

## Docker / Hermes 整合

```bash
cd /Users/oriole/Documents/AI/savvy_pocket
uv run uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Hermes Gateway 跑在 Docker 裡時，tool 透過 `SAVVY_POCKET_URL=http://host.docker.internal:8765` 呼叫 host 上的 API。Claude Code 與 CLI 則直接用 `http://127.0.0.1:8765`。這個專案不需要新增 Docker service；它只提供 API/CLI 給 Hermes 使用。

## 環境變數（.env）

```env
SAVVY_DB_PATH=~/.hermes/savvy_pocket.db
SAVVY_PROFILE=work
SAVVY_HOST=127.0.0.1
SAVVY_PORT=8765
SAVVY_DEFAULT_ACCOUNT=現金
```

`SAVVY_PROFILE` 會自動推導 DB 檔名；例如 `work` 對應 `~/.hermes/savvy_pocket_work.db`。若已設定 `SAVVY_DB_PATH`，profile 不會覆蓋它。

## 匯入資料

CSV 匯入使用 raw body，不需要 multipart：

```bash
curl -X POST "http://127.0.0.1:8765/import?format=csv" \
  --data-binary @transactions.csv
```

CSV 欄位支援 `date/occurred_at`, `amount`, `kind`, `account`, `category`, `payee`, `note`, `tags`。`tags` 可用 `|` 或 `;` 分隔。

OFX 匯入：

```bash
curl -X POST "http://127.0.0.1:8765/import?format=ofx&account=活存" \
  --data-binary @statement.ofx
```

先預覽不寫入：

```bash
curl -X POST "http://127.0.0.1:8765/import?format=csv&dry_run=true" \
  --data-binary @transactions.csv
```

## 淨值報表

```bash
curl "http://127.0.0.1:8765/reports/net-worth?month=2026-05"
```

## 測試

```bash
uv run pytest tests/ -v
```

## 資料備份

```bash
scripts/backup.sh
```

備份預設寫入 `~/.hermes/backups`，保留 30 天。可用 `SAVVY_BACKUP_DIR` 與 `SAVVY_BACKUP_RETENTION_DAYS` 覆蓋。

## V3 進度

- 帳戶間轉帳、預算、排程交易、多幣別匯率已完成。
- Phase 3 新增 CSV/OFX 匯入、資產/負債淨值報表、多 profile DB 路徑、每日備份腳本，以及 Hermes Docker gateway 透過 host API 呼叫的設定。

詳見 `spec.md` 功能矩陣。
