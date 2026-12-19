import pytest

from app.schemas import (
    ExtractionRequest,
    ExtractionResponse,
    Person,
    Asset,
    PusakoAssessment,
)


def test_extraction_request_valid():
    request = ExtractionRequest(
        story="Keluarga saya memiliki sebidang sawah."
    )

    assert request.story == "Keluarga saya memiliki sebidang sawah."


def test_extraction_request_too_short():
    with pytest.raises(ValueError):
        ExtractionRequest(story="Pendek")


def test_person_schema():
    person = Person(
        name="Pak Hasan",
        relationship_to_user="Mamak",
        evidence="Mamak saya bernama Pak Hasan."
    )

    assert person.name == "Pak Hasan"
    assert person.relationship_to_user == "Mamak"


def test_asset_schema():
    asset = Asset(
        name="Sawah",
        origin="Warisan keluarga",
        reported_owner="Keluarga ibu",
        manager="Pak Hasan",
        evidence="Sawah warisan keluarga dikelola Pak Hasan."
    )

    assert asset.name == "Sawah"
    assert asset.origin == "Warisan keluarga"


def test_pusako_assessment_schema():
    assessment = PusakoAssessment(
        classification="belum_dapat_ditentukan",
        reason="Informasi asal-usul harta belum cukup.",
        missing_information=["Asal-usul harta secara lengkap."]
    )

    assert assessment.classification == "belum_dapat_ditentukan"


def test_extraction_response_schema():
    response = ExtractionResponse(
        summary="Keluarga memiliki sebidang sawah.",
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="Informasi belum cukup."
        )
    )

    assert response.summary == "Keluarga memiliki sebidang sawah."
    assert response.pusako_assessment.classification == "belum_dapat_ditentukan"
