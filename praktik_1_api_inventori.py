"""
Praktik 1 - REST API Flask: Manajemen Inventori Gudang
Modul Pemrograman Python: REST API & Integrasi Data (Pertemuan 13)

Endpoint:
  GET    /api/v1/produk        daftar + pagination + filter kategori
  POST   /api/v1/produk        tambah produk (validasi)
  PUT    /api/v1/produk/<id>   full update
  PATCH  /api/v1/produk/<id>   partial update
  DELETE /api/v1/produk/<id>   hapus produk

Semua response memakai pola JSend (success/fail/error) dengan
HTTP status code yang tepat. Demo memakai Flask test_client
sehingga bisa dijalankan tanpa server terpisah; untuk server
sungguhan jalankan dengan --serve.
"""

import sys

from flask import Flask, jsonify, request

app = Flask(__name__)

# "Database" in-memory untuk latihan
PRODUK = {}
_id_berikutnya = 1


def jsend_success(data, status=200, meta=None):
    body = {"status": "success", "data": data}
    if meta is not None:
        body["meta"] = meta
    return jsonify(body), status


def jsend_fail(data, status=400):
    return jsonify({"status": "fail", "data": data}), status


def jsend_error(message, status=500):
    return jsonify({"status": "error", "message": message}), status


def validasi_produk(payload, partial=False):
    """Mengembalikan dict error; kosong berarti valid."""
    errors = {}
    wajib = [] if partial else ["nama", "kategori", "harga", "stok"]
    for field in wajib:
        if field not in payload:
            errors[field] = "field wajib diisi"
    if "nama" in payload and not str(payload["nama"]).strip():
        errors["nama"] = "nama tidak boleh kosong"
    if "harga" in payload and (not isinstance(payload["harga"], (int, float))
                               or payload["harga"] < 0):
        errors["harga"] = "harga harus angka >= 0"
    if "stok" in payload and (not isinstance(payload["stok"], int)
                              or payload["stok"] < 0):
        errors["stok"] = "stok harus bilangan bulat >= 0"
    return errors


@app.get("/api/v1/produk")
def daftar_produk():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)
    kategori = request.args.get("kategori")

    items = sorted(PRODUK.values(), key=lambda p: p["id"])
    if kategori:
        items = [p for p in items
                 if p["kategori"].lower() == kategori.lower()]

    total = len(items)
    mulai = (page - 1) * per_page
    halaman = items[mulai:mulai + per_page]
    meta = {"page": page, "per_page": per_page, "total": total,
            "has_next": mulai + per_page < total}
    return jsend_success(halaman, meta=meta)


@app.post("/api/v1/produk")
def tambah_produk():
    global _id_berikutnya
    payload = request.get_json(silent=True)
    if payload is None:
        return jsend_fail({"body": "JSON tidak valid"}, 400)
    errors = validasi_produk(payload)
    if errors:
        return jsend_fail(errors, 422)

    produk = {"id": _id_berikutnya, "nama": payload["nama"],
              "kategori": payload["kategori"], "harga": payload["harga"],
              "stok": payload["stok"]}
    PRODUK[produk["id"]] = produk
    _id_berikutnya += 1
    return jsend_success(produk, 201)


@app.put("/api/v1/produk/<int:id_produk>")
def ganti_produk(id_produk):
    if id_produk not in PRODUK:
        return jsend_fail({"id": "produk tidak ditemukan"}, 404)
    payload = request.get_json(silent=True) or {}
    errors = validasi_produk(payload)  # PUT: semua field wajib
    if errors:
        return jsend_fail(errors, 422)
    PRODUK[id_produk].update(nama=payload["nama"],
                             kategori=payload["kategori"],
                             harga=payload["harga"], stok=payload["stok"])
    return jsend_success(PRODUK[id_produk])


@app.patch("/api/v1/produk/<int:id_produk>")
def ubah_sebagian(id_produk):
    if id_produk not in PRODUK:
        return jsend_fail({"id": "produk tidak ditemukan"}, 404)
    payload = request.get_json(silent=True) or {}
    errors = validasi_produk(payload, partial=True)
    if errors:
        return jsend_fail(errors, 422)
    for field in ("nama", "kategori", "harga", "stok"):
        if field in payload:
            PRODUK[id_produk][field] = payload[field]
    return jsend_success(PRODUK[id_produk])


