# Homelab Tycoon — API Design

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

**Version:** 1.0.0  
**Status:** Approved design decisions; endpoint names and payloads are illustrative, not frozen contracts.  
**Related documents:** `GAME_DESIGN.md`, `SIMULATION.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`.

## Purpose and delivery scope

The API is the common interface for the game UI, `htctl`, automation and future external integrations. The simulation remains authoritative. All operations apply to fictional infrastructure and currency unless explicitly identified as platform administration or external integration.

- **Core API:** required for the implemented gameplay loop.
- **Extended API:** advanced management and automation.
- **Integration API:** external applications and community tools.

These categories describe intent, not an MVP commitment to every endpoint. The MVP and roadmap will determine delivery order. All paths below are relative to `/api/v1` unless otherwise stated. World and owner context may be omitted in abbreviated examples; it must always be resolved and authorized by the server.

## 1. Foundations

### API-001 — API principles

Use REST with JSON, versioned under `/api/v1`, documented by OpenAPI. WebSockets provide real-time updates. UI, CLI and automation share domain logic, authorization and simulation rules. No client may directly mutate authoritative simulation state.

### API-002 — API areas

Separate Player API (game actions and infrastructure), Public API (opt-in profiles, status pages and leaderboards), and Administration API (platform and world operations). Administrative privileges are separate from in-game administrator privileges. Public representations must be explicitly filtered.

### API-003 — World and company context

Resolve world, player and ownership context explicitly. Example: `GET /api/v1/worlds/{world_id}/companies/{company_id}/devices`. Private player assets must also be supported. A supplied identifier does not grant access. Validate world membership, ownership, delegated rights and resource relationships on every request.

RM-002 world enrollment uses session-authenticated, world-scoped invitation redemption and membership application endpoints. Session-authenticated mutations require CSRF protection. World-specific administration endpoints enforce the world administrator assignment or platform administrator role. Platform registration is independent. See REV-013 and [Core Platform operations](CORE_PLATFORM.md) for the concrete API.

### API-004 — Responses and errors

Use appropriate HTTP status codes and a consistent machine-readable error envelope. Clients must not depend on localized message text for control flow.

```json
{
  "error": {
    "code": "HARDWARE_INCOMPATIBLE",
    "message_key": "errors.hardware_incompatible",
    "message_params": {"required_socket": "NC-400", "actual_socket": "NC-200"},
    "details": {"required_socket": "NC-400", "actual_socket": "NC-200"},
    "request_id": "req-008421"
  }
}
```

Stable codes drive program logic. Resolve message_key with named message_params at the presentation boundary using DEV-022; optional human-readable fallback must come from the canonical English translation resource, never hardcoded prose. Details remain structured and must not disclose secrets.

### API-005 — Asynchronous game actions

Long operations return HTTP `202 Accepted` and a task reference rather than blocking a request. Example: `POST /devices/{device_id}/actions/install-os`.

```json
{"task_id":"tsk-000482","status":"queued","estimated_duration_seconds":180}
```

Expose progress via task polling and authorized WebSocket subscriptions. Estimates are not guarantees; simulation timing remains authoritative.

### API-006 — API permissions

Support granular scopes such as `hardware:read`, `hardware:write`, `network:read`, `network:write`, `economy:read`, `economy:trade`, `tickets:write`, and `automation:execute`. Scopes restrict rather than replace ownership, company, location and resource authorization. Apply least privilege to tokens and service accounts.

### API-007 — Abuse prevention

Use configurable rate limits by operation risk and identity. Ordinary reads can have generous limits; configuration writes moderate limits; financial transactions and authentication attempts stricter limits. Cache public status responses where appropriate. Apply equivalent rules to GUI, CLI and automation. Official Python and TypeScript SDKs generated from OpenAPI are a future integration goal.

## 2. Client operations and integrations

### API-008 — Queries

Support filtering, sorting, search and pagination for large collections. Example: `GET /worlds/{world_id}/devices?type=switch&status=online&limit=50`. Common filters include `type`, `status`, `location_id`, `company_id`, `tags`, `search`, `sort`, `limit`, and `cursor`. Filter unauthorized resources before pagination; use stable ordering and bounded page sizes.

### API-009 — Idempotency

Desired-state operations should report `changed: false` when the requested state already exists. Purchases, financial transactions and other non-repeatable actions require idempotency protection against retries. An identical retry must not charge twice; a conflicting payload using the same key must be rejected.

