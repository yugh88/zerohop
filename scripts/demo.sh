#!/usr/bin/env bash
# Starts ml-service, triage-service (demo profile) and the web dev server; prints the URLs; Ctrl+C stops all three.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ML_PORT="${ML_PORT:-8000}"
API_PORT="${API_PORT:-8080}"
WEB_PORT="${WEB_PORT:-5173}"
LOGS="$ROOT/.demo"
mkdir -p "$LOGS"
pids=()
cleanup() { echo; echo "Stopping…"; for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM

wait_for() { # url name seconds
  for _ in $(seq 1 "$3"); do curl -sf "$1" >/dev/null 2>&1 && return 0; sleep 1; done
  echo "$2 did not come up; see $LOGS" >&2; exit 1
}

cd "$ROOT/ml-service"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -e ".[dev]"
[ -f zerohop_ml/ml/artifacts/model.joblib ] || python -m zerohop_ml.ml.train >"$LOGS/train.log" 2>&1
uvicorn zerohop_ml.api:app --port "$ML_PORT" >"$LOGS/ml-service.log" 2>&1 &
pids+=($!)
deactivate

cd "$ROOT/triage-service"
[ -f target/triage-service-1.0.0.jar ] || ./mvnw -q -B -DskipTests package
# Run a copy, so rebuilding target/ (mvnw verify) while the demo is up cannot pull classes out from under the JVM.
cp target/triage-service-1.0.0.jar "$LOGS/triage-service.jar"
java -jar "$LOGS/triage-service.jar" --spring.profiles.active=demo,plainlog --server.port="$API_PORT" \
  --zerohop.ml.base-url="http://localhost:$ML_PORT" --zerohop.cors-origins="http://localhost:$WEB_PORT" >"$LOGS/triage-service.log" 2>&1 &
pids+=($!)

cd "$ROOT/web"
[ -d node_modules ] || npm ci --no-audit --no-fund
PORT="$WEB_PORT" API_TARGET="http://localhost:$API_PORT" npx vite --port "$WEB_PORT" --strictPort >"$LOGS/web.log" 2>&1 &
pids+=($!)

wait_for "http://localhost:$ML_PORT/health" ml-service 90
wait_for "http://localhost:$API_PORT/actuator/health/readiness" triage-service 120
wait_for "http://localhost:$WEB_PORT/" web 60
cat <<MSG

ZeroHop demo is running (simulated data):
  UI           http://localhost:$WEB_PORT
  API          http://localhost:$API_PORT/swagger-ui.html
  ml-service   http://localhost:$ML_PORT/docs
Logs in $LOGS. Ctrl+C stops everything. Reset the demo data: rm -rf triage-service/data
MSG
wait
