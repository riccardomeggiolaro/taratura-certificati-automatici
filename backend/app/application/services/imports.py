"""Import dati da Excel/CSV e migrazione da SCALEMAN.

Il mapping è ``{campo_destinazione: colonna_sorgente}``. Per SCALEMAN viene fornito
un mapping predefinito (``SCALEMAN_PRESETS``) da verificare sul primo export reale:
le intestazioni effettive dipendono dalla versione/configurazione di SCALEMAN.
Ogni import si può eseguire in *dry run* (validazione senza scrittura).
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.schemas.registry import CustomerCreate, InstrumentCreate, ReferenceMassCreate
from app.domain.common.errors import BusinessRuleError
from app.infrastructure.db.models import Customer, ImportJob, Instrument, ReferenceMass
from app.infrastructure.importers.readers import read_rows

TARGETS: dict[str, tuple[type[BaseModel], type]] = {
    "customers": (CustomerCreate, Customer),
    "instruments": (InstrumentCreate, Instrument),
    "reference_masses": (ReferenceMassCreate, ReferenceMass),
}

# Mapping indicativo per export SCALEMAN (da validare con un export reale).
SCALEMAN_PRESETS: dict[str, dict[str, str]] = {
    "customers": {"code": "CodiceCliente", "business_name": "RagioneSociale", "vat_number": "PartitaIVA",
                  "email": "Email", "phone": "Telefono"},
    "instruments": {"customer_code": "CodiceCliente", "serial_number": "Matricola", "manufacturer": "Costruttore",
                    "model": "Modello", "max_capacity": "Portata", "division_d": "Divisione",
                    "verification_e": "DivisioneVerifica", "accuracy_class": "Classe", "unit": "UM",
                    "location": "Ubicazione", "last_calibration_date": "DataUltimaTaratura",
                    "next_calibration_date": "DataProssimaTaratura"},
    "reference_masses": {"code": "CodiceMassa", "serial_number": "Matricola", "nominal_value": "ValoreNominale",
                         "unit": "UM", "accuracy_class": "Classe"},
}


# Campi identificativi: mai convertiti in numero (preserva zeri iniziali, es. "000123")
TEXT_FIELDS = {"code", "customer_code", "serial_number", "vat_number", "tax_code", "phone", "internal_code",
               "set_code", "accuracy_class", "unit"}


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    v = str(value).strip()
    return v or None


def _coerce(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        v = value.strip()
        if v == "":
            return None
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(v, fmt).date()
            except ValueError:
                pass
        if any(c.isdigit() for c in v) and all(c in "0123456789.,-+eE" for c in v):
            try:  # formato italiano 1.234,56
                return Decimal(v.replace(".", "").replace(",", ".") if "," in v else v)
            except InvalidOperation:
                return v
        return v
    return value


class ImportService:
    def __init__(self, session: Session) -> None:
        self.s = session

    def run(self, *, data: bytes, filename: str, source: str, target: str, mapping: dict[str, str] | None,
            dry_run: bool = True, options: dict | None = None) -> ImportJob:
        if target not in TARGETS:
            raise BusinessRuleError(f"Destinazione import non supportata: {target}")
        if source == "scaleman" and not mapping:
            mapping = SCALEMAN_PRESETS[target]
        if not mapping:
            raise BusinessRuleError("Mapping colonne obbligatorio")
        schema, model = TARGETS[target]
        job = ImportJob(source=source, target=target, filename=filename, mapping=mapping, dry_run=dry_run,
                        status="running", errors=[])
        self.s.add(job)
        self.s.flush()
        customers_by_code: dict[str, Any] = {}
        errors: list[dict] = []
        total = ok = 0
        for idx, row in enumerate(read_rows(data, filename, **(options or {})), start=2):
            total += 1
            record = {
                dst: (_text(row[src]) if dst in TEXT_FIELDS else _coerce(row[src]))
                for dst, src in mapping.items() if src in row
            }
            record = {k: v for k, v in record.items() if v is not None}
            try:
                if target == "instruments":
                    code = record.pop("customer_code", None)
                    if code not in customers_by_code:
                        customers_by_code[code] = self.s.scalar(select(Customer.id).where(Customer.code == code))
                    if customers_by_code[code] is None:
                        raise ValueError(f"Cliente con codice '{code}' inesistente")
                    record["customer_id"] = customers_by_code[code]
                dto = schema.model_validate(record)
                payload = dto.model_dump(exclude={"sites", "contacts", "certificate"})
                with self.s.begin_nested() as sp:
                    self.s.add(model(**payload))
                    self.s.flush()
                    if dry_run:
                        sp.rollback()
                ok += 1
            except (ValidationError, ValueError, IntegrityError) as exc:
                msg = exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else str(exc).splitlines()[0]
                errors.append({"row": idx, "error": msg})
        job.rows_total, job.rows_ok, job.rows_error = total, ok, len(errors)
        job.errors = errors[:1000]
        job.status = "validated" if dry_run else "completed"
        self.s.flush()
        return job
