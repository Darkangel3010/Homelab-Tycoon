# Homelab Tycoon

Homelab Tycoon is an AGPL-3.0, self-hostable infrastructure simulation. The first implementation milestone establishes a reproducible development baseline; gameplay begins with subsequent roadmap milestones.

## Development quick start

Prerequisites: Docker Engine with Compose, Python 3.12–3.13, Node.js 22.x, and npm.

```bash
cp .env.example .env
make bootstrap
make dev
```

The frontend is available at `http://localhost:5173`; the API OpenAPI document is at `http://localhost:8000/api/v1/openapi.json`. `make dev` runs database migrations before starting the API. Stop the environment with `make down`.

## Verification

```bash
make check-locales
make lint
make typecheck
make test
make security
```

The environment uses development-only credentials from `.env.example`; set unique deployment secrets outside version control for any non-development installation. PostgreSQL contains authoritative state; Valkey is rebuildable cache and coordination infrastructure only.

## Localization and content packs

`content-packs/locales/en` is the canonical English locale pack and `content-packs/locales/de` is the German pack. Locale packs contain data only, declare their own metadata, and are checked for complete keys and matching placeholders by `make check-locales`. The frontend falls back to English.

## Project governance

The approved specifications in `docs/` and the repository `AGENTS.md` govern implementation. See `docs/PROGRESS.md` for the current handoff and `docs/ROADMAP.md` for delivery sequence.
