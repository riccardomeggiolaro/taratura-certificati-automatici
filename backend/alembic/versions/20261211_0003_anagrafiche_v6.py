"""Anagrafiche allineate al file "Anagrafica Clienti Sedi Strumenti Masse" (v6).

* clienti: sito web, P.IVA più lunga (alcune righe ne contengono più di una);
* sedi: codice sede (SED-xxxxx), tipo L/S, P.IVA, telefono, fax, email, responsabile, note;
* strumenti: legati alla sede, "Tipo" descrittivo, matricola e costruttore facoltativi,
  niente più unicità costruttore+matricola (nel parco reale esistono duplicati);
* masse: classe OIML facoltativa (n.d.), tipo documento sul certificato (LAT / rapporto interno).

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

INSTRUMENT_SEARCH = (
    "to_tsvector('simple', coalesce(serial_number,'') || ' ' || coalesce(manufacturer,'') || ' ' ||"
    " coalesce(model,'') || ' ' || coalesce(internal_code,'') || ' ' || coalesce(location,'') || ' ' ||"
    " coalesce(description,''))"
)
INSTRUMENT_SEARCH_OLD = (
    "to_tsvector('simple', coalesce(serial_number,'') || ' ' || coalesce(manufacturer,'') || ' ' ||"
    " coalesce(model,'') || ' ' || coalesce(internal_code,'') || ' ' || coalesce(location,''))"
)
CUSTOMER_SEARCH = (
    "to_tsvector('italian', coalesce(code,'') || ' ' || coalesce(business_name,'') || ' ' ||"
    " coalesce(vat_number,'') || ' ' || coalesce(notes,''))"
)


def _drop_search(table: str) -> None:
    op.drop_index(f"ix_{table}_search", table_name=table)
    op.drop_column(table, "search_vector")


def _add_search(table: str, expr: str) -> None:
    op.add_column(table, sa.Column(
        "search_vector", postgresql.TSVECTOR(), sa.Computed(expr, persisted=True), nullable=True))
    op.create_index(f"ix_{table}_search", table, ["search_vector"], unique=False, postgresql_using="gin")


def _replace_instrument_search(expr: str) -> None:
    _drop_search("instruments")
    _add_search("instruments", expr)


def upgrade() -> None:
    # clienti
    op.add_column("customers", sa.Column("website", sa.String(255), nullable=True))
    _drop_search("customers")  # la colonna generata impedisce di allargare vat_number
    op.alter_column("customers", "vat_number", type_=sa.String(50), existing_nullable=True)
    _add_search("customers", CUSTOMER_SEARCH)

    # sedi
    op.add_column("customer_sites", sa.Column("code", sa.String(30), nullable=True))
    op.add_column("customer_sites", sa.Column("site_type", sa.String(1), nullable=True))
    op.add_column("customer_sites", sa.Column("vat_number", sa.String(50), nullable=True))
    op.add_column("customer_sites", sa.Column("phone", sa.String(100), nullable=True))
    op.add_column("customer_sites", sa.Column("fax", sa.String(50), nullable=True))
    op.add_column("customer_sites", sa.Column("email", sa.String(255), nullable=True))
    op.add_column("customer_sites", sa.Column("manager", sa.String(150), nullable=True))
    op.add_column("customer_sites", sa.Column("notes", sa.Text(), nullable=True))
    op.alter_column("customer_sites", "name", type_=sa.String(255), existing_nullable=False)
    op.alter_column("customer_sites", "province", type_=sa.String(20), existing_nullable=True)
    op.create_unique_constraint(op.f("uq_customer_sites_code"), "customer_sites", ["code"])
    op.create_check_constraint(op.f("ck_customer_sites_site_type"), "customer_sites",
                               "site_type IN ('L','S') OR site_type IS NULL")

    # strumenti
    op.add_column("instruments", sa.Column("description", sa.String(255), nullable=True))
    op.alter_column("instruments", "serial_number", nullable=True, existing_type=sa.String(100))
    op.alter_column("instruments", "manufacturer", nullable=True, existing_type=sa.String(100))
    op.drop_constraint(op.f("uq_instruments_manufacturer_serial"), "instruments", type_="unique")
    op.create_index(op.f("ix_instruments_serial_number"), "instruments", ["serial_number"], unique=False)
    _replace_instrument_search(INSTRUMENT_SEARCH)

    # masse
    op.alter_column("reference_masses", "accuracy_class", nullable=True, existing_type=sa.String(4))
    op.drop_constraint(op.f("ck_reference_masses_class"), "reference_masses", type_="check")
    op.create_check_constraint(
        op.f("ck_reference_masses_class"), "reference_masses",
        "accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3') OR accuracy_class IS NULL")
    op.add_column("reference_mass_certificates", sa.Column("certificate_type", sa.String(50), nullable=True))


def downgrade() -> None:
    op.drop_column("reference_mass_certificates", "certificate_type")
    op.drop_constraint(op.f("ck_reference_masses_class"), "reference_masses", type_="check")
    op.create_check_constraint(op.f("ck_reference_masses_class"), "reference_masses",
                               "accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3')")
    op.alter_column("reference_masses", "accuracy_class", nullable=False, existing_type=sa.String(4))

    _replace_instrument_search(INSTRUMENT_SEARCH_OLD)
    op.drop_index(op.f("ix_instruments_serial_number"), table_name="instruments")
    op.create_unique_constraint(op.f("uq_instruments_manufacturer_serial"), "instruments", ["manufacturer", "serial_number"])
    op.alter_column("instruments", "manufacturer", nullable=False, existing_type=sa.String(100))
    op.alter_column("instruments", "serial_number", nullable=False, existing_type=sa.String(100))
    op.drop_column("instruments", "description")

    op.drop_constraint(op.f("ck_customer_sites_site_type"), "customer_sites", type_="check")
    op.drop_constraint(op.f("uq_customer_sites_code"), "customer_sites", type_="unique")
    op.alter_column("customer_sites", "province", type_=sa.String(5), existing_nullable=True)
    op.alter_column("customer_sites", "name", type_=sa.String(150), existing_nullable=False)
    for col in ("notes", "manager", "email", "fax", "phone", "vat_number", "site_type", "code"):
        op.drop_column("customer_sites", col)
    _drop_search("customers")
    op.alter_column("customers", "vat_number", type_=sa.String(20), existing_nullable=True)
    _add_search("customers", CUSTOMER_SEARCH)
    op.drop_column("customers", "website")
