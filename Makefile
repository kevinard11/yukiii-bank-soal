PYTHON ?= python3
VENV = .venv/bin
.PHONY: setup build dev start test up down logs
setup:
	$(PYTHON) -m venv .venv
	$(VENV)/pip install -r backend/requirements.txt httpx
	cd frontend && npm ci
build:
	cd frontend && npm run build
start:
	@$(VENV)/python scripts/start.py
dev: build
	@trap 'kill $$api' EXIT; $(VENV)/uvicorn backend.app.main:app --port 8016 --reload --reload-dir backend/app & api=$$!; cd frontend && npm run dev
test:
	$(VENV)/python -m unittest discover -s backend/tests -v
up:
	docker compose up -d --build
down:
	docker compose down
logs:
	docker compose logs -f

.PHONY: portal-build portal-test
portal-build:
	docker build -t yukiii-ujian:local .
portal-test:
	sh scripts/test-portal.sh

.PHONY: portal-import-local
portal-import-local:
	$(PYTHON) scripts/import-local.py
