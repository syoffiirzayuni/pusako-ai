import os
import requests

from dotenv import load_dotenv

from app.prompts import SYSTEM_PROMPT
from app.schemas import ExtractionResponse


load_dotenv()

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b"
)


def extract_story(story: str) -> ExtractionResponse:
    """
    Mengekstraksi cerita pengguna menggunakan Qwen3:4B.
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
        "options": {
            "temperature": 0
        }
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=300
        )

        response.raise_for_status()

        result = response.json()

        content = result["message"]["content"]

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
            "Waktu pemrosesan AI habis. Silakan coba kembali."
        ) from error

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"Terjadi kesalahan saat menghubungi Ollama: {error}"
        ) from error

    except (KeyError, ValueError) as error:
        raise RuntimeError(
            "Respons dari AI tidak sesuai format yang diharapkan."
        ) from error
