
import json
import os

import httpx
from pydantic import ValidationError

from app.schemas.extraction import ExtractionResult


# =====================================
# OLLAMA CONFIGURATION
# =====================================

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434/api/chat"
)
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")
OLLAMA_TIMEOUT_SECONDS = float(
    os.getenv("OLLAMA_TIMEOUT_SECONDS", "600")
)


def normalize_ai_extraction(raw: dict) -> dict:
    """Normalize known fields and retain the untouched AI response."""
    if not isinstance(raw, dict):
        raise ValueError("Hasil AI harus berupa JSON object")

    normalized = dict(raw)
    normalized["ai_response"] = raw

    if "keluarga" not in normalized:
        people = raw.get("people")
        if people is None:
            people = []
        if not isinstance(people, list) or not all(
            isinstance(person, dict) for person in people
        ):
            raise ValueError("Field people harus berupa array object")
        normalized["keluarga"] = [
            {
                "nama": person.get("name"),
                "jenis_kelamin": person.get("jenis_kelamin"),
                "hubungan": person.get("relationship_to_user"),
                "ibu": person.get("ibu"),
                "ayah": person.get("ayah"),
                "evidence": person.get("evidence")
            }
            for person in people
        ]

    if "harta" not in normalized:
        ai_assets = raw.get("assets")
        if ai_assets is None:
            ai_assets = []
        if not isinstance(ai_assets, list) or not all(
            isinstance(asset, dict) for asset in ai_assets
        ):
            raise ValueError("Field assets harus berupa array object")
        normalized["harta"] = [
            {
                "nama_aset": asset.get("name"),
                "jenis_aset": asset.get("jenis_aset"),
                "kategori": asset.get("kategori"),
                "lokasi": asset.get("lokasi"),
                "deskripsi": asset.get("deskripsi"),
                "pemilik": asset.get("reported_owner"),
                "asal_usul": asset.get("origin"),
                "pengelola": asset.get("manager"),
                "evidence": asset.get("evidence")
            }
            for asset in ai_assets
        ]

    normalized.setdefault("summary", raw.get("summary"))
    for field in (
        "relationships",
        "reported_facts",
        "clarification_questions",
        "uncertain_points"
    ):
        value = raw.get(field)
        if value is None:
            normalized[field] = []
        elif not isinstance(value, list):
            raise ValueError(f"Field {field} harus berupa array atau null")
        else:
            normalized[field] = value
    normalized.setdefault(
        "pusako_assessment",
        raw.get("pusako_assessment")
    )

    ExtractionResult.model_validate(normalized)
    return normalized


# =====================================
# EXTRACT FAMILY AND ASSET DATA
# =====================================

