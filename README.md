# MetroCal — Gestione tarature strumenti di pesatura

Applicazione web multiutente che sostituisce SCALEMAN per la gestione delle tarature di strumenti per pesare (NAWI) in un laboratorio **ISO/IEC 17025**: anagrafiche, masse campione con riferibilità, tecnici e autorizzazioni, interventi, prove e calcoli **EURAMET cg-18** configurabili, certificati PDF/A firmati **PAdES**, audit trail completo, scadenzari con notifiche, import da Excel/CSV/SCALEMAN.

**Stack:** Python 3.13 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · React 18 + TypeScript + Material UI · LDAP/AD + JWT · Docker Compose su Debian 12/13.

## Avvio rapido

```bash
cp .env.example .env
```

Impostare almeno `JWT_SECRET` (`openssl rand -hex 32`), `POSTGRES_PASSWORD`, `DB_APP_PASSWORD`, poi:

```bash
docker compose up -d --build
```

```bash
docker compose exec api python -m app.cli create-admin admin 'PasswordMoltoSicura!'
```

Aprire `http://<server>/` · API su `http://<server>/api/v1/docs`. Dettagli in [docs/10-deploy-operativita.md](docs/10-deploy-operativita.md).

## Documentazione

| # | Documento |
|---|---|
| 1 | [Analisi funzionale](docs/01-analisi-funzionale.md) — moduli, requisiti, metodo di calcolo, flusso |
| 2 | [Modello dati](docs/02-modello-dati.md) — diagramma ER e struttura di tutte le tabelle |
| 3 | [API REST](docs/03-api-rest.md) — convenzioni, esempi, elenco endpoint con permessi |
| 4 | [Architettura](docs/04-architettura.md) — backend Clean Architecture/DDD, frontend React, decisioni |
| 5 | [Mockup](docs/05-mockup.md) — schermate dell'applicazione e del certificato |
| 6 | [Piano sprint](docs/06-piano-sprint.md) — roadmap, stato attuale, rischi |
| 7 | [Sicurezza, ruoli e permessi](docs/07-sicurezza-ruoli-permessi.md) |
| 8 | [Certificati PDF e firma digitale](docs/08-certificati-pdf-firma.md) |
| 9 | [Audit trail](docs/09-audit-trail.md) |
| 10 | [Installazione, backup, operatività](docs/10-deploy-operativita.md) |

Script DB: migrazioni in [`backend/alembic/versions`](backend/alembic/versions), SQL completo in [`db/schema.sql`](db/schema.sql), inizializzazione ruoli in [`db/init`](db/init).

## Struttura del repository

```
backend/    FastAPI: domain (motore cg-18), application (servizi, DTO), infrastructure (DB, LDAP, PDF, storage), api
frontend/   React + TypeScript + MUI (Vite), servito da nginx
db/         init PostgreSQL e schema.sql
deploy/     script di backup/ripristino
docs/       documentazione di progetto e mockup
docker-compose.yml, .env.example
```

## Test

```bash
cd backend && pip install -r requirements-dev.txt
TEST_DATABASE_URL=postgresql+psycopg://utente:pwd@localhost:5432/metrocal_test pytest
```

I test del motore di calcolo non richiedono database; quelli di integrazione **ricreano** il database indicato ed eseguono il flusso completo (login, anagrafiche, taratura, segregazione riesame/approvazione, certificato firmato PAdES, revisione, audit append-only, concorrenza 409, import CSV).

## Stato

MVP eseguibile: vedere [piano sprint](docs/06-piano-sprint.md) per ciò che resta (validazione dei calcoli rispetto a SCALEMAN, mapping sull'export reale SCALEMAN, editor modelli in UI, marca temporale, strumenti multi-campo, CI).
