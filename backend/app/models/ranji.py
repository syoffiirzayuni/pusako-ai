
from sqlalchemy.orm import Session
from app.models.person import Person


def get_ranji_tree(db: Session):
    persons = db.query(Person).all()

    person_map = {
        person.id: person
        for person in persons
    }

    children_map = {}

    # Garis keturunan utama menggunakan hubungan ibu-anak
    for person in persons:
        if person.ibu_id is not None:
            children_map.setdefault(person.ibu_id, []).append(person)

    def build_node(person, visited=None):
        if visited is None:
            visited = set()

        if person.id in visited:
            return None

        next_visited = visited | {person.id}

        children = []

        for child in children_map.get(person.id, []):
            child_node = build_node(child, next_visited)

            if child_node:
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
            "anak": children
        }

    # Akar ranji: anggota yang belum memiliki data ibu
    roots = [
        person
        for person in persons
        if person.ibu_id is None
    ]

    return [
        build_node(person)
        for person in roots
    ]
