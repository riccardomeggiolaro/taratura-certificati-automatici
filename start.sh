#!/usr/bin/env bash
# MetroCal — avvio completo con Docker Compose.
#
#   ./start.sh            prepara .env (se manca), ricostruisce e avvia tutto, attende che sia pronto
#   ./start.sh admin      crea/aggiorna l'utente amministratore locale (chiede la password)
#   ./start.sh logs       segue i log di api e web
#   ./start.sh status     stato dei container
#   ./start.sh stop       ferma tutto (i dati restano nei volumi)
set -euo pipefail
cd "$(dirname "$0")"

say()  { printf '\033[1;34m[metrocal]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[metrocal]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[metrocal] ERRORE:\033[0m %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null || die "Docker non installato."
docker compose version >/dev/null 2>&1 || die "Serve il plugin 'docker compose' (Docker Compose v2)."
docker info >/dev/null 2>&1 || die "Il demone Docker non risponde (avviarlo, o aggiungere l'utente al gruppo docker)."

env_value() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '"'"'"; }

# ------------------------------------------------------------------ .env
prepare_env() {
  if [[ ! -f .env ]]; then
    say "Creo .env da .env.example con segreti casuali"
    cp .env.example .env
  fi
  local rnd
  for key in JWT_SECRET POSTGRES_PASSWORD DB_APP_PASSWORD; do
    local cur; cur="$(env_value "$key")"
    if [[ -z "$cur" || "$cur" == cambia-* || "$cur" == change* ]]; then
      rnd="$(openssl rand -hex 32 2>/dev/null || head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')"
      if grep -qE "^$key=" .env; then sed -i "s|^$key=.*|$key=$rnd|" .env; else echo "$key=$rnd" >> .env; fi
      say "Generato $key in .env"
    fi
  done
}

# ------------------------------------------------------------------ controlli migrazioni
check_migrations() {
  local dups
  dups="$(grep -hoE '^revision[^=]*=[[:space:]]*["'"'"'][^"'"'"']+' backend/alembic/versions/*.py \
          | sed -E 's/.*["'"'"']//' | sort | uniq -d)"
  if [[ -n "$dups" ]]; then
    warn "Più migrazioni con la stessa revisione ($dups):"
    grep -lE "^revision[^=]*=[[:space:]]*[\"']($dups)[\"']" backend/alembic/versions/*.py | sed 's/^/           /'
    die "Alembic non può scegliere quale applicare e l'API non partirebbe. Va unita la migrazione locale non versionata con quella del repository (vedi 'git status')."
  fi
}

# ------------------------------------------------------------------ attesa
wait_healthy() {
  local svc=$1 timeout=${2:-240} t=0 id state
  id="$(docker compose ps -q "$svc")"
  [[ -n "$id" ]] || { docker compose logs --tail=60 "$svc"; die "Il servizio $svc non è stato creato."; }
  while (( t < timeout )); do
    state="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id" 2>/dev/null || echo missing)"
    case "$state" in
      healthy|running) return 0 ;;
      unhealthy|exited|dead) break ;;
    esac
    sleep 3; t=$((t + 3))
  done
  warn "$svc non è pronto (stato: $state). Ultimi log:"
  docker compose logs --tail=60 "$svc"
  if [[ $svc == api ]]; then
    warn "Versione del database registrata da Alembic:"
    docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select version_num from alembic_version"' || true
    warn "Migrazioni presenti nel codice:"
    ls backend/alembic/versions/ | sed 's/^/           /'
  fi
  die "Avvio di $svc fallito."
}

start() {
  prepare_env
  check_migrations
  say "Costruisco le immagini e avvio i container…"
  # --remove-orphans + ricreazione: evita container agganciati a reti vecchie
  # se un servizio non diventa "healthy" compose esce con errore: proseguiamo per mostrare i log
  docker compose up -d --build --remove-orphans || warn "docker compose up ha segnalato un errore, verifico i servizi…"
  say "Attendo il database…";  wait_healthy db
  say "Attendo l'API (migrazioni + seed)…"; wait_healthy api
  say "Attendo il frontend…"; wait_healthy web 60
  local port; port="$(env_value HTTP_PORT)"; port="${port:-80}"
  local url="http://localhost$([[ $port == 80 ]] || echo ":$port")"
  for _ in $(seq 1 20); do curl -fsS "$url/health" >/dev/null 2>&1 && break; sleep 1; done
  if curl -fsS "$url/health" >/dev/null 2>&1; then
    say "Tutto avviato."
  else
    warn "Container avviati ma $url/health non risponde ancora: controllare './start.sh logs'."
  fi
  say "Applicazione: $url"
  say "API         : $url/api/v1/docs"
  say "Per creare l'utente admin: ./start.sh admin"
}

create_admin() {
  local user="${2:-admin}" pwd
  read -r -s -p "Password per l'utente '$user' (min. 12 caratteri): " pwd; echo
  [[ ${#pwd} -ge 12 ]] || die "Password troppo corta."
  docker compose exec api python -m app.cli create-admin "$user" "$pwd"
}

case "${1:-start}" in
  start)  start ;;
  admin)  create_admin "$@" ;;
  logs)   docker compose logs -f --tail=100 api web ;;
  status) docker compose ps -a ;;
  stop)   docker compose down; say "Fermato (i dati restano nei volumi)." ;;
  *)      sed -n '2,9p' "$0"; exit 1 ;;
esac
