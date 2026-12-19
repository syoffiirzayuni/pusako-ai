import sys
import asyncio
import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base
from app import models
from app.schemas.extraction import (
    ExtractionPersonMappingUpdate,
    ExtractionResult,
    PersonMappingItem
)
from app.services.ollama import normalize_ai_extraction
from app.services import ollama


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def test_ai_contract_is_normalized_without_losing_fields():
    raw = {
        "summary": "Satu keluarga dan satu sawah",
        "people": [
            {
                "name": "Rina",
                "relationship_to_user": "Pengguna",
                "evidence": "Nama saya Rina"
            }
        ],
        "relationships": [],
        "assets": [
            {
                "name": "Sawah",
                "reported_owner": None,
                "manager": "Siti",
                "origin": "Warisan",
                "evidence": "Sawah diwariskan"
            }
        ],
        "reported_facts": [{"category": "pusako", "statement": "Sawah"}],
        "clarification_questions": ["Siapa pemilik?"],
        "uncertain_points": ["Pemilik belum jelas"],
        "pusako_assessment": {
            "classification": "belum_dapat_ditentukan"
        }
    }

    normalized = normalize_ai_extraction(raw)

    assert normalized["keluarga"][0]["nama"] == "Rina"
    assert normalized["harta"][0]["pengelola"] == "Siti"
    assert normalized["harta"][0]["pemilik"] is None
    assert normalized["reported_facts"] == raw["reported_facts"]
    assert normalized["clarification_questions"] == raw["clarification_questions"]
    assert normalized["uncertain_points"] == raw["uncertain_points"]
    assert normalized["pusako_assessment"] == raw["pusako_assessment"]


def test_new_person_mapping_requires_gender():
    with pytest.raises(ValueError):
        PersonMappingItem(
            aksi="buat_baru",
            jenis_kelamin="Tidak diketahui"
        )

    mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Rina": PersonMappingItem(
                aksi="buat_baru",
                jenis_kelamin="Perempuan"
            )
        }
    )
    assert mapping.pemetaan_person["Rina"].jenis_kelamin == "Perempuan"


def test_extraction_result_accepts_full_ai_fields():
    result = ExtractionResult.model_validate({
        "keluarga": [],
        "harta": [],
        "summary": None,
        "relationships": [],
        "reported_facts": [],
        "clarification_questions": [],
        "uncertain_points": [],
        "pusako_assessment": None
    })
    assert result.keluarga == []
    assert result.harta == []


def test_asset_keeps_owner_and_manager_separate(db):
    from app.models.person import Person
    from app.models.asset import Asset

    owner = Person(nama="Budi", jenis_kelamin="Laki-laki")
    manager = Person(nama="Siti", jenis_kelamin="Perempuan")
    db.add_all([owner, manager])
    db.flush()

    asset = Asset(
        nama_aset="Sawah",
        jenis_aset="Tanah",
        pemilik_id=owner.id,
        pengelola_id=manager.id,
        asal_usul="Warisan",
        status="belum diverifikasi"
    )
    db.add(asset)
    db.commit()

    saved = db.query(Asset).first()
    assert saved.pemilik_id == owner.id
    assert saved.pengelola_id == manager.id
    assert saved.pemilik_id != saved.pengelola_id


def test_family_relationship_rejects_self_and_duplicate(db):
    from app.models.person import Person
    from app.models.family_relationship import FamilyRelationship
    from app.schemas.family_relationship import FamilyRelationshipCreate
    from app.crud.family_relationship import (
        create_family_relationship
    )
    from fastapi import HTTPException

    person = Person(nama="Rina", jenis_kelamin="Perempuan")
    db.add(person)
    db.flush()

    with pytest.raises(HTTPException) as self_error:
        create_family_relationship(
            db,
            FamilyRelationshipCreate(
                person_1_id=person.id,
                person_2_id=person.id,
                jenis_hubungan="saudara"
            )
        )
    assert self_error.value.status_code == 400

    other = Person(nama="Siti", jenis_kelamin="Perempuan")
    db.add(other)
    db.flush()
    payload = FamilyRelationshipCreate(
        person_1_id=person.id,
        person_2_id=other.id,
        jenis_hubungan="saudara"
    )
    create_family_relationship(db, payload)

    with pytest.raises(HTTPException) as duplicate_error:
        create_family_relationship(db, payload)
    assert duplicate_error.value.status_code == 409


