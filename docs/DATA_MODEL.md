# Homelab Tycoon — Data Model Specification

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

Version: 1.0.0 | Status: Approved logical design; physical schema pending

This document consolidates DM-001 through DM-050. It complements [Game Design](GAME_DESIGN.md), [Simulation](SIMULATION.md), and [Architecture](ARCHITECTURE.md). It describes logical entities and invariants, not a requirement to implement every feature in the MVP. Entity names are illustrative; SQL tables, indexes, precise field types and migration ordering remain to be designed.

## Identity, ownership and hardware

### DM-001 — Data conventions
Use immutable UUIDs for internal identities, human-readable references for operational objects, UTC timestamps, and separate real, simulation and technology clocks. Monetary values use integer minor units with an explicit currency and precision. Mutable objects support version checks. World-scoped records carry a world identity.

The simulation publisher journal holds integer microsecond ranges per registered session. Its applied cursor and operational total commit together. Each journal records which remote observation request the publisher read before sampling. The journal and world clocks survive process replacement.

REV-014 stores the world technology era as an exact rational pace anchor
plus elapsed operational microseconds at the current rate. Persist reached
release eligibility independently of administrative starting-era corrections.

### DM-002 — Core entities
Account represents platform identity; Player represents participation in one world. A player may own private assets and participate in multiple organizations. Companies have independent wallets, locations, infrastructure and contracts. Membership and ownership are separate relationships.

Under REV-013, a platform account keeps one immutable platform UUID. The unique world/account pair identifies participation and has its own player UUID. Invitations and applications bind an account and a world through foreign keys. Enrollment decisions never transfer or reassign player identities.

```mermaid
erDiagram
    ACCOUNT ||--o{ PLAYER : participates
    WORLD ||--o{ PLAYER : contains
    PLAYER ||--o{ MEMBERSHIP : holds
    COMPANY ||--o{ MEMBERSHIP : includes
    WORLD ||--o{ COMPANY : contains
    OWNER ||--o{ WALLET : controls
    OWNER ||--o{ LOCATION : owns
    LOCATION ||--o{ DEVICE : contains
```

Owner is a logical abstraction covering player and company ownership, not a prescribed SQL inheritance strategy.

### DM-003 — Identifiers
Readable references are unique within their world and namespace. Examples: PLR-000001, ORG-000001, LOC-000001, DEV-000001, CMP-000001, INC-000001, ORD-000001, CTR-000001, TXN-000001, CHG-000001, REQ-000001 and HTVE-2005-0001. References do not replace UUID foreign keys. Renaming a player or company does not change underlying identity.

### DM-004 — Ownership
A shared ownership model covers hardware, locations, licenses, address allocations, domains, contracts and wallets. Ownership changes are authorized, transactional and historically traceable. Ownership does not automatically grant unrelated platform permissions.

### DM-005 — Catalog versus instances
Separate versioned product definitions from individual assets. Catalog records hold manufacturer, model, specifications and list price; instances hold immutable serial number, purchased catalog revision, owner, acquisition price, condition, operating hours, firmware and warranty. Catalog edits must not retroactively alter installed hardware specifications. Preserve asset history across resale.

### DM-006 — Hardware hierarchy
Location → Building → Room → optional Rack → Device/Chassis → Components. Support standalone devices, nested blade systems, boards, CPUs (including slot-based architectures), RAM, storage, NICs and PSUs. Track containment and capacity without requiring a rack for every device.

### DM-007 — Ports and connections
Physical ports are identifiable objects: network, power, storage, management, internal expansion and optical patching. Connections reference endpoints, cable type, length, negotiated capability and state. LiteBox, simulation and 3D views share this model. Enforce endpoint compatibility and occupancy.

### DM-008 — Inventory and logistics
Represent ordered, in transit, in stock, reserved, installed, under repair, listed for sale, retired and recycled states. Warehouses and spare-parts inventories have locations. State transitions must prevent conflicting possession or installation.

### DM-009 — Asset history
Record manufacture, acquisition, installation, repair, refurbishment, upgrades, ownership transfers and retirement. Retain serial identity through resale. Sellers may disclose different levels of history, subject to privacy rules. Detect reacquisition for the achievement “Welcome Home, Old Friend”. Internal history remains authoritative even when public disclosure is limited.

### DM-010 — Compatibility rules
Use structured specifications and tags, required capabilities, supported interfaces, capacity limits, exclusions and adapters. Return compatible, limited or incompatible with explanations. Keep interface families and relevant form factors, avoiding unnecessary generational detail. Catalog rules are validated and versioned.

