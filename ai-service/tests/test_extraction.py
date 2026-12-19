import json

import pytest
from fastapi.testclient import TestClient

from app.schemas import (
    Asset,
    ExtractionRequest,
    ExtractionResponse,
    FamilyRelationship,
    PusakoAssessment,
    Person,
    ReportedFact,
)
from app.main import app
from app.services.extraction import (
    _extract_asset_mentions,
    find_asset_reference,
    find_manager,
    find_origin,
    recover_asset_facts,
    validate_evidence,
)


def _empty_extraction() -> ExtractionResponse:
    return ExtractionResponse(
        summary="Ekstraksi berdasarkan cerita.",
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="Klasifikasi dilakukan oleh AI3.",
        ),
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


def test_rule_helpers_find_only_explicit_origin_manager_and_asset_references():
    story = (
        "Sawah diwariskan dari nenek Aminah. "
        "Sawah tersebut dikelola Pak Hasan untuk ditanami padi."
    )

    origin, origin_evidence = find_origin(story)
    manager, manager_evidence = find_manager(story)

    assert origin == "diwariskan dari nenek Aminah"
    assert origin_evidence == "Sawah diwariskan dari nenek Aminah."
    assert manager == "Pak Hasan"
    assert manager_evidence == "Sawah tersebut dikelola Pak Hasan untuk ditanami padi."
    assert _extract_asset_mentions("sebidang sawah; sawah tersebut") == [
        ("sawah", "sebidang sawah")
    ]


def test_asset_reference_is_not_guessed_when_story_mentions_multiple_assets():
    story = "Keluarga memiliki sawah dan rumah."
    extracted_assets = [Asset(
        name="sawah",
        name_evidence="sawah",
        evidence="sawah",
    )]

    assert find_asset_reference(story, extracted_assets) is None
    assert find_asset_reference("Keluarga memiliki sawah.", extracted_assets) == 0


def test_hybrid_recovery_handles_complete_story_without_duplicate_assets():
    story = (
        "Saya bernama Andi. Ibu saya bernama Siti dan nenek saya bernama Aminah. "
        "Keluarga ibu saya memiliki sebidang sawah yang diwariskan dari nenek "
        "Aminah. Sawah tersebut dikelola oleh Pak Hasan untuk ditanami padi."
    )

    origin_quote = (
        "Keluarga ibu saya memiliki sebidang sawah yang diwariskan dari nenek Aminah."
    )
    model_result = _empty_extraction().model_copy(update={
        "people": [
            Person(name="memiliki", evidence=origin_quote),
        ],
        "assets": [
            Asset(
                name="sebidang sawah",
                name_evidence=origin_quote,
                evidence=origin_quote,
            ),
            Asset(
                name="sawah tersebut",
                name_evidence="Sawah tersebut",
                evidence="Sawah tersebut",
            ),
        ],
    })

    result = validate_evidence(story, recover_asset_facts(story, model_result))

    assert {person.name for person in result.people} == {
        "Andi",
        "Siti",
        "Aminah",
        "Pak Hasan",
    }
    assert {person.name.casefold() for person in result.people} >= {
        "andi",
        "siti",
        "aminah",
        "pak hasan",
    }
    assert {
        (relationship.person_1, relationship.person_2, relationship.relationship)
        for relationship in result.relationships
    } >= {
        ("Andi", "Siti", "ibu"),
        ("Andi", "Aminah", "nenek"),
    }
    assert len(result.assets) == 1
    asset = result.assets[0]
    assert asset.name.casefold() == "sawah"
    assert asset.reported_owner.casefold() == "keluarga ibu saya"
    assert asset.origin == "diwariskan dari nenek Aminah"
    assert asset.manager == "Pak Hasan"
    assert asset.manager_evidence == (
        "Sawah tersebut dikelola oleh Pak Hasan untuk ditanami padi."
    )
    assert {fact.category for fact in result.reported_facts} >= {
        "origin",
        "management",
    }
    assert all(fact.evidence in story for fact in result.reported_facts)
    assert not any(person.name.casefold() == "memiliki" for person in result.people)


