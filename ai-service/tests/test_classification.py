import json
from types import SimpleNamespace

import pytest
import requests

from app.schemas_classification import ClassificationRequest
from app.services import classification
from app.services.classification import (
    ClassificationError,
    classify_asset,
)


class FakeResponse:
    def __init__(self, content, status_code=200):
        self.content = content
        self.status_code = status_code
        self.ok = 200 <= status_code < 400
        self.text = content if isinstance(content, str) else json.dumps(content)

    def raise_for_status(self):
        if not self.ok:
            raise requests.exceptions.HTTPError(
                f"HTTP {self.status_code}",
                response=self,
            )

    def json(self):
        if isinstance(self.content, str):
            return json.loads(self.content)
        return self.content


def _retrieved_chunk(
    text="REFERENSI: riwayat aset dan garis keluarga dijelaskan dalam sumber.",
    source_code="T1-01",
    source_filename="T1-01_reference.pdf",
    chunk_id="T1-01:reference:00001",
    page_number=2,
):
    return {
        "chunk_id": chunk_id,
        "text": text,
        "metadata": {
            "source_code": source_code,
            "source_filename": source_filename,
            "page_number": page_number,
            "chunk_index": 1,
        },
        "distance": 0.1,
    }


def _model_result(
    classification_value,
    *,
    source_quote="riwayat aset dan garis keluarga dijelaskan dalam sumber.",
    user_quote="Aset ini diwariskan melalui garis ibu.",
    unknown_conditions=None,
    unfulfilled_conditions=None,
    insufficient_evidence=False,
):
    condition = {
        "condition": "Kondisi yang tercantum dalam referensi.",
        "explanation": "Status dibandingkan dengan kutipan cerita.",
        "user_evidence": [user_quote],
        "source_evidence": [{
            "chunk_id": "T1-01:reference:00001",
            "quote": source_quote,
        }],
    }
    return {
        "classification": classification_value,
        "summary": "Ringkasan berbasis fakta dan kutipan yang tersedia.",
        "fulfilled_conditions": [condition] if classification_value != "belum_dapat_ditentukan" else [],
        "unfulfilled_conditions": unfulfilled_conditions or [],
        "unknown_conditions": unknown_conditions or [],
        "reasoning": "Alasan dibatasi pada kutipan yang dapat diverifikasi.",
        "clarification_questions": [],
        "insufficient_evidence": insufficient_evidence,
    }


@pytest.fixture(autouse=True)
def mock_existing_extraction(monkeypatch):
    def extract(story):
        return SimpleNamespace(
            assets=[],
            reported_facts=[
                SimpleNamespace(
                    category="asset",
                    statement=story,
                    evidence=story,
                )
            ],
            clarification_questions=[],
        )

    monkeypatch.setattr(classification, "extract_story", extract)


def _mock_model(monkeypatch, model_result):
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs["json"], kwargs["timeout"]))
        return FakeResponse({
            "message": {
                "content": json.dumps(model_result, ensure_ascii=False),
            }
        })

    monkeypatch.setattr(classification.requests, "post", post)
    return calls


def test_classifies_pusako_tinggi_with_verified_user_and_source_quotes(monkeypatch):
    story = "Aset ini diwariskan melalui garis ibu."
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_retrieved_chunk()],
    )
    calls = _mock_model(
        monkeypatch,
        _model_result("pusako_tinggi"),
    )

    result = classify_asset(story)

    assert result.classification == "pusako_tinggi"
    assert result.insufficient_evidence is False
    assert result.sources[0].chunk_id == "T1-01:reference:00001"
    assert result.sources[0].page_number == 2
    assert result.sources[0].source_filename == "T1-01_reference.pdf"
    assert calls[0][0].endswith("/api/chat")
    assert "Bukan studi lapangan" in result.sources[0].scope_limitation


def test_classifies_pusako_randah_with_verified_evidence(monkeypatch):
    story = "Aset ini diwariskan melalui garis ibu."
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_retrieved_chunk()],
    )
    _mock_model(monkeypatch, _model_result("pusako_randah"))

    result = classify_asset(story)

    assert result.classification == "pusako_randah"
    assert result.sources


def test_incomplete_information_remains_undetermined_and_requests_clarification(
    monkeypatch,
):
    story = "Keluarga kami mengelola sebidang sawah."
    unknown = {
        "condition": "Riwayat asal-usul aset.",
        "explanation": "Cerita belum menyebut asal-usul.",
        "user_evidence": [],
        "source_evidence": [{
            "chunk_id": "T1-01:reference:00001",
            "quote": "riwayat aset dan garis keluarga dijelaskan dalam sumber.",
        }],
    }
    result_payload = _model_result(
        "belum_dapat_ditentukan",
        user_quote=story,
        unknown_conditions=[unknown],
        insufficient_evidence=True,
    )
    result_payload["clarification_questions"] = [{
        "question": "Bagaimana asal-usul aset tersebut?",
        "reason": "Informasi belum disampaikan.",
    }]
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_retrieved_chunk()],
    )
    _mock_model(monkeypatch, result_payload)

    result = classify_asset(story)

    assert result.classification == "belum_dapat_ditentukan"
    assert result.insufficient_evidence is True
    assert result.unknown_conditions
    assert result.clarification_questions[0].question == "Bagaimana asal-usul aset tersebut?"


