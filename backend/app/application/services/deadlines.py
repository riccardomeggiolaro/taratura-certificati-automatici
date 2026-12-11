"""Scadenzari e notifiche automatiche."""

import logging
from dataclasses import asdict, dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.infrastructure.db.models import (
    CustomerContact,
    Instrument,
    NotificationLog,
    ReferenceMass,
    ReferenceMassCertificate,
    TechnicianAuthorization,
    TechnicianQualification,
)
from app.infrastructure.email.mailer import Mailer

log = logging.getLogger(__name__)


@dataclass
class Deadline:
    kind: str  # instrument_calibration | mass_certificate | technician_qualification | technician_authorization
    entity_id: str
    due_date: date
    days_left: int
    title: str
    customer_id: str | None = None
    customer_name: str | None = None

    def dict(self) -> dict:
        return asdict(self)


class DeadlineService:
    def __init__(self, session: Session) -> None:
        self.s = session

    def upcoming(self, days: int = 60, kinds: set[str] | None = None, include_overdue: bool = True) -> list[Deadline]:
        today = date.today()
        limit = today + timedelta(days=days)
        out: list[Deadline] = []

        def want(k: str) -> bool:
            return kinds is None or k in kinds

        if want("instrument_calibration"):
            q = select(Instrument).where(Instrument.deleted_at.is_(None), Instrument.status == "active",
                                         Instrument.next_calibration_date.is_not(None),
                                         Instrument.next_calibration_date <= limit)
            if not include_overdue:
                q = q.where(Instrument.next_calibration_date >= today)
            for i in self.s.scalars(q):
                out.append(Deadline("instrument_calibration", str(i.id), i.next_calibration_date,
                                    (i.next_calibration_date - today).days,
                                    " ".join(filter(None, (i.manufacturer, i.model, f"s/n {i.serial_number}" if i.serial_number else None))),
                                    str(i.customer_id), i.customer_name))
        if want("mass_certificate"):
            q = (select(ReferenceMassCertificate, ReferenceMass)
                 .join(ReferenceMass, ReferenceMass.id == ReferenceMassCertificate.mass_id)
                 .where(ReferenceMassCertificate.is_current.is_(True), ReferenceMassCertificate.deleted_at.is_(None),
                        ReferenceMass.status == "active", ReferenceMassCertificate.expiry_date <= limit))
            for c, m in self.s.execute(q):
                out.append(Deadline("mass_certificate", str(m.id), c.expiry_date, (c.expiry_date - today).days,
                                    f"Massa {m.code} {m.nominal_value} {m.unit} — cert. {c.certificate_number}"))
        if want("technician_qualification"):
            q = select(TechnicianQualification).where(TechnicianQualification.deleted_at.is_(None),
                                                      TechnicianQualification.expires_on <= limit)
            for qf in self.s.scalars(q):
                out.append(Deadline("technician_qualification", str(qf.id), qf.expires_on,
                                    (qf.expires_on - today).days, f"Qualifica {qf.name}"))
        if want("technician_authorization"):
            q = select(TechnicianAuthorization).where(TechnicianAuthorization.deleted_at.is_(None),
                                                      TechnicianAuthorization.revoked.is_(False),
                                                      TechnicianAuthorization.valid_to <= limit)
            for a in self.s.scalars(q):
                out.append(Deadline("technician_authorization", str(a.id), a.valid_to, (a.valid_to - today).days,
                                    f"Autorizzazione {a.activity}"))
        return sorted(out, key=lambda d: d.due_date)


class NotificationService:
    """Invia un'email per ogni soglia (es. 60/30/7 giorni) una sola volta per scadenza."""

    def __init__(self, session: Session, settings: Settings, mailer: Mailer) -> None:
        self.s = session
        self.settings = settings
        self.mailer = mailer
        self.deadlines = DeadlineService(session)

    def run(self) -> int:
        thresholds = sorted(self.settings.notification_days_ahead)
        sent = 0
        for d in self.deadlines.upcoming(days=max(thresholds), include_overdue=False):
            threshold = next((t for t in thresholds if d.days_left <= t), None)
            if threshold is None:
                continue
            recipients = self._recipients(d)
            if not recipients:
                continue
            entry = NotificationLog(entity_type=d.kind, entity_id=d.entity_id, due_date=d.due_date,
                                    threshold_days=threshold, recipients=", ".join(recipients))
            try:
                with self.s.begin_nested():
                    self.s.add(entry)
                    self.s.flush()
            except IntegrityError:
                continue  # già notificato per questa soglia
            try:
                self.mailer.send(recipients, f"[Scadenza] {d.title} — {d.due_date:%d/%m/%Y}",
                                 f"Promemoria: '{d.title}' scade il {d.due_date:%d/%m/%Y} "
                                 f"(tra {d.days_left} giorni).\n\n{self.settings.lab_name}")
                sent += 1
            except Exception as exc:  # noqa: BLE001
                entry.success, entry.error = False, str(exc)[:1000]
                log.exception("Invio notifica fallito")
        return sent

    def _recipients(self, d: Deadline) -> list[str]:
        if d.kind == "instrument_calibration" and d.customer_id:
            contacts = self.s.scalars(select(CustomerContact).where(
                CustomerContact.customer_id == d.customer_id, CustomerContact.receives_notifications.is_(True),
                CustomerContact.deleted_at.is_(None), CustomerContact.email.is_not(None)))
            emails = [c.email for c in contacts]
            return emails or [self.settings.mail_from]
        return [self.settings.mail_from]  # scadenze interne → casella del laboratorio