def _mock_ollama(monkeypatch, content=None, error=None):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "message": {"content": content},
                "done_reason": "stop"
            }

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

        async def post(self, url, json):
            assert url == ollama.OLLAMA_URL
            assert json["model"] == ollama.OLLAMA_MODEL
            if error:
                raise error
            return FakeResponse()

    monkeypatch.setattr(ollama.httpx, "AsyncClient", FakeClient)


def test_legacy_ai_payload_is_supported_and_retained(monkeypatch):
    raw = {
        "keluarga": [
            {
                "nama": "Rina",
                "jenis_kelamin": "Perempuan",
                "hubungan": "Pengguna",
                "ibu": None,
                "ayah": None,
                "evidence": "Saya Rina"
            }
        ],
        "harta": [
            {
                "nama_aset": "Sawah",
                "jenis_aset": "Tanah",
                "pemilik": None
            }
        ]
    }
    _mock_ollama(monkeypatch, json.dumps(raw))

    extracted = asyncio.run(ollama.extract_family_data("Cerita cukup panjang"))

    assert extracted["keluarga"][0]["evidence"] == "Saya Rina"
    assert extracted["ai_response"] == raw


def test_new_ai_payload_and_null_optional_fields_are_supported(monkeypatch):
    raw = {
        "summary": None,
        "people": None,
        "relationships": None,
        "assets": [
            {
                "name": "Sawah",
                "origin": None,
                "reported_owner": None,
                "manager": None,
                "evidence": None
            }
        ],
        "reported_facts": None,
        "clarification_questions": None,
        "uncertain_points": None,
        "pusako_assessment": None
    }
    _mock_ollama(monkeypatch, json.dumps(raw))

    extracted = asyncio.run(ollama.extract_family_data("Cerita cukup panjang"))

    assert extracted["keluarga"] == []
    assert extracted["harta"][0]["jenis_aset"] is None
    assert extracted["relationships"] == []
    assert extracted["ai_response"] == raw


def test_ai_response_with_invalid_required_asset_name_is_rejected(monkeypatch):
    _mock_ollama(
        monkeypatch,
        json.dumps({
            "people": [],
            "assets": [{"origin": "Warisan"}]
        })
    )

    with pytest.raises(RuntimeError, match="tidak valid"):
        asyncio.run(ollama.extract_family_data("Cerita cukup panjang"))


@pytest.mark.parametrize(
    "content,error",
    [
        ("{not-json", None),
        (None, ollama.httpx.ConnectError("unavailable")),
        (None, ollama.httpx.ReadTimeout("timed out"))
    ]
)
def test_ollama_invalid_json_unavailable_and_timeout(
    monkeypatch,
    content,
    error
):
    _mock_ollama(monkeypatch, content=content, error=error)
    with pytest.raises(RuntimeError):
        asyncio.run(ollama.extract_family_data("Cerita cukup panjang"))


def _draft(db, extraction):
    from app.models.extraction import ExtractionDraft

    draft = ExtractionDraft(
        cerita="Cerita keluarga cukup panjang",
        hasil_ekstraksi=extraction,
        status="menunggu_review"
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


def test_person_matching_returns_all_same_name_candidates(db):
    from app.models.person import Person
    from app.crud.extraction import get_extraction_person_matches

    first = Person(nama="Rina", jenis_kelamin="Perempuan")
    second = Person(nama="Rina", jenis_kelamin="Perempuan")
    db.add_all([first, second])
    db.commit()
    draft = _draft(db, {
        "keluarga": [{"nama": "Rina"}],
        "harta": []
    })

    matches = get_extraction_person_matches(db, draft.id)

    assert [candidate["id"] for candidate in
            matches["hasil_pencocokan"][0]["kandidat"]] == [
                first.id,
                second.id
            ]


def test_mapping_rejects_missing_entry_and_unavailable_person_id(db):
    from app.models.person import Person
    from app.crud.extraction import save_extraction_person_mapping

    draft = _draft(db, {
        "keluarga": [{"nama": "Rina"}],
        "harta": []
    })
    empty_mapping = ExtractionPersonMappingUpdate(pemetaan_person={})
    with pytest.raises(HTTPException) as missing:
        save_extraction_person_mapping(db, draft.id, empty_mapping)
    assert missing.value.status_code == 400

    invalid_id_mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Rina": PersonMappingItem(
                aksi="gunakan_ada",
                person_id=9876
            )
        }
    )
    with pytest.raises(HTTPException) as invalid:
        save_extraction_person_mapping(db, draft.id, invalid_id_mapping)
    assert invalid.value.status_code == 404


