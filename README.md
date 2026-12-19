# Pusako.AI

Pusako.AI adalah platform literasi warisan Minangkabau berbantuan AI yang dirancang untuk membantu pengguna mengenal dan memahami budaya serta pengetahuan lokal.

## Tujuan Proyek

Menyiapkan platform digital yang mendukung literasi warisan Minangkabau dan menjadi dasar untuk eksplorasi solusi berbasis AI selama hackathon.

## Struktur Folder

```text
pusako-ai/
├── frontend/   # Pekerjaan frontend
├── backend/    # Pekerjaan backend
├── ai-service/ # Pekerjaan layanan AI
├── docs/       # Dokumentasi dan integrasi
├── assets/     # Aset visual dan referensi bersama
├── README.md
└── .gitignore
```

## Pembagian Tugas

- **Syoffi — Frontend Developer:** mengerjakan antarmuka dan pengalaman pengguna di `frontend/`.
- **Gibran — Backend Developer:** mengerjakan sisi backend di `backend/`.
- **Zahra — AI Engineer:** mengerjakan komponen layanan AI di `ai-service/`.
- **Adli — Dokumentasi dan Integrasi:** menyiapkan dokumentasi serta membantu integrasi melalui `docs/`.
- **Bersama:** menyimpan aset visual dan referensi proyek di `assets/`.

## Teknologi

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Pydantic, dan MySQL.
- **AI:** Ollama dengan model yang dikonfigurasi melalui environment.
- **Frontend:** dikerjakan terpisah; kontrak endpoint backend dijelaskan di bawah.
- **Kolaborasi dan dokumentasi:** GitHub dan Markdown.

## Backend PUSAKO.AI

### Arsitektur integrasi

- FastAPI menerima cerita melalui `POST /extraction-drafts/`.
- `POST /extraction-drafts/{draft_id}/extract` memanggil Ollama/Qwen3 menggunakan konfigurasi environment.
- Respons AI dinormalisasi oleh `app/services/ollama.py`, tetapi respons asli dan seluruh evidence/fakta ketidakpastian tetap disimpan pada `hasil_ekstraksi`.
- Frontend/backend menyimpan keputusan pemetaan Person pada `pemetaan_person`.
- Approval hanya menulis Person, relasi keluarga, dan Asset setelah pengguna menyetujui draft dalam satu transaksi database.

### Konfigurasi

Salin `backend/.env.example` menjadi `.env` backend dan isi konfigurasi database serta:

```text
OLLAMA_URL=http://localhost:11434/api/chat
OLLAMA_MODEL=qwen3:4b
OLLAMA_TIMEOUT_SECONDS=600
SQL_ECHO=false
AUTO_CREATE_TABLES=false
```

`SQL_ECHO` sebaiknya tetap `false` karena query dapat memuat cerita dan data keluarga. `AUTO_CREATE_TABLES` hanya untuk bootstrap database development baru; mode default tidak membuat koneksi atau tabel saat modul aplikasi diimpor. Database yang sudah ada harus dimigrasikan manual terlebih dahulu.

### Menjalankan backend

