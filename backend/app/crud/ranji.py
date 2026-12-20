
from sqlalchemy.orm import Session

from app.models.person import Person
from app.services.story_session import get_story_session


def get_ranji_tree(db: Session, story_id: int | None = None):
    query = db.query(Person).order_by(Person.id)
    if story_id is not None:
        person_ids = get_story_session(db, story_id)["person_ids"]
        if not person_ids:
            return []
        query = query.filter(Person.id.in_(person_ids))
    persons = query.all()

    # Menyimpan anggota keluarga berdasarkan ID.
    person_map = {
        person.id: person
        for person in persons
    }

    # Mengelompokkan anak berdasarkan ibu.
    children_map = {}

    for person in persons:
        if person.ibu_id is not None:
            children_map.setdefault(
                person.ibu_id, []
            ).append(person)

    def get_parent_data(parent_id):
        if parent_id is None:
            return None

        parent = person_map.get(parent_id)

        if parent is None:
            return None

        return {
            "id": parent.id,
            "nama": parent.nama,
            "jenis_kelamin": parent.jenis_kelamin
        }

    def build_node(person, visited=None):
        if visited is None:
            visited = set()

        # Mencegah siklus dalam struktur pohon.
        if person.id in visited:
            return None

        next_visited = visited | {person.id}

        children = []

        for child in children_map.get(person.id, []):
            child_node = build_node(child, next_visited)

            if child_node is not None:
                children.append(child_node)

        return {
            "id": person.id,
            "nama": person.nama,
            "jenis_kelamin": person.jenis_kelamin,
            "tanggal_lahir": (
                person.tanggal_lahir.isoformat()
                if person.tanggal_lahir
                else None
            ),
            "ibu": get_parent_data(person.ibu_id),
            "ayah": get_parent_data(person.ayah_id),
            "anak": children
        }

    # Akar Ranji adalah perempuan tanpa data ibu.
    roots = [
        person
        for person in persons
        if person.ibu_id is None
        and person.jenis_kelamin == "Perempuan"
    ]

    result = []

    for root in roots:
        node = build_node(root)

        if node is not None:
            result.append(node)

    return result
