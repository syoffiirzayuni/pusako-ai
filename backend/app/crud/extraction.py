from datetime import date
import json
import logging

from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models.extraction import ExtractionDraft
from app.models.person import Person
from app.models.asset import Asset
from app.models.family_relationship import FamilyRelationship
from app.crud.person import creates_cycle

from app.schemas.extraction import (
    ExtractionDraftCreate,
    ExtractionDraftUpdate,
    ExtractionPersonMappingUpdate,
    ExtractionResult
)

logger = logging.getLogger(__name__)


# =====================================
# GET ALL EXTRACTION DRAFTS
# =====================================

def get_all_extraction_drafts(db: Session):
    return (
        db.query(ExtractionDraft)
        .order_by(ExtractionDraft.created_at.desc())
        .all()
    )


# =====================================
# GET EXTRACTION DRAFT BY ID
# =====================================

def get_extraction_draft_by_id(db: Session, draft_id: int):
    return (
        db.query(ExtractionDraft)
        .filter(ExtractionDraft.id == draft_id)
        .first()
    )


def get_extraction_draft_for_update(db: Session, draft_id: int):
    return (
        db.query(ExtractionDraft)
        .filter(ExtractionDraft.id == draft_id)
        .with_for_update()
        .populate_existing()
        .first()
    )


# =====================================
# CREATE EXTRACTION DRAFT
# =====================================

def create_extraction_draft(db: Session, draft: ExtractionDraftCreate):
    new_draft = ExtractionDraft(
        cerita=draft.cerita.strip(),
        status="menunggu_review"
    )

    db.add(new_draft)

    try:
        db.commit()
        db.refresh(new_draft)
    except Exception:
        db.rollback()
        raise

    return new_draft


# =====================================
# VALIDATE EXTRACTION RESULT
# =====================================

def validate_extraction_result(hasil_ekstraksi: dict):
    try:
        result = ExtractionResult.model_validate(hasil_ekstraksi)
    except Exception as e:
        raise HTTPException(
            status_code=422,
            detail=f"Format hasil ekstraksi tidak valid: {str(e)}"
        )

    return result


# =====================================
# GET PERSON MATCHES
# =====================================

def get_extraction_person_matches(db: Session, draft_id: int):
    db_draft = get_extraction_draft_by_id(db, draft_id)

    if not db_draft:
        raise HTTPException(404, "Draft ekstraksi tidak ditemukan")

    if not db_draft.hasil_ekstraksi:
        raise HTTPException(400, "Hasil ekstraksi belum tersedia")

    result = validate_extraction_result(db_draft.hasil_ekstraksi)
    existing_persons = db.query(Person).all()

    matches = []

    for extracted_person in result.keluarga:
        extracted_name = extracted_person.nama.strip().casefold()

        candidates = [
            person
            for person in existing_persons
            if person.nama.strip().casefold() == extracted_name
        ]

        matches.append({
            "nama_ekstraksi": extracted_person.nama,
            "jenis_kelamin_ekstraksi": extracted_person.jenis_kelamin,
            "hubungan_ekstraksi": extracted_person.hubungan,
            "status_pencocokan": (
                "ditemukan" if candidates else "belum_ditemukan"
            ),
            "kandidat": [
                {
                    "id": person.id,
                    "nama": person.nama,
                    "jenis_kelamin": person.jenis_kelamin,
                    "tanggal_lahir": (
                        person.tanggal_lahir.isoformat()
                        if person.tanggal_lahir else None
                    ),
                    "hubungan": person.hubungan
                }
                for person in candidates
            ]
        })

    return {
        "draft_id": draft_id,
        "total_anggota_keluarga": len(result.keluarga),
        "hasil_pencocokan": matches
    }


# =====================================
# SAVE PERSON MAPPING
# =====================================

