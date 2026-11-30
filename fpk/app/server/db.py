"""MySQL persistence for MiWiFi traffic samples and deltas."""

from datetime import datetime, timedelta

import pymysql

from config import MYSQL_DATABASE, MYSQL_HOST, MYSQL_PASSWORD, MYSQL_PORT, MYSQL_USER


def connect(with_database=True):
    kwargs = dict(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        charset="utf8mb4",
        autocommit=True,
        connect_timeout=5,
    )
    if with_database:
        kwargs["database"] = MYSQL_DATABASE
    return pymysql.connect(**kwargs)


def init_db():
    conn = connect(with_database=False)
    with conn.cursor() as cur:
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DATABASE}` "
            "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
    conn.close()

    conn = connect()
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS device_samples (
                id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                mac VARCHAR(32) NOT NULL,
                devname VARCHAR(128) NOT NULL DEFAULT '',
                isap INT NOT NULL DEFAULT 0,
                device_type VARCHAR(16) NOT NULL,
                upload BIGINT UNSIGNED NOT NULL,
                download BIGINT UNSIGNED NOT NULL,
                upspeed BIGINT UNSIGNED NOT NULL,
                downspeed BIGINT UNSIGNED NOT NULL,
                online_seconds BIGINT UNSIGNED NOT NULL DEFAULT 0,
                sampled_at DATETIME NOT NULL,
                INDEX idx_mac_time (mac, sampled_at),
                INDEX idx_sampled_at (sampled_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS device_traffic (
                id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                mac VARCHAR(32) NOT NULL,
                devname VARCHAR(128) NOT NULL DEFAULT '',
                device_type VARCHAR(16) NOT NULL,
                upload_bytes BIGINT UNSIGNED NOT NULL,
                download_bytes BIGINT UNSIGNED NOT NULL,
                upspeed BIGINT UNSIGNED NOT NULL,
                downspeed BIGINT UNSIGNED NOT NULL,
                interval_seconds INT NOT NULL DEFAULT 0,
                reset_flag TINYINT NOT NULL DEFAULT 0,
                sampled_at DATETIME NOT NULL,
                INDEX idx_mac_time (mac, sampled_at),
                INDEX idx_type_time (device_type, sampled_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS wan_samples (
                id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                upload BIGINT UNSIGNED NOT NULL,
                download BIGINT UNSIGNED NOT NULL,
                upspeed BIGINT UNSIGNED NOT NULL,
                downspeed BIGINT UNSIGNED NOT NULL,
                sampled_at DATETIME NOT NULL,
                INDEX idx_sampled_at (sampled_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
    conn.close()


def classify_device(mac, isap):
    if not mac:
        return "others"
    if int(isap or 0) != 0:
        return "mesh"
    return "client"


def _to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def save_status(status):
    """Persist one status payload and return the number of devices saved."""
    conn = connect()
    now = datetime.now().replace(microsecond=0)
    saved = 0
    try:
        with conn.cursor() as cur:
            for dev in status.get("dev", []):
                mac = (dev.get("mac") or "").upper()
                devname = dev.get("devname") or ""
                isap = _to_int(dev.get("isap"))
                dtype = classify_device(mac, isap)
                up = _to_int(dev.get("upload"))
                down = _to_int(dev.get("download"))

                cur.execute(
                    "SELECT upload, download, sampled_at FROM device_samples "
                    "WHERE mac=%s ORDER BY sampled_at DESC, id DESC LIMIT 1",
                    (mac,),
                )
                prev = cur.fetchone()
                if prev is None:
                    delta_up = delta_down = 0
                    interval = 0
                    reset_flag = 1
                else:
                    interval = max(0, int((now - prev[2]).total_seconds()))
                    if up < prev[0] or down < prev[1]:
                        delta_up = delta_down = 0
                        reset_flag = 1
                    else:
                        delta_up = up - prev[0]
                        delta_down = down - prev[1]
                        reset_flag = 0

                cur.execute(
                    "INSERT INTO device_samples "
                    "(mac, devname, isap, device_type, upload, download, upspeed, downspeed, "
                    "online_seconds, sampled_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        mac,
                        devname,
                        isap,
                        dtype,
                        up,
                        down,
                        _to_int(dev.get("upspeed")),
                        _to_int(dev.get("downspeed")),
                        _to_int(dev.get("online")),
                        now,
                    ),
                )
                cur.execute(
                    "INSERT INTO device_traffic "
                    "(mac, devname, device_type, upload_bytes, download_bytes, upspeed, "
                    "downspeed, interval_seconds, reset_flag, sampled_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        mac,
                        devname,
                        dtype,
                        delta_up,
                        delta_down,
                        _to_int(dev.get("upspeed")),
                        _to_int(dev.get("downspeed")),
                        interval,
                        reset_flag,
                        now,
                    ),
                )
                saved += 1

            wan = status.get("wan", {})
            cur.execute(
                "INSERT INTO wan_samples (upload, download, upspeed, downspeed, sampled_at) "
                "VALUES (%s,%s,%s,%s,%s)",
                (
                    _to_int(wan.get("upload")),
                    _to_int(wan.get("download")),
                    _to_int(wan.get("upspeed")),
                    _to_int(wan.get("downspeed")),
                    now,
                ),
            )
    finally:
        conn.close()
    return saved


def latest_devices():
    conn = connect()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                """
                SELECT s.mac, s.devname, s.isap, s.device_type, s.upload, s.download,
                       s.upspeed, s.downspeed, s.online_seconds, s.sampled_at
                FROM device_samples s
                JOIN (
                    SELECT mac, MAX(id) AS max_id FROM device_samples GROUP BY mac
                ) t ON s.id = t.max_id
                ORDER BY FIELD(s.device_type, 'client', 'mesh', 'others'), s.download DESC
                """
            )
            return cur.fetchall()
    finally:
        conn.close()


def totals_since(since):
    conn = connect()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                """
                SELECT mac, devname, device_type,
                       SUM(upload_bytes) AS upload_bytes,
                       SUM(download_bytes) AS download_bytes
                FROM device_traffic
                WHERE sampled_at >= %s
                GROUP BY mac, devname, device_type
                ORDER BY download_bytes DESC
                """,
                (since,),
            )
            return cur.fetchall()
    finally:
        conn.close()


def type_totals_since(since):
    conn = connect()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                """
                SELECT device_type,
                       SUM(upload_bytes) AS upload_bytes,
                       SUM(download_bytes) AS download_bytes
                FROM device_traffic
                WHERE sampled_at >= %s
                GROUP BY device_type
                """,
                (since,),
            )
            return {row["device_type"]: row for row in cur.fetchall()}
    finally:
        conn.close()


def device_series(mac, since):
    conn = connect()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                """
                SELECT sampled_at, upload_bytes, download_bytes, upspeed, downspeed
                FROM device_traffic
                WHERE mac=%s AND sampled_at >= %s
                ORDER BY sampled_at
                """,
                (mac, since),
            )
            return cur.fetchall()
    finally:
        conn.close()


def wan_series(since):
    """Return per-interval WAN deltas instead of cumulative counters."""
    conn = connect()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                """
                SELECT sampled_at, upload, download, upspeed, downspeed
                FROM wan_samples WHERE sampled_at >= %s ORDER BY sampled_at
                """,
                (since,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    result = []
    prev = None
    for row in rows:
        item = dict(row)
        if prev is None or row["upload"] < prev["upload"] or row["download"] < prev["download"]:
            item["upload_bytes"] = 0
            item["download_bytes"] = 0
        else:
            item["upload_bytes"] = row["upload"] - prev["upload"]
            item["download_bytes"] = row["download"] - prev["download"]
        result.append(item)
        prev = row
    return result


def first_sample_time():
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT MIN(sampled_at) FROM device_traffic")
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def latest_wan():
    conn = connect()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                "SELECT upload, download, upspeed, downspeed, sampled_at "
                "FROM wan_samples ORDER BY sampled_at DESC, id DESC LIMIT 1"
            )
            return cur.fetchone()
    finally:
        conn.close()


def latest_device_cumulative_by_type():
    conn = connect()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                """
                SELECT device_type, SUM(upload) AS upload, SUM(download) AS download
                FROM device_samples
                WHERE id IN (SELECT MAX(id) FROM device_samples GROUP BY mac)
                GROUP BY device_type
                """
            )
            return {row["device_type"]: row for row in cur.fetchall()}
    finally:
        conn.close()


def day_range(days=7):
    return datetime.now().replace(microsecond=0) - timedelta(days=days)
