
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.extraction import (
    ExtractionDraftCreate,
    ExtractionDraftUpdate,
    ExtractionDraftResponse,
    ExtractionPersonMappingUpdate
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


router = APIRouter(
    prefix="/extraction-drafts",
    tags=["Extraction Draft"]
)


# =====================================
# CREATE EXTRACTION DRAFT
# =====================================

@router.post(
    "/",
    response_model=ExtractionDraftResponse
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
# GET PERSON MATCHES
# =====================================

@router.get("/{draft_id}/person-matches")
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
def approve_draft(
    draft_id: int,
    db: Session = Depends(get_db)
):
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
