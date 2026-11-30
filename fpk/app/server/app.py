"""Flask web app: HTML dashboard and JSON API for MiWiFi traffic stats."""

from datetime import datetime, timedelta
from decimal import Decimal

from flask import Flask, jsonify, render_template, request

import db
from collector import start_collector_thread
from config import WEB_HOST, WEB_PORT

app = Flask(__name__)

_started = False


def ensure_collector():
    global _started
    if not _started:
        start_collector_thread()
        _started = True


def num(value):
    if isinstance(value, Decimal):
        return int(value)
    return value


def row_to_dict(row):
    return {k: num(v) for k, v in row.items()} if row else row


@app.before_request
def before_request():
    ensure_collector()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def health():
    return jsonify({"ok": True, "time": datetime.now().isoformat(timespec="seconds")})


@app.route("/api/devices")
def api_devices():
    rows = db.latest_devices()
    devices = []
    for row in rows:
        item = row_to_dict(row)
        if item.get("sampled_at"):
            item["sampled_at"] = item["sampled_at"].isoformat(timespec="seconds")
        devices.append(item)
    return jsonify(devices)


@app.route("/api/summary")
def api_summary():
    try:
        days = int(request.args.get("days", "7"))
    except ValueError:
        days = 7
    days = min(max(days, 1), 365)
    since = datetime.now().replace(microsecond=0) - timedelta(days=days)

    type_totals = db.type_totals_since(since)
    devices = [row_to_dict(r) for r in db.totals_since(since)]
    cumulative = db.latest_device_cumulative_by_type()
    wan_latest = row_to_dict(db.latest_wan())
    if wan_latest and wan_latest.get("sampled_at"):
        wan_latest["sampled_at"] = wan_latest["sampled_at"].isoformat(timespec="seconds")
    wan_points = db.wan_series(since)
    wan_delta = {
        "download_bytes": sum(p["download_bytes"] for p in wan_points),
        "upload_bytes": sum(p["upload_bytes"] for p in wan_points),
    }
    first = db.first_sample_time()
    coverage_seconds = int((datetime.now() - first).total_seconds()) if first else 0

    return jsonify(
        {
            "days": days,
            "since": since.isoformat(timespec="seconds"),
            "coverage_start": first.isoformat(timespec="seconds") if first else None,
            "coverage_seconds": max(0, coverage_seconds),
            "wan_latest": wan_latest,
            "wan_delta": wan_delta,
            "device_cumulative": {
                key: row_to_dict(value) for key, value in cumulative.items()
            },
            "type_totals": {
                key: row_to_dict(value) for key, value in type_totals.items()
            },
            "devices": devices,
        }
    )


@app.route("/api/series")
def api_series():
    mac = (request.args.get("mac") or "").upper()
    try:
        hours = int(request.args.get("hours", "24"))
    except ValueError:
        hours = 24
    hours = min(max(hours, 1), 24 * 30)
    since = datetime.now().replace(microsecond=0) - timedelta(hours=hours)

    rows = db.device_series(mac, since)
    result = []
    for row in rows:
        item = row_to_dict(row)
        item["sampled_at"] = item["sampled_at"].isoformat(timespec="seconds")
        result.append(item)
    return jsonify({"mac": mac, "hours": hours, "series": result})


@app.route("/api/wan")
def api_wan():
    try:
        hours = int(request.args.get("hours", "24"))
    except ValueError:
        hours = 24
    hours = min(max(hours, 1), 24 * 30)
    since = datetime.now().replace(microsecond=0) - timedelta(hours=hours)

    rows = db.wan_series(since)
    result = []
    for row in rows:
        item = row_to_dict(row)
        item["sampled_at"] = item["sampled_at"].isoformat(timespec="seconds")
        result.append(item)
    return jsonify({"hours": hours, "series": result})


if __name__ == "__main__":
    ensure_collector()
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False)