def save_extraction_person_mapping(
    db: Session,
    draft_id: int,
    mapping_data: ExtractionPersonMappingUpdate
):
    db_draft = get_extraction_draft_for_update(db, draft_id)

    if not db_draft:
        raise HTTPException(404, "Draft ekstraksi tidak ditemukan")

    if db_draft.status != "menunggu_review":
        raise HTTPException(
            400,
            "Pemetaan hanya dapat diubah selama draft menunggu review"
        )

    if not db_draft.hasil_ekstraksi:
        raise HTTPException(400, "Hasil ekstraksi belum tersedia")

    result = validate_extraction_result(db_draft.hasil_ekstraksi)

    family_map = {
        person.nama.strip().casefold(): person
        for person in result.keluarga
    }

    if len(family_map) != len(result.keluarga):
        raise HTTPException(
            400,
            "Terdapat nama anggota keluarga yang duplikat dalam hasil ekstraksi"
        )

    submitted_mapping = {}

    for name, item in mapping_data.pemetaan_person.items():
        normalized_name = name.strip().casefold()

        if normalized_name in submitted_mapping:
            raise HTTPException(
                400,
                detail=f"Nama pemetaan duplikat: {name}"
            )

        submitted_mapping[normalized_name] = item

    unknown_names = [
        name for name in submitted_mapping
        if name not in family_map
    ]

    if unknown_names:
        raise HTTPException(
            400,
            detail={
                "message": "Nama tidak ditemukan dalam hasil ekstraksi",
                "nama_tidak_dikenal": unknown_names
            }
        )

    missing_names = [
        person.nama
        for person in result.keluarga
        if person.nama.strip().casefold() not in submitted_mapping
    ]

    if missing_names:
        raise HTTPException(
            400,
            detail={
                "message": "Belum semua anggota keluarga memiliki keputusan",
                "nama_belum_dipetakan": missing_names
            }
        )

    selected_person_ids = set()
    final_mapping = {}

    for normalized_name, extracted_person in family_map.items():
        mapping = submitted_mapping[normalized_name]

        if mapping.aksi == "gunakan_ada":
            if mapping.person_id is None:
                raise HTTPException(
                    400,
                    f"Person ID wajib diisi untuk {extracted_person.nama}"
                )

            selected_person = db.query(Person).filter(
                Person.id == mapping.person_id
            ).first()

            if not selected_person:
                raise HTTPException(
                    404,
                    f"Person ID {mapping.person_id} tidak ditemukan"
                )

            if (
                extracted_person.jenis_kelamin
                and selected_person.jenis_kelamin
                != extracted_person.jenis_kelamin
            ):
                raise HTTPException(
                    400,
                    f"Jenis kelamin Person {selected_person.nama} tidak sesuai"
                )

            if mapping.person_id in selected_person_ids:
                raise HTTPException(
                    400,
                    "Satu Person ID tidak boleh digunakan untuk dua anggota keluarga berbeda"
                )

            selected_person_ids.add(mapping.person_id)

        elif mapping.aksi == "buat_baru":
            if mapping.person_id is not None:
                raise HTTPException(
                    400,
                    f"Person ID harus null untuk {extracted_person.nama}"
                )
            gender = (
                mapping.jenis_kelamin
                or extracted_person.jenis_kelamin
            )
            if not gender:
                raise HTTPException(
                    400,
                    f"Jenis kelamin untuk {extracted_person.nama} harus dilengkapi"
                )
            if (
                mapping.jenis_kelamin
                and extracted_person.jenis_kelamin
                and mapping.jenis_kelamin
                != extracted_person.jenis_kelamin
            ):
                raise HTTPException(
                    400,
                    (
                        f"Jenis kelamin yang dipetakan untuk "
                        f"{extracted_person.nama} tidak sesuai dengan "
                        "hasil ekstraksi; edit hasil ekstraksi dahulu "
                        "jika perlu koreksi"
                    )
                )

        final_mapping[extracted_person.nama] = {
            "aksi": mapping.aksi,
            "person_id": mapping.person_id,
            "jenis_kelamin": (
                mapping.jenis_kelamin
                or extracted_person.jenis_kelamin
            ),
            "tanggal_lahir": (
                mapping.tanggal_lahir.isoformat()
                if mapping.tanggal_lahir else None
            ),
            "hubungan": mapping.hubungan
        }

    db_draft.pemetaan_person = final_mapping

    try:
        db.commit()
        db.refresh(db_draft)
    except Exception:
        db.rollback()
        raise

    return db_draft


