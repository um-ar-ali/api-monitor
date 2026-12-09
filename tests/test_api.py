import os
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "api.db")

from app import monitor  # noqa: E402
from app.main import create_app  # noqa: E402


def client():
    return create_app().test_client()


def test_add_list_and_duplicate():
    c = client()
    r = c.post("/api/endpoints", json={"name": "Example", "url": "https://example.com"})
    assert r.status_code == 201
    assert c.post("/api/endpoints", json={"name": "Again", "url": "https://example.com"}).status_code == 409
    assert any(e["url"] == "https://example.com" for e in c.get("/api/endpoints").get_json())


def test_rejects_invalid_url():
    c = client()
    assert c.post("/api/endpoints", json={"name": "Bad", "url": "ftp://x"}).status_code == 400
    assert c.post("/api/endpoints", json={"name": "", "url": "https://a.com"}).status_code == 400
    assert c.post("/api/endpoints", json={"name": "Bad", "url": "not a url"}).status_code == 400


def test_check_now_and_stats(monkeypatch):
    c = client()
    c.post("/api/endpoints", json={"name": "Stats", "url": "https://stats.example.com"})
    monkeypatch.setattr(monitor, "check_url", lambda url, timeout=None:
                        {"status_code": 200, "response_ms": 123.4, "ok": True, "error": None})
    c.post("/api/check-now")
    c.post("/api/check-now")
    row = [s for s in c.get("/api/stats").get_json() if s["name"] == "Stats"][0]
    assert row["total"] == 2 and row["avg_ms"] == 123.4 and row["status"] == "healthy"
    checks = c.get(f"/api/endpoints/{row['id']}/checks").get_json()
    assert len(checks) == 2


def test_delete_endpoint():
    c = client()
    new_id = c.post("/api/endpoints", json={"name": "Temp", "url": "https://temp.example.com"}).get_json()["id"]
    assert c.delete(f"/api/endpoints/{new_id}").status_code == 204
    assert c.delete(f"/api/endpoints/{new_id}").status_code == 404


def test_homepage_served():
    r = client().get("/")
    assert r.status_code == 200 and b"API Performance Monitor" in r.data
