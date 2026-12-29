"""
api_sumber.py - Flask API sumber untuk Praktik 3 & 6
Modul Pemrograman Python: REST API & Integrasi Data (Pertemuan 13)

Endpoint:
  GET /health
  GET /api/v1/mahasiswa    (pagination)
  GET /api/v1/dosen        (pagination)
  GET /api/v1/mata-kuliah  (pagination)

Response pola JSend + meta pagination. Opsi rate_limit_first
mensimulasikan satu response 429 (Retry-After) pada request
pertama ke /api/v1/mahasiswa untuk demo exponential backoff.
Data sengaja mengandung nama tidak rapi dan satu duplikat NIM
untuk menguji transformasi & deduplikasi pipeline ETL.
"""

from flask import Flask, jsonify, request

MAHASISWA = [
    {"nim": "20241320011", "nama": "  adrian ronald daga ",
     "prodi": "Sistem Informasi", "semester": 5, "ipk": 3.60},
    {"nim": "20241320012", "nama": "ARYA ADI MUHAMMAD IQBAL",
     "prodi": "Sistem Informasi", "semester": 5, "ipk": 3.45},
    {"nim": "20241320013", "nama": "fakhry ahmad fauzan",
     "prodi": "Sistem Informasi", "semester": 5, "ipk": 3.30},
    {"nim": "20241320014", "nama": "Nayla Rabia Gustari",
     "prodi": "Sistem Informasi", "semester": 5, "ipk": 3.85},
    {"nim": "20241320021", "nama": "muhammad alvin ramadhan",
     "prodi": "Sistem Informasi", "semester": 5, "ipk": 3.20},
    {"nim": "20241320031", "nama": "Siti Nurhaliza",
     "prodi": "Teknik Informatika", "semester": 3, "ipk": 3.75},
    {"nim": "20241320032", "nama": "budi santoso",
     "prodi": "Teknik Informatika", "semester": 7, "ipk": 2.95},
    {"nim": "20241320041", "nama": "Dewi Lestari",
     "prodi": "Sistem Komputer", "semester": 15, "ipk": 2.60},
    {"nim": "20241320042", "nama": "agus wijaya",
     "prodi": "Sistem Komputer", "semester": 5, "ipk": 3.10},
    {"nim": "20241320051", "nama": "Rina Marlina",
     "prodi": "Sistem Informasi", "semester": 1, "ipk": 3.90},
    {"nim": "20241320052", "nama": "joko prasetyo",
     "prodi": "Teknik Informatika", "semester": 9, "ipk": 3.05},
    # Duplikat NIM yang sama (data kotor dari sistem sumber)
    {"nim": "20241320011", "nama": "Adrian Ronald Daga",
     "prodi": "Sistem Informasi", "semester": 5, "ipk": 3.60},
]

DOSEN = [
    {"nidn": "0410018501", "nama": "popon dauni",
     "prodi": "Sistem Informasi", "jabatan": "Lektor"},
    {"nidn": "0410028602", "nama": "Sri Erina Damayanti",
     "prodi": "Sistem Informasi", "jabatan": "Lektor Kepala"},
    {"nidn": "0410038703", "nama": "novianti indah putri",
     "prodi": "Sistem Informasi", "jabatan": "Lektor"},
    {"nidn": "0410048804", "nama": "Nana Suryana",
     "prodi": "Sistem Informasi", "jabatan": "Lektor Kepala"},
    {"nidn": "0410058905", "nama": "yogi saputra",
     "prodi": "Sistem Informasi", "jabatan": "Asisten Ahli"},
    {"nidn": "0410069006", "nama": "Dodi Syaripudin",
     "prodi": "Sistem Informasi", "jabatan": "Lektor"},
]

MATA_KULIAH = [
    {"kode_mk": "SI501", "nama_mk": "Pemrograman Modern (Python)",
     "sks": 3, "semester": 5},
    {"kode_mk": "SI502", "nama_mk": "Sistem Pendukung Keputusan",
     "sks": 3, "semester": 5},
    {"kode_mk": "SI503", "nama_mk": "Proyek Perangkat Lunak",
     "sks": 3, "semester": 5},
    {"kode_mk": "SI504", "nama_mk": "Business Intelligence",
     "sks": 2, "semester": 5},
    {"kode_mk": "SI505", "nama_mk": "Transformasi Digital",
     "sks": 2, "semester": 5},
    {"kode_mk": "SI506", "nama_mk": "Manajemen Sumber Daya Manusia",
     "sks": 2, "semester": 5},
]


def _paginate(data, page, per_page):
    total = len(data)
    mulai = (page - 1) * per_page
    items = data[mulai:mulai + per_page]
    meta = {"page": page, "per_page": per_page, "total": total,
            "has_next": mulai + per_page < total}
    return items, meta


def create_app(rate_limit_first=False):
    app = Flask(__name__)
    state = {"mahasiswa_hits": 0}

    @app.get("/health")
    def health():
        return jsonify({"status": "success",
                        "data": {"service": "api-sumber", "ok": True}})

    def daftar(data):
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 10, type=int)
        items, meta = _paginate(data, page, per_page)
        return jsonify({"status": "success", "data": items, "meta": meta})

    @app.get("/api/v1/mahasiswa")
    def get_mahasiswa():
        state["mahasiswa_hits"] += 1
        if rate_limit_first and state["mahasiswa_hits"] == 1:
            resp = jsonify({"status": "fail",
                            "data": {"rate_limit": "terlalu banyak request"}})
            resp.status_code = 429
            resp.headers["Retry-After"] = "0"
            resp.headers["X-RateLimit-Limit"] = "100"
            resp.headers["X-RateLimit-Remaining"] = "0"
            return resp
        return daftar(MAHASISWA)

    @app.get("/api/v1/dosen")
    def get_dosen():
        return daftar(DOSEN)

    @app.get("/api/v1/mata-kuliah")
    def get_mata_kuliah():
        return daftar(MATA_KULIAH)

    return app


if __name__ == "__main__":
    create_app().run(port=5001)