def test_partial_story_recovers_assets_and_owner_without_inventing_attributes():
    story = (
        "Saya bernama Andi. Ibu saya bernama Siti. "
        "Keluarga kami memiliki rumah dan kebun."
    )

    result = validate_evidence(story, recover_asset_facts(story, _empty_extraction()))

    assert {asset.name.casefold() for asset in result.assets} == {"rumah", "kebun"}
    assert all(asset.reported_owner == "Keluarga kami" for asset in result.assets)
    assert all(asset.origin is None and asset.origin_evidence is None for asset in result.assets)
    assert all(asset.manager is None and asset.manager_evidence is None for asset in result.assets)


def test_multiple_assets_keep_origins_associated_with_their_own_sentences():
    story = (
        "Keluarga ibu saya memiliki sawah dan rumah. "
        "Sawah diwariskan dari nenek saya. "
        "Rumah dibeli oleh keluarga kami."
    )

    result = validate_evidence(story, recover_asset_facts(story, _empty_extraction()))
    assets = {asset.name.casefold(): asset for asset in result.assets}

    assert set(assets) == {"sawah", "rumah"}
    assert assets["sawah"].origin == "diwariskan dari nenek saya"
    assert assets["rumah"].origin == "dibeli oleh keluarga kami"
    assert "rumah" not in assets["sawah"].origin_evidence.casefold()
    assert "sawah" not in assets["rumah"].origin_evidence.casefold()


def test_manager_does_not_become_owner_and_has_direct_evidence():
    story = (
        "Keluarga kami memiliki sawah. "
        "Sawah tersebut dikelola oleh Pak Hasan untuk ditanami padi."
    )

    result = validate_evidence(story, recover_asset_facts(story, _empty_extraction()))
    asset = result.assets[0]

    assert asset.reported_owner == "Keluarga kami"
    assert asset.manager == "Pak Hasan"
    assert "dikelola oleh Pak Hasan" in asset.manager_evidence
    assert asset.reported_owner != asset.manager


def test_negated_origin_and_management_are_not_recovered_as_facts():
    story = (
        "Keluarga kami memiliki sawah. "
        "Sawah tersebut tidak diwariskan dari nenek. "
        "Sawah itu tidak dikelola oleh Pak Hasan."
    )

    result = validate_evidence(story, recover_asset_facts(story, _empty_extraction()))
    asset = result.assets[0]

    assert asset.origin is None
    assert asset.manager is None
    assert not any(fact.category in {"origin", "management"} for fact in result.reported_facts)


def test_negated_kinship_evidence_does_not_create_a_relationship():
    story = "Saya bernama Andi. Ibu saya bukan Siti."
    extracted = ExtractionResponse(
        summary="Cerita menyebut Andi dan Siti.",
        people=[
            Person(name="Andi", evidence="Saya bernama Andi."),
            Person(
                name="Siti",
                relationship_to_user="ibu",
                evidence="Ibu saya bukan Siti.",
            ),
        ],
        relationships=[
            FamilyRelationship(
                person_1="Andi",
                person_2="Siti",
                relationship="ibu",
                evidence="Ibu saya bukan Siti.",
            )
        ],
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="Klasifikasi dilakukan oleh AI3.",
        ),
    )

    result = validate_evidence(story, extracted)

    assert result.people[1].relationship_to_user is None
    assert result.relationships == []


def test_generic_possessions_do_not_create_assets_and_request_clarification():
    story = "Keluarga kami mempunyai beberapa harta."

    result = validate_evidence(story, recover_asset_facts(story, _empty_extraction()))

    assert result.assets == []
    assert result.people == []
    assert result.clarification_questions
    assert result.reported_facts == []


