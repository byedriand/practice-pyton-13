"""
Praktik 2 - Client requests untuk API Inventori (Soal 1)
Modul Pemrograman Python: REST API & Integrasi Data (Pertemuan 13)

Fungsi CRUD lengkap dengan error handling pola safe_api_call(),
autentikasi Bearer Token melalui requests.Session(), dan
logging setiap operasi. Server Flask soal 1 dijalankan lokal
di thread terpisah (dengan pemeriksaan token untuk operasi
tulis), lalu dikonsumsi lewat HTTP sungguhan.
"""

import logging

logging.getLogger("werkzeug").setLevel(logging.ERROR)
import threading

import requests
from flask import jsonify, request
from werkzeug.serving import make_server

from praktik_1_api_inventori import app, seed_data

logging.basicConfig(level=logging.INFO,
                    format="[%(levelname)s] %(message)s")
logger = logging.getLogger("client_inventori")

TOKEN = "demo-token-123"


@app.before_request
def cek_token():
    """Operasi tulis wajib Bearer Token yang benar."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        if request.headers.get("Authorization") != f"Bearer {TOKEN}":
            return jsonify({"status": "fail",
                            "data": {"auth": "token tidak valid"}}), 401


def safe_api_call(session, method, url, **kwargs):
    """Memanggil API dengan error handling terpusat.

    Mengembalikan (status_code, body_json) atau (None, pesan)
    jika terjadi error jaringan/timeout.
    """
    try:
        resp = session.request(method, url, timeout=5, **kwargs)
        body = resp.json() if resp.content else None
        logger.info("%s %s -> %s", method, url.split("/api")[-1],
                    resp.status_code)
        if resp.status_code >= 400:
            logger.warning("  response error: %s", body)
        return resp.status_code, body
    except requests.exceptions.Timeout:
        logger.error("%s %s -> timeout", method, url)
        return None, "timeout"
    except requests.exceptions.ConnectionError:
        logger.error("%s %s -> koneksi gagal", method, url)
        return None, "koneksi gagal"
    except requests.exceptions.RequestException as e:
        logger.error("%s %s -> %s", method, url, e)
        return None, str(e)


class InventoriClient:
    """Client CRUD API inventori dengan Session + Bearer Token."""

    def __init__(self, base_url, token):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        })

    def daftar(self, page=1, per_page=10, kategori=None):
        params = {"page": page, "per_page": per_page}
        if kategori:
            params["kategori"] = kategori
        return safe_api_call(self.session, "GET",
                             f"{self.base_url}/api/v1/produk",
                             params=params)

    def tambah(self, nama, kategori, harga, stok):
        return safe_api_call(self.session, "POST",
                             f"{self.base_url}/api/v1/produk",
                             json={"nama": nama, "kategori": kategori,
                                   "harga": harga, "stok": stok})

    def ganti(self, id_produk, nama, kategori, harga, stok):
        return safe_api_call(self.session, "PUT",
                             f"{self.base_url}/api/v1/produk/{id_produk}",
                             json={"nama": nama, "kategori": kategori,
                                   "harga": harga, "stok": stok})

    def ubah(self, id_produk, **field):
        return safe_api_call(self.session, "PATCH",
                             f"{self.base_url}/api/v1/produk/{id_produk}",
                             json=field)

    def hapus(self, id_produk):
        return safe_api_call(self.session, "DELETE",
                             f"{self.base_url}/api/v1/produk/{id_produk}")


def main():
    print("=== Praktik 2: Client requests + Autentikasi Bearer ===")
    print()
    seed_data()
    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    print(f"Server API inventori berjalan di {base_url}")
    print()

    try:
        # Tanpa token: operasi tulis ditolak 401
        status, _ = safe_api_call(
            requests.Session(), "POST", f"{base_url}/api/v1/produk",
            json={"nama": "Tanpa Token", "kategori": "ATK",
                  "harga": 1, "stok": 1})
        print(f"POST tanpa token ditolak: status {status}")
        print()

        client = InventoriClient(base_url, TOKEN)

        status, body = client.daftar(per_page=3)
        print(f"daftar(per_page=3): {status}, "
              f"{len(body['data'])} item, total {body['meta']['total']}")

        status, body = client.tambah("Monitor 24 inch", "Elektronik",
                                     2_100_000, 15)
        id_baru = body["data"]["id"]
        print(f"tambah Monitor: {status}, id baru {id_baru}")

        status, body = client.ubah(id_baru, stok=12)
        print(f"ubah stok Monitor -> 12: {status}, "
              f"stok sekarang {body['data']['stok']}")

        status, body = client.ganti(id_baru, "Monitor 27 inch",
                                    "Elektronik", 3_400_000, 9)
        print(f"ganti (PUT) Monitor: {status}, "
              f"nama={body['data']['nama']}, harga={body['data']['harga']}")

        status, _ = client.hapus(id_baru)
        print(f"hapus Monitor: {status}")

        status, body = client.daftar(kategori="Elektronik")
        nama = [p["nama"] for p in body["data"]]
        print(f"daftar kategori Elektronik: {status}, {nama}")
    finally:
        server.shutdown()
        print()
        print("Server dimatikan. Semua operasi tercatat di log di atas.")


if __name__ == "__main__":
    main()
