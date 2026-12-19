
import os
import re
import unicodedata

import requests
from dotenv import load_dotenv

from app.prompts import SYSTEM_PROMPT
from app.schemas import (
    Asset,
    ClarificationQuestion,
    ExtractionResponse,
    FamilyRelationship,
    Person,
    PusakoAssessment,
    ReportedFact,
)


load_dotenv()

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
).rstrip("/")

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b"
)

OLLAMA_TIMEOUT = 300

_ASSET_TYPES = (
    "sawah",
    "rumah",
    "kebun",
    "ladang",
    "tanah",
    "emas",
    "kerbau",
    "sapi",
    "ternak",
    "kolam",
    "bangunan",
    "perhiasan",
)
_ASSET_PATTERN = re.compile(
    r"\b(?:(?:sebidang|sebuah|satu|beberapa)\s+)?("
    + "|".join(sorted(_ASSET_TYPES, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)
_NAME_PATTERN = (
    r"[A-ZÀ-ÖØ-Þ][\w'’-]*(?:\s+[A-ZÀ-ÖØ-Þ][\w'’-]*){0,2}"
)
_RELATION_TERMS = (
    "ibu",
    "ayah",
    "bapak",
    "nenek",
    "kakek",
    "mamak",
    "paman",
    "bibi",
    "saudara",
    "kakak",
    "adik",
    "anak",
    "istri",
    "suami",
)
_NON_PERSON_NAMES = {
    "memiliki",
    "mempunyai",
    "mengelola",
    "dikelola",
    "diwariskan",
    "mewariskan",
    "diwarisi",
    "dibeli",
    "diberikan",
    "keluarga",
    "sawah",
    "rumah",
    "kebun",
    "ladang",
    "tanah",
    "harta",
    "aset",
    "kami",
    "saya",
    "mereka",
    "dari",
    "oleh",
}
_NON_ASSET_NAMES = {
    "memiliki",
    "mempunyai",
    "mengelola",
    "dikelola",
    "diwariskan",
    "mewariskan",
    "diwarisi",
    "dibeli",
    "diberikan",
    "keluarga",
    "kami",
    "saya",
    "mereka",
    "dari",
    "oleh",
}


def normalize_text(value: str) -> str:
    """Merapikan spasi tanpa mengubah isi kalimat."""
    return " ".join(value.split())


def _normalize_for_match(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    characters = []
    for character in value:
        category = unicodedata.category(character)
        if character.isspace() or category[0] in {"P", "C", "Z"}:
            characters.append(" ")
        else:
            characters.append(character)
    return " ".join("".join(characters).split())


def _contains_text(text: str, phrase: str) -> bool:
    normalized_text = _normalize_for_match(text)
    normalized_phrase = _normalize_for_match(phrase)
    return bool(normalized_phrase) and (
        f" {normalized_phrase} " in f" {normalized_text} "
    )


def _supports_owner_relationship(owner: str, evidence: str) -> bool:
    normalized_evidence = _normalize_for_match(evidence)
    normalized_owner = _normalize_for_match(owner)
    if not normalized_owner:
        return False
    owner_pattern = re.escape(normalized_owner)
    negative_patterns = (
        rf"\b(?:tidak|bukan|belum)\s+(?:milik|dimiliki|pemilik)\s+"
        rf"(?:oleh\s+)?{owner_pattern}\b",
        rf"\b{owner_pattern}\s+(?:tidak|bukan|belum)\s+"
        rf"(?:memiliki|mempunyai|punya)\b",
    )
    if any(re.search(pattern, normalized_evidence) for pattern in negative_patterns):
        return False
    positive_patterns = (
        rf"\b{owner_pattern}\s+(?:(?:adalah|yang)\s+)?"
        rf"(?:memiliki|mempunyai|punya|pemilik)\b",
        rf"\b(?:milik|dimiliki|pemilik)\s+(?:oleh\s+)?"
        rf"{owner_pattern}\b",
    )
    return any(re.search(pattern, normalized_evidence) for pattern in positive_patterns)


def _supports_manager_relationship(manager: str, evidence: str) -> bool:
    normalized_evidence = _normalize_for_match(evidence)
    normalized_manager = _normalize_for_match(manager)
    if not normalized_manager:
        return False
    manager_pattern = re.escape(normalized_manager)
    management_verbs = (
        "dikelola|diurus|digarap|dirawat|dimanfaatkan|"
        "mengelola|mengurus|menggarap|merawat|memanfaatkan"
    )
    negative_patterns = (
        rf"\b(?:tidak|bukan|belum)\s+(?:dikelola|diurus|digarap|dirawat)"
        rf"\s+(?:oleh\s+)?{manager_pattern}\b",
        rf"\b{manager_pattern}\s+(?:tidak|bukan|belum)\s+"
        rf"(?:mengelola|mengurus|menggarap|merawat)\b",
    )
    if any(re.search(pattern, normalized_evidence) for pattern in negative_patterns):
        return False
    positive_patterns = (
        rf"\b(?:{management_verbs})\s+(?:oleh\s+)?{manager_pattern}\b",
        rf"\b{manager_pattern}\s+(?:yang\s+)?"
        rf"(?:mengelola|mengurus|menggarap|merawat|memanfaatkan)\b",
    )
    return any(re.search(pattern, normalized_evidence) for pattern in positive_patterns)


def _relationship_is_negated(evidence: str, relationship: str) -> bool:
    normalized_evidence = _normalize_for_match(evidence)
    relation_terms = [
        term
        for term in _RELATION_TERMS
        if _contains_text(relationship, term)
    ]
    return any(
        re.search(
            rf"\b(?:tidak|bukan|belum)\b(?:\s+\w+){{0,4}}\s+"
            rf"\b{re.escape(term)}\b",
            normalized_evidence,
        )
        or re.search(
            rf"\b{re.escape(term)}\b(?:\s+\w+){{0,4}}\s+"
            rf"\b(?:tidak|bukan|belum)\b",
            normalized_evidence,
        )
        for term in relation_terms
    )


def split_sentences(story: str) -> list[str]:
    """Memisahkan cerita menjadi kalimat."""
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", story.strip())
        if sentence.strip()
    ]


def _asset_key(name: str) -> str:
    normalized = _normalize_for_match(name)
    words = [
        word for word in normalized.split()
        if word not in {
            "sebidang",
            "sebuah",
            "satu",
            "beberapa",
            "aset",
            "harta",
            "tersebut",
            "itu",
            "ini",
        }
    ]
    known_types = [word for word in words if word in _ASSET_TYPES]
    if len(known_types) == 1:
        return known_types[0]
    return " ".join(words)


def _extract_asset_mentions(text: str) -> list[tuple[str, str]]:
    mentions = []
    seen = set()
    for match in _ASSET_PATTERN.finditer(text):
        name = match.group(1).casefold()
        if name in seen:
            continue
        seen.add(name)
        mentions.append((name, match.group(0).strip()))
    return mentions


def _extract_origin_from_sentence(
    sentence: str,
) -> tuple[str | None, str | None]:
    if re.search(
        r"\b(?:tidak|bukan|belum)(?:\s+\w+){0,2}\s+"
        r"(?:diwariskan|diwarisi|warisan|mewariskan|dibeli|membeli|diberikan|hibah)\b"
        r"|\b(?:bukan|tidak)\s+(?:merupakan\s+)?warisan\b",
        sentence,
        re.IGNORECASE,
    ):
        return None, None
    pattern = (
        r"\b("
        r"(?:diwariskan|diwarisi)\s+(?:dari|oleh)\s+[^.!?;,]+"
        r"|(?:merupakan\s+)?warisan\s+dari\s+[^.!?;,]+"
        r"|berasal\s+dari\s+warisan\s+[^.!?;,]+"
        r"|menerima\s+warisan\s+dari\s+[^.!?;,]+"
        r"|dibeli(?:\s+oleh)?\s+[^.!?;,]+"
        r"|diberikan(?:\s+oleh)?\s+[^.!?;,]+"
        r"|mewariskan\s+[^.!?;,]+"
        r")"
    )
    match = re.search(pattern, sentence, re.IGNORECASE)
    if not match:
        return None, None
    origin = match.group(1).strip()
    if origin.casefold().startswith("berasal dari warisan"):
        origin = " ".join(origin.split()[2:])
    return origin, sentence.strip()


def find_origin(story: str) -> tuple[str | None, str | None]:
    """Mengambil pola asal-usul eksplisit pertama untuk kompatibilitas."""
    for sentence in split_sentences(story):
        origin, evidence = _extract_origin_from_sentence(sentence)
        if origin:
            return origin, evidence
    return None, None


def _extract_manager_from_sentence(
    sentence: str,
) -> tuple[str | None, str | None]:
    passive = re.search(
        r"\b(?:dikelola|diurus|digarap|dirawat)\s+(?:oleh\s+)?"
        r"(.+?)(?=\s+(?:untuk|agar|supaya|karena|dengan)\b|[,.;!?]|$)",
        sentence,
        re.IGNORECASE,
    )
    if passive:
        manager = passive.group(1).strip()
        if manager and _supports_manager_relationship(manager, sentence):
            return manager, sentence.strip()

    active = re.search(
        r"\b((?:keluarga(?:\s+(?:ibu|ayah)\s+saya|\s+(?:kami|saya))?)|"
        r"(?:Pak|Bapak|Bu|Ibu)\s+[A-ZÀ-ÖØ-Þ][\w'’.-]*"
        r"(?:\s+[A-ZÀ-ÖØ-Þ][\w'’.-]*)?|kami|saya)"
        r"\s+(?:mengelola|mengurus|menggarap|merawat)\b",
        sentence,
    )
    if active and _supports_manager_relationship(active.group(1), sentence):
        return active.group(1).strip(), sentence.strip()
    return None, None


def find_manager(story: str) -> tuple[str | None, str | None]:
    """Mengambil pengelola dari pernyataan pengelolaan yang eksplisit."""
    for sentence in split_sentences(story):
        manager, evidence = _extract_manager_from_sentence(sentence)
        if manager:
            return manager, evidence
    return None, None


def _is_plausible_person_name(name: str) -> bool:
    normalized = _normalize_for_match(name)
    words = normalized.split()
    return bool(words) and not any(
        word in _NON_PERSON_NAMES for word in words
    )


def _is_plausible_asset_name(name: str) -> bool:
    words = _asset_key(name).split()
    return bool(words) and not all(
        word in _NON_ASSET_NAMES for word in words
    )


def _extract_people_from_story(story: str):
    people_by_name = {}

    def add(name: str, evidence: str, relationship: str | None = None):
        name = normalize_text(name.strip(" ,.;:!?"))
        if not _is_plausible_person_name(name):
            return
        key = _normalize_for_match(name)
        current = people_by_name.get(key)
        if current is None or (relationship and not current.relationship_to_user):
            people_by_name[key] = Person(
                name=name,
                relationship_to_user=relationship,
                evidence=evidence.strip(),
            )

    self_pattern = re.compile(
        rf"(?i:\b(?:nama\s+saya(?:\s+(?:bernama|adalah))?"
        rf"|saya\s+(?:bernama|adalah)))\s+"
        rf"(?P<name>{_NAME_PATTERN})"
    )
    for match in self_pattern.finditer(story):
        add(match.group("name"), match.group(0))

    relative_pattern = re.compile(
        rf"(?P<relationship>(?i:{'|'.join(_RELATION_TERMS)}))\s+saya\s+"
        rf"(?:(?i:bernama|adalah)\s+)?(?P<name>{_NAME_PATTERN})"
    )
    for match in relative_pattern.finditer(story):
        relationship = match.group("relationship").casefold()
        if _relationship_is_negated(match.group(0), relationship):
            continue
        add(
            match.group("name"),
            match.group(0),
            relationship,
        )

    possessive_relative_pattern = re.compile(
        rf"(?i:\bsaya\s+(?:memiliki|mempunyai)\s+)"
        rf"(?P<relationship>(?i:{'|'.join(_RELATION_TERMS)}))\s+"
        rf"(?:(?i:bernama|adalah)\s+)?(?P<name>{_NAME_PATTERN})"
    )
    for match in possessive_relative_pattern.finditer(story):
        add(
            match.group("name"),
            match.group(0),
            match.group("relationship").casefold(),
        )

    named_kinship_pattern = re.compile(
        rf"(?i:\b(?:{'|'.join(_RELATION_TERMS)}))\s+"
        rf"(?P<name>{_NAME_PATTERN})"
    )
    for match in named_kinship_pattern.finditer(story):
        add(match.group("name"), match.group(0))

    title_pattern = re.compile(
        rf"(?i:\b(?:Pak|Bapak|Bu|Ibu))\s+"
        rf"(?P<name>{_NAME_PATTERN})"
    )
    for match in title_pattern.finditer(story):
        add(
            f"{match.group(0).split()[0]} {match.group('name')}",
            match.group(0),
        )

    return list(people_by_name.values())


def _extract_relationships_from_story(
    story: str,
    people: list[Person],
) -> list[FamilyRelationship]:
    user_name_match = re.search(
        rf"(?i:\b(?:nama\s+saya(?:\s+(?:bernama|adalah))?"
        rf"|saya\s+(?:bernama|adalah)))\s+"
        rf"(?P<name>{_NAME_PATTERN})",
        story,
    )
    if not user_name_match:
        return []
    user_name = user_name_match.group("name").strip(" ,.;:!?")
    known_names = {
        _normalize_for_match(person.name): person.name for person in people
    }

    relationships = []
    seen = set()
    relative_pattern = re.compile(
        rf"(?P<relationship>(?i:{'|'.join(_RELATION_TERMS)}))\s+saya\s+"
        rf"(?:(?i:bernama|adalah)\s+)?(?P<name>{_NAME_PATTERN})"
    )
    for match in relative_pattern.finditer(story):
        relationship_term = match.group("relationship").casefold()
        if _relationship_is_negated(match.group(0), relationship_term):
            continue
        name = match.group("name").strip(" ,.;:!?")
        key = (
            _normalize_for_match(user_name),
            _normalize_for_match(name),
            relationship_term,
        )
        if _normalize_for_match(name) not in known_names or key in seen:
            continue
        relationships.append(FamilyRelationship(
            person_1=user_name,
            person_2=known_names[_normalize_for_match(name)],
            relationship=relationship_term,
            evidence=match.group(0).strip(),
        ))
        seen.add(key)

    possessive_relative_pattern = re.compile(
        rf"(?i:\bsaya\s+(?:memiliki|mempunyai)\s+)"
        rf"(?P<relationship>(?i:{'|'.join(_RELATION_TERMS)}))\s+"
        rf"(?:(?i:bernama|adalah)\s+)?(?P<name>{_NAME_PATTERN})"
    )
    for match in possessive_relative_pattern.finditer(story):
        relationship_term = match.group("relationship").casefold()
        if _relationship_is_negated(match.group(0), relationship_term):
            continue
        name = match.group("name").strip(" ,.;:!?")
        key = (
            _normalize_for_match(user_name),
            _normalize_for_match(name),
            relationship_term,
        )
        if _normalize_for_match(name) not in known_names or key in seen:
            continue
        relationships.append(FamilyRelationship(
            person_1=user_name,
            person_2=known_names[_normalize_for_match(name)],
            relationship=match.group("relationship").casefold(),
            evidence=match.group(0).strip(),
        ))
        seen.add(key)

    explicit_pattern = re.compile(
        rf"(?:(?i:{'|'.join(_RELATION_TERMS)})\s+)?"
        rf"(?P<person_1>{_NAME_PATTERN})\s+"
        rf"(?i:merupakan|adalah)\s+"
        rf"(?P<relationship>(?i:{'|'.join(_RELATION_TERMS)}))\s+dari\s+"
        rf"(?P<person_2>{_NAME_PATTERN})"
    )
    for match in explicit_pattern.finditer(story):
        person_1 = match.group("person_1").strip(" ,.;:!?")
        person_2 = match.group("person_2").strip(" ,.;:!?")
        evidence = match.group(0).strip()
        relationship = match.group("relationship").casefold() + " dari"
        key = (
            _normalize_for_match(person_1),
            _normalize_for_match(person_2),
            _normalize_for_match(relationship),
        )
        if (
            _normalize_for_match(person_1) not in known_names
            or _normalize_for_match(person_2) not in known_names
            or key in seen
            or _relationship_is_negated(evidence, relationship)
        ):
            continue
        relationships.append(FamilyRelationship(
            person_1=known_names[_normalize_for_match(person_1)],
            person_2=known_names[_normalize_for_match(person_2)],
            relationship=relationship,
            evidence=evidence,
        ))
        seen.add(key)

    return relationships


def _extract_owner_from_sentence(
    sentence: str,
) -> tuple[str | None, str | None]:
    owner_pattern = (
        r"(?:keluarga(?:\s+(?:(?:ibu|ayah)(?:\s+saya)?|kami|saya))?"
        r"|kami|saya)"
    )
    patterns = (
        rf"\b(?P<owner>{owner_pattern})\s+(?:memiliki|mempunyai)\b",
        rf"\b(?:milik|dimiliki\s+oleh)\s+(?P<owner>{owner_pattern})\b",
    )
    for pattern in patterns:
        match = re.search(pattern, sentence, re.IGNORECASE)
        if match:
            return match.group("owner").strip(), sentence.strip()
    return None, None


def _merge_people(model_people: list[Person], story: str) -> list[Person]:
    people_by_name = {}
    for person in model_people:
        if not _is_plausible_person_name(person.name):
            continue
        people_by_name[_normalize_for_match(person.name)] = person

    for person in _extract_people_from_story(story):
        key = _normalize_for_match(person.name)
        current = people_by_name.get(key)
        if current is None:
            people_by_name[key] = person
        else:
            people_by_name[key] = current.model_copy(update={
                "name": person.name,
                "relationship_to_user": (
                    person.relationship_to_user
                    or current.relationship_to_user
                ),
                "evidence": person.evidence,
            })
    return list(people_by_name.values())


def _merge_relationships(
    model_relationships: list[FamilyRelationship],
    story: str,
    people: list[Person],
) -> list[FamilyRelationship]:
    relationships = []
    seen = set()
    for relationship in [*model_relationships, *_extract_relationships_from_story(story, people)]:
        key = (
            _normalize_for_match(relationship.person_1),
            _normalize_for_match(relationship.person_2),
            _normalize_for_match(relationship.relationship),
        )
        if key not in seen:
            relationships.append(relationship)
            seen.add(key)
    return relationships


def _merge_assets(model_assets: list[Asset], story: str) -> list[Asset]:
    assets_by_key = {}
    for sentence in split_sentences(story):
        for name, evidence in _extract_asset_mentions(sentence):
            key = _asset_key(name)
            if key not in assets_by_key:
                display_name = name.capitalize()
                assets_by_key[key] = Asset(
                    name=display_name,
                    name_evidence=evidence,
                    evidence=evidence,
                )

    known_people = {
        _normalize_for_match(person.name)
        for person in _extract_people_from_story(story)
    }
    for asset in model_assets:
        if not _is_plausible_asset_name(asset.name):
            continue
        key = _asset_key(asset.name)
        if not key or _normalize_for_match(asset.name) in known_people:
            continue
        current = assets_by_key.get(key)
        if current is None:
            assets_by_key[key] = asset.model_copy(update={
                "name": asset.name.strip(),
            })
            continue

        updates = {}
        for field in (
            "origin",
            "origin_evidence",
            "reported_owner",
            "reported_owner_evidence",
            "manager",
            "manager_evidence",
        ):
            model_value = getattr(asset, field)
            if model_value is not None:
                updates[field] = model_value
        assets_by_key[key] = current.model_copy(update=updates)

    return list(assets_by_key.values())


def _asset_targets(sentence: str, assets: list[Asset]) -> list[int]:
    mentioned_keys = {
        _asset_key(name) for name, _ in _extract_asset_mentions(sentence)
    }
    matches = [
        index for index, asset in enumerate(assets)
        if _asset_key(asset.name) in mentioned_keys
    ]
    if matches:
        return matches

    if (
        len(assets) == 1
        and re.search(r"\b(?:aset|harta)\s+(?:tersebut|itu|ini)\b", sentence, re.I)
    ):
        return [0]
    return []


def _append_reported_fact(facts: list[ReportedFact], fact: ReportedFact) -> None:
    key = (
        fact.category,
        _normalize_for_match(fact.statement),
        _normalize_for_match(fact.evidence),
    )
    if not any(
        (
            existing.category,
            _normalize_for_match(existing.statement),
            _normalize_for_match(existing.evidence),
        ) == key
        for existing in facts
    ):
        facts.append(fact)


def find_asset_reference(
    story: str,
    assets: list
) -> int | None:
    """Mengembalikan indeks hanya bila cerita menyebut satu jenis aset."""
    story_assets = {name for name, _ in _extract_asset_mentions(story)}
    if len(story_assets) != 1:
        return None
    matches = [
        index for index, asset in enumerate(assets)
        if _asset_key(asset.name) in story_assets
    ]
    return matches[0] if len(matches) == 1 else None


def recover_asset_facts(
    story: str,
    extracted_data: ExtractionResponse
) -> ExtractionResponse:
    """
    Menggabungkan ekstraksi LLM dengan pemulihan fakta berbasis pola
    eksplisit. Atribut hanya dikaitkan ke aset yang dapat diidentifikasi.
    """
    assets = _merge_assets(extracted_data.assets, story)
    people = _merge_people(extracted_data.people, story)
    relationships = _merge_relationships(
        extracted_data.relationships,
        story,
        people,
    )
    reported_facts = list(extracted_data.reported_facts)
    uncertain_points = list(extracted_data.uncertain_points)
    clarification_questions = list(extracted_data.clarification_questions)

    def mark_ambiguous(point: str, question: str) -> None:
        if point not in uncertain_points:
            uncertain_points.append(point)
        if not any(item.question == question for item in clarification_questions):
            clarification_questions.append(ClarificationQuestion(
                question=question,
                reason="Cerita menyebut beberapa aset atau tidak menyebut asetnya secara khusus.",
            ))

    if not assets and re.search(r"\b(?:harta|aset)\b", story, re.IGNORECASE):
        mark_ambiguous(
            "Jenis aset belum disebutkan secara spesifik.",
            "Harta atau aset apa yang dimaksud?",
        )

    updates_by_asset: dict[int, dict[str, str]] = {}
    for sentence in split_sentences(story):
        targets = _asset_targets(sentence, assets)
        owner, owner_evidence = _extract_owner_from_sentence(sentence)
        if owner and targets:
            for index in targets:
                updates_by_asset.setdefault(index, {}).update({
                    "reported_owner": owner,
                    "reported_owner_evidence": owner_evidence,
                })
                _append_reported_fact(reported_facts, ReportedFact(
                    category="ownership",
                    statement=owner,
                    evidence=owner_evidence,
                ))

        origin, origin_evidence = _extract_origin_from_sentence(sentence)
        if origin:
            if len(targets) == 1:
                index = targets[0]
                updates_by_asset.setdefault(index, {}).update({
                    "origin": origin,
                    "origin_evidence": origin_evidence,
                })
                _append_reported_fact(reported_facts, ReportedFact(
                    category="origin",
                    statement=origin,
                    evidence=origin_evidence,
                ))
            else:
                mark_ambiguous(
                    "Asal-usul disebutkan tetapi belum dapat dipastikan aset mana yang dirujuk.",
                    "Asal-usul tersebut merujuk pada aset yang mana?",
                )

        manager, manager_evidence = _extract_manager_from_sentence(sentence)
        if manager:
            if len(targets) == 1:
                index = targets[0]
                updates_by_asset.setdefault(index, {}).update({
                    "manager": manager,
                    "manager_evidence": manager_evidence,
                })
                _append_reported_fact(reported_facts, ReportedFact(
                    category="management",
                    statement=manager,
                    evidence=manager_evidence,
                ))
            else:
                mark_ambiguous(
                    "Pengelolaan disebutkan tetapi belum dapat dikaitkan dengan satu aset tertentu.",
                    "Aset yang mana yang dimaksud dengan pernyataan pengelolaan tersebut?",
                )

    for index, updates in updates_by_asset.items():
        assets[index] = assets[index].model_copy(update=updates)

    updated_data = extracted_data.model_copy(
        update={
            "assets": assets,
            "people": people,
            "relationships": relationships,
            "reported_facts": reported_facts,
            "uncertain_points": uncertain_points,
            "clarification_questions": clarification_questions,
            "pusako_assessment": PusakoAssessment(
                classification="belum_dapat_ditentukan",
                reason="AI1 hanya mengekstraksi fakta; klasifikasi dilakukan oleh AI3.",
            ),
        }
    )

    return ExtractionResponse.model_validate(
        updated_data.model_dump()
    )


def validate_evidence(
    story: str,
    extracted_data: ExtractionResponse
) -> ExtractionResponse:
    """
    Memastikan setiap fakta dan kutipannya benar-benar didukung
    oleh cerita, dengan toleransi aman pada kapitalisasi/tanda baca.
    """
    def evidence_is_in_story(evidence: str | None) -> bool:
        return (
            isinstance(evidence, str)
            and bool(evidence.strip())
            and _contains_text(story, evidence)
        )

    def evidence_mentions_asset(evidence: str, asset: Asset, asset_count: int) -> bool:
        if _contains_text(evidence, asset.name):
            return True
        return (
            asset_count == 1
            and re.search(
                r"\b(?:aset|harta)\s+(?:tersebut|itu|ini)\b",
                evidence,
                re.IGNORECASE,
            ) is not None
        )

    def supports_origin(value: str, evidence: str, asset: Asset, count: int) -> bool:
        origin_in_evidence, _ = _extract_origin_from_sentence(evidence)
        return (
            evidence_is_in_story(evidence)
            and origin_in_evidence is not None
            and evidence_mentions_asset(evidence, asset, count)
            and _contains_text(evidence, value)
        )

    def supports_owner(value: str, evidence: str, asset: Asset, count: int) -> bool:
        return (
            evidence_is_in_story(evidence)
            and _supports_owner_relationship(value, evidence)
            and evidence_mentions_asset(evidence, asset, count)
        )

    def supports_manager(value: str, evidence: str, asset: Asset, count: int) -> bool:
        return (
            evidence_is_in_story(evidence)
            and _supports_manager_relationship(value, evidence)
            and evidence_mentions_asset(evidence, asset, count)
        )

    people = []
    for person in extracted_data.people:
        if (
            not _is_plausible_person_name(person.name)
            or not evidence_is_in_story(person.evidence)
            or not _contains_text(person.evidence, person.name)
        ):
            continue
        relationship = person.relationship_to_user
        if relationship and (
            _relationship_is_negated(person.evidence, relationship)
            or not any(
                _contains_text(person.evidence, term)
                for term in _RELATION_TERMS
                if _contains_text(relationship, term)
            )
        ):
            person = person.model_copy(update={"relationship_to_user": None})
        people.append(person)

    known_people = {
        _normalize_for_match(person.name): person.name for person in people
    }
    user_name_match = re.search(
        rf"(?i:\b(?:nama\s+saya(?:\s+(?:bernama|adalah))?"
        rf"|saya\s+(?:bernama|adalah)))\s+"
        rf"(?P<name>{_NAME_PATTERN})",
        story,
    )
    user_name = (
        _normalize_for_match(
            user_name_match.group("name").strip(" ,.;:!?")
        )
        if user_name_match else None
    )
    relationships = []
    for relationship in extracted_data.relationships:
        first_key = _normalize_for_match(relationship.person_1)
        second_key = _normalize_for_match(relationship.person_2)
        if (
            not evidence_is_in_story(relationship.evidence)
            or first_key not in known_people
            or second_key not in known_people
            or _relationship_is_negated(
                relationship.evidence,
                relationship.relationship,
            )
            or not any(
                _contains_text(relationship.evidence, term)
                for term in _RELATION_TERMS
                if _contains_text(relationship.relationship, term)
            )
        ):
            continue
        names_are_quoted = (
            _contains_text(relationship.evidence, relationship.person_1)
            and _contains_text(relationship.evidence, relationship.person_2)
        )
        user_reference_is_explicit = (
            first_key == user_name
            and _contains_text(relationship.evidence, "saya")
            and _contains_text(relationship.evidence, relationship.person_2)
        )
        if names_are_quoted or user_reference_is_explicit:
            relationships.append(relationship)

    assets = []
    asset_count = len(extracted_data.assets)

    for asset in extracted_data.assets:
        if not _is_plausible_asset_name(asset.name):
            continue
        name_evidence = asset.name_evidence
        if not (
            evidence_is_in_story(name_evidence)
            and _contains_text(name_evidence, asset.name)
        ):
            name_evidence = asset.evidence
        if not (
            evidence_is_in_story(name_evidence)
            and _contains_text(name_evidence, asset.name)
        ):
            mention = next(
                (
                    evidence
                    for name, evidence in _extract_asset_mentions(story)
                    if _asset_key(name) == _asset_key(asset.name)
                ),
                None,
            )
            name_evidence = mention
        if not name_evidence:
            continue

        updates = {
            "name_evidence": name_evidence,
            "evidence": (
                asset.evidence
                if evidence_is_in_story(asset.evidence)
                and _contains_text(asset.evidence, asset.name)
                else name_evidence
            ),
        }

        origin_evidence = asset.origin_evidence or asset.evidence
        if not asset.origin or not supports_origin(
            asset.origin,
            origin_evidence,
            asset,
            asset_count,
        ):
            updates.update({"origin": None, "origin_evidence": None})
        else:
            updates["origin_evidence"] = origin_evidence

        owner_evidence = asset.reported_owner_evidence or asset.evidence
        if not asset.reported_owner or not supports_owner(
            asset.reported_owner,
            owner_evidence,
            asset,
            asset_count,
        ):
            updates.update({
                "reported_owner": None,
                "reported_owner_evidence": None,
            })
        else:
            updates["reported_owner_evidence"] = owner_evidence

        manager_evidence = asset.manager_evidence or asset.evidence
        if not asset.manager or not supports_manager(
            asset.manager,
            manager_evidence,
            asset,
            asset_count,
        ):
            updates.update({"manager": None, "manager_evidence": None})
        else:
            updates["manager_evidence"] = manager_evidence

        assets.append(asset.model_copy(update=updates))

    def fact_is_supported(fact: ReportedFact) -> bool:
        if not evidence_is_in_story(fact.evidence) or not _contains_text(
            fact.evidence,
            fact.statement,
        ):
            return False
        if len(assets) > 1 and fact.category in {"origin", "management"}:
            asset_mentions = [
                asset
                for asset in assets
                if _contains_text(fact.evidence, asset.name)
            ]
            if len(asset_mentions) != 1:
                return False
        category_terms = {}
        if fact.category == "origin":
            return _extract_origin_from_sentence(fact.evidence)[0] is not None
        if fact.category == "ownership":
            return _extract_owner_from_sentence(fact.evidence)[0] is not None
        if fact.category == "management":
            return _extract_manager_from_sentence(fact.evidence)[0] is not None
        pattern = category_terms.get(fact.category)
        return pattern is None or re.search(pattern, fact.evidence, re.IGNORECASE) is not None

    reported_facts = [
        fact for fact in extracted_data.reported_facts if fact_is_supported(fact)
    ]

    resolved_values = set()

    def record_resolved(value: str | None) -> None:
        if isinstance(value, str) and value.strip():
            resolved_values.add(_normalize_for_match(value))

    for person in people:
        record_resolved(person.name)
        record_resolved(person.relationship_to_user)
    for relationship in relationships:
        record_resolved(relationship.person_1)
        record_resolved(relationship.person_2)
        record_resolved(relationship.relationship)
    for asset in assets:
        record_resolved(asset.name)
        record_resolved(asset.origin)
        record_resolved(asset.reported_owner)
        record_resolved(asset.manager)
    for fact in reported_facts:
        record_resolved(fact.statement)

    uncertain_points = []
    seen_uncertain_points = set()
    for point in extracted_data.uncertain_points:
        normalized_point = _normalize_for_match(point)
        if not normalized_point or normalized_point in resolved_values:
            continue
        if normalized_point not in seen_uncertain_points:
            uncertain_points.append(point)
            seen_uncertain_points.add(normalized_point)

    updated_data = extracted_data.model_copy(
        update={
            "assets": assets,
            "people": people,
            "relationships": relationships,
            "reported_facts": reported_facts,
            "uncertain_points": uncertain_points,
        }
    )

    return ExtractionResponse.model_validate(
        updated_data.model_dump()
    )


def extract_story(story: str) -> ExtractionResponse:
    """
    Hybrid Extraction:
    1. LLM membaca dan mengekstraksi cerita.
    2. Rule-based memulihkan fakta yang terlewat.
    3. Validator memeriksa bukti dari cerita pengguna.
    """

    url = f"{OLLAMA_BASE_URL}/api/chat"

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": story
            }
        ],
        "format": ExtractionResponse.model_json_schema(),
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0
        }
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=OLLAMA_TIMEOUT
        )

        response.raise_for_status()

        result = response.json()
        content = result["message"]["content"]

        if not content:
            raise RuntimeError(
                "Model AI memberikan hasil kosong."
            )

        extracted_data = ExtractionResponse.model_validate_json(
            content
        )

        extracted_data = recover_asset_facts(
            story,
            extracted_data
        )

        extracted_data = validate_evidence(
            story,
            extracted_data
        )

        return extracted_data

    except requests.exceptions.ConnectionError as error:
        raise RuntimeError(
            "Tidak dapat terhubung ke Ollama. "
            "Pastikan Ollama sedang berjalan."
        ) from error

    except requests.exceptions.Timeout as error:
        raise RuntimeError(
            "Waktu pemrosesan AI habis."
        ) from error

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            "Terjadi kesalahan saat menghubungi model AI."
        ) from error

    except (KeyError, ValueError, TypeError) as error:
        raise RuntimeError(
            "Respons model AI tidak sesuai format "
            "JSON yang diharapkan."
        ) from error