## Networks and naming

### DM-011 — Network objects
Separate physical interfaces and links from logical interfaces, VLANs, VRFs, prefixes, addresses, routing instances, autonomous systems and firewall rules. Logical interfaces may exist independently of physical ports. Represent relevant relationships rather than individual network packets.

### DM-012 — Central IPAM with tenant isolation
LiteBox maintains one authoritative address registry per world. Model public IPv4/IPv6 allocations, AS numbers, hierarchical prefix delegation, subnetting, reservations and assignments. Public allocations must not conflict; valid parent-child delegation is allowed. Private address reuse is allowed across distinct routing contexts. Validate conflicts inside the relevant context. Support free-subnet discovery, utilization and virtual WHOIS/RDAP views.

World administrators and virtual registries can manage their authorized global scope. ISPs see their allocations and customer delegations, but not automatically customer internal addressing. Companies and private players see their own authorized ranges; MSPs require explicit delegation. Enforce access on the backend, not merely in UI filters.

### DM-013 — Internet circuits and routes
Model provider, circuit, physical fiber route, route segment, shared risk link group (SRLG), peering agreement and transit contract separately. Multiple circuits may traverse the same segment or risk group. Physical failures propagate to dependent circuits.

### DM-014 — Wireless
Model access points, controllers, SSIDs, security profiles, bands, channels, simplified coverage areas, client associations and VLAN mappings. Avoid detailed radio propagation physics.

### DM-015 — Configuration versions
Maintain device configuration revisions with actor, timestamp, change description and previous revision. Support comparison, export and restore where applicable. Distinguish running and startup configurations for devices that support them; unsaved changes can be lost on reboot. GUI and CLI modify the same authoritative configuration.

## Systems, storage and DNS

### DM-016 — Software catalog and installations
Model software product, release, installation, dependency, license, license assignment, vulnerability (HTVE) and patch. Installed versions reference catalog releases. LiteWatch correlates exposure with actual installed software and firmware. Respect technology-era availability and compatibility.

### DM-017 — Virtual filesystems
Represent virtual disk, partition, filesystem, directory, file and symbolic link, including ownership, permissions and simulated capacity usage. Store only gameplay-relevant contents and metadata. No real disk allocation proportional to virtual capacity; no access to the host filesystem.

### DM-018 — Virtualization
Model hypervisor, cluster, VM, container, resource pool, virtual disk, virtual NIC, virtual switch, snapshot and template. Distinguish physical capacity, allocated capacity, reservations and actual consumption. Overcommitment is supported; exclusive reservations remain enforceable.

### DM-019 — Storage
Physical drives form RAID groups or storage pools; logical storage exposes volumes, LUNs, shares or object buckets. Common abstractions cover local storage, NAS, SAN and distributed storage. Track capacity, redundancy, health, performance and rebuild state; support backup relationships separately from RAID.

### DM-020 — Domain and DNS registry
Model TLD registry, registrar, domain, registration, DNS zone, records, nameservers and simulated DNSSEC keys. Registration, DNS hosting and application hosting are independent. Central registry and tenant-scoped management do not imply centralized DNS resolution. Simulate delegation, reachability and TTL-based caching. Domain and AS registry access follows the same scope principles as IPAM.

## Economy and organizations

### DM-021 — Wallets and ledger
Represent wallet, transaction, ledger entry, invoice, loan, investment, recurring payment and financial report. Private and company wallets remain separate; multiple wallets are possible. Use balanced ledger postings with atomic transactions and immutable financial history. The UI presents simplified income and expenses, without tax simulation.

### DM-022 — Marketplace
Represent listing, purchase request, bid, order, shipment, warranty, return and escrow. Reserve player-to-player payment until successful transfer; handle cancellation and refund consistently. Prevent double sales and duplicate settlement.

### DM-023 — Customers and contracts
Customers may purchase services from multiple providers. Contracts reference parties, service, prices, term, cancellation rules, billing periods, reserved resources and SLA terms. Preserve the agreed terms independently from later tariff changes. Model contract revisions when terms are renegotiated.

### DM-024 — Resource reservations
Reserve rack units, physical devices, compute, RAM, storage capacity/performance, bandwidth or circuits, electrical capacity and floor area. Reservations identify owner, beneficiary, time interval, quantity and exclusivity. Exclusive capacity remains reserved even when unused. Prevent conflicting reservations and account for guaranteed capacity before best-effort allocations.

