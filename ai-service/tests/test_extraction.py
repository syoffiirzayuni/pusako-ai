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
        name_evidence="Keluarga memiliki sebidang sawah.",
        origin="Warisan keluarga",
        origin_evidence="Sawah itu diwariskan dari keluarga ibu.",
        reported_owner="Keluarga ibu",
        reported_owner_evidence="Sawah itu milik keluarga ibu.",
        manager="Pak Hasan",
        manager_evidence="Sawah tersebut dikelola Pak Hasan.",
        evidence="Sawah warisan keluarga dikelola Pak Hasan."
    )

    assert asset.name == "Sawah"
    assert asset.origin == "Warisan keluarga"
    assert asset.manager_evidence == "Sawah tersebut dikelola Pak Hasan."


def test_asset_schema_keeps_field_specific_evidence_optional_for_compatibility():
    asset = Asset(
        name="Sawah",
        origin_evidence="Sawah diwariskan dari keluarga ibu.",
        reported_owner_evidence="Sawah itu milik keluarga ibu.",
        manager_evidence="Sawah itu dikelola Pak Hasan.",
        evidence="Keluarga memiliki sebidang sawah.",
    )

    assert asset.name_evidence is None
    assert asset.origin_evidence is None
    assert asset.reported_owner_evidence is None
    assert asset.manager_evidence is None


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
