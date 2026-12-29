"""
Praktik 4 - APIClient: Auto-Pagination, Retry, Batch, Statistik
Modul Pemrograman Python: REST API & Integrasi Data (Pertemuan 13)

APIClient menyediakan:
  get_all_pages()      auto-pagination mengikuti meta.has_next
  _request_with_retry  exponential backoff untuk 429/5xx
  batch_create()       kirim banyak data secara batch
  statistik()          total request, success rate, avg latency
Mendukung Basic Auth dan Bearer Token.
"""

import logging
import threading

logging.getLogger("werkzeug").setLevel(logging.ERROR)
import time

import requests
from flask import jsonify, request
from werkzeug.serving import make_server

from praktik_1_api_inventori import app, seed_data

TOKEN = "demo-token-123"


@app.before_request
def cek_auth():
    """Operasi tulis: terima Bearer Token ATAU Basic Auth."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        bearer_ok = (request.headers.get("Authorization")
                     == f"Bearer {TOKEN}")
        basic = request.authorization
        basic_ok = (basic is not None and basic.username == "admin"
                    and basic.password == "rahasia")
        if not (bearer_ok or basic_ok):
            return jsonify({"status": "fail",
                            "data": {"auth": "tidak terautentikasi"}}), 401


class APIClient:
    def __init__(self, base_url, token=None, basic_auth=None,
                 maks_retry=4, backoff_awal=0.1):
        self.base_url = base_url.rstrip("/")
        self.maks_retry = maks_retry
        self.backoff_awal = backoff_awal
        self.session = requests.Session()
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"
        if basic_auth:
            self.session.auth = basic_auth
        self._total = 0
        self._sukses = 0
        self._latency = []

    def _request_with_retry(self, method, path, **kwargs):
        """Request dengan exponential backoff untuk 429/5xx."""
        url = f"{self.base_url}{path}"
        jeda = self.backoff_awal
        for percobaan in range(1, self.maks_retry + 1):
            mulai = time.perf_counter()
            resp = self.session.request(method, url, timeout=5, **kwargs)
            self._latency.append(time.perf_counter() - mulai)
            self._total += 1
            if resp.status_code in (429,) or resp.status_code >= 500:
                if percobaan == self.maks_retry:
                    break
                retry_after = float(resp.headers.get("Retry-After", jeda))
                time.sleep(max(retry_after, jeda))
                jeda *= 2
                continue
            if resp.status_code < 400:
                self._sukses += 1
            return resp
        return resp

    def get(self, path, **kwargs):
        return self._request_with_retry("GET", path, **kwargs)

    def get_all_pages(self, path, per_page=5, params=None):
        """Mengambil seluruh data dari endpoint ber-pagination."""
        semua, page = [], 1
        while True:
            p = {"page": page, "per_page": per_page, **(params or {})}
            resp = self.get(path, params=p)
            resp.raise_for_status()
            body = resp.json()
            semua.extend(body["data"])
            if not body.get("meta", {}).get("has_next"):
                return semua
            page += 1

    def batch_create(self, path, items):
        """Mengirim daftar item satu per satu; mengembalikan
        (jumlah_berhasil, jumlah_gagal)."""
        berhasil = gagal = 0
        for item in items:
            resp = self._request_with_retry("POST", path, json=item)
            if resp.status_code in (200, 201):
                berhasil += 1
            else:
                gagal += 1
        return berhasil, gagal

    def statistik(self):
        rata = (sum(self._latency) / len(self._latency)
                if self._latency else 0)
        return {
            "total_request": self._total,
            "success_rate": (self._sukses / self._total * 100
                             if self._total else 0),
            "avg_latency_ms": rata * 1000,
        }


def main():
    print("=== Praktik 4: APIClient (Retry, Batch, Statistik) ===")
    print()
    seed_data()
    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    print(f"Server API inventori di {base}")
    print()

    try:
        client = APIClient(base, token=TOKEN)
        produk = client.get_all_pages("/api/v1/produk", per_page=4)
        print(f"get_all_pages(per_page=4): {len(produk)} produk "
              f"dari semua halaman")

        batch = [
            {"nama": "Monitor 24 inch", "kategori": "Elektronik",
             "harga": 2_100_000, "stok": 15},
            {"nama": "SSD 512GB", "kategori": "Elektronik",
             "harga": 850_000, "stok": 30},
            {"nama": "Produk Invalid", "kategori": "ATK",
             "harga": -1, "stok": 1},
        ]
        berhasil, gagal = client.batch_create("/api/v1/produk", batch)
        print(f"batch_create 3 item: {berhasil} berhasil, {gagal} gagal "
              "(harga negatif ditolak 422)")

        # Client Basic Auth juga diterima server
        client_basic = APIClient(base, basic_auth=("admin", "rahasia"))
        berhasil, gagal = client_basic.batch_create("/api/v1/produk", [
            {"nama": "Webcam HD", "kategori": "Elektronik",
             "harga": 450_000, "stok": 20}])
        print(f"batch_create via Basic Auth: {berhasil} berhasil")

        # Client tanpa auth: ditolak, tercatat di statistik
        client_anon = APIClient(base)
        resp = client_anon._request_with_retry(
            "POST", "/api/v1/produk",
            json={"nama": "Ilegal", "kategori": "ATK",
                  "harga": 1, "stok": 1})
        print(f"POST tanpa auth: status {resp.status_code}")

        semua = client.get_all_pages("/api/v1/produk", per_page=50)
        print(f"Total produk sekarang: {len(semua)}")
        print()
        stat = client.statistik()
        print("--- Statistik APIClient (Bearer) ---")
        print(f"Total request : {stat['total_request']}")
        print(f"Success rate  : {stat['success_rate']:.1f}%")
        print(f"Avg latency   : {stat['avg_latency_ms']:.1f} ms")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