@app.delete("/api/v1/produk/<int:id_produk>")
def hapus_produk(id_produk):
    if id_produk not in PRODUK:
        return jsend_fail({"id": "produk tidak ditemukan"}, 404)
    del PRODUK[id_produk]
    return "", 204


@app.errorhandler(404)
def tidak_ditemukan(_e):
    return jsend_fail({"path": "endpoint tidak ditemukan"}, 404)


@app.errorhandler(500)
def error_server(_e):
    return jsend_error("terjadi kesalahan pada server", 500)


def seed_data():
    global _id_berikutnya
    PRODUK.clear()
    awal = [
        ("Laptop", "Elektronik", 8_500_000, 12),
        ("Mouse Wireless", "Elektronik", 275_000, 40),
        ("Keyboard Mechanical", "Elektronik", 750_000, 25),
        ("Kertas A4", "ATK", 55_000, 60),
        ("Pulpen Gel", "ATK", 8_000, 200),
        ("Meja Kerja", "Furnitur", 1_500_000, 8),
    ]
    for i, (nama, kategori, harga, stok) in enumerate(awal, start=1):
        PRODUK[i] = {"id": i, "nama": nama, "kategori": kategori,
                     "harga": harga, "stok": stok}
    _id_berikutnya = len(awal) + 1


def demo():
    print("=== Praktik 1: REST API Flask Inventori (JSend) ===")
    print()
    seed_data()
    client = app.test_client()

    def tampilkan(label, resp):
        body = resp.get_json(silent=True)
        ringkas = ""
        if body:
            if body["status"] == "success" and isinstance(body["data"], list):
                ringkas = (f"data={len(body['data'])} item, "
                           f"meta={body.get('meta')}")
            elif body["status"] == "success":
                ringkas = f"data={body['data']}"
            else:
                ringkas = f"{body['status']}={body.get('data') or body.get('message')}"
        print(f"{label:<46} -> {resp.status_code} {ringkas}")

    tampilkan("GET /api/v1/produk?page=1&per_page=4",
              client.get("/api/v1/produk?page=1&per_page=4"))
    tampilkan("GET /api/v1/produk?page=2&per_page=4",
              client.get("/api/v1/produk?page=2&per_page=4"))
    tampilkan("GET /api/v1/produk?kategori=Elektronik",
              client.get("/api/v1/produk?kategori=Elektronik"))
    tampilkan("POST /api/v1/produk (Monitor, valid)",
              client.post("/api/v1/produk", json={
                  "nama": "Monitor 24 inch", "kategori": "Elektronik",
                  "harga": 2_100_000, "stok": 15}))
    tampilkan("POST /api/v1/produk (harga negatif, invalid)",
              client.post("/api/v1/produk", json={
                  "nama": "Produk Rusak", "kategori": "ATK",
                  "harga": -5, "stok": 1}))
    tampilkan("PUT /api/v1/produk/2 (full update)",
              client.put("/api/v1/produk/2", json={
                  "nama": "Mouse Wireless Pro", "kategori": "Elektronik",
                  "harga": 325_000, "stok": 35}))
    tampilkan("PUT /api/v1/produk/2 (field kurang -> 422)",
              client.put("/api/v1/produk/2", json={"stok": 30}))
    tampilkan("PATCH /api/v1/produk/2 (stok saja)",
              client.patch("/api/v1/produk/2", json={"stok": 30}))
    tampilkan("DELETE /api/v1/produk/6",
              client.delete("/api/v1/produk/6"))
    tampilkan("DELETE /api/v1/produk/6 (lagi -> 404)",
              client.delete("/api/v1/produk/6"))
    tampilkan("GET /api/v1/produk?kategori=ATK (akhir)",
              client.get("/api/v1/produk?kategori=ATK"))


if __name__ == "__main__":
    if "--serve" in sys.argv:
        seed_data()
        app.run(port=5000)
    else:
        demo()