async def extract_family_data(cerita: str) -> dict:
    """
    Mengirim cerita pengguna ke Qwen3:4B.

    AI menghasilkan draft ekstraksi keluarga dan harta.
    Tidak ada penyimpanan langsung ke database.
    """

    if not cerita or len(cerita.strip()) < 10:
        raise ValueError("Cerita minimal 10 karakter")

    system_prompt = """
Kamu adalah AI Specialist untuk PUSAKO.AI,
aplikasi pengelolaan silsilah keluarga dan harta pusaka Minangkabau.

Tugasmu adalah mengekstrak seluruh informasi anggota keluarga
dan harta dari cerita pengguna.

ATURAN EKSTRAKSI KELUARGA:

1. Ekstrak SEMUA orang yang disebutkan namanya dalam cerita,
   bukan hanya orang yang sedang bercerita.

2. Orang yang dapat dimasukkan ke dalam keluarga antara lain:
   pengguna, ayah, ibu, anak, saudara, kakek, nenek,
   paman, bibi, dan kerabat lainnya.

3. Setiap orang hanya boleh dimasukkan satu kali.

4. Isi field "hubungan" berdasarkan hubungan orang tersebut
   dengan pengguna yang sedang bercerita.
   Contoh: "Pengguna", "Ibu", "Ayah", "Nenek dari pihak ibu".

5. Field "ibu" dan "ayah" berisi nama ibu dan ayah
   dari anggota keluarga tersebut jika disebutkan secara jelas.
   Jika tidak diketahui, isi null.

6. Jangan menganggap hubungan keluarga yang tidak disebutkan
   secara jelas dalam cerita.

7. Jangan mengarang nama orang.
   Jika seseorang hanya disebut sebagai "nenek" tanpa nama,
   jangan membuat anggota keluarga baru untuk orang tersebut.

8. Jangan menyimpulkan jenis kelamin hanya dari nama.
   Isi hanya jika jenis kelamin disebutkan secara eksplisit.
   Nilai yang diperbolehkan: "Laki-laki", "Perempuan", atau null.

9. Jika seseorang disebutkan namanya tetapi informasi lainnya
   tidak diketahui, tetap masukkan orang tersebut dan isi
   informasi yang tidak diketahui dengan null.

ATURAN EKSTRAKSI HARTA:

1. Ekstrak seluruh aset yang disebutkan dalam cerita.
2. Isi nama_aset dan jenis_aset berdasarkan informasi cerita.
3. Isi kategori, lokasi, deskripsi, dan pemilik hanya jika
   informasi tersebut tersedia atau dinyatakan dengan jelas.
4. Jangan mengasumsikan pengelola aset sebagai pemilik aset.
5. Jika aset diwariskan tetapi nama pewaris atau pemilik
   saat ini tidak jelas, isi pemilik dengan null.
6. Jangan mengarang nama pemilik atau lokasi.

ATURAN UMUM:

- Gunakan hanya informasi dari cerita pengguna.
- Informasi yang tidak diketahui harus null.
- Jika tidak ada anggota keluarga, gunakan array keluarga kosong.
- Jika tidak ada aset, gunakan array harta kosong.
- Jangan memberikan penjelasan di luar JSON.
- Pastikan seluruh JSON valid.

CONTOH:

Jika cerita:
"Nama saya Rina. Ibu saya bernama Siti dan ayah saya
bernama Ahmad. Keluarga kami memiliki sawah di Padang."

Maka hasil keluarga harus mencakup tiga orang:
- Rina sebagai Pengguna.
- Siti sebagai Ibu.
- Ahmad sebagai Ayah.

FORMAT JSON:

{
    "summary": "Ringkasan netral",
    "people": [
        {
            "name": "Nama anggota keluarga",
            "relationship_to_user": null,
            "evidence": null
        }
    ],
    "relationships": [
        {
            "person_1": "Nama",
            "person_2": "Nama",
            "relationship": "saudara",
            "evidence": null
        }
    ],
    "assets": [
        {
            "name": "Nama aset",
            "origin": null,
            "reported_owner": null,
            "manager": null,
            "evidence": null
        }
    ],
    "reported_facts": [],
    "clarification_questions": [],
    "uncertain_points": [],
    "pusako_assessment": {
        "classification": "belum_dapat_ditentukan",
        "reason": null,
        "supporting_information": [],
        "missing_information": [],
        "reference_basis": []
    }
}
"""

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": f"Cerita pengguna:\n{cerita}"
            }
        ],
        "think": False,
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0,
            "num_predict": 2048
        }
    }

    timeout = httpx.Timeout(
        connect=10.0,
        read=OLLAMA_TIMEOUT_SECONDS,
        write=30.0,
        pool=10.0
    )

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                OLLAMA_URL,
                json=payload
            )

            response.raise_for_status()

        result = response.json()
        if not isinstance(result, dict):
            raise ValueError("Respons Ollama harus berupa JSON object")

        message = result.get("message", {})
        if not isinstance(message, dict):
            raise ValueError("Field message pada respons Ollama tidak valid")

        # =====================================
        # VALIDATE OLLAMA RESPONSE
        # =====================================

        response_text = message.get("content")

        if (
            not isinstance(response_text, str)
            or not response_text.strip()
        ):
            raise ValueError(
                "Ollama menghasilkan content kosong. "
                f"Done reason: {result.get('done_reason')}"
            )

        extracted_data = json.loads(response_text)

        extracted_data = normalize_ai_extraction(extracted_data)

        return extracted_data

    except httpx.TimeoutException:
        raise RuntimeError(
            "Ollama mengalami timeout saat memproses cerita"
        )

    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            f"Ollama mengembalikan HTTP error: {error}"
        )

    except httpx.RequestError as error:
        raise RuntimeError(
            f"Gagal menghubungi Ollama: {error}"
        )

    except (
        KeyError,
        json.JSONDecodeError,
        ValidationError,
        ValueError
    ) as error:
        raise RuntimeError(
            f"Hasil ekstraksi AI tidak valid: {error}"
        )
