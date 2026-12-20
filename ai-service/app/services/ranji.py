
import os
import re
import requests

from dotenv import load_dotenv
from pydantic import ValidationError

from app.prompts_ranji import RANJI_SYSTEM_PROMPT
from app.schemas_ranji import (
    RanjiAsset,
    RanjiExtractionResponse,
)

load_dotenv()

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434",
).rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")
OLLAMA_TIMEOUT_SECONDS = float(
    os.getenv("OLLAMA_TIMEOUT_SECONDS", "300")
)


# =========================================================
# 1. DETEKSI GENDER BERDASARKAN CERITA
# =========================================================

def detect_explicit_gender(name: str, story: str) -> str:
    escaped_name = re.escape(name.strip())

    male_patterns = [
        rf"\b{escaped_name}\s+adalah\s+(?:seorang\s+)?laki-laki\b",
        rf"\b{escaped_name}\s+adalah\s+saudara\s+laki-laki\b",
        rf"\b{escaped_name}\s+merupakan\s+(?:seorang\s+)?laki-laki\b",
        rf"\b{escaped_name}\s+(?:adalah|merupakan)\s+(?:seorang\s+)?(?:kakek|ayah|bapak|paman|mamak|om|suami|pria)\b",
    ]

    female_patterns = [
        rf"\b{escaped_name}\s+adalah\s+(?:seorang\s+)?perempuan\b",
        rf"\b{escaped_name}\s+adalah\s+saudara\s+perempuan\b",
        rf"\b{escaped_name}\s+merupakan\s+(?:seorang\s+)?perempuan\b",
        rf"\b{escaped_name}\s+(?:adalah|merupakan)\s+(?:seorang\s+)?(?:nenek|ibu|bibi|tante|istri|wanita)\b",
    ]

    for pattern in male_patterns:
        if re.search(pattern, story, re.IGNORECASE):
            return "laki-laki"

    for pattern in female_patterns:
        if re.search(pattern, story, re.IGNORECASE):
            return "perempuan"

    # Kata kekerabatan yang secara eksplisit menunjukkan gender.
    female_kinship = [
        "nenek",
        "ibu",
        "bibi",
        "tante",
        "istri",
        "anak perempuan",
        "saudara perempuan",
        "kakak perempuan",
        "adik perempuan",
        "perempuan",
        "wanita",
    ]

    male_kinship = [
        "kakek",
        "ayah",
        "bapak",
        "paman",
        "mamak",
        "om",
        "suami",
        "anak laki-laki",
        "saudara laki-laki",
        "kakak laki-laki",
        "adik laki-laki",
        "laki-laki",
        "pria",
    ]

    for word in female_kinship:
        pattern = rf"\b{word}(?:nya)?\s+(?:(?:saya|kami)\s+)?(?:bernama\s+)?{escaped_name}\b"
        if re.search(pattern, story, re.IGNORECASE):
            return "perempuan"

    for word in male_kinship:
        pattern = rf"\b{word}(?:nya)?\s+(?:(?:saya|kami)\s+)?(?:bernama\s+)?{escaped_name}\b"
        if re.search(pattern, story, re.IGNORECASE):
            return "laki-laki"

    return "tidak_diketahui"


# =========================================================
# 2. NORMALISASI HUBUNGAN KELUARGA
# =========================================================

_SIBLING_LABELS = {
    "saudara",
    "saudara_laki_laki",
    "saudara laki-laki",
    "saudara_laki-laki",
    "saudara_perempuan",
    "saudara perempuan",
    "saudara kandung",
    "kakak",
    "adik",
}


def _should_swap_parent_child(person_1: str, person_2: str, evidence: str) -> bool:
    if not evidence:
        return False
    p1 = re.escape(person_1.strip())
    p2 = re.escape(person_2.strip())
    reversed_patterns = [
        rf"\b{p1}\s+(?:adalah|merupakan)\s+anak\s+(?:dari\s+)?{p2}\b",
        rf"\b{p1}\s*,\s*anak\s+(?:dari\s+)?{p2}\b",
        rf"\b{p2}\s+(?:adalah|merupakan)\s+(?:ibu|ayah|bapak|orang\s*tua)\s+(?:dari\s+)?{p1}\b",
    ]
    return any(re.search(pattern, evidence, re.IGNORECASE) for pattern in reversed_patterns)


