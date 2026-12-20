-- Back up the database before running this additive migration.
-- Safe to rerun after partial completion: columns and constraints are checked.
-- Run against the intended database with DATABASE() selected.

SET @migration_schema = DATABASE();

SELECT COUNT(*) INTO @has_column
FROM information_schema.columns
WHERE table_schema = @migration_schema
  AND table_name = 'assets'
  AND column_name = 'asal_usul';
SET @migration_sql = IF(
    @has_column = 0,
    'ALTER TABLE assets ADD COLUMN asal_usul TEXT NULL',
    'SELECT 1'
);
PREPARE migration_statement FROM @migration_sql;
EXECUTE migration_statement;
DEALLOCATE PREPARE migration_statement;

SELECT COUNT(*) INTO @has_column
FROM information_schema.columns
WHERE table_schema = @migration_schema
  AND table_name = 'assets'
  AND column_name = 'pengelola_id';
SET @migration_sql = IF(
    @has_column = 0,
    'ALTER TABLE assets ADD COLUMN pengelola_id INT NULL',
    'SELECT 1'
);
PREPARE migration_statement FROM @migration_sql;
EXECUTE migration_statement;
DEALLOCATE PREPARE migration_statement;

SELECT COUNT(*) INTO @has_constraint
FROM information_schema.table_constraints
WHERE constraint_schema = @migration_schema
  AND table_name = 'assets'
  AND constraint_name = 'fk_assets_pengelola'
  AND constraint_type = 'FOREIGN KEY';
SET @migration_sql = IF(
    @has_constraint = 0,
    'ALTER TABLE assets ADD CONSTRAINT fk_assets_pengelola FOREIGN KEY (pengelola_id) REFERENCES persons(id)',
    'SELECT 1'
);
PREPARE migration_statement FROM @migration_sql;
EXECUTE migration_statement;
DEALLOCATE PREPARE migration_statement;

CREATE TABLE IF NOT EXISTS family_relationships (
    id INT NOT NULL AUTO_INCREMENT,
    person_1_id INT NOT NULL,
    person_2_id INT NOT NULL,
    jenis_hubungan VARCHAR(100) NOT NULL,
    evidence TEXT NULL,
    status_verifikasi VARCHAR(50) NOT NULL DEFAULT 'belum diverifikasi',
    created_at DATETIME NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX ix_family_relationships_id (id),
    CONSTRAINT uq_family_relationship
        UNIQUE (person_1_id, person_2_id, jenis_hubungan),
    CONSTRAINT ck_family_relationship_distinct
        CHECK (person_1_id != person_2_id),
    CONSTRAINT fk_family_relationship_person_1
        FOREIGN KEY (person_1_id) REFERENCES persons(id),
    CONSTRAINT fk_family_relationship_person_2
        FOREIGN KEY (person_2_id) REFERENCES persons(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
