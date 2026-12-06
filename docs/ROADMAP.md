# Homelab Tycoon — Development Roadmap

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

**Version:** 1.0.0  
**Status:** Approved planning baseline; implementation pending  
**Target release:** v0.1.0 MVP

## Purpose and execution rules

This roadmap defines twenty implementation milestones for the initial playable release. Read it alongside `GAME_DESIGN.md`, `SIMULATION.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`, `API.md`, `UI_DESIGN.md`, `DEVELOPMENT.md`, `MVP.md`, and the repository-root `AGENTS.md`.

Each milestone is a vertical slice: implement its backend, API, applicable UI, translation keys, documentation, migrations and automated tests together. Do not postpone all frontend or security work until the end. Use the existing architecture rather than disposable prototypes. Preserve stable requirement IDs and record implementation and test evidence. Follow the DEV-030 acceptance gate before marking a milestone accepted. Codex may implement, test and commit locally; pushing, publishing and final acceptance remain under maintainer control. Do not claim tests or reviews that did not occur.

The sequence below is the agreed roadmap; the explicit dependency and acceptance checks are proposed operational elaborations for implementation. All milestones are initially planned, not completed. No calendar estimates are implied.

## Phase A — Foundation

### RM-001 — Project Bootstrap

**Dependencies:** None.

Create repository structure, Python/FastAPI backend, React/TypeScript frontend, PostgreSQL, Valkey, Docker Compose, CI pipeline, test environment, translation-key-only localization infrastructure and pinned development tooling with quality gates.

**Deliverable:** A runnable development environment with working backend and frontend.

**Acceptance:** Clean checkout can bootstrap and start; health checks and database initialization succeed; a minimal localized UI communicates with the API; automated lint, type and smoke tests run. Document commands and required configuration.

### RM-002 — Core Platform

**Dependencies:** RM-001.

Implement registration, login, account/player separation, roles, permissions, API tokens, world management, tenant isolation, audit logging and database migrations. Keep private player and organization scopes distinct; organization-specific workflows are expanded in RM-013.

Under REV-013, add independent platform and world enrollment policies, account-bound world invitations, application decisions, world administration, localized workflows, and migration and isolation tests.

**Deliverable:** Players can authenticate and join a world.

**Acceptance:** Authorized users can enter their worlds; unauthorized cross-world and cross-tenant access is rejected; migrations and audit records are verified.

### RM-003 — Simulation Engine

**Dependencies:** RM-002.

Implement simulation and technology clocks, event handling, background workers, scheduled tasks, persisted state and reproducible seeded events. Separate real time from game time and use durable, idempotent processing.

**Deliverable:** A persistent world evolves while players are offline.

**Acceptance:** Controlled time advancement triggers scheduled actions; restarting workers preserves state without duplicating effects; identical seeded test scenarios reproduce results.

## Phase B — Infrastructure

### RM-004 — Hardware & Technology Catalog

**Dependencies:** RM-003.

Implement versioned hardware and software catalogues, fictional manufacturers, component specifications, compatibility rules, technology release gates, prices, lifecycles, import and validation. Catalogues remain data-driven and existing instances retain their pinned definitions.

**Deliverable:** Initial era-appropriate hardware products are available.

**Acceptance:** Valid catalogue imports succeed; invalid definitions and incompatible components are rejected; future technology is unavailable before its release; existing instances survive catalogue updates.

### RM-005 — Economy Foundation

**Dependencies:** RM-002, RM-003.

Implement private and company wallets, virtual currency, transactions, balanced ledger entries, invoices, recurring payments and resource reservation primitives. Use integer minor units and transactional, idempotent settlement.

**Deliverable:** Players can own, spend and earn virtual money without duplicate transactions.

**Acceptance:** Concurrent and retried operations cannot duplicate funds or oversell exclusive resources; balances reconcile with ledger entries; financial access is tenant-scoped.

### RM-006 — Marketplace & Logistics

**Dependencies:** RM-004, RM-005.

Implement NPC merchants, purchase and sale listings, ordering, delivery schedules, shipping costs, tracking and inventory receipt. Provide the initial world-map delivery strip, approximate simulated route progress and arrival estimates for authorized shipments. Support new and used goods and preserve hardware identity and history.

**Deliverable:** Players can order and receive their first computer.

**Acceptance:** An authorized purchase debits funds once, generates a tracked shipment and transfers inventory once upon delivery; retries do not duplicate money or goods.

### RM-007 — Physical Infrastructure

**Dependencies:** RM-006.

Implement locations, rooms, racks, hardware assembly, component installation, ports, cables, power supply, device states, operating hours and wear. Provide inventory and accessible physical/rack interactions.

**Deliverable:** Players can build and power on their first homelab.

**Acceptance:** Compatible components can be assembled and connected; invalid placement and port occupancy are prevented; power and equipment state persist and affect operation.

### RM-008 — Network Engine

**Dependencies:** RM-007.