### DM-025 — Companies and participation
A player may own or participate in multiple companies and joint ventures while retaining private assets. Support company-to-company holdings, separate wallets, contracts, employees and infrastructure. Prohibit circular ownership. Acquisitions preserve obligations and require the approved review process. Optional departments and cost centers support profitability analysis; they are not mandatory for small players.

### DM-026 — Currency and simulated cryptocurrency
Start with one fictional world currency; avoid regional foreign-exchange complexity. Prepare monetary fields and wallets for multiple currencies and explicit precision. Later technology eras may introduce fictional cryptocurrencies, exchange rates, wallets, mining, pools, ASIC/GPU resources and mining hosting. Mining and exchange prices are entirely simulated, with no real crypto, blockchain, payment or redemption integration. Cryptocurrency is not an MVP requirement.

## Operations and automation

### DM-027 — ITSM
Model ticket, incident, major incident, problem, change, comment, assignment, resolution and SLA timer. Correlate related failures to a shared incident identity while retaining tenant-specific impact, responsibilities and SLA evaluation. Display readable references augmented with player/company names; immutable IDs remain authoritative. Store resolution completeness and reopening information for KPIs.

### DM-028 — LiteWatch
Model monitor, check, metric, alert rule, alert, log entry, maintenance window, notification channel and escalation policy. Separate ground-truth simulation state from observations available to players. Monitoring entitlements and configured checks determine what is visible. Include vulnerability and patch correlations through DM-016.

### DM-029 — LiteOps automation
Model versioned playbooks, variables, tasks, inventories, schedules, triggers, executions, task results and execution logs. Runs reference a specific revision and authorized target scope. Support history and restoration of earlier definitions. Automation operates only on simulated resources.

### DM-030 — Workforce
NPC employees have skills, experience, certifications, salary, working hours, permissions and task assignments. Experience can improve through work and training. Keep HR mechanics lightweight. Assignment and task history support operational evaluation.

### DM-031 — LiteVault
Model simulated device credentials, SSH keys, API tokens, service accounts, organizational vaults, access grants and rotation policies. Playbooks reference authorized secret objects rather than embedding secrets. Keep virtual credentials strictly separate from real platform credentials and external integration secrets. Never treat virtual secrets as real authentication material.

### DM-032 — Virtual identity
Model local users/groups, simulated directories and LDAP, service accounts, roles, central authentication and later federation/SSO. Separate this identity domain from actual platform accounts. Virtual identities cannot grant real application or host privileges.

### DM-033 — Virtual PKI
Model certificate authority, certificate, trust store, request, revocation and renewal policy. Support private and public virtual CAs, provider-issued certificates and later simulated ACME. LiteWatch detects expiration. No real certificate issuance is required for virtual services.

### DM-034 — Dependencies
Use shared typed relationships such as requires, powered_by, connected_to, hosted_on, authenticated_by, protected_by, replicated_to and backed_up_to. Simulation, LiteBox, LiteWatch and SPOF analysis consume the same authoritative topology. Support multiple dependencies and redundancy groups rather than assuming every edge is individually mandatory. Handle dependency cycles safely.

### DM-035 — Tags
Provide scoped tags for relevant resources (e.g. production, customer-a, critical, linux, backup-required). Use them for filters, dynamic inventories, monitoring rules, workflows and dashboards. Tags are not substitutes for permissions or typed compatibility properties.

## Physical infrastructure and world state

### DM-036 — Energy infrastructure
Model power source, circuit, PDU, UPS, generator, energy storage, fuel storage, meter and energy contract. Support hierarchy from home connections to datacenter and later power generation. Track capacities, connections, availability and consumption; connect to SIM power calculations.

### DM-037 — Cooling and heat recovery
Model cooling systems, warm/cold aisles, room temperature, cooling capacity, heat exchanger, district heating connection and heat contract. Use room-level simplified calculations; do not model detailed airflow or individual thermal hotspots. Heat recovery and sales are later-stage features.

### DM-038 — Geography
World → Continent → Country → Region → City → Location. Regions provide climate, electricity prices, demand, property prices and infrastructure availability. Network and energy links may cross regions. World geography is fictional but inspired by realistic trade-offs. Multiple player locations are supported.

### DM-039 — Technology registry
Maintain shared hardware/software technology definitions, release times, prerequisites, successors and lifecycle states. New product offerings obey era availability; previously released hardware can remain in use. Technical compatibility and temporal availability are separate checks. Future fictional technologies are supported without changing the core schema.

### DM-040 — Global events
Record event identity, type, severity, timing, affected regions/resources, parent and dependent events, economic/technical effects, linked incidents and publication status for The Daily Packet. A shared event is not duplicated for each affected customer. Preserve causal relationships without revealing undiscovered causes to players.

