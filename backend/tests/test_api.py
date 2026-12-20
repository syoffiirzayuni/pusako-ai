import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app import models
from app.database import Base, get_db


@pytest.fixture
def api_client(monkeypatch):
    monkeypatch.setenv("AUTO_CREATE_TABLES", "false")
    from app.main import app

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override
        engine.dispose()


def create_person(client, name, gender):
    response = client.post(
        "/persons/",
        json={"nama": name, "jenis_kelamin": gender}
    )
    assert response.status_code == 201
    return response.json()


def test_person_http_crud_and_validation(api_client):
    response = api_client.post(
        "/persons/",
        json={"nama": "  Rina  ", "jenis_kelamin": "perempuan"}
    )
    assert response.status_code == 201
    person = response.json()
    assert person["nama"] == "Rina"
    assert person["jenis_kelamin"] == "Perempuan"

    assert api_client.get("/persons/").json()[0]["id"] == person["id"]
    assert api_client.get(f"/persons/{person['id']}").status_code == 200
    assert api_client.get("/persons/999999").status_code == 404

    updated = api_client.put(
        f"/persons/{person['id']}",
        json={"nama": "Rina Baru"}
    )
    assert updated.status_code == 200
    assert updated.json()["nama"] == "Rina Baru"

    invalid = api_client.post(
        "/persons/",
        json={"nama": "Budi", "jenis_kelamin": "Tidak diketahui"}
    )
    assert invalid.status_code == 422

    deleted = api_client.delete(f"/persons/{person['id']}")
    assert deleted.status_code == 200
    assert api_client.get(f"/persons/{person['id']}").status_code == 404


