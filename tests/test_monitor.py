import threading

import requests
from werkzeug.serving import make_server

from app import monitor
from app.main import create_app
import os
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")


def make_checks(times, fail_every=None):
    checks = []
    for i, t in enumerate(times):
        ok = not (fail_every and (i + 1) % fail_every == 0)
        checks.append({"ok": ok, "response_ms": t, "status_code": 200 if ok else 500,
                       "error": None if ok else "HTTP 500", "checked_at": "2026-01-01 10:00:00"})
    return checks[::-1]  # newest first


def test_percentile():
    assert monitor.percentile([10, 20, 30, 40, 50], 95) == 50
    assert monitor.percentile([], 95) is None
    assert monitor.percentile([5], 50) == 5


def test_summary_healthy():
    s = monitor.summarize(make_checks([100, 120, 110, 90]))
    assert s["status"] == "healthy" and s["avg_ms"] == 105.0 and s["uptime"] == 100.0


def test_summary_slow_is_degraded():
    s = monitor.summarize(make_checks([1500, 1600, 1700]))
    assert s["status"] == "degraded" and any("Slow" in i for i in s["insights"])


def test_summary_high_error_rate():
    s = monitor.summarize(make_checks([100] * 10, fail_every=2))
    assert s["error_rate"] == 50.0 and any("error rate" in i for i in s["insights"])


def test_summary_down_when_last_check_failed():
    checks = make_checks([100, 100, 100])
    checks[0]["ok"] = False
    assert monitor.summarize(checks)["status"] == "down"


def test_summary_no_data():
    assert monitor.summarize([])["status"] == "no data"


def test_check_url_against_local_server():
    server = make_server("127.0.0.1", 0, create_app(), threaded=True)
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        ok = monitor.check_url(f"http://127.0.0.1:{port}/demo/ok")
        assert ok["ok"] and ok["status_code"] == 200 and ok["response_ms"] >= 0
        bad = monitor.check_url(f"http://127.0.0.1:{port}/does-not-exist")
        assert not bad["ok"] and bad["status_code"] == 404
    finally:
        server.shutdown()


def test_check_url_timeout_and_connection_error(monkeypatch):
    def timeout(*a, **k): raise requests.exceptions.Timeout()
    def refused(*a, **k): raise requests.exceptions.ConnectionError()
    monkeypatch.setattr(requests, "get", timeout)
    assert monitor.check_url("http://x.test", timeout=1)["error"] == "Timeout"
    monkeypatch.setattr(requests, "get", refused)
    r = monitor.check_url("http://x.test")
    assert not r["ok"] and r["error"] == "ConnectionError"
