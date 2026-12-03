# 10. Installazione e gestione operativa (Debian 12/13)

## 10.1 Prerequisiti

```bash
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER   # poi rientrare nella sessione
```

## 10.2 Installazione

```bash
git clone <repository> /opt/metrocal && cd /opt/metrocal
cp .env.example .env
openssl rand -hex 32            # copiare in JWT_SECRET
nano .env                       # password DB, LDAP, SMTP, dati laboratorio
mkdir -p secrets backups        # firma.p12 e CA di AD in ./secrets
docker compose up -d --build
docker compose exec api python -m app.cli create-admin admin 'PasswordMoltoSicura!'
```

Applicazione: `http://<server>/` · Swagger: `http://<server>/api/v1/docs`.

All'avvio il container `api` esegue `alembic upgrade head` (ruolo proprietario) e il seed idempotente (permessi, ruoli, profili cg-18, checklist standard).

**HTTPS**: pubblicare dietro il reverse proxy aziendale, oppure aggiungere il certificato a `frontend/nginx.conf` (`listen 443 ssl`).

## 10.3 Active Directory

1. `.env`: `LDAP_ENABLED=true`, `LDAP_SERVER=ldaps://dc01…:636`, `LDAP_UPN_SUFFIX`, `LDAP_BASE_DN`, `LDAP_CA_CERT_FILE=/run/secrets/ad-ca.pem`.
2. In *Utenti e ruoli → Mappatura gruppi AD* associare i DN dei gruppi (es. `CN=Tarature-Tecnici,OU=Gruppi,DC=azienda,DC=local`) ai ruoli.
3. Gli utenti vengono creati al primo accesso.

## 10.4 Backup e ripristino

- Il container `backup` esegue ogni giorno alle `BACKUP_HOUR` un `pg_dump` (formato custom) e un archivio degli allegati in `BACKUP_PATH`, con checksum SHA-256 e retention di `BACKUP_RETENTION_DAYS`.
- Backup immediato: `docker compose exec backup /backup.sh now`.
- Copiare `BACKUP_PATH` fuori dal server (NAS, nastro, cloud).
- Ripristino:

```bash
docker compose stop api scheduler
docker compose run --rm backup /restore.sh /backups/db/metrocal_AAAAMMGG_HHMMSS.dump
docker compose up -d
```

e ripristinare l'archivio `storage_*.tar.gz` corrispondente nel volume `storage`. **Provare il ripristino periodicamente.**

## 10.5 Aggiornamenti

```bash
git pull && docker compose up -d --build
```

Le migrazioni si applicano in automatico. Eseguire prima un backup.

## 10.6 Monitoraggio e log

- `GET /health` (usato anche dall'healthcheck Docker).
- Log JSON su stdout (`docker compose logs -f api`), con `request_id` e utente; inviabili a un SIEM/Loki.
- Header `X-Request-ID` per correlare log, errori segnalati dagli utenti e audit.

## 10.7 Sviluppo locale

```bash
# backend
cd backend && python3.13 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg://metrocal:metrocal@localhost:5432/metrocal ENVIRONMENT=dev
alembic upgrade head && python -m app.cli seed && python -m app.cli create-admin admin 'AdminPassword1!'
uvicorn app.main:app --reload
# test (il DB indicato viene ricreato)
TEST_DATABASE_URL=postgresql+psycopg://metrocal:metrocal@localhost:5432/metrocal_test pytest
# frontend
cd frontend && npm install && npm run dev      # http://localhost:5173 (proxy /api → :8000)
# dati dimostrativi
python backend/scripts/demo_data.py http://localhost:8000/api/v1 admin 'AdminPassword1!'
```

## 10.8 Proxy aziendali con ispezione TLS

Se la build Docker fallisce con `CERTIFICATE_VERIFY_FAILED` (proxy che re-firma il traffico HTTPS), aggiungere il certificato CA aziendale all'immagine di build (`PIP_CERT` per il backend, `NODE_EXTRA_CA_CERTS` per il frontend) oppure costruire le immagini su una macchina con accesso diretto.