### API-010 — Dry run and validation

Allow validation and change previews before execution, e.g. `htctl automation run network-update --dry-run`. Report planned changes, unchanged objects and validation failures individually. Dry runs must not mutate infrastructure, reserve resources or charge game currency. Revalidate at execution time because world state may have changed.

### API-011 — Bulk operations

Support bulk updates, switchport configuration, VM creation, monitoring enrollment and backups. Enforce per-object permissions and resource limits; provide individual results and explicit partial failure semantics. Do not silently imply that an entire batch is atomic.

### API-012 — WebSocket subscriptions

Support scoped subscriptions such as `world.events`, `company.metrics`, `device.status`, `network.links`, `tickets.updated`, `tasks.progress`, `market.updates`, `chat.messages`, and `economy.transactions`. Authorize subscriptions and deliveries; revoke access when permissions change. Clients must be able to refresh authoritative state after disconnects.

### API-013 — Outbound webhooks

Allow selected events to be delivered to registered external endpoints. Provide signed payloads, bounded retries, delivery logs and protection against server-side request forgery (SSRF), including private and platform-internal destinations. Discord, Telegram and ntfy are examples of notification integrations; actual availability follows the roadmap.

### API-014 — Service accounts

Companies may create scoped automation identities, e.g. `svc-awx`, `svc-monitoring`, `svc-backup`, `svc-itsm`, and `svc-dashboard`. Each has independent credentials, revocation and audit history. These are platform API identities, not simulated operating-system accounts or LiteVault game secrets.

### API-015 — Task management

| Method | Path | Purpose |
|---|---|---|
| GET | `/tasks` | List tasks |
| GET | `/tasks/{id}` | Task status and progress |
| POST | `/tasks/{id}/cancel` | Cancel |
| POST | `/tasks/{id}/pause` | Pause |
| POST | `/tasks/{id}/resume` | Resume |
| POST | `/tasks/{id}/retry` | Retry |

Expose supported actions per task; cancellation and retries must respect irreversible changes and idempotency.

### API-016 — Configuration management

Expose running and startup configuration where supported, validation, diffs, save and restoration of previous versions. Respect device capabilities, version conflicts and audit history. This also supports future external configuration backup tools.

### API-017 — Resource queries

Provide common capacity and utilization views for CPU, RAM, storage, bandwidth, power and rack space. Distinguish physical, allocated, reserved and used resources; state units and supported overcommit semantics.

```json
{"resource":"ram","unit":"GiB","physical":128,"allocated":192,"reserved":32,"used":87,"overcommit_ratio":1.5}
```

### API-018 — Metrics and external monitoring

REST exposes current metrics, time-series queries expose history, WebSockets deliver live updates, and optional Prometheus exporters and CSV/JSON exports enable external analysis. Virtual infrastructure metrics must remain separate from real platform telemetry and be tenant-scoped.

### API-019 — Import and export

Support selected inventory, network configuration, playbook, dashboard, blueprint, IPAM and financial report exports. Validate supported imports before applying them. Importing a blueprint is not a grant of hardware, money, licenses or ownership. Enforce compatibility, permissions and resource constraints.

### API-020 — Extended integrations (future)

Plan official Ansible/AWX, Terraform/OpenTofu, Grafana, Prometheus, Moodle, Home Assistant, `htctl` and Python SDK integrations. These are optional future deliverables, not requirements for the initial MVP. External execution remains separate from simulated device execution.

## 3. Infrastructure and Lite Suite

### API-021 — Hardware and inventory

| Method | Path | Purpose |
|---|---|---|
| GET | `/catalog/hardware` | Hardware catalog |
| GET | `/inventory` | Owned inventory |
| POST | `/hardware/compatibility` | Validate compatibility |
| POST | `/devices` | Assemble device |
| POST | `/devices/{id}/components` | Install component |
| POST | `/devices/{id}/power` | Change power state |
| GET | `/devices/{id}/history` | Authorized hardware history |

Use the canonical hardware instances and catalog revisions defined in the data model. Check ownership, availability and compatibility for mutations.

### API-022 — LiteBox

