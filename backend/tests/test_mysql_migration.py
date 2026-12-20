import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url


BACKEND_DIR = Path(__file__).resolve().parents[1]
MIGRATION_PATH = (
    BACKEND_DIR
    / "migrations"
    / "001_add_ai_integration_fields.sql"
)


def _migration_test_engine(case):
    env_prefix = f"MYSQL_MIGRATION_{case.upper()}"
    raw_url = os.getenv(f"{env_prefix}_DATABASE_URL")
    if not raw_url:
        pytest.skip(
            f"{env_prefix}_DATABASE_URL is not configured"
        )

    try:
        url = make_url(raw_url)
    except Exception:
        pytest.fail(
            f"{env_prefix}_DATABASE_URL must be a valid SQLAlchemy URL",
            pytrace=False
        )
    expected_database = os.getenv(f"{env_prefix}_DATABASE")
    expected_suffix = f"_migration_{case}_test"
    if (
        url.drivername != "mysql+pymysql"
        or not url.database
        or not url.database.lower().endswith(expected_suffix)
        or expected_database != url.database
    ):
        pytest.fail(
            "Migration tests require a dedicated MySQL database with "
            f"name ending in {expected_suffix} and matching "
            f"{env_prefix}_DATABASE"
        )

    return create_engine(
        url,
        pool_pre_ping=True,
        echo=False
    )


