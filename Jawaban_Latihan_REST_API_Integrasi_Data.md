# Jawaban Latihan — REST API, JSON, HTTP, Integrasi Data & Async

**Modul Pemrograman Python — Pertemuan 13**
Program Studi Sistem Informasi

Nama: **Adrian Ronald Daga** · NIM: **20241320011**

---

## A. Soal Teori

### 1. Enam Konstrain REST

1. **Client-Server** — antarmuka pengguna terpisah dari penyimpanan data; keduanya bisa dikembangkan dan diskalakan sendiri-sendiri.
2. **Stateless** — server tidak menyimpan state sesi klien; setiap request membawa semua informasi yang dibutuhkan (termasuk kredensial).
3. **Cacheable** — response harus menyatakan boleh/tidak di-cache, sehingga klien dan perantara bisa memakai ulang response dan mengurangi beban server.
4. **Uniform Interface** — identifikasi resource via URI, manipulasi lewat representasi (JSON), pesan self-descriptive, dan hypermedia; antarmuka yang seragam membuat API mudah dipahami dan di-evolve.
5. **Layered System** — klien tidak tahu apakah terhubung langsung ke server asal atau perantara (load balancer, gateway, cache), sehingga arsitektur bisa berlapis tanpa mengubah klien.
6. **Code on Demand** (opsional) — server boleh mengirim kode yang dijalankan klien (mis. JavaScript), menambah fleksibilitas.

Statelessness krusial untuk **skalabilitas horizontal**: karena tidak ada state sesi di server, request berikutnya boleh dilayani server mana pun di belakang load balancer, dan menambah server tinggal menambah instance identik. Jika dilanggar (mis. sesi login disimpan di memori satu server), request harus selalu kembali ke server yang sama (*sticky session*), server itu menjadi titik tunggal kegagalan, dan penskalaan serta failover menjadi rumit. Konsekuensi praktisnya: autentikasi REST memakai token yang dikirim tiap request (Bearer Token di Praktik 2), bukan sesi server.

### 2. REST vs RPC

Perbedaan fundamentalnya: **REST berorientasi resource** (kata benda), **RPC berorientasi aksi/prosedur** (kata kerja).

| Aspek | REST | RPC |
|---|---|---|
| URI | Menunjuk resource: `/api/v1/produk/7` | Menunjuk fungsi: `/api/hapusProduk` |
| Semantik operasi | HTTP method yang menentukan: GET/POST/PUT/PATCH/DELETE | Nama fungsi yang menentukan; biasanya semua POST |
| Contoh operasi sama | `DELETE /api/v1/produk/7` | `POST /api/produk/hapus` dengan body `{"id": 7}` |
| Contoh lain | `GET /api/v1/mahasiswa/20241320011/krs` | `POST /api/getKrsMahasiswa` |

REST memanfaatkan semantik HTTP yang sudah distandardisasi (method, status code, caching), sedangkan RPC terasa seperti memanggil fungsi lokal — fleksibel untuk aksi yang tidak cocok dipetakan ke CRUD (mis. `POST /api/v1/transfer` sebenarnya gaya RPC di dalam API REST, dan itu wajar).

### 3. PUT vs PATCH

| Aspek | PUT | PATCH |
|---|---|---|
| Semantik | **Full update**: body adalah representasi lengkap resource pengganti | **Partial update**: body hanya field yang berubah |
| Idempotent | Ya — mengulang PUT yang sama menghasilkan keadaan akhir yang sama | Tidak dijamin; tergantung operasinya (PATCH `{"stok": 30}` idempotent, PATCH "tambah stok 1" tidak) |
| Use case | Form edit lengkap, sinkronisasi data utuh | Mengubah satu-dua field, mis. status atau stok saja |

Konsekuensi memakai PUT tetapi hanya mengirim field yang berubah: server yang benar akan menolak karena field wajib hilang (Praktik 1 mengembalikan **422**), atau lebih buruk, server yang longgar akan mengosongkan field lain yang tidak dikirim — data hilang diam-diam. Karena itu client harus memilih method sesuai maksudnya, dan server memvalidasi kelengkapan PUT.

### 4. Pola JSend

JSend adalah format envelope response JSON yang konsisten dengan tiga kategori:

- **`success`** — request berhasil; `data` berisi hasil (objek/list). Dipakai untuk 2xx.
- **`fail`** — request ditolak karena kesalahan klien yang bisa diperbaiki (validasi, tidak ditemukan, konflik); `data` berisi detail per field. Dipakai untuk 4xx.
- **`error`** — kesalahan server; berisi `message` (dan opsional `code`/`data`). Dipakai untuk 5xx.

