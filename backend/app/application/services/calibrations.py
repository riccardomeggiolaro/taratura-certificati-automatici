"""Casi d'uso della taratura.

Workflow:  draft ──calculate──▶ calculated ──review──▶ reviewed ──approve──▶ approved
              ▲                     │                     │                    │
              └──── set_tests ──────┴─────────────────────┘        reopen (motivazione)
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from app.application.schemas.calibration import CalibrationCreate, CalibrationTestsPayload, CalibrationUpdate
from app.core.context import get_context
from app.domain.calibration import (
    ENGINE_VERSION,
    CalculationProfile,
    CalibrationCalculationError,
    CalibrationEngine,
    CalibrationInput,
    EccentricityInput,
    IndicationPoint,
    InstrumentSpec,
    ReferenceWeight,
    RepeatabilityInput,
)
from app.domain.common.errors import BusinessRuleError, ForbiddenError, NotFoundError
from app.infrastructure.db.models import (
    CalculationProfileRecord,
    Calibration,
    CalibrationReading,
    CalibrationReadingMass,
    CalibrationTest,
    Instrument,
    ReferenceMass,
    Technician,
)
from app.infrastructure.repositories.sequences import SequenceRepository

from .crud import CrudService
from .registry import ReferenceMassService, TechnicianService

UNIT_TO_KG = {"mg": Decimal("1e-6"), "g": Decimal("1e-3"), "kg": Decimal(1), "t": Decimal(1000)}
EDITABLE = ("draft", "calculated")


def dec_str(value: Decimal | None) -> str:
    """Decimal senza zeri superflui e senza notazione esponenziale (30.000 → '30')."""
    if value is None:
        return ""
    return format(value.normalize(), "f")


def convert(value: Decimal, src: str, dst: str) -> Decimal:
    if src == dst:
        return value
    try:
        return value * UNIT_TO_KG[src] / UNIT_TO_KG[dst]
    except KeyError as exc:
        raise BusinessRuleError(f"Unità non convertibile: {src} → {dst}") from exc


class CalibrationService(CrudService[Calibration]):
    def __init__(self, repo, masses: ReferenceMassService) -> None:  # noqa: ANN001
        super().__init__(repo)
        self.masses = masses
        self.s = repo.session

    # ------------------------------------------------------------------ helpers
    def _profile(self, profile_id: uuid.UUID | None) -> CalculationProfileRecord:
        stmt = select(CalculationProfileRecord).where(CalculationProfileRecord.deleted_at.is_(None),
                                                      CalculationProfileRecord.is_active.is_(True))
        stmt = stmt.where(CalculationProfileRecord.id == profile_id) if profile_id else stmt.where(
            CalculationProfileRecord.is_default.is_(True))
        prof = self.s.scalar(stmt)
        if prof is None:
            raise NotFoundError("Profilo di calcolo non trovato o non attivo")
        return prof

    def _editable(self, cal: Calibration) -> None:
        if cal.status not in EDITABLE:
            raise BusinessRuleError(f"Taratura in stato '{cal.status}': non modificabile. Usare 'riapri'.")

    # ------------------------------------------------------------------ creazione
    def create(self, data: CalibrationCreate) -> Calibration:
        inst = self.s.get(Instrument, data.instrument_id)
        if inst is None or inst.deleted_at or inst.status != "active":
            raise BusinessRuleError("Strumento inesistente o non attivo")
        tech = self.s.get(Technician, data.technician_id)
        if tech is None or not tech.is_active:
            raise BusinessRuleError("Tecnico inesistente o non attivo")
        if not TechnicianService.is_authorized(tech, "calibrate", data.calibration_date, inst.accuracy_class,
                                               inst.instrument_type, convert(inst.max_capacity, inst.unit, "kg")):
            raise BusinessRuleError(
                f"{tech.full_name} non è autorizzato alla taratura di questo strumento alla data indicata",
                code="technician_not_authorized")
        prof = self._profile(data.profile_id)
        number = SequenceRepository(self.s).next_number("calibration", data.calibration_date.year)
        cal = Calibration(number=number, status="draft", **data.model_dump(exclude={"profile_id"}),
                          profile_id=prof.id)
        return self._guard(lambda: self.repo.add(cal))

    def update(self, id_: uuid.UUID, data: CalibrationUpdate) -> Calibration:
        cal = self.repo.get(id_)
        self._editable(cal)
        payload = data.model_dump(exclude_unset=True)
        version = payload.pop("version")
        payload["status"] = "draft"
        payload["results"] = None
        return self.repo.update(cal, payload, version)

    # ------------------------------------------------------------------ dati prove
    def set_tests(self, id_: uuid.UUID, data: CalibrationTestsPayload) -> Calibration:
        cal = self.repo.get(id_)
        self._editable(cal)
        self.repo._check_version(cal, data.version)
        cal.tests.clear()
        self.s.flush()
        inst_unit = cal.instrument.unit
        certs: dict[uuid.UUID, uuid.UUID] = {}

        def cert_for(mid: uuid.UUID) -> uuid.UUID:
            if mid not in certs:
                certs[mid] = self.masses.certificate_valid_on(mid, cal.calibration_date).id
            return certs[mid]

        def attach(r: CalibrationReading, mass_ids: list[uuid.UUID]) -> CalibrationReading:
            for mid in dict.fromkeys(mass_ids):
                r.masses.append(CalibrationReadingMass(mass_id=mid, certificate_id=cert_for(mid)))
            return r

        def load_of(mass_ids: list[uuid.UUID], load: Decimal | None) -> Decimal:
            if not mass_ids:
                return load  # type: ignore[return-value]
            total = Decimal(0)
            for mid in mass_ids:
                m = self.s.get(ReferenceMass, mid)
                if m is None or m.deleted_at:
                    raise NotFoundError("Massa campione non trovata")
                total += convert(m.nominal_value, m.unit, inst_unit)
            return total

        seq = 0
        for rep in data.repeatability:
            t = CalibrationTest(test_type="repeatability", sequence=seq, load=load_of(rep.mass_ids, rep.load))
            t.readings = [attach(CalibrationReading(sequence=i, indication=v), rep.mass_ids)
                          for i, v in enumerate(rep.indications)]
            cal.tests.append(t)
            seq += 1
        if data.eccentricity:
            e = data.eccentricity
            t = CalibrationTest(test_type="eccentricity", sequence=seq, load=load_of(e.mass_ids, e.load))
            readings = []
            if e.center is not None:
                readings.append(CalibrationReading(sequence=0, position="C", indication=e.center))
            readings += [CalibrationReading(sequence=i + 1, position=pos, indication=v)
                         for i, (pos, v) in enumerate(e.positions.items())]
            t.readings = [attach(r, e.mass_ids) for r in readings]
            cal.tests.append(t)
            seq += 1
        t = CalibrationTest(test_type="indication", sequence=seq)
        for i, pt in enumerate(data.indication):
            r = CalibrationReading(sequence=i, indication=pt.indication, zero_indication=pt.zero_indication)
            t.readings.append(attach(r, pt.mass_ids))
        cal.tests.append(t)
        cal.status, cal.results, cal.overall_passed = "draft", None, None
        self.repo._flush()
        return cal

    # ------------------------------------------------------------------ calcolo
    def calculate(self, id_: uuid.UUID, version: int) -> Calibration:
        cal = self.repo.get(id_)
        self._editable(cal)
        self.repo._check_version(cal, version)
        inst = cal.instrument
        prof_rec = self.s.get(CalculationProfileRecord, cal.profile_id)
        profile = CalculationProfile.model_validate(prof_rec.parameters)

        spec = InstrumentSpec(
            max_capacity=float(inst.max_capacity), d=float(inst.division_d),
            e=None,  # divisione unica: e = d
            min_capacity=float(inst.min_capacity or 0), accuracy_class=inst.accuracy_class, unit=inst.unit,
            ranges=tuple(
                (float(convert(Decimal(r["max_capacity"]), r.get("unit", inst.unit), inst.unit)),
                 float(convert(Decimal(r["division_d"]), r.get("unit", inst.unit), inst.unit)))
                for r in (inst.ranges or []) if r.get("max_capacity") and r.get("division_d")
            ),
        )
        reps: list[RepeatabilityInput] = []
        ecc: EccentricityInput | None = None
        points: list[IndicationPoint] = []
        masses_used: dict[str, dict] = {}
        for t in cal.tests:
            if t.test_type == "repeatability":
                reps.append(RepeatabilityInput(float(t.load), [float(r.indication) for r in t.readings]))
            elif t.test_type == "eccentricity":
                center = next((r for r in t.readings if r.position == "C"), None)
                ecc = EccentricityInput(float(t.load), float(center.indication) if center else None,
                                        {r.position: float(r.indication) for r in t.readings if r.position != "C"})
            else:
                for r in t.readings:
                    weights = []
                    for rm in r.masses:
                        mass = self.s.get(ReferenceMass, rm.mass_id)
                        cert = next(c for c in mass.certificates if c.id == rm.certificate_id)
                        weights.append(ReferenceWeight(
                            nominal=float(convert(mass.nominal_value, mass.unit, inst.unit)),
                            correction=float(convert(cert.conventional_mass_correction, mass.unit, inst.unit)),
                            expanded_uncertainty=float(convert(cert.expanded_uncertainty, mass.unit, inst.unit)),
                            coverage_factor=float(cert.coverage_factor),
                            mass_id=str(mass.id), certificate_number=cert.certificate_number,
                            accuracy_class=mass.accuracy_class,
                        ))
                        masses_used[str(mass.id)] = {
                            "code": mass.code, "nominal": dec_str(mass.nominal_value), "unit": mass.unit,
                            "class": mass.accuracy_class, "certificate": cert.certificate_number,
                            "issuer": cert.issuer, "expiry_date": cert.expiry_date.isoformat(),
                        }
                    points.append(IndicationPoint(weights, float(r.indication), float(r.zero_indication or 0)))
        try:
            result = CalibrationEngine(profile).calculate(CalibrationInput(spec, points, reps, ecc))
        except CalibrationCalculationError as exc:
            raise BusinessRuleError(str(exc), code="calculation_error") from exc

        res = result.to_dict()
        res["masses_used"] = list(masses_used.values())
        cal.results = _json_safe(res)
        cal.profile_snapshot = profile.model_dump(mode="json")
        cal.instrument_snapshot = {
            "serial_number": inst.serial_number, "manufacturer": inst.manufacturer, "model": inst.model,
            "description": inst.description, "internal_code": inst.internal_code, "ranges": inst.ranges,
            "max_capacity": dec_str(inst.max_capacity), "min_capacity": dec_str(inst.min_capacity),
            "division_d": dec_str(inst.division_d), "verification_e": dec_str(inst.verification_e),
            "accuracy_class": inst.accuracy_class, "unit": inst.unit, "location": inst.location,
        }
        cal.engine_version = ENGINE_VERSION
        cal.overall_passed = result.overall_passed
        cal.status = "calculated"
        cal.calculated_at = datetime.now(UTC)
        self.repo._flush()
        return cal

    # ------------------------------------------------------------------ workflow
    def review(self, id_: uuid.UUID, version: int) -> Calibration:
        cal = self.repo.get(id_)
        if cal.status != "calculated":
            raise BusinessRuleError("Solo una taratura calcolata può essere revisionata")
        ctx = get_context()
        if cal.technician.user_id and str(cal.technician.user_id) == ctx.user_id:
            raise ForbiddenError("Il riesame deve essere eseguito da persona diversa dall'esecutore")
        return self.repo.update(cal, {"status": "reviewed", "reviewed_by": ctx.username,
                                      "reviewed_at": datetime.now(UTC)}, version)

    def approve(self, id_: uuid.UUID, version: int) -> Calibration:
        cal = self.repo.get(id_)
        if cal.status != "reviewed":
            raise BusinessRuleError("Solo una taratura revisionata può essere approvata")
        ctx = get_context()
        if cal.reviewed_by == ctx.username:
            raise ForbiddenError("Approvazione e riesame devono essere eseguiti da persone diverse")
        return self.repo.update(cal, {"status": "approved", "approved_by": ctx.username,
                                      "approved_at": datetime.now(UTC)}, version)

    def reopen(self, id_: uuid.UUID, version: int, reason: str) -> Calibration:
        cal = self.repo.get(id_)
        if cal.status not in ("calculated", "reviewed", "approved"):
            raise BusinessRuleError("La taratura non è in uno stato riapribile")
        note = f"[{datetime.now(UTC):%Y-%m-%d %H:%M} {get_context().username}] Riapertura: {reason}"
        return self.repo.update(cal, {
            "status": "draft", "reviewed_by": None, "reviewed_at": None, "approved_by": None,
            "approved_at": None, "notes": f"{cal.notes}\n{note}" if cal.notes else note,
        }, version)


def _json_safe(obj):  # noqa: ANN001, ANN202
    """Converte inf/nan (non JSON) in stringhe."""
    if isinstance(obj, float):
        if obj != obj or obj in (float("inf"), float("-inf")):
            return str(obj)
        return obj
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    return obj
