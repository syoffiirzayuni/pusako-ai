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
├── ai-service/       # Layanan kecerdasan buatan
├── assets/           # Aset visual dan referensi
├── backend/          # Backend dan REST API
├── docs/             # Dokumentasi proyek
├── frontend/         # Antarmuka pengguna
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

Masuk ke direktori frontend:

```bash
cd frontend
```

Instal dependency:

```bash
npm install
```

Jalankan aplikasi:

```bash
npm run dev
```

Buka alamat berikut melalui browser:

```text
http://localhost:5173
```

Untuk membuat build produksi:

```bash
npm run build
```

### C. Menjalankan Backend

**1. Masuk ke direktori backend**

```bash
cd backend
```

**2. Buat virtual environment**

```bash
python -m venv .venv
```

Aktifkan virtual environment pada Windows:

```bash
.venv\Scripts\activate
```

**3. Instal dependency**

Jika tersedia file `requirements.txt`:

```bash
pip install -r requirements.txt
```

**4. Konfigurasi database**

- Jalankan Apache dan MySQL melalui XAMPP.
- Buat database MySQL sesuai nama database yang digunakan aplikasi.
- Sesuaikan konfigurasi koneksi database pada file `.env`.

**5. Jalankan backend**

```bash
uvicorn main:app --reload
```

Perintah tersebut mengasumsikan file utama bernama `main.py` dan objek FastAPI bernama `app`. Sesuaikan dengan struktur kode backend yang sebenarnya.

Dokumentasi API FastAPI dapat diakses melalui:

```text
http://localhost:8000/docs
```

### D. Menjalankan AI Service

**1. Masuk ke direktori AI Service**

```bash
cd ai-service
```

**2. Buat virtual environment**

```bash
python -m venv .venv
```

Aktifkan pada Windows:

```bash
.venv\Scripts\activate
```

**3. Instal dependency**

```bash
pip install -r requirements.txt
```

**4. Jalankan Ollama**

Pastikan Ollama sudah terinstal dan jalankan model Qwen3:4B:

```bash
ollama pull qwen3:4b
```

Jalankan model:

```bash
ollama run qwen3:4b
```

Ollama menyediakan layanan lokal yang secara default dapat diakses melalui:

```text
http://localhost:11434
```

**5. Jalankan AI Service**

Pada terminal AI Service:

```bash
uvicorn main:app --reload --port 8001
```

Perintah ini mengasumsikan entry point `main.py` dengan objek FastAPI bernama `app`. Sesuaikan jika nama file atau objek aplikasinya berbeda.

Dokumentasi API AI Service dapat diakses melalui:

```text
http://localhost:8001/docs
```

## 5. Implementasi Artificial Intelligence (AI)

Pusako.AI mengintegrasikan Artificial Intelligence melalui layanan AI Service yang dibangun menggunakan Python dan FastAPI.

Implementasi AI memanfaatkan **Large Language Model (LLM) Qwen3:4B** yang dijalankan secara lokal menggunakan Ollama.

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

## 6. Tim Pengembang

| Nama | Tanggung Jawab |
|---|---|
| Syoffi | Frontend Developer |
| Gibran | Backend Developer |
| Zahra | AI Engineer |
| Adli | Dokumentasi dan Integrasi |

## 7. Status Pengembangan

Pusako.AI dikembangkan secara kolaboratif melalui integrasi tiga komponen utama, yaitu frontend, backend, dan AI Service.

Proyek ini bertujuan menghadirkan solusi digital berbantuan kecerdasan buatan untuk mendukung literasi, dokumentasi, dan pelestarian warisan budaya Minangkabau.