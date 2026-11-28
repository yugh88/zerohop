# ZeroHop: one entry point for tests, the local demo and data generation.
ML_PORT ?= 8000
API_PORT ?= 8080
WEB_PORT ?= 5173
VENV := ml-service/.venv
PY := $(VENV)/bin/python

.PHONY: help test test-ml test-triage test-web demo seed analysis helm-sync helm-lint compose-up compose-down clean

help:
	@echo "make test | demo | seed | analysis | helm-sync | helm-lint | compose-up | compose-down"

$(VENV):
	python3 -m venv $(VENV) && $(VENV)/bin/pip install -q -e "ml-service[dev]"

test: test-ml test-triage test-web

test-ml: $(VENV)
	cd ml-service && .venv/bin/python -m zerohop_ml.ml.train >/dev/null && .venv/bin/pytest -q

test-triage:
	cd triage-service && ./mvnw -q -B verify

test-web:
	cd web && npm ci --no-audit --no-fund >/dev/null && npm test && npm run build && npm run size

demo:
	ML_PORT=$(ML_PORT) API_PORT=$(API_PORT) WEB_PORT=$(WEB_PORT) ./scripts/demo.sh

seed: $(VENV)
	cd ml-service && .venv/bin/python -m zerohop_ml.seed_export

analysis: $(VENV)
	$(PY) -m analysis.pilot_selection

helm-sync:
	mkdir -p deploy/helm/zerohop/files && cp contracts/taxonomy.json deploy/helm/zerohop/files/taxonomy.json

helm-lint: helm-sync
	helm lint deploy/helm/zerohop && helm template zerohop deploy/helm/zerohop >/dev/null

compose-up:
	docker compose -f deploy/docker-compose.yml up --build -d

compose-down:
	docker compose -f deploy/docker-compose.yml down

clean:
	rm -rf triage-service/target triage-service/data web/dist .demo
