# Development progress

Baseline v1.0 — RM-001 handoff.

- Current milestone: RM-001 review fixes implemented and local DEV-030 checks passed.
- Owner acceptance: pending owner review.
- Next action: independent re-review and successful hosted GitHub Actions run before owner approval. RM-002 awaits a separate assignment.

| Milestone | Status | Commit / evidence |
|---|---|---|
| RM-001 | Verified locally after fixes, hosted CI and owner approval pending | Local branch `feature/rm-001-bootstrap`. See the re-review evidence below. |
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

### Initial local acceptance evidence

- `make bootstrap` installed the locked dependencies in a fresh Python 3.13.18 environment and ran `npm ci` on Node 22.23.2. `pip check` reported no broken requirements.
- `docker compose -p ht-rm001-acceptance config --quiet`, `build`, and `up -d --wait --wait-timeout 180` passed. Both application images built, the pinned PostgreSQL and Valkey images started, and `docker compose ps` reported all four services healthy. The two HTTP ports were bound to `127.0.0.1`. PostgreSQL and Valkey had no published host ports.
- `pg_isready` accepted connections and `valkey-cli ping` returned `PONG`. Backend startup logged `Running upgrade -> 20261205_0001` on a fresh PostgreSQL volume. A repeat `alembic upgrade head` succeeded and `alembic current` reported `20261205_0001 (head)`. SQL confirmed the revision and the bootstrap metadata row.
- Live `curl` requests to `/health/live`, `/health/ready`, `/api/v1/system/status`, and the frontend proxy's `/api/v1/system/status` returned HTTP 200. The OpenAPI document contained the versioned status route. With Valkey stopped, liveness returned 200 and readiness and versioned status returned 503. They returned 200 after recovery.
- `npx playwright test` against the Compose frontend passed one Chromium test. It observed a real HTTP 200 status response, verified the English and German status text, and checked that the document language followed the selected locale. Vitest separately verified English fallback for a missing key and localized network errors.
- Inserted `rm001-persistence=retained` into the isolated PostgreSQL volume, ran `docker compose down` and `up -d --wait`, and queried the recreated database container. Both metadata rows and the Alembic revision remained. All four services regained health.
- `make check-locales lint typecheck test security` passed using the clean environment. Pytest passed two tests and Vitest passed three. Ruff and Prettier format checks, production frontend build, yamllint, Hadolint 2.12.0, and `git diff --check` passed.
- Bandit 1.8.3 completed successfully on Python 3.13. Gitleaks 8.24.3 reported zero leaks in history and the staged fix. `npm audit --audit-level=low` reported zero vulnerabilities and `uvx --from pip-audit==2.9.0 pip-audit -r backend/requirements-dev.lock --progress-spinner off` reported no known vulnerabilities after the upgrades.

Fixed the frontend Docker build context, explicit health checks and dependency timeouts, localized error rendering, data-only build-time locale discovery, dependency advisories, and CI formatting and browser coverage. The bootstrap has no tenant data, authorization routes, or simulated execution surfaces to exercise. Post-build locale installation remains scheduled for RM-017.

Implementation commits are `18a6b05436ff263f6fa797296696c117eb2cca04` and `bf124dee3ac34cf643b9d52859d20705080c4c3a`.

### Independent review remediation

| Review finding | Status | Evidence |
|---|---|---|
| High – hosted CI action runtime | Configuration resolved. Hosted validation pending. | Checkout v7.0.1, setup-node v7.2.0, and setup-python v7.1.0 resolve to full upstream commit SHAs and each action manifest declares Node 24. The digest-pinned Gitleaks CLI passed in a local read-only mount. All original validation gates remain in CI. |
| High – container supply chain | Resolved locally | PostgreSQL 17.12 and Valkey 8.0.13 retain the approved major versions and use digest-pinned upstream bases. Exact Alpine package upgrades and a patched runtime removed findings in the initial scans. PostgreSQL uses Alpine su-exec for the upstream entrypoint's privilege drop. Trivy 0.77.0 reported zero findings for all four final images using its database updated at 2026-12-05 19:07 UTC. The scan had no CVE exclusions. |
| Medium – canonical English keys | Resolved locally | Validation extracts literal frontend keys and backend error message keys. Tests reject keys missing from all packs and malformed or mismatched placeholders. Partial community packs remain valid and Vitest verifies runtime English fallback. |
| Medium – API-004 status error | Resolved locally | The 503 response carries `SERVICE_UNAVAILABLE`, a translation key, named parameters, details, and a request ID matching the response header. The ASGI test checks the response and OpenAPI schema. A real Valkey outage provided live confirmation. |
| Low – branch whitespace | Resolved locally | Removed the reported blank lines and reran `git diff --check main...HEAD` after committing. |

Security references include [GitHub's Node 20 retirement](https://github.blog/changelog/2026-09-23-node-20-is-no-longer-available-in-github-actions/), [PostgreSQL 17 security advisories](https://www.postgresql.org/support/security/17/), [Valkey 8.0.13 release notes](https://github.com/valkey-io/valkey/releases/tag/8.0.13), and [the Valkey advisory from the review](https://github.com/valkey-io/valkey/security/advisories/GHSA-9rfg-jx7v-52p6).

### Re-review validation results

- `make bootstrap` passed with a fresh Python 3.13 environment and `npm ci`. `pip check` reported no broken requirements.
- `docker compose -p ht-rm001-rereview config --quiet` and clean `build --no-cache` builds of each final service passed. `up -d --wait --wait-timeout 180` reported four healthy services. PostgreSQL accepted connections and Valkey returned `PONG`.
- Backend startup migrated the new test database to `20261205_0001`. Repeating `alembic upgrade head` succeeded and `alembic current` confirmed head. SQL verified the revision and bootstrap row.
- Live HTTP checks passed for liveness, readiness, the versioned status endpoint and the frontend API proxy. Stopping Valkey preserved HTTP 200 on liveness and returned 503 on readiness and versioned status. The versioned response matched the API-004 error envelope and OpenAPI advertised its schema.
- Wrote a second metadata row before `docker compose down` and restarted with `up -d --wait`. Both rows and the Alembic revision survived container recreation. Readiness and proxied status returned HTTP 200 after recovery.
- `npx playwright test` passed against the live stack both before and after recreation. Chromium checked the real API response, English and German status text, and the corresponding document language.
- `make check-locales lint typecheck test security` passed with six Pytest and three Vitest tests. Ruff and Prettier format checks, production frontend build, Hadolint, yamllint, and shell syntax checks passed.
- `npm audit --audit-level=low` and `pip-audit -r backend/requirements-dev.lock` reported no known vulnerabilities. Bandit and Gitleaks passed. `bash scripts/scan-compose-images.sh -p ht-rm001-rereview` exited 0 with zero reported findings for PostgreSQL, Valkey, the API image, and the frontend image.

Review fix commits are `19717756b0aca67e8cb68216702c0aa8bd171f08`, `a7775ade6efbc746c692fba98955a3e693699604`, and `7042673d8213b5b086f26b4dffae0824d144dcf0`.

Hosted GitHub Actions validation remains pending until a remote run succeeds. The local findings report is ready for independent re-review. Owner approval is pending.
