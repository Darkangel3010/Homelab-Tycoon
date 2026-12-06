# Homelab Tycoon

Homelab Tycoon is an AGPL-3.0, self-hostable infrastructure simulation. The first implementation milestone establishes a reproducible development baseline; gameplay begins with subsequent roadmap milestones.

## Development quick start

Prerequisites are Docker Engine with Compose, Python 3.12–3.13, Node.js 22.12 or newer within the 22.x series, and npm. The default `make bootstrap` uses Python 3.13. Set `PYTHON=python3.12` to select Python 3.12 and use a fresh `VENV` path when changing Python versions.

```bash
cp .env.example .env
make bootstrap
make dev
```

The frontend is available at `http://localhost:5173`; the API OpenAPI document is at `http://localhost:8000/api/v1/openapi.json`. `make dev` runs database migrations before starting the API. Stop the environment with `make down`.

The web ports bind to loopback. PostgreSQL and Valkey are reachable from the Compose network. `make down` preserves the PostgreSQL volume.

## Verification

```bash
make check-locales
make lint
make typecheck
make test
make security
```

`make security` requires Gitleaks on PATH. With the Compose stack running, install Chromium for Playwright and run the live browser smoke test:

```bash
cd frontend
npx playwright install chromium
npx playwright test
```

Set `FRONTEND_URL` for a non-default frontend port. CI also audits the locked frontend and Python dependencies. After pulling and building the four Compose images, run `bash scripts/scan-compose-images.sh` with Trivy 0.77.0 and jq installed. The scan reports every severity and fails on high or critical findings or scanner errors. Pass the same Compose project options used for the build if you used a non-default project name.

The environment uses development-only credentials from `.env.example`; set unique deployment secrets outside version control for any non-development installation. PostgreSQL contains authoritative state; Valkey is rebuildable cache and coordination infrastructure only.

## Core Platform

See [Core Platform operations](docs/CORE_PLATFORM.md) for mail configuration, first administrator enrollment, world access, API credentials, and the isolated acceptance environment.

## Localization and content packs

`content-packs/locales/en` is the canonical English locale pack and `content-packs/locales/de` is the official German pack. To add a locale, copy the English directory to a new locale directory, update the manifest's ID, locale, name, author, version and canonical flag, then translate `common.json`. Run `make check-locales` and rebuild the frontend to include the pack. Use literal keys in frontend `t(...)` calls and backend API `message_key=` arguments so validation can compare them with English. Missing community translations fall back to English. The bootstrap includes build-time pack discovery. Post-build pack installation is scheduled for RM-017.

## Project governance

The approved specifications in `docs/` and the repository `AGENTS.md` govern implementation. See `docs/PROGRESS.md` for the current handoff and `docs/ROADMAP.md` for delivery sequence.