def test_ai1_never_returns_a_pusako_classification_from_the_model():
    model_result = _empty_extraction().model_copy(update={
        "pusako_assessment": PusakoAssessment(
            classification="pusako_tinggi",
            reason="Model mencoba menetapkan klasifikasi.",
            supporting_information=["Pernyataan tidak digunakan AI1."],
            reference_basis=["Referensi tidak digunakan AI1."],
        )
    })

    result = recover_asset_facts("Cerita keluarga dan aset.", model_result)

    assert result.pusako_assessment.classification == "belum_dapat_ditentukan"
    assert result.pusako_assessment.supporting_information == []
    assert result.pusako_assessment.reference_basis == []


def test_ambiguous_manager_is_not_attached_to_one_of_multiple_assets():
    story = (
        "Keluarga ibu saya memiliki sawah dan kebun. "
        "Aset tersebut dikelola oleh keluarga kami."
    )

    ambiguous_manager_evidence = "Aset tersebut dikelola oleh keluarga kami."
    model_result = _empty_extraction().model_copy(update={
        "assets": [
            Asset(
                name="sawah",
                name_evidence="sawah",
                manager="keluarga kami",
                manager_evidence=ambiguous_manager_evidence,
                evidence="sawah",
            ),
            Asset(
                name="kebun",
                name_evidence="kebun",
                manager="keluarga kami",
                manager_evidence=ambiguous_manager_evidence,
                evidence="kebun",
            ),
        ],
    })

    result = validate_evidence(story, recover_asset_facts(story, model_result))

    assert {asset.name.casefold() for asset in result.assets} == {"sawah", "kebun"}
    assert all(asset.manager is None for asset in result.assets)
    assert result.uncertain_points
    assert any("Aset yang mana" in item.question for item in result.clarification_questions)


def test_evidence_validation_accepts_safe_case_and_punctuation_variations():
    story = "Sawah diwariskan dari nenek Aminah dan dikelola oleh Pak Hasan."
    extracted = ExtractionResponse(
        summary="Sawah diwariskan dan dikelola.",
        assets=[
            Asset(
                name="sawah",
                name_evidence="SAWAH!",
                origin="DIWARISKAN DARI NENEK AMINAH",
                origin_evidence="SAWAH diwariskan dari nenek Aminah!!!",
                manager="PAK HASAN",
                manager_evidence=(
                    "Sawah diwariskan dari nenek Aminah dan dikelola "
                    "oleh Pak Hasan!!!"
                ),
                evidence="SAWAH diwariskan dari nenek Aminah dan dikelola oleh Pak Hasan.",
            )
        ],
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="Belum cukup.",
        ),
    )

    result = validate_evidence(story, extracted)

    assert len(result.assets) == 1
    assert result.assets[0].origin == "DIWARISKAN DARI NENEK AMINAH"
    assert result.assets[0].manager == "PAK HASAN"


def test_invalid_attribute_evidence_clears_the_fact_but_keeps_valid_asset_name():
    story = "Keluarga kami memiliki sawah."
    extracted = ExtractionResponse(
        summary="Keluarga memiliki sawah.",
        assets=[
            Asset(
                name="sawah",
                name_evidence="sawah",
                origin="diwariskan dari nenek",
                origin_evidence="Sawah dikelola oleh Pak Hasan.",
                manager="Pak Hasan",
                manager_evidence="Keluarga kami memiliki sawah.",
                evidence="sawah",
            )
        ],
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="Belum cukup.",
        ),
    )

    result = validate_evidence(story, extracted)
    asset = result.assets[0]

    assert asset.name == "sawah"
    assert asset.origin is None and asset.origin_evidence is None
    assert asset.manager is None and asset.manager_evidence is None


