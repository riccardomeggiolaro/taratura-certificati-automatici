"""Riallineamento idempotente dello schema anagrafiche (v6).

Su alcune installazioni la revisione ``0003`` registrata nel database è una migrazione locale
diversa da ``0003_anagrafiche_v6`` (stesso numero): Alembic la considera applicata e le colonne
delle anagrafiche v6 mancano. Questa migrazione verifica lo schema e aggiunge solo ciò che manca;
dove 0003 è già stata applicata correttamente non cambia nulla.

Inoltre rende facoltative le colonne NOT NULL senza default che il codice non conosce (aggiunte
da migrazioni locali): altrimenti ogni inserimento dall'applicazione fallirebbe.

Revision ID: 0004
Revises: 0003
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# (tabella, colonna, tipo, lunghezza minima per VARCHAR o None)
COLUMNS = [
    ("customers", "website", "VARCHAR(255)", 255),
    ("customers", "vat_number", "VARCHAR(50)", 50),
    ("customer_sites", "code", "VARCHAR(30)", 30),
    ("customer_sites", "site_type", "VARCHAR(1)", 1),
    ("customer_sites", "name", "VARCHAR(255)", 255),
    ("customer_sites", "province", "VARCHAR(20)", 20),
    ("customer_sites", "vat_number", "VARCHAR(50)", 50),
    ("customer_sites", "phone", "VARCHAR(100)", 100),
    ("customer_sites", "fax", "VARCHAR(50)", 50),
    ("customer_sites", "email", "VARCHAR(255)", 255),
    ("customer_sites", "manager", "VARCHAR(150)", 150),
    ("customer_sites", "notes", "TEXT", None),
    ("instruments", "description", "VARCHAR(255)", 255),
    ("reference_mass_certificates", "certificate_type", "VARCHAR(50)", 50),
]

# colonne note al codice per tabella (le altre NOT NULL senza default vengono rese facoltative)
KNOWN = {
    "customers": {"code", "business_name", "vat_number", "website", "tax_code", "email", "pec", "phone", "notes",
                  "is_active", "custom_fields", "search_vector"},
    "customer_sites": {"customer_id", "code", "site_type", "name", "address", "city", "province", "zip_code",
                       "country", "vat_number", "phone", "fax", "email", "manager", "notes", "is_main"},
    "instruments": {"customer_id", "site_id", "internal_code", "serial_number", "manufacturer", "description",
                    "model", "instrument_type", "unit", "max_capacity", "min_capacity", "division_d", "verification_e",
                    "accuracy_class", "ranges", "location", "calibration_interval_months", "last_calibration_date",
                    "next_calibration_date", "status", "notes", "custom_fields", "search_vector"},
    "reference_masses": {"code", "serial_number", "set_code", "nominal_value", "unit", "accuracy_class", "material",
                         "density_kg_m3", "status", "notes"},
    "reference_mass_certificates": {"mass_id", "certificate_number", "certificate_type", "issuer",
                                    "accreditation_number", "issue_date", "expiry_date",
                                    "conventional_mass_correction", "expanded_uncertainty", "coverage_factor",
                                    "is_current", "attachment_id"},
}
COMMON = {"id", "created_at", "updated_at", "created_by", "updated_by", "version", "deleted_at"}

CUSTOMER_SEARCH = (
    "to_tsvector('italian', coalesce(code,'') || ' ' || coalesce(business_name,'') || ' ' ||"
    " coalesce(vat_number,'') || ' ' || coalesce(notes,''))"
)
INSTRUMENT_SEARCH = (
    "to_tsvector('simple', coalesce(serial_number,'') || ' ' || coalesce(manufacturer,'') || ' ' ||"
    " coalesce(model,'') || ' ' || coalesce(internal_code,'') || ' ' || coalesce(location,'') || ' ' ||"
    " coalesce(description,''))"
)


def _ensure_column(table: str, column: str, typ: str, length: int | None) -> None:
    widen = ""
    if length is not None:
        widen = f"""
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = '{table}' AND column_name = '{column}'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < {length}) THEN
        ALTER TABLE {table} ALTER COLUMN {column} TYPE {typ};"""
    op.execute(f"""
    DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = '{table}' AND column_name = '{column}') THEN
        ALTER TABLE {table} ADD COLUMN {column} {typ};{widen}
      END IF;
    END $$;
    """)


def _ensure_constraint(table: str, name: str, ddl: str) -> None:
    op.execute(f"""
    DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '{name}') THEN
        ALTER TABLE {table} ADD CONSTRAINT {name} {ddl};
      END IF;
    END $$;
    """)


def _recreate_search(table: str, expr: str) -> None:
    op.execute(f"DROP INDEX IF EXISTS ix_{table}_search")
    op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS search_vector")
    op.execute(f"ALTER TABLE {table} ADD COLUMN search_vector TSVECTOR GENERATED ALWAYS AS ({expr}) STORED")
    op.execute(f"CREATE INDEX ix_{table}_search ON {table} USING gin (search_vector)")


def upgrade() -> None:
    # le colonne generate impediscono di allargare le colonne che leggono: si ricreano alla fine
    op.execute("DROP INDEX IF EXISTS ix_customers_search")
    op.execute("ALTER TABLE customers DROP COLUMN IF EXISTS search_vector")
    op.execute("DROP INDEX IF EXISTS ix_instruments_search")
    op.execute("ALTER TABLE instruments DROP COLUMN IF EXISTS search_vector")

    for table, column, typ, length in COLUMNS:
        _ensure_column(table, column, typ, length)

    # strumenti: matricola e costruttore facoltativi e non univoci
    op.execute("ALTER TABLE instruments ALTER COLUMN serial_number DROP NOT NULL")
    op.execute("ALTER TABLE instruments ALTER COLUMN manufacturer DROP NOT NULL")
    op.execute("ALTER TABLE instruments DROP CONSTRAINT IF EXISTS uq_instruments_manufacturer_serial")
    op.execute("CREATE INDEX IF NOT EXISTS ix_instruments_serial_number ON instruments (serial_number)")

    # sedi: codice univoco, tipo L/S
    op.execute("""
    DO $$
    BEGIN
      IF NOT EXISTS (
        SELECT 1 FROM pg_index i
        JOIN pg_class t ON t.oid = i.indrelid AND t.relname = 'customer_sites'
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(i.indkey) AND a.attname = 'code'
        WHERE i.indisunique AND i.indnatts = 1) THEN
        ALTER TABLE customer_sites ADD CONSTRAINT uq_customer_sites_code UNIQUE (code);
      END IF;
    END $$;
    """)
    _ensure_constraint("customer_sites", "ck_customer_sites_site_type", "CHECK (site_type IN ('L','S') OR site_type IS NULL)")

    # masse: classe OIML facoltativa
    op.execute("ALTER TABLE reference_masses ALTER COLUMN accuracy_class DROP NOT NULL")
    op.execute("ALTER TABLE reference_masses DROP CONSTRAINT IF EXISTS ck_reference_masses_class")
    op.execute("ALTER TABLE reference_masses ADD CONSTRAINT ck_reference_masses_class CHECK "
               "(accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3') OR accuracy_class IS NULL)")

    # colonne aggiunte da migrazioni locali, sconosciute al codice: NOT NULL senza default → facoltative
    for table, known in KNOWN.items():
        names = ", ".join(f"'{c}'" for c in sorted(known | COMMON))
        op.execute(f"""
        DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT column_name FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = '{table}' AND is_nullable = 'NO'
                     AND column_default IS NULL AND is_generated = 'NEVER' AND column_name NOT IN ({names})
          LOOP
            EXECUTE format('ALTER TABLE {table} ALTER COLUMN %I DROP NOT NULL', c.column_name);
          END LOOP;
        END $$;
        """)

    _recreate_search("customers", CUSTOMER_SEARCH)
    _recreate_search("instruments", INSTRUMENT_SEARCH)


def downgrade() -> None:
    # solo verifiche/riallineamenti: nulla da annullare (lo schema resta quello di 0003)
    pass
