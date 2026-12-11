"""Campi ricercabili, filtrabili e ordinabili per ogni anagrafica.

Il nome del campo coincide con quello delle colonne della tabella nel frontend, così i filtri di
colonna funzionano su tutto l'archivio (lato server) e non solo sulla pagina visualizzata.
I campi di tabelle collegate (cliente, sede, certificato corrente...) sono sottoquery correlate.
"""
from typing import Any

from sqlalchemy import String, cast, func, select

from app.infrastructure.db import models as m
from app.infrastructure.repositories.base import Related

C, S = m.Customer, m.CustomerSite


def _current_cert(col: Any) -> Any:
    c = m.ReferenceMassCertificate
    return (select(col).where(c.mass_id == m.ReferenceMass.id, c.is_current.is_(True), c.deleted_at.is_(None))
            .limit(1).scalar_subquery())


def customer_fields() -> dict[str, Any]:
    c = m.Customer
    return {
        "code": c.code, "business_name": c.business_name, "vat_number": c.vat_number, "website": c.website,
        "tax_code": c.tax_code, "email": c.email, "pec": c.pec, "phone": c.phone, "notes": c.notes,
    }


def site_fields() -> dict[str, Any]:
    s = m.CustomerSite
    return {
        "code": s.code, "name": s.name, "address": s.address, "zip_code": s.zip_code, "city": s.city,
        "province": s.province, "vat_number": s.vat_number, "phone": s.phone, "fax": s.fax, "email": s.email,
        "manager": s.manager, "notes": s.notes, "site_type": s.site_type,
        "customer_code": Related(s.customer_id, C.code, C.id),
        "customer_name": Related(s.customer_id, C.business_name, C.id),
    }


def instrument_fields() -> dict[str, Any]:
    i = m.Instrument
    ranges_text = cast(i.ranges, String)
    return {
        "site_code": Related(i.site_id, S.code, S.id),
        "site_name": Related(i.site_id, S.name, S.id),
        "site_city": Related(i.site_id, S.city, S.id),
        "customer_name": Related(i.customer_id, C.business_name, C.id),
        "customer_code": Related(i.customer_id, C.code, C.id),
        "accuracy_class": i.accuracy_class, "model": i.model, "serial_number": i.serial_number,
        "manufacturer": i.manufacturer, "description": i.description, "internal_code": i.internal_code,
        "location": i.location, "notes": i.notes, "status": i.status,
        "max_capacity": i.max_capacity, "division_d": i.division_d, "min_capacity": i.min_capacity,
        "portate": ranges_text, "divisioni": ranges_text,
    }


def mass_fields() -> dict[str, Any]:
    r, c = m.ReferenceMass, m.ReferenceMassCertificate
    return {
        "code": r.code, "set_code": r.set_code, "serial_number": r.serial_number, "nominal_value": r.nominal_value,
        "unit": r.unit, "accuracy_class": r.accuracy_class, "notes": r.notes, "status": r.status,
        "cert": _current_cert(c.certificate_number), "issue": _current_cert(c.issue_date),
        "ctype": _current_cert(c.certificate_type), "issuer": _current_cert(c.issuer),
        "expiry": _current_cert(c.expiry_date),
    }


def technician_fields() -> dict[str, Any]:
    t = m.Technician
    return {"employee_code": t.employee_code, "last_name": t.last_name, "first_name": t.first_name,
            "email": t.email, "phone": t.phone, "is_active": t.is_active,
            "full_name": func.concat(t.first_name, " ", t.last_name)}


def intervention_fields() -> dict[str, Any]:
    v, t = m.Intervention, m.Technician
    return {
        "number": v.number, "planned_date": v.planned_date, "status": v.status, "description": v.description,
        "customer_name": Related(v.customer_id, C.business_name, C.id),
        "technician_name": (select(func.concat(t.first_name, " ", t.last_name)).where(t.id == v.technician_id)
                            .limit(1).scalar_subquery()),
    }


def calibration_fields() -> dict[str, Any]:
    c, i = m.Calibration, m.Instrument
    return {
        "number": c.number, "calibration_date": c.calibration_date, "status": c.status,
        "overall_passed": c.overall_passed, "reviewed_by": c.reviewed_by, "approved_by": c.approved_by,
        "created_by": c.created_by,
        "serial_number": Related(c.instrument_id, i.serial_number, i.id),
        "model": Related(c.instrument_id, i.model, i.id),
        "customer_name": Related(c.instrument_id, select(C.business_name).where(C.id == i.customer_id)
                                 .limit(1).scalar_subquery(), i.id),
    }
