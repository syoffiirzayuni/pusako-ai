import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base
from app import models
from app.crud.extraction import (
    approve_extraction_draft,
    save_extraction_person_mapping
)
from app.crud.person import delete_person
from app.models.asset import Asset
from app.models.extraction import ExtractionDraft
from app.models.family_relationship import FamilyRelationship
from app.models.person import Person
from app.schemas.extraction import (
    ExtractionPersonMappingUpdate,
    PersonMappingItem
)


@pytest.fixture(scope="session")
def mysql_engine():
    raw_url = os.getenv("TEST_DATABASE_URL")
    if not raw_url:
        pytest.skip("TEST_DATABASE_URL is not configured")

    try:
        url = make_url(raw_url)
    except Exception:
        pytest.fail(
            "TEST_DATABASE_URL must be a valid SQLAlchemy URL",
            pytrace=False
        )
    test_database = os.getenv("MYSQL_TEST_DATABASE")
    if (
        url.drivername != "mysql+pymysql"
        or not url.database
        or not url.database.lower().endswith("_test")
        or test_database != url.database
    ):
        pytest.fail(
            "MySQL tests require mysql+pymysql, a database ending in "
            "_test, and MYSQL_TEST_DATABASE matching that database"
        )

    engine = create_engine(
        url,
        pool_pre_ping=True,
        echo=False
    )
    try:
        with engine.connect() as connection:
            selected_database = connection.execute(
                text("SELECT DATABASE()")
            ).scalar_one()
            if selected_database != test_database:
                pytest.fail("Connected database does not match test database")

        Base.metadata.create_all(bind=engine)
        with engine.connect() as connection:
            tables = connection.execute(text(
                "SELECT TABLE_NAME, ENGINE, TABLE_COLLATION "
                "FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() "
                "AND TABLE_NAME IN "
                "('persons', 'assets', 'extraction_drafts', "
                "'family_relationships')"
            )).all()

        table_info = {row.TABLE_NAME: row for row in tables}
        required = {
            "persons",
            "assets",
            "extraction_drafts",
            "family_relationships"
        }
        if not required.issubset(table_info):
            pytest.fail("Required application tables are missing")
        for table_name in required:
            table = table_info[table_name]
            if (table.ENGINE or "").lower() != "innodb":
                pytest.fail(f"{table_name} must use InnoDB")
            if not (table.TABLE_COLLATION or "").lower().startswith(
                "utf8mb4_unicode_ci"
            ):
                pytest.fail(
                    f"{table_name} must use utf8mb4_unicode_ci"
                )

        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def mysql_case(mysql_engine):
    session_factory = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=mysql_engine
    )
    session = session_factory()
    prefix = "mysqltest_" + uuid.uuid4().hex
    try:
        yield session, session_factory, prefix
    finally:
        session.rollback()
        people = session.query(Person).filter(
            Person.nama.like(prefix + "%")
        ).all()
        person_ids = [person.id for person in people]
        assets = session.query(Asset).filter(
            Asset.nama_aset.like(prefix + "%")
        ).all()
        if person_ids:
            for relationship in session.query(FamilyRelationship).filter(
                (FamilyRelationship.person_1_id.in_(person_ids)) |
                (FamilyRelationship.person_2_id.in_(person_ids))
            ).all():
                session.delete(relationship)
            assets.extend(session.query(Asset).filter(
                (Asset.pemilik_id.in_(person_ids)) |
                (Asset.pengelola_id.in_(person_ids))
            ).all())
            for person in people:
                person.ibu_id = None
                person.ayah_id = None
            session.flush()

        for asset in {asset.id: asset for asset in assets}.values():
            session.delete(asset)
        for person in people:
            session.delete(person)

        for draft in session.query(ExtractionDraft).filter(
            ExtractionDraft.cerita.like(prefix + "%")
        ).all():
            session.delete(draft)
        session.commit()
        session.close()