Dibandingkan hanya mengandalkan HTTP status code, JSend memberi struktur yang **prediktabel** untuk diparsing client: client cukup memeriksa `status` lalu membaca `data`/`message` dengan cara yang sama di semua endpoint, termasuk detail error per field untuk ditampilkan di form. Status code tetap dipakai bersama JSend — JSend mengatur bentuk body, status code mengatur semantik HTTP untuk cache, proxy, dan monitoring. Semua endpoint Praktik 1 memakai pola ini.

### 5. HTTP Status Code dalam API SI Akademik

| Kode | Makna | Contoh skenario |
|---|---|---|
| 200 OK | Berhasil | GET daftar mahasiswa |
| 201 Created | Resource baru tercipta | POST mahasiswa baru berhasil |
| 204 No Content | Berhasil tanpa body | DELETE produk/mahasiswa berhasil |
| 400 Bad Request | Request rusak/tidak bisa diproses | Body bukan JSON valid |
| 401 Unauthorized | Belum terautentikasi | Request tanpa Bearer Token (Praktik 2) |
| 403 Forbidden | Terautentikasi tetapi tidak berhak | Mahasiswa mencoba menghapus data dosen |
| 404 Not Found | Resource tidak ada | GET NIM yang tidak terdaftar |
| 409 Conflict | Konflik dengan keadaan saat ini | POST NIM yang sudah terdaftar (duplikat) |
| 422 Unprocessable Entity | Sintaks benar, semantik invalid | IPK 4,5 atau harga negatif (Praktik 1) |
| 429 Too Many Requests | Kena rate limit | Client melebihi kuota request (Praktik 3) |
| 500 Internal Server Error | Kesalahan server | Exception tak tertangani di server |

### 6. CORS dan Preflight Request

Browser menerapkan *same-origin policy*: halaman dari `https://siakademik.kampus.ac.id` tidak boleh membaca response API di origin lain (`https://api.kampus.ac.id`) kecuali server API mengizinkannya lewat header CORS. Tanpa CORS, SPA modern tidak bisa mengonsumsi API yang terpisah domain — padahal arsitektur REST memang memisahkan client dan server.

Untuk request "tidak sederhana" (mis. method PUT/DELETE atau header `Authorization`), browser mengirim **preflight**: request `OPTIONS` berisi `Origin`, `Access-Control-Request-Method`, dan header yang akan dipakai; server membalas izin (`Access-Control-Allow-Origin/Methods/Headers`), barulah request asli dikirim. Flask-CORS menangani ini otomatis: cukup `CORS(app)` (atau per-route) dan preflight dijawab dengan header yang benar.

Risiko konfigurasi terlalu permisif (`Access-Control-Allow-Origin: *` bersama kredensial, atau memantulkan Origin apa pun): situs jahat mana pun bisa membuat browser korban memanggil API dengan kredensialnya dan membaca responsenya, membocorkan data. Konfigurasi aman: whitelist origin yang memang dikenal, batasi method/header, dan jangan gabungkan `*` dengan `allow_credentials`.

### 7. Basic Auth vs Bearer Token vs API Key

| Aspek | Basic Auth | Bearer Token | API Key |
|---|---|---|---|
| Cara | Username:password di-encode Base64 tiap request | Token (mis. JWT) di header `Authorization: Bearer ...` | Kunci statis di header/query |
| Keamanan | Lemah bila tanpa HTTPS (Base64 bukan enkripsi); password terkirim terus | Lebih baik: token berumur pendek, bisa dicabut, tidak membawa password | Sedang: kunci bocor = akses penuh sampai dirotasi |
| Kemudahan | Sangat mudah | Sedang (perlu endpoint login & pengelolaan token) | Mudah |
| Use case | Sistem internal, komunikasi server-ke-server sederhana | Aplikasi pengguna (web/mobile), API publik dengan sesi pengguna | Identifikasi aplikasi/klien, kuota & rate limit per pengembang |

Praktik 4 mendemonstrasikan server yang menerima Bearer Token maupun Basic Auth, dan client yang mendukung keduanya.

### 8. Rate Limiting

Rate limiting membatasi jumlah request per klien dalam jendela waktu untuk melindungi server dari penyalahgunaan dan beban berlebih, serta memastikan keadilan antar pengguna. Header standarnya:

