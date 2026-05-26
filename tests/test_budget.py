def test_budget_create_and_list(client):
    r = client.post("/budgets", json={"category": "餐飲", "period": "month", "amount": 10000})
    assert r.status_code == 201
    data = r.json()
    assert data["category"] == "餐飲"
    assert data["amount"] == 10000

    ls = client.get("/budgets").json()
    assert any(b["category"] == "餐飲" for b in ls)


def test_budget_usage_tracking(client):
    client.post("/budgets", json={"category": "餐飲", "period": "month", "amount": 1000})
    client.post("/transactions", json={"amount": 300, "kind": "expense", "account": "現金", "category": "餐飲/午餐"})
    client.post("/transactions", json={"amount": 200, "kind": "expense", "account": "現金", "category": "餐飲/早餐"})

    usage = client.get("/budgets/usage").json()
    dining = next((b for b in usage if b["category"] == "餐飲"), None)
    assert dining is not None
    assert dining["spent"] == 500
    assert dining["remaining"] == 500
    assert dining["percentage"] == 50.0
    assert not dining["over_budget"]


def test_budget_over_budget(client):
    client.post("/budgets", json={"category": "餐飲", "period": "month", "amount": 100})
    client.post("/transactions", json={"amount": 200, "kind": "expense", "account": "現金", "category": "餐飲"})

    usage = client.get("/budgets/usage").json()
    dining = next(b for b in usage if b["category"] == "餐飲")
    assert dining["over_budget"]
    assert dining["percentage"] == 200.0


def test_budget_upsert(client):
    client.post("/budgets", json={"category": "交通", "period": "month", "amount": 2000})
    # Same category+period should update, not duplicate
    client.post("/budgets", json={"category": "交通", "period": "month", "amount": 3000})
    ls = client.get("/budgets").json()
    交通_budgets = [b for b in ls if b["category"] == "交通"]
    assert len(交通_budgets) == 1
    assert 交通_budgets[0]["amount"] == 3000


def test_budget_update(client):
    r = client.post("/budgets", json={"category": "生活", "period": "month", "amount": 5000})
    bid = r.json()["id"]
    u = client.patch(f"/budgets/{bid}", json={"amount": 8000})
    assert u.status_code == 200
    assert u.json()["amount"] == 8000
