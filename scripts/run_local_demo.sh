#!/usr/bin/env bash
# Runs the ZeroHop prototype on this laptop with no internet: seeded demo data, the trained model, the UI on localhost.
#
#   ./scripts/run_local_demo.sh --prepare   once, WITH internet: installs everything and builds the model and the service
#   ./scripts/run_local_demo.sh             any time, offline: starts ml-service, triage-service and the UI
#   ./scripts/run_local_demo.sh --reset     offline: same, but first wipes the demo database so the seed starts fresh
#
# Needs Python 3.11+, Java 21+ and Node 20+ on the laptop. Ctrl+C stops everything.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ML_PORT="${ML_PORT:-8000}"
API_PORT="${API_PORT:-8080}"
WEB_PORT="${WEB_PORT:-5173}"
LOGS="$ROOT/.demo"
MODEL="$ROOT/ml-service/zerohop_ml/ml/artifacts/intent_model.joblib"
JAR="$ROOT/triage-service/target/triage-service-1.0.0.jar"
VENV="$ROOT/ml-service/.venv"

prepare() {
  echo "Preparing for offline use (needs internet once)…"
  cd "$ROOT/ml-service"
  [ -d .venv ] || python3 -m venv .venv
  .venv/bin/pip install -q -e ".[dev]"
  [ -f "$MODEL" ] || .venv/bin/python -m zerohop_ml.ml.train
  cd "$ROOT/triage-service" && ./mvnw -q -B -DskipTests package
  cd "$ROOT/web" && npm ci --no-audit --no-fund
  echo "Ready. Now run ./scripts/run_local_demo.sh (no internet needed)."
}

check() {
  local missing=()
  [ -x "$VENV/bin/uvicorn" ] || missing+=("ml-service virtualenv ($VENV)")
  [ -f "$MODEL" ] || missing+=("trained model ($MODEL)")
  [ -f "$JAR" ] || missing+=("triage-service jar ($JAR)")
  [ -d "$ROOT/web/node_modules" ] || missing+=("web/node_modules")
  command -v java >/dev/null || missing+=("java on PATH")
  if [ ${#missing[@]} -gt 0 ]; then
    printf 'Missing: %s\n' "${missing[@]}" >&2
    echo "Connect to the internet once and run: ./scripts/run_local_demo.sh --prepare" >&2
    exit 1
  fi
  for port in "$ML_PORT" "$API_PORT" "$WEB_PORT"; do
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "Port $port is already in use. Stop that process, or set ML_PORT / API_PORT / WEB_PORT." >&2
      exit 1
    fi
  done
}

case "${1:-}" in
  --prepare) prepare; exit 0 ;;
  --reset) rm -rf "$ROOT/triage-service/data" ;;
  "") ;;
  *) echo "Usage: $0 [--prepare | --reset]" >&2; exit 2 ;;
esac
check

mkdir -p "$LOGS"
pids=()
cleanup() { echo; echo "Stopping…"; for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM
wait_for() { # url name seconds
  for _ in $(seq 1 "$3"); do curl -sf "$1" >/dev/null 2>&1 && return 0; sleep 1; done
  echo "$2 did not come up in $3 s; see $LOGS/$2.log" >&2; exit 1
}

cd "$ROOT/ml-service"
"$VENV/bin/uvicorn" zerohop_ml.api:app --host 127.0.0.1 --port "$ML_PORT" >"$LOGS/ml-service.log" 2>&1 &
pids+=($!)

cd "$ROOT/triage-service"
cp "$JAR" "$LOGS/triage-service.jar"  # run a copy so a rebuild can't pull classes from under the JVM
# The demo profile's H2 URL sets AUTO_SERVER=TRUE, which opens a TCP port on the machine's network address and fails
# with no network. One process uses the database here, so the offline run drops it.
export SPRING_DATASOURCE_URL="jdbc:h2:file:./data/zerohop;MODE=PostgreSQL;DATABASE_TO_LOWER=TRUE;DEFAULT_NULL_ORDERING=HIGH;NON_KEYWORDS=KEY,VALUE"
java -jar "$LOGS/triage-service.jar" --spring.profiles.active=demo,plainlog --server.address=127.0.0.1 \
  --server.port="$API_PORT" --zerohop.ml.base-url="http://127.0.0.1:$ML_PORT" \
  --zerohop.cors-origins="http://localhost:$WEB_PORT" >"$LOGS/triage-service.log" 2>&1 &
pids+=($!)

cd "$ROOT/web"
API_TARGET="http://127.0.0.1:$API_PORT" ./node_modules/.bin/vite --host 127.0.0.1 --port "$WEB_PORT" --strictPort \
  >"$LOGS/web.log" 2>&1 &
pids+=($!)

wait_for "http://127.0.0.1:$ML_PORT/health" ml-service 90
wait_for "http://127.0.0.1:$API_PORT/actuator/health/readiness" triage-service 180
wait_for "http://127.0.0.1:$WEB_PORT/" web 60
cat <<MSG

ZeroHop is running offline (simulated data):
  UI           http://localhost:$WEB_PORT
  API          http://localhost:$API_PORT/swagger-ui.html
  ml-service   http://localhost:$ML_PORT/docs
Logs in $LOGS. Ctrl+C stops everything. Fresh demo data next time: ./scripts/run_local_demo.sh --reset
MSG
wait