def normalize_relationships(relationships, known_people_keys=None):
    parent_labels = {
        "anak",
        "orang_tua",
        "orang tua",
        "orangtua",
        "ayah",
        "ibu",
        "bapak",
        "parent",
        "father",
        "mother",
    }

    normalized = []
    seen_parent_pairs = set()
    seen_sibling_pairs = set()
    seen_cousin_pairs = set()
    seen_exact = set()

    # Prioritaskan relasi anak agar relasi terbalik
    # tidak menggantikan relasi yang sudah benar.
    # Untuk saudara, prioritaskan label yang spesifik gender.
    def _sort_key(relation):
        rel = relation.relationship.strip().lower()
        if rel == "anak":
            return 0
        if rel in parent_labels:
            return 1
        if rel in {"saudara_laki_laki", "saudara_perempuan"}:
            return 2
        if rel in _SIBLING_LABELS:
            return 3
        return 4

    sorted_relationships = sorted(relationships, key=_sort_key)

    for relation in sorted_relationships:
        person_1 = relation.person_1.strip()
        person_2 = relation.person_2.strip()
        relationship = relation.relationship.strip().lower()

        if not person_1 or not person_2:
            continue

        if person_1.casefold() == person_2.casefold():
            continue

        if known_people_keys is not None:
            if (
                person_1.casefold() not in known_people_keys
                or person_2.casefold() not in known_people_keys
            ):
                continue

        if relationship in parent_labels:
            if _should_swap_parent_child(person_1, person_2, relation.evidence):
                person_1, person_2 = person_2, person_1

            pair = frozenset({
                person_1.casefold(),
                person_2.casefold(),
            })

            if pair in seen_parent_pairs:
                continue

            seen_parent_pairs.add(pair)
            relationship = "anak"
        elif relationship in _SIBLING_LABELS:
            pair = frozenset({
                person_1.casefold(),
                person_2.casefold(),
            })
            if pair in seen_sibling_pairs:
                continue
            seen_sibling_pairs.add(pair)
            if relationship in {"saudara laki-laki", "saudara_laki-laki", "saudara_laki_laki"}:
                relationship = "saudara_laki_laki"
            elif relationship in {"saudara perempuan", "saudara_perempuan"}:
                relationship = "saudara_perempuan"
            else:
                relationship = "saudara"
        elif relationship in {"mamak", "paman", "om"}:
            relationship = "paman"
        elif relationship in {"bibi", "tante"}:
            relationship = "bibi"
        elif relationship == "sepupu":
            pair = frozenset({
                person_1.casefold(),
                person_2.casefold(),
            })
            if pair in seen_cousin_pairs:
                continue
            seen_cousin_pairs.add(pair)

        exact_key = (person_1.casefold(), person_2.casefold(), relationship)
        if exact_key in seen_exact:
            continue
        seen_exact.add(exact_key)

        normalized.append(
            relation.model_copy(
                update={
                    "person_1": person_1,
                    "person_2": person_2,
                    "relationship": relationship,
                }
            )
        )

    return normalized


# =========================================================
# 3. DETEKSI HUBUNGAN LANGSUNG DENGAN PENCERITA
# =========================================================

