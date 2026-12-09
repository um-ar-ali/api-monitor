import os
import random
import time
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, jsonify, request, send_from_directory

from . import db, monitor

STATIC = Path(__file__).parent / "static"
PORT = int(os.getenv("PORT", "5000"))


def valid_url(url):
    p = urlparse(url)
    return p.scheme in ("http", "https") and bool(p.netloc)


def create_app():
    app = Flask(__name__)
    db.init_db()

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    # ---- demo endpoints so the monitor has something to watch ----
    @app.get("/demo/ok")
    def demo_ok():
        return jsonify(status="ok")

    @app.get("/demo/slow")
    def demo_slow():
        time.sleep(random.uniform(0.3, 1.5))
        return jsonify(status="slow but ok")

    @app.get("/demo/flaky")
    def demo_flaky():
        if random.random() < 0.3:
            return jsonify(error="random failure"), 500
        return jsonify(status="ok")

    # ---- monitoring API ----
    @app.get("/api/endpoints")
    def list_endpoints():
        return jsonify(db.list_endpoints())

    @app.post("/api/endpoints")
    def add_endpoint():
        body = request.get_json(silent=True) or {}
        name = (body.get("name") or "").strip()[:80]
        url = (body.get("url") or "").strip()
        if not name or not valid_url(url):
            return jsonify(error="Enter a name and a valid http(s) URL"), 400
        try:
            new_id = db.add_endpoint(name, url)
        except ValueError as e:
            return jsonify(error=str(e)), 409
        return jsonify(id=new_id, name=name, url=url), 201

    @app.delete("/api/endpoints/<int:endpoint_id>")
    def delete_endpoint(endpoint_id):
        if not db.delete_endpoint(endpoint_id):
            return jsonify(error="Not found"), 404
        return "", 204

    @app.post("/api/check-now")
    def check_now():
        return jsonify(monitor.run_checks())

    @app.get("/api/stats")
    def stats():
        out = []
        for ep in db.list_endpoints():
            out.append({**ep, **monitor.summarize(db.get_checks(ep["id"]))})
        return jsonify(out)

    @app.get("/api/endpoints/<int:endpoint_id>/checks")
    def recent_checks(endpoint_id):
        limit = min(int(request.args.get("limit", 50)), 200)
        return jsonify(list(reversed(db.get_checks(endpoint_id, limit))))

    return app


app = create_app()


if __name__ == "__main__":
    db.seed_demo(PORT)
    monitor.start_scheduler()
    print(f"Dashboard: http://127.0.0.1:{PORT}")
    app.run(port=PORT, threaded=True)
