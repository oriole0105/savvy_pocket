def test_import_csv_dry_run(client):
    csv_body = "\n".join([
        "date,amount,kind,account,category,payee,note,tags",
        "2026-05-10,180,expense,現金,餐飲/午餐,麵店,牛肉麵,外食|午餐",
    ])

    r = client.post("/import", params={"format": "csv", "dry_run": "true"}, content=csv_body)
    assert r.status_code == 200
    data = r.json()
    assert data["dry_run"] is True
    assert data["imported"] == 0
    assert data["transactions"][0]["amount"] == 180
    assert data["transactions"][0]["tags"] == ["外食", "午餐"]

    balance = client.get("/reports/balance").json()
    accounts = {a["name"]: a for a in balance["accounts"]}
    assert accounts["現金"]["balance"] == 0


def test_import_csv_writes_transactions(client):
    csv_body = "\n".join([
        "date,amount,kind,account,category,payee,note",
        "2026-05-10,180,expense,現金,餐飲/午餐,麵店,牛肉麵",
        "2026-05-11,60000,income,活存,薪資,公司,五月薪水",
    ])

    r = client.post("/import", params={"format": "csv"}, content=csv_body)
    assert r.status_code == 200
    data = r.json()
    assert data["imported"] == 2
    assert data["skipped"] == 0

    txs = client.get("/transactions", params={"from": "2026-05-01", "to": "2026-05-31"}).json()
    assert len(txs) == 2


def test_import_ofx_uses_default_account_and_categories(client):
    ofx = """
<OFX>
<BANKTRANLIST>
<STMTTRN>
<TRNTYPE>DEBIT
<DTPOSTED>20260510
<TRNAMT>-250.00
<FITID>abc123
<NAME>CAFE
<MEMO>coffee
</STMTTRN>
</BANKTRANLIST>
</OFX>
"""
    r = client.post("/import", params={"format": "ofx", "account": "現金"}, content=ofx)
    assert r.status_code == 200
    data = r.json()
    assert data["imported"] == 1
    assert data["transactions"][0]["kind"] == "expense"
    assert data["transactions"][0]["category"] == "未分類"
