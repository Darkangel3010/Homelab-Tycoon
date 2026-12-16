# Development progress

Baseline v1.0 — RM-003 handoff.

- RM-001 was accepted by the maintainer. All four hosted CI jobs passed. [Pull request #1](https://github.com/Darkangel3010/Homelab-Tycoon/pull/1) merged on 2026-12-06 at `8350b38c47dd4a054279db83c3061d567596b82c`.
- Open RM-001 technical debt (Low): the TypeScript locale extractor scans raw text and can mistake comments such as `// Example: t(key)` for application calls.

| Milestone | Status | Commit / evidence |
|---|---|---|
| RM-001 | Accepted | PR #1 and merge `8350b38c47dd4a054279db83c3061d567596b82c`. |
| RM-002 | Accepted and merged | Owner accepted. Hosted CI passed. [PR #2](https://github.com/Darkangel3010/Homelab-Tycoon/pull/2) merged on 2026-12-06 at `40739b26295ed968359fbcf6448c21f334f494a0`. |
| RM-003 | Independent review passed; owner acceptance pending | [Final independent review](#rm-003-final-independent-review). |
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

The maintainer accepted RM-001 after independent re-review and successful hosted CI on PR #1.

## RM-002 — Core Platform

Implementation: `0d2d7ac70b6546d4afd28a130b1c23de1f1bdaf3` on
`feature/rm-002-core-platform`, based on accepted RM-001 merge
`8350b38c47dd4a054279db83c3061d567596b82c`.

- Added Argon2id local accounts with mailbox verification, password recovery, public,
  invitation and approval modes, and protected first-administrator provisioning.
- Added expiring, individually revocable browser sessions, CSRF defenses, configurable
  Valkey abuse limits, and context-bound API tokens with one-time secret disclosure.
- Added separately scoped platform administrator, world operator, player and organization
  membership permissions. World entry creates an account's player within the requested
  world. Database foreign keys enforce world consistency for organization memberships
  and API tokens. Audit records store fixed action names and typed IDs.
- Added versioned endpoints and error envelopes, reversible migration `20261206_0002`,
  localized registration, sign-in, recovery and world-selection forms, and integration and
  browser gates in CI. See [Core Platform operations](CORE_PLATFORM.md) for reproduction.

### Local DEV-030 evidence

- `docker compose -p ht-rm002 build --no-cache` built all four runtime images. Subsequent
  builds compiled the final backend and frontend. The acceptance overlay passed
  `config --quiet`; all four runtime services and the SMTP test fixture became healthy.
- `alembic current` showed `20261206_0002 (head)`. Downgrade to `20261205_0001` succeeded
  on the isolated database, and SQL confirmed the identity schema was removed. Upgrade
  restored head. A later Compose down/up preserved the revision, 20 accounts, 11 player
  records, and 106 audit rows.
- `HT_PLATFORM_INTEGRATION=1 … pytest` returned **10 passed** against PostgreSQL and
  Valkey. Regressions covered duplicate registration, invalid credentials and enumeration
  responses, CSRF, abuse limits, session rotation/revocation/expiry, recovery, invitation and
  approval, role escalation, cross-world and cross-organization denial, membership
  constraints, token expiry and revocation, and restricted audit access.
- `HT_ACCEPTANCE_MAIL=http://127.0.0.1:18025 npx playwright test` returned **2 passed**
  on the recreated stack and patched SMTP fixture. Chromium exercised browser registration,
  email code verification, sign-in, world entry, EN/DE rendering and sign-out, plus the
  original bootstrap status smoke test.
- With Valkey stopped, live HTTP requests confirmed liveness remained healthy, readiness
  returned 503, and login returned a 503 `SERVICE_UNAVAILABLE` error envelope. All services
  became healthy again after Valkey restarted. Live OpenAPI documented the login error
  envelope and both credential schemes for the private-player route.
- `make check-locales lint typecheck test security` passed using the locked Python
  environment. In that run the four real-service tests were skipped by design and were run
  separately as described above. Vitest passed **3 tests**, including English fallback.
  Ruff formatting, Prettier, Python dependency consistency, Hadolint, yamllint, Bash syntax
  checks and the branch whitespace check passed.
- `npm audit --audit-level=low` and `pip-audit -r backend/requirements-dev.lock` reported
  zero known vulnerabilities. Bandit and Gitleaks passed. Trivy 0.77.0 reported **zero
  findings in all five final images** with a database updated 2026-12-05 19:07 UTC. The
  initial Mailpit base findings were fixed with pinned Alpine packages and rescanned.
  No CVE exclusions were applied.

### Review handoff

Independent review, hosted CI for this branch, and owner acceptance are pending. SMTP delivery
was verified against an isolated catcher. Production relay configuration and HTTPS depend on
the target installation. Starlette emits a deprecation warning for the existing locked
httpx dependency when its test client is imported. The RM-001 locale-extractor comment issue
remains open at Low severity. Simulation belongs to RM-003 and organization workflows belong
to RM-013. The next milestone after owner acceptance is RM-003.

### Independent RM-002 review remediation

Baseline reviewed: `25cbf17d22f5dcc2426e69ce2ae08e7111d5f84d`. Implementation commit:
`88522563ff9d819c549fcb6fff585812f08f8708`.

| Finding | Status | Evidence |
|---|---|---|
| High — trusted proxy and login rate limits | Resolved locally | nginx overwrites forwarded addresses. The backend trusts only nginx's reserved proxy-network address. Real proxy tests verified two client addresses, spoofed headers, separate identity counters behind a shared NAT, and direct backend requests. Uvicorn middleware regressions verified exact trusted peers and untrusted network peers. |
| Medium — invitation consumption | Resolved locally | A username conflict rolls back code consumption and leaves the invitation pending. The verified mailbox holder can retry with a different username. Concurrent redemption created one account and one redemption event, and both codes rejected replay after use. Chromium exercised the username retry. |
| Medium — password recovery | Resolved locally | Eligible and unknown requests returned identical HTTP 202 acknowledgements. Only the approved account received mail and a stored challenge. |
| Medium — API-004 | Resolved locally | Verified sanitized dependency failure envelopes, independent liveness, API 404 and 405 envelopes, and the 405 Allow header. |
| Medium — per-world enrollment policy | Awaiting maintainer decision | ARC-015 specifies platform account registration modes. Existing world authorization uses open entry or explicit administrator grants. See the subsequent approved [independent world enrollment design](CORE_PLATFORM.md#independent-world-enrollment). |
| Low — credential declarations | Resolved locally | Contract tests verify cookie-only writes, cookie-or-bearer reads, required CSRF headers, and error response schemas. |
| Low — invitation audit identity | Resolved locally | Creation, repeated requests and redemption share a stable opaque invitation UUID. The audit response excludes recipient addresses, codes and passwords. |

#### DEV-030 remediation evidence

- The isolated five-image stack built with `build --no-cache`. nginx's fixed address was
  reserved outside the dynamic allocation range, and all services subsequently became healthy.
- Alembic traversed `20261206_0003 → 20261205_0001 → 20261206_0002 → 20261206_0003`.
  A pending invitation seeded on the old RM-002 schema received an opaque ID on upgrade
  and survived a downgrade to `20261206_0002`. A final upgrade restored head.
- `HT_PLATFORM_INTEGRATION=1 HT_PROXY_PROJECT=ht-rm002-fixes … pytest -x` returned
  **19 passed** against PostgreSQL, Valkey and nginx. The suite includes the prior
  authorization, tenant/world isolation, session and token tests plus the remediation regressions.
- `HT_ACCEPTANCE_MAIL=http://127.0.0.1:18025 npx playwright test` returned **2 passed**.
  Chromium exercised mailbox verification, a duplicate-username retry with the same code,
  login, world entry, English and German rendering, sign-out and the bootstrap smoke test.
- `make check-locales lint typecheck test security` passed. Its isolated run returned
  **12 Pytest passed**, with seven opt-in real-service cases verified separately, and
  **3 Vitest passed**. Ruff formatting, Prettier, production build, `pip check`, Hadolint,
  yamllint, Bash syntax and full branch whitespace checks passed.
- Live HTTP checks during a PostgreSQL outage returned liveness 200 and readiness and
  world-listing 503. During a separate Valkey outage, liveness returned 200 and readiness
  and login returned 503. After recovery, the bootstrap API returned 200,
  versioned routing errors returned 404/405 with the documented envelopes and
  `Allow: POST`, and login without a CSRF header returned 403.
- Compose recreation preserved head revision `20261206_0003`, 12 accounts, 4 players,
  53 audit rows, and 3 invitations. The test stack was stopped and its volume retained.
- npm and pip dependency audits found zero known vulnerabilities. Bandit and Gitleaks
  passed. Trivy 0.77.0 scanned five final images using its database updated December 5,
  2026 at 19:07 UTC and reported zero findings without CVE exclusions.

At this remediation checkpoint, independent re-review, hosted CI, maintainer clarification
on world enrollment, and owner approval remained pending. The maintainer subsequently approved
REV-013. The previously documented locale-extractor comment issue
remains non-blocking.

### REV-013 world enrollment acceptance

The maintainer approved independent enrollment after remediation commit
`09aa474a7b299343bad92e00c0cb4e47bc32331a`. The specification decision is
`7ee500f`. Implementation is `f7003039d4dfefb118afa2aa5192e43530373cfa` on
`feature/rm-002-core-platform`.

- Platform account registration and each world's enrollment policy independently support
  public, invitation-only, approval-based and closed modes. A global account remains
  separate from its player identity in each world.
- Versioned APIs and the English and German UI support invitation redemption, application
  and decision workflows, and policy administration. World administrators are restricted
  to their assignments. Invitation and application writes are serialized with policy updates.
  Audit events contain typed identifiers and fixed actions. See [migration and operations](CORE_PLATFORM.md).
- The isolated five-service Compose configuration passed validation and all images built.
  Alembic traversed head to `20261205_0001` and back, and verified a populated
  `20261206_0003 → 20261206_0004` upgrade. Legacy open and restricted worlds received
  public and invitation-only defaults. Account, player and world UUIDs and the operator
  grant were unchanged. A closed legacy world downgraded to restricted with its existing
  player authorized. The final stack returned to `20261206_0004 (head)`.
- `HT_PLATFORM_INTEGRATION=1 HT_PROXY_PROJECT=ht-rm002-enrollment … pytest -x` returned
  **21 passed**. It covered cross-world and cross-account invitation rejection, expired
  and revoked invitations, single-use concurrent redemption, duplicate concurrent
  applications, decisions, unauthorized administration, policy closure and continued
  player access. Existing proxy, recovery, CSRF, session, token, and isolation tests passed.
- `HT_PROXY_PROJECT=ht-rm002-enrollment HT_ACCEPTANCE_MAIL=http://127.0.0.1:18025 npx playwright test`
  returned **3 passed**. Chromium exercised registration, world entry, application approval,
  invitation redemption, closure and continued entry, administrator controls, and EN/DE
  rendering. The locale validator and Vitest fallback check passed.
- `make check-locales lint typecheck test security` passed. The default run reported
  **12 Pytest passed**, with nine opt-in tests covered by the real-service run, and
  **3 Vitest passed**. Ruff formatting, Prettier, the frontend production build,
  `pip check`, Hadolint, yamllint, Bash syntax and full branch whitespace checks passed.
- Live PostgreSQL and Valkey outage checks preserved liveness at HTTP 200. Readiness
  and affected enrollment administration or login requests returned HTTP 503 with
  sanitized API envelopes. Bootstrap status returned 200 after recovery.
- Compose recreation preserved revision `20261206_0004`, 27 accounts, 12 player rows,
  115 audit records, 4 world invitations and 3 applications. The acceptance stack
  was stopped and its isolated volume retained.
- npm and pip dependency audits found zero known vulnerabilities. Bandit and Gitleaks
  passed. The Trivy 0.77.0 scan reported zero findings across the four final runtime
  images and the test-mail image.

Independent re-review, hosted CI for this branch and owner acceptance remain pending.
The previously documented locale-extractor comment issue and Starlette test-client
deprecation warning remain. ARC-051 transfers are future scope.


### REV-013 remediation acceptance

Reviewed baseline `eaf92c7057aeff08479d714a42066ba349775205`. Implementation
`94397c1` is ready for independent re-review on `feature/rm-002-core-platform`.

| Finding | Status | Local evidence |
|---|---|---|
| High — restricted-world access withdrawal | Resolved locally | One world-locked transaction removes the grant, revokes scoped tokens and unused invitations, and rejects pending applications. A redemption race ended with no access and no usable invitation. Audit targets are opaque UUIDs. |
| Medium — authorized readmission | Resolved locally | Fresh invitation and application paths restored access to the original player UUID. Previously revoked tokens and old enrollment decisions remained unusable. |
| Medium — closed-world rollback | Resolved locally | Real PostgreSQL rejected an unsafe downgrade with an unentered grantee, then preserved an existing member and mapped administrator to operator after the blocking grant was removed. Rollback history loss and backup procedure are documented. |
| Medium — initial world policy | Resolved locally | Chromium observed invitation, approval and closed enrollment on the first API read for each newly listed world. The localized creation form includes all four modes. |
| Low — API-004 Allow header | Resolved locally | Versioned 405s use the error envelope and include both GET and POST for the administration world collection. |

Original review finding 4 (API-004) is addressed by the complete method header
and live PostgreSQL and Valkey 503 checks. Original review finding 5 (enrollment)
is addressed by REV-013 and the withdrawal, readmission, rollback and creation
regressions above. Closure is pending independent re-review.

- The `ht-rm002-final` Compose configuration passed validation and all five
  images built. `alembic downgrade 20261205_0001` and `alembic upgrade head`
  completed successfully. The targeted Pytest run returned **8 passed**.
- `HT_PLATFORM_INTEGRATION=1 HT_PROXY_PROJECT=ht-rm002-final … pytest -x`
  returned **23 passed**, covering real PostgreSQL and Valkey, the new
  regressions and the existing authentication, proxy and isolation tests.
- `HT_PROXY_PROJECT=ht-rm002-final HT_ACCEPTANCE_MAIL=http://127.0.0.1:18025 npx playwright test`
  returned **3 passed**, including enrollment, registration, recovery and
  English and German runtime rendering.
- `make check-locales lint typecheck test security` passed. Its default run
  returned **12 Pytest and 3 Vitest passes**, with 11 opt-in Pytest cases
  covered by the real-service run. Ruff and Prettier formatting, the frontend
  production build, `pip check`, Hadolint and Bash syntax checks passed.
  Optional default yamllint reported style issues in unchanged workflow and
  Compose YAML. The Compose parser passed.
- `npm audit --audit-level=low` and `pip-audit -r backend/requirements-dev.lock`
  reported zero known vulnerabilities. Bandit and Gitleaks passed. The
  `scan-compose-images.sh` run with Trivy 0.77.0 reported zero vulnerabilities
  for backend, frontend, PostgreSQL, Valkey and Mailpit.
- Separate live PostgreSQL and Valkey outages returned 200 on liveness and
  503 on readiness. The proxied versioned status and the affected
  administration or login endpoint returned sanitized 503 envelopes.
  Restoring each service returned versioned status to 200. Live nginx
  returned `405 METHOD_NOT_ALLOWED` with `Allow: GET, POST`.
- Recreating all containers retained revision `20261206_0004`, 29 accounts,
  13 players, 196 audit events, 14 invitations and 9 applications. The isolated
  stack was stopped with its PostgreSQL volume retained.
- Full branch whitespace validation passed. Independent re-review, hosted CI
  and owner acceptance remain pending. The prior locale comment extraction
  issue and Starlette TestClient deprecation warning remain. RM-003 is still
  deferred until the maintainer accepts RM-002.


## RM-003 — Simulation Engine

Implementation commit `50906fb044867558759316bdacaa29863db23479` on
`feature/rm-003-simulation-engine` is based on the verified RM-002 merge
`40739b26295ed968359fbcf6448c21f334f494a0`. SIM-001–004, ARC-010 and the
clock and maintenance portions of API-041 and API-043 are implemented. The
[operations and recovery guide](SIMULATION_ENGINE.md) specifies bounded elapsed
credits, pause and restart behavior, authorization, diagnostics and known limits.

### Local DEV-030 evidence

- `docker compose -p ht-rm003 -f compose.yaml -f compose.acceptance.yaml config --quiet`
  passed. The six acceptance services built and reached healthy state. The local
  project used a separate proxy subnet because the default subnet was already in use.
- Alembic verified `20261206_0005 (head)`, downgraded to bootstrap revision
  `20261205_0001` and upgraded again. In a separate PostgreSQL database populated
  at `20261206_0004`, upgrading initialized an existing world's clock and pending
  schedule. Downgrade removed simulation state and preserved the original world UUID.
- `HT_PLATFORM_INTEGRATION=1 HT_PROXY_PROJECT=ht-rm003 pytest -x` with the
  acceptance PostgreSQL and Valkey URLs reported **27 passed**. A final
  `pytest tests/test_simulation.py` run against those services reported
  **4 passed** with the final OpenAPI and diagnostics assertions. Coverage
  includes fixed test times, two speeds, independent technology credits,
  deterministic outcomes, concurrency, retries, interrupted transactions,
  authorization, forbidden direct outcome writes and pause/resume.
- `HT_PROXY_PROJECT=ht-rm003 HT_ACCEPTANCE_MAIL=http://127.0.0.1:18025 npx playwright test`
  reported **3 passed** on the final images. The world clock rendered in
  English and German after entry. Bootstrap, registration, recovery and
  enrollment workflows passed. `make check-locales lint typecheck test security`
  passed with **13 backend and 3 Vitest tests** and 14 opt-in backend cases
  covered by the real-service run. Ruff and Prettier checks, frontend
  production build, Hadolint and shell syntax checks passed.
- A closed world with zero players, configured at 100× with a one-second
  cadence, reached 367,500 simulated milliseconds and committed a sample.
  `docker compose stop valkey` left the worker advancing that world. A stopped
  worker froze both counters. On restart it resumed within the configured
  credit bound. Stopping PostgreSQL made readiness and the worker health
  probe fail while HTTP liveness remained 200. PostgreSQL restart restored
  readiness and resumed processing within the recovery bound. Starting the
  database again preserved the existing records. After pausing the fixture,
  `docker compose up -d --force-recreate --wait` preserved 1,167,500 simulated
  milliseconds, 11,675 technology milliseconds, 12 ticks, four task rows
  and three unique event records.
- npm and pip dependency audits found zero known vulnerabilities. Bandit and
  Gitleaks passed. The Trivy scan using `scripts/scan-compose-images.sh` reported
  zero findings in all six final images. Branch whitespace validation passed.

The three accepted non-blocking debt items remain open. The RM-002 migration
test depends on a clean database or test order, the locale extractor can read
translation calls in TypeScript comments, and optional yamllint reports
pre-existing workflow and Compose style findings. The Starlette TestClient
deprecation warning also remains. The original implementation capped credit at
one interval per observation. The remediation below supersedes that rule.
Future SLA accounting and catch-up policy remain separate decisions. The diagnostic event handler is the
only simulation outcome implemented in this milestone.

Independent review, hosted RM-003 CI and owner acceptance are pending. RM-004
remains planned.

## RM-003 remediation acceptance

Independent review baseline `4d5f5dd1d1806b8de05b5044bbd210ed7289611c`.
This section records the follow-up to the original RM-003 acceptance run above.
Relevant IDs are SIM-001–SIM-004, ARC-010, API-004 and DEV-030.

| Finding | Remediation and targeted evidence |
|---|---|
| 1. Clock accuracy and continuity | Shared PostgreSQL watermark with a separate monotonic publisher and session registrations. Controlled six- and eleven-second observations preserve exactly 60 and 110 operational seconds over ten ticks, plus the test's 700 microsecond remainder. Two speeds, lock contention and publisher replacement are covered. |
| 2. Recurring identity and isolation | Series plus deadline defines successor identity. Regressions cover colliding deadlines, prior key collisions, savepoint rollback, durable backoff, quarantine, transaction interruption and concurrent claims. |
| 3. Wall-clock discontinuities | Logical dispatch deadlines and UTC wall projections. Targeted coverage includes forward and backward wall changes and spring and autumn transitions in a Europe/Berlin PostgreSQL session. |
| 4. Clock controls | No-op edits preserve the version and observation. Exact totals verified across speed changes and pause/resume, including fractional credit. |
| 5. Backlog processing | Fair bounded follow-up drains 100 occurrences in batches of 32 at 100× and a 300-second tick. The subject world receives one tick and the peer receives service. |
| 6. Simulation health | Separate monotonic loop liveness and PostgreSQL progress health. Regressions distinguish stalled active worlds, expired continuity, quarantined work and healthy idle or paused deployments. |

Revision `20261206_0006` preserves RM-002 identities and grants and prior
simulation state. See [clock and operational guarantees](SIMULATION_ENGINE.md)
for continuity evidence, failure isolation and host handoff limits.

### DEV-030 rerun

- Implementation commit `3dbc8bcc0993f67e5550b68b74aa362649b24fa9`.
- The isolated Compose acceptance project built all six images and reached
  healthy PostgreSQL, Valkey, backend, worker, frontend and Mailpit services.
  `docker compose config --quiet` passed. `alembic current` returned
  `20261206_0006 (head)`. A separate populated database retained its world,
  player UUID, grant, clock values and event UUID across the 0005 to 0006
  round trip. Downgrading to 0001 and upgrading to head also passed.
- `HT_PLATFORM_INTEGRATION=1 pytest -x tests` against PostgreSQL and Valkey
  passed **35 tests**. `npx playwright test` against Compose passed **3
  Chromium tests**, including English and German rendering, authentication,
  world enrollment and the world clock view.
- `make check-locales lint typecheck test security` passed with **13 backend
  unit tests**, **22 opt-in tests** covered by the real-service run, and
  **3 Vitest tests**. Frontend formatting and production build, Hadolint and
  shell syntax checks passed. The existing Starlette TestClient deprecation
  warning remains.
- The worker generated a committed event in a closed world with zero players.
  During overlapping replacement the PostgreSQL operational watermark advanced
  from 38,262,132 to 40,516,688 microseconds. During the Valkey outage,
  simulation advanced from 928,957 to 1,130,531 ms. Stopping every worker for
  five seconds froze the watermark. The first resumed credit was 1,005,601
  microseconds. Stopping PostgreSQL failed worker health and returned HTTP 503
  readiness while liveness remained HTTP 200. Restart returned readiness to
  HTTP 200 and resumed the worker. Forced recreation preserved the paused
  world's 1,734,565 simulation ms, 17,345 technology ms, 16 ticks and five
  distinct events.
- `npm audit --audit-level=low` and `pip-audit -r backend/requirements-dev.lock`
  found zero known vulnerabilities. Bandit and Gitleaks passed.
  `scripts/scan-compose-images.sh` reported zero vulnerabilities in all six
  final images. `git diff --check main...HEAD` passed.

Prospective technology pace changes and preservation of reached release gates
were pending at this checkpoint and have since been approved as REV-014.
Existing technical debt remains tracked above. Independent re-review, hosted CI and owner acceptance
are pending. The next planned milestone is RM-004.

## REV-014 technology pace acceptance

Maintainer approved prospective technology pace changes after the six RM-003
reliability fixes. Implementation commit
`9d76e22fb0e9633cab143201c8306dd5a3db0ab2` covers REV-014, SIM-003, SIM-004,
DM-001, API-041, API-043 and the technology clock foundation of MVP-026.

- Pace controls settle under the previous rate with the worker's world lock,
  preserve an exact rational era anchor, and audit the old and new rates.
  Clock readers expose the current era and the highest reached release year.
  Catalog enforcement remains planned for RM-004.
- `alembic current` returned `20261206_0007 (head)`. A disposable database
  downgraded through `20261205_0001` and upgraded again. The populated-state
  regression preserved the whole era and sub-millisecond-derived fraction and
  rejected a downgrade that would lose a reached release threshold.
- `HT_PLATFORM_INTEGRATION=1 pytest -x tests/test_technology.py` passed **5**
  against PostgreSQL and Valkey. The cases cover a 14-to-28-day rate change at
  the year boundary and halfway through a year, repeated rate changes, no-op
  controls, pause and recovery, independent simulation speed, preservation of
  reached thresholds, and competing worker and administrator transactions.
  A serial full run on a fresh PostgreSQL database passed **40 tests**.
- `npx playwright test` passed **3 Chromium tests**. Locale validation,
  formatting, lint, type checks, frontend production build, Hadolint and shell
  syntax checks passed. The non-integration run passed **13 backend** and
  **3 Vitest tests**. Earlier backend attempts hit transient PostgreSQL
  statement and connection timeouts. The new migration fixture uses a
  separate administrative connection with a timeout suited to database
  creation and teardown. Application timeouts remain unchanged.
- `npm audit --audit-level=low` and `pip-audit -r backend/requirements-dev.lock`
  found zero known vulnerabilities. Bandit and Gitleaks passed. Trivy
  reported zero vulnerabilities across all six Compose images.
- All six Compose services reached healthy status. A world with zero players
  committed a scheduled event. Overlapping workers continued publishing
  credit through replacement. Stopping every worker for five seconds froze
  the watermark, and restarting restored credit without replaying the gap.
  Valkey downtime left simulation advancing. PostgreSQL downtime failed
  worker health and returned HTTP 503 readiness while liveness remained
  HTTP 200. PostgreSQL restart restored readiness and simulation progress.
  Forced Compose recreation preserved 1,860,632 simulation milliseconds,
  18,606 technology milliseconds, 17 ticks, six events, and the synthetic
  one-third-year anchor at 18,606,321 technology microseconds.

The existing RM-003 debt items remain tracked above. Independent re-review,
hosted CI and owner acceptance are pending. RM-004 is the next planned
milestone.

## RM-003 re-review remediation

Re-review baseline `523123375bf4098303417291f6fe966f136d6144`.
Implementation commit `465f79c2b2cee00bbcf3eb9d67695679b434cc74`.

- A real PostgreSQL statement timeout forced the publisher transaction to
  roll back. Publication resumed on the same backend PID and credited exactly
  the difference between monotonic samples. A subsequent publisher restart
  established a fresh baseline without replaying the gap.
- The world update regression forced an audit failure to verify rollback of
  both the status and the clock. A successful deactivation at 299 operational
  seconds preserved 1,495 simulation seconds at 5× and 299 technology
  seconds. Reactivation after 60 inactive seconds added no credit.
- The progress probe detected a due task before its first dispatch while
  another PostgreSQL session held the world lock. A 300-second tick cadence
  did not delay the overdue result past the 15-second grace period.
- A world created with a 1998 initial era started with release eligibility
  through 1998. A later correction to 1997 retained 1998 eligibility. The
  Chromium enrollment flow also created worlds using the new admin field and
  checked their persisted current and reached eras.

### DEV-030 rerun

- A fresh Compose project built and started all six services. Alembic
  confirmed `20261206_0007 (head)` and walked from head to bootstrap revision
  `20261205_0001` and back in a separate database. The fixes use the existing
  clock and backlog columns. Historical release floors are preserved for
  existing worlds.
- The full PostgreSQL and Valkey backend suite passed **44 tests**. The
  local default test run passed **13 backend tests** and **3 Vitest tests**.
- Locale validation, lint, type checks, frontend formatting and production
  build, Hadolint and shell syntax checks passed. Bandit and Gitleaks passed.
  Python and npm dependency audits returned zero known vulnerabilities.
- Chromium passed **3 tests** after seeding its expected Acceptance world in
  the browser stack's database. The first run used separate databases for
  the backend suite and browser stack and lacked that fixture.
- Trivy scanned all six Compose images and reported zero vulnerabilities.
- Live probes verified offline world progression, overlapping publisher
  replacement, and a frozen watermark while every publisher was stopped.
  Valkey downtime left simulation advancing. PostgreSQL downtime failed
  worker health and returned HTTP 503 readiness with HTTP 200 liveness.
  Restart restored readiness and simulation progress. The handoff probe
  verified both publisher registrations before replacement and ran with
  Compose-internal connection settings.
- Forced recreation preserved the paused test world's 4,879,307 simulation
  milliseconds, 48,793 technology milliseconds, 38 ticks, 16 distinct
  events and its exact one-third-year anchor at 48,793,079 technology
  microseconds. Full branch whitespace validation passed.

Cross-host handoff still skips the interval between independent monotonic
clocks when continuity cannot be established. The previously documented
technical debt remains. Independent re-review, hosted CI and owner acceptance
are pending.

## RM-003 publisher journal acceptance

Local verification on `feature/rm-003-simulation-engine` against review baseline
`c502ecaa22f4a3ad647315ca7bd9a6cf9dd594fd`. Implementation commit
`eee54afddbcc54e1a32eae227d02bed6ac90af1e` updates the publisher,
clock controls, task dispatcher, migration, CI and regression suite.
[Clock publication and recovery](SIMULATION_ENGINE.md#publication-and-recovery)
describes the lock order and the rules for applying credit.

| Review finding | Local result |
|---|---|
| Same-host publisher replacement during contention | Resolved in regression tests. Eight consecutive two-second PostgreSQL statement timeouts covered both acquisition orders. Each recovered 20,000,008 operational microseconds at the handoff. After the incumbent disconnected, rollback, retry and repeat publication each yielded the same final total of 25,000,024 µs. A subsequent restart added zero credit for the unwitnessed interval. |
| Lifecycle and REV-014 pace changes at a stale boundary | Resolved in regression tests. Concurrent API requests settled 18,000,003 µs for the deactivated world and 1,234,567 µs for the reactivated world. The paced world retained exactly 18,000,003/60,000,000 plus 1,234,567/120,000,000 technology years. A blocked request returned HTTP 503 with the version and audit history intact. A delayed publisher could later supply its full 19,000,000 µs. A control on another host waited for a source observation during the request. |
| Infrastructure contention quarantining a healthy series | Resolved in regression tests. With a PostgreSQL SHARE lock on the event table, eight rounds exercised lock and statement timeouts. Both worlds received a claim each round. The recurring occurrence retained zero handler failures and no quarantine. After release it produced one event and one successor. A repeated dispatch found no work. |

### DEV-030 local results

- The final six-image Compose build and health checks passed in the isolated
  `ht-rm003-journal` project using `compose.yaml` and `compose.acceptance.yaml`.
  With writers stopped, `python -m app.simulation.worker --drain` succeeded.
  Alembic walked from `20261207_0008` to bootstrap revision `20261205_0001`
  and back to head. The migration regression refused a downgrade with pending
  evidence and retained exactly 1,234,567 µs after drain, downgrade and upgrade.
- `HT_PLATFORM_INTEGRATION=1 HT_PROXY_PROJECT=ht-rm003-journal pytest tests`
  against the migrated PostgreSQL and Valkey services passed **51 tests in
  65.38 s**, including authorization, isolation, interrupted transactions,
  clock precision, pause, recovery and fair dispatch. The default backend run
  passed 13 tests and skipped the 38 service-dependent cases. An earlier
  targeted run exposed a race in the technology test fixture. It now takes
  the world lock before installing its controlled clock state.
- `npx playwright test` passed **3 Chromium tests in 10.3 s** using the
  Acceptance world created by the backend suite in the same database.
  Registration, world entry, administrator workflows, initial release era and
  English/German presentation passed. Vitest passed **3 tests**.
- Ruff lint and format checks, mypy, Bandit, locale validation, ESLint,
  TypeScript checks, Prettier, the frontend production build, Hadolint and
  shell syntax checks passed. Gitleaks found no secrets. Pip-audit and npm
  audit found zero known vulnerabilities. Trivy refreshed its database and
  reported zero findings on all six final images. Optional default yamllint
  produced the same diagnostics as the reviewed baseline.
- Live probes observed one scheduled event with zero players, overlapping
  worker replacement, a frozen total during a five-second stop of all workers,
  and continued simulation while Valkey was down. PostgreSQL downtime caused
  worker health and readiness to fail while liveness remained HTTP 200.
  Forced recreation preserved 1,690,201 simulation milliseconds, 16,902
  technology milliseconds, 13 ticks, five distinct events and an exact
  one-third-year anchor at 16,902,010 technology microseconds.
- A separate 16-second PostgreSQL stop measured 22,510,469 µs between source
  samples and 2,022,764 µs of operational credit. The clock excluded
  20,487,705 µs across shutdown and recovery. The versioned system status
  returned HTTP 503 with `SERVICE_UNAVAILABLE`, liveness returned HTTP 200,
  and worker health passed after recovery. The successful probe used
  `/api/v1/system/status` after restoring the full acceptance stack.

The conservative cross-host handoff remains in effect. An unresolved interval
held open by a stalled publisher can delay controls until recovery or replacement.
The RM-002 migration fixture dependency, TypeScript locale-comment extraction,
optional YAML style findings and the Starlette TestClient deprecation warning
remain tracked. Full branch whitespace validation passed. Independent re-review,
hosted CI and owner acceptance are pending. RM-004 remains planned.

## RM-003 remote controls and world isolation

Local remediation of the two findings from the independent review of
`2a8f25cacb269b8bc70e6ddf5875ac359b77b5c6`. Implementation commit
`8238cc3` covers the protocol, migration 0009, dispatcher, CI and PostgreSQL
regressions. Commit `6262776` patches the images identified by this gate.

| Finding | PostgreSQL result |
|---|---|
| High — remote control accepted a sample taken before the request | Remediated locally. A row lock delayed a sample taken at source offset 1,000,001 µs until after ticket 1 was issued. Its journal committed with acknowledgement 0. The API returned 503 and the complete clock, world row and world audit records compared equal to their pre-request snapshots. A published acknowledgement for ticket 1 could not satisfy the retry. Ticket 2 settled exactly 3,000,003 µs at 60 seconds/year before changing to 120 seconds/year. The version advanced once and one new pace audit was recorded. Source disconnect during speed, pause, resume, deactivation and reactivation also returned 503 and preserved each snapshot. |
| Medium — a busy clock row stalled unrelated worlds | Remediated locally. The first clock stayed locked through four separate one-second worker transactions. The free world committed four ticks and 4,000 simulated ms during the lock. After release the skipped world received all 4,000,000 µs in one claim. Each world had one event and one pending successor at deadline 301,000 ms. Repeating the claim at the same time found no work. |

### Local DEV-030 run

- The seven focused PostgreSQL cases passed. The project used the documented
  acceptance overlay and a separate proxy subnet because the default subnet
  was already reserved. The final six-image clean build and health probes
  passed on the fresh `ht-rm003-causal-final` volume.
- With writers idle, the worker stopped and drained successfully. Alembic
  downgraded from `20261212_0009` to `20261205_0001` and upgraded back to
  `20261212_0009`. CI checks the new head.
- Ruff lint and formatting, mypy, Bandit, locale validation, `pip check`,
  shell syntax and Hadolint passed. ESLint, TypeScript, Prettier, three Vitest
  tests and the production frontend build passed. The optional default
  yamllint diagnostics matched the reviewed baseline on all three YAML files.
- Pip-audit and npm audit each found zero known vulnerabilities. The first
  Trivy pass flagged SQLite in both Python images, nginx in the frontend and
  Go dependencies in the acceptance mail catcher. The final clean build used
  Alpine sqlite-libs 3.54.1-r0, digest-pinned nginx 1.30.9 and Mailpit 1.35.0.
  With the refreshed database, the repository scan script reported zero
  findings across all six final images. No advisory exclusions were used.
- On the final images, `pytest tests` with `HT_PLATFORM_INTEGRATION=1` and
  `HT_PROXY_PROJECT=ht-rm003-causal-final` passed **57 tests in 70.42 s**,
  including authorization, tenant isolation, interrupted transactions,
  journal retention, dispatcher concurrency and exact fractional era progress.
  The service-free run passed 13 tests and skipped 44 service-dependent
  cases. The migration test preserved 1,234,567 µs of pending journal
  coverage through a downgrade and upgrade of the observation protocol.
- With the same project's backend-created world fixture and local Mailpit
  endpoint, `npx playwright test` passed **3 Chromium tests in 6.0 s**.
  Registration, verification, login, world administration, player enrollment
  and English/German presentation passed.
- A closed world with zero player identities produced an event by its third
  tick. Overlapping workers continued dispatch. When Valkey stopped, the
  world continued ticking, system status returned 503 and liveness returned
  200. With the worker stopped and the publisher drained, the clock stayed
  frozen. Forced service recreation retained exactly 2,019,454 simulation ms,
  20,194 technology ms, 20 ticks, six events, a one-third-year anchor and
  133,491,140 µs of operational time.
- During a PostgreSQL stop of at least 16 seconds, worker progress health
  failed, readiness and versioned status returned 503, and liveness returned
  200. Across shutdown and recovery, 31,632,549 µs elapsed and the journal
  credited 4,047,541 µs, excluding 27,585,008 µs. Worker progress health,
  readiness and versioned status recovered.
- The full branch whitespace check and redacted Gitleaks history scan passed.

The remote regression used actual PostgreSQL sessions and a controlled source
boot on a single physical host. The approved conservative cross-host handoff
and the fail-safe delay for unresolved publisher intervals still apply.
The existing migration-fixture dependency, locale-extractor comment issue,
optional YAML style diagnostics and Starlette TestClient deprecation remain
tracked. Independent re-review, hosted CI and owner acceptance are pending.

## RM-003 PostgreSQL container security closure

The independent review of `26ba88230ce62ef0889d00c44ce177884c8b03f3`
closed the functional simulation findings and identified seven Kerberos
advisories in the PostgreSQL image. Commit
`56d4973d3087bd8d60401c30e98fce86cd2fdbbe` pins `krb5-libs=1.22.4-r0`
in the PostgreSQL Dockerfile. Alpine lists that revision as the fix for
all seven advisories. [Alpine 3.24 security database](https://secdb.alpinelinux.org/v3.24/main.json)

- In the fresh `ht-rm003-krb5` Compose project, `build --no-cache postgres`
  rebuilt the affected image and `apk info -v` confirmed
  `krb5-libs-1.22.4-r0` in the running container. The other five reviewed
  images were reused. All six health checks passed, and the backend opened
  an authenticated SQL connection as `homelab` and returned `1` from
  PostgreSQL. Readiness and versioned API status returned HTTP 200 after
  container recreation.
- With the worker stopped and its publisher journal drained, Alembic
  downgraded from `20261212_0009` to `20261205_0001` and upgraded back
  to `20261212_0009 (head)`. A synthetic world retained the same UUID
  after forced recreation of the PostgreSQL container on the same volume.
- Trivy 0.77.0 downloaded fresh vulnerability data on 2026-12-15 at
  22:32 UTC. The previous PostgreSQL image reproduced all seven UNKNOWN
  findings for `krb5-libs 1.22.3-r0`. These were CVE-2026-131917,
  CVE-2026-131918, CVE-2026-137717, CVE-2026-138338, CVE-2026-144713,
  CVE-2026-144714 and CVE-2026-144716. The existing
  `scripts/scan-compose-images.sh` gate exited successfully after the
  package update. All six final images returned zero findings and the
  explicit UNKNOWN count was zero. The run used no CVE exclusions.
- Hadolint passed on the PostgreSQL Dockerfile.
- Against the patched stack, the full PostgreSQL-backed backend suite passed
  57 tests in 69.56 seconds. All three Chromium acceptance tests passed in
  5.6 seconds using the backend-created world fixture and local Mailpit.
  The existing Starlette TestClient deprecation warning remains tracked.

The package remediation and scoped DEV-030 rerun are complete locally.
Targeted independent review, hosted CI and owner acceptance remain pending.

## RM-003 acceptance review follow-up

Work began from `de3d7b0d35e9f79d7e06f2b87495f3494ca33bf6`.
The worker now writes its heartbeat after each committed dispatch claim. This
change has not yet been validated against the reported PostgreSQL SHARE lock
scenario. Diagnostic events and completed tasks still grow without bound.
Their cleanup must preserve the occurrence identities currently used for
idempotency, as well as future gameplay history and deterministic replay.

Ruff, formatting, mypy and Bandit passed. The service-free backend suite
passed 13 tests and skipped 44 integration tests. PostgreSQL integration,
migration, container security scanning and the requested retention regressions
remain outstanding. RM-003 is not ready for acceptance. The next milestone
remains RM-004 after review and owner acceptance.

### Follow-up integration check

An isolated `ht-rm003-retention-review` PostgreSQL and Valkey project used
the patched PostgreSQL image and a fresh named volume. Alembic upgraded the
empty database to revision `20261212_0009`. With
`HT_PLATFORM_INTEGRATION=1`, the backend suite passed 56 tests and skipped
the live proxy test because no frontend proxy was started. Ruff, Ruff format,
mypy and Bandit passed. The reported worker-loop contention scenario, bounded
diagnostic retention, security image scans and migration downgrade verification
remained outstanding at this checkpoint.

## RM-003 worker liveness remediation

The worker publishes its monotonic heartbeat atomically after each completed
dispatch transaction. The per-claim refresh began in `8be985f`.
Commit `ebe129e2f46fa49c98273510d0ee5df4a4791994` prevents probes from
reading a partially written heartbeat and adds the process regression.

- The regression ran with `SIM_POLL_SECONDS=0.1`, a 32-world dispatch batch
  and the default two-second PostgreSQL statement timeout. It held a real
  `SHARE` lock on `simulation.events` and observed the worker's blocked
  insert in `pg_locks`. Against the original reviewed commit `de3d7b0`,
  the test failed at `worker.live()` after the 5.3-second heartbeat window
  elapsed, even though at least three claims had committed.
- The fixed worker stayed live under the same lock. The recurring task had
  zero events, zero failures and no completion or quarantine while blocked.
  After release it produced exactly one event, one completed task and one
  pending successor due at 300,000 simulated ms. Two further committed ticks
  preserved these counts.
- `SIGSTOP` left the worker process present and caused its heartbeat to
  expire. `SIGCONT` restored liveness. Graceful termination exited with
  status zero and removed the heartbeat.
- The isolated `ht-rm003-worker-liveness` Compose project used a fresh
  PostgreSQL volume, the patched PostgreSQL image and Valkey on alternate
  loopback ports. Alembic upgraded the fresh database to `20261212_0009`.
  The focused process test passed in 15.50 seconds. Ruff lint and formatting,
  mypy, Bandit and Gitleaks passed.
- With `HT_PLATFORM_INTEGRATION=1`, `python -B -m pytest -p no:cacheprovider
  tests/test_worker_liveness.py tests/test_clock_contention.py
  tests/test_simulation.py tests/test_technology.py` passed 35 tests in
  78.38 seconds. The existing Starlette TestClient deprecation warning remains.

Diagnostic retention, independent re-review, hosted CI and owner acceptance
are pending.

## RM-003 diagnostic retention

Owner-approved Option A is implemented in
`732158c3e91397689e02610cccdf84eac6047de1`. The built-in diagnostic
series has a durable per-world completion and pruning checkpoint.
Configured defaults are seven real days, 4,096 completed pairs per world,
and 256 pairs per maintenance transaction. The additive 0010 migration
leaves existing history in place for bounded backfill. The migration
rejects downgrade after the first prune, including if the compacted world
has since been deleted. Gaps, quarantine and ambiguous records block
the series with a persistent reason and operator diagnostics.

- In the isolated `ht-rm003-diagnostic` project, all six services passed
  their health checks. The final backend and worker images were rebuilt.
  The project reused the reviewed PostgreSQL, Valkey, frontend and Mailpit
  images. PostgreSQL reported `krb5-libs-1.22.4-r0`.
- With the worker stopped and its publisher drained, Alembic downgraded
  from `20261216_0010` to `20261205_0001` and upgraded back to head.
  Real PostgreSQL regression cases exercised bounded legacy classification,
  protected history, expiry boundaries, changing the cap, worker contention,
  exactly-once completion and successor creation, rollback of partially
  completed work, replay after pruning and downgrade refusal.
- With `HT_PLATFORM_INTEGRATION=1` and
  `HT_PROXY_PROJECT=ht-rm003-diagnostic`, `pytest tests` passed **71 tests
  in 108.41 seconds**, including the live proxy and worker liveness
  regressions. Playwright passed three Chromium tests in 14.9 seconds and
  Vitest passed three tests. The Starlette TestClient deprecation warning
  remains tracked.
- Ruff lint and formatting, mypy, Bandit, locale validation, Hadolint and
  Compose configuration passed. Optional yamllint emitted the same
  diagnostics as the reviewed baseline. Python and npm dependency audits
  reported no known vulnerabilities. Trivy 0.77.0 scanned the six final
  images after refreshing its vulnerability database and reported zero
  findings, including zero UNKNOWN. The existing security gate ran without
  advisory exclusions.
- The separate PostgreSQL profile used 32 worlds and compared capped dispatch
  at 1×, 10× and 100× to dispatch that performed no pruning during the trial.
  Four additional 100× bursts completed 12,800 occurrences with 131,072
  live pairs and 32 checkpoints throughout. The sustained run wrote
  25.8 MB of WAL and task/event relation allocation grew from 103.1 to
  110.9 MB despite ordinary vacuum between bursts. The 1,000-world storage
  and intake figures are extrapolations. [Profile and limits](SIMULATION_ENGINE.md#dev-026-capacity-measurements)

- A running Compose worker reduced a paused synthetic world's cap from
  seven existing pairs to two using a maintenance batch size of two.
  Three committed batches pruned 2, 2 and 1 pairs with the over-cap count
  falling from 3 to 1 to 0. After worker restart, PostgreSQL still reported
  completed through 2,100,000 ms, pruned through 1,500,000 ms, two diagnostic
  events and one pending successor. The first probe attempt used the host
  database address inside the containers and failed to connect. Retrying
  with the Compose service address completed the check.

Independent re-review, hosted CI and owner acceptance remain pending.
RM-004 remains planned after those gates.

## RM-003 cleanup fairness and long-claim liveness

The targeted review of `6a857fc7c1055ea7bc2f767f086926a037495652`
found that a timeout during cleanup could repeatedly select the same world,
and that a claim could make local progress after its heartbeat expired.
Implementation commit `8d42aff008e6186678f8a66c31373a73302ccfe4` addresses
both findings. The two regression scenarios reproduced the review failures
on an untouched copy of the reviewed commit.

- **Cleanup fairness.** A lock on the oldest world's completed task caused
  PostgreSQL `55P03` on the reviewed commit. The fixed path rolls back the
  savepoint and commits only a five-second retry deferral. It also handles
  `57014` statement cancellation. The regression verifies that the peer
  committed two one-pair prunes before release, while the locked world's
  completed count, pending successor and pruning checkpoint held steady.
  After release and deferral expiry, the first world pruned both pairs and
  still rejected replay of the consumed occurrence.
- **Long-claim liveness.** PostgreSQL delayed each of 32 inserts by 350 ms.
  The reviewed worker's heartbeat expired during the claim. The fixed
  worker refreshed after successful savepoints and stayed live beyond the
  original eight-second window. PostgreSQL exposed zero events until commit.
  Suspending the same process mid-claim expired the heartbeat. Resumption
  committed exactly 32 distinct events and 32 completions, with no duplicates
  after two further ticks. The original SHARE-lock and stopped-worker
  regression also passed.
- **Isolated Compose.** `ht-rm003-fairness` used alternate PostgreSQL and
  Valkey ports, its own volume and a separate proxy subnet. All six services
  were healthy. Alembic downgraded from `20261216_0010` to `20261205_0001`
  and upgraded back to head before compaction. PostgreSQL reported
  `krb5-libs-1.22.4-r0`.
- **Security and quality.** Trivy scanned all six selected images and found
  zero vulnerabilities, including zero UNKNOWN. Python and npm dependency
  audits found zero known vulnerabilities. Ruff lint and formatting, mypy,
  Bandit, locale validation and Compose configuration passed.
- **Regression suite.** With `HT_PLATFORM_INTEGRATION=1` and
  `HT_PROXY_PROJECT=ht-rm003-fairness`, `pytest tests` passed **74 tests in
  112.59 seconds**, including the live proxy, legacy retention, replay and
  downgrade protection. Playwright passed three Chromium tests in 5.6 seconds
  and Vitest passed three tests. The Starlette TestClient deprecation warning
  remains tracked.
- **DEV-026.** The new PostgreSQL scenarios verify cleanup progress under
  contention and local liveness during a long transaction. They do not
  add a throughput measurement. The 1,000-world estimate and the need
  for longer multi-worker capacity profiling remain documented.
  [Existing profile and limits](SIMULATION_ENGINE.md#dev-026-capacity-measurements)

Independent re-review, hosted CI and owner acceptance remain pending.

## RM-003 cleanup reservations after transaction loss

The re-review of `4836b617ba68ea975fb08c6d75627939417d19e5` closed the
row-lock, statement-timeout and worker-liveness findings and reproduced
starvation when the entire cleanup transaction expired. Implementation
commit `472c8bf4e52ff14d01662b5bbc45dbc106b0b828` commits a five-second
reservation before it starts a cleanup batch. Reservation updates eligibility
only. A second transaction reacquires the world and clock and verifies the
reservation before changing any history. The existing PostgreSQL timeouts
and worker liveness thresholds still apply.

- The new regression failed on the reviewed commit. Two consecutive
  `25P04` timeouts left the healthy peer with both eligible records.
  With the fix, the peer committed both prunes while the oldest world's
  delays remained active. That world then timed out again. Its checkpoint,
  diagnostic events, pending successor, unclassified task and application
  audit record survived both rollbacks. After the delay was removed, pruning
  resumed and replay of the consumed occurrence remained a no-op.
- A terminated maintenance connection produced PostgreSQL `57P01` after
  the diagnostic delete and before the checkpoint write. Rollback
  restored the deleted rows and preserved the committed reservation.
  The peer pruned before the first reservation expired. After expiry
  the first world completed both prunes and retained its protected records.
- PostgreSQL tests covered `55P03` lock timeout, `57014` statement timeout,
  concurrent reservations, a locked scheduling row, and rejection of an
  expired reservation. A short reservation transaction per claimed world
  is the additional DEV-026 cost. The previous 32-world measurements
  remain the capacity baseline. This run did not measure throughput at
  1,000 worlds. [Capacity measurements](SIMULATION_ENGINE.md#dev-026-capacity-measurements)
- The isolated `ht-rm003-reservation` Compose stack used a fresh volume,
  separate proxy subnet and alternate PostgreSQL and Valkey ports.
  All six services passed health checks. With the worker stopped and
  drained, Alembic downgraded from `20261216_0010` to `20261205_0001`
  and upgraded back to head. PostgreSQL reported `krb5-libs-1.22.4-r0`.
- Trivy reported zero vulnerabilities, including zero UNKNOWN, across
  all six selected images. Python and npm audits found no known
  vulnerabilities. Ruff lint and formatting, mypy, Bandit, locale
  validation and Compose configuration passed.
- With `HT_PLATFORM_INTEGRATION=1` and
  `HT_PROXY_PROJECT=ht-rm003-reservation`, `pytest tests` passed **78 tests
  in 126.79 seconds**. This covered worker liveness, exactly-once dispatch,
  legacy backfill, rollback protection and the live proxy as well as the
  new scheduler tests. Playwright passed three Chromium tests in 5.7
  seconds and Vitest passed three tests. The Starlette TestClient
  deprecation warning remains tracked.

Independent re-review, hosted CI and owner acceptance remain pending.

## RM-003 final independent review

Independent review of code commit `eaba3c825ae5a940eca3b09431dc156e6d03147a`
returned **PASS**. All review findings are closed. Against isolated PostgreSQL
and Valkey, the targeted command `pytest -vv -p no:cacheprovider
tests/test_diagnostic_retention.py tests/test_worker_liveness.py` passed
21 tests in 57.99 seconds. The review reproduced repeated PostgreSQL `25P04`
timeouts and verified peer cleanup, reservation fencing, rollback, recovery
and replay safety. Previously recorded DEV-030 evidence remains applicable.

The five-second reservation and database outages can delay cleanup. Future
performance work includes multi-worker throughput measurement, long-duration
autovacuum behavior, and capacity verification at 1,000 active worlds.
Existing 1,000-world figures are extrapolations. See the [capacity
profile](SIMULATION_ENGINE.md#dev-026-capacity-measurements).

Hosted CI and final owner acceptance remain pending. The next milestone is
RM-004 after owner acceptance.

## RM-003 hosted container build remediation

PR #3 CI run 49889731779 failed the containers build. The pinned Valkey
base digest uses Alpine 3.24.4 and its mutable v3.24 repositories. The
runner's resolver found the installed BusyBox r31 but not the requested r32.
A fresh repository query now offers BusyBox r34 and sqlite-libs 3.54.1-r1;
the exact r32 and sqlite r0 pins affected the PostgreSQL, backend, worker
and frontend builds too. Earlier successful local image layers do not prove
that those packages remain in the current repository. The exact reason for
any mirror timing difference during the hosted run was not established.

The runtime package pins now select BusyBox 1.37.0-r34 and sqlite-libs
3.54.1-r1. PostgreSQL retains krb5-libs 1.22.4-r0. Base image digests are
unchanged. Alpine's repository does not guarantee permanent availability of
old package revisions, so future clean builds may require another reviewed
pin update or an immutable package archive.

The isolated `ht-rm003-ci-fix` project built all six images with `--pull
--no-cache`, reached healthy status, and completed the Alembic downgrade from
0010 to 0001 and upgrade to head. Runtime package inspection confirmed the
new pins and PostgreSQL's krb5 revision. A fresh Trivy database scan reported
zero findings across all six images, including UNKNOWN severity. The real
PostgreSQL and Valkey backend suite passed, and Chromium passed 3 tests after
the backend suite seeded its required Acceptance world. A browser run started
before that fixture existed had 2 passes and 1 timeout. Hosted CI and owner
acceptance remain pending.
