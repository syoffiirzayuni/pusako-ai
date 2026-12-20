
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.extraction import (
    ExtractionDraftCreate,
    ExtractionDraftUpdate,
    ExtractionDraftResponse,
    ExtractionPersonMappingUpdate,
    PersonMatchesResponse
)

from app.crud.extraction import (
    create_extraction_draft,
    get_all_extraction_drafts,
    get_extraction_draft_by_id,
    update_extraction_draft,
    approve_extraction_draft,
    reject_extraction_draft,
    delete_extraction_draft,
    get_extraction_person_matches,
    save_extraction_person_mapping
)

from app.services.harato_ai import classify_asset
from app.services.ranji_ai import extract_ranji

logger = logging.getLogger(__name__)

_CLASSIFICATION_CATEGORY_MAP = {
    "pusako_tinggi": "Pusako Tinggi",
    "pusako_randah": "Pusako Rendah",
    "belum_dapat_ditentukan": "Belum Diklasifikasikan",
}


async def _classify_draft_assets(db: Session, draft):
    hasil = draft.hasil_ekstraksi
    if not isinstance(hasil, dict):
        return

    harta = hasil.get("harta")
    if not isinstance(harta, list) or not harta:
        return

    updated_harta = []
    changed = False

    for item in harta:
        if not isinstance(item, dict):
            updated_harta.append(item)
            continue

        existing_category = item.get("kategori")
        if existing_category in {"Pusako Tinggi", "Pusako Rendah"}:
            updated_harta.append(item)
            continue

        asset_name = str(item.get("nama_aset") or "").strip()
        evidence = str(item.get("evidence") or "").strip()
        parts = [f"Aset: {asset_name}."] if asset_name else []
        if evidence:
            parts.append(f"Bukti cerita: {evidence}")
        if draft.cerita:
            parts.append(f"Konteks cerita Ranji: {draft.cerita.strip()}")
        classification_story = " ".join(parts).strip()[:20000]

        next_item = dict(item)
        if len(classification_story) >= 10:
            try:
                classification = await classify_asset(classification_story)
                label = classification.get("classification", "belum_dapat_ditentukan")
                next_item["kategori"] = _CLASSIFICATION_CATEGORY_MAP.get(
                    label, "Belum Diklasifikasikan"
                )
                origin_record = (
                    dict(next_item["asal_usul"])
                    if isinstance(next_item.get("asal_usul"), dict)
                    else {"origin": next_item.get("asal_usul")}
                )
                if next_item.get("evidence") is not None:
                    origin_record.setdefault("evidence", next_item.get("evidence"))
                origin_record["classification"] = {
                    "label": label,
                    "insufficient_evidence": bool(
                        classification.get("insufficient_evidence", True)
                    ),
                    "summary": classification.get("summary"),
                }
                next_item["asal_usul"] = origin_record
                changed = True
            except Exception as error:
                logger.warning(
                    "Klasifikasi otomatis aset '%s' pada draft %s gagal: %s",
                    asset_name,
                    draft.id,
                    error,
                )
                next_item["kategori"] = "Belum Diklasifikasikan"
                changed = True
        else:
            next_item["kategori"] = "Belum Diklasifikasikan"
            changed = True

        updated_harta.append(next_item)

    if changed:
        updated_hasil = dict(hasil)
        updated_hasil["harta"] = updated_harta
        draft.hasil_ekstraksi = updated_hasil
        db.commit()
        db.refresh(draft)


router = APIRouter(
    prefix="/extraction-drafts",
    tags=["Extraction Draft"]
)


# =====================================
# CREATE EXTRACTION DRAFT
# =====================================

@router.post(
    "/",
    response_model=ExtractionDraftResponse,
    status_code=201
)
def create_draft(
    draft: ExtractionDraftCreate,
    db: Session = Depends(get_db)
):
    return create_extraction_draft(db, draft)


# =====================================
# GET ALL EXTRACTION DRAFTS
# =====================================

@router.get(
    "/",
    response_model=list[ExtractionDraftResponse]
)
def get_all_drafts(
    db: Session = Depends(get_db)
):
    return get_all_extraction_drafts(db)


