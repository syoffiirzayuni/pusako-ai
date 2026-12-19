
from sqlalchemy.orm import Session
from app.models.person import Person


def get_ranji_tree(db: Session):
    persons = db.query(Person).all()

    # Menyimpan data anggota keluarga berdasarkan ID
    person_map = {
        person.id: person
        for person in persons
    }

    # Mengelompokkan anak berdasarkan ibu
    children_map = {}

    for person in persons:
        if person.ibu_id is not None:
            children_map.setdefault(person.ibu_id, []).append(person)

    def get_parent_data(parent_id):
        if parent_id is None:
            return None

        parent = person_map.get(parent_id)

        if not parent:
            return None

        return {
            "id": parent.id,
            "nama": parent.nama,
            "jenis_kelamin": parent.jenis_kelamin
        }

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
                if person.tanggal_lahir else None
            ),
            "ibu": get_parent_data(person.ibu_id),
            "ayah": get_parent_data(person.ayah_id),
            "anak": children
        }

    # Akar ranji dimulai dari perempuan yang tidak memiliki data ibu
    roots = [
        person for person in persons
        if person.ibu_id is None
        and person.jenis_kelamin == "Perempuan"
    ]

    return [
        build_node(person)
        for person in roots
        if build_node(person) is not None
    ]
