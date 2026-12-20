import json
from typing import Iterable

from sqlalchemy.orm import Session

from app.models.extraction import ExtractionDraft
from app.models.musyawarah import Musyawarah


def _to_int_set(values) -> set[int]:
    if not isinstance(values, (list, tuple, set)):
        return set()
    return {item for item in values if isinstance(item, int) and not isinstance(item, bool)}


def get_story_session(db: Session, story_id: int) -> dict[str, set[int]]:
    draft = (
        db.query(ExtractionDraft)
        .filter(ExtractionDraft.id == story_id)
        .first()
    )
    if not draft or not isinstance(draft.hasil_ekstraksi, dict):
        return {
            "person_ids": set(),
            "asset_ids": set(),
            "relationship_ids": set(),
        }

    session_meta = draft.hasil_ekstraksi.get("_session")
    if not isinstance(session_meta, dict):
        return {
            "person_ids": set(),
            "asset_ids": set(),
            "relationship_ids": set(),
        }

    return {
        "person_ids": _to_int_set(session_meta.get("person_ids")),
        "asset_ids": _to_int_set(session_meta.get("asset_ids")),
        "relationship_ids": _to_int_set(session_meta.get("relationship_ids")),
    }


def attach_story_session_ids(
    draft: ExtractionDraft,
    person_ids: Iterable[int] = (),
    asset_ids: Iterable[int] = (),
    relationship_ids: Iterable[int] = (),
) -> None:
    current_hasil = dict(draft.hasil_ekstraksi) if isinstance(draft.hasil_ekstraksi, dict) else {}
    current_meta = current_hasil.get("_session")
    if not isinstance(current_meta, dict):
        current_meta = {}

    merged_persons = sorted(_to_int_set(current_meta.get("person_ids")) | _to_int_set(list(person_ids)))
    merged_assets = sorted(_to_int_set(current_meta.get("asset_ids")) | _to_int_set(list(asset_ids)))
    merged_relationships = sorted(
        _to_int_set(current_meta.get("relationship_ids")) | _to_int_set(list(relationship_ids))
    )

    current_hasil["_session"] = {
        "story_id": draft.id,
        "person_ids": merged_persons,
        "asset_ids": merged_assets,
        "relationship_ids": merged_relationships,
    }
    draft.hasil_ekstraksi = current_hasil


def append_story_person_id(db: Session, story_id: int, person_id: int) -> None:
    draft = (
        db.query(ExtractionDraft)
        .filter(ExtractionDraft.id == story_id)
        .first()
    )
    if not draft:
        return
    attach_story_session_ids(draft, person_ids=[person_id])
    db.commit()


def append_story_asset_id(db: Session, story_id: int, asset_id: int) -> None:
    draft = (
        db.query(ExtractionDraft)
        .filter(ExtractionDraft.id == story_id)
        .first()
    )
    if not draft:
        return
    attach_story_session_ids(draft, asset_ids=[asset_id])
    db.commit()


def musyawarah_matches_story(meeting: Musyawarah, story_id: int) -> bool:
    raw = meeting.deskripsi
    if not isinstance(raw, str):
        return False
    trimmed = raw.strip()
    if not (trimmed.startswith("{") and trimmed.endswith("}")):
        return False
    try:
        parsed = json.loads(trimmed)
    except ValueError:
        return False
    if not isinstance(parsed, dict):
        return False
    return parsed.get("storyId") == story_id