Implement Ethernet link states, IPv4/IPv6, VLANs, simplified STP, routing, DHCP, NAT, firewall rules, simplified OSPF and BGP, ping and traceroute, and centralized IP/ASN allocation. Respect era availability and scoped IPAM visibility. Allow private overlap only in distinct routing contexts.

**Deliverable:** Devices communicate within and across virtual sites.

**Acceptance:** Test reachability, segmentation, routing and failover; conflicting public allocations are rejected while valid hierarchical delegation is supported; diagnostics reflect simulated state rather than real network traffic.

### RM-009 — Operating Systems & Terminal

**Dependencies:** RM-007, RM-008.

Implement simulated OS installation, filesystem, users and permissions, software installation and updates, virtual SSH, command history, tab completion and localized manpages. Commands and capabilities depend on OS and technology era. Never invoke arbitrary host commands.

**Deliverable:** Players can administer a Linux-like virtual server through its terminal.

**Acceptance:** Installation and configuration persist; commands reflect actual simulated state and enforce permissions; terminal isolation tests confirm no host execution or unintended real network access.

### RM-010 — Services, Virtualization & Storage

**Dependencies:** RM-008, RM-009.

Implement web, mail, DNS, file, database and other MVP services; VMs, virtual networks, resource assignment and basic overcommitment; RAID, pools, volumes, snapshots and backups. Track resource consumption and service dependencies. Advanced HA, live migration and distributed storage are deferred.

**Deliverable:** The homelab provides functional virtual IT services.

**Acceptance:** Services respond through the virtual network; resource constraints and dependency failures affect them; VM and storage operations preserve integrity; backup and restore are tested.

Include basic virtual domain search, registration, renewal, expiry and DNS delegation; verify tenant isolation and that no real DNS changes occur.

## Phase C — Management

### RM-011 — LiteBox & LiteWatch

**Dependencies:** RM-008, RM-010.

Complete core inventory, racks, IPAM, topology, hardware history and capacity views in LiteBox. Implement LiteWatch availability checks, metrics, logs, alarms, basic vulnerability overview and patch status. Build on authoritative infrastructure data and distinguish observed state from actual world state.

**Deliverable:** Players can document and monitor their infrastructure centrally.

**Acceptance:** Inventory and topology reflect actual authorized resources; configured checks detect failures; alarms and metrics are scoped; monitoring does not reveal undiscovered infrastructure state.

Include basic status-page data and audience-filtered projections; finalize page management and visibility controls in RM-017. Test basic HTVE and patch status for authorized installations.

### RM-012 — LiteVault & LiteOps

**Dependencies:** RM-009, RM-011.

Implement simulated credentials, SSH keys, secret references and scoped access history; inventories, simple playbooks, variables, scheduling, execution logs, dry runs and idempotent actions. Keep simulated secrets separate from real platform credentials.

**Deliverable:** Recurring administration tasks can be automated.

**Acceptance:** A playbook applies supported changes, repeated execution reports no change where appropriate, dry runs do not mutate state, and secrets are not leaked in logs or unauthorized responses.

### RM-013 — Business & Customers

**Dependencies:** RM-005, RM-010, RM-011, RM-012.

Implement company formation, customer offers and contracts, service catalogue, SLA measurement, recurring billing, resource reservations, employee management, NPC customers and competition. Support applicable MVP business models and technology gates.

**Deliverable:** A homelab can become a revenue-generating IT company.

**Acceptance:** A player can form a company, offer a service, accept a feasible contract, reserve resources, deliver the service and receive payment without administrative intervention.

### Alpha checkpoint — after RM-013

Selected testers may be invited after maintainer approval and applicable security/operational checks. The core purchase-build-configure-operate-earn-reinvest loop should be available. Alpha is not the final MVP; outstanding failure, multiplayer, UX and release requirements remain visible. Gather feedback on usability and balancing.

## Phase D — Living World

### RM-014 — Failures & Service Management

**Dependencies:** RM-011, RM-013.

Implement component wear and failures, power outages, overheating, provider and network disruptions, software faults and simulated security vulnerabilities. Add automatic ticket creation, Service Desk, SLA timers, repair and recovery, and customer/economic impacts. Integrate with earlier monitoring and simulation primitives.

**Deliverable:** Reliable operation becomes an essential gameplay mechanic.

**Acceptance:** Reproducible failure scenarios affect dependent services, produce authorized alarms/tickets, update SLA and economic outcomes, and can be resolved through valid repair or configuration actions.

### RM-015 — Multiplayer & Cooperation

**Dependencies:** RM-013, RM-014.

Implement player trading, shared company administration, customer/provider relationships, company permissions, friends, chat, opt-in public profiles and basic rankings. Keep private data scoped. Clans, advanced equity structures and world migration remain deferred.

**Deliverable:** Players can cooperate in a functioning virtual IT economy.

**Acceptance:** Multiple players can trade and collaborate without double spending or unauthorized access; permission revocation is enforced; chat and profile visibility are respected.