def _new_draft(session, prefix, person_name, person_id=None):
    draft = ExtractionDraft(
        cerita=f"{prefix} cerita keluarga",
        hasil_ekstraksi={
            "keluarga": [
                {
                    "nama": person_name,
                    "jenis_kelamin": "Perempuan"
                }
            ],
            "harta": []
        },
        status="menunggu_review"
    )
    session.add(draft)
    session.commit()
    session.refresh(draft)
    mapping = PersonMappingItem(
        aksi="gunakan_ada" if person_id else "buat_baru",
        person_id=person_id
    )
    save_extraction_person_mapping(
        session,
        draft.id,
        ExtractionPersonMappingUpdate(
            pemetaan_person={person_name: mapping}
        )
    )
    return draft.id


def test_mysql_tables_json_foreign_keys_and_unique_constraint(mysql_case):
    session, _, prefix = mysql_case
    person_1 = Person(
        nama=f"{prefix}_one",
        jenis_kelamin="Perempuan"
    )
    person_2 = Person(
        nama=f"{prefix}_two",
        jenis_kelamin="Perempuan"
    )
    draft = ExtractionDraft(
        cerita=f"{prefix} JSON story",
        hasil_ekstraksi={
            "summary": None,
            "ai_response": {"evidence": ["source", "quote"]}
        },
        status="menunggu_review"
    )
    session.add_all([person_1, person_2, draft])
    session.commit()
    session.expire_all()

    stored = session.query(ExtractionDraft).filter(
        ExtractionDraft.cerita == f"{prefix} JSON story"
    ).one()
    assert stored.hasil_ekstraksi["ai_response"]["evidence"] == [
        "source",
        "quote"
    ]

    relationship = FamilyRelationship(
        person_1_id=person_1.id,
        person_2_id=person_2.id,
        jenis_hubungan="saudara"
    )
    session.add(relationship)
    session.commit()
    assert relationship.status_verifikasi == "belum diverifikasi"

    session.add(FamilyRelationship(
        person_1_id=person_1.id,
        person_2_id=person_2.id,
        jenis_hubungan="saudara"
    ))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    session.add(FamilyRelationship(
        person_1_id=person_1.id,
        person_2_id=999999999,
        jenis_hubungan="paman"
    ))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    indexes = inspect(session.get_bind()).get_indexes(
        "family_relationships"
    )
    unique_constraints = inspect(
        session.get_bind()
    ).get_unique_constraints("family_relationships")
    assert any(index["name"] == "ix_family_relationships_id"
               for index in indexes)
    assert any(
        constraint["name"] == "uq_family_relationship"
        for constraint in unique_constraints
    )


def test_mysql_concurrent_approval_of_same_draft_is_serialized(mysql_case):
    session, session_factory, prefix = mysql_case
    person_name = f"{prefix}_new_person"
    draft_id = _new_draft(session, prefix, person_name)
    barrier = Barrier(2)

    def approve():
        db = session_factory()
        try:
            barrier.wait(timeout=15)
            return ("ok", approve_extraction_draft(db, draft_id).status)
        except HTTPException as error:
            return ("http", error.status_code)
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: approve(), range(2)))

    assert sorted(result[0] for result in results) == ["http", "ok"]
    assert ("http", 400) in results
    inspection_session = session_factory()
    try:
        assert inspection_session.query(Person).filter(
            Person.nama == person_name
        ).count() == 1
        assert inspection_session.query(ExtractionDraft).filter_by(
            id=draft_id
        ).one().status == "disetujui"
    finally:
        inspection_session.close()


def test_mysql_two_drafts_can_reuse_one_explicitly_mapped_person(mysql_case):
    session, session_factory, prefix = mysql_case
    person = Person(
        nama=f"{prefix}_existing",
        jenis_kelamin="Perempuan"
    )
    session.add(person)
    session.commit()
    first_id = _new_draft(session, prefix + "_first", person.nama, person.id)
    second_id = _new_draft(session, prefix + "_second", person.nama, person.id)
    barrier = Barrier(2)

    def approve(draft_id):
        db = session_factory()
        try:
            barrier.wait(timeout=15)
            return approve_extraction_draft(db, draft_id).status
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(approve, [first_id, second_id]))

    assert results == ["disetujui", "disetujui"]
    assert session.query(Person).filter(
        Person.nama == person.nama
    ).count() == 1


