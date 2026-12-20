import os
import requests

from dotenv import load_dotenv

from app.prompts import SYSTEM_PROMPT
from app.schemas import ExtractionResponse


load_dotenv()

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
).rstrip("/")

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b"
)

OLLAMA_TIMEOUT_SECONDS = float(
    os.getenv("OLLAMA_TIMEOUT_SECONDS", "300")
)


def extract_story(story: str) -> ExtractionResponse:
    """
    Mengirim cerita pengguna ke model Qwen3 melalui Ollama
    dan memvalidasi hasilnya menggunakan ExtractionResponse.
    """

    url = f"{OLLAMA_BASE_URL}/api/chat"

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": story
            }
        ],
       "format": ExtractionResponse.model_json_schema(),
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0,
            "num_predict": 2048
        }
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=OLLAMA_TIMEOUT_SECONDS
        )

        response.raise_for_status()

        result = response.json()
        content = result["message"]["content"]

        if not content:
            raise RuntimeError(
                "Model AI memberikan hasil kosong."
            )

        extracted_data = ExtractionResponse.model_validate_json(
            content
        )

        return extracted_data

    except requests.exceptions.ConnectionError as error:
        raise RuntimeError(
            "Tidak dapat terhubung ke Ollama. "
            "Pastikan Ollama sedang berjalan."
        ) from error

    except requests.exceptions.Timeout as error:
        raise RuntimeError(
            "Waktu pemrosesan AI habis."
        ) from error

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            "Terjadi kesalahan saat menghubungi model AI."
        ) from error

    except (KeyError, ValueError, TypeError) as error:
        raise RuntimeError(
            "Respons model AI tidak sesuai format JSON yang diharapkan."
        ) from error