- **`X-RateLimit-Limit`** — kuota maksimum dalam jendela berjalan.
- **`X-RateLimit-Remaining`** — sisa kuota; client bisa melambat sebelum habis.
- **`Retry-After`** — berapa detik client harus menunggu sebelum mencoba lagi (dikirim bersama 429).

Saat menerima **429**, client yang baik tidak langsung mengulang membabi buta: tunggu sesuai `Retry-After`, lalu coba lagi dengan **exponential backoff** (jeda digandakan tiap kegagalan, idealnya plus jitter) sampai batas percobaan — persis yang diimplementasikan Praktik 3 dan `APIClient` Praktik 4.

### 9. Synchronous vs Asynchronous untuk I/O-Bound

Pada pemrograman synchronous, program menunggu satu operasi I/O (request HTTP, query, baca file) selesai sebelum lanjut; selama menunggu, CPU menganggur. Pada asynchronous (async/await), saat satu operasi menunggu I/O, event loop menjalankan tugas lain, sehingga banyak penantian berjalan **bersamaan** dalam satu thread.

`asyncio.gather()` menjadwalkan semua coroutine sekaligus; total waktu mendekati waktu operasi **terlambat**, bukan jumlah semua operasi. Syaratnya: pekerjaan harus **I/O-bound** (didominasi menunggu, bukan menghitung) dan library-nya benar-benar asinkron (aiohttp, bukan requests yang memblokir). Untuk CPU-bound, async tidak membantu — perlu multiprocessing. Bukti Praktik 5: 5 endpoint berdelay 0,3 detik selesai 1,51 detik secara sekuensial vs 0,31 detik konkuren, speedup **4,9x**.

### 10. Arsitektur Integrasi Source → Integration Layer → Destination

Source System (mis. Flask API akademik) dan Destination System (mis. database SQLite analitik) tidak berkomunikasi langsung; keduanya dihubungkan **Integration Layer** yang menjalankan pipeline ETL:

- **Extract** — mengambil data dari source lewat API, termasuk auto-pagination dan penanganan rate limit.
- **Transform** — normalisasi format, enrichment (field turunan seperti status/predikat), validasi, deduplikasi.
- **Load** — memuat ke destination dengan upsert agar pipeline aman dijalankan ulang.

Keuntungan decoupling: perubahan skema/format di source cukup diserap di layer integrasi tanpa mengubah destination, dan sebaliknya; pipeline bisa dijadwalkan (cron/Celery), dimonitor, dan di-retry secara independen; logika transformasi terpusat sehingga tidak diduplikasi di tiap sistem; sumber atau tujuan baru tinggal ditambah sebagai endpoint/tabel baru. Praktik 6 mengimplementasikan arsitektur ini secara asinkron dengan metrik dan verifikasi integritas di tujuan.

---

## B. Soal Praktik — Ringkasan

| No | File | Hasil utama |
|---|---|---|
| 1 | `praktik_1_api_inventori.py` | API Flask inventori: GET pagination+filter, POST 201/422, PUT full (field kurang → 422), PATCH partial, DELETE 204/404; semua response JSend |
| 2 | `praktik_2_client_requests.py` | Client requests CRUD + `safe_api_call()` + Bearer Token via Session + logging; POST tanpa token **401**, dengan token 201 |
| 3 | `praktik_3_pipeline_etl.py` (+ `api_sumber.py`) | ETL dua API → SQLite: kena **429** lalu backoff berhasil, auto-pagination 12+6 baris, duplikat NIM dibuang → **11 mahasiswa + 6 dosen**, status/predikat hasil transformasi |
| 4 | `praktik_4_api_client.py` | `APIClient`: `get_all_pages`, `_request_with_retry`, `batch_create` (2 berhasil 1 gagal), Basic Auth + Bearer, statistik success rate **83,3%**, avg latency ~2 ms |
| 5 | `praktik_5_async_aiohttp.py` | 5 endpoint delay 0,3 dtk: sekuensial **1,51 dtk** vs konkuren **0,31 dtk**, speedup **4,9x**, error 500 tertangani via `return_exceptions=True` |
| 6 | `praktik_6_data_integrator.py` (+ `api_sumber.py`) | DataIntegrator ETL asinkron: health check, extract konkuren 3 endpoint, transform+dedupe, upsert SQLite **23 baris** (11/6/6), NIM duplikat 0, rata-rata IPK 3,34 |

Bukti output setiap program ada di folder `output/` dan ditampilkan di `README.md`. Server API lokal dijalankan otomatis oleh program demo (port acak), jadi tidak perlu menjalankan server terpisah.