def test_uncertain_point_duplicate_of_validated_owner_is_removed():
    story = (
        "Keluarga ibu saya memiliki sebidang sawah yang diwariskan "
        "dari nenek Aminah."
    )
    extracted = ExtractionResponse(
        summary="Keluarga ibu memiliki sawah warisan.",
        assets=[
            Asset(
                name="sawah",
                name_evidence="sebidang sawah",
                reported_owner="Keluarga ibu saya",
                reported_owner_evidence=story,
                origin="diwariskan dari nenek Aminah",
                origin_evidence=story,
                evidence=story,
            )
        ],
        reported_facts=[
            ReportedFact(
                category="ownership",
                statement="Keluarga ibu saya",
                evidence=story,
            ),
            ReportedFact(
                category="origin",
                statement="diwariskan dari nenek Aminah",
                evidence=story,
            ),
        ],
        uncertain_points=[" KELUARGA ibu saya!!! ", "Keluarga ibu saya"],
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="AI1 hanya mengekstraksi fakta.",
        ),
    )

    result = validate_evidence(story, extracted)

    assert result.assets[0].reported_owner == "Keluarga ibu saya"
    assert result.assets[0].origin == "diwariskan dari nenek Aminah"
    assert result.uncertain_points == []


def test_unresolved_identity_uncertainty_is_kept_when_owner_fact_is_valid():
    story = (
        "Keluarga ibu saya memiliki sebidang sawah yang diwariskan "
        "dari nenek Aminah."
    )
    extracted = ExtractionResponse(
        summary="Keluarga ibu memiliki sawah warisan.",
        assets=[
            Asset(
                name="sawah",
                name_evidence="sebidang sawah",
                reported_owner="Keluarga ibu saya",
                reported_owner_evidence=story,
                origin="diwariskan dari nenek Aminah",
                origin_evidence=story,
                evidence=story,
            )
        ],
        uncertain_points=[
            "Anggota keluarga ibu yang dimaksud belum dijelaskan."
        ],
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="AI1 hanya mengekstraksi fakta.",
        ),
    )

    result = validate_evidence(story, extracted)

    assert result.assets[0].reported_owner == "Keluarga ibu saya"
    assert result.uncertain_points == [
        "Anggota keluarga ibu yang dimaksud belum dijelaskan."
    ]


def test_uncertain_point_is_kept_when_matching_attribute_evidence_is_invalid():
    story = "Keluarga ibu saya memiliki sebidang sawah."
    extracted = ExtractionResponse(
        summary="Keluarga memiliki sawah.",
        assets=[
            Asset(
                name="sawah",
                name_evidence="sebidang sawah",
                reported_owner="Keluarga ibu saya",
                reported_owner_evidence="Pihak lain memiliki sawah.",
                evidence=story,
            )
        ],
        uncertain_points=["Keluarga ibu saya"],
        pusako_assessment=PusakoAssessment(
            classification="belum_dapat_ditentukan",
            reason="AI1 hanya mengekstraksi fakta.",
        ),
    )

    result = validate_evidence(story, extracted)

    assert result.assets[0].reported_owner is None
    assert result.uncertain_points == ["Keluarga ibu saya"]


def test_extraction_api_runs_hybrid_recovery_with_mocked_ollama(monkeypatch):
    story = (
        "Saya bernama Andi. Ibu saya bernama Siti dan nenek saya bernama Aminah. "
        "Keluarga ibu saya memiliki sebidang sawah yang diwariskan dari nenek "
        "Aminah. Sawah tersebut dikelola oleh Pak Hasan untuk ditanami padi."
    )
    model_content = json.dumps(_empty_extraction().model_dump(), ensure_ascii=False)

    class MockResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"message": {"content": model_content}}

    monkeypatch.setattr(
        "app.services.extraction.requests.post",
        lambda *args, **kwargs: MockResponse(),
    )

    response = TestClient(app).post(
        "/api/v1/extraction",
        json={"story": story},
    )

    assert response.status_code == 200
    result = response.json()
    assert {person["name"] for person in result["people"]} >= {
        "Andi",
        "Siti",
        "Aminah",
        "Pak Hasan",
    }
    assert len(result["assets"]) == 1
    assert result["assets"][0]["manager"] == "Pak Hasan"
