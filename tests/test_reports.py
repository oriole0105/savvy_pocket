from datetime import datetime


def _add(client, **kw):
    defaults = {"amount": 100, "kind": "expense", "account": "現金", "category": "餐飲/午餐"}
    defaults.update(kw)
    r = client.post("/transactions", json=defaults)
    assert r.status_code == 201
    return r.json()


def test_monthly_report_basic(client):
    month = datetime.now().strftime("%Y-%m")
    _add(client, amount=500, category="餐飲/午餐")
    _add(client, amount=200, category="交通/計程車")
    _add(client, amount=60000, kind="income", account="活存", category="薪資")
    r = client.get("/reports/monthly", params={"month": month})
    assert r.status_code == 200
    data = r.json()
    assert data["month"] == month
    assert data["total_income"] >= 60000
    assert data["total_expense"] >= 700
    assert data["net"] == data["total_income"] - data["total_expense"]
    assert len(data["top_expense_categories"]) >= 1
    # percentages should sum to ~100
    total_pct = sum(c["percentage"] for c in data["top_expense_categories"])
    assert 99 <= total_pct <= 101


def test_monthly_report_empty(client):
    r = client.get("/reports/monthly", params={"month": "2000-01"})
    assert r.status_code == 200
    data = r.json()
    assert data["total_income"] == 0
    assert data["total_expense"] == 0


def test_balance_basic(client):
    _add(client, amount=1000, kind="income", account="活存", category="薪資")
    _add(client, amount=200, kind="expense", account="活存", category="生活/日用品")
    r = client.get("/reports/balance")
    assert r.status_code == 200
    data = r.json()
    accounts = {a["name"]: a for a in data["accounts"]}
    assert "活存" in accounts
    assert accounts["活存"]["balance"] == 800
    assert data["total_balance"] == sum(a["balance"] for a in data["accounts"])


def test_balance_multiple_accounts(client):
    _add(client, amount=500, kind="income", account="現金", category="副業")
    _add(client, amount=300, kind="expense", account="玉山卡", category="餐飲")
    r = client.get("/reports/balance")
    data = r.json()
    accounts = {a["name"]: a for a in data["accounts"]}
    assert accounts["現金"]["balance"] == 500
    assert accounts["玉山卡"]["balance"] == -300


def test_net_worth_asset_liability_accounts(client):
    r = client.post("/accounts", json={"name": "股票", "type": "asset", "opening_balance": 100000})
    assert r.status_code == 201
    r = client.post("/accounts", json={"name": "房貸", "type": "liability", "opening_balance": 25000})
    assert r.status_code == 201

    _add(client, amount=5000, kind="income", account="股票", category="投資")
    _add(client, amount=3000, kind="expense", account="房貸", category="居住/房租")

    r = client.get("/reports/net-worth", params={"month": "2026-05"})
    assert r.status_code == 200
    data = r.json()
    assert data["month"] == "2026-05"
    assert data["assets"] == 105000
    assert data["liabilities"] == 22000
    assert data["net_worth"] == 83000
