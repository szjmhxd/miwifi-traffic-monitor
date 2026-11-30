"""Background sampler: poll the router and persist traffic snapshots."""

import logging
import threading
import time

from config import ROUTER_ADMIN_PASSWORD, ROUTER_HOST, SAMPLE_INTERVAL
from db import init_db, save_status
from miwifi_client import MiWiFiClient

log = logging.getLogger("collector")


def run_once(client):
    status = client.get_status()
    count = save_status(status)
    log.info("saved %s devices", count)
    return status


def collector_loop(stop_event=None):
    init_db()
    client = MiWiFiClient(ROUTER_HOST, ROUTER_ADMIN_PASSWORD)
    try:
        while True:
            if stop_event is not None and stop_event.is_set():
                break
            try:
                run_once(client)
            except Exception as exc:
                log.warning("sample failed: %s", exc)
                client.stok = None
            if stop_event is not None:
                if stop_event.wait(SAMPLE_INTERVAL):
                    break
            else:
                time.sleep(SAMPLE_INTERVAL)
    finally:
        client.close()


def start_collector_thread():
    stop_event = threading.Event()
    thread = threading.Thread(target=collector_loop, args=(stop_event,), daemon=True)
    thread.start()
    return thread, stop_event


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collector_loop()
