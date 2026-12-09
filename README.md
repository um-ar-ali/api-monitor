# API Performance Monitor

A small tool that checks your APIs on a schedule, stores every response time in SQLite and shows a
live dashboard with response times, error rates, uptime and simple performance insights.

## Features
- Add any http(s) URL to monitor from the dashboard
- Automatic checks every 30 seconds (and a "Check now" button)
- Stats per API: average, p95, min and max response time, error rate, uptime
- Status badge: healthy, degraded or down, with plain-language insights
  (high error rate, slow responses, inconsistent response times)
- Response time chart for each API (Chart.js)
- Three built-in demo APIs (fast, slow, flaky) so it works without any setup
- JSON API and tests (pytest)

## Tech stack
Python, Flask, Requests, SQLite, Chart.js

## Setup
```bash
python -m venv .venv
.venv\Scripts\activate        # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```
Open http://127.0.0.1:5000. The three demo APIs are added automatically, and results appear after a few seconds.

## Settings (optional environment variables)
| Variable | Default | Meaning |
|---|---|---|
| `CHECK_INTERVAL` | 30 | seconds between checks |
| `REQUEST_TIMEOUT` | 5 | seconds before a request counts as a timeout |
| `SLOW_THRESHOLD_MS` | 1000 | average above this is marked slow |
| `ERROR_RATE_LIMIT` | 5 | error rate (%) above this is marked unreliable |
| `PORT` | 5000 | server port |

## API
- `GET /api/stats` stats for every monitored API
- `GET/POST /api/endpoints`, `DELETE /api/endpoints/<id>` manage monitored URLs
- `GET /api/endpoints/<id>/checks` recent checks
- `POST /api/check-now` run all checks immediately

## Tests
```bash
python -m pytest -v
```

## Notes
- Run it on your own machine: it makes requests to whatever URL you add.
- The built-in dashboard is used instead of Grafana, so no extra installation is needed.

## Project structure
```
app/        Flask app, checking and stats logic, SQLite code, dashboard page
tests/      pytest tests
```
