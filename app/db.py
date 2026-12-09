import os
import sqlite3
from contextlib import contextmanager


def _path():
    return os.getenv("DB_PATH", "monitor.db")


@contextmanager
def conn():
    c = sqlite3.connect(_path())
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init_db():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS endpoints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            endpoint_id INTEGER NOT NULL REFERENCES endpoints(id) ON DELETE CASCADE,
            status_code INTEGER,
            response_ms REAL,
            ok INTEGER NOT NULL,
            error TEXT,
            checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")


def add_endpoint(name, url):
    try:
        with conn() as c:
            cur = c.execute("INSERT INTO endpoints (name, url) VALUES (?, ?)", (name, url))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("This URL is already being monitored")


def list_endpoints():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM endpoints ORDER BY id")]


def delete_endpoint(endpoint_id):
    with conn() as c:
        return c.execute("DELETE FROM endpoints WHERE id=?", (endpoint_id,)).rowcount > 0


def save_check(endpoint_id, result):
    with conn() as c:
        c.execute(
            "INSERT INTO checks (endpoint_id, status_code, response_ms, ok, error) VALUES (?,?,?,?,?)",
            (endpoint_id, result["status_code"], result["response_ms"], int(result["ok"]), result["error"]),
        )


def get_checks(endpoint_id, limit=200):
    """Newest first."""
    with conn() as c:
        rows = c.execute("SELECT * FROM checks WHERE endpoint_id=? ORDER BY id DESC LIMIT ?",
                         (endpoint_id, limit)).fetchall()
    return [dict(r) for r in rows]


def seed_demo(port):
    base = f"http://127.0.0.1:{port}/demo"
    for name, path in [("Demo: fast API", "ok"), ("Demo: slow API", "slow"), ("Demo: flaky API", "flaky")]:
        try:
            add_endpoint(name, f"{base}/{path}")
        except ValueError:
            pass