def detect_direct_user_relationship(name: str, story: str):
    escaped_name = re.escape(name.strip())

    relationship_patterns = {
        "Pengguna": [
            rf"(?:^|[.!?]\s*)nama saya\s+{escaped_name}(?=$|[\s,.!?;:])",
            rf"(?:^|[.!?]\s*)saya bernama\s+{escaped_name}(?=$|[\s,.!?;:])",
            rf"(?:^|[.!?]\s*)saya\s+{escaped_name}(?=$|[,.;!?])",
        ],
        "ibu": [
            rf"\bibu saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah ibu saya\b",
        ],
        "ayah": [
            rf"\bayah saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah ayah saya\b",
        ],
        "nenek": [
            rf"\bnenek saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah nenek saya\b",
        ],
        "kakek": [
            rf"\bkakek saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah kakek saya\b",
        ],
        "paman": [
            rf"\b(?:paman|mamak) saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah (?:paman|mamak) saya\b",
        ],
        "bibi": [
            rf"\b(?:bibi|tante) saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah (?:bibi|tante) saya\b",
        ],
        "sepupu": [
            rf"\bsepupu saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah sepupu saya\b",
        ],
        "anak": [
            rf"\banak saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah anak saya\b",
        ],
        "suami": [
            rf"\bsuami saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah suami saya\b",
        ],
        "istri": [
            rf"\bistri saya\s+(?:bernama\s+)?{escaped_name}\b",
            rf"\b{escaped_name}\s+adalah istri saya\b",
        ],
    }

    for relationship, patterns in relationship_patterns.items():
        for pattern in patterns:
            if re.search(pattern, story, re.IGNORECASE):
                return relationship

    return None


# =========================================================
# 4. MENURUNKAN INFORMASI SILSILAH KELUARGA
# =========================================================

def derive_family_information(result, story):
    people = result.people

    people_by_name = {
        person.name.strip().casefold(): person
        for person in people
    }

    parents = {}
    children = {}
    explicit_siblings = {}

    def _add_parent_child(parent_key: str, child_key: str):
        if parent_key == child_key:
            return
        if parent_key not in people_by_name or child_key not in people_by_name:
            return
        parents.setdefault(child_key, set()).add(parent_key)
        children.setdefault(parent_key, set()).add(child_key)

    # Ambil hubungan orang tua -> anak serta saudara eksplisit.
    for relation in result.relationships:
        rel_type = relation.relationship.strip().lower()
        p1_key = relation.person_1.strip().casefold()
        p2_key = relation.person_2.strip().casefold()

        if p1_key not in people_by_name or p2_key not in people_by_name:
            continue

        if rel_type == "anak":
            _add_parent_child(p1_key, p2_key)
        elif rel_type in {"saudara", "saudara_laki_laki", "saudara_perempuan"}:
            explicit_siblings.setdefault(p1_key, set()).add(p2_key)
            explicit_siblings.setdefault(p2_key, set()).add(p1_key)

    # Sertakan juga mother_name dan father_name yang sudah terisi.
    for person in people:
        child_key = person.name.strip().casefold()
        if person.mother_name:
            _add_parent_child(person.mother_name.strip().casefold(), child_key)
        if person.father_name:
            _add_parent_child(person.father_name.strip().casefold(), child_key)

    # Hubungan langsung dengan pencerita.
    user_relationships = {}

    for person in people:
        name_key = person.name.strip().casefold()

        direct_relationship = detect_direct_user_relationship(
            person.name,
            story,
        )

        if direct_relationship:
            user_relationships[name_key] = direct_relationship

    # Identifikasi ibu dan ayah pencerita.
    mother_keys = {
        key
        for key, relationship in user_relationships.items()
        if relationship == "ibu"
    }
    father_keys = {
        key
        for key, relationship in user_relationships.items()
        if relationship == "ayah"
    }
    user_keys = {
        key
        for key, relationship in user_relationships.items()
        if relationship == "Pengguna"
    }

    # Bangun peta saudara dari orang tua yang sama DAN relasi saudara eksplisit.
    siblings_of = {key: set() for key in people_by_name}
    for parent_key, child_keys in children.items():
        for c1 in child_keys:
            for c2 in child_keys:
                if c1 != c2:
                    siblings_of[c1].add(c2)
    for key, sibs in explicit_siblings.items():
        siblings_of.setdefault(key, set()).update(sibs)

    # Identifikasi saudara pengguna dari orang tua yang sama.
    for parent_key in mother_keys | father_keys:
        for child_key in children.get(parent_key, set()):
            if child_key in user_keys or child_key in user_relationships:
                continue
            child = people_by_name.get(child_key)
            if child is None:
                continue
            if child.gender == "laki-laki":
                user_relationships[child_key] = "saudara laki-laki"
            elif child.gender == "perempuan":
                user_relationships[child_key] = "saudara perempuan"
            else:
                user_relationships[child_key] = "saudara"

    # Identifikasi paman atau bibi dari saudara ibu / ayah.
    for parent_keys, fallback_label in (
        (mother_keys, "saudara ibu"),
        (father_keys, "saudara ayah"),
    ):
        for parent_key in parent_keys:
            for sibling_key in siblings_of.get(parent_key, set()):
                if sibling_key in user_relationships:
                    continue

                sibling = people_by_name.get(sibling_key)
                if sibling is None:
                    continue

                if sibling.gender == "laki-laki":
                    user_relationships[sibling_key] = "paman"
                elif sibling.gender == "perempuan":
                    user_relationships[sibling_key] = "bibi"
                else:
                    user_relationships[sibling_key] = fallback_label

    # Identifikasi nenek / kakek dari orang tua ibu (jika belum diketahui).
    for mother_key in mother_keys:
        for grandparent_key in parents.get(mother_key, set()):
            if grandparent_key in user_relationships:
                continue
            grandparent = people_by_name.get(grandparent_key)
            if grandparent is None:
                continue
            if grandparent.gender == "perempuan":
                user_relationships[grandparent_key] = "nenek"
            elif grandparent.gender == "laki-laki":
                user_relationships[grandparent_key] = "kakek"

    # Anak dari paman atau bibi adalah sepupu.
    for parent_key, child_keys in children.items():
        parent_relationship = user_relationships.get(parent_key)

        if parent_relationship not in {"paman", "bibi"}:
            continue

        for child_key in child_keys:
            if child_key not in user_relationships:
                user_relationships[child_key] = "sepupu"

    # Isi relationship_to_user dan mother_name.
    for person in people:
        person_key = person.name.strip().casefold()

        relationship_to_user = user_relationships.get(person_key)

        if relationship_to_user:
            person.relationship_to_user = relationship_to_user

        parent_keys = parents.get(person_key, set())
        mother_names = [
            people_by_name[key].name
            for key in parent_keys
            if people_by_name[key].gender == "perempuan"
        ]
        father_names = [
            people_by_name[key].name
            for key in parent_keys
            if people_by_name[key].gender == "laki-laki"
        ]

        if len(mother_names) == 1:
            person.mother_name = mother_names[0]

        if len(father_names) == 1:
            person.father_name = father_names[0]

    return result


