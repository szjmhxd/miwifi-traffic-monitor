"""Configuration loaded from environment variables and optional .env file."""

import os


def _load_dotenv(path=".env"):
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, value)


_load_dotenv()

ROUTER_HOST = os.environ.get("ROUTER_HOST", "192.168.10.1")
ROUTER_ADMIN_PASSWORD = os.environ.get("ROUTER_ADMIN_PASSWORD", "")
MYSQL_HOST = os.environ.get("MYSQL_HOST", "192.168.10.77")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("MYSQL_USER", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "miwifi_traffic")
SAMPLE_INTERVAL = int(os.environ.get("SAMPLE_INTERVAL", "30"))
WEB_HOST = os.environ.get("WEB_HOST", "127.0.0.1")
WEB_PORT = int(os.environ.get("WEB_PORT", "5000"))

PUBLIC_KEY = "a2ffa5c9be07488bbb04a3a47d3c5f6a"

if not ROUTER_ADMIN_PASSWORD:
    raise RuntimeError("ROUTER_ADMIN_PASSWORD is not set. Copy .env.example to .env and fill it in.")
if not MYSQL_PASSWORD:
    raise RuntimeError("MYSQL_PASSWORD is not set. Copy .env.example to .env and fill it in.")
