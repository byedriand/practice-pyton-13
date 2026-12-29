"""
Praktik 6 - DataIntegrator: Pipeline ETL Asinkron Lengkap
Modul Pemrograman Python: REST API & Integrasi Data (Pertemuan 13)

(a) Flask API sumber: /health, /api/v1/mahasiswa,
    /api/v1/dosen, /api/v1/mata-kuliah (api_sumber.py)
(b) Async client aiohttp dengan auto-pagination, extract
    tiga endpoint secara konkuren (asyncio.gather)
(c) Transformasi: normalisasi, enrichment, deduplikasi
(d) Load ke SQLite dengan upsert (INSERT OR REPLACE)
(e) Logging dan metrik performa + verifikasi integritas

Butuh: pip install aiohttp flask
"""

import asyncio
import logging

logging.getLogger("werkzeug").setLevel(logging.ERROR)
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path

import aiohttp
from werkzeug.serving import make_server

from api_sumber import create_app

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("integrator")

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "integrasi_akademik.db"


class DataIntegrator:
    """Integrasi data asinkron: Extract -> Transform -> Load."""

    def __init__(self, source_url, db_path=DB_PATH):
        self.source_url = source_url.rstrip("/")
        self.db_path = db_path
        self.session = None
        self.metrik = {}

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, *args):
        if self.session:
            await self.session.close()

    # ---------- EXTRACT ----------
    async def _fetch_paginated(self, path, per_page=5):
        semua, page = [], 1
        while True:
            async with self.session.get(
                    f"{self.source_url}{path}",
                    params={"page": page, "per_page": per_page}) as resp:
                resp.raise_for_status()
                body = await resp.json()
            semua.extend(body["data"])
            if not body["meta"]["has_next"]:
                return semua
            page += 1

    async def extract_all(self):
        endpoints = {
            "mahasiswa": "/api/v1/mahasiswa",
            "dosen": "/api/v1/dosen",
            "mata_kuliah": "/api/v1/mata-kuliah",
        }
        hasil = await asyncio.gather(
            *[self._fetch_paginated(path) for path in endpoints.values()])
        raw = dict(zip(endpoints.keys(), hasil))
        for nama, rows in raw.items():
            logger.info("Extract %s: %d baris", nama, len(rows))
        return raw

    # ---------- TRANSFORM ----------
    def transform(self, raw):
        synced_at = datetime.now().isoformat(timespec="seconds")
        mahasiswa, terlihat = [], set()
        for r in raw["mahasiswa"]:
            if r["nim"] in terlihat:  # deduplikasi
                logger.info("Duplikat NIM %s dibuang", r["nim"])
                continue
            terlihat.add(r["nim"])
            ipk = float(r["ipk"])
            mahasiswa.append({
                "nim": r["nim"],
                "nama": r["nama"].strip().title(),          # normalisasi
                "prodi": r["prodi"],
                "semester": r["semester"],
                "ipk": ipk,
                "status": "aktif" if r["semester"] <= 14 else "non-aktif",
                "predikat": ("cum laude" if ipk >= 3.5 else     # enrichment
                             "sangat memuaskan" if ipk >= 3.0
                             else "memuaskan"),
                "synced_at": synced_at,
            })
        dosen = [{**r, "nama": r["nama"].strip().title(),
                  "synced_at": synced_at} for r in raw["dosen"]]
        mata_kuliah = [{**r, "synced_at": synced_at}
                       for r in raw["mata_kuliah"]]
        logger.info("Transform selesai: %d mahasiswa, %d dosen, "
                    "%d mata kuliah", len(mahasiswa), len(dosen),
                    len(mata_kuliah))
        return {"mahasiswa": mahasiswa, "dosen": dosen,
                "mata_kuliah": mata_kuliah}

    # ---------- LOAD ----------
    def load(self, data):
        self.db_path.unlink(missing_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE mahasiswa (
                    nim TEXT PRIMARY KEY, nama TEXT, prodi TEXT,
                    semester INTEGER, ipk REAL, status TEXT,
                    predikat TEXT, synced_at TEXT);
                CREATE TABLE dosen (
                    nidn TEXT PRIMARY KEY, nama TEXT, prodi TEXT,
                    jabatan TEXT, synced_at TEXT);
                CREATE TABLE mata_kuliah (
                    kode_mk TEXT PRIMARY KEY, nama_mk TEXT,
                    sks INTEGER, semester INTEGER, synced_at TEXT);
            """)
            conn.executemany(
                "INSERT OR REPLACE INTO mahasiswa VALUES "
                "(:nim, :nama, :prodi, :semester, :ipk, :status, "
                ":predikat, :synced_at)", data["mahasiswa"])
            conn.executemany(
                "INSERT OR REPLACE INTO dosen VALUES "
                "(:nidn, :nama, :prodi, :jabatan, :synced_at)",
                data["dosen"])
            conn.executemany(
                "INSERT OR REPLACE INTO mata_kuliah VALUES "
                "(:kode_mk, :nama_mk, :sks, :semester, :synced_at)",
                data["mata_kuliah"])
        total = sum(len(v) for v in data.values())
        logger.info("Load selesai: %d baris ter-upsert ke %s",
                    total, self.db_path.name)
        return total

    # ---------- PIPELINE ----------
    async def run_pipeline(self):
        mulai = time.perf_counter()
        async with self.session.get(f"{self.source_url}/health") as resp:
            resp.raise_for_status()
            logger.info("Health check sumber: OK")

        raw = await self.extract_all()
        data = self.transform(raw)
        loaded = self.load(data)

        elapsed = time.perf_counter() - mulai
        self.metrik = {"loaded": loaded, "elapsed_detik": round(elapsed, 2)}
        logger.info("Pipeline selesai: %d records dalam %.2f dtk",
                    loaded, elapsed)
        return self.metrik


async def main_async(base):
    async with DataIntegrator(source_url=base) as integrator:
        return await integrator.run_pipeline()


def verifikasi():
    print()
    print("--- Verifikasi integritas data tujuan ---")
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        for tabel in ("mahasiswa", "dosen", "mata_kuliah"):
            jumlah = conn.execute(
                f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]
            print(f"  {tabel:<12}: {jumlah} baris")
        duplikat = conn.execute(
            "SELECT COUNT(*) FROM (SELECT nim FROM mahasiswa "
            "GROUP BY nim HAVING COUNT(*) > 1)").fetchone()[0]
        print(f"  NIM duplikat tersisa: {duplikat}")
        rata = conn.execute(
            "SELECT ROUND(AVG(ipk), 2) FROM mahasiswa").fetchone()[0]
        print(f"  Rata-rata IPK mahasiswa: {rata}")
        top = conn.execute(
            "SELECT nama, ipk, predikat FROM mahasiswa "
            "ORDER BY ipk DESC LIMIT 1").fetchone()
        print(f"  IPK tertinggi: {top['nama']} ({top['ipk']:.2f}, "
              f"{top['predikat']})")


def main():
    print("=== Praktik 6: DataIntegrator ETL Asinkron ===")
    print()
    server = make_server("127.0.0.1", 0, create_app(), threaded=True)
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    print(f"Flask API sumber berjalan di {base}")
    print()

    try:
        metrik = asyncio.run(main_async(base))
        print()
        print(f"Metrik pipeline: {metrik}")
        verifikasi()
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