def test_contradictory_facts_force_undetermined_even_if_model_claims_category(
    monkeypatch,
):
    story = (
        "Aset ini diwariskan melalui garis ibu. "
        "Aset ini dibeli sendiri oleh ayah."
    )
    unknown = {
        "condition": "Asal-usul aset yang konsisten.",
        "explanation": "Cerita memuat dua keterangan yang berbeda.",
        "user_evidence": [
            "Aset ini diwariskan melalui garis ibu.",
            "Aset ini dibeli sendiri oleh ayah.",
        ],
        "source_evidence": [{
            "chunk_id": "T1-01:reference:00001",
            "quote": "riwayat aset dan garis keluarga dijelaskan dalam sumber.",
        }],
    }
    payload = _model_result(
        "pusako_tinggi",
        user_quote="Aset ini diwariskan melalui garis ibu.",
        unknown_conditions=[unknown],
    )
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_retrieved_chunk()],
    )
    _mock_model(monkeypatch, payload)

    result = classify_asset(story)

    assert result.classification == "belum_dapat_ditentukan"
    assert result.insufficient_evidence is True
    assert result.unknown_conditions


def test_empty_retrieval_returns_undetermined_without_calling_model(monkeypatch):
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [],
    )

    def unexpected_post(*args, **kwargs):
        pytest.fail("Ollama should not be called without retrieved references.")

    monkeypatch.setattr(classification.requests, "post", unexpected_post)

    result = classify_asset("Cerita aset keluarga yang cukup panjang.")

    assert result.classification == "belum_dapat_ditentukan"
    assert result.sources == []
    assert result.insufficient_evidence is True
    assert result.asset_facts
    assert result.clarification_questions


def test_existing_extraction_failure_is_reported(monkeypatch):
    def fail_extraction(story):
        raise RuntimeError("Ollama timeout")

    monkeypatch.setattr(
        classification,
        "extract_story",
        fail_extraction,
    )

    with pytest.raises(ClassificationError, match="Gagal mengekstrak fakta"):
        classify_asset("Cerita aset keluarga yang cukup panjang.")


def test_ai1_facts_without_matching_user_evidence_are_rejected(monkeypatch):
    story = "Keluarga mengelola aset pusako."
    monkeypatch.setattr(
        classification,
        "extract_story",
        lambda value: SimpleNamespace(
            assets=[
                SimpleNamespace(
                    name="rumah",
                    origin=None,
                    reported_owner=None,
                    manager=None,
                    evidence="Keluarga mengelola aset pusako.",
                )
            ],
            reported_facts=[],
            clarification_questions=[],
        ),
    )

    with pytest.raises(ClassificationError, match="not supported"):
        classify_asset(story)


def test_irrelevant_retrieval_does_not_authorize_classification(monkeypatch):
    story = "Keluarga kami memiliki sawah dan rumah."
    irrelevant = _retrieved_chunk(
        text="REFERENSI: pembahasan mengenai topik yang tidak berhubungan.",
    )
    payload = _model_result(
        "belum_dapat_ditentukan",
        user_quote=story,
        insufficient_evidence=True,
    )
    payload["fulfilled_conditions"] = []
    payload["clarification_questions"] = [{
        "question": "Dapatkah Anda menjelaskan asal-usul aset?",
        "reason": "Referensi yang ditemukan tidak relevan.",
    }]
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [irrelevant],
    )
    _mock_model(monkeypatch, payload)

    result = classify_asset(story)

    assert result.classification == "belum_dapat_ditentukan"
    assert result.insufficient_evidence is True
    assert result.sources == []


def test_classification_without_cited_conditions_is_downgraded(monkeypatch):
    story = "Aset ini diwariskan melalui garis ibu."
    payload = _model_result("pusako_tinggi")
    payload["fulfilled_conditions"] = []
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_retrieved_chunk()],
    )
    _mock_model(monkeypatch, payload)

    result = classify_asset(story)

    assert result.classification == "belum_dapat_ditentukan"
    assert result.insufficient_evidence is True
    assert result.sources == []
    assert result.clarification_questions


def test_invalid_model_json_is_reported(monkeypatch):
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_retrieved_chunk()],
    )
    monkeypatch.setattr(
        classification.requests,
        "post",
        lambda *args, **kwargs: FakeResponse(
            {"message": {"content": "{not-json"}},
        ),
    )

    with pytest.raises(ClassificationError, match="tidak sesuai schema JSON"):
        classify_asset("Aset ini diwariskan melalui garis ibu.")


def test_model_cannot_cite_invented_source_quote(monkeypatch):
    payload = _model_result(
        "pusako_tinggi",
        source_quote="Kutipan yang tidak ada dalam hasil retrieval.",
    )
    monkeypatch.setattr(
        classification,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_retrieved_chunk()],
    )
    _mock_model(monkeypatch, payload)

    with pytest.raises(ClassificationError, match="does not match"):
        classify_asset("Aset ini diwariskan melalui garis ibu.")


def test_endpoint_is_added_without_removing_existing_routes():
    from app.main import app

    paths = {route.path for route in app.routes}

    assert "/api/v1/extraction" in paths
    assert "/api/v1/ranji" in paths
    assert "/api/v1/classification" in paths
    assert ClassificationRequest(story="Cerita aset keluarga yang cukup panjang.")