# =====================================
# UPDATE EXTRACTION DRAFT
# =====================================

def update_extraction_draft(
    db: Session,
    draft_id: int,
    draft: ExtractionDraftUpdate
):
    db_draft = get_extraction_draft_for_update(db, draft_id)

    if not db_draft:
        raise HTTPException(404, "Draft ekstraksi tidak ditemukan")

    if db_draft.status != "menunggu_review":
        raise HTTPException(
            400,
            "Draft sudah diproses dan tidak dapat diubah"
        )

    update_data = draft.model_dump(
        exclude_unset=True,
        exclude={"status"}
    )

    if (
        "hasil_ekstraksi" in update_data
        and update_data["hasil_ekstraksi"] is not None
    ):
        validate_extraction_result(update_data["hasil_ekstraksi"])
        db_draft.pemetaan_person = None

    for key, value in update_data.items():
        setattr(db_draft, key, value)

    try:
        db.commit()
        db.refresh(db_draft)
    except Exception:
        db.rollback()
        raise

    return db_draft


# =====================================
# VALIDATE FAMILY DATA
# =====================================

def validate_family_data(result):
    family = result.keluarga

    names = [
        person.nama.strip().casefold()
        for person in family
    ]

    if len(names) != len(set(names)):
        raise HTTPException(
            400,
            "Terdapat nama anggota keluarga yang duplikat"
        )

    family_map = {
        person.nama.strip().casefold(): person
        for person in family
    }

    for person in family:
        nama_anak = person.nama.strip().casefold()

        if person.ibu:
            nama_ibu = person.ibu.strip().casefold()

            if nama_ibu == nama_anak:
                raise HTTPException(
                    400,
                    f"{person.nama} tidak dapat menjadi ibu bagi dirinya sendiri"
                )

            mother = family_map.get(nama_ibu)

            if not mother:
                raise HTTPException(
                    400,
                    f"Data ibu {person.ibu} tidak ditemukan dalam hasil ekstraksi"
                )

            if (
                mother.jenis_kelamin
                and mother.jenis_kelamin != "Perempuan"
            ):
                raise HTTPException(
                    400,
                    f"{person.ibu} harus berjenis kelamin Perempuan"
                )

        if person.ayah:
            nama_ayah = person.ayah.strip().casefold()

            if nama_ayah == nama_anak:
                raise HTTPException(
                    400,
                    f"{person.nama} tidak dapat menjadi ayah bagi dirinya sendiri"
                )

            father = family_map.get(nama_ayah)

            if not father:
                raise HTTPException(
                    400,
                    f"Data ayah {person.ayah} tidak ditemukan dalam hasil ekstraksi"
                )

            if (
                father.jenis_kelamin
                and father.jenis_kelamin != "Laki-laki"
            ):
                raise HTTPException(
                    400,
                    f"{person.ayah} harus berjenis kelamin Laki-laki"
                )

    return family_map


# =====================================
# VALIDATE SAVED PERSON MAPPING
# =====================================

