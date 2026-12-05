# Development progress

Baseline v1.0 — RM-001 handoff.

- Current milestone: RM-001 implementation and local DEV-030 validation complete.
- Owner acceptance: pending owner review.
- Next action: owner reviews RM-001. RM-002 awaits a separate assignment.

| Milestone | Status | Commit / evidence |
|---|---|---|
| RM-001 | Verified locally, pending owner acceptance | Local branch `feature/rm-001-bootstrap`. See the evidence below. |
| RM-002 | Planned | — |
| RM-003 | Planned | — |
| RM-004 | Planned | — |
| RM-005 | Planned | — |
| RM-006 | Planned | — |
| RM-007 | Planned | — |
| RM-008 | Planned | — |
| RM-009 | Planned | — |
| RM-010 | Planned | — |
| RM-011 | Planned | — |
| RM-012 | Planned | — |
| RM-013 | Planned | — |
| RM-014 | Planned | — |
| RM-015 | Planned | — |
| RM-016 | Planned | — |
| RM-017 | Planned | — |
| RM-018 | Planned | — |
| RM-019 | Planned | — |
| RM-020 | Planned | — |

## Handoff template

Record milestone, implemented IDs, changed components, actual commands and results, skipped checks and reasons, defects, deferred work, commit references, review status and next action. Use DEV-030. Never claim owner acceptance without approval.

## RM-001 handoff

Implemented: project layout and reproducible tooling; FastAPI `/health/live`, `/health/ready` and `/api/v1/system/status`; PostgreSQL and Valkey Compose services; Alembic bootstrap migration; React/Vite status shell; English/German data-only locale packs with English fallback; locale-pack validation; frontend and backend unit tests; GitHub Actions validation pipeline; contributor/security/project documentation.

Requirement coverage: ARC-001, ARC-002, ARC-005, ARC-006, ARC-008, ARC-009, ARC-023 through ARC-025, ARC-028; API-001 foundation; DEV-005, DEV-008, DEV-013, DEV-016, DEV-017, DEV-019, DEV-021 through DEV-023, DEV-028 and DEV-029 are recorded in `REQUIREMENTS.md` as implemented foundations. Gameplay, identity, authorization, simulation and economy are deliberately deferred to later roadmap milestones.

### Acceptance evidence

- `make bootstrap` installed the locked dependencies in a fresh Python 3.13.18 environment and ran `npm ci` on Node 22.23.2. `pip check` reported no broken requirements.
- `docker compose -p ht-rm001-acceptance config --quiet`, `build`, and `up -d --wait --wait-timeout 180` passed. Both application images built, the pinned PostgreSQL and Valkey images started, and `docker compose ps` reported all four services healthy. The two HTTP ports were bound to `127.0.0.1`. PostgreSQL and Valkey had no published host ports.
- `pg_isready` accepted connections and `valkey-cli ping` returned `PONG`. Backend startup logged `Running upgrade -> 20261205_0001` on a fresh PostgreSQL volume. A repeat `alembic upgrade head` succeeded and `alembic current` reported `20261205_0001 (head)`. SQL confirmed the revision and the bootstrap metadata row.
- Live `curl` requests to `/health/live`, `/health/ready`, `/api/v1/system/status`, and the frontend proxy's `/api/v1/system/status` returned HTTP 200. The OpenAPI document contained the versioned status route. With Valkey stopped, liveness returned 200 and readiness and versioned status returned 503. They returned 200 after recovery.
- `npx playwright test` against the Compose frontend passed one Chromium test. It observed a real HTTP 200 status response, verified the English and German status text, and checked that the document language followed the selected locale. Vitest separately verified English fallback for a missing key and localized network errors.
- Inserted `rm001-persistence=retained` into the isolated PostgreSQL volume, ran `docker compose down` and `up -d --wait`, and queried the recreated database container. Both metadata rows and the Alembic revision remained. All four services regained health.
- `make check-locales lint typecheck test security` passed using the clean environment. Pytest passed two tests and Vitest passed three. Ruff and Prettier format checks, production frontend build, yamllint, Hadolint 2.12.0, and `git diff --check` passed.
- Bandit 1.8.3 completed successfully on Python 3.13. Gitleaks 8.24.3 reported zero leaks in history and the staged fix. `npm audit --audit-level=low` reported zero vulnerabilities and `uvx --from pip-audit==2.9.0 pip-audit -r backend/requirements-dev.lock --progress-spinner off` reported no known vulnerabilities after the upgrades.

Fixed the frontend Docker build context, explicit health checks and dependency timeouts, localized error rendering, data-only build-time locale discovery, dependency advisories, and CI formatting and browser coverage. The bootstrap has no tenant data, authorization routes, or simulated execution surfaces to exercise. Post-build locale installation remains scheduled for RM-017. The GitHub-hosted workflow awaits a remote run after owner action. Container OS vulnerability scanning and release assurance remain later hardening work.

Implementation commits are `18a6b05436ff263f6fa797296696c117eb2cca04` and `bf124dee3ac34cf643b9d52859d20705080c4c3a`.
