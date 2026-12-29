"""
Praktik 5 - aiohttp: Sekuensial vs Konkuren (asyncio.gather)
Modul Pemrograman Python: REST API & Integrasi Data (Pertemuan 13)

Mengambil data dari 5 endpoint API secara sekuensial lalu
konkuren, membandingkan waktu eksekusi, dan menghitung
speedup factor. Satu endpoint sengaja error (500) untuk
membuktikan error handling return_exceptions=True.
Server lokal memberi delay 0,3 detik per endpoint agar
perbedaan sekuensial vs konkuren terukur jelas.

Butuh: pip install aiohttp flask
"""

import asyncio
import logging
import threading

logging.getLogger("werkzeug").setLevel(logging.ERROR)
import time

import aiohttp
from flask import Flask, jsonify
from werkzeug.serving import make_server

app = Flask(__name__)
DELAY = 0.3


@app.get("/api/lambat/<int:nomor>")
def endpoint_lambat(nomor):
    time.sleep(DELAY)  # simulasi latensi API
    if nomor == 5:
        return jsonify({"status": "error",
                        "message": "simulasi error server"}), 500
    return jsonify({"status": "success",
                    "data": {"endpoint": nomor, "pesan": f"data {nomor}"}})


async def fetch(session, url):
    async with session.get(url) as resp:
        body = await resp.json()
        if resp.status >= 400:
            raise RuntimeError(f"{url} -> {resp.status}: {body['message']}")
        return body["data"]


async def ambil_sekuensial(urls):
    hasil = []
    async with aiohttp.ClientSession() as session:
        for url in urls:
            try:
                hasil.append(await fetch(session, url))
            except Exception as e:  # noqa: BLE001 - demo error handling
                hasil.append(e)
    return hasil


async def ambil_konkuren(urls):
    async with aiohttp.ClientSession() as session:
        tasks = [fetch(session, url) for url in urls]
        return await asyncio.gather(*tasks, return_exceptions=True)


async def main_async(base):
    urls = [f"{base}/api/lambat/{i}" for i in range(1, 6)]

    mulai = time.perf_counter()
    hasil_seq = await ambil_sekuensial(urls)
    waktu_seq = time.perf_counter() - mulai

    mulai = time.perf_counter()
    hasil_con = await ambil_konkuren(urls)
    waktu_con = time.perf_counter() - mulai

    return hasil_seq, waktu_seq, hasil_con, waktu_con


def ringkas(hasil):
    sukses = [h for h in hasil if not isinstance(h, Exception)]
    gagal = [h for h in hasil if isinstance(h, Exception)]
    return sukses, gagal


def main():
    print("=== Praktik 5: aiohttp Sekuensial vs Konkuren ===")
    print()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    print(f"5 endpoint lambat (delay {DELAY} dtk/endpoint, "
          "endpoint 5 error 500)")
    print()

    try:
        hasil_seq, waktu_seq, hasil_con, waktu_con = asyncio.run(
            main_async(base))

        sukses, gagal = ringkas(hasil_seq)
        print(f"Sekuensial : {waktu_seq:.2f} dtk "
              f"({len(sukses)} sukses, {len(gagal)} gagal)")
        sukses, gagal = ringkas(hasil_con)
        print(f"Konkuren   : {waktu_con:.2f} dtk "
              f"({len(sukses)} sukses, {len(gagal)} gagal)")
        for g in gagal:
            print(f"  error tertangani: {g}")
        print()
        print(f"Speedup factor: {waktu_seq / waktu_con:.1f}x lebih cepat")
        print("Konkuren menang karena 5 penantian I/O berjalan bersamaan,")
        print("bukan bergantian; error satu endpoint tidak menggagalkan")
        print("yang lain berkat return_exceptions=True.")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