# =========================================================
# 5. VALIDASI DAN KOREKSI HASIL AI
# =========================================================

_CLARIFICATION_STOP_WORDS = {
    "ada", "apa", "apakah", "atau", "belum", "berdasarkan", "dalam",
    "dari", "dengan", "disebut", "disebutkan", "informasi", "ini",
    "itu", "jelas", "karena", "ke", "keluarga", "kepada", "ketika",
    "nama", "oleh", "pada", "perlu", "siapa", "sudah", "tentang",
    "tidak", "untuk", "yang",
}
_EXPLICIT_ASSET_PATTERN = re.compile(
    r"\b(?:harta\s+pusaka|tanah\s+pusaka|tanah\s+pusako|sawah|pusako|pusaka)\b",
    re.IGNORECASE,
)
_ASSET_OWNER_PATTERN = (
    r"(?:keluarga\s+(?:kami|saya|mereka)|kami|saya|aku|mereka|"
    r"[A-Z][\w.'’'-]*(?:\s+[A-Z][\w.'’'-]*){0,3})"
)


def _clarification_terms(text: str) -> set[str]:
    return {
        term
        for term in re.findall(r"[a-z0-9]+", text.casefold())
        if len(term) > 2 and term not in _CLARIFICATION_STOP_WORDS
    }