def test_mapping_requires_user_gender_when_ai_did_not_supply_it(db):
    from app.crud.extraction import save_extraction_person_mapping

    draft = _draft(db, {
        "keluarga": [{"nama": "Rina", "jenis_kelamin": None}],
        "harta": []
    })
    mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Rina": PersonMappingItem(aksi="buat_baru")
        }
    )

    with pytest.raises(HTTPException) as error:
        save_extraction_person_mapping(db, draft.id, mapping)
    assert error.value.status_code == 400
    assert "Jenis kelamin" in error.value.detail


def _approval_fixture(db):
    from app.crud.extraction import save_extraction_person_mapping

    extraction = {
        "keluarga": [
            {"nama": "Rina", "jenis_kelamin": "Perempuan"},
            {"nama": "Siti", "jenis_kelamin": "Perempuan"}
        ],
        "relationships": [
            {
                "person_1": "Rina",
                "person_2": "Siti",
                "relationship": "saudara",
                "evidence": "Kami bersaudara"
            }
        ],
        "harta": [
            {
                "nama_aset": "Sawah",
                "jenis_aset": "Tanah",
                "pemilik": "Rina",
                "pengelola": "Siti",
                "asal_usul": "Warisan",
                "evidence": "Sawah diwariskan"
            }
        ]
    }
    draft = _draft(db, extraction)
    mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Rina": PersonMappingItem(aksi="buat_baru"),
            "Siti": PersonMappingItem(aksi="buat_baru")
        }
    )
    save_extraction_person_mapping(db, draft.id, mapping)
    return draft


def test_approval_persists_unverified_relationship_and_distinct_asset_roles(db):
    from app.crud.extraction import approve_extraction_draft
    from app.models.asset import Asset
    from app.models.family_relationship import FamilyRelationship
    from app.models.person import Person
    from app.models.extraction import ExtractionDraft

    draft = _approval_fixture(db)
    assert db.query(Person).count() == 0
    assert db.query(Asset).count() == 0
    approved = approve_extraction_draft(db, draft.id)

    relationship = db.query(FamilyRelationship).one()
    asset = db.query(Asset).one()
    assert approved.status == "disetujui"
    assert relationship.status_verifikasi == "belum diverifikasi"
    assert relationship.evidence == "Kami bersaudara"
    assert asset.pemilik_id != asset.pengelola_id
    assert asset.asal_usul is not None
    assert "Sawah diwariskan" in asset.asal_usul

    with pytest.raises(HTTPException) as repeated:
        approve_extraction_draft(db, draft.id)
    assert repeated.value.status_code == 400
    assert db.query(Person).count() == 2
    assert db.query(Asset).count() == 1
    assert db.query(ExtractionDraft).filter_by(
        id=draft.id
    ).one().status == "disetujui"


@pytest.mark.parametrize(
    "model_name",
    ["person", "family_relationship", "asset"]
)
def test_approval_failure_rolls_back_everything(db, model_name):
    from app.crud.extraction import approve_extraction_draft
    from app.models.asset import Asset
    from app.models.family_relationship import FamilyRelationship
    from app.models.person import Person
    from app.models.extraction import ExtractionDraft

    model = {
        "person": Person,
        "family_relationship": FamilyRelationship,
        "asset": Asset
    }[model_name]
    draft = _approval_fixture(db)

    def fail_insert(mapper, connection, target):
        raise RuntimeError("injected insert failure")

    event.listen(model, "before_insert", fail_insert)
    try:
        with pytest.raises(HTTPException) as error:
            approve_extraction_draft(db, draft.id)
        assert error.value.status_code == 500
    finally:
        event.remove(model, "before_insert", fail_insert)

    assert db.query(Person).count() == 0
    assert db.query(FamilyRelationship).count() == 0
    assert db.query(Asset).count() == 0
    assert db.query(ExtractionDraft).filter_by(
        id=draft.id
    ).one().status == "menunggu_review"


