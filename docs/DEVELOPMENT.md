# Homelab Tycoon — Development Standards

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

Version: 1.0.0 | Status: approved planning baseline

This specification defines the development workflow and quality requirements. GAME_DESIGN.md, SIMULATION.md, ARCHITECTURE.md, DATA_MODEL.md, API.md and UI_DESIGN.md define product behavior. MVP.md and ROADMAP.md define delivery scope and sequence; SPECIFICATION.md defines precedence. Examples and proposed tool choices are not commitments to implement deferred features in the MVP.

## DEV-001 — Source of truth
Read the relevant specifications before implementation. Preserve decision IDs and approved behavior. Implementation details and compatible libraries may be chosen autonomously; do not silently remove, simplify or fundamentally change approved mechanics or architecture. Document contradictions and proposed changes; obtain approval for material deviations.

## DEV-002 — Autonomous milestone execution
Read specifications, plan, implement, add tests, run quality and security checks, fix failures, update documentation and requirement tracking, create local commits and report results. Ask only when a material architectural decision, unresolved contradiction, safety issue or required permission blocks progress. Never bypass safeguards to complete a milestone.

## DEV-003 — Git workflow
Use feature branches and focused Conventional Commits (`feat`, `fix`, `test`, `docs`, `refactor`, `chore`, etc.). Preserve unrelated user changes. No automatic pushes, force pushes or destructive history changes. Publication and integration require project-owner approval.

## DEV-004 — Commit metadata
Include applicable decision references and truthful attribution, for example:

```text
feat(hardware): implement component compatibility

Refs: DM-010, UI-018
Generated-by: OpenAI Codex
Reviewed-by: pending
```

Only record a completed reviewer attribution after an actual review; never invent review or test results.

## DEV-005 — Requirement traceability
Maintain a repository-based requirement register linking immutable decision IDs to implementation, tests, milestone and status (planned, in progress, implemented, verified, deferred or blocked). Do not mark requirements verified without evidence. Preserve references across refactors.

## DEV-006 — Definition of done
A completed feature meets its acceptance criteria, passes relevant automated tests, verifies authorization and isolation where applicable, updates documentation and references its decision IDs. No known critical defects may remain in the delivered scope.

## DEV-007 — Visible technical debt
Record deferred functionality, limitations, blockers and technical debt. No silent test disabling, fabricated results, or empty placeholders represented as working features. Explicitly label unsupported or deferred functionality.

## DEV-008 — Coding standards
Use Python Ruff and mypy; TypeScript strict mode, ESLint and Prettier; pytest, Vitest and Playwright; yamllint, markdownlint and Hadolint as applicable. Pin tool versions and provide reproducible commands. Document justified exceptions rather than broadly disabling checks.

## DEV-009 — Modular development
Follow the modular monolith architecture with clear domain responsibilities and explicit interfaces. Proposed modules include accounts, worlds, hardware, network, simulation, economy, LiteBox, LiteWatch, LiteVault and LiteOps, with shared core and tests. Avoid uncontrolled coupling, cyclic dependencies and oversized modules. The exact directory layout is an implementation detail.

## DEV-010 — Data-driven balancing
Keep prices, failure probabilities, energy costs, technology release years and simulation speeds in versioned catalogs or configuration. Validate schemas and units; preserve catalog history and compatibility. Do not scatter balancing constants through application logic.

## DEV-011 — Test strategy
Use a pyramid of unit, integration and end-to-end tests, emphasizing economy, permissions, world and tenant isolation, exclusive reservations and simulation correctness. Test meaningful invariants and failure paths rather than optimizing coverage percentages alone. Use real database integration tests for transaction and concurrency behavior.

## DEV-012 — Reproducible simulation tests
Use controllable clocks, fixed random seeds, versioned fixtures and deterministic event ordering where required. Example: build redundant infrastructure, establish BGP, trigger uplink failure, verify failover, customer reachability, monitoring and incident generation. No dependence on real-time sleeps for deterministic simulation assertions.

## DEV-013 — Database migrations
Every schema change has an Alembic migration. Test upgrades from supported existing schemas and preserve world data. Destructive changes require explicit approval. Document and test recovery procedures; do not assume every migration can be reversed safely.

## DEV-014 — Development worlds
Provide reproducible, versioned synthetic fixtures for Empty World, Beginner Homelab, Small ISP, Enterprise DC, Large Corporation, Incident Lab and Stress World as their respective features become available. Never use real credentials or production personal data. Fixtures may later support Education Mode, without making it an MVP dependency.

## DEV-015 — Security by design
Enforce authorization server-side, including tenant and world boundaries. Use Argon2id for local passwords, validate inputs and protect against injection, XSS, CSRF and SSRF. Keep secrets out of source, logs and fixtures. Test authorization failures. Simulated terminals, network operations and automation must never execute commands on the real host or access real targets through virtual credentials.

## DEV-016 — Supply chain security
Pin dependencies and use lockfiles. Proposed tools: Dependabot for dependency updates, Trivy for vulnerability and container scans, Gitleaks for secret scanning, Bandit for Python security analysis, Syft for SBOM generation and Cosign for image signing. Review dependency and license changes; document accepted security exceptions with rationale and expiry. Tool selection remains subject to compatibility.

## DEV-017 — CI/CD
Automate checkout, lint and type checking, unit and integration tests, security scans, container builds, end-to-end tests, SBOM generation and signing, then authorized release publication. Failed mandatory checks block release. Separate validation from publishing permissions; no autonomous release or push by Codex.

## DEV-018 — Release channels
Support nightly, alpha, beta, rc and stable channels as the release process matures. Use unambiguous immutable version tags or digests for deployments. Do not require production installations to follow `latest`. Document upgrade compatibility and release notes.

