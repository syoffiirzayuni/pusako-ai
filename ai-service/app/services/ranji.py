import os
import requests

from dotenv import load_dotenv
from pydantic import ValidationError

from app.prompts_ranji import RANJI_SYSTEM_PROMPT
from app.schemas_ranji import RanjiExtractionResponse

load_dotenv()

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
).rstrip("/")

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b"
)


def build_ranji(story: str) -> RanjiExtractionResponse:
    """
    Mengekstraksi cerita keluarga menjadi data ranji
    menggunakan model Qwen3 melalui Ollama.
    """

    url = f"{OLLAMA_BASE_URL}/api/chat"

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": RANJI_SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": story
            }
        ],
        "format": RanjiExtractionResponse.model_json_schema(),
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0,
            "num_predict": 512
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

        if not content:
            raise RuntimeError(
                "Model AI memberikan hasil kosong."
            )

        print("\n=== RAW RANJI RESPONSE ===")
        print(content)
        print("==========================\n")

        return RanjiExtractionResponse.model_validate_json(content)

    
    
    except requests.exceptions.ConnectionError as error:
        raise RuntimeError(
            "Tidak dapat terhubung ke Ollama."
        ) from error

    except requests.exceptions.Timeout as error:
        raise RuntimeError(
            "Waktu pemrosesan AI habis."
        ) from error

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            "Terjadi kesalahan saat menghubungi model AI."
        ) from error

    except ValidationError as error:
        print("\n=== RANJI VALIDATION ERROR ===")
        print(error)
        print("==============================\n")
        raise RuntimeError(
            "Format hasil ekstraksi AI tidak sesuai schema."
        ) from error

    except (KeyError, ValueError, TypeError) as error:
        print("\n=== RANJI RESPONSE ERROR ===")
        print(repr(error))
        print("============================\n")
        raise RuntimeError(
            "Respons model AI tidak sesuai format JSON."
        ) from error

