from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.db.models import Calibration, CalibrationReport, Instrument, Intervention

from .deadlines import DeadlineService


class DashboardService:
    def __init__(self, session: Session) -> None:
        self.s = session

    def summary(self) -> dict:
        today = date.today()
        year_start = date(today.year, 1, 1)
        count = lambda stmt: self.s.scalar(stmt) or 0  # noqa: E731

        cal_by_status = dict(self.s.execute(
            select(Calibration.status, func.count()).where(Calibration.deleted_at.is_(None)).group_by(Calibration.status)
        ).all())
        issued_ytd = count(select(func.count()).select_from(CalibrationReport).where(
            CalibrationReport.issued_at >= year_start, CalibrationReport.revision == 0))
        fails_ytd = count(select(func.count()).select_from(Calibration).where(
            Calibration.calibration_date >= year_start, Calibration.overall_passed.is_(False),
            Calibration.deleted_at.is_(None)))
        done_ytd = count(select(func.count()).select_from(Calibration).where(
            Calibration.calibration_date >= year_start, Calibration.status == "approved",
            Calibration.deleted_at.is_(None)))
        revisions_ytd = count(select(func.count()).select_from(CalibrationReport).where(
            CalibrationReport.issued_at >= year_start, CalibrationReport.revision > 0))
        overdue = count(select(func.count()).select_from(Instrument).where(
            Instrument.deleted_at.is_(None), Instrument.status == "active",
            Instrument.next_calibration_date < today))
        planned = self.s.scalars(
            select(Intervention).where(Intervention.deleted_at.is_(None),
                                       Intervention.status.in_(("planned", "in_progress")),
                                       Intervention.planned_date <= today + timedelta(days=14))
            .order_by(Intervention.planned_date).limit(20)
        ).all()
        monthly = self.s.execute(
            select(func.date_trunc("month", Calibration.calibration_date).label("m"), func.count())
            .where(Calibration.deleted_at.is_(None), Calibration.calibration_date >= today - timedelta(days=365))
            .group_by("m").order_by("m")
        ).all()
        return {
            "kpi": {
                "calibrations_open": sum(v for k, v in cal_by_status.items() if k in ("draft", "calculated", "reviewed")),
                "calibrations_to_review": cal_by_status.get("calculated", 0),
                "calibrations_to_approve": cal_by_status.get("reviewed", 0),
                "certificates_issued_ytd": issued_ytd,
                "calibrations_approved_ytd": done_ytd,
                "non_conformity_rate_ytd": round(fails_ytd / done_ytd, 4) if done_ytd else 0.0,
                "report_revisions_ytd": revisions_ytd,
                "instruments_overdue": overdue,
            },
            "calibrations_by_status": cal_by_status,
            "deadlines": [d.dict() for d in DeadlineService(self.s).upcoming(days=30)][:50],
            "planned_interventions": [
                {"id": str(i.id), "number": i.number, "planned_date": i.planned_date.isoformat(),
                 "customer": i.customer_name, "technician": i.technician_name, "status": i.status}
                for i in planned
            ],
            "monthly_calibrations": [{"month": m.date().isoformat()[:7], "count": c} for m, c in monthly],
        }
