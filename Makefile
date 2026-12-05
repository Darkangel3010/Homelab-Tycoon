.DEFAULT_GOAL := help
PYTHON ?= python3.13

.PHONY: help bootstrap dev down logs test lint typecheck security format check-locales migrate upgrade

help:
	@printf '%s\n' 'bootstrap dev down logs test lint typecheck security format check-locales migrate upgrade'

bootstrap:
	$(PYTHON) -m venv .venv
	.venv/bin/pip install --requirement backend/requirements-dev.lock
	cd frontend && npm ci

dev:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs --follow

test:
	cd backend && ../.venv/bin/pytest tests
	cd frontend && npm test -- --run

lint:
	.venv/bin/ruff check backend
	cd frontend && npm run lint

typecheck:
	cd backend && ../.venv/bin/mypy app
	cd frontend && npm run typecheck

security:
	cd backend && ../.venv/bin/bandit --quiet --recursive app
	gitleaks git --no-banner --redact

format:
	.venv/bin/ruff format backend
	cd frontend && npm run format

check-locales:
	.venv/bin/python scripts/validate_locales.py

migrate:
	docker compose run --rm backend alembic upgrade head

upgrade: migrate