def validate_saved_person_mapping(db, db_draft, result):
    family_map = {
        person.nama.strip().casefold(): person
        for person in result.keluarga
    }

    if not family_map:
        if db_draft.pemetaan_person:
            raise HTTPException(
                400,
                "Pemetaan Person tidak boleh berisi anggota keluarga yang tidak ada dalam hasil ekstraksi"
            )

        return {}

    if not db_draft.pemetaan_person:
        raise HTTPException(
            400,
            "Pemetaan Person belum disimpan"
        )

    saved_mapping = {
        name.strip().casefold(): value
        for name, value in db_draft.pemetaan_person.items()
    }

    if set(saved_mapping.keys()) != set(family_map.keys()):
        raise HTTPException(
            400,
            "Pemetaan Person tidak sesuai dengan hasil ekstraksi. Simpan ulang pemetaan."
        )

    person_objects = {}
    selected_ids = set()

    for normalized_name, extracted_person in family_map.items():
        mapping = saved_mapping[normalized_name]

        action = mapping.get("aksi")
        person_id = mapping.get("person_id")

        if action == "gunakan_ada":
            if person_id is None:
                raise HTTPException(
                    400,
                    f"Person ID untuk {extracted_person.nama} belum diisi"
                )

            person = db.query(Person).filter(
                Person.id == person_id
            ).with_for_update().populate_existing().first()

            if not person:
                raise HTTPException(
                    404,
                    f"Person ID {person_id} tidak ditemukan"
                )

            if (
                extracted_person.jenis_kelamin
                and person.jenis_kelamin
                != extracted_person.jenis_kelamin
            ):
                raise HTTPException(
                    400,
                    f"Jenis kelamin Person {person.nama} tidak sesuai"
                )

            if person_id in selected_ids:
                raise HTTPException(
                    400,
                    "Person ID yang sama dipilih untuk lebih dari satu anggota keluarga"
                )

            selected_ids.add(person_id)
            person_objects[normalized_name] = person

        elif action == "buat_baru":
            if person_id is not None:
                raise HTTPException(
                    400,
                    f"Person ID untuk {extracted_person.nama} harus null"
                )

            mapped_gender = (
                mapping.get("jenis_kelamin")
                or extracted_person.jenis_kelamin
            )
            if not mapped_gender:
                raise HTTPException(
                    400,
                    f"Jenis kelamin {extracted_person.nama} belum diketahui"
                )

            person = Person(
                nama=extracted_person.nama,
                jenis_kelamin=mapped_gender,
                hubungan=(
                    mapping.get("hubungan")
                    if mapping.get("hubungan") is not None
                    else extracted_person.hubungan
                ),
                tanggal_lahir=(
                    date.fromisoformat(mapping["tanggal_lahir"])
                    if mapping.get("tanggal_lahir")
                    else None
                )
            )

            db.add(person)
            person_objects[normalized_name] = person

        else:
            raise HTTPException(
                400,
                f"Keputusan pemetaan {extracted_person.nama} tidak valid"
            )

    db.flush()

    return person_objects


# =====================================
# LINK FAMILY RELATIONSHIPS
# =====================================

def link_family_relationships(result, person_objects):
    def assign_parent_link(parent, child):
        if parent.id == child.id:
            raise HTTPException(
                400,
                "Seseorang tidak dapat menjadi orang tua bagi dirinya sendiri"
            )

        if parent.jenis_kelamin == "Perempuan":
            parent_field = "ibu_id"
            parent_label = "ibu"
        elif parent.jenis_kelamin == "Laki-laki":
            parent_field = "ayah_id"
            parent_label = "ayah"
        else:
            raise HTTPException(
                400,
                f"Jenis kelamin Person {parent.nama} perlu dikonfirmasi"
            )

        existing_parent_id = getattr(child, parent_field)
        if existing_parent_id is not None and existing_parent_id != parent.id:
            raise HTTPException(
                409,
                (
                    f"Hubungan {parent_label} {child.nama} sudah terdaftar "
                    "dan berbeda dengan hasil ekstraksi. "
                    "Perlu konfirmasi sebelum mengubahnya."
                )
            )

        setattr(child, parent_field, parent.id)

    family_map = {
        person.nama.strip().casefold(): person
        for person in result.keluarga
    }

    for normalized_name, extracted_person in family_map.items():
        person = person_objects[normalized_name]

        if extracted_person.ibu:
            mother_key = extracted_person.ibu.strip().casefold()
            mother = person_objects[mother_key]

            if person.id == mother.id:
                raise HTTPException(
                    400,
                    f"{person.nama} tidak dapat menjadi ibu bagi dirinya sendiri"
                )

            if mother.jenis_kelamin != "Perempuan":
                raise HTTPException(
                    400,
                    f"Jenis kelamin Person {mother.nama} harus Perempuan untuk relasi ibu"
                )

            if (
                person.ibu_id is not None
                and person.ibu_id != mother.id
            ):
                raise HTTPException(
                    409,
                    (
                        f"Hubungan ibu {person.nama} sudah terdaftar "
                        "dan berbeda dengan hasil ekstraksi. "
                        "Perlu konfirmasi sebelum mengubahnya."
                    )
                )

            person.ibu_id = mother.id

        if extracted_person.ayah:
            father_key = extracted_person.ayah.strip().casefold()
            father = person_objects[father_key]

            if person.id == father.id:
                raise HTTPException(
                    400,
                    f"{person.nama} tidak dapat menjadi ayah bagi dirinya sendiri"
                )

            if father.jenis_kelamin != "Laki-laki":
                raise HTTPException(
                    400,
                    f"Jenis kelamin Person {father.nama} harus Laki-laki untuk relasi ayah"
                )

            if (
                person.ayah_id is not None
                and person.ayah_id != father.id
            ):
                raise HTTPException(
                    409,
                    (
                        f"Hubungan ayah {person.nama} sudah terdaftar "
                        "dan berbeda dengan hasil ekstraksi. "
                        "Perlu konfirmasi sebelum mengubahnya."
                    )
                )

            person.ayah_id = father.id

    for relationship in result.relationships:
        if relationship.relationship.strip().casefold() != "anak":
            continue

        parent = person_objects.get(
            relationship.person_1.strip().casefold()
        )
        child = person_objects.get(
            relationship.person_2.strip().casefold()
        )
        if parent is not None and child is not None:
            assign_parent_link(parent, child)


