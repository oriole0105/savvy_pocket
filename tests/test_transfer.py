def test_transfer_basic(client):
    # Setup: give 現金 some balance first
    client.post("/transactions", json={"amount": 10000, "kind": "income", "account": "現金", "category": "薪資"})
    r = client.post("/transfers", json={"from_account": "現金", "to_account": "活存", "amount": 3000, "note": "存錢"})
    assert r.status_code == 201
    data = r.json()
    assert data["from_account"] == "現金"
    assert data["to_account"] == "活存"
    assert data["amount"] == 3000
    assert data["from_balance_after"] == 7000
    assert data["to_balance_after"] == 3000


def test_transfer_balance_reflects(client):
    client.post("/transactions", json={"amount": 5000, "kind": "income", "account": "現金", "category": "薪資"})
    client.post("/transfers", json={"from_account": "現金", "to_account": "活存", "amount": 2000})

    bal = client.get("/reports/balance").json()
    by_name = {a["name"]: a for a in bal["accounts"]}
    assert by_name["現金"]["balance"] == 3000
    assert by_name["活存"]["balance"] == 2000


def test_transfer_not_in_monthly_report(client):
    from datetime import datetime
    month = datetime.now().strftime("%Y-%m")
    client.post("/transactions", json={"amount": 5000, "kind": "income", "account": "現金", "category": "薪資"})
    client.post("/transfers", json={"from_account": "現金", "to_account": "活存", "amount": 1000})
    report = client.get("/reports/monthly", params={"month": month}).json()
    # Transfer should NOT count as income or expense
    assert report["total_income"] == 5000
    assert report["total_expense"] == 0


def test_transfer_unknown_account(client):
    r = client.post("/transfers", json={"from_account": "不存在帳戶", "to_account": "活存", "amount": 100})
    assert r.status_code == 404
    assert r.json()["error"] == "unknown_account"


def test_transfer_delete(client):
    client.post("/transactions", json={"amount": 5000, "kind": "income", "account": "現金", "category": "薪資"})
    t = client.post("/transfers", json={"from_account": "現金", "to_account": "活存", "amount": 1000}).json()
    d = client.delete(f"/transfers/{t['debit_tx_id']}")
    assert d.status_code == 204
    # balance should be restored
    bal = client.get("/reports/balance").json()
    by_name = {a["name"]: a for a in bal["accounts"]}
    assert by_name["現金"]["balance"] == 5000
    assert by_name["活存"]["balance"] == 0
