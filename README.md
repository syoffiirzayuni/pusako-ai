# Pusako.AI
### Merawat Cerita, Menjaga Warisan

## 1. Deskripsi Produk

**Pusako.AI** adalah platform digital berbantuan Artificial Intelligence (AI) yang dikembangkan untuk membantu masyarakat mengenal, memahami, mendokumentasikan, dan melestarikan warisan budaya Minangkabau.

Pusako.AI menjadi ruang literasi budaya yang membantu keluarga dan masyarakat Minangkabau mendokumentasikan silsilah keluarga, memahami asal-usul harta pusaka, mempelajari istilah adat, serta mempersiapkan musyawarah kaum.

### Fitur Utama

- **Susun Ranji:** Membantu mendokumentasikan silsilah keluarga Minangkabau melalui cerita dan informasi keluarga.
- **Harato Saya:** Membantu mencatat dan memahami informasi harta pusaka.
- **Ruang Musyawarah:** Mendukung persiapan diskusi dan musyawarah kaum.
- **Kamus Adat:** Menyediakan informasi mengenai istilah dan pengetahuan adat Minangkabau.
- **Arsip:** Menyimpan dokumentasi dan catatan warisan keluarga.
- **AI Service:** Membantu mengekstraksi informasi dari cerita pengguna menjadi data yang lebih terstruktur.

## 2. Teknologi dan Tools

### A. Frontend Technologies

| No. | Teknologi | Fungsi |
|---|---|---|
| 1 | React.js | Membangun antarmuka pengguna. |
| 2 | Vite | Build tool dan development server. |
| 3 | Tailwind CSS | Mengatur tampilan dan styling aplikasi. |
| 4 | React Router | Mengatur navigasi antarhalaman. |
| 5 | Lucide React | Menyediakan ikon antarmuka. |

### B. Backend Technologies

| No. | Teknologi | Fungsi |
|---|---|---|
| 1 | Python 3.13 | Bahasa pemrograman backend. |
| 2 | FastAPI | Framework untuk membangun REST API. |
| 3 | Uvicorn | ASGI server untuk menjalankan aplikasi FastAPI. |
| 4 | SQLAlchemy 2.1 | ORM untuk mengelola interaksi database. |
| 5 | Pydantic 2 | Validasi dan serialisasi data. |
| 6 | MySQL | Sistem manajemen database relasional. |
| 7 | PyMySQL | Driver untuk menghubungkan Python dengan MySQL. |
| 8 | XAMPP | Lingkungan lokal untuk menjalankan MySQL. |

### C. AI Service Technologies

| No. | Teknologi | Fungsi |
|---|---|---|
| 1 | Python 3.13.7 | Bahasa pemrograman AI Service. |
| 2 | FastAPI | Membangun REST API untuk layanan AI. |
| 3 | Qwen3:4B | Large Language Model (LLM) untuk mengekstraksi informasi dari cerita pengguna. |
| 4 | Ollama | Menjalankan model Qwen3:4B secara lokal. |
| 5 | Pydantic 2 | Membuat skema data dan memvalidasi hasil ekstraksi dalam format JSON. |
| 6 | Requests | Mengirim HTTP request dari AI Service ke Ollama API. |
| 7 | Uvicorn | Menjalankan aplikasi FastAPI sebagai server. |
| 8 | python-dotenv | Membaca konfigurasi dari file `.env`. |
| 9 | Unittest | Menguji fungsi dan hasil ekstraksi AI Service. |

### D. Development Tools

- **Visual Studio Code:** Code editor untuk pengembangan aplikasi.
- **Git:** Version control untuk mengelola perubahan kode.
- **GitHub:** Platform kolaborasi dan penyimpanan repository.

## 3. Struktur Folder

```text
pusako-ai/
├── frontend/   # Antarmuka pengguna dan pekerjaan frontend
├── backend/    # Backend dan REST API
├── ai-service/ # Layanan kecerdasan buatan
├── docs/       # Dokumentasi proyek dan integrasi
├── assets/     # Aset visual dan referensi bersama
├── .gitignore
└── README.md
```

## 4. Instalasi dan Konfigurasi

### A. Persyaratan Sistem

Pastikan perangkat telah memiliki:

- Node.js dan npm
- Python 3.13 atau versi yang sesuai dengan masing-masing service
- MySQL dan XAMPP
- Ollama
- Git
- Visual Studio Code

### B. Menjalankan Frontend

Masuk ke direktori frontend, instal dependency, lalu jalankan aplikasi:

```bash
cd frontend
npm install
npm run dev
```

Buka `http://localhost:5173` melalui browser. Untuk membuat build produksi:

```bash
npm run build
```

### C. Menjalankan Backend

#### Arsitektur integrasi