Expose `/litebox/sites`, `/litebox/racks`, `/litebox/devices`, `/litebox/interfaces`, `/litebox/cables`, `/litebox/prefixes`, `/litebox/ip-addresses`, `/litebox/vlans`, `/litebox/vrfs`, and `/litebox/asns`. The centralized world IPAM registry has scoped views and hierarchical delegations; players do not receive unrestricted access to other tenants' assignments. LiteBox uses canonical domain records rather than duplicating hardware or network state.

### API-023 — LiteWatch

Expose monitoring targets and intervals, current and historic metrics, alerts, escalations, logs, fictional HTVE vulnerabilities, patch status, maintenance windows and public status pages. Monitoring visibility is limited to discovered or authorized information, not hidden simulation truth.

Status-page management uses authorized player endpoints; viewing uses the audience-specific projection in DM-046/UI-041. Only explicitly external-public pages use unauthenticated public routes when enabled. Apply per-page and per-service authorization, revocation and cache isolation. Basic MVP scope is specified in MVP-028.

### API-024 — LiteVault

Expose tightly restricted management of simulated credentials and reference-based access for automation.

```yaml
credentials:
  username: admin
  password_ref: litevault://network/core-switch
```

Do not return secrets in ordinary lists or logs. Explicit retrieval requires appropriate authorization. Simulated credentials must remain separate from real platform secrets.

### API-025 — LiteOps

Expose `/liteops/playbooks`, `/liteops/inventories`, `/liteops/schedules`, `/liteops/triggers`, `/liteops/executions`, `/liteops/templates`, and `/liteops/workflows`. Respect playbook versions, dynamic inventory permissions, task status and per-target results. The engine executes supported simulated actions only.

### API-026 — Service discovery

Expose world capabilities so clients can adapt to technology eras and enabled features. Example response (illustrative, not a technology availability rule):

```json
{
  "world":"main", "api_version":"1.0", "technology_year":2012,
  "features": {
    "litebox":true,"litewatch":true,"litevault":true,"liteops":true,
    "cryptocurrency":true,"underwater_datacenters":false,
    "education_mode":false,"pvp":false
  }
}
```

Feature discovery does not grant permission or bypass technology prerequisites. Domain modules remain the source of truth.

## 4. Economy, providers and cooperation

### API-027 — Economy

Expose `/economy/wallets`, `/economy/transactions`, `/economy/invoices`, `/economy/transfers`, `/economy/loans`, `/economy/forecast`, `/economy/currencies`, and `/economy/exchange-rates`. Use server-calculated fictional monetary values and the authoritative ledger. Private and company wallets remain distinct.

### API-028 — Marketplace

Expose `/marketplace/listings`, `/marketplace/requests`, `/marketplace/auctions`, `/marketplace/orders`, `/marketplace/shipments`, and `/marketplace/escrow`. Share trade lifecycle primitives across hardware, software licenses, playbooks and services while enforcing item-specific transfer rules. Reserve funds and resources consistently; no duplication through retries.

### API-029 — Companies and cooperation

Support company formation and management, shareholders, stakes, employees and permissions, joint ventures, partnerships, acquisitions, acquisition commission voting, departments and cost centers. Enforce governance and ownership rules, including the prohibition on cyclic company ownership.

### API-030 — Contracts and SLA

Expose `/contracts`, `/contracts/offers`, `/contracts/tenders`, `/contracts/sla-templates`, `/contracts/reservations`, and `/contracts/performance`. Support player-to-player negotiation, accepted terms, resource reservations and SLA KPIs. Existing contracts retain their agreed terms when new offers change.

### API-031 — Virtual provider APIs (future)

Allow players to expose standardized service interfaces to their customers, implemented by the shared game engine rather than player-written server code. Example cloud service interface:

```http
POST /provider/v1/instances
GET  /provider/v1/instances
POST /provider/v1/instances/{id}/start
POST /provider/v1/instances/{id}/stop
GET  /provider/v1/usage
```

DNS and storage providers can offer corresponding zone, record, volume and bucket APIs. Bind all calls to a specific provider, customer, contract and authorized resources. Future external OpenTofu and Ansible integrations can use these virtual services; no real infrastructure is provisioned implicitly.

### API-032 — Developer portal (future)

Provide interactive API documentation, token management, permission views, usage statistics, webhook delivery logs, Python/Bash/TypeScript examples and sandbox testing. Enable community tools and customer portals without exposing other tenants or granting additional privileges.

## 5. Specialized gameplay interfaces

### API-033 — Network management