def test_asset_crud_allows_unknown_people_but_rejects_invalid_fk(db):
    from app.crud.asset import create_asset
    from app.models.asset import Asset
    from app.models.person import Person
    from app.schemas.asset import AssetCreate

    asset = create_asset(
        db,
        AssetCreate(
            nama_aset="Sawah",
            jenis_aset="Tanah"
        )
    )
    assert asset.pemilik_id is None
    assert asset.pengelola_id is None

    owner = Person(nama="Rina", jenis_kelamin="Perempuan")
    db.add(owner)
    db.commit()
    owned_asset = create_asset(
        db,
        AssetCreate(
            nama_aset="Kebun",
            jenis_aset="Tanah",
            pemilik_id=owner.id
        )
    )
    assert owned_asset.pemilik_id == owner.id
    assert owned_asset.pengelola_id is None

    with pytest.raises(HTTPException) as invalid:
        create_asset(
            db,
            AssetCreate(
                nama_aset="Kebun",
                jenis_aset="Tanah",
                pengelola_id=9999
            )
        )
    assert invalid.value.status_code == 400


def test_family_relationship_requires_people_and_prevents_orphan_delete(db):
    from app.crud.family_relationship import create_family_relationship
    from app.crud.person import delete_person
    from app.models.person import Person
    from app.schemas.family_relationship import FamilyRelationshipCreate

    with pytest.raises(HTTPException) as not_found:
        create_family_relationship(
            db,
            FamilyRelationshipCreate(
                person_1_id=111,
                person_2_id=222,
                jenis_hubungan="saudara"
            )
        )
    assert not_found.value.status_code == 400

    first = Person(nama="Rina", jenis_kelamin="Perempuan")
    second = Person(nama="Siti", jenis_kelamin="Perempuan")
    db.add_all([first, second])
    db.commit()
    create_family_relationship(
        db,
        FamilyRelationshipCreate(
            person_1_id=first.id,
            person_2_id=second.id,
            jenis_hubungan="saudara"
        )
    )
    with pytest.raises(HTTPException) as protected:
        delete_person(db, first.id)
    assert protected.value.status_code == 400


def test_rejected_draft_cannot_be_approved(db):
    from app.crud.extraction import approve_extraction_draft

    draft = _draft(db, {
        "keluarga": [],
        "harta": [],
        "reported_facts": [{"category": "fakta", "statement": "Catatan"}]
    })
    draft.status = "ditolak"
    db.commit()

    with pytest.raises(HTTPException) as error:
        approve_extraction_draft(db, draft.id)
    assert error.value.status_code == 400


def test_backend_routers_expose_documented_unique_routes_and_schemas():
    from fastapi import FastAPI
    from app.routers import asset, extraction, family_relationship

    app = FastAPI()
    app.include_router(extraction.router)
    app.include_router(family_relationship.router)
    app.include_router(asset.router)

    routes = [
        (route.path, method)
        for route in app.routes
        if hasattr(route, "methods")
        for method in route.methods
        if method not in {"HEAD", "OPTIONS"}
    ]
    assert len(routes) == len(set(routes))

    openapi = app.openapi()
    assert openapi["paths"]["/extraction-drafts/"]["post"][
        "responses"
    ]["201"]
    assert "PersonMatchesResponse" in openapi["components"]["schemas"]
    assert "FamilyRelationshipResponse" in openapi["components"]["schemas"]
    assert "AssetResponse" in openapi["components"]["schemas"]