### RM-016 — World Evolution & Events

**Dependencies:** RM-003, RM-004, RM-013, RM-014, RM-015.

Complete time-gated technology releases, dynamic prices, regional demand, local/global events, NPC evolution, The Daily Packet and achievements. Target at least 30 MVP achievements per MVP-027. News must reflect actual publishable simulated events.

**Deliverable:** A living world evolves without active players.

**Acceptance:** Seeded world evolution changes available technology and economic conditions; relevant events generate appropriately scoped news and achievement progress; restarts do not duplicate rewards.

## Phase E — Release

### RM-017 — User Experience & Accessibility

**Dependencies:** RM-001 through RM-016 for final integration.

Complete keyboard-only operation of core gameplay, customizable shortcuts and conflict detection, dashboards, responsive layouts, PWA, tutorials, contextual help, terminal manpages, English and German localization, and independently installable community language packs. Swabian is the first planned community pack (`swg`), with exact dialect wording developed separately. Complete Lite and Standard modes; immersive 3D is deferred.

**Deliverable:** Comfortable gameplay for beginners and experienced IT professionals.

**Acceptance:** Core end-to-end workflows work without a mouse and on small screens; shortcut conflicts are handled; missing translations fall back to English; a community pack can be added without source changes; no player-facing application prose is hardcoded (technical tokens and player content are exceptions).

Complete status-page management, all five visibility levels, external opt-in and revocation tests per MVP-028. Complete English/German and demonstrate independently installable packs; full Swabian translation is planned, not a release blocker.

### RM-018 — Balancing & Performance

**Dependencies:** RM-016, RM-017.

Tune hardware prices, operating costs, starting capital, revenue, failure probabilities, game speed, NPC economy and progression. Optimize database access, workers and event delivery. Run reproducible load tests against the provisional MVP-029 reference: 4 vCPU, 16 GB RAM, SSD; 50 concurrent players, 1,000 registered players, 10,000 devices, 5,000 VMs, five worlds, and simple API p95 below 250 ms.

**Deliverable:** A balanced and technically resilient world.

**Acceptance:** Report actual workload, configuration and measurements; validate economic progression and resource invariants; document discrepancies and obtain approval for any target changes. Targets are not measured results.

### RM-019 — Security & Release Hardening

**Dependencies:** RM-018.

Conduct final security review, tenant/world isolation checks, economic manipulation tests, terminal isolation checks, backup and restore exercises, upgrade and migration tests, container signing, SBOM generation and installation/administration documentation. Security remains continuous throughout earlier milestones.

**Deliverable:** Release candidate suitable for approved public and self-hosted testing.

**Acceptance:** Required security gates pass; clean install, upgrade and restore are demonstrated; no known critical defects remain; artifacts and their provenance are verifiable. Record unresolved risks explicitly.

### RM-020 — MVP Release

**Dependencies:** RM-001 through RM-019 accepted.

Review all MVP requirements and referenced decision IDs, execute complete end-to-end play tests, resolve critical defects, finalize documentation and prepare versioned container artifacts and GitHub release v0.1.0. Publishing requires explicit maintainer approval.

**Deliverable:** Homelab Tycoon v0.1.0.

**Acceptance:** MVP-030 is demonstrated without administrative intervention: account, world, order, delivery, assembly, network, OS, service, company, customer, payment, failure recovery, reinvestment, expansion and persistent return to play. DEV-030 acceptance gate and maintainer review are complete. No deferred feature may be reported as implemented.

## Post-MVP backlog

| Expansion | Scope |
| --- | --- |
| Immersive 3D | Navigable data centers and graphical infrastructure |
| Enterprise infrastructure | Advanced HA, live migration and distributed storage |
| Advanced economy | Holdings, joint ventures and acquisitions |
| Energy | Power generation, renewable energy and heat recovery |
| Crypto | Fictional virtual mining and trading; no real cryptocurrency |
| External integrations | AWX, Ansible, OpenTofu/Terraform, SDKs and broader integrations |
| World migration | ARC-051: controlled transfers between compatible worlds and clan/group transfers |
| Education | GD-061: classroom worlds, scenarios, assessments and optional learning-platform integrations |

Release numbers, ordering and detailed implementation scope for these expansions remain open. World migration must not permit asset duplication or transfers of sandbox/speed-world wealth into the main economy. Education uses the shared simulation engine with additional permissions and assessment functionality.

## Progress and handoff

Track milestone status as Planned, In Progress, Blocked, Ready for Review or Accepted. Record requirement IDs, changed components, actual test results, open defects, limitations and the next milestone in repository documentation. No milestone is accepted merely because its code exists.

Before implementation, verify maintainer adoption of SPECIFICATION.md, REQUIREMENTS.md and PROGRESS.md and the reconciled GD-061/ARC-051 baseline. Start RM-001 only when assigned by the maintainer. The roadmap does not authorize implementation, publishing or remote Git changes by itself.