Expose `/network/interfaces`, `/network/routing`, `/network/bgp`, `/network/firewall`, `/network/wlan`, `/network/diagnostics`, and `/network/peering`. Distinguish documented inventory and active configuration without creating competing authoritative records. Diagnostics operate on the simulated network, never arbitrary real targets.

### API-034 — DNS and domains

Expose `/dns/zones`, `/dns/records`, `/dns/resolve`, `/domains/search`, `/domains/register`, `/domains/transfer`, and `/domains/renew`. Operate on the fictional world registry and resolver with scoped access, delegation and renewal rules. No real domain registrations or DNS changes are performed.

### API-035 — Virtualization and storage

Provide interfaces for hypervisors, clusters, VMs, containers, snapshots, templates, migration, storage pools, volumes, object storage, backup and restore. Validate resource availability, technology prerequisites and installed software capabilities.

### API-036 — ITSM

Expose `/itsm/tickets`, `/itsm/incidents`, `/itsm/major-incidents`, `/itsm/changes`, `/itsm/problems`, `/itsm/knowledge-base`, and `/itsm/kpis`. Correlated failures share a central incident identity; player-specific views and display names preserve tenant isolation. Support assignments, comments, resolution and SLA information according to access rights.

### API-037 — External ticket integration (future)

Optional Jira, Zammad, GLPI, GitHub Issues and generic webhook integrations can synchronize selected virtual tickets or incidents. Clearly identify game-generated events, prevent unwanted production alerts and avoid synchronization loops. External destinations and credentials must be explicitly configured.

### API-038 — Virtual metadata service (future)

Expose simulated instance ID, hostname, network addresses, availability zone, assigned resources, cloud-init configuration and custom tags to authorized virtual instances or customers. Future rudimentary cloud-init simulation may consume these data. Never forward requests to real cloud metadata endpoints.

## 6. Community, worlds and administration

### API-039 — Community

Support profiles, friends, clans, company groups, chat channels, direct messages, invitations, memberships, blocking, reporting and shared infrastructure views. Public visibility is opt-in and limited to explicitly approved fields.

### API-040 — Achievements and statistics

Expose `/achievements`, `/achievements/progress`, `/statistics/player`, `/statistics/company`, `/leaderboards`, and `/seasons`. Do not reveal hidden achievement details before unlock. Apply world and season boundaries to rankings.

### API-041 — World management

Expose available worlds, technology era, simulation speed, difficulty, population, rules, maintenance and capabilities. Reserve `/world-transfers` for future controlled migration (see ARC-051). This does not authorize implementation of transfers in the MVP or economic transfers from sandbox or speed worlds into the main world.

