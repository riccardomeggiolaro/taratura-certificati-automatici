# ---------- MetroCal backend (FastAPI) ----------
FROM python:3.13-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# Librerie di sistema per WeasyPrint (Pango/HarfBuzz) e font per i PDF
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libharfbuzz-subset0 \
        fonts-dejavu-core fonts-liberation curl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --system --uid 1001 --home /app metrocal
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=metrocal:metrocal . .
RUN mkdir -p /data/storage && chown -R metrocal:metrocal /data

USER metrocal
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=5 CMD curl -fsS http://localhost:8000/health || exit 1

# Migrazioni + seed idempotente, poi gunicorn con worker uvicorn
CMD ["sh", "-c", "alembic upgrade head && python -m app.cli seed && exec gunicorn app.main:app -k uvicorn.workers.UvicornWorker -w ${WEB_CONCURRENCY:-4} -b 0.0.0.0:8000 --access-logfile - --forwarded-allow-ips='*'"]