## DEV-019 — Self-hosting
Docker Compose is the standard deployment; Kubernetes/Helm is an advanced deployment target. Support configurable external databases, reverse proxies, domains and TLS. No mandatory central registration, cloud dependency or forced telemetry. Deferred deployment options must not block the MVP.

## DEV-020 — Backup and disaster recovery
Cover worlds, accounts, ledger transactions, configurations, content packs and server settings, including necessary persistent data and protected secrets. Test restores automatically in isolated environments. Document backup scope, consistency, retention and recovery. A successful backup job alone is not proof of recoverability.

## DEV-021 — Observability
Expose real server metrics via Prometheus, dashboards via Grafana, structured JSON logs, optional Loki aggregation, OpenTelemetry tracing and readiness/liveness checks as appropriate. Separate operator telemetry from simulated LiteWatch metrics. Avoid leaking secrets or tenant data through logs, labels or traces.

## DEV-022 — Localization: translation keys only
English is the complete canonical reference language. German is the first official translation. Schwäbisch (`swg`, subject to locale interoperability validation) is the first planned community language pack.

- Every authored player-visible application string must resolve through a translation key or localized content record. No hardcoded visible prose in application code or untranslated authored catalog descriptions.
- Include UI labels, validation errors, notifications, accessibility labels, dialogs, tutorials, achievements, authored news templates, hardware descriptions, simulated CLI help and man pages. APIs expose stable machine-readable codes and structured parameters; client-facing messages are localized at the presentation boundary. Localize human-readable CLI output while preserving machine-readable output.
- Preserve literal protocol names, technical commands, identifiers, actual values and user-authored text. Do not translate stable API codes or config syntax.
- Use named placeholders, locale-aware pluralization, number/date/time formatting and complete sentences rather than concatenated fragments. Escape untrusted interpolated values; language packs are data, never executable code.
- Missing translations fall back to English; missing English keys are validation errors. Validate keys, placeholders, plural forms and pack compatibility in CI. Detect hardcoded authored strings with linting and review, including non-UI content.
- A contributor can copy the English reference pack, translate values and add locale metadata without editing application code. Support independently installable packs with author, version and compatibility metadata. Community marketplace distribution is a future option. Validate imported packs and keep code execution impossible.
- English is also the language of source code, technical comments and engineering documentation; player documentation is localizable.

Example:

```tsx
<Button>{t("hardware.device.power_on")}</Button>
```

```json
{"device":{"power_on":"Power on"}}
```

Planned Swabian achievement labels: **Schaffe, schaffe, RZle baue!** (build the first data center with the Swabian pack active) and **Immer da le dran!** (expand infrastructure on 30 consecutive simulation days). Final balancing and delivery scope belong to the achievement catalog and roadmap.

## DEV-023 — Documentation structure
Keep root AGENTS.md concise. Maintain README.md, CHANGELOG.md, CONTRIBUTING.md, SECURITY.md and LICENSE; domain specifications and DEVELOPMENT.md, MVP.md and ROADMAP.md under docs/; ADRs under docs/adr/; administration, developer and player documentation in dedicated directories. Zensical is a possible future publication tool, not a required MVP dependency.

## DEV-024 — Architecture decision records
Record context, decision, alternatives, consequences and status. Initial planned ADRs: modular monolith, PostgreSQL, server-authoritative simulation, world/tenant isolation and API-first design. Preserve superseded ADRs and link replacements; do not silently change approved architecture.

## DEV-025 — Feature flags
Support server- and world-scoped flags with server-side enforcement. Example flags: litebox, litewatch, litevault, liteops, immersive_3d, cryptocurrency, education_mode and world_migration. Default values depend on release scope; a flag must not expose an unfinished or unauthorized feature. Test enabled and disabled paths where implemented.

## DEV-026 — Performance and scaling
Avoid N+1 queries, unbounded responses, excessive ticks and WebSocket updates, memory leaks and unbounded historical storage. Profile representative workloads and document capacity limits. Numerical performance targets will be defined in MVP.md and ROADMAP.md rather than invented here.

## DEV-027 — Open source and community
Maintain the project's AGPL-3.0 license and compatible dependencies. Provide issue and PR templates, contribution guidance, a confidential vulnerability reporting process, content-pack validation and license checks, and translation contribution instructions. Review contributions against architecture and gameplay requirements.

## DEV-028 — Local development
Provide reproducible onboarding through simple commands such as `make bootstrap`, `make dev`, `make seed`, `make test`, `make lint`, `make security` and `make docs`. Exact commands may be refined and must be documented. An optional VS Code devcontainer can improve onboarding. Keep destructive seed/reset commands scoped to development worlds.

## DEV-029 — Codex session management
Persist milestone progress, implemented IDs, changed components, actual test commands and results, blockers, limitations and the next milestone in repository documentation. A fresh session must be able to resume without private chat context. Report incomplete work honestly and recommend a session boundary when useful.

## DEV-030 — Milestone acceptance gate
Before owner review, demonstrate requirements met, relevant automated tests and security checks passed, tenant isolation verified, migrations tested if applicable, documentation and decision tracking updated, no known critical defects and local commits created. Report any checks not run and why; unresolved mandatory checks block acceptance. Project owners retain final review, merge, push and release authority.

## Cross-document review notes
GD-061 and ARC-051 are integrated in their respective specifications and remain future features. API error keys and parameters follow DEV-022. Maintain REQUIREMENTS.md and PROGRESS.md after each milestone. Preserve existing decision IDs; this document does not independently expand MVP scope.