RM-003 exposes the committed simulation clock to authorized players and exposes diagnostics and maintenance controls to world administrators. World creation accepts an optional `start_year` between 1900 and 2200 and defaults to 2000. It sets initial release eligibility in the creation transaction. The clock exposes the current era and highest reached release year. A versioned pace change applies prospectively and records the previous and new rates in the administrator audit log. See [Simulation Engine](SIMULATION_ENGINE.md#technology-pace-and-eligibility-rev-014).

### API-042 — Education API (future)

Expose `/education/classes`, `/education/scenarios`, `/education/assignments`, `/education/assessments`, `/education/progress`, and `/education/checkpoints`. Teachers may manage only assigned learning environments. Education worlds use the same simulation with additional scenarios, assessment and reset controls (see GD-061).

### API-043 — Administration API

Provide privileged interfaces for world and user management, moderation, simulation control, maintenance, backups, balancing, content packs and platform diagnostics. Audit all administrative changes to world state. Separate operator privileges from ordinary in-game privileges.

## 7. Reliability and lifecycle

### API-044 — Concurrency and conflicts

Use version checks and optimistic locking to prevent silent overwrites by concurrent administrators. Example conflict response:

```json
{"error":{"code":"CONFIG_VERSION_CONFLICT","expected_version":12,"current_version":13}}
```

A client can fetch the current configuration, compare and deliberately retry. Exclusive reservations and financial operations additionally require transactional consistency.

### API-045 — Versioning

Allow backward-compatible extensions within a major version; introduce a new major version for incompatible contracts. Document deprecations, migration paths and transition periods. Do not silently change existing response semantics or event meanings.

### API-046 — Events

Use a common versioned event envelope for internal automation, WebSockets and webhooks, with unique event identity, world and resource references, severity, timestamps (real and simulation where relevant), correlation information and payload. External consumers receive only authorized projections.

```json
{
  "event_type":"device.power_supply.failed", "event_version":1,
  "event_id":"evt-000842", "world_id":"main", "resource_id":"DEV-000142",
  "severity":"critical", "data":{"component":"PSU-02","redundancy_lost":true}
}
```

The example is abbreviated. Durable event delivery and replay behavior must follow the architecture; consumers should tolerate duplicate deliveries.

### API-047 — Observability

Monitor response latency, error rates, request counts, WebSocket connections, queues, rate-limit violations and request/correlation IDs. Players see their own API usage; operators see platform-wide telemetry. Avoid leaking secrets or private tenant data through diagnostics.

### API-048 — Integration sandbox (future)

Provide resettable test environments for clients, providers and automation modules. Sandbox resources, achievements with economic benefit and money must not be transferable into productive worlds. Sandbox permissions do not authorize actions in production worlds.

### API-049 — API testing

Require automated OpenAPI contract, authentication, authorization, tenant isolation, idempotency, concurrent transaction, WebSocket, webhook, backward compatibility and load tests as applicable to implemented capabilities. Add regression tests for all discovered cross-tenant access issues.

### API-050 — API first

The GUI consumes the same supported domain operations as external clients. No hidden GUI-only gameplay privileges or bypasses. UI convenience endpoints may aggregate data, but must enforce the same authorization and domain rules. The backend remains independent of frontend implementation.

## 8. Deferred cross-document amendments

The following decisions were agreed during API planning. They are referenced here so they are not lost; their full specifications belong in the original documents and will be consolidated after the remaining design phases.

| Decision | Target | Status |
|---|---|---|
| ARC-051 — World Migration | `ARCHITECTURE.md` | Approved future feature; final cross-document review pending |
| GD-061 — Education Mode | `GAME_DESIGN.md` | Approved future feature; final cross-document review pending |

**ARC-051:** Support individual and coordinated clan/company migration between compatible worlds. Validate technology era, cooldowns, assets, shared ownership and contracts; reassign or validate public IPs, ASNs and domains. Preserve eligible progress and assets without duplication; do not carry ranking positions or permit economic transfers from incompatible worlds. Use a controlled migration workflow that prevents both source and destination assets from being usable simultaneously. Finalize identity mapping, recovery and multi-server trust boundaries during later design.

**GD-061:** Support closed learning worlds, teacher-managed classes, scenarios, fault injection, checkpoints, individual/group assignments, KPI-based assessment, progress tracking and shared teaching packs. Future Moodle integration is optional. Reuse the simulation engine; keep educational roles and reset privileges confined to authorized learning environments.

Neither amendment expands the MVP automatically. Existing documents are not modified by this file.

## 9. Proposed implementation acceptance checks

These checks clarify the agreed rules; they do not prescribe additional MVP features. Apply them when the relevant capabilities are implemented.

1. A player cannot read or change another company's private devices by guessing an identifier.
2. A public status page never discloses internal addresses, private tickets or simulated credentials.
3. Retrying a purchase with the same idempotency key cannot debit the wallet twice.
4. A dry run changes neither inventory nor the ledger.
5. A stale configuration update produces an explicit conflict rather than overwriting a newer version.
6. A revoked token loses access to both REST and WebSocket data.
7. Bulk operations report per-object failures without hiding successful changes.
8. An imported blueprint cannot create free assets or bypass ownership checks.
9. A webhook cannot access internal real platform services; deliveries are signed and retries bounded.
10. A virtual diagnostic or metadata query cannot become a real network request.
11. API and GUI game actions are subject to identical domain validation and accounting.
12. Sandbox and future world-transfer flows cannot duplicate assets or contaminate the main economy.

## Decision register

API-001 through API-050 are approved design decisions. Exact endpoint naming, schemas, task state machines, security parameters and release scope remain subject to implementation design and the final documentation consistency review. No existing Git repository files are changed by this document alone.

World creation, lifecycle changes and simulation clock controls return the versioned HTTP 503 `SERVICE_UNAVAILABLE` envelope when PostgreSQL contention or incomplete publisher evidence prevents a reconciled boundary. A control using a remote time source requires that source to acknowledge this request with a fresh observation. The failed transaction preserves the previous version and audit history. Retry after the publisher or database recovers.