# =====================================
# GET EXTRACTION DRAFT DETAIL
# =====================================

@router.get(
    "/{draft_id}",
    response_model=ExtractionDraftResponse
)
def get_draft_detail(
    draft_id: int,
    db: Session = Depends(get_db)
):
    draft = get_extraction_draft_by_id(db, draft_id)

    if not draft:
        raise HTTPException(
            status_code=404,
            detail="Draft ekstraksi tidak ditemukan"
        )

    return draft


# =====================================
# RUN AI EXTRACTION
# =====================================

@router.post(
    "/{draft_id}/extract",
    response_model=ExtractionDraftResponse
)
async def run_ai_extraction(
    draft_id: int,
    db: Session = Depends(get_db)
):
    # Ambil draft
    draft = get_extraction_draft_by_id(db, draft_id)

    if not draft:
        raise HTTPException(
            status_code=404,
            detail="Draft ekstraksi tidak ditemukan"
        )

    # Pastikan draft masih menunggu review
    if draft.status != "menunggu_review":
        raise HTTPException(
            status_code=400,
            detail="Ekstraksi hanya dapat dilakukan pada draft yang menunggu review"
        )

    try:
        hasil = await extract_ranji(draft.cerita)
    except RuntimeError as e:
        raise HTTPException(
            status_code=502,
            detail=f"Gagal melakukan ekstraksi AI: {str(e)}"
        ) from e
    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=str(e)
        ) from e

    # Simpan hasil AI ke Extraction Draft
    # Tidak langsung menyimpan ke tabel Person atau Asset
    draft_update = ExtractionDraftUpdate(
        hasil_ekstraksi=hasil
    )

    return update_extraction_draft(
        db,
        draft_id,
        draft_update
    )


# =====================================
# GET PERSON MATCHES
# =====================================

@router.get(
    "/{draft_id}/person-matches",
    response_model=PersonMatchesResponse
)
def get_person_matches(
    draft_id: int,
    db: Session = Depends(get_db)
):
    return get_extraction_person_matches(db, draft_id)


# =====================================
# SAVE PERSON MAPPING
# =====================================

@router.put(
    "/{draft_id}/person-mapping",
    response_model=ExtractionDraftResponse
)
def save_person_mapping(
    draft_id: int,
    mapping_data: ExtractionPersonMappingUpdate,
    db: Session = Depends(get_db)
):
    return save_extraction_person_mapping(
        db,
        draft_id,
        mapping_data
    )


# =====================================
# UPDATE EXTRACTION DRAFT
# =====================================

@router.put(
    "/{draft_id}",
    response_model=ExtractionDraftResponse
)
def update_draft(
    draft_id: int,
    draft: ExtractionDraftUpdate,
    db: Session = Depends(get_db)
):
    return update_extraction_draft(db, draft_id, draft)


# =====================================
# APPROVE EXTRACTION DRAFT
# =====================================

@router.post(
    "/{draft_id}/approve",
    response_model=ExtractionDraftResponse
)
async def approve_draft(
    draft_id: int,
    db: Session = Depends(get_db)
):
    draft = get_extraction_draft_by_id(db, draft_id)
    if draft and draft.status == "menunggu_review" and draft.hasil_ekstraksi:
        await _classify_draft_assets(db, draft)
    return approve_extraction_draft(db, draft_id)


# =====================================
# REJECT EXTRACTION DRAFT
# =====================================

@router.post(
    "/{draft_id}/reject",
    response_model=ExtractionDraftResponse
)
def reject_draft(
    draft_id: int,
    db: Session = Depends(get_db)
):
    return reject_extraction_draft(db, draft_id)


# =====================================
# DELETE EXTRACTION DRAFT
# =====================================

@router.delete("/{draft_id}")
def delete_draft(
    draft_id: int,
    db: Session = Depends(get_db)
):
    delete_extraction_draft(db, draft_id)

    return {
        "success": True,
        "message": "Draft ekstraksi berhasil dihapus"
    }
