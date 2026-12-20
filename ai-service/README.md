
# PUSAKO.AI - AI Service

AI Service untuk mengekstraksi cerita pengguna mengenai
keluarga dan informasi harta pusako Minangkabau.

## Teknologi
- Python
- FastAPI
- Ollama
- Qwen3:4B
- Pydantic

## Persiapan

1. Install Python.
2. Install Ollama.
3. Download model:

   ollama pull qwen3:4b

4. Buat virtual environment:

   python -m venv .venv

5. Aktifkan virtual environment:

   Windows PowerShell:
   .venv\Scripts\Activate.ps1

6. Install dependencies:

   pip install -r requirements.txt

7. Buat file .env berdasarkan .env.example.

## Menjalankan AI Service

Pastikan Ollama aktif, kemudian jalankan:

python -m uvicorn app.main:app --host 0.0.0.0 --port 8081 --reload

## Dokumentasi API

Swagger:
http://127.0.0.1:8081/docs

Health check:
GET http://127.0.0.1:8081/health

Ekstraksi cerita:
POST http://127.0.0.1:8081/api/v1/extraction

Penyusunan Ranji:
POST http://127.0.0.1:8081/api/v1/ranji

Backend memanggil endpoint Ranji tersebut untuk memproses cerita melalui
Ollama. Atur `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, dan
`OLLAMA_TIMEOUT_SECONDS` pada `.env` AI Service; atur `AI_SERVICE_URL` dan
`AI_SERVICE_TIMEOUT_SECONDS` pada `.env` backend.

## Ekstraksi Referensi untuk Knowledge Base

Pipeline ini membaca setiap PDF dan DOCX di `knowledge_base/reference/`
secara terpisah, lalu menyimpan satu berkas JSON per sumber di
`knowledge_base/processed/`. File referensi asli tidak diubah.

Jalankan dari folder `ai-service`:

```powershell
python -m app.services.document_text_extraction
```

Setiap halaman PDF menghasilkan record dengan `source_filename`,
`file_type`, `page_number`, dan `text`. Paragraf dan baris tabel DOCX
disimpan sebagai record terurut; halaman kosong atau tanpa teks diberi
status `empty`. Kegagalan satu file dicatat dalam JSON file itu dan tidak
menghentikan pemrosesan file lain.

## Chunking Referensi untuk Knowledge Base

Chunking membaca setiap JSON dari `knowledge_base/processed/` dan menyimpan
satu JSON per dokumen di `knowledge_base/chunks/`. Berkas hasil ekstraksi
tidak diubah. Jalankan dari folder `ai-service`:

```powershell
python -m app.services.chunking
```

Default-nya chunk berukuran hingga 1.000 karakter dengan overlap 150 karakter.
Nilai tersebut dapat diubah menggunakan `--chunk-size` dan `--chunk-overlap`.
Chunk PDF tetap berada pada halaman asal; chunk DOCX tetap ditautkan ke jenis
dan indeks blok asal. Dokumen tanpa kode referensi pada nama berkas, seperti
dokumen sintesis, memiliki `source_code: null` dan tetap dapat dilacak melalui
`source_filename`.

## Embedding Referensi untuk Knowledge Base

Pipeline embedding membaca JSON dari `knowledge_base/chunks/` dan menyimpan
satu JSON per dokumen di `knowledge_base/embeddings/`. Pastikan Ollama berjalan
dan model tersedia:

```powershell
ollama pull embeddinggemma
python -m app.services.embedding
```

Atur `OLLAMA_BASE_URL` dan `EMBEDDING_MODEL` pada `.env` berdasarkan
`.env.example`. `OLLAMA_MODEL` tetap digunakan untuk generasi AI dan tidak
diubah oleh pipeline ini. Batch default berisi 16 chunk dan dapat diubah
dengan `--batch-size`. API dipanggil dengan `truncate: false`, sehingga input
yang melampaui context model menghasilkan error, bukan dipotong diam-diam.

Untuk embedding dokumen, pipeline menggunakan format instruksi resmi
EmbeddingGemma `title: none | text: <teks chunk>` karena chunk tidak memiliki
judul terpisah. Ukuran vektor diambil dari respons Ollama dan divalidasi antar
batch/dokumen. Output mempertahankan teks serta metadata chunk dan menambahkan
`embedding_model`, `embedding_dimensions`, `total_chunks`, dan `created_at`.

## Contoh Request

{
  "story": "Keluarga saya memiliki sebidang sawah warisan nenek."
}

## Pengujian

Jalankan:

python -m pytest -v
