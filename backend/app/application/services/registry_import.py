"""Import del file anagrafiche (fogli Clienti, Sedi, Strumenti, Masse).

Formato atteso (intestazioni alla prima riga, nomi dei fogli e delle colonne senza distinzione
maiuscole/minuscole):

* **Clienti**: Codice Cliente, Ragione Sociale Principale, Partita IVA, Web
* **Sedi**: Codice Sede, Codice Cliente, Tipo Sede (L/S), Nome Registrato, Indirizzo, CAP, Località,
  Provincia, Partita IVA, Telefono, FAX, E-Mail, Responsabile, Note cliente
* **Strumenti**: Codice Sede, Classe, Modello, Serial Number, Portate, Divisioni, Tipo,
  Matricola Utilizzatore, Costruttore, Ubicazione, Note strumento
  (multi-campo: ``1500 kg\\3000 kg\\6000 kg`` con ``0,5 kg\\1 kg\\2 kg``)
* **Masse**: Codice Massa, Pesiera, Matricola, Peso nominale, Peso effettivo (g), Certificato/rapporto,
  Data taratura, Classe OIML, Tipo, Emittente, Incertezza, Note / dati mancanti

I fogli vengono importati in quest'ordine; un foglio assente viene saltato. I record esistenti
vengono aggiornati (clienti, sedi e masse per codice; strumenti per sede + matricola + matricola
utilizzatore + modello + costruttore), gli altri inseriti. Ogni riga è isolata in un savepoint:
una riga errata non blocca le altre. In *dry run* tutto viene annullato alla fine.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    Customer,
    CustomerSite,
    ImportJob,
    Instrument,
    ReferenceMass,
    ReferenceMassCertificate,
)
from app.infrastructure.importers.readers import read_workbook

SHEETS = ("Clienti", "Sedi", "Strumenti", "Masse")
COLUMNS: dict[str, tuple[str, ...]] = {
    "Clienti": ("Codice Cliente", "Ragione Sociale Principale", "Partita IVA", "Web"),
    "Sedi": ("Codice Sede", "Codice Cliente", "Tipo Sede", "Nome Registrato", "Indirizzo", "CAP", "Località",
             "Provincia", "Partita IVA", "Telefono", "FAX", "E-Mail", "Responsabile", "Note cliente"),
    "Strumenti": ("Codice Sede", "Classe", "Modello", "Serial Number", "Portate", "Divisioni", "Tipo",
                  "Matricola Utilizzatore", "Costruttore", "Ubicazione", "Note strumento"),
    "Masse": ("Codice Massa", "Pesiera", "Matricola", "Peso nominale", "Peso effettivo (g)", "Certificato/rapporto",
              "Data taratura", "Classe OIML", "Tipo", "Emittente", "Incertezza", "Note / dati mancanti"),
}
REQUIRED: dict[str, tuple[str, ...]] = {
    "Clienti": ("Codice Cliente", "Ragione Sociale Principale"),
    "Sedi": ("Codice Sede", "Codice Cliente"),
    "Strumenti": ("Codice Sede", "Portate", "Divisioni"),
    "Masse": ("Codice Massa", "Peso nominale"),
}

UNIT_IN_KG = {"mg": Decimal("0.000001"), "g": Decimal("0.001"), "kg": Decimal(1), "t": Decimal(1000)}
INSTRUMENT_CLASSES = {"I", "II", "III", "IIII"}
MASS_CLASSES = {"E1", "E2", "F1", "F2", "M1", "M12", "M2", "M23", "M3"}
MASS_CLASS_ALIASES = {"M1-2": "M12", "M2-3": "M23", "ND": None, "N.D.": None, "": None}
LAT_VALIDITY_MONTHS = 24
OTHER_VALIDITY_MONTHS = 12
_QTY = re.compile(r"^\s*([0-9.,]+(?:[eE][-+]?\d+)?)\s*([a-zA-Z]+)\s*$")


class RowError(ValueError):
    pass


# ------------------------------------------------------------------ conversioni
def text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    v = str(value).strip()
    return v or None


def vat(value: Any) -> str | None:
    """P.IVA: Excel perde gli zeri iniziali (1606370169 → 01606370169)."""
    v = text(value)
    if v and v.isdigit() and len(v) < 11:
        v = v.zfill(11)
    return v


def number(value: Any) -> Decimal:
    if isinstance(value, int | float | Decimal):
        return Decimal(str(value))
    v = str(value).strip()
    if "," in v:  # formato italiano: 1.234,56
        v = v.replace(".", "").replace(",", ".")
    try:
        return Decimal(v)
    except InvalidOperation as exc:
        raise RowError(f"Valore numerico non valido: '{value}'") from exc


def quantity(value: Any, label: str) -> tuple[Decimal, str]:
    """'0,5 kg' → (Decimal('0.5'), 'kg')."""
    m = _QTY.match(str(value))
    if not m or m.group(2).lower() not in UNIT_IN_KG:
        raise RowError(f"{label}: formato non riconosciuto '{value}' (atteso es. '60 kg')")
    return number(m.group(1)), m.group(2).lower()


def convert(value: Decimal, from_unit: str, to_unit: str) -> Decimal:
    return value * UNIT_IN_KG[from_unit] / UNIT_IN_KG[to_unit]


def parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date()
        except ValueError:
            pass
    raise RowError(f"Data non valida: '{value}'")


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def parse_ranges(portate: Any, divisioni: Any) -> list[dict[str, str]]:
    """Portate/divisioni separate da '\\' (multi-campo). Restituisce [{max_capacity, division_d, unit}]."""
    caps = [p for p in str(portate).split("\\") if p.strip()]
    divs = [d for d in str(divisioni).split("\\") if d.strip()]
    if len(caps) != len(divs):
        raise RowError(f"Numero di portate ({len(caps)}) diverso dal numero di divisioni ({len(divs)})")
    out = []
    for c, d in zip(caps, divs, strict=True):
        cap, cu = quantity(c, "Portata")
        div, du = quantity(d, "Divisione")
        if cap <= 0 or div <= 0:
            raise RowError("Portata e divisione devono essere maggiori di zero")
        out.append({"max_capacity": str(cap), "division_d": str(convert(div, du, cu).normalize()), "unit": cu})
    return out


# ------------------------------------------------------------------ esito
@dataclass
class SheetStats:
    total: int = 0
    created: int = 0
    updated: int = 0
    errors: int = 0

    def as_dict(self) -> dict[str, int]:
        return {"total": self.total, "created": self.created, "updated": self.updated, "errors": self.errors}


@dataclass
class ImportOutcome:
    sheets: dict[str, SheetStats] = field(default_factory=dict)
    messages: list[dict[str, Any]] = field(default_factory=list)

    def error(self, sheet: str, row: int | None, msg: str) -> None:
        self.messages.append({"sheet": sheet, "row": row, "level": "error", "error": msg})

    def warning(self, sheet: str, row: int | None, msg: str) -> None:
        self.messages.append({"sheet": sheet, "row": row, "level": "warning", "error": msg})


# ------------------------------------------------------------------ servizio
class RegistryWorkbookImporter:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.customers: dict[str, Customer] = {}
        self.sites: dict[str, CustomerSite] = {}

    # -- API pubblica
    def run(self, *, data: bytes, filename: str, dry_run: bool = True) -> tuple[ImportJob, ImportOutcome]:
        job = ImportJob(source="excel", target="anagrafiche", filename=filename, mapping={}, dry_run=dry_run,
                        status="running", errors=[])
        self.s.add(job)
        self.s.flush()
        outcome = ImportOutcome()
        try:
            book = read_workbook(data)
        except Exception as exc:  # file corrotto / non xlsx
            raise RowError(f"File Excel non leggibile: {exc}") from exc
        by_name = {name.strip().lower(): rows for name, rows in book.items()}
        if not any(s.lower() in by_name for s in SHEETS):
            raise RowError("Nessun foglio riconosciuto: attesi " + ", ".join(SHEETS))

        outer = self.s.begin_nested()
        handlers = {"Clienti": self._customer, "Sedi": self._site, "Strumenti": self._instrument,
                    "Masse": self._mass}
        for sheet in SHEETS:
            rows = by_name.get(sheet.lower())
            if rows is None:
                outcome.warning(sheet, None, "Foglio assente: saltato")
                continue
            stats = outcome.sheets.setdefault(sheet, SheetStats())
            rows = [self._normalize(sheet, r) for r in rows]
            missing = [c for c in REQUIRED[sheet] if rows and c not in rows[0]]
            if missing:
                outcome.error(sheet, 1, "Colonne mancanti: " + ", ".join(missing))
                stats.errors += 1
                continue
            if sheet == "Strumenti":
                self._load_instruments(rows)
            for row in rows:
                key = text(row.get(REQUIRED[sheet][0]))
                if key and key.upper() == "TOTALE":
                    continue  # riga di riepilogo in fondo al foglio
                stats.total += 1
                try:
                    with self.s.begin_nested():
                        created = handlers[sheet](row, outcome)
                        self.s.flush()
                    if created:
                        stats.created += 1
                    else:
                        stats.updated += 1
                except (RowError, IntegrityError) as exc:
                    stats.errors += 1
                    msg = str(exc.orig).splitlines()[0] if isinstance(exc, IntegrityError) and exc.orig else str(exc)
                    outcome.error(sheet, row["__row__"], msg)
        if dry_run:
            outer.rollback()
        else:
            outer.commit()

        job.rows_total = sum(s.total for s in outcome.sheets.values())
        job.rows_error = sum(s.errors for s in outcome.sheets.values())
        job.rows_ok = job.rows_total - job.rows_error
        job.mapping = {"sheets": {k: v.as_dict() for k, v in outcome.sheets.items()}}
        job.errors = outcome.messages[:2000]
        job.status = "validated" if dry_run else "completed"
        self.s.flush()
        return job, outcome

    # -- utilità
    @staticmethod
    def _normalize(sheet: str, row: dict[str, Any]) -> dict[str, Any]:
        canon = {c.lower(): c for c in COLUMNS[sheet]}
        return {canon.get(str(k).strip().lower(), k): v for k, v in row.items()}

    def _customer_by_code(self, code: str) -> Customer | None:
        if code not in self.customers:
            self.customers[code] = self.s.scalar(select(Customer).where(Customer.code == code))
        return self.customers[code]

    def _site_by_code(self, code: str) -> CustomerSite | None:
        if code not in self.sites:
            self.sites[code] = self.s.scalar(select(CustomerSite).where(CustomerSite.code == code))
        return self.sites[code]

    @staticmethod
    def _apply(obj: Any, values: dict[str, Any]) -> None:
        for k, v in values.items():
            if getattr(obj, k) != v:
                setattr(obj, k, v)
        if getattr(obj, "deleted_at", None) is not None:
            obj.deleted_at = None  # ricompare nel file: viene ripristinato

    # -- Clienti
    def _customer(self, row: dict[str, Any], out: ImportOutcome) -> bool:
        code = text(row.get("Codice Cliente"))
        name = text(row.get("Ragione Sociale Principale"))
        if not code:
            raise RowError("Codice Cliente mancante")
        if not name:
            raise RowError("Ragione Sociale mancante")
        values = {"business_name": name[:255], "vat_number": vat(row.get("Partita IVA")),
                  "website": text(row.get("Web"))}
        obj = self._customer_by_code(code)
        if obj is None:
            obj = Customer(code=code, is_active=True, custom_fields={}, **values)
            self.s.add(obj)
            self.s.flush()  # in cache solo se l'inserimento è riuscito
            self.customers[code] = obj
            return True
        self._apply(obj, values)
        return False

    # -- Sedi
    def _site(self, row: dict[str, Any], out: ImportOutcome) -> bool:
        code = text(row.get("Codice Sede"))
        if not code:
            raise RowError("Codice Sede mancante")
        cust_code = text(row.get("Codice Cliente"))
        customer = self._customer_by_code(cust_code) if cust_code else None
        if customer is None:
            raise RowError(f"Cliente '{cust_code}' inesistente")
        site_type = (text(row.get("Tipo Sede")) or "").upper() or None
        if site_type not in (None, "L", "S"):
            raise RowError(f"Tipo Sede non valido: '{site_type}' (ammessi L, S)")
        values = {
            "customer_id": customer.id, "site_type": site_type, "is_main": site_type == "L",
            "name": text(row.get("Nome Registrato")) or customer.business_name,
            "address": text(row.get("Indirizzo")), "zip_code": text(row.get("CAP")),
            "city": text(row.get("Località")), "province": text(row.get("Provincia")),
            "vat_number": vat(row.get("Partita IVA")), "phone": text(row.get("Telefono")),
            "fax": text(row.get("FAX")), "email": text(row.get("E-Mail")),
            "manager": text(row.get("Responsabile")), "notes": text(row.get("Note cliente")),
        }
        obj = self._site_by_code(code)
        if obj is None:
            obj = CustomerSite(code=code, country="IT", **values)
            self.s.add(obj)
            self.s.flush()  # in cache solo se l'inserimento è riuscito
            self.sites[code] = obj
            return True
        self._apply(obj, values)
        return False

    # -- Strumenti
    @staticmethod
    def _instrument_key(site_id: Any, serial: str | None, user_code: str | None, model: str | None,
                        manufacturer: str | None) -> tuple:
        return (site_id, *((v or "").strip().lower() for v in (serial, user_code, model, manufacturer)))

    def _load_instruments(self, rows: list[dict[str, Any]]) -> None:
        """Strumenti esistenti delle sedi presenti nel foglio, per l'aggiornamento (anche con duplicati)."""
        site_ids = [s.id for c in {text(r.get("Codice Sede")) for r in rows} if c and (s := self._site_by_code(c))]
        self.instrument_pool: dict[tuple, list[Instrument]] = {}
        if not site_ids:
            return
        for inst in self.s.scalars(select(Instrument).where(Instrument.site_id.in_(site_ids),
                                                            Instrument.deleted_at.is_(None))
                                   .order_by(Instrument.created_at)):
            key = self._instrument_key(inst.site_id, inst.serial_number, inst.internal_code, inst.model,
                                       inst.manufacturer)
            self.instrument_pool.setdefault(key, []).append(inst)

    def _instrument(self, row: dict[str, Any], out: ImportOutcome) -> bool:
        site_code = text(row.get("Codice Sede"))
        site = self._site_by_code(site_code) if site_code else None
        if site is None:
            raise RowError(f"Sede '{site_code}' inesistente")
        if row.get("Portate") in (None, "") or row.get("Divisioni") in (None, ""):
            raise RowError("Portate/Divisioni mancanti")
        ranges = parse_ranges(row["Portate"], row["Divisioni"])
        main = max(ranges, key=lambda r: convert(Decimal(r["max_capacity"]), r["unit"], "kg"))
        cls = (text(row.get("Classe")) or "").upper() or None
        if cls is not None and cls not in INSTRUMENT_CLASSES:
            raise RowError(f"Classe non valida: '{cls}' (ammesse I, II, III, IIII)")
        serial, user_code = text(row.get("Serial Number")), text(row.get("Matricola Utilizzatore"))
        model, manufacturer = text(row.get("Modello")), text(row.get("Costruttore"))
        values = {
            "site_id": site.id, "customer_id": site.customer_id, "accuracy_class": cls, "model": model,
            "serial_number": serial, "internal_code": user_code, "manufacturer": manufacturer,
            "description": text(row.get("Tipo")), "location": text(row.get("Ubicazione")),
            "notes": text(row.get("Note strumento")), "unit": main["unit"],
            "max_capacity": Decimal(main["max_capacity"]), "division_d": Decimal(main["division_d"]),
            "ranges": ranges if len(ranges) > 1 else [],
        }
        key = self._instrument_key(site.id, serial, user_code, model, manufacturer)
        pool = self.instrument_pool.get(key)
        if pool:
            self._apply(pool.pop(0), values)
            return False
        self.s.add(Instrument(instrument_type="NAWI", status="active", calibration_interval_months=12,
                              custom_fields={}, **values))
        return True

    # -- Masse
    def _mass(self, row: dict[str, Any], out: ImportOutcome) -> bool:
        code = text(row.get("Codice Massa"))
        if not code:
            raise RowError("Codice Massa mancante")
        nominal, unit = quantity(row.get("Peso nominale"), "Peso nominale")
        if nominal <= 0:
            raise RowError("Peso nominale deve essere maggiore di zero")
        raw_cls = (text(row.get("Classe OIML")) or "").upper()
        if raw_cls in MASS_CLASS_ALIASES:
            cls = MASS_CLASS_ALIASES[raw_cls]
        elif raw_cls in MASS_CLASSES:
            cls = raw_cls
        else:
            raise RowError(f"Classe OIML non valida: '{raw_cls}'")
        values = {"set_code": text(row.get("Pesiera")), "serial_number": text(row.get("Matricola")),
                  "nominal_value": nominal, "unit": unit, "accuracy_class": cls,
                  "notes": text(row.get("Note / dati mancanti"))}
        obj = self.s.scalar(select(ReferenceMass).where(ReferenceMass.code == code))
        created = obj is None
        if created:
            obj = ReferenceMass(code=code, status="active", **values)
            self.s.add(obj)
            self.s.flush()
        else:
            self._apply(obj, values)
        self._mass_certificate(obj, row, out)
        return created

    def _mass_certificate(self, mass: ReferenceMass, row: dict[str, Any], out: ImportOutcome) -> None:
        number_ = text(row.get("Certificato/rapporto"))
        issued = parse_date(row.get("Data taratura"))
        if not number_ or not issued:
            out.warning("Masse", row["__row__"], f"Massa {mass.code}: certificato o data taratura mancanti, "
                                                 "massa importata senza certificato")
            return
        kind = text(row.get("Tipo"))
        months = LAT_VALIDITY_MONTHS if kind and "LAT" in kind.upper() else OTHER_VALIDITY_MONTHS
        correction = Decimal(0)
        if row.get("Peso effettivo (g)") not in (None, ""):
            actual = convert(number(row["Peso effettivo (g)"]), "g", mass.unit)
            correction = actual - Decimal(mass.nominal_value)
        uncertainty = Decimal(0)
        if row.get("Incertezza") not in (None, ""):
            u, uu = quantity(row["Incertezza"], "Incertezza")
            uncertainty = convert(u, uu, mass.unit)
        else:
            out.warning("Masse", row["__row__"], f"Massa {mass.code}: incertezza mancante (impostata a 0)")
        values = {"certificate_type": kind, "issuer": text(row.get("Emittente")) or "n.d.",
                  "issue_date": issued, "expiry_date": add_months(issued, months),
                  "conventional_mass_correction": correction, "expanded_uncertainty": uncertainty}
        current = self.s.scalar(select(ReferenceMassCertificate).where(
            ReferenceMassCertificate.mass_id == mass.id, ReferenceMassCertificate.deleted_at.is_(None),
            ReferenceMassCertificate.certificate_number == number_, ReferenceMassCertificate.issue_date == issued))
        if current is not None:
            values.pop("expiry_date")  # una scadenza già registrata (anche corretta a mano) non viene toccata
            self._apply(current, values)
            return
        newest = self.s.scalar(select(ReferenceMassCertificate.issue_date).where(
            ReferenceMassCertificate.mass_id == mass.id, ReferenceMassCertificate.is_current.is_(True),
            ReferenceMassCertificate.deleted_at.is_(None)))
        is_current = newest is None or issued >= newest
        if is_current:
            self.s.execute(update(ReferenceMassCertificate)
                           .where(ReferenceMassCertificate.mass_id == mass.id,
                                  ReferenceMassCertificate.is_current.is_(True))
                           .values(is_current=False, version=ReferenceMassCertificate.version + 1))
        else:
            out.warning("Masse", row["__row__"], f"Massa {mass.code}: certificato {number_} più vecchio di quello "
                                                 "vigente, registrato solo nello storico")
        self.s.add(ReferenceMassCertificate(mass_id=mass.id, certificate_number=number_, is_current=is_current,
                                            coverage_factor=Decimal(2), **values))
        self.s.expire(mass, ["certificates"])
