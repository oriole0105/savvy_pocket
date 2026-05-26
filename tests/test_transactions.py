import pytest
from fastapi.testclient import TestClient


def add_tx(client: TestClient, **kwargs):
    defaults = {
        "amount": 100, "kind": "expense",
        "account": "現金", "category": "餐飲/午餐",
    }
    defaults.update(kwargs)
    return client.post("/transactions", json=defaults)


def test_add_basic(client):
    r = add_tx(client, amount=180, payee="牛肉麵", note="出差")
    assert r.status_code == 201
    data = r.json()
    assert data["amount"] == 180
    assert data["kind"] == "expense"
    assert data["account"]["name"] == "現金"
    assert data["category"]["full_path"] == "餐飲/午餐"
    assert data["account"]["balance_after"] == -180  # opened at 0


def test_add_income(client):
    r = add_tx(client, amount=60000, kind="income", account="活存", category="薪資")
    assert r.status_code == 201
    assert r.json()["account"]["balance_after"] == 60000


def test_add_auto_create_category(client):
    r = add_tx(client, category="測試/新分類")
    assert r.status_code == 201
    assert r.json()["category"]["full_path"] == "測試/新分類"


def test_add_unknown_account(client):
    r = add_tx(client, account="不存在帳戶XYZ")
    assert r.status_code == 404
    data = r.json()
    assert data["error"] == "unknown_account"
    assert "available" in data


def test_add_with_tags(client):
    r = add_tx(client, tags=["出差", "報帳"])
    assert r.status_code == 201
    assert set(r.json()["tags"]) == {"出差", "報帳"}


def test_query_basic(client):
    add_tx(client, amount=200)
    add_tx(client, amount=300)
    r = client.get("/transactions", params={"limit": 10})
    assert r.status_code == 200
    assert len(r.json()) >= 2


def test_query_by_account(client):
    add_tx(client, amount=500, account="玉山卡", category="交通/計程車")
    add_tx(client, amount=100, account="現金", category="餐飲")
    r = client.get("/transactions", params={"account": "玉山卡"})
    assert r.status_code == 200
    rows = r.json()
    assert all(tx["account"]["name"] == "玉山卡" for tx in rows)


def test_query_by_category_prefix(client):
    add_tx(client, category="餐飲/早餐")
    add_tx(client, category="交通/計程車")
    r = client.get("/transactions", params={"category_prefix": "餐飲"})
    rows = r.json()
    assert all("餐飲" in tx["category"]["full_path"] for tx in rows)


def test_delete(client):
    r = add_tx(client)
    tx_id = r.json()["id"]
    d = client.delete(f"/transactions/{tx_id}")
    assert d.status_code == 204
    # verify gone
    ls = client.get("/transactions", params={"limit": 100}).json()
    assert all(tx["id"] != tx_id for tx in ls)


def test_update(client):
    r = add_tx(client, amount=100)
    tx_id = r.json()["id"]
    u = client.patch(f"/transactions/{tx_id}", json={"amount": 999, "note": "已修改"})
    assert u.status_code == 200
    assert u.json()["amount"] == 999
    assert u.json()["note"] == "已修改"


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