- FastAPI menerima cerita melalui `POST /extraction-drafts/`.
- `POST /extraction-drafts/{draft_id}/extract` memanggil Ollama/Qwen3 menggunakan konfigurasi environment.
- Respons AI dinormalisasi oleh `app/services/ollama.py`, tetapi respons asli dan seluruh evidence/fakta ketidakpastian tetap disimpan pada `hasil_ekstraksi`.
- Frontend/backend menyimpan keputusan pemetaan Person pada `pemetaan_person`.
- Approval hanya menulis Person, relasi keluarga, dan Asset setelah pengguna menyetujui draft dalam satu transaksi database.

#### Konfigurasi

Salin `backend/.env.example` menjadi file `.env` di direktori backend dan isi konfigurasi database serta:

```text
OLLAMA_URL=http://localhost:11434/api/chat
OLLAMA_MODEL=qwen3:4b
OLLAMA_TIMEOUT_SECONDS=600
SQL_ECHO=false
AUTO_CREATE_TABLES=false
```

`SQL_ECHO` sebaiknya tetap `false` karena query dapat memuat cerita dan data keluarga. `AUTO_CREATE_TABLES` hanya untuk bootstrap database development baru; mode default tidak membuat koneksi atau tabel saat modul aplikasi diimpor. Database yang sudah ada harus dimigrasikan manual terlebih dahulu.

Jalankan backend dari direktori proyek:

```powershell
cd backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Dokumentasi API FastAPI tersedia di `http://localhost:8000/docs`.

#### Endpoint utama

- `POST /extraction-drafts/` membuat draft.
- `POST /extraction-drafts/{draft_id}/extract` menjalankan ekstraksi AI.
- `GET /extraction-drafts/{draft_id}/person-matches` melihat kandidat nama.
- `PUT /extraction-drafts/{draft_id}/person-mapping` menyimpan pemetaan.
- `PUT /extraction-drafts/{draft_id}` mengedit hasil atau melengkapi data.
- `POST /extraction-drafts/{draft_id}/approve` menyimpan data yang disetujui.
- `POST /extraction-drafts/{draft_id}/reject` menolak draft.
- `GET|POST|PUT|DELETE /family-relationships` mengelola relasi selain ibu dan ayah.
- CRUD `/assets` mendukung pemilik, pengelola, dan asal-usul aset.

#### Migrasi database

`Base.metadata.create_all()` hanya membuat tabel yang belum ada dan tidak menambahkan kolom ke tabel lama. Karena itu pembuatan tabel otomatis dinonaktifkan secara default. Untuk database MySQL yang sudah ada:

1. Pastikan database yang benar sedang dipilih dan backup dahulu, misalnya dari Command Prompt: `mysqldump -u USER -p DB_NAME > pusako_ai_backup.sql`.
2. Pastikan `persons`, `assets`, dan `extraction_drafts` menggunakan InnoDB serta ID terkait berjenis `INT` signed. Periksa dengan `SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('persons','assets','extraction_drafts');`. Pastikan pula `assets.pengelola_id` tidak memiliki skema/constraint berbeda.
3. Jalankan SQL secara manual satu kali dari Command Prompt: `mysql -u USER -p DB_NAME < backend\migrations\001_add_ai_integration_fields.sql`.
4. Verifikasi kolom baru, foreign key, dan tabel `family_relationships` sebelum menjalankan backend.

Script ini bersifat aditif, tidak memuat `DROP`, dan memeriksa kolom/foreign key aset yang sudah ada. Tabel baru memakai InnoDB, `utf8mb4`, dan collation `utf8mb4_unicode_ci`; tabel lama tidak dikonversi. DDL MySQL dapat melakukan implicit commit; backup tetap diperlukan. Tabel `family_relationships` yang sudah ada tidak diubah oleh `CREATE TABLE IF NOT EXISTS`; verifikasi skemanya secara manual. Migration menargetkan MySQL 8.0.16+ agar `CHECK` ditegakkan; MariaDB belum divalidasi. Jangan jalankan pada database produksi tanpa meninjau skema dan backup yang dapat dipulihkan.

Test MySQL bersifat opt-in dan tidak membuat atau menghapus database. Buat schema kosong khusus secara manual, misalnya `pusako_ai_test`, `pusako_ai_migration_empty_test`, `pusako_ai_migration_existing_data_test`, dan `pusako_ai_migration_partial_test`. Set `TEST_DATABASE_URL`/`MYSQL_TEST_DATABASE` untuk test model/approval; set pasangan `MYSQL_MIGRATION_EMPTY_DATABASE_URL`/`MYSQL_MIGRATION_EMPTY_DATABASE`, `MYSQL_MIGRATION_EXISTING_DATA_DATABASE_URL`/`MYSQL_MIGRATION_EXISTING_DATA_DATABASE`, dan `MYSQL_MIGRATION_PARTIAL_DATABASE_URL`/`MYSQL_MIGRATION_PARTIAL_DATABASE` untuk migration test. Nama pada variabel konfirmasi harus tepat sama dengan nama database pada URL. Integration test membuat tabel di schema `_test` yang dikonfirmasi dan membersihkan hanya record berprefix unik. Migration test membangun skema legacy dan menjalankan migration hanya pada tiga database `_migration_*_test` yang dikonfirmasi. Jangan arahkan variabel tersebut ke database development/production.