## Community, history and integrity

### DM-041 — Chat
Model channel, membership, message, direct message, object reference, report and moderation action. Support public/private rooms, linked marketplace objects, editing, deletion and blocking. Object links must not bypass access checks. Apply moderation and retention rules.

### DM-042 — Notifications
Separate a logical notification from individual channel deliveries. Record recipient, organization, event type, severity, channel preferences, delivery status, retry attempts, read/acknowledged status, quiet hours, filters and incident references. One alert may produce several deliveries without duplicating the underlying incident.

### DM-043 — Progression
Separate achievement definitions from player unlocks. Model skills, certifications, player statistics, company statistics and season results. Store progress for achievements while protecting hidden conditions. Preserve permitted season history and profile awards across worlds without transferring economic resources.

### DM-044 — Personal settings and dashboards
Store language, theme, assistance mode, graphics, sound, widget layouts, filters, pinned achievements and favorite assets. Dashboards may be personal, organization-shared or explicitly public. Presentation settings do not alter simulation rules.

### DM-045 — Community content
Model playbooks, blueprints, configuration templates, dashboards, workflows and content packs with author, version, dependencies, license and compatibility. Distinguish in-game traded content from operator-approved mod packs. Do not execute arbitrary uploaded backend code.

### DM-046 — Public profiles and status pages
Publish only explicitly approved fields through read-only public views, e.g. status.homelab-tycoon.net/asgard-dc and profile.homelab-tycoon.net/racknerd. Public pages identify the data as simulated. Internal addresses, secrets, private tickets and confidential customer data are excluded. Authorization and publication rules apply server-side.

Model status page, page-service membership, visibility policy and explicit authorized audience grants. Visibility levels: Private (creator), Internal (authorized company staff), Restricted (selected customers/partners), World Public (members of that world), External Public (anonymous visitors only when operator-enabled). Enforce page and service rules together; the more restrictive rule wins. Use sanitized external projections and invalidate access and caches on revocation. Multiple pages per company are allowed.

### DM-047 — History and time series
Separate current state, aggregated metrics and durable events. Aggregate CPU/RAM and energy time series according to SIM-048; retain financial postings, hardware history, important events, configuration revisions and season results independently. Precise retention and indexing policies remain open.

### DM-048 — Object lifecycle and deletion
Retire or archive gameplay records when historical references must remain valid. Financial history and completed contracts remain traceable. Actual personal account data and chat require distinct deletion and retention policies; archival is not a blanket exception to privacy requirements.

### DM-049 — Integrity
Enforce world isolation, valid ownership, unique serial identities, nonconflicting public address allocations, exclusive resource reservations, single physical placement and atomic financial transactions. Use database constraints where possible and transactional backend validation for cross-record rules. Prevent race conditions under concurrent purchases or configuration updates.

Hierarchical public-prefix delegation is permitted within its parent allocation; conflicting independent allocations are prohibited. No ordinary cross-world references or transfers. ARC-051 defines a future controlled migration boundary, not a relaxation of runtime isolation.

### DM-050 — Schema evolution
Use Alembic for database migrations. Version catalog schemas, content packs and balancing profiles separately. Support updates to existing worlds without requiring a reset. Test migration and restoration before production rollout; preserve stable identities and historical references.

## Implementation acceptance criteria

The following are proposed verification scenarios derived from the agreed model, not additional approved gameplay features:

- A single account joins two worlds; resource references cannot cross worlds.
- Two companies owned by one player maintain separate wallets and permissions.
- Concurrent buyers cannot purchase the same hardware instance twice.
- Resold hardware retains its serial and history; catalog updates do not alter the purchased revision.
- Identical private IPs in isolated routing contexts are accepted; conflicting public allocations are rejected; valid delegated subprefixes are accepted.
- A provider can see delegated address blocks but not unauthorized customer internals.
- A failed shared fiber segment produces correlated incidents with separate tenant impacts.
- An exclusive rack reservation cannot be resold even when empty.
- Virtual terminals, secrets and filesystems cannot access real host resources.
- A public status page never includes private customer or credential data.
- Restarting a worker cannot double-settle an economic transaction.
- A schema migration preserves existing world progress and durable identities.

## Open physical design decisions

Exact table names, foreign-key structure, indexes, constraints for hierarchical allocations and reservations, monetary precision per currency, retention periods, partitioning, catalog import schemas, and MVP migration order will be finalized during implementation planning. Detailed API contracts belong in API.md. No database or application code is introduced by this specification.
