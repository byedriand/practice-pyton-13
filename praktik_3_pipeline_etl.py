"""
Praktik 3 - Pipeline ETL dari Dua API Sumber ke SQLite
Modul Pemrograman Python: REST API & Integrasi Data (Pertemuan 13)

Extract : API Mahasiswa + API Dosen (auto-pagination,
          exponential backoff saat kena rate limit 429)
Transform: normalisasi nama, field status dari semester,
          predikat dari IPK, deduplikasi NIM
Load    : database SQLite lokal (upsert INSERT OR REPLACE)
"""

import sqlite3
import logging
import threading

logging.getLogger("werkzeug").setLevel(logging.ERROR)
import time
from pathlib import Path

import requests
from werkzeug.serving import make_server

from api_sumber import create_app

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "etl_akademik.db"


def get_with_backoff(session, url, params=None, maks_coba=5):
    """GET dengan exponential backoff untuk 429/5xx."""
    jeda = 0.1
    for percobaan in range(1, maks_coba + 1):
        resp = session.get(url, params=params, timeout=5)
        if resp.status_code == 429 or resp.status_code >= 500:
            retry_after = float(resp.headers.get("Retry-After", jeda))
            tunggu = max(retry_after, jeda)
            print(f"  [backoff] {resp.status_code} dari {url.split('/')[-1]}, "
                  f"coba lagi dalam {tunggu:.1f} dtk "
                  f"(percobaan {percobaan})")
            time.sleep(tunggu)
            jeda *= 2  # exponential backoff
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(f"Gagal mengambil {url} setelah {maks_coba} percobaan")


def extract_all_pages(session, url, per_page=5):
    """Auto-pagination: ambil semua halaman sampai has_next False."""
    semua, page = [], 1
    while True:
        body = get_with_backoff(session, url,
                                params={"page": page, "per_page": per_page})
        semua.extend(body["data"])
        if not body["meta"]["has_next"]:
            return semua
        page += 1


def transform_mahasiswa(rows):
    hasil, terlihat = [], set()
    for r in rows:
        if r["nim"] in terlihat:
            print(f"  [transform] duplikat NIM {r['nim']} dibuang")
            continue
        terlihat.add(r["nim"])
        ipk = float(r["ipk"])
        hasil.append({
            "nim": r["nim"],
            "nama": r["nama"].strip().title(),
            "prodi": r["prodi"],
            "semester": r["semester"],
            "ipk": ipk,
            "status": "aktif" if r["semester"] <= 14 else "non-aktif",
            "predikat": ("cum laude" if ipk >= 3.5 else
                         "sangat memuaskan" if ipk >= 3.0 else "memuaskan"),
        })
    return hasil


def transform_dosen(rows):
    return [{**r, "nama": r["nama"].strip().title()} for r in rows]


def load_sqlite(mahasiswa, dosen):
    DB_PATH.unlink(missing_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript("""
            CREATE TABLE mahasiswa (
                nim TEXT PRIMARY KEY, nama TEXT, prodi TEXT,
                semester INTEGER, ipk REAL, status TEXT, predikat TEXT
            );
            CREATE TABLE dosen (
                nidn TEXT PRIMARY KEY, nama TEXT, prodi TEXT, jabatan TEXT
            );
        """)
        conn.executemany(
            "INSERT OR REPLACE INTO mahasiswa VALUES "
            "(:nim, :nama, :prodi, :semester, :ipk, :status, :predikat)",
            mahasiswa)
        conn.executemany(
            "INSERT OR REPLACE INTO dosen VALUES "
            "(:nidn, :nama, :prodi, :jabatan)", dosen)


def main():
    print("=== Praktik 3: Pipeline ETL API -> SQLite ===")
    print()
    server = make_server("127.0.0.1", 0, create_app(rate_limit_first=True))
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    print(f"API sumber berjalan di {base} (request pertama kena 429)")
    print()

    try:
        session = requests.Session()
        print("--- EXTRACT (auto-pagination + backoff) ---")
        raw_mhs = extract_all_pages(session, f"{base}/api/v1/mahasiswa")
        raw_dosen = extract_all_pages(session, f"{base}/api/v1/dosen")
        print(f"Mahasiswa mentah: {len(raw_mhs)} baris, "
              f"Dosen mentah: {len(raw_dosen)} baris")
        print()

        print("--- TRANSFORM ---")
        mahasiswa = transform_mahasiswa(raw_mhs)
        dosen = transform_dosen(raw_dosen)
        print(f"Mahasiswa bersih: {len(mahasiswa)} baris, "
              f"Dosen bersih: {len(dosen)} baris")
        print()

        print("--- LOAD ke SQLite ---")
        load_sqlite(mahasiswa, dosen)
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            jml_mhs = conn.execute(
                "SELECT COUNT(*) FROM mahasiswa").fetchone()[0]
            jml_dosen = conn.execute(
                "SELECT COUNT(*) FROM dosen").fetchone()[0]
            print(f"etl_akademik.db: mahasiswa={jml_mhs}, dosen={jml_dosen}")
            print("Contoh hasil transformasi:")
            for r in conn.execute(
                    "SELECT nim, nama, ipk, status, predikat "
                    "FROM mahasiswa ORDER BY ipk DESC LIMIT 3"):
                print(f"  {r['nim']} | {r['nama']:<24} | IPK {r['ipk']:.2f} "
                      f"| {r['status']} | {r['predikat']}")
            nonaktif = conn.execute(
                "SELECT nama, semester FROM mahasiswa "
                "WHERE status = 'non-aktif'").fetchall()
            for r in nonaktif:
                print(f"  non-aktif: {r['nama']} (semester {r['semester']})")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
