.DEFAULT_GOAL := help
PYTHON ?= python3.13
VENV ?= .venv
VENV_BIN := $(abspath $(VENV))/bin

.PHONY: help bootstrap dev down logs test lint typecheck security format check-locales migrate upgrade

help:
	@printf '%s\n' 'bootstrap dev down logs test lint typecheck security format check-locales migrate upgrade'

bootstrap:
	$(PYTHON) -m venv "$(VENV)"
	"$(VENV_BIN)/python" -m pip install --requirement backend/requirements-dev.lock
	cd frontend && npm ci

dev:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs --follow

test:
	cd backend && "$(VENV_BIN)/pytest" tests
	cd frontend && npm test -- --run

lint:
	"$(VENV_BIN)/ruff" check backend scripts
	cd frontend && npm run lint

typecheck:
	cd backend && "$(VENV_BIN)/mypy" app
	cd frontend && npm run typecheck

security:
	cd backend && "$(VENV_BIN)/bandit" --quiet --recursive app
	gitleaks git --no-banner --redact

format:
	"$(VENV_BIN)/ruff" format backend scripts
	cd frontend && npm run format

check-locales:
	"$(VENV_BIN)/python" scripts/validate_locales.py

migrate:
	docker compose run --rm backend alembic upgrade head

upgrade: migrate