def _relationship_is_already_explicit(question, result, story: str) -> bool:
    question_text = f"{question.question} {question.reason}".casefold()
    relationship_terms = {
        "anak", "ayah", "bapak", "ibu", "mamak", "paman", "bibi",
        "nenek", "kakek", "suami", "istri", "saudara", "kakak", "adik",
    }
    asked_roles = _clarification_terms(question_text) & relationship_terms
    story_text = _normalized_text(story)

    for relation in result.relationships:
        if (
            relation.person_1.casefold() not in question_text
            or relation.person_2.casefold() not in question_text
            or _normalized_text(relation.evidence) not in story_text
        ):
            continue

        evidence_roles = _clarification_terms(
            relation.evidence
        ) & relationship_terms
        if asked_roles and asked_roles.issubset(evidence_roles):
            return True
        if not asked_roles and any(
            term in question_text for term in ("hubungan", "relasi")
        ):
            return True

    return False


def filter_clarification_questions(result, story: str = ""):
    if not result.uncertain_points:
        result.clarification_questions = []
        return result

    uncertain_terms = [
        _clarification_terms(point)
        for point in result.uncertain_points
    ]
    result.clarification_questions = [
        question
        for question in result.clarification_questions
        if question.question.strip()
        and question.reason.strip()
        and not _relationship_is_already_explicit(question, result, story)
        and any(
            _clarification_terms(
                f"{question.question} {question.reason}"
            ) & point_terms
            for point_terms in uncertain_terms
        )
    ]
    return result


def _normalized_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _explicit_asset_owner(sentence: str, asset_match) -> str | None:
    kind = re.escape(asset_match.group(0))
    owner_before_pattern = re.compile(
        rf"(?P<owner>{_ASSET_OWNER_PATTERN})\s+"
        rf"(?:memiliki|mempunyai|punya|mewarisi)\s+"
        rf"(?:(?:sebuah|sebidang)\s+)?(?P<kind>{kind})\b",
        re.IGNORECASE,
    )
    for match in owner_before_pattern.finditer(sentence):
        if match.start("kind") == asset_match.start():
            return match.group("owner").strip()

    owner_after_pattern = re.compile(
        rf"\b(?:milik|dimiliki(?:\s+oleh)?|kepunyaan)\s+"
        rf"(?P<owner>{_ASSET_OWNER_PATTERN})\b",
        re.IGNORECASE,
    )
    owner_after = owner_after_pattern.search(
        sentence[asset_match.end():]
    )
    if owner_after:
        between = sentence[
            asset_match.end():asset_match.end() + owner_after.start()
        ]
        if not _EXPLICIT_ASSET_PATTERN.search(between):
            return owner_after.group("owner").strip()

    possessive_owner = re.match(
        r"\s+(?P<owner>keluarga\s+(?:kami|saya|mereka)|kami|saya|aku|mereka)\b",
        sentence[asset_match.end():],
        re.IGNORECASE,
    )
    if possessive_owner:
        return possessive_owner.group("owner").strip()

    return None