```powershell
cd backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

### Endpoint utama

- `POST /extraction-drafts/` membuat draft.
- `POST /extraction-drafts/{draft_id}/extract` menjalankan ekstraksi AI.
- `GET /extraction-drafts/{draft_id}/person-matches` melihat kandidat nama.
- `PUT /extraction-drafts/{draft_id}/person-mapping` menyimpan pemetaan.
- `PUT /extraction-drafts/{draft_id}` mengedit hasil atau melengkapi data.
- `POST /extraction-drafts/{draft_id}/approve` menyimpan data yang disetujui.
- `POST /extraction-drafts/{draft_id}/reject` menolak draft.
- `GET|POST|PUT|DELETE /family-relationships` mengelola relasi selain ibu dan ayah.
- CRUD `/assets` mendukung pemilik, pengelola, dan asal-usul aset.

### Migrasi database

`Base.metadata.create_all()` hanya membuat tabel yang belum ada dan tidak menambahkan kolom ke tabel lama. Karena itu pembuatan tabel otomatis dinonaktifkan secara default. Untuk database MySQL yang sudah ada:

1. Pastikan database yang benar sedang dipilih dan backup dahulu, misalnya dari Command Prompt: `mysqldump -u USER -p DB_NAME > pusako_ai_backup.sql`.
2. Pastikan `persons`, `assets`, dan `extraction_drafts` menggunakan InnoDB serta ID terkait berjenis `INT` signed. Periksa dengan `SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('persons','assets','extraction_drafts');`. Pastikan pula `assets.pengelola_id` tidak memiliki skema/constraint berbeda.
3. Jalankan SQL secara manual satu kali dari Command Prompt: `mysql -u USER -p DB_NAME < backend\migrations\001_add_ai_integration_fields.sql`.
4. Verifikasi kolom baru, foreign key, dan tabel `family_relationships` sebelum menjalankan backend.

Script ini bersifat aditif, tidak memuat `DROP`, dan memeriksa kolom/foreign key aset yang sudah ada. Tabel baru memakai InnoDB, `utf8mb4`, dan collation `utf8mb4_unicode_ci`; tabel lama tidak dikonversi. DDL MySQL dapat melakukan implicit commit; backup tetap diperlukan. Tabel `family_relationships` yang sudah ada tidak diubah oleh `CREATE TABLE IF NOT EXISTS`; verifikasi skemanya secara manual. Migration menargetkan MySQL 8.0.16+ agar `CHECK` ditegakkan; MariaDB belum divalidasi. Jangan jalankan pada database produksi tanpa meninjau skema dan backup yang dapat dipulihkan.

Test MySQL bersifat opt-in dan tidak membuat atau menghapus database. Buat schema kosong khusus secara manual, misalnya `pusako_ai_test`, `pusako_ai_migration_empty_test`, `pusako_ai_migration_existing_data_test`, dan `pusako_ai_migration_partial_test`. Set `TEST_DATABASE_URL`/`MYSQL_TEST_DATABASE` untuk test model/approval; set pasangan `MYSQL_MIGRATION_EMPTY_DATABASE_URL`/`MYSQL_MIGRATION_EMPTY_DATABASE`, `MYSQL_MIGRATION_EXISTING_DATA_DATABASE_URL`/`MYSQL_MIGRATION_EXISTING_DATA_DATABASE`, dan `MYSQL_MIGRATION_PARTIAL_DATABASE_URL`/`MYSQL_MIGRATION_PARTIAL_DATABASE` untuk migration test. Nama pada variabel konfirmasi harus tepat sama dengan nama database pada URL. Integration test membuat tabel di schema `_test` yang dikonfirmasi dan membersihkan hanya record berprefix unik. Migration test membangun skema legacy dan menjalankan migration hanya pada tiga database `_migration_*_test` yang dikonfirmasi. Jangan arahkan variabel tersebut ke database development/production.

### Arah relasi keluarga

`person_1_id` adalah subject/pihak yang dijelaskan oleh `jenis_hubungan`, sedangkan `person_2_id` adalah target. Contoh: untuk menyatakan Rina adalah saudara Siti, kirim Rina sebagai `person_1_id`, Siti sebagai `person_2_id`, dan `jenis_hubungan: "saudara"`. Hubungan generik tetap `belum diverifikasi` saat dibuat; `ibu_id` dan `ayah_id` tetap disimpan pada tabel `persons`.

### Pengujian

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q tests
```

### Batasan validasi AI

AI tidak boleh dianggap sebagai keputusan hukum/adat yang mengikat. Nama, pemilik, pengelola, dan relasi yang belum diketahui tidak diubah menjadi fakta. Jika jenis kelamin Person baru belum diketahui, frontend harus melengkapinya saat menyimpan person mapping. Pengelola aset tidak otomatis menjadi pemilik.
