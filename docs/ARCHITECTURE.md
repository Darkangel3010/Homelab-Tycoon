# Homelab Tycoon — Software Architecture Specification

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

> Complexity in gameplay, simplicity in implementation.

| Document | Value |
|---|---|
| Version | 1.0.0 |
| Status | Pre-production architecture baseline |
| Project | [Homelab Tycoon](https://github.com/Darkangel3010/Homelab-Tycoon) |
| Related specifications | [GAME_DESIGN.md](GAME_DESIGN.md), [SIMULATION.md](SIMULATION.md) |
| License | AGPL-3.0 |

## 1. Scope and conventions

This document consolidates the 51 architecture decisions agreed during planning. ARC identifiers are stable. The architecture supports the long-term game vision without requiring all capabilities in the first release. Specific package versions, physical deployment capacity, data schemas, endpoint contracts, numerical limits and release milestones remain subject to subsequent design and validation. Proposed implementation details below are not claims of existing functionality. The server is authoritative; presentation, simulated infrastructure and real hosting infrastructure are separate concerns. All monetary values and infrastructure managed by players are virtual.

## 2. Architectural foundations

### ARC-001 — Modular monolith and simulation workers

Start with a modular monolith and separate simulation worker processes, not a distributed microservice system. Organise business logic by domain with explicit interfaces and ownership of state. Deploy API and workers independently from the same versioned backend codebase. Keep the simulation independent of the browser and rendering. Extract services later only when measured capacity, ownership or operational requirements justify the cost. The API validates player commands; workers advance authoritative state; clients receive committed projections.

```mermaid
graph TD
  C[Browser / PWA / public pages] --> P[HTTPS reverse proxy]
  P --> F[Frontend]
  P --> A[FastAPI modular backend]
  A --> D[(PostgreSQL)]
  A --> V[(Valkey)]
  W[Simulation and task workers] --> D
  W --> V
  W --> N[Notification adapters]
  V --> A
```

### ARC-002 — Technology stack

| Area | Selected direction |
|---|---|
| Frontend | React, TypeScript, Vite |
| 3D | Three.js, React Three Fiber |
| Backend | Python, FastAPI |
| Persistence | PostgreSQL, SQLAlchemy, Alembic |
| Cache and messaging | Valkey (preferred over Redis; see ARC-006) |
| External API | REST, OpenAPI |
| Live communication | WebSockets |
| Tests | pytest, Vitest, Playwright |
| Packaging | Docker images |
| Deployment | Docker Compose; optional Kubernetes and Helm later |
| CI/CD | GitHub Actions |

Pin supported versions at implementation time. Validate dependency licenses and compatibility with the project distribution. Prefer established libraries over custom infrastructure where practical; do not introduce dependencies solely for hypothetical future requirements.

### ARC-003 — Domain modules

| Module | Responsibility |
|---|---|
| Identity | Accounts, authentication, sessions |
| Organization | Companies, ownership, memberships, delegated access |
| World | World configuration, era progression |
| Simulation | Clocks, resources, events and state transitions |
| Hardware | Product catalog, inventory and compatibility |
| Infrastructure | Locations, rooms, racks and physical placement |
| Networking | Connectivity, configuration and simulated traffic |
| Systems | Operating systems, virtual filesystems and services |
| Economy | Accounts, ledger and transactions |
| Marketplace | Offers and trading |
| Contracts | Customer agreements, reservations and SLA |
| LiteBox | DCIM/IPAM and infrastructure projections |
| LiteWatch | Monitoring, logs, security and patch information |
| ITSM | Tickets, incidents and correlations |
| Automation | Simulated workflows and playbooks |
| Workforce | NPC employees and assignments |
| Communication | Chat and notifications |
| Progression | Skills, achievements and rankings |
| Administration | World management and operational controls |

These are logical ownership boundaries, not a requirement for separate services or immediate implementation. Shared domain state has one authoritative owner; LiteBox and LiteWatch do not maintain independently editable copies of that state.

### ARC-004 — Deployment profiles

| Capability | Development | Self-hosted | Large production |
|---|---|---|---|
| Docker Compose | Yes | Default | Optional |
| Kubernetes / Helm | Not required | Optional | Later option |
| External PostgreSQL | Optional | Optional | Supported |
| Multiple workers | Optional | Optional | Supported |
| External identity provider | Optional | Optional | Optional |

No mandatory Kubernetes cluster or external identity service. A small installation must be deployable on one machine. A large installation can scale API and worker processes separately with explicit coordination. Production topology and sizing require benchmarks.

## 3. Repository, state and extensibility

### ARC-005 — Monorepo structure

```text
Homelab-Tycoon/
├── backend/
│   ├── app/{core,api,modules,simulation}/
│   ├── migrations/
│   └── tests/
├── frontend/
│   ├── src/{components,features,scenes,api}/
│   └── tests/
├── catalogs/{hardware,software,manufacturers,technologies,events}/
├── assets/{models,textures,sounds}/
├── deployment/{docker,helm}/
├── docs/
├── scripts/
├── .github/workflows/
├── compose.yaml
├── .env.example
├── AGENTS.md
├── README.md
└── LICENSE
```

This is a target layout, not a request to create empty modules. Add directories as functionality is introduced. Keep code, schema migrations, tests and relevant documentation in the same change set.

### ARC-006 — Persistence and storage boundaries

PostgreSQL stores authoritative world state, accounts, ledger entries, tasks and durable events. Valkey stores rebuildable caches, temporary coordination state and message delivery aids. Static assets live in the filesystem or an optional object store for larger deployments. YAML/JSON catalogs are versioned source data, imported into validated runtime representations. A cache loss must not lose purchases, progress or committed tasks. Secrets are deployment configuration, never catalog entries.

### ARC-007 — Component communication

Use REST for reads and validated commands, WebSockets for live projections, internal events for domain notifications, and persistent task queues for delayed work. Write business changes and their durable outbox records atomically. Publish after commit; retries must not repeat economic or gameplay effects. Avoid synchronous network dependencies for routine in-game commands, including external notification delivery.

### ARC-008 — Data-driven catalogs

Define hardware, manufacturers, software, technology availability, events and compatibility rules as data. Use stable IDs, typed specifications, classification tags and validated compatibility predicates. Example (illustrative values):

```yaml
id: cpu-netcore-4000
manufacturer: netcore
category: cpu
technology_era: broadband
specifications:
  cores: 4
  threads: 4
  socket: nc-400
  performance_index: 120
  tdp_watts: 65
compatibility:
  required_tags: [socket-nc-400]
economy:
  base_price: 149
  reliability_index: 0.95
```

Validate structure, unique identifiers, cross-references, era availability and compatible units before importing. Product definitions and installed instances are distinct; catalog updates must not silently invalidate existing equipment or contracts. Exact catalog schemas belong in the data-model phase.

### ARC-009 — Community content and modding

Support a future content-package interface for fictional manufacturers, hardware, software, technologies, events and 3D assets. Packages have a stable ID, version, dependency list and license. World operators explicitly approve enabled packages. Validate all imported data and assets; no arbitrary executable backend code, shell commands or unrestricted scripting in content packages. The official modding interface is deferred; the catalog architecture prepares for it.

## 4. Workers, worlds and identity

### ARC-010 — Worker responsibilities

RM-003 records per-session monotonic evidence in PostgreSQL before reconciling the shared operational clock. Workers serialize world effects independently. See [publication and recovery](SIMULATION_ENGINE.md#publication-and-recovery) for transaction boundaries, lock order and handoff.

| Logical worker | Responsibilities |
|---|---|
| Simulation | Hardware, resources and services |
| Network | Reachability, routing and aggregate flows |
| Economy | Contracts, billing and market state |
| NPC | Companies and employees |
| Scheduler | Due tasks and timed actions |
| Notification | External delivery and retries |
| Maintenance | Aggregation and retention |

Initially one worker can handle multiple responsibilities. Split by measured workload later. Use durable tasks, bounded processing batches, idempotent handlers and explicit ownership of world updates. Coordinate workers so the same scheduled transition is not applied concurrently; avoid uncontrolled overlapping ticks. Detailed execution and locking design remains open.

The RM-003 diagnostic sampler uses one completion checkpoint per world and
series version. Dispatch and maintenance use the same world and clock locks.
Bounded maintenance runs in the simulation worker in a separate transaction.
Only explicitly classified diagnostic records expire under this policy.
See [diagnostic history](SIMULATION_ENGINE.md#diagnostic-history).

### ARC-011 — World isolation

Every world has a stable world ID and separate simulation state, clocks, economy, companies, catalogs/configuration and rankings as appropriate. Accounts and permitted cross-world profile achievements may be shared within an installation. Main, speed and sandbox worlds do not exchange money or equipment during ordinary gameplay. Only the future controlled migration exception in ARC-051 may move eligible assets between compatible worlds; sandbox/speed wealth must never enter the main economy. Initially use one database instance with strict world-scoped queries and constraints; support separate deployments later. No mandatory account federation across independent self-hosted installations.

World enrollment policy is independent of platform registration (REV-013). A world supports public, invitation-only, approval-based and closed enrollment. Closing enrollment blocks new player creation while preserving existing, authorized players. World administrators manage enrollment only in assigned worlds. Platform administrators manage all worlds and delegate world administrator roles. The existing world operator role retains its narrower privileges.

### ARC-012 — Authentication and optional SSO

Provide built-in username/password accounts and email verification as the baseline. Support TOTP and OpenID Connect as high-priority enhancements, passkeys/WebAuthn later, optional Discord/GitHub login and optional LDAP later. External providers such as Authentik or Keycloak must never be mandatory. A private instance can operate with local users only. External identity linking must not bypass local world or organization permissions.

### ARC-013 — Authorization and delegation

Use layered role-based access control: platform, world, company, functional area, location and individual resource. Support owner, director, administrator, operator, engineer, helpdesk and read-only roles; custom roles and time-limited MSP delegation are future capabilities. Enforce server-side checks for reads, commands, WebSocket subscriptions and automation. A delegated firewall operator cannot access the customer's financial account or sell its hardware. Deny by default; membership in one company does not grant access to another. Validate world and ownership context independently of client-provided IDs.

### ARC-014 — Audit logging

Record configuration changes, permission changes, financial transactions, inventory trading, operator actions, acquisitions, delegated access and automation execution. Capture actor, world/organization, target, action, timestamp and relevant before/after state where useful. Protect audit records from ordinary player edits. Redact credentials and tokens. Audit administrative actions as well as gameplay actions; audit access itself requires authorization.

## 5. Account security and external interfaces

### ARC-015 — Account security

Hash passwords with Argon2id using maintained implementations. Provide verification and password reset, individually revocable sessions, optional MFA, brute-force protection and rate limits. Support public, invitation-only, manually approved and closed platform registration. Reset tokens must be short-lived and single-use; do not expose credentials in logs. The exact cookie/token/session strategy, email configuration and first-run enrollment design require later specification.

### ARC-016 — Versioned REST API

Use `/api/v1/` and OpenAPI documentation. Initial resource families include auth, worlds, companies, inventory, hardware, network, services, marketplace, contracts, tickets, monitoring and automation. These are illustrative namespaces, not frozen endpoint contracts. Every action is validated and authorized by the backend. Do not expose unrestricted database mutation endpoints. Long-running commands return a task reference rather than block the request until completion.

### ARC-017 — Scoped API tokens

Players and companies may create revocable tokens with narrow scopes, expiry and audit records. Example scopes: `monitoring:read`, `tickets:read`, `tickets:write`, `inventory:read`, `network:write`, `automation:execute`, `economy:read`. Tokens may not exceed the issuing actor's permissions and must be bound to the appropriate context. Store token verifiers securely; disclose secret material only as needed at issuance. Revoke delegated access when the relationship ends.

### ARC-018 — Real versus simulated interfaces

| Real application | Simulated game environment |
|---|---|
| FastAPI | Device APIs and services |
| PostgreSQL | Virtual filesystems/databases |
| Identity service | Virtual directories and device accounts |
| Hosting network | Virtual IP addresses and internet |
| External notification adapters | Simulated traffic and security events |

Virtual SSH, addresses, CLI, configuration files and services are data and bounded simulation operations. Never execute real shell commands, open network connections to player-specified virtual addresses, or expose host files as part of gameplay. Real integration delivery is separate and controlled. The simulated world has no route to real infrastructure.

### ARC-019 — External CLI and automation clients

Prepare for an official `htctl` client and an Ansible collection, using the same authorized public API as the frontend. These are later features, not MVP requirements.

```text
htctl login
htctl world list
htctl company select bifrost-isp
htctl server list
htctl tickets list --priority critical
htctl automation run backup-daily
```

Commands are illustrative; real tooling must operate only on simulated resources. Authentication, scopes, retries, dry runs where supported, and consistent machine-readable errors belong in the future client/API design.

### ARC-020 — API compatibility

Version API contracts and event schemas separately as necessary. Document pagination, filtering, sorting and consistent errors. Maintain backwards compatibility within a stable major API version; announce deprecations and provide migration guidance. Treat pre-release API changes as explicitly provisional. GUI, external CLI and automation share the same validation, authorization and business rules.

## 6. Events, database and real observability

### ARC-021 — Domain events

Use stable event names such as `hardware.installed`, `hardware.failed`, `network.link.down`, `service.degraded`, `incident.created`, `contract.sla.breached`, `technology.released` and `market.price.changed`. Include event ID, timestamp, world ID, schema version and correlation ID when applicable. Distinguish event facts from commands and UI projections. Limit payloads to necessary data and prevent unauthorized cross-company disclosure. LiteWatch, ITSM, automation and notification consumers subscribe to shared facts rather than duplicate the simulation logic.

### ARC-022 — Event bus and durable messaging

Use PostgreSQL transactional outbox records for durable publication, Valkey Pub/Sub for disposable live updates, Valkey Streams for asynchronous delivery, and an internal event dispatcher for in-process domain notifications. Durable task and event records remain recoverable from PostgreSQL if Valkey is lost. Design for at-least-once delivery with deduplication and idempotent effects, not an assumed exactly-once transport. Acknowledge only after successful processing; define bounded retries and failure inspection. Kafka, NATS or RabbitMQ are not initial dependencies.

### ARC-023 — Database architecture

Start with one PostgreSQL database and domain-oriented schemas: `identity`, `worlds`, `organizations`, `infrastructure`, `hardware`, `networking`, `systems`, `economy`, `contracts`, `monitoring`, `itsm`, `automation`, `community`, `simulation`, `audit`. The precise schema and table allocation remain subject to DATA_MODEL.md. Use constraints, transactions, indexes and explicit migrations. Schema separation is not itself a security boundary; all tenant/world access requires enforcement. Keep schema ownership and cross-domain references documented.

### ARC-024 — Observability of the real application

Expose Prometheus metrics, structured JSON logs, optional Loki aggregation, Grafana dashboards and OpenTelemetry tracing. Provide `/health/live` and `/health/ready` with appropriate semantics. Offer the larger monitoring stack via optional Compose profiles. Observe API latency, worker backlog, tick duration, failed tasks, database health and notification failures without exposing private game data or high-cardinality secrets. Keep real operational alerts distinct from fictional LiteWatch incidents.

## 7. Frontend and visual architecture

### ARC-025 — Frontend stack

| Capability | Proposed selected library |
|---|---|
| UI | React |
| 3D | Three.js / React Three Fiber |
| Network diagrams | React Flow |
| Terminal | xterm.js |
| Charts | Apache ECharts |
| Configuration editor | Monaco Editor |
| Server data fetching | TanStack Query |
| Local UI state | Zustand |
| Localization | i18next |

Load heavy editors and 3D views only when needed. Separate cached server state from ephemeral UI state; neither replaces the backend's authoritative state. Versions and integration details are validated during implementation.

### ARC-026 — Graphics performance modes

Lite uses tables and lightweight controls; Standard adds 2D topology and simplified 3D; High provides interactive 3D environments. All simulation capabilities remain accessible independently of graphical fidelity. Graphics settings do not alter economics or difficulty. Provide a usable non-3D fallback on weak hardware or when rendering fails.

### ARC-027 — Responsive UI and PWA

Desktop targets the complete experience. Tablet layouts support touch-based management. Smartphone layouts prioritise tickets, monitoring, dashboard and basic administration; complicated configuration can use suitable responsive alternatives. Plan for installable PWA support, with browser-dependent push capability. Offline UI caching must not imply offline authority: actions require server validation. The world continues without a connected client.

### ARC-028 — Internationalization

Ship English and German first. English is the default fallback. Allow language changes in the player profile and support later community translations. Keep all user-facing strings in translation resources; format dates, numbers and units by locale without changing simulation values. CLI grammar and configuration identifiers remain language-independent.

#### ARC-028.1 — Translation organization

Use per-language, per-domain resources such as `locales/en/common.json`, `hardware.json`, `networking.json`, `economy.json`, `tickets.json` and matching `de` files. Include NPC-generated tickets, tutorials, achievements, events and The Daily Packet through translation keys and parameters where applicable. CI checks missing keys and invalid placeholders. User-authored chat, names and arbitrary free text are not automatically translated by this mechanism.

DEV-022 governs all authored player-visible prose, including localized catalog records and CLI documentation. Independently installable data-only packs and English fallback are required by MVP-028.

### ARC-029 — Theme system

Centralize design tokens and theme variables. Plan light, dark, classic terminal, cyberpunk and high-contrast variants. Ensure readable text and status indicators that do not rely solely on color. Cosmetic themes never affect resource capacity, availability or competitive advantage.

### ARC-030 — Modular workspace

Provide configurable dashboard widgets and layouts suited to the player's specialization: ISP traffic/peering, MSP tickets/KPIs, storage capacity/IOPS and more. Persist user layout preferences independently of infrastructure state. Future community dashboard templates contain validated configuration, not executable scripts. Widgets use only authorized projections.

### ARC-031 — 3D assets

Use glTF/GLB for models, WebP/KTX2 for textures, SVG for icons, Ogg/Opus for sound, and JSON metadata. Reuse generic rack and device geometry with model-specific fronts, ports and textures; avoid bespoke models for every catalog item. Maintain stable asset references, licensing/provenance information and appropriate fallback assets. Validate imported assets and resource sizes.

### ARC-032 — State-driven device visualization

Render rack occupancy, device placement, LEDs, link state and cabling from authorized simulation projections. Clicking a device opens its supported management interface. Reflect recognized failures in the UI without revealing hidden causes unavailable to the player under SIM-039. Rendering never calculates the authoritative technical outcome. Changing graphics quality must not change cooling or network behaviour.

### ARC-033 — Optional sound

Provide individually configurable sound effects for startup, fans, disks, UPS alarms and cable connection. Respect mute settings and browser autoplay restrictions. Sound is optional and never the sole source of critical information. No actual voice-channel integration is required.

## 8. Installation, maintenance and privacy

### ARC-034 — Backups and recovery

Support automated PostgreSQL backups, documented restore procedures, encrypted backup storage and restore testing. Plan point-in-time recovery for larger deployments and portable world export/import. A world export must preserve relevant state and reference required catalog versions; account associations and secret handling need a later migration design. Protect backups as sensitive real data. Redis/Valkey cache restoration is not necessary for authoritative progress recovery.

### ARC-035 — Installation and updates

Target a simple Compose setup (not currently functional):

```bash
git clone https://github.com/Darkangel3010/Homelab-Tycoon.git
cd Homelab-Tycoon
docker compose up -d
```

Provide a protected initial setup wizard for administrator creation, world name, difficulty, technology era, registration and simulation speed. Prevent repeated unauthenticated bootstrap after initialization. Deliver versioned container images and controlled Alembic migrations; document backup, update and recovery procedures. Exact startup and migration orchestration remain to be designed.

### ARC-036 — Release channels

Publish container images through GHCR. Plan `nightly`, `alpha`, `beta`, `rc` and `stable` channels (DEV-018). Stable deployment should use a pinned version or digest where reproducibility matters. Beta and nightly builds are intended for testing, not automatic production upgrades. Define compatibility and migration notes with releases.

### ARC-037 — Server configuration

Expose important non-secret world settings through administration UI and configuration files to support infrastructure as code. Define validation, defaults, documented precedence and auditable changes. Keep secrets in appropriate deployment secret storage rather than ordinary game configuration exports. Distinguish settings requiring restart from safe live changes.

### ARC-038 — Privacy and independence

Self-hosting must not require central accounts, mandatory telemetry or hidden cloud dependencies. Optional anonymized error reports require explicit enablement and a clear description of collected data. LAN-only installations must be possible with external integrations disabled. External delivery, package downloads and optional SSO are explicit operator choices. Exact privacy retention and account deletion policies require later review.

## 9. Consistency, security and delivery quality

### ARC-039 — Concurrent actions

Use database transactions, targeted locks and version checks to prevent conflicting changes. Simultaneous purchases cannot allocate the same inventory item twice; concurrent device edits must not silently overwrite each other. Define conflict responses and retry behaviour in the API contract. Coordinate simulation and player mutations through the same authoritative state rules.

### ARC-040 — Atomic transactions

A hardware purchase validates funds and availability, reserves stock, debits the account, creates the order and schedules delivery as one atomic business operation with a durable task/outbox record. Failure leaves no partial purchase. Use idempotency keys or equivalent durable command identity for retries. Persist monetary quantities as integer minor units with explicit currency and precision (DM-001); use exact arithmetic and documented rounding, never binary floating point for settlement. External notifications occur after commit and cannot undo a purchase merely because delivery fails.

### ARC-041 — Cache strategy

Catalogs and technology views can be cached longer; rankings refresh periodically; live metrics use short-lived caches; topology projections invalidate when relevant state changes. PostgreSQL remains the source of truth for balances and transactions. Scope cache keys by world and authorization-sensitive context. Cache misses and complete cache loss must be recoverable without loss of committed progress.

### ARC-042 — Virtual terminal engine

Implement a command parser, device context, permission checks, command registry, simulation API and output formatter. Provide supported commands per fictional OS/vendor, tab completion, history, help, simple pipes/filters, multiple tabs and simulated SSH. Use bounded parsing and allowlisted handlers; never pass user text to the host shell. Outputs derive from the player's authorized view of simulated state, not a static response library or real network commands.

### ARC-043 — Virtual device web interfaces

Use reusable UI components and domain API contracts to present distinct consumer, prosumer, enterprise and controller-managed interfaces. Device capabilities determine whether GUI, CLI or API is available. Preserve the hardware-specific management restrictions in GD-001. A virtual web interface is an application view, not an arbitrary external web server or proxy. All interfaces share the same authoritative configuration state.

### ARC-044 — WebSocket communication

Subscribe only to relevant authorized channels: dashboard metrics, rack/device status, tickets, chat rooms and terminal output as appropriate. Recheck permissions after membership changes. Reconnect automatically and resynchronize authoritative snapshots after gaps. Apply limits, backpressure and bounded message sizes; coalesce disposable metric updates when needed. Losing the socket does not stop world simulation or lose durable tasks.

### ARC-045 — Application security

Enforce world/organization isolation, server-side validation, parameterized database access, XSS/CSRF defenses appropriate to authentication, SSRF protections, API and socket limits, secure secret storage, and dependency vulnerability scanning. Real webhook adapters require explicit destinations and safe outbound request policies, including redirect and address validation; private integrations require deliberate operator policy rather than implicit access. Do not execute arbitrary user code. Treat catalog and chat content as untrusted. These controls are real application requirements, separate from fictional security gameplay. Threat model and security review remain required before public deployment.

### ARC-046 — Test architecture

| Test category | Coverage |
|---|---|
| Unit | Domain rules and resource calculations |
| Integration | Database, workers and module boundaries |
| Simulation | Seeded scenarios and accelerated long-term evolution |
| API | Validation, authorization and retry contracts |
| End-to-end | Complete player actions and UI flows |
| Load | Tick duration, throughput, backlog and resource usage |
| Security | Isolation, abuse and unsafe inputs |
| Migration | Upgrade and restore compatibility |

Use controlled clocks and seeded random generators. Include restart, cache-loss, concurrent purchase, duplicate delivery, regional cascade and unauthorized-access scenarios. Run appropriate tests in CI. Capacity claims require measured results, not estimates alone.

### ARC-047 — Feature flags

Gate optional or experimental features per world, for example:

```yaml
features:
  multiplayer: true
  companies: true
  joint_ventures: true
  energy_market: false
  underwater_datacenters: false
  pvp: false
```

This is illustrative, not the MVP defaults. Validate dependencies between features and record changes. Disabling a feature with persistent data must have explicit semantics. Enforce flags on the server as well as the UI; flags are not authorization substitutes. PvP is excluded from the initial game.

### ARC-048 — Development environments

Use local development, CI, shared development, staging and production environments as needed. Separate configuration, credentials and databases. Use synthetic or appropriately sanitized data for non-production environments. Test release artifacts and migrations in staging before production deployment. Small self-hosted installations need not reproduce the full environment chain.

### ARC-049 — Extension architecture

Prepare optional modules for security/hacking gameplay, energy infrastructure, manufacturing, underwater datacenters and future technologies. Define stable integration boundaries around domain commands, events, catalogs and projections. Do not implement speculative features simply to populate extension points. Untrusted community packages remain data-only under ARC-009. The cooperative main game remains the baseline.

### ARC-050 — Versioned balancing profiles

Centralize and version prices, power profiles, wear/failure probabilities, delivery durations, NPC behaviour, start capital, research speed and economic multipliers. Operators can select or create validated profiles without modifying code. Audit changes and identify the active version in simulation diagnostics. Define whether changes affect existing contracts/tasks or only new actions; avoid retroactive economic changes without explicit rules. Use reproducible simulation tests to assess balancing changes before deployment.

### ARC-051 — Controlled world migration and clan transfers [Later]

Support opt-in migration between compatible worlds, including across consenting independent installations where trust and compatibility are established. Preserve immutable identities where safe, player profile, eligible achievements, skills and certifications. Private wealth, companies, hardware and contracts require explicit eligibility, ownership, consent and compatibility checks. Reassign or validate public IPs, ASNs and domains against target registries; rankings remain world-local. Group/clan transfers must account for shared ownership, dependencies and consent of affected partners.

Validate technology era, world rules, economy and content versions, cooldowns and destination capacity before committing. Never allow sandbox or speed-world wealth into the main economy. Use a durable, authenticated, replay-safe export/import protocol with migration IDs, source fencing, destination staging and reconciliation; do not activate both copies. Failed or uncertain transfers must remain recoverable without duplication or loss. No mandatory federation or automatic trust of independent servers. Exact protocol and policies remain future design work. MVP only preserves world boundaries and stable identities; no transfer endpoints or machinery are required.

## 10. Cross-cutting acceptance scenarios (proposed)

These checks translate the agreed architecture into initial verification targets; they are not a complete test specification.

- A committed hardware purchase survives API restart, worker restart and cache loss without duplicate charge or delivery.
- Two simultaneous purchases of the last available item result in at most one successful allocation.
- A player with access to one world/company cannot access another through REST, WebSockets, terminal or guessed object IDs.
- A correctly configured virtual command changes only simulated state; it cannot execute host commands or contact real virtual-address targets.
- A lost WebSocket connection is recoverable through resynchronization without changing simulation results.
- An invalid catalog or content package is rejected before activation, with clear diagnostic information.
- The same infrastructure state is visible through LiteBox, dashboard, permitted CLI and device GUI without contradictory editable copies.
- A regional failure produces correlated events and appropriate company-specific incident views rather than unrelated ticket floods.
- A small local instance can be installed without Kubernetes, external IAM or mandatory telemetry.
- English and German UI resources cover the same supported features; graphics settings and assistance modes do not alter game rules.
- A database restore and worker recovery preserve committed economic state and scheduled work; real server downtime does not create virtual SLA violations.

## 11. Remaining design work

The next specifications should define the concrete data model and API contracts: stable identifiers, world and company scoping, ownership, ledger invariants, catalog versions, event envelopes, task states, concurrency rules and authorization. UI/UX, development standards, threat modeling, deployment runbooks, MVP boundaries and release sequencing follow. The architecture deliberately does not freeze package versions, capacity targets, endpoint payloads, complete database DDL, exact worker coordination mechanisms or balancing values at this stage.

The initial implementation should prove a small end-to-end gameplay loop before expanding into the full architecture. Future features remain documented without becoming mandatory first-release dependencies.
