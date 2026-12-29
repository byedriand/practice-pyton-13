# Practice Python 13 — Latihan REST API & Integrasi Data

Latihan soal dari **Modul Pemrograman Python (Pertemuan 13): REST API, Format JSON, HTTP Method, Integrasi Data & Asynchronous Programming** — Program Studi Sistem Informasi.

Nama: **Adrian Ronald Daga** · NIM: **20241320011** · GitHub: [@byedriand](https://github.com/byedriand)

## Isi Repository

| File | Keterangan |
|---|---|
| `Jawaban_Latihan_REST_API_Integrasi_Data.md` | Jawaban lengkap **Soal Teori (10 soal)** dan ringkasan Soal Praktik |
| `praktik_1_api_inventori.py` | Praktik 1 — REST API Flask inventori: pagination, filter, CRUD, JSend |
| `praktik_2_client_requests.py` | Praktik 2 — client requests CRUD + `safe_api_call()` + Bearer Token + logging |
| `api_sumber.py` | Flask API sumber (mahasiswa/dosen/mata-kuliah) untuk Praktik 3 & 6 |
| `praktik_3_pipeline_etl.py` | Praktik 3 — pipeline ETL dua API ke SQLite, auto-pagination + backoff 429 |
| `praktik_4_api_client.py` | Praktik 4 — `APIClient`: retry, batch, Basic/Bearer, statistik |
| `praktik_5_async_aiohttp.py` | Praktik 5 — aiohttp sekuensial vs konkuren + speedup factor |
| `praktik_6_data_integrator.py` | Praktik 6 — DataIntegrator ETL asinkron lengkap ke SQLite |
| `output/` | Foto bukti hasil output terminal setiap program |

Server API lokal dijalankan otomatis oleh masing-masing program demo (port acak di localhost), jadi tidak perlu menjalankan server terpisah. File database `.db` hasil ETL dibuat ulang setiap program dijalankan.

## Cara Menjalankan

```bash
pip install flask requests aiohttp
python3 praktik_1_api_inventori.py
python3 praktik_2_client_requests.py
python3 praktik_3_pipeline_etl.py
python3 praktik_4_api_client.py
python3 praktik_5_async_aiohttp.py
python3 praktik_6_data_integrator.py
```

---

## Bukti Output Program

### Praktik 1 — REST API Flask Inventori (JSend)
GET dengan pagination dan filter kategori, POST dengan validasi (201/422), PUT full update (field kurang ditolak 422), PATCH partial update, DELETE (204, lalu 404). Semua response memakai pola JSend.

![Output Praktik 1](output/praktik_1_api_inventori_output.svg)

### Praktik 2 — Client requests + Autentikasi Bearer
Client CRUD lengkap dengan `safe_api_call()`, Bearer Token melalui `requests.Session()`, dan logging tiap operasi. POST tanpa token ditolak **401**, dengan token berhasil **201**.

![Output Praktik 2](output/praktik_2_client_requests_output.svg)

### Praktik 3 — Pipeline ETL API ke SQLite
Extract dari API Mahasiswa dan Dosen dengan auto-pagination; request pertama kena **429** dan berhasil setelah exponential backoff. Transformasi menormalisasi nama, menambah status/predikat, membuang duplikat NIM: hasil akhir **11 mahasiswa + 6 dosen** di SQLite.

![Output Praktik 3](output/praktik_3_pipeline_etl_output.svg)

### Praktik 4 — APIClient (Retry, Batch, Statistik)
`get_all_pages()` mengambil semua halaman, `batch_create()` mengirim 3 item (2 berhasil, 1 ditolak 422), mendukung Basic Auth dan Bearer Token, dan melaporkan statistik: success rate **83,3%** dengan avg latency sekitar 2 ms.

![Output Praktik 4](output/praktik_4_api_client_output.svg)

### Praktik 5 — aiohttp Sekuensial vs Konkuren
Lima endpoint berdelay 0,3 detik: sekuensial **1,51 detik**, konkuren dengan `asyncio.gather` hanya **0,31 detik** — speedup **4,9x**. Error 500 pada satu endpoint tertangani tanpa menggagalkan yang lain (`return_exceptions=True`).

![Output Praktik 5](output/praktik_5_async_aiohttp_output.svg)

### Praktik 6 — DataIntegrator ETL Asinkron
Pipeline lengkap: health check, extract konkuren tiga endpoint dengan auto-pagination, transformasi (normalisasi, enrichment, deduplikasi), load upsert ke SQLite **23 baris** (11 mahasiswa, 6 dosen, 6 mata kuliah), logging, metrik performa, dan verifikasi integritas (NIM duplikat 0, rata-rata IPK 3,34).

![Output Praktik 6](output/praktik_6_data_integrator_output.svg)
