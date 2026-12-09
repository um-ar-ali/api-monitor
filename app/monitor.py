"""Checking endpoints and turning raw checks into performance stats and insights."""
import math
import os
import threading
import time

import requests

from . import db

TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "5"))
SLOW_MS = float(os.getenv("SLOW_THRESHOLD_MS", "1000"))
ERROR_RATE_LIMIT = float(os.getenv("ERROR_RATE_LIMIT", "5"))
INTERVAL = int(os.getenv("CHECK_INTERVAL", "30"))


def check_url(url, timeout=None):
    """Call a URL once and measure the response time."""
    timeout = timeout or TIMEOUT
    start = time.perf_counter()
    try:
        r = requests.get(url, timeout=timeout, headers={"User-Agent": "api-monitor/1.0"})
        ms = (time.perf_counter() - start) * 1000
        return {"status_code": r.status_code, "response_ms": round(ms, 1),
                "ok": 200 <= r.status_code < 400, "error": None if r.status_code < 400 else f"HTTP {r.status_code}"}
    except requests.exceptions.Timeout:
        return {"status_code": None, "response_ms": round(timeout * 1000, 1), "ok": False, "error": "Timeout"}
    except requests.exceptions.RequestException as e:
        return {"status_code": None, "response_ms": None, "ok": False, "error": type(e).__name__}


def percentile(values, p):
    if not values:
        return None
    s = sorted(values)
    k = max(0, math.ceil(p / 100 * len(s)) - 1)
    return s[k]


def summarize(checks):
    """checks: list of dicts, newest first (as returned by db.get_checks)."""
    total = len(checks)
    if total == 0:
        return {"total": 0, "status": "no data", "insights": ["No checks yet. Click 'Check now'."]}
    errors = [c for c in checks if not c["ok"]]
    times = [c["response_ms"] for c in checks if c["ok"] and c["response_ms"] is not None]
    avg = round(sum(times) / len(times), 1) if times else None
    p95 = round(percentile(times, 95), 1) if times else None
    error_rate = round(len(errors) / total * 100, 1)

    if not checks[0]["ok"]:
        status = "down"
    elif error_rate > ERROR_RATE_LIMIT or (avg is not None and avg > SLOW_MS):
        status = "degraded"
    else:
        status = "healthy"

    insights = []
    if error_rate > ERROR_RATE_LIMIT:
        causes = {}
        for c in errors:
            causes[c["error"]] = causes.get(c["error"], 0) + 1
        top = max(causes, key=causes.get)
        insights.append(f"High error rate ({error_rate}%). Most common error: {top}.")
    if avg is not None and avg > SLOW_MS:
        insights.append(f"Slow: average response {avg} ms is above {int(SLOW_MS)} ms.")
    if avg is not None and p95 is not None and total >= 10 and p95 > 2 * avg:
        insights.append("Inconsistent: the slowest 5% of requests are more than 2x the average.")
    if not insights:
        insights.append("No problems detected.")

    return {
        "total": total, "errors": len(errors), "error_rate": error_rate,
        "uptime": round(100 - error_rate, 1), "avg_ms": avg,
        "min_ms": min(times) if times else None, "max_ms": max(times) if times else None,
        "p95_ms": p95, "last_status_code": checks[0]["status_code"],
        "last_checked": checks[0]["checked_at"], "status": status, "insights": insights,
    }


def run_checks():
    """Check every monitored endpoint once and save the results."""
    results = []
    for ep in db.list_endpoints():
        res = check_url(ep["url"])
        db.save_check(ep["id"], res)
        results.append({"endpoint_id": ep["id"], **res})
    return results


def start_scheduler(interval=None, initial_delay=3):
    interval = interval or INTERVAL

    def loop():
        time.sleep(initial_delay)  # let the web server start before the first check
        while True:
            try:
                run_checks()
            except Exception as e:  # keep the scheduler alive whatever happens
                print("check failed:", e)
            time.sleep(interval)

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t