@pytest.mark.parametrize(
    "model",
    [Person, FamilyRelationship, Asset, ExtractionDraft],
    ids=["person", "family-relationship", "asset", "draft-status"]
)
def test_mysql_approval_failure_rolls_back_all_rows(mysql_case, model):
    session, _, prefix = mysql_case
    from app.schemas.extraction import ExtractionPersonMappingUpdate

    person_name = f"{prefix}_person"
    other_name = f"{prefix}_other"
    draft = ExtractionDraft(
        cerita=f"{prefix} rollback story",
        hasil_ekstraksi={
            "keluarga": [
                {"nama": person_name, "jenis_kelamin": "Perempuan"},
                {"nama": other_name, "jenis_kelamin": "Perempuan"}
            ],
            "relationships": [
                {
                    "person_1": person_name,
                    "person_2": other_name,
                    "relationship": "saudara"
                }
            ],
            "harta": [
                {
                    "nama_aset": f"{prefix}_asset",
                    "jenis_aset": "Tanah"
                }
            ]
        },
        status="menunggu_review"
    )
    session.add(draft)
    session.commit()
    session.refresh(draft)
    save_extraction_person_mapping(
        session,
        draft.id,
        ExtractionPersonMappingUpdate(
            pemetaan_person={
                person_name: PersonMappingItem(aksi="buat_baru"),
                other_name: PersonMappingItem(aksi="buat_baru")
            }
        )
    )

    def fail_write(mapper, connection, target):
        raise RuntimeError("injected MySQL transaction failure")

    event_name = "before_update" if model is ExtractionDraft else "before_insert"
    event.listen(model, event_name, fail_write)
    try:
        with pytest.raises(HTTPException) as error:
            approve_extraction_draft(session, draft.id)
        assert error.value.status_code == 500
    finally:
        event.remove(model, event_name, fail_write)

    session.expire_all()
    assert session.query(Person).filter(
        Person.nama.like(prefix + "%")
    ).count() == 0
    assert session.query(FamilyRelationship).join(
        Person,
        FamilyRelationship.person_1_id == Person.id
    ).filter(Person.nama.like(prefix + "%")).count() == 0
    assert session.query(Asset).filter(
        Asset.nama_aset.like(prefix + "%")
    ).count() == 0
    assert session.query(ExtractionDraft).filter_by(
        id=draft.id
    ).one().status == "menunggu_review"


@pytest.mark.parametrize(
    "reference",
    ["parent", "family-relationship", "asset-owner", "asset-manager"]
)
def test_mysql_person_delete_is_blocked_while_referenced(
    mysql_case,
    reference
):
    session, _, prefix = mysql_case
    target = Person(
        nama=f"{prefix}_target",
        jenis_kelamin="Perempuan"
    )
    other = Person(
        nama=f"{prefix}_other",
        jenis_kelamin="Perempuan"
    )
    session.add_all([target, other])
    session.flush()

    if reference == "parent":
        child = Person(
            nama=f"{prefix}_child",
            jenis_kelamin="Laki-laki",
            ibu_id=target.id
        )
        session.add(child)
    elif reference == "family-relationship":
        session.add(FamilyRelationship(
            person_1_id=target.id,
            person_2_id=other.id,
            jenis_hubungan="saudara"
        ))
    else:
        session.add(Asset(
            nama_aset=f"{prefix}_asset",
            jenis_aset="Tanah",
            pemilik_id=(
                target.id if reference == "asset-owner" else other.id
            ),
            pengelola_id=(
                target.id if reference == "asset-manager" else other.id
            ),
            status="belum diverifikasi"
        ))
    session.commit()

    with pytest.raises(HTTPException) as error:
        delete_person(session, target.id)
    assert error.value.status_code == 400
