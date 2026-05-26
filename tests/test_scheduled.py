from datetime import date, timedelta


def _create_scheduled(client, **kwargs):
    defaults = {
        "name": "每月房租",
        "freq": "monthly",
        "interval": 1,
        "start_date": date.today().isoformat(),
        "mode": "auto",
        "template": {
            "amount": 12000,
            "kind": "expense",
            "account": "活存",
            "category": "居住/房租",
        },
    }
    defaults.update(kwargs)
    return client.post("/scheduled", json=defaults)


def test_scheduled_create(client):
    # Give 活存 some balance
    client.post("/transactions", json={"amount": 50000, "kind": "income", "account": "活存", "category": "薪資"})
    r = _create_scheduled(client)
    assert r.status_code == 201
    data = r.json()
    assert data["name"] == "每月房租"
    assert data["freq"] == "monthly"
    assert data["active"] is True
    assert data["next_due"][:10] == date.today().isoformat()


def test_scheduled_list(client):
    _create_scheduled(client)
    ls = client.get("/scheduled").json()
    assert len(ls) >= 1
    assert any(s["name"] == "每月房租" for s in ls)


def test_scheduled_run_due_auto(client):
    client.post("/transactions", json={"amount": 50000, "kind": "income", "account": "活存", "category": "薪資"})
    _create_scheduled(client)

    result = client.post("/scheduled/run-due").json()
    assert result["processed"] >= 1
    posted = [r for r in result["results"] if r["status"] == "posted"]
    assert len(posted) >= 1

    # Verify transaction was created (query by leaf category name)
    txs = client.get("/transactions", params={"category_prefix": "房租", "limit": 10}).json()
    assert any(tx["amount"] == 12000 for tx in txs)


def test_scheduled_run_due_next_due_advances(client):
    client.post("/transactions", json={"amount": 50000, "kind": "income", "account": "活存", "category": "薪資"})
    r = _create_scheduled(client, freq="monthly", interval=1)
    sched_id = r.json()["id"]
    orig_next = r.json()["next_due"][:10]

    client.post("/scheduled/run-due")

    updated = client.get("/scheduled").json()
    s = next(s for s in updated if s["id"] == sched_id)
    # next_due should advance by 1 month
    from dateutil.relativedelta import relativedelta
    expected = (date.fromisoformat(orig_next) + relativedelta(months=1)).isoformat()
    assert s["next_due"][:10] == expected


def test_scheduled_pause_resume(client):
    r = _create_scheduled(client)
    sid = r.json()["id"]

    pause = client.patch(f"/scheduled/{sid}", json={"active": False})
    assert pause.json()["active"] is False

    resume = client.patch(f"/scheduled/{sid}", json={"active": True})
    assert resume.json()["active"] is True


def test_scheduled_run_due_skips_inactive(client):
    client.post("/transactions", json={"amount": 50000, "kind": "income", "account": "活存", "category": "薪資"})
    r = _create_scheduled(client)
    sid = r.json()["id"]
    client.patch(f"/scheduled/{sid}", json={"active": False})

    result = client.post("/scheduled/run-due").json()
    # Should not process the paused scheduled item
    assert all(r["scheduled_id"] != sid for r in result.get("results", []))


def test_trend_report(client):
    from datetime import datetime
    month = datetime.now().strftime("%Y-%m")
    client.post("/transactions", json={"amount": 1000, "kind": "expense", "account": "現金", "category": "餐飲"})
    r = client.get("/reports/trend", params={"months": 3})
    assert r.status_code == 200
    data = r.json()
    assert len(data["months"]) == 3
    assert all("month" in m and "income" in m and "expense" in m for m in data["months"])
    current = next(m for m in data["months"] if m["month"] == month)
    assert current["expense"] >= 1000