def _extract_explicit_assets(story: str):
    assets = []
    for sentence_match in re.finditer(r"[^.!?]+(?:[.!?]+|$)", story):
        sentence = sentence_match.group().strip()
        for asset_match in _EXPLICIT_ASSET_PATTERN.finditer(sentence):
            asset_type = asset_match.group(0).casefold()
            suffix = sentence[asset_match.end():]
            qualifier = re.split(
                r"\b(?:itu|ini|tersebut|milik|dimiliki|dikelola|"
                r"memiliki|mempunyai|punya|mewarisi|di|yang|dan|serta)\b",
                suffix,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip(" \t,.;:!?")
            name = " ".join(part for part in (asset_match.group(0), qualifier) if part)
            assets.append({
                "name": name,
                "asset_type": asset_type,
                "reported_owner": _explicit_asset_owner(sentence, asset_match),
                "evidence": sentence,
            })
    return assets


def _merge_explicit_assets(model_assets, story: str):
    source = _normalized_text(story)
    assets = []
    for asset in model_assets:
        evidence = asset.evidence.strip()
        normalized_evidence = _normalized_text(evidence)
        name = asset.name.strip()
        if (
            not normalized_evidence
            or normalized_evidence not in source
            or _normalized_text(name) not in normalized_evidence
        ):
            continue

        updates = {}
        if asset.asset_type and _normalized_text(asset.asset_type) not in normalized_evidence:
            updates["asset_type"] = None
        if asset.reported_owner and _normalized_text(asset.reported_owner) not in normalized_evidence:
            updates["reported_owner"] = None
        assets.append(asset.model_copy(update=updates) if updates else asset)

    for detected in _extract_explicit_assets(story):
        detected_evidence = _normalized_text(detected["evidence"])
        detected_type = detected["asset_type"]
        match = next(
            (
                index
                for index, asset in enumerate(assets)
                if (
                    (
                        detected_evidence in _normalized_text(asset.evidence)
                        or _normalized_text(asset.evidence) in detected_evidence
                    )
                    and detected_type in _normalized_text(
                        f"{asset.name} {asset.asset_type or ''}"
                    )
                )
            ),
            None,
        )
        if match is None:
            assets.append(RanjiAsset(**detected))
            continue

        current = assets[match]
        current_name = (
            current.name
            if _normalized_text(current.name) in detected_evidence
            else detected["name"]
        )
        assets[match] = current.model_copy(update={
            "name": current_name,
            "asset_type": detected_type,
            "reported_owner": detected["reported_owner"],
            "evidence": detected["evidence"],
        })

    return assets


def validate_and_correct(result, story: str):
    unique_people = []
    seen_names = set()

    for person in result.people:
        name_key = person.name.strip().casefold()

        if not name_key or name_key in seen_names:
            continue

        seen_names.add(name_key)

        detected_gender = detect_explicit_gender(
            person.name,
            story,
        )

        if detected_gender != "tidak_diketahui":
            person = person.model_copy(
                update={"gender": detected_gender}
            )

        unique_people.append(person)

    result.people = unique_people

    known_people_keys = {
        person.name.strip().casefold()
        for person in unique_people
    }
    result.relationships = normalize_relationships(
        result.relationships,
        known_people_keys=known_people_keys,
    )

    result = derive_family_information(result, story)
    result.assets = _merge_explicit_assets(result.assets, story)
    result = filter_clarification_questions(result, story)

    return result


# =========================================================
# 6. KOMUNIKASI DENGAN OLLAMA
# =========================================================

def request_ai(story: str, num_predict: int) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": RANJI_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": story,
            },
        ],
        "format": RanjiExtractionResponse.model_json_schema(),
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0,
            "num_predict": num_predict,
            "num_ctx": 8192,
        },
    }

    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json=payload,
        timeout=OLLAMA_TIMEOUT_SECONDS,
    )

    response.raise_for_status()

    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Respons Ollama harus berupa object JSON.")

    if "message" not in data or "content" not in data["message"]:
        raise ValueError(
            "Respons Ollama tidak memiliki message.content."
        )

    content = data["message"]["content"]

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Ollama menghasilkan respons kosong.")

    return content


# =========================================================
# 7. FUNGSI UTAMA RANJI
# PENTING: main.py mengirim request.story berupa STRING.
# =========================================================

def build_ranji(story: str):
    story = story.strip()

    if len(story) < 10:
        raise ValueError("Cerita keluarga terlalu pendek.")

    try:
        # Percobaan pertama.
        content = request_ai(story, 2048)

        try:
            result = RanjiExtractionResponse.model_validate_json(content)
        except ValidationError:
            # Retry once with a larger response budget if Ollama returned
            # incomplete or invalid structured output.
            content = request_ai(story, 4096)
            result = RanjiExtractionResponse.model_validate_json(content)

        result = validate_and_correct(result, story)
        return result

    except requests.exceptions.Timeout as error:
        raise RuntimeError(
            "Waktu pemrosesan Ollama habis."
        ) from error

    except requests.exceptions.HTTPError as error:
        status_code = (
            error.response.status_code
            if error.response is not None
            else "unknown"
        )
        raise RuntimeError(
            f"Ollama mengembalikan HTTP {status_code}."
        ) from error

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            "Tidak dapat terhubung ke Ollama."
        ) from error

    except (ValidationError, ValueError, TypeError, KeyError) as error:
        raise RuntimeError(
            f"Hasil AI Ranji tidak sesuai format: {error}"
        ) from error
