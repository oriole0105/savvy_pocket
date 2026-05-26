#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HERMES_TOOLS_DIR="$HOME/Documents/AI/hermes-agent/tools"
TARGET="$HERMES_TOOLS_DIR/savvy_pocket_tool.py"

echo "=== savvy_pocket Hermes Tool Installer ==="

if [ ! -d "$HERMES_TOOLS_DIR" ]; then
    echo "❌ hermes-agent/tools 目錄不存在：$HERMES_TOOLS_DIR"
    exit 1
fi

# Copy a regular file instead of a symlink. Docker containers mount
# hermes-agent at /opt/hermes, so a host-only symlink target is broken inside.
cp "$SCRIPT_DIR/savvy_pocket_tool.py" "$TARGET"
echo "✅ Tool copied：$TARGET"

echo ""
echo "接下來請手動："
echo "1. 在 hermes-agent/toolsets.py 的 hermes-telegram / hermes-cli toolset 加入："
echo "   savvy_add_transaction, savvy_query_transactions, savvy_monthly_report,"
echo "   savvy_transfer, savvy_budget_check, savvy_trend"
echo ""
echo "2. 確認 savvy_pocket 服務正在跑（port 8765）："
echo "   cd $SCRIPT_DIR/.. && uv run uvicorn app.main:app --host 127.0.0.1 --port 8765"
echo ""
echo "3. Docker gateway 使用 host API URL："
echo "   SAVVY_POCKET_URL=http://host.docker.internal:8765"
echo ""
echo "4. 重啟 hermes-gateway："
echo "   cd ~/Documents/AI/hermes-webui && docker compose restart hermes-gateway"
echo ""
echo "=== 完成 ==="