def test_asset_http_crud_and_person_references(api_client):
    owner = create_person(api_client, "Pemilik", "Laki-laki")
    manager = create_person(api_client, "Pengelola", "Perempuan")

    response = api_client.post(
        "/assets/",
        json={
            "nama_aset": "Sawah keluarga",
            "jenis_aset": "Tanah",
            "pemilik_id": owner["id"],
            "pengelola_id": manager["id"],
            "asal_usul": "Warisan",
            "sumber_informasi": "Wawancara"
        }
    )
    assert response.status_code == 201
    asset = response.json()
    assert asset["pemilik_id"] == owner["id"]
    assert asset["pengelola_id"] == manager["id"]
    assert asset["asal_usul"] == "Warisan"

    assert api_client.get("/assets/").json()[0]["id"] == asset["id"]
    assert api_client.get(f"/assets/{asset['id']}").status_code == 200
    assert api_client.get("/assets/999999").status_code == 404

    updated = api_client.put(
        f"/assets/{asset['id']}",
        json={"status": "terverifikasi"}
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "terverifikasi"

    invalid_reference = api_client.post(
        "/assets/",
        json={
            "nama_aset": "Aset tanpa pemilik valid",
            "jenis_aset": "Tanah",
            "pemilik_id": 999999
        }
    )
    assert invalid_reference.status_code == 400

    invalid_category = api_client.post(
        "/assets/",
        json={
            "nama_aset": "Aset kategori salah",
            "jenis_aset": "Tanah",
            "kategori": "Kategori tidak valid"
        }
    )
    assert invalid_category.status_code == 422

    assert api_client.delete(f"/assets/{asset['id']}").status_code == 200
    assert api_client.delete("/assets/999999").status_code == 404


def test_family_relationship_http_crud_and_validation(api_client):
    first = create_person(api_client, "Rina", "Perempuan")
    second = create_person(api_client, "Siti", "Perempuan")

    response = api_client.post(
        "/family-relationships/",
        json={
            "person_1_id": first["id"],
            "person_2_id": second["id"],
            "jenis_hubungan": " Saudara ",
            "evidence": "Keterangan keluarga"
        }
    )
    assert response.status_code == 201
    relationship = response.json()
    assert relationship["jenis_hubungan"] == "saudara"
    assert relationship["status_verifikasi"] == "belum diverifikasi"

    assert api_client.get("/family-relationships/").json()[0]["id"] == (
        relationship["id"]
    )
    assert api_client.get(
        f"/family-relationships/{relationship['id']}"
    ).status_code == 200
    assert api_client.get("/family-relationships/999999").status_code == 404

    duplicate = api_client.post(
        "/family-relationships/",
        json={
            "person_1_id": first["id"],
            "person_2_id": second["id"],
            "jenis_hubungan": "SAUDARA"
        }
    )
    assert duplicate.status_code == 409

    self_relationship = api_client.post(
        "/family-relationships/",
        json={
            "person_1_id": first["id"],
            "person_2_id": first["id"],
            "jenis_hubungan": "saudara"
        }
    )
    assert self_relationship.status_code == 400

    missing_person = api_client.post(
        "/family-relationships/",
        json={
            "person_1_id": first["id"],
            "person_2_id": 999999,
            "jenis_hubungan": "saudara"
        }
    )
    assert missing_person.status_code == 400

    updated = api_client.put(
        f"/family-relationships/{relationship['id']}",
        json={"status_verifikasi": "terverifikasi"}
    )
    assert updated.status_code == 200
    assert updated.json()["status_verifikasi"] == "terverifikasi"

    assert api_client.delete(
        f"/family-relationships/{relationship['id']}"
    ).status_code == 200
    assert api_client.delete("/family-relationships/999999").status_code == 404


def test_extraction_draft_http_workflow_with_mocked_ai(
    api_client,
    monkeypatch
):
    from app.routers import extraction as extraction_router

    calls = []

    async def fake_extract_ranji(story):
        calls.append(story)
        return {
            "keluarga": [
                {
                    "nama": "Rina",
                    "jenis_kelamin": "Perempuan",
                    "hubungan": "Pengguna",
                    "evidence": "Nama saya Rina"
                }
            ],
            "harta": [],
            "relationships": [],
            "summary": "Cerita keluarga Rina",
            "clarification_questions": [],
            "uncertain_points": []
        }

    monkeypatch.setattr(
        extraction_router,
        "extract_ranji",
        fake_extract_ranji
    )

    invalid = api_client.post(
        "/extraction-drafts/",
        json={"cerita": "singkat"}
    )
    assert invalid.status_code == 422

    response = api_client.post(
        "/extraction-drafts/",
        json={"cerita": "Cerita keluarga Rina untuk ekstraksi"}
    )
    assert response.status_code == 201
    draft = response.json()
    draft_id = draft["id"]

    assert api_client.get("/extraction-drafts/").json()[0]["id"] == draft_id
    assert api_client.get(f"/extraction-drafts/{draft_id}").status_code == 200
    assert api_client.get("/extraction-drafts/999999").status_code == 404
    assert api_client.get(
        f"/extraction-drafts/{draft_id}/person-matches"
    ).status_code == 400
    assert api_client.post(
        "/extraction-drafts/999999/extract"
    ).status_code == 404

    extracted = api_client.post(
        f"/extraction-drafts/{draft_id}/extract"
    )
    assert extracted.status_code == 200
    assert calls == ["Cerita keluarga Rina untuk ekstraksi"]

    matches = api_client.get(
        f"/extraction-drafts/{draft_id}/person-matches"
    )
    assert matches.status_code == 200
    assert matches.json()["hasil_pencocokan"][0][
        "status_pencocokan"
    ] == "belum_ditemukan"

    result = extracted.json()["hasil_ekstraksi"]
    result["summary"] = "Hasil mock"
    updated = api_client.put(
        f"/extraction-drafts/{draft_id}",
        json={"hasil_ekstraksi": result}
    )
    assert updated.status_code == 200
    assert updated.json()["hasil_ekstraksi"]["summary"] == "Hasil mock"

    missing_mapping = api_client.put(
        f"/extraction-drafts/{draft_id}/person-mapping",
        json={"pemetaan_person": {}}
    )
    assert missing_mapping.status_code == 400

    mapping = api_client.put(
        f"/extraction-drafts/{draft_id}/person-mapping",
        json={
            "pemetaan_person": {
                "Rina": {
                    "aksi": "buat_baru",
                    "jenis_kelamin": "Perempuan"
                }
            }
        }
    )
    assert mapping.status_code == 200

    approved = api_client.post(
        f"/extraction-drafts/{draft_id}/approve"
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "disetujui"
    assert api_client.post(
        f"/extraction-drafts/{draft_id}/approve"
    ).status_code == 400
    assert any(person["nama"] == "Rina" for person in api_client.get(
        "/persons/"
    ).json())

    rejected_draft = api_client.post(
        "/extraction-drafts/",
        json={"cerita": "Cerita lain yang akan ditolak"}
    ).json()
    rejected = api_client.post(
        f"/extraction-drafts/{rejected_draft['id']}/reject"
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "ditolak"
    assert api_client.post(
        f"/extraction-drafts/{rejected_draft['id']}/reject"
    ).status_code == 400

    deleted = api_client.delete(
        f"/extraction-drafts/{rejected_draft['id']}"
    )
    assert deleted.status_code == 200
    assert api_client.get(
        f"/extraction-drafts/{rejected_draft['id']}"
    ).status_code == 404
    assert api_client.delete(
        "/extraction-drafts/999999"
    ).status_code == 404


def test_approved_parent_relationship_appears_in_ranji_tree(
    api_client,
    monkeypatch
):
    from app.routers import extraction as extraction_router
    from app.services.ranji_ai import normalize_ranji_response

    async def fake_extract_ranji(_story):
        return normalize_ranji_response({
            "summary": "Siti adalah ibu Rina.",
            "people": [
                {
                    "name": "Siti",
                    "gender": "perempuan",
                    "relationship_to_user": "Ibu",
                    "evidence": "Ibu saya bernama Siti."
                },
                {
                    "name": "Rina",
                    "gender": "perempuan",
                    "relationship_to_user": "Pengguna",
                    "evidence": "Nama saya Rina."
                }
            ],
            "assets": [],
            "relationships": [
                {
                    "person_1": "Siti",
                    "person_2": "Rina",
                    "relationship": "anak",
                    "evidence": "Ibu saya bernama Siti."
                }
            ],
            "clarification_questions": [],
            "uncertain_points": []
        })

    monkeypatch.setattr(
        extraction_router,
        "extract_ranji",
        fake_extract_ranji
    )

    draft = api_client.post(
        "/extraction-drafts/",
        json={"cerita": "Ibu saya bernama Siti. Nama saya Rina."}
    ).json()
    draft_id = draft["id"]

    extracted = api_client.post(
        f"/extraction-drafts/{draft_id}/extract"
    )
    assert extracted.status_code == 200
    assert extracted.json()["hasil_ekstraksi"]["keluarga"][1]["evidence"] == (
        "Nama saya Rina."
    )

    mapping = api_client.put(
        f"/extraction-drafts/{draft_id}/person-mapping",
        json={
            "pemetaan_person": {
                "Siti": {"aksi": "buat_baru", "jenis_kelamin": "Perempuan"},
                "Rina": {"aksi": "buat_baru", "jenis_kelamin": "Perempuan"}
            }
        }
    )
    assert mapping.status_code == 200
    approved = api_client.post(
        f"/extraction-drafts/{draft_id}/approve"
    )
    assert approved.status_code == 200

    tree = api_client.get("/ranji/tree")
    assert tree.status_code == 200
    root = tree.json()["data"][0]
    assert root["nama"] == "Siti"
    assert [child["nama"] for child in root["anak"]] == ["Rina"]


def test_stateless_ai_extract_returns_result_without_database(
    api_client,
    monkeypatch
):
    from app.database import get_db
    from app.main import app
    from app.routers import ai as ai_router

    calls = []

    async def fake_extract_family_data(story):
        calls.append(story)
        return {
            "summary": "Keterangan terbatas pada cerita.",
            "keluarga": [
                {
                    "nama": "Rina",
                    "jenis_kelamin": None,
                    "hubungan": None,
                    "ibu": None,
                    "ayah": None,
                    "evidence": "Nama saya Rina"
                }
            ],
            "harta": [],
            "relationships": [],
            "reported_facts": [],
            "clarification_questions": [],
            "uncertain_points": [],
            "pusako_assessment": None,
            "ai_response": {"source": "mock"}
        }

    def fail_if_database_is_requested():
        raise AssertionError("Stateless AI endpoint requested a DB session")

    monkeypatch.setattr(
        ai_router,
        "extract_family_data",
        fake_extract_family_data
    )
    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = fail_if_database_is_requested
    try:
        response = api_client.post(
            "/ai/extract",
            json={"cerita": "Nama saya Rina dan ini cerita keluarga."}
        )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    assert calls == ["Nama saya Rina dan ini cerita keluarga."]
    assert response.json()["keluarga"][0]["jenis_kelamin"] is None
    assert response.json()["keluarga"][0]["evidence"] == "Nama saya Rina"
    assert response.json()["ai_response"] == {"source": "mock"}


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (RuntimeError("Ollama tidak tersedia"), "Ollama tidak tersedia"),
        (
            RuntimeError("Hasil ekstraksi AI tidak valid: JSON rusak"),
            "Hasil ekstraksi AI tidak valid"
        )
    ],
    ids=["ollama-unavailable", "invalid-ai-response"]
)
def test_stateless_ai_extract_maps_ollama_errors_to_502(
    api_client,
    monkeypatch,
    failure,
    message
):
    from app.routers import ai as ai_router

    async def fail_extract_family_data(_story):
        raise failure

    monkeypatch.setattr(
        ai_router,
        "extract_family_data",
        fail_extract_family_data
    )

    response = api_client.post(
        "/ai/extract",
        json={"cerita": "Cerita keluarga yang cukup panjang."}
    )

    assert response.status_code == 502
    assert message in response.json()["detail"]


def test_stateless_ai_extract_validates_story(api_client):
    response = api_client.post(
        "/ai/extract",
        json={"cerita": "      a   "}
    )

    assert response.status_code == 422


def test_musyawarah_http_crud_and_validation(api_client):
    invalid = api_client.post(
        "/musyawarah/",
        json={"judul": "Rapat selesai", "status": "selesai"}
    )
    assert invalid.status_code == 422

    response = api_client.post(
        "/musyawarah/",
        json={
            "judul": "Rapat keluarga",
            "deskripsi": "Pembahasan pusako"
        }
    )
    assert response.status_code == 201
    meeting = response.json()
    assert meeting["status"] == "draft"

    assert api_client.get("/musyawarah/").json()[0]["id"] == meeting["id"]
    assert api_client.get(
        f"/musyawarah/{meeting['id']}"
    ).status_code == 200
    assert api_client.get("/musyawarah/999999").status_code == 404

    invalid_update = api_client.put(
        f"/musyawarah/{meeting['id']}",
        json={"status": "selesai"}
    )
    assert invalid_update.status_code == 422

    updated = api_client.put(
        f"/musyawarah/{meeting['id']}",
        json={"status": "berlangsung", "judul": "Rapat dimulai"}
    )
    assert updated.status_code == 200
    assert updated.json()["judul"] == "Rapat dimulai"

    assert api_client.delete(
        f"/musyawarah/{meeting['id']}"
    ).status_code == 200
    assert api_client.delete("/musyawarah/999999").status_code == 404


def test_ranji_tree_http_endpoint(api_client):
    mother = create_person(api_client, "Ibu Ranji", "Perempuan")
    child = api_client.post(
        "/persons/",
        json={
            "nama": "Anak Ranji",
            "jenis_kelamin": "Laki-laki",
            "ibu_id": mother["id"]
        }
    )
    assert child.status_code == 201

    response = api_client.get("/ranji/tree")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"][0]["id"] == mother["id"]
    assert data["data"][0]["anak"][0]["id"] == child.json()["id"]

def test_ranji_tree_supports_multiple_generations_and_children(api_client):
    nenek = create_person(
        api_client,
        "Nenek",
        "Perempuan"
    )

    ibu = api_client.post(
        "/persons/",
        json={
            "nama": "Ibu",
            "jenis_kelamin": "Perempuan",
            "ibu_id": nenek["id"]
        }
    )
    assert ibu.status_code == 201

    cucu = api_client.post(
        "/persons/",
        json={
            "nama": "Cucu",
            "jenis_kelamin": "Perempuan",
            "ibu_id": ibu.json()["id"]
        }
    )
    assert cucu.status_code == 201

    anak_laki_laki = api_client.post(
        "/persons/",
        json={
            "nama": "Anak Laki-laki",
            "jenis_kelamin": "Laki-laki",
            "ibu_id": nenek["id"]
        }
    )
    assert anak_laki_laki.status_code == 201

    anak_perempuan = api_client.post(
        "/persons/",
        json={
            "nama": "Anak Perempuan",
            "jenis_kelamin": "Perempuan",
            "ibu_id": nenek["id"]
        }
    )
    assert anak_perempuan.status_code == 201

    response = api_client.get("/ranji/tree")

    assert response.status_code == 200

    data = response.json()["data"]

    assert len(data) == 1
    assert data[0]["id"] == nenek["id"]

    children = data[0]["anak"]
    child_ids = {child["id"] for child in children}

    assert child_ids == {
        ibu.json()["id"],
        anak_laki_laki.json()["id"],
        anak_perempuan.json()["id"]
    }

    ibu_node = next(
        child for child in children
        if child["id"] == ibu.json()["id"]
    )

    assert ibu_node["anak"][0]["id"] == cucu.json()["id"]

def test_ranji_tree_returns_empty_list_when_no_person_exists(api_client):
    response = api_client.get("/ranji/tree")

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["data"] == []