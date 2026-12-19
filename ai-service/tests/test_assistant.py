import json

import pytest
import requests

from app.schemas_assistant import AssistantRequest
from app.services import assistant
from app.services.assistant import AssistantError, answer_literacy_question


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


def _chunk():
    return {
        "chunk_id": "T1-02:source:00003",
        "text": "Pusako tinggi dijelaskan sebagai harta yang diwariskan turun-temurun.",
        "metadata": {
            "source_code": "T1-02",
            "source_filename": "T1-02_Cindy_Aoslavia_2021.pdf",
            "page_number": 2,
            "chunk_index": 3,
        },
        "distance": 0.2,
    }


def _model_response(
    *,
    answer="Referensi menjelaskan pusako tinggi sebagai harta yang diwariskan turun-temurun.",
    needs_clarification=False,
    clarifying_questions=None,
    insufficient_context=False,
    source_evidence=None,
):
    response = {
        "answer": answer,
        "needs_clarification": needs_clarification,
        "clarifying_questions": clarifying_questions or [],
        "insufficient_context": insufficient_context,
    }
    if source_evidence is not None:
        response["source_evidence"] = source_evidence
    return response


def _mock_model(monkeypatch, response_data=None, exception=None):
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs["json"], kwargs["timeout"]))
        if exception:
            raise exception
        return FakeResponse({
            "message": {
                "content": json.dumps(response_data, ensure_ascii=False),
            }
        })

    monkeypatch.setattr(assistant.requests, "post", post)
    return calls


def test_answers_relevant_question_and_returns_retrieved_source(monkeypatch):
    monkeypatch.setattr(
        assistant,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_chunk()],
    )
    calls = _mock_model(monkeypatch, _model_response())

    result = answer_literacy_question("Apa yang dimaksud pusako tinggi?")

    assert result.needs_clarification is False
    assert result.insufficient_context is False
    assert len(result.sources) == 1
    assert result.sources[0].source_code == "T1-02"
    assert result.sources[0].source_filename == "T1-02_Cindy_Aoslavia_2021.pdf"
    assert result.sources[0].page_number == 2
    assert result.sources[0].chunk_id == "T1-02:source:00003"
    assert result.sources[0].supporting_quote == _chunk()["text"]
    assert "source_evidence" not in calls[0][1]["format"]["properties"]
    model_context = calls[0][1]["messages"][1]["content"]
    assert '"chunk_id"' not in model_context
    assert '"page_number"' not in model_context
    assert calls[0][0].endswith("/api/chat")


def test_no_retrieved_references_are_acknowledged(monkeypatch):
    monkeypatch.setattr(
        assistant,
        "retrieve_relevant_chunks",
        lambda query, top_k: [],
    )
    _mock_model(
        monkeypatch,
        _model_response(
            answer="Jawaban model yang tidak boleh digunakan.",
            insufficient_context=False,
        ),
    )

    result = answer_literacy_question("Bagaimana aturan harta ini?")

    assert result.insufficient_context is True
    assert result.sources == []
    assert "belum cukup" in result.answer
    assert result.needs_clarification is False


def test_unclear_question_returns_clarification(monkeypatch):
    monkeypatch.setattr(
        assistant,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_chunk()],
    )
    _mock_model(
        monkeypatch,
        _model_response(
            answer="Mohon jelaskan istilah yang dimaksud.",
            needs_clarification=True,
            clarifying_questions=["Istilah atau praktik yang mana yang ingin Anda tanyakan?"],
            insufficient_context=True,
        ),
    )

    result = answer_literacy_question("Bagaimana dengan itu?")

    assert result.needs_clarification is True
    assert result.clarifying_questions == [
        "Istilah atau praktik yang mana yang ingin Anda tanyakan?"
    ]
    assert result.sources == []


def test_invalid_model_source_id_is_ignored_and_sources_come_from_retrieval(
    monkeypatch,
):
    monkeypatch.setattr(
        assistant,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_chunk()],
    )
    payload = _model_response(source_evidence=[{
        "chunk_id": "not-returned-by-retrieval",
        "quote": "Kutipan yang tidak didukung.",
    }])
    _mock_model(monkeypatch, payload)

    result = answer_literacy_question("Apa yang dimaksud pusako tinggi?")

    assert result.insufficient_context is False
    assert len(result.sources) == 1
    assert result.sources[0].chunk_id == _chunk()["chunk_id"]
    assert result.sources[0].source_filename == _chunk()["metadata"]["source_filename"]


@pytest.mark.parametrize(
    "answer",
    [
        "Menurut REG-99, pusako tinggi diwariskan.",
        "Menurut laporan.pdf, pusako tinggi diwariskan.",
        "Pembahasan ada di halaman 99.",
    ],
)
def test_unverified_source_reference_in_answer_is_not_returned(
    monkeypatch,
    answer,
):
    monkeypatch.setattr(
        assistant,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_chunk()],
    )
    _mock_model(
        monkeypatch,
        _model_response(answer=answer),
    )

    result = answer_literacy_question("Apa yang dimaksud pusako tinggi?")

    assert result.insufficient_context is True
    assert result.sources == []
    assert "REG-99" not in result.answer
    assert "tidak dapat diverifikasi" in result.answer


def test_model_connection_failure_is_reported(monkeypatch):
    monkeypatch.setattr(
        assistant,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_chunk()],
    )
    _mock_model(
        monkeypatch,
        exception=requests.exceptions.ConnectionError("offline"),
    )

    with pytest.raises(AssistantError, match="Pastikan Ollama sedang berjalan"):
        answer_literacy_question("Apa yang dimaksud pusako tinggi?")


def test_invalid_model_response_is_reported(monkeypatch):
    monkeypatch.setattr(
        assistant,
        "retrieve_relevant_chunks",
        lambda query, top_k: [_chunk()],
    )
    _mock_model(monkeypatch, {"answer": 123})

    with pytest.raises(AssistantError, match="tidak sesuai schema JSON"):
        answer_literacy_question("Apa yang dimaksud pusako tinggi?")


def test_endpoint_is_registered_and_legacy_routes_remain():
    from app.main import app

    paths = {route.path for route in app.routes}
    assert "/api/v1/assistant" in paths
    assert "/api/v1/extraction" in paths
    assert "/api/v1/ranji" in paths
    assert "/api/v1/classification" in paths
    assert AssistantRequest(question="Apa itu pusako?")


def test_assistant_endpoint_returns_response(monkeypatch):
    from fastapi.testclient import TestClient

    from app import main
    from app.schemas_assistant import AssistantResponse

    expected = AssistantResponse(
        answer="Penjelasan berdasarkan referensi.",
        needs_clarification=False,
        insufficient_context=True,
    )
    monkeypatch.setattr(
        main,
        "answer_literacy_question",
        lambda question: expected,
    )

    response = TestClient(main.app).post(
        "/api/v1/assistant",
        json={"question": "Apa itu pusako?"},
    )

    assert response.status_code == 200
    assert response.json()["answer"] == expected.answer
    assert response.json()["sources"] == []

    invalid_response = TestClient(main.app).post(
        "/api/v1/assistant",
        json={"question": "   "},
    )
    assert invalid_response.status_code == 422
