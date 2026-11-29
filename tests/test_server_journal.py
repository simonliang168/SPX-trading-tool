from iching_risk.server import create_app


def test_journal_put_requires_identity(monkeypatch):
    monkeypatch.setattr(
        "iching_risk.server.viewer_from_headers",
        lambda headers: {"verified": False, "reason": "missing_header"},
    )
    client = create_app().test_client()
    response = client.put("/api/journal", json={"date": "2026-11-27", "action": "觀望"})
    assert response.status_code == 401
    assert response.headers.get("Cache-Control") == "private, no-store"


def test_journal_get_requires_identity(monkeypatch):
    monkeypatch.setattr(
        "iching_risk.server.viewer_from_headers",
        lambda headers: {"verified": False, "reason": "missing_header"},
    )
    client = create_app().test_client()
    response = client.get("/api/journal")
    assert response.status_code == 401


def test_journal_put_is_per_viewer(tmp_path, monkeypatch):
    monkeypatch.setattr("iching_risk.journal.JOURNALS_DIR", tmp_path)

    def viewer(headers):
        return {"verified": True, "sub": headers.get("X-Test-User"), "stage": "test"}

    monkeypatch.setattr("iching_risk.server.viewer_from_headers", viewer)
    client = create_app().test_client()
    first = client.put(
        "/api/journal",
        json={"date": "2026-11-27", "action": "加倉"},
        headers={"X-Test-User": "user-a"},
    )
    second = client.put(
        "/api/journal",
        json={"date": "2026-11-27", "action": "觀望"},
        headers={"X-Test-User": "user-b"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    a = client.get("/api/journal", headers={"X-Test-User": "user-a"})
    b = client.get("/api/journal", headers={"X-Test-User": "user-b"})
    assert a.get_json()["2026-11-27"]["action"] == "加倉"
    assert b.get_json()["2026-11-27"]["action"] == "觀望"


def test_daily_serves_static_payload_if_market_fails(monkeypatch):
    import iching_risk.server as server

    server._DAILY_CACHE = None
    monkeypatch.setattr(
        server,
        "fetch_market",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("blocked")),
    )
    response = server.create_app().test_client().get("/api/daily")
    assert response.status_code == 200
    body = response.get_json()
    assert body["name"]
    assert body["date"]


def test_daily_stays_public(monkeypatch):
    monkeypatch.setattr(
        "iching_risk.server.market_payload",
        lambda: {"date": "2026-11-27", "name": "遯", "history": []},
    )
    client = create_app().test_client()
    response = client.get("/api/daily")
    assert response.status_code == 200
    assert response.get_json()["name"] == "遯"


def test_daily_unexpected_error_is_json(monkeypatch):
    monkeypatch.setattr(
        "iching_risk.server.market_payload",
        lambda: (_ for _ in ()).throw(ValueError("boom")),
    )
    response = create_app().test_client().get("/api/daily")
    assert response.status_code == 503
    assert response.get_json()["error"] == "市場數據暫時無法取得"


def test_data_journals_are_not_http(tmp_path, monkeypatch):
    monkeypatch.setattr("iching_risk.journal.JOURNALS_DIR", tmp_path)
    client = create_app().test_client()
    assert client.get("/data/journals/dev/deadbeef.json").status_code == 404
    assert client.get("/data").status_code == 404


def test_journal_get_is_rate_limited(monkeypatch):
    monkeypatch.setattr(
        "iching_risk.server.viewer_from_headers",
        lambda headers: {"verified": True, "sub": "user-a", "stage": "test"},
    )
    monkeypatch.setattr("iching_risk.server.rate_allow", lambda *args, **kwargs: False)
    called = {"n": 0}

    def load(*args, **kwargs):
        called["n"] += 1
        return {}

    monkeypatch.setattr("iching_risk.server.load_journal", load)
    response = create_app().test_client().get("/api/journal")
    assert response.status_code == 429
    assert response.get_json()["error"] == "請求過於頻繁"
    assert called["n"] == 0


def test_daily_rate_limit_skips_market(monkeypatch):
    monkeypatch.setattr("iching_risk.server.rate_allow", lambda *args, **kwargs: False)
    called = {"n": 0}

    def payload():
        called["n"] += 1
        return {"date": "2026-11-27", "name": "遯", "history": []}

    monkeypatch.setattr("iching_risk.server.market_payload", payload)
    response = create_app().test_client().get("/api/daily")
    assert response.status_code == 429
    assert response.get_json()["error"] == "請求過於頻繁"
    assert response.headers.get("Retry-After") == "60"
    assert called["n"] == 0