def test_mysql_metadata_matches_additive_migration_contract():
    from sqlalchemy import select
    from sqlalchemy.dialects import mysql
    from sqlalchemy.schema import CreateTable
    from app.models.asset import Asset
    from app.models.extraction import ExtractionDraft
    from app.models.family_relationship import FamilyRelationship
    from app.models.person import Person

    asset_columns = Asset.__table__.c
    assert str(asset_columns.asal_usul.type) == "TEXT"
    assert asset_columns.asal_usul.nullable is True
    assert str(asset_columns.pengelola_id.type) == "INTEGER"
    assert asset_columns.pengelola_id.nullable is True
    assert [
        foreign_key.target_fullname
        for foreign_key in asset_columns.pengelola_id.foreign_keys
    ] == ["persons.id"]

    relationship_columns = FamilyRelationship.__table__.c
    assert str(relationship_columns.jenis_hubungan.type) == "VARCHAR(100)"
    assert relationship_columns.jenis_hubungan.nullable is False
    assert str(relationship_columns.evidence.type) == "TEXT"
    assert relationship_columns.evidence.nullable is True
    assert relationship_columns.status_verifikasi.server_default is not None
    assert FamilyRelationship.__table__.dialect_options["mysql"][
        "engine"
    ] == "InnoDB"
    assert FamilyRelationship.__table__.dialect_options["mysql"][
        "charset"
    ] == "utf8mb4"
    for model in (Person, Asset, ExtractionDraft, FamilyRelationship):
        assert model.__table__.dialect_options["mysql"][
            "engine"
        ] == "InnoDB"
        assert model.__table__.dialect_options["mysql"][
            "charset"
        ] == "utf8mb4"
        assert model.__table__.dialect_options["mysql"][
            "collate"
        ] == "utf8mb4_unicode_ci"

    mysql_ddl = str(
        CreateTable(FamilyRelationship.__table__).compile(
            dialect=mysql.dialect()
        )
    )
    assert "DEFAULT 'belum diverifikasi'" in mysql_ddl
    assert "ENGINE=InnoDB" in mysql_ddl
    assert "CHARSET=utf8mb4" in mysql_ddl
    assert "COLLATE utf8mb4_unicode_ci" in mysql_ddl
    assert any(
        constraint.name == "uq_family_relationship"
        for constraint in FamilyRelationship.__table__.constraints
    )
    assert any(
        constraint.name == "ck_family_relationship_distinct"
        for constraint in FamilyRelationship.__table__.constraints
    )
    lock_sql = str(
        select(ExtractionDraft)
        .where(ExtractionDraft.id == 1)
        .with_for_update()
        .compile(dialect=mysql.dialect())
    )
    assert "FOR UPDATE" in lock_sql

    migration_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "001_add_ai_integration_fields.sql"
    )
    migration = migration_path.read_text(encoding="utf-8").lower()
    assert "drop table" not in migration
    assert "drop column" not in migration
    assert "information_schema.columns" in migration
    assert "fk_assets_pengelola" in migration
    assert "collate=utf8mb4_unicode_ci" in migration

def test_person_rejects_circular_parent_relationship(db):
    from app.crud.person import create_person, update_person
    from app.schemas.person import PersonCreate, PersonUpdate

    nenek = create_person(
        db,
        PersonCreate(
            nama="Nenek",
            jenis_kelamin="Perempuan"
        )
    )

    ibu = create_person(
        db,
        PersonCreate(
            nama="Ibu",
            jenis_kelamin="Perempuan",
            ibu_id=nenek.id
        )
    )

    anak = create_person(
        db,
        PersonCreate(
            nama="Anak",
            jenis_kelamin="Perempuan",
            ibu_id=ibu.id
        )
    )

    with pytest.raises(HTTPException) as error:
        update_person(
            db,
            nenek.id,
            PersonUpdate(ibu_id=anak.id)
        )

    assert error.value.status_code == 400
    assert "siklus" in error.value.detail.lower()


def test_person_rejects_nonexistent_parent(db):
    from app.crud.person import create_person
    from app.schemas.person import PersonCreate

    with pytest.raises(HTTPException) as error:
        create_person(
            db,
            PersonCreate(
                nama="Anak",
                jenis_kelamin="Laki-laki",
                ibu_id=999999
            )
        )

    assert error.value.status_code == 400
    assert "tidak ditemukan" in error.value.detail.lower()

# =====================================
# EXTERNAL PARENT MAPPING TESTS
# =====================================

def _external_parent_draft(db, mother_name="Siti"):
    return _draft(db, {
        "keluarga": [
            {
                "nama": "Anak",
                "jenis_kelamin": "Laki-laki",
                "ibu": mother_name,
                "ayah": None
            }
        ],
        "harta": [],
        "relationships": []
    })


def test_external_parent_without_candidate_remains_null(db):
    from app.crud.extraction import (
        save_extraction_person_mapping,
        approve_extraction_draft
    )
    from app.models.person import Person

    draft = _external_parent_draft(db)

    mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Anak": PersonMappingItem(
                aksi="buat_baru",
                jenis_kelamin="Laki-laki"
            )
        }
    )

    saved = save_extraction_person_mapping(
        db,
        draft.id,
        mapping
    )

    assert saved.pemetaan_person["Anak"]["ibu_person_id"] is None

    approved = approve_extraction_draft(db, draft.id)

    anak = db.query(Person).filter_by(nama="Anak").one()

    assert approved.status == "disetujui"
    assert anak.ibu_id is None
    assert anak.ayah_id is None


