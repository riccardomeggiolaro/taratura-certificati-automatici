"""Processo schedulato: notifiche scadenze (giornaliero).

Eseguito come container separato (``scheduler`` in docker-compose) per non duplicare i job
quando l'API gira con più worker.
"""
import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from app.application.services.deadlines import NotificationService
from app.core.config import get_settings
from app.core.context import RequestContext, set_context
from app.core.logging import configure_logging
from app.infrastructure.db.session import SessionLocal
from app.infrastructure.email.mailer import SmtpMailer

log = logging.getLogger("scheduler")


def notify_deadlines() -> None:
    set_context(RequestContext(username="scheduler"))
    settings = get_settings()
    with SessionLocal.begin() as s:
        sent = NotificationService(s, settings, SmtpMailer(settings)).run()
    log.info("Notifiche scadenze inviate: %s", sent)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.debug)
    sched = BlockingScheduler(timezone="Europe/Rome")
    sched.add_job(notify_deadlines, "cron", hour=settings.notification_cron_hour, minute=0, id="deadlines",
                  max_instances=1, coalesce=True)
    log.info("Scheduler avviato")
    sched.start()


if __name__ == "__main__":
    main()
