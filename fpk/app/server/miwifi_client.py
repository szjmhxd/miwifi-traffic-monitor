"""MiWiFi local API client with automatic stok login and 401 retry."""

import hashlib
import random
import time
import uuid

import requests

from config import PUBLIC_KEY


class MiWiFiClient:
    BASE_STATUS = "/api/misystem/status"
    PATH_LOGIN = "/cgi-bin/luci/api/xqsystem/login"

    def __init__(self, host, admin_password, timeout=8):
        self.host = host.rstrip("/")
        self.admin_password = admin_password
        self.timeout = timeout
        self.session = requests.Session()
        self.stok = None

    @staticmethod
    def _mac():
        node = uuid.getnode()
        hexmac = f"{node:012x}"
        return ":".join(hexmac[i:i + 2] for i in range(0, 12, 2))

    @staticmethod
    def _digest(value, algo):
        data = value.encode("utf-8")
        if algo == "sha256":
            return hashlib.sha256(data).hexdigest()
        return hashlib.sha1(data).hexdigest()

    def _login_payload(self, algo):
        nonce = f"0_{self._mac()}_{int(time.time())}_{random.randint(1000, 9999)}"
        inner = self._digest(self.admin_password + PUBLIC_KEY, algo)
        outer = self._digest(nonce + inner, algo)
        return {
            "username": "admin",
            "password": outer,
            "logtype": "2",
            "nonce": nonce,
        }

    def login(self, algo="sha256"):
        resp = self.session.post(
            f"http://{self.host}{self.PATH_LOGIN}",
            data=self._login_payload(algo),
            timeout=self.timeout,
            allow_redirects=False,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            if algo == "sha256":
                return self.login("sha1")
            raise RuntimeError(f"MiWiFi login failed: code={data.get('code')} msg={data.get('msg')}")

        url = data.get("url", "")
        if ";stok=" not in url:
            raise RuntimeError("MiWiFi login response did not contain stok")

        self.stok = url.split(";stok=", 1)[1].split("/", 1)[0]
        return self.stok

    def _status_url(self):
        if not self.stok:
            self.login()
        return f"http://{self.host}/cgi-bin/luci/;stok={self.stok}{self.BASE_STATUS}"

    def get_status(self):
        url = self._status_url()
        try:
            resp = self.session.get(url, timeout=self.timeout)
        except requests.RequestException:
            self.stok = None
            url = self._status_url()
            resp = self.session.get(url, timeout=self.timeout)

        if resp.status_code in (401, 403):
            self.stok = None
            url = self._status_url()
            resp = self.session.get(url, timeout=self.timeout)

        data = resp.json()
        if data.get("code") == 401:
            self.stok = None
            url = self._status_url()
            resp = self.session.get(url, timeout=self.timeout)
            data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"MiWiFi status failed: code={data.get('code')} msg={data.get('msg')}")
        return data

    def close(self):
        self.session.close()