def test_external_parent_single_candidate_requires_selection(db):
    from app.crud.extraction import save_extraction_person_mapping
    from app.models.person import Person

    mother = Person(
        nama="Siti",
        jenis_kelamin="Perempuan"
    )
    db.add(mother)
    db.commit()

    draft = _external_parent_draft(db)

    # Tidak memilih kandidat harus ditolak.
    mapping_without_selection = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Anak": PersonMappingItem(
                aksi="buat_baru",
                jenis_kelamin="Laki-laki"
            )
        }
    )

    with pytest.raises(HTTPException) as error:
        save_extraction_person_mapping(
            db,
            draft.id,
            mapping_without_selection
        )

    assert error.value.status_code == 400
    assert "Pilih kandidat ibu" in error.value.detail

    # Setelah kandidat dipilih, pemetaan berhasil.
    mapping_with_selection = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Anak": PersonMappingItem(
                aksi="buat_baru",
                jenis_kelamin="Laki-laki",
                ibu_person_id=mother.id
            )
        }
    )

    saved = save_extraction_person_mapping(
        db,
        draft.id,
        mapping_with_selection
    )

    assert (
        saved.pemetaan_person["Anak"]["ibu_person_id"]
        == mother.id
    )


def test_external_parent_multiple_candidates_can_be_selected(db):
    from app.crud.extraction import (
        get_extraction_person_matches,
        save_extraction_person_mapping,
        approve_extraction_draft
    )
    from app.models.person import Person

    first_mother = Person(
        nama="Siti",
        jenis_kelamin="Perempuan"
    )
    second_mother = Person(
        nama="Siti",
        jenis_kelamin="Perempuan"
    )

    db.add_all([first_mother, second_mother])
    db.commit()

    draft = _external_parent_draft(db)

    # Pastikan kedua kandidat dikembalikan.
    matches = get_extraction_person_matches(
        db,
        draft.id
    )

    candidates = matches["hasil_pencocokan"][0]["kandidat_ibu"]

    candidate_ids = [
        candidate["id"]
        for candidate in candidates
    ]

    assert first_mother.id in candidate_ids
    assert second_mother.id in candidate_ids
    assert len(candidates) == 2

    # Pengguna memilih kandidat kedua.
    mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Anak": PersonMappingItem(
                aksi="buat_baru",
                jenis_kelamin="Laki-laki",
                ibu_person_id=second_mother.id
            )
        }
    )

    save_extraction_person_mapping(
        db,
        draft.id,
        mapping
    )

    approve_extraction_draft(db, draft.id)

    anak = db.query(Person).filter_by(nama="Anak").one()

    assert anak.ibu_id == second_mother.id
    assert anak.ibu_id != first_mother.id


def test_external_parent_rejects_wrong_gender(db):
    from app.crud.extraction import save_extraction_person_mapping
    from app.models.person import Person

    wrong_candidate = Person(
        nama="Siti",
        jenis_kelamin="Laki-laki"
    )
    db.add(wrong_candidate)
    db.commit()

    draft = _external_parent_draft(db)

    mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Anak": PersonMappingItem(
                aksi="buat_baru",
                jenis_kelamin="Laki-laki",
                ibu_person_id=wrong_candidate.id
            )
        }
    )

    with pytest.raises(HTTPException) as error:
        save_extraction_person_mapping(
            db,
            draft.id,
            mapping
        )

    assert error.value.status_code == 400
    assert "harus berjenis kelamin Perempuan" in error.value.detail


def test_external_parent_is_linked_during_approval(db):
    from app.crud.extraction import (
        save_extraction_person_mapping,
        approve_extraction_draft
    )
    from app.models.person import Person

    mother = Person(
        nama="Siti",
        jenis_kelamin="Perempuan"
    )
    db.add(mother)
    db.commit()

    draft = _external_parent_draft(db)

    mapping = ExtractionPersonMappingUpdate(
        pemetaan_person={
            "Anak": PersonMappingItem(
                aksi="buat_baru",
                jenis_kelamin="Laki-laki",
                ibu_person_id=mother.id
            )
        }
    )

    save_extraction_person_mapping(
        db,
        draft.id,
        mapping
    )

    approved = approve_extraction_draft(db, draft.id)

    anak = db.query(Person).filter_by(nama="Anak").one()

    assert approved.status == "disetujui"
    assert anak.ibu_id == mother.id
    assert anak.ayah_id is None