def _create_legacy_tables(connection):
    connection.exec_driver_sql("""
        CREATE TABLE persons (
            id INT NOT NULL AUTO_INCREMENT,
            nama VARCHAR(150) NOT NULL,
            jenis_kelamin VARCHAR(20) NOT NULL,
            tanggal_lahir DATE NULL,
            ibu_id INT NULL,
            ayah_id INT NULL,
            hubungan VARCHAR(100) NULL,
            PRIMARY KEY (id),
            CONSTRAINT fk_legacy_person_mother
                FOREIGN KEY (ibu_id) REFERENCES persons(id),
            CONSTRAINT fk_legacy_person_father
                FOREIGN KEY (ayah_id) REFERENCES persons(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    connection.commit()
    connection.exec_driver_sql("""
        CREATE TABLE assets (
            id INT NOT NULL AUTO_INCREMENT,
            nama_aset VARCHAR(150) NOT NULL,
            jenis_aset VARCHAR(100) NOT NULL,
            kategori VARCHAR(100) NULL,
            lokasi VARCHAR(255) NULL,
            deskripsi TEXT NULL,
            pemilik_id INT NULL,
            status VARCHAR(50) NOT NULL DEFAULT 'belum diverifikasi',
            sumber_informasi VARCHAR(150) NULL,
            created_at DATETIME NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            CONSTRAINT fk_legacy_asset_owner
                FOREIGN KEY (pemilik_id) REFERENCES persons(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    connection.commit()


def _run_migration(connection):
    lines = [
        line
        for line in MIGRATION_PATH.read_text(
            encoding="utf-8"
        ).splitlines()
        if not line.lstrip().startswith("--")
    ]
    for statement in "\n".join(lines).split(";"):
        statement = statement.strip()
        if not statement:
            continue
        result = connection.exec_driver_sql(statement)
        if result.returns_rows:
            result.fetchall()
        connection.commit()


@pytest.mark.parametrize(
    "case",
    ["empty", "existing_data", "partial"]
)
def test_mysql_migration_from_legacy_schema(case):
    engine = _migration_test_engine(case)
    person_name = f"migration_test_{case}_person"
    asset_name = f"migration_test_{case}_asset"
    person_id = None
    asset_id = None
    cleanup_allowed = False

    try:
        with engine.connect() as connection:
            selected_database = connection.execute(
                text("SELECT DATABASE()")
            ).scalar_one()
            tables = connection.execute(text(
                "SELECT TABLE_NAME "
                "FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE()"
            )).scalars().all()
            if tables:
                pytest.fail(
                    "Migration test database must be empty; "
                    "no tables were changed"
                )

            cleanup_allowed = True
            _create_legacy_tables(connection)

            if case == "existing_data":
                person_result = connection.exec_driver_sql(
                    "INSERT INTO persons (nama, jenis_kelamin) "
                    "VALUES (%s, %s)",
                    (person_name, "Perempuan")
                )
                person_id = person_result.lastrowid
                asset_result = connection.exec_driver_sql(
                    "INSERT INTO assets "
                    "(nama_aset, jenis_aset, pemilik_id, status) "
                    "VALUES (%s, %s, %s, %s)",
                    (
                        asset_name,
                        "Tanah",
                        person_id,
                        "belum diverifikasi"
                    )
                )
                asset_id = asset_result.lastrowid
                connection.commit()
            elif case == "partial":
                connection.exec_driver_sql(
                    "ALTER TABLE assets ADD COLUMN pengelola_id INT NULL"
                )
                connection.commit()
                connection.exec_driver_sql(
                    "ALTER TABLE assets ADD CONSTRAINT "
                    "fk_assets_pengelola FOREIGN KEY (pengelola_id) "
                    "REFERENCES persons(id)"
                )
                connection.commit()

            _run_migration(connection)

            # Run a second time to verify the guarded DDL is repeatable.
            _run_migration(connection)

            assets = {
                column["name"]: column
                for column in inspect(connection).get_columns("assets")
            }
            assert assets["asal_usul"]["nullable"] is True
            assert assets["pengelola_id"]["nullable"] is True
            assert assets["asal_usul"]["type"].__class__.__name__ == "TEXT"
            assert assets["pengelola_id"]["type"].__class__.__name__ == "INTEGER"

            asset_fks = inspect(connection).get_foreign_keys("assets")
            assert any(
                fk["constrained_columns"] == ["pengelola_id"]
                and fk["referred_table"] == "persons"
                for fk in asset_fks
            )

            relationship_columns = {
                column["name"]: column
                for column in inspect(connection).get_columns(
                    "family_relationships"
                )
            }
            assert relationship_columns["person_1_id"]["nullable"] is False
            assert relationship_columns["person_2_id"]["nullable"] is False
            assert relationship_columns["jenis_hubungan"][
                "type"
            ].length == 100
            relationship_fks = inspect(connection).get_foreign_keys(
                "family_relationships"
            )
            assert {
                fk["constrained_columns"][0]
                for fk in relationship_fks
                if fk["referred_table"] == "persons"
            } == {"person_1_id", "person_2_id"}
            relationship_indexes = inspect(
                connection
            ).get_indexes("family_relationships")
            relationship_unique = inspect(
                connection
            ).get_unique_constraints("family_relationships")
            assert any(
                index["name"] == "ix_family_relationships_id"
                for index in relationship_indexes
            )
            assert any(
                constraint["name"] == "uq_family_relationship"
                for constraint in relationship_unique
            )

            engines = connection.execute(text(
                "SELECT TABLE_NAME, ENGINE, TABLE_COLLATION "
                "FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE()"
            )).all()
            engine_map = {row.TABLE_NAME: row for row in engines}
            for table_name in (
                "persons",
                "assets",
                "family_relationships"
            ):
                assert engine_map[table_name].ENGINE.lower() == "innodb"
                assert engine_map[
                    table_name
                ].TABLE_COLLATION.lower().startswith("utf8mb4_")
            assert engine_map[
                "family_relationships"
            ].TABLE_COLLATION.lower() == "utf8mb4_unicode_ci"

            if case in {"empty", "partial"}:
                assert connection.execute(
                    text("SELECT COUNT(*) FROM assets")
                ).scalar_one() == 0
            else:
                row = connection.execute(
                    text(
                        "SELECT assets.nama_aset, persons.nama "
                        "FROM assets JOIN persons "
                        "ON assets.pemilik_id = persons.id "
                        "WHERE assets.id = :asset_id"
                    ),
                    {"asset_id": asset_id}
                ).first()
                assert row is not None
                assert row.nama_aset == asset_name
                assert row.nama == person_name
                assert selected_database.endswith(
                    "_migration_existing_data_test"
                )
    finally:
        try:
            if cleanup_allowed:
                with engine.begin() as connection:
                    for table_name in (
                        "family_relationships",
                        "assets",
                        "persons"
                    ):
                        connection.exec_driver_sql(
                            f"DROP TABLE IF EXISTS {table_name}"
                        )
        finally:
            engine.dispose()
