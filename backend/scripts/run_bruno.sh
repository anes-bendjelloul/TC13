#!/usr/bin/env bash
# =====================================================================
# Lance toute la collection Bruno DOXA en une commande.
#
#   ./scripts/run_bruno.sh                 # collection complète
#   ./scripts/run_bruno.sh --bail          # s'arrête au premier échec
#   ./scripts/run_bruno.sh --keep-server   # laisse l'API tourner à la fin
#   PORT=8001 ./scripts/run_bruno.sh       # autre port
#
# Étapes : vérifications -> comptes de démo -> démarrage de l'API (si besoin)
#          -> bru run -> rapports HTML/JSON dans reports/ -> arrêt de l'API.
# Code de sortie : 0 si tous les tests passent, sinon 1.
#
# Base utilisée : celle de DATABASE_URL dans .env. Le script de démo
# refuse toute base dont le nom ne contient pas « dev » ou « test ».
# =====================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PORT="${PORT:-8000}"
BRU_VERSION="4.4.0"
BAIL=""
KEEP_SERVER=0
for arg in "$@"; do
  case "$arg" in
    --bail) BAIL="--bail" ;;
    --keep-server) KEEP_SERVER=1 ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "Option inconnue : $arg (voir --help)"; exit 2 ;;
  esac
done

info() { printf "\033[1;34m▶ %s\033[0m\n" "$1"; }
ok()   { printf "\033[1;32m✔ %s\033[0m\n" "$1"; }
fail() { printf "\033[1;31m✘ %s\033[0m\n" "$1"; exit 1; }

# ---------------------------------------------------------- 1. vérifications
info "Vérification de l'environnement"
[ -x .venv/bin/python ] || fail "Environnement virtuel absent : python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
[ -f .env ] || fail "Fichier .env absent : cp .env.example .env puis le compléter"
PY=.venv/bin/python

if [ -n "${BRU_BIN:-}" ]; then
  BRU=("$BRU_BIN")
elif command -v bru >/dev/null 2>&1; then
  BRU=(bru)
elif command -v npx >/dev/null 2>&1; then
  BRU=(npx --yes "@usebruno/cli@${BRU_VERSION}")
else
  fail "Bruno CLI introuvable : installer Node.js puis  npm install -g @usebruno/cli"
fi
ok "Bruno CLI : ${BRU[*]}"

# Connexion à la base (lecture seule : SELECT 1)
$PY - <<'EOF' || fail "Base de données inaccessible (vérifier DATABASE_URL et que PostgreSQL tourne)"
from sqlalchemy import text
from app.db.session import engine
with engine.connect() as c:
    c.execute(text("SELECT 1"))
EOF
ok "Base de données joignable"

# Les tables doivent exister (le backend ne les crée jamais)
$PY - <<'EOF' || fail "Tables absentes : appliquer le DDL de l'équipe BD (ou lancer pytest sur la base *_test)"
from sqlalchemy import inspect
from app.db.session import engine
missing = {"users", "recruitment_requests", "job_postings", "applications", "decisions"} - set(inspect(engine).get_table_names())
raise SystemExit(1 if missing else 0)
EOF
ok "Tables présentes"

# ------------------------------------------------------ 2. comptes de démo
info "Comptes de démonstration"
$PY -m scripts.seed_dev || fail "Création des comptes de démo impossible"

# ------------------------------------------------------- 3. démarrer l'API
STARTED_HERE=0
SERVER_PID=""
cleanup() {
  if [ "$STARTED_HERE" = 1 ] && [ "$KEEP_SERVER" = 0 ] && [ -n "$SERVER_PID" ]; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
    echo "API arrêtée."
  fi
}
trap cleanup EXIT

mkdir -p reports
if curl -fs "http://localhost:${PORT}/health" >/dev/null 2>&1; then
  ok "API déjà démarrée sur le port ${PORT} : réutilisée"
else
  info "Démarrage de l'API sur le port ${PORT}"
  .venv/bin/uvicorn app.main:app --port "$PORT" > reports/api-server.log 2>&1 &
  SERVER_PID=$!
  STARTED_HERE=1
  for _ in $(seq 1 30); do
    curl -fs "http://localhost:${PORT}/health" >/dev/null 2>&1 && break
    kill -0 "$SERVER_PID" 2>/dev/null || fail "L'API n'a pas démarré (voir reports/api-server.log)"
    sleep 0.5
  done
  curl -fs "http://localhost:${PORT}/health" >/dev/null 2>&1 || fail "L'API ne répond pas (voir reports/api-server.log)"
  ok "API prête"
fi

# --------------------------------------------------------- 4. lancer Bruno
STAMP="$(date +%Y%m%d-%H%M%S)"
HTML="$ROOT/reports/bruno-${STAMP}.html"
JSON="$ROOT/reports/bruno-${STAMP}.json"
info "Exécution de la collection Bruno"
set +e
(
  cd bruno && "${BRU[@]}" run -r --env local $BAIL \
    --env-var "rootUrl=http://localhost:${PORT}" \
    --env-var "baseUrl=http://localhost:${PORT}/api/v1" \
    --reporter-html "$HTML" --reporter-json "$JSON" \
    --reporter-skip-all-headers
)
STATUS=$?
set -e

# --------------------------------------------------------------- 5. bilan
echo
if [ "$STATUS" = 0 ]; then
  ok "Tous les tests Bruno sont passés"
else
  printf "\033[1;31m✘ Des tests Bruno ont échoué (code %s)\033[0m\n" "$STATUS"
fi
echo "Rapport HTML : $HTML"
echo "Rapport JSON : $JSON"
[ "$KEEP_SERVER" = 1 ] && [ "$STARTED_HERE" = 1 ] && echo "API toujours active (PID $SERVER_PID) sur http://localhost:${PORT}"
exit $([ "$STATUS" = 0 ] && echo 0 || echo 1)