# =====================================
# SAVE ASSET DATA
# =====================================

def save_asset_data(db: Session, result, person_objects):
    for extracted_asset in result.harta:
        if not extracted_asset.jenis_aset:
            raise HTTPException(
                400,
                (
                    f"Jenis aset '{extracted_asset.nama_aset}' belum diisi. "
                    "Lengkapi data sebelum menyetujui draft."
                )
            )

        owner_id = None
        manager_id = None

        if extracted_asset.pemilik:
            owner_key = extracted_asset.pemilik.strip().casefold()
            owner = person_objects.get(owner_key)

            if not owner:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Pemilik aset '{extracted_asset.nama_aset}' "
                        f"dengan nama '{extracted_asset.pemilik}' "
                        "tidak ditemukan dalam hasil ekstraksi keluarga"
                    )
                )

            owner_id = owner.id

        if extracted_asset.pengelola:
            manager_key = extracted_asset.pengelola.strip().casefold()
            manager = person_objects.get(manager_key)

            if not manager:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Pengelola aset '{extracted_asset.nama_aset}' "
                        f"dengan nama '{extracted_asset.pengelola}' "
                        "tidak ditemukan dalam hasil ekstraksi keluarga"
                    )
                )

            manager_id = manager.id

        asal_usul = extracted_asset.asal_usul
        if extracted_asset.evidence is not None:
            asal_record = {
                "origin": asal_usul,
                "evidence": extracted_asset.evidence
            }
            asal_usul = json.dumps(
                asal_record,
                ensure_ascii=False
            )
        elif isinstance(asal_usul, (dict, list)):
            asal_usul = json.dumps(asal_usul, ensure_ascii=False)

        asset = Asset(
            nama_aset=extracted_asset.nama_aset,
            jenis_aset=extracted_asset.jenis_aset,
            kategori=extracted_asset.kategori,
            lokasi=extracted_asset.lokasi,
            deskripsi=extracted_asset.deskripsi,
            asal_usul=asal_usul,
            pemilik_id=owner_id,
            pengelola_id=manager_id,
            status="belum diverifikasi",
            sumber_informasi="Cerita pengguna"
        )

        db.add(asset)

    db.flush()


# =====================================
# SAVE GENERIC FAMILY RELATIONSHIPS
# =====================================