#### Arah relasi keluarga

`person_1_id` adalah subject/pihak yang dijelaskan oleh `jenis_hubungan`, sedangkan `person_2_id` adalah target. Contoh: untuk menyatakan Rina adalah saudara Siti, kirim Rina sebagai `person_1_id`, Siti sebagai `person_2_id`, dan `jenis_hubungan: "saudara"`. Hubungan generik tetap `belum diverifikasi` saat dibuat; `ibu_id` dan `ayah_id` tetap disimpan pada tabel `persons`.

#### Pengujian backend

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q tests
```

### D. Menjalankan AI Service

Masuk ke direktori AI Service, buat dan aktifkan virtual environment, lalu instal dependency:

```bash
cd ai-service
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Pastikan Ollama sudah terinstal. Unduh dan jalankan model Qwen3:4B:

```bash
ollama pull qwen3:4b
ollama run qwen3:4b
```

Ollama menyediakan layanan lokal yang secara default dapat diakses melalui `http://localhost:11434`. Jalankan AI Service pada terminal terpisah:

```bash
uvicorn main:app --reload --port 8001
```

Perintah ini mengasumsikan entry point `main.py` dengan objek FastAPI bernama `app`. Sesuaikan jika nama file atau objek aplikasinya berbeda. Dokumentasi API AI Service tersedia di `http://localhost:8001/docs`.

## 5. Implementasi Artificial Intelligence (AI)

Pusako.AI mengintegrasikan Artificial Intelligence melalui layanan AI Service yang dibangun menggunakan Python dan FastAPI. Implementasi AI memanfaatkan **Large Language Model (LLM) Qwen3:4B** yang dijalankan secara lokal menggunakan Ollama.

### Teknologi dan Metode Implementasi

1. **Large Language Model (LLM):** Qwen3:4B digunakan untuk memproses cerita atau informasi yang diberikan pengguna.
2. **Local Model Execution:** Ollama digunakan untuk menjalankan model AI secara lokal.
3. **Information Extraction:** AI digunakan untuk mengekstraksi informasi penting dari cerita pengguna.
4. **Structured Data Validation:** Pydantic digunakan untuk memvalidasi hasil ekstraksi dan menyusunnya ke dalam format JSON.
5. **REST API:** FastAPI menyediakan endpoint agar layanan AI dapat berkomunikasi dengan komponen aplikasi lainnya.

### Alur Kerja AI

1. Pengguna memasukkan cerita atau informasi keluarga melalui aplikasi.
2. Backend meneruskan permintaan ke AI Service.
3. AI Service memproses informasi menggunakan model Qwen3:4B melalui Ollama.
4. Model menghasilkan informasi berdasarkan proses ekstraksi yang diterapkan.
5. Hasil ekstraksi divalidasi menggunakan Pydantic dalam format JSON.
6. Hasil pemrosesan dikirim kembali melalui API untuk digunakan oleh aplikasi.

### Batasan validasi AI

AI tidak boleh dianggap sebagai keputusan hukum/adat yang mengikat. Nama, pemilik, pengelola, dan relasi yang belum diketahui tidak diubah menjadi fakta. Jika jenis kelamin Person baru belum diketahui, frontend harus melengkapinya saat menyimpan person mapping. Pengelola aset tidak otomatis menjadi pemilik.

## 6. Rencana Teknologi

Teknologi pada tabel di atas mencerminkan stack yang digunakan atau direncanakan untuk masing-masing komponen. Penyesuaian lanjutan dapat disepakati selama pengembangan dan hackathon.

- **Frontend:** JavaScript atau TypeScript dengan React dan Vite.
- **Backend:** Python dengan FastAPI dan MySQL.
- **AI Service:** Python dengan FastAPI, Ollama, dan Qwen3:4B.
- **Kolaborasi dan dokumentasi:** GitHub dan Markdown.

## 7. Tim Pengembang dan Pembagian Tugas

| Nama | Tanggung Jawab |
|---|---|
| Syoffi | Frontend Developer — antarmuka dan pengalaman pengguna di `frontend/`. |
| Gibran | Backend Developer — backend dan REST API di `backend/`. |
| Zahra | AI Engineer — layanan AI di `ai-service/`. |
| Adli | Dokumentasi dan Integrasi — dokumentasi serta integrasi melalui `docs/`. |
| Bersama | Aset visual dan referensi proyek di `assets/`. |

## 8. Status Pengembangan

Pusako.AI dikembangkan secara kolaboratif melalui integrasi tiga komponen utama, yaitu frontend, backend, dan AI Service. Proyek ini bertujuan menghadirkan solusi digital berbantuan kecerdasan buatan untuk mendukung literasi, dokumentasi, dan pelestarian warisan budaya Minangkabau.
