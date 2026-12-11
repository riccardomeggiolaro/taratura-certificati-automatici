"""Emissione, revisione e revoca dei certificati di taratura."""

import calendar
import copy
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.schemas.calibration import IssueReportRequest
from app.core.config import Settings
from app.core.context import get_context
from app.domain.common.errors import BusinessRuleError, ForbiddenError, NotFoundError
from app.infrastructure.db.models import (
    Attachment,
    Calibration,
    CalibrationReport,
    CustomerSite,
    Instrument,
    ReportTemplate,
)
from app.infrastructure.pdf.renderer import DEFAULT_TEMPLATE, PdfRenderer
from app.infrastructure.pdf.signer import PdfSigner
from app.infrastructure.repositories.sequences import SequenceRepository
from app.infrastructure.storage.files import FileStorage

DECISION_RULES = {
    "none": "nessuna dichiarazione di conformità richiesta",
    "simple": "accettazione semplice |E| ≤ EMT (ILAC-G8:09/2019 §4.2.1)",
    "guard_band": "accettazione con banda di guardia |E| + U ≤ EMT (rischio di falsa accettazione ≤ 2,5 %)",
}


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


BUILTIN_TEMPLATE_NAME = "Certificato standard cg-18"


class ReportService:
    def __init__(self, session: Session, settings: Settings, storage: FileStorage,
                 renderer: PdfRenderer, signer: PdfSigner | None) -> None:
        self.s = session
        self.settings = settings
        self.storage = storage
        self.renderer = renderer
        self.signer = signer

    # ------------------------------------------------------------------ modelli
    def active_template(self, code: str) -> ReportTemplate:
        tpl = self.s.scalar(
            select(ReportTemplate)
            .where(ReportTemplate.code == code, ReportTemplate.is_active.is_(True), ReportTemplate.deleted_at.is_(None))
            .order_by(ReportTemplate.revision.desc()).limit(1)
        )
        if code == "DEFAULT" and (tpl is None or (tpl.name == BUILTIN_TEMPLATE_NAME and tpl.content_html != DEFAULT_TEMPLATE)):
            # modello predefinito mai personalizzato: segue il file del programma. Ogni aggiornamento è una
            # nuova revisione, così i certificati già emessi restano legati alla loro.
            last = self.s.scalar(select(func.max(ReportTemplate.revision)).where(ReportTemplate.code == "DEFAULT")) or 0
            tpl = ReportTemplate(code="DEFAULT", revision=last + 1, name=BUILTIN_TEMPLATE_NAME,
                                 content_html=DEFAULT_TEMPLATE, is_active=True)
            self.s.add(tpl)
            self.s.flush()
        if tpl is None:
            raise NotFoundError(f"Modello di rapporto '{code}' non trovato")
        return tpl

    def save_template(self, code: str, name: str, content_html: str) -> ReportTemplate:
        if code == "DEFAULT" and name == BUILTIN_TEMPLATE_NAME:
            name = f"{name} (personalizzato)"  # altrimenti verrebbe sostituito dal modello del programma
        """Ogni salvataggio crea una nuova revisione: i rapporti emessi restano legati alla loro."""
        self.renderer.validate(content_html)
        last = self.s.scalar(select(func.max(ReportTemplate.revision)).where(ReportTemplate.code == code)) or 0
        tpl = ReportTemplate(code=code, revision=last + 1, name=name, content_html=content_html, is_active=True)
        self.s.add(tpl)
        self.s.flush()
        return tpl

    # ------------------------------------------------------------------ emissione
    def issue(self, calibration_id: uuid.UUID, req: IssueReportRequest, can_sign: bool) -> CalibrationReport:
        cal = self.s.scalar(select(Calibration).where(Calibration.id == calibration_id).with_for_update(of=Calibration))
        if cal is None or cal.deleted_at:
            raise NotFoundError("Taratura non trovata")
        if cal.status != "approved":
            raise BusinessRuleError("Il certificato può essere emesso solo per tarature approvate")

        current = self.s.scalar(select(CalibrationReport).where(
            CalibrationReport.calibration_id == cal.id, CalibrationReport.status == "issued"))
        if current is not None:
            if not req.revision_reason:
                raise BusinessRuleError("Esiste già un certificato emesso: indicare il motivo della revisione",
                                        code="revision_reason_required")
            number, revision = current.number, current.revision + 1
        else:
            number, revision = SequenceRepository(self.s).next_number("report"), 0

        if req.sign and not can_sign:
            raise ForbiddenError("Permesso di firma mancante")
        tpl = self.active_template(req.template_code)
        now = datetime.now(UTC)
        username = get_context().username or "system"
        sign = bool(req.sign and self.signer is not None)

        report = CalibrationReport(
            calibration_id=cal.id, number=number, revision=revision, status="issued", template_id=tpl.id,
            issued_by=username, issued_at=now, revision_reason=req.revision_reason if current else None,
            supersedes_id=current.id if current else None, signed=sign,
            signed_by=username if sign else None, signed_at=now if sign else None,
        )
        pdf = self.renderer.render_pdf(tpl.content_html, self._context(cal, report, sign))
        if sign:
            pdf = self.signer.sign(pdf, reason=f"Certificato di taratura {number} rev. {revision}",
                                   location=self.settings.lab_address or self.settings.lab_name,
                                   signer_name=username)
        key, sha = self.storage.save(pdf, f"{number}_r{revision}.pdf")
        report_id = uuid.uuid4()
        att = Attachment(entity_type="calibration_report", entity_id=report_id, category="report",
                         filename=f"{number}_rev{revision}.pdf", content_type="application/pdf",
                         size_bytes=len(pdf), sha256=sha, storage_key=key)
        self.s.add(att)
        self.s.flush()
        report.id, report.attachment_id, report.sha256 = report_id, att.id, sha

        if current is not None:
            current.status = "superseded"
            self.s.flush()  # libera l'indice univoco "un solo issued per taratura"
        self.s.add(report)

        inst = self.s.get(Instrument, cal.instrument_id)
        if inst.last_calibration_date is None or cal.calibration_date >= inst.last_calibration_date:
            inst.last_calibration_date = cal.calibration_date
            inst.next_calibration_date = add_months(cal.calibration_date, inst.calibration_interval_months)
        self.s.flush()
        return report

    def revoke(self, report_id: uuid.UUID, version: int, reason: str) -> CalibrationReport:
        rep = self.s.get(CalibrationReport, report_id)
        if rep is None:
            raise NotFoundError("Certificato non trovato")
        if rep.version != version:
            raise BusinessRuleError("Versione non aggiornata", code="stale_version")
        if rep.status != "issued":
            raise BusinessRuleError("Solo un certificato in vigore può essere revocato")
        rep.status, rep.revoked_reason = "revoked", reason
        self.s.flush()
        return rep

    def pdf(self, report_id: uuid.UUID) -> tuple[CalibrationReport, bytes]:
        rep = self.s.get(CalibrationReport, report_id)
        if rep is None:
            raise NotFoundError("Certificato non trovato")
        att = self.s.get(Attachment, rep.attachment_id)
        data = self.storage.read(att.storage_key)
        import hashlib

        if hashlib.sha256(data).hexdigest() != rep.sha256:
            raise BusinessRuleError("Integrità del file compromessa: hash non corrispondente", code="integrity")
        return rep, data

    def preview_html(self, calibration_id: uuid.UUID, template_code: str = "DEFAULT") -> str:
        cal = self.s.get(Calibration, calibration_id)
        if cal is None or not cal.results:
            raise BusinessRuleError("Taratura non calcolata")
        preview = CalibrationReport(number="ANTEPRIMA", revision=0, issued_at=datetime.now(UTC))
        return self.renderer.render_html(self.active_template(template_code).content_html,
                                         self._context(cal, preview, False))

    # ------------------------------------------------------------------ contesto modello
    @staticmethod
    def _results_for_report(cal: Calibration) -> dict:
        """Completa i risultati calcolati con versioni precedenti del motore (prove di ripetibilità, EMP in e)."""
        results = copy.deepcopy(cal.results or {})
        reps = results.get("repeatability") or []
        tests = sorted((t for t in cal.tests if t.test_type == "repeatability"), key=lambda t: t.sequence)
        snap = cal.instrument_snapshot or {}
        e = float(snap.get("verification_e") or snap.get("division_d") or 0) or None
        for i, r in enumerate(reps):
            if not r.get("indications") and i < len(tests):
                r["indications"] = [float(rd.indication) for rd in sorted(tests[i].readings, key=lambda x: x.sequence)]
            if r.get("mpe_divisions") is None and r.get("mpe") is not None and e:
                r["mpe_divisions"] = r["mpe"] / e
            r.setdefault("standard_uncertainty", r.get("std_dev"))
        return results

    def _context(self, cal: Calibration, report: CalibrationReport, signed: bool) -> dict:
        inst = cal.instrument
        site = self.s.get(CustomerSite, inst.site_id) if inst.site_id else None
        profile = cal.profile_snapshot or {}
        rule = (profile.get("acceptance") or {}).get("decision_rule", "none")
        return {
            "lab": {"name": self.settings.lab_name, "address": self.settings.lab_address,
                    "accreditation": self.settings.lab_accreditation},
            "report": report, "cal": cal, "customer": inst.customer, "site": site,
            "inst": cal.instrument_snapshot or {}, "instrument_type": inst.instrument_type,
            "technician": cal.technician.full_name, "results": self._results_for_report(cal),
            "profile": profile, "dec": min(int(profile.get("decimals", 6)), 6),
            "decision_rule_text": DECISION_RULES.get(rule, rule), "signed": signed,
        }