def save_family_relationship_data(db: Session, result, person_objects):
    seen_relationships = set()
    for relationship in result.relationships:
        person_1_name = relationship.person_1
        person_2_name = relationship.person_2
        relationship_name = relationship.relationship
        evidence = relationship.evidence

        if not all([person_1_name, person_2_name, relationship_name]):
            raise HTTPException(
                400,
                "Relasi keluarga harus memuat person_1, person_2, dan relationship"
            )

        person_1 = person_objects.get(str(person_1_name).strip().casefold())
        person_2 = person_objects.get(str(person_2_name).strip().casefold())

        if not person_1 or not person_2:
            raise HTTPException(
                400,
                "Relasi keluarga memuat person yang tidak ada dalam pemetaan"
            )

        if person_1.id == person_2.id:
            raise HTTPException(
                400,
                "Seseorang tidak dapat berhubungan dengan dirinya sendiri"
            )

        relationship_type = relationship_name.strip().casefold()
        relationship_key = (
            person_1.id,
            person_2.id,
            relationship_type
        )
        if relationship_key in seen_relationships:
            raise HTTPException(
                400,
                "Hasil ekstraksi memuat relasi keluarga duplikat"
            )
        seen_relationships.add(relationship_key)

        evidence_text = (
            json.dumps(evidence, ensure_ascii=False)
            if isinstance(evidence, (dict, list))
            else evidence
        )

        existing = db.query(FamilyRelationship).filter(
            FamilyRelationship.person_1_id == person_1.id,
            FamilyRelationship.person_2_id == person_2.id,
            FamilyRelationship.jenis_hubungan == relationship_type
        ).first()
        if existing:
            continue

        db.add(FamilyRelationship(
            person_1_id=person_1.id,
            person_2_id=person_2.id,
            jenis_hubungan=relationship_type,
            evidence=evidence_text,
            status_verifikasi="belum diverifikasi"
        ))

    db.flush()


# =====================================
# APPROVE EXTRACTION DRAFT
# =====================================

def approve_extraction_draft(db: Session, draft_id: int):
    try:
        db_draft = (
            db.query(ExtractionDraft)
            .filter(ExtractionDraft.id == draft_id)
            .with_for_update()
            .populate_existing()
            .first()
        )

        if not db_draft:
            raise HTTPException(404, "Draft ekstraksi tidak ditemukan")

        if db_draft.status != "menunggu_review":
            raise HTTPException(400, "Draft sudah pernah diproses")

        if not db_draft.hasil_ekstraksi:
            raise HTTPException(400, "Hasil ekstraksi belum tersedia")

        result = validate_extraction_result(
            db_draft.hasil_ekstraksi
        )

        # Validasi hubungan dan kelengkapan data
        validate_family_data(result)

        # Gunakan pemetaan untuk menentukan Person
        person_objects = validate_saved_person_mapping(
            db,
            db_draft,
            result
        )

        # Hubungkan ibu dan ayah
        link_family_relationships(
            result,
            person_objects
        )

        # Validasi siklus hubungan keluarga
        for person in person_objects.values():
            if creates_cycle(
                db,
                person.id,
                person.ibu_id,
                person.ayah_id
            ):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Hubungan keluarga {person.nama} "
                        "menyebabkan siklus dalam silsilah keluarga"
                    )
                )

        # Simpan relasi keluarga lain yang belum diverifikasi
        save_family_relationship_data(
            db,
            result,
            person_objects
        )

        # Simpan harta
        save_asset_data(
            db,
            result,
            person_objects
        )

        # Tandai draft selesai
        db_draft.status = "disetujui"

        db.commit()
        db.refresh(db_draft)

        return db_draft

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        db.rollback()
        logger.exception(
            "Approval extraction draft %s gagal",
            draft_id
        )
        raise HTTPException(
            status_code=500,
            detail="Gagal menyimpan hasil ekstraksi; transaksi dibatalkan"
        )


# =====================================
# REJECT EXTRACTION DRAFT
# =====================================

def reject_extraction_draft(db: Session, draft_id: int):
    db_draft = get_extraction_draft_for_update(db, draft_id)

    if not db_draft:
        raise HTTPException(404, "Draft ekstraksi tidak ditemukan")

    if db_draft.status != "menunggu_review":
        raise HTTPException(400, "Draft sudah pernah diproses")

    db_draft.status = "ditolak"

    try:
        db.commit()
        db.refresh(db_draft)
    except Exception:
        db.rollback()
        raise

    return db_draft


# =====================================
# DELETE EXTRACTION DRAFT
# =====================================

def delete_extraction_draft(db: Session, draft_id: int):
    db_draft = get_extraction_draft_for_update(db, draft_id)

    if not db_draft:
        raise HTTPException(404, "Draft ekstraksi tidak ditemukan")

    db.delete(db_draft)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return db_draft