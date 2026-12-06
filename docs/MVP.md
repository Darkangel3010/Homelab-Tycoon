# Homelab Tycoon — Minimum Viable Product

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

**Version:** 1.0.0  
**Status:** Approved planning baseline; implementation and acceptance pending  
**Location:** `docs/MVP.md`

## Purpose and scope

The MVP is the first genuinely playable release, not a disposable technical prototype. It delivers a complete infrastructure and business gameplay loop with deliberately limited content breadth. The specifications GAME_DESIGN.md, SIMULATION.md, ARCHITECTURE.md, DATA_MODEL.md, API.md, UI_DESIGN.md, DEVELOPMENT.md and AGENTS.md remain applicable. The roadmap will define implementation milestones and dependency order; MVP decision IDs are requirements, not necessarily individual implementation milestones.

All example prices, catalog counts, technology dates and performance targets below are provisional until validated. The server is authoritative, world and tenant boundaries apply throughout, and all resources and financial transactions described here are simulated.

## MVP-001 — Complete gameplay loop

Start with a small private homelab and grow it into an economically sustainable IT business. Players must be able to purchase hardware, build infrastructure, configure networking, deploy services, attract customers, earn revenue and reinvest in expansion. The loop must be repeatable without administrator intervention.

## MVP-002 — Technical foundation

Use the agreed production-oriented architecture: Python/FastAPI backend, React/TypeScript frontend, PostgreSQL persistence, Valkey cache and messaging, background simulation workers, REST and WebSocket communication, and Docker Compose deployment. Follow the architecture's durable task and event rules; cache is not authoritative. Use translation keys and independent language packs from the beginning. Avoid disposable prototypes that require a rewrite.

## MVP-003 — Worlds

Support multiple isolated worlds on one installation, including persistent main worlds, private worlds and development/test worlds. World operators can configure simulation speed, difficulty and starting technology era. Persist progress across sessions and restarts. Cross-world and cross-server transfers are deferred; maintain world-scoped identity and ownership boundaries.

Developer/test fixtures are required; the full player-facing unlimited-funds sandbox is deferred (SIM-050).

REV-013 defines independent platform and per-world enrollment in RM-002. Closing enrollment preserves authorized existing players.

## MVP-004 — Starting scenario

The proposed classic start is technology year 2000, 2,500 units of fictional currency and a 56 kbit/s internet connection. Provide a used desktop computer, small switch, modem, several cables, private residential space and electricity. Operators may select other supported starting eras, including an illustrative 1998 start, provided compatible starting content exists. Starting assets and values are versioned balancing data, not hard-coded constants. The starting scenario must permit a viable progression path to paid services.

## MVP-005 — Hardware catalog

Provide a limited, meaningful catalog distributed across technology eras. Proposed initial content targets:

| Category | Count |
|---|---:|
| Desktop systems | 10 |
| Servers | 10 |
| CPUs | 15 |
| Mainboards | 10 |
| RAM modules | 10 |
| Drives | 15 |
| Switches | 10 |
| Routers and firewalls | 8 |
| Power supplies | 8 |
| Cables and accessories | 15 |
| Racks and UPS systems | 10 |
| Total | 121 |

Use fictional manufacturers and models. Final naming, specifications, release dates and balancing are separate content work. Prefer functioning mechanics over decorative catalog breadth.

## MVP-006 — Hardware lifecycle

Support ordering, shipment tracking, inventory receipt, assembly, installation, operation, maintenance, upgrades, repair, resale and recycling. Track immutable serial identity, ownership and hardware history, operating hours, wear and compatibility. Model catalog definitions separately from individual instances. Enforce inventory and location consistency, and preserve history during resale.

## MVP-007 — Network fundamentals

Support physical cabling, Ethernet, IPv4, era-dependent IPv6, VLANs, static routing, DHCP, DNS, NAT, firewall rules, simplified STP, OSPF and BGP, plus virtual ping and traceroute. Connectivity and diagnostics derive from the simulated network state. Implement sufficient protocol behavior for a small homelab, business or rudimentary ISP, not full production protocol implementations.

## MVP-008 — Virtual operating systems

Provide fictional desktop, Linux-like server, network, firewall, storage and hypervisor OS families. Support simplified installation, configuration, version management and updates. Available operating systems and capabilities depend on the technology era. No real guest OS execution is required.

## MVP-009 — Basic services

Provide web hosting, DNS, DHCP, mail, FTP/SFTP, file sharing, databases, SSH and backup. Services consume simulated resources and depend on correctly configured hardware, networking and operating systems. Their availability must reflect failures, resource constraints and configuration errors. All service traffic and credentials are virtual unless an explicitly approved external game API integration is involved.

Include basic virtual domain search, registration, renewal, expiry and DNS delegation through NPC registrars (GD-053, DM-020, API-034). Advanced registrar businesses, resale, transfers and DNSSEC are deferred.

## MVP-010 — Virtual terminal

Provide an interactive simulated shell with command history, tab completion and localized manpages. Support relevant commands such as uptime, df, ping and service management commands appropriate to the installed OS and technology era. Outputs reflect actual simulated state; modern commands must not appear in incompatible historical systems. Commands never execute on the real host. GUI and terminal actions share authorization and game rules.

## MVP-011 — Virtualization and storage

Provide basic VMs, CPU/RAM/storage allocation, virtual NICs, simplified overcommitment, RAID 0/1/5/10, storage pools and volumes, snapshots and backups, subject to era and product capability. Track physical capacity, allocated capacity and actual use. Advanced HA clusters, live migration and distributed storage are deferred.

## MVP-012 — LiteBox Core

Provide inventory, sites, racks, cabling, topology, IPv4/IPv6 IPAM, VLANs, ASN management and device history. Use the central world-scoped registry and permission-filtered views specified in DM-012; do not duplicate authoritative infrastructure records. Advanced reporting is deferred.

## MVP-013 — LiteWatch Core

Provide ping, port and service checks, CPU/RAM/storage metrics, basic logs, thresholds and alerts. Monitoring must depend on configured checks and visibility, not omniscient access to simulation state. Support meaningful degraded and unreachable states and link alerts to incidents.

Include a basic fictional HTVE vulnerability overview and patch status for discovered/authorized software, with available simulated updates. Advanced security analytics and exploit simulation are excluded.

## MVP-014 — LiteVault and LiteOps Core

LiteVault supports simulated credentials, SSH keys, secret references, permissions and access history. LiteOps supports simple playbooks, inventories, variables, scheduled runs and execution logs. Enforce authorization and avoid exposing secrets in logs. Advanced workflows and external AWX integration are deferred. All four Lite products have a functional core in the MVP.

## MVP-015 — Economy

Implement revenues from hosting, services, contracts, hardware sales, rental and storage, and expenses for hardware, electricity, connectivity, licensing, employees, rent and maintenance. Keep private and company wallets separate. All transfers and payments must be traceable, server-calculated and consistent with the financial ledger. Prevent duplicate charges and unauthorized asset creation.

## MVP-016 — Company formation

Allow players to found companies with custom names and logos, dedicated wallets, company sites, staff and permissions. Allow multiple companies per player and controlled transfer of privately owned hardware into a company. Shared company administration is supported under MVP-025. Holdings, joint ventures and acquisitions are deferred.

## MVP-017 — Customers and business models

Support web hosting, mail hosting, dedicated and virtual server hosting, storage and backup, ISP connectivity, managed IT and colocation. Availability depends on technology and infrastructure capability. Each business model must have meaningful resource requirements, operating costs and revenue rather than purely decorative labels.

## MVP-018 — Contracts and SLAs

Customers have budgets, service requirements, contract terms and availability expectations. Validate capacity before acceptance and reserve exclusively promised resources. Track billing, service performance and agreed consequences of SLA breaches. Example offer (illustrative, era-dependent): 5 GB storage, 10 Mbit/s, 99.5% availability, twelve game months, 120 currency units monthly and a penalty up to 30 units. Existing agreements retain their terms when tariffs change.

## MVP-019 — NPC companies

Provide simplified NPC manufacturers, retailers, connectivity providers, energy suppliers, customers, competitors, logistics companies and domain registrars. NPCs follow meaningful economic and technical rules and provide sufficient supply and demand for solo self-hosted play.

## MVP-020 — Marketplace and logistics

Support NPC/player and player/player trade, new and used hardware, buy/sell offers, orders, delivery times, shipping charges, condition and history, and secure payment settlement. Include shipment tracking on the world map with a collapsible active-delivery strip, approximate simulated position, route and arrival estimate. Delays may reflect world events. Advanced auctions and negotiations are deferred.

## MVP-021 — Energy and operating costs

Simulate power consumption, electricity billing, basic cooling, UPS capacity, circuits and overloads. For constant load, energy in kWh equals power in kW multiplied by simulated operating hours; costs derive from applicable tariffs. Actual consumption varies with the simulation. Own power plants, solar parks and heat recovery are deferred.

## MVP-022 — Failures and incidents

Support disk failure, PSU failure, overheating, power outages, cable faults, misconfiguration, provider outages, software faults and vulnerability-related security risk. Reflect consequences such as degraded RAID, lost connectivity or service interruption. Redundancy, monitoring and maintenance mitigate risk. The MVP does not require full real-world exploit simulation.

## MVP-023 — Service Desk Core

Support incidents and service requests, automatic ticket creation from LiteWatch, priorities, SLA timers, staff assignment, comments, resolution documentation and links to affected devices. Apply the agreed incident visibility rules. Advanced problem and change management are deferred.

## MVP-024 — Employees and automation

Provide technicians, system administrators, network engineers, support agents and automation engineers. Employees have skills, experience, salary and assigned responsibilities and can execute appropriate tasks independently under the simulation rules. Scale operations without requiring the player to perform every repair manually.

## MVP-025 — Multiplayer Core

Support player trade, customer/provider relationships, shared company administration, friends, chat, opt-in public profiles and basic leaderboards. Enforce world and tenant isolation and permission checks. Clans, complex equity structures and world migration are deferred. Solo play remains viable through NPCs.

## MVP-026 — Technology progression

Unlock hardware, software and protocol capabilities based on the world technology clock and versioned technology catalog. Illustrative progression: around 2000, modem connectivity and Fast Ethernet; around 2005, broadband, Gigabit Ethernet and early virtualization; around 2010, SSDs, 10 GbE and cloud; around 2015, containers and modern automation; around 2020 and beyond, NVMe and high-speed infrastructure. These are illustrative milestones, not definitive historical release dates. The engine supports multiple eras; content expands incrementally.

REV-014 preserves reached release thresholds when technology pace changes.
Catalog lifecycle restrictions apply independently.

## MVP-027 — News and achievements

Provide a first version of The Daily Packet with simulated technology releases, market changes and major incidents. Target at least 30 achievements. Agreed examples include Hello, World! (first computer), It Was DNS. Again. (diagnose a DNS incident), Who Needs a Mouse? (one hour of keyboard-only play), BTW, I Use Arch (terminal-only infrastructure management), Schaffe, schaffe, RZle baue! (first data center with Swabian language pack active), Immer da le dran! (expand infrastructure on 30 consecutive game days), and Where Is My Package?! (track one shipment at least 20 times before delivery). Other agreed ideas include Look Ma, No Hands! (automate five server installations/configurations) and My Homelab Has Central Heating (IT waste heat exceeds virtual household heating demand). Achievement definitions and text are versioned, localized content. Exact trigger thresholds not already agreed remain to be defined.

## MVP-028 — User interface and localization

Prioritize Lite and Standard rendering modes, dark/light themes, responsive design, keyboard-only core workflows, configurable shortcut mappings with conflict detection, customizable dashboards, 2D racks, interactive topology, world map shipment tracking, virtual terminal and manpages, and PWA installation. English is the complete reference language, German is official and Swabian (`swg`) is the first planned community pack. Use translation keys for all authored player-facing application text, with English fallback and independently installable packs. Preserve technical commands and player-authored content. Immersive 3D is deferred.

Include basic status pages with current state and availability history and the five visibility levels in UI-041 and DM-046. External publication is opt-in and operator-enabled, with sanitized projections and revocation. Advanced customization and reporting are deferred. The Swabian pack is planned; complete English and German and a working independent pack mechanism are release requirements.

## MVP-029 — Provisional performance targets

| Metric | Proposed target per test installation |
|---|---:|
| Concurrent players | 50 |
| Registered players | 1,000 |
| Simulated devices | 10,000 |
| Virtual machines | 5,000 |
| Worlds | 5 |
| Simple API query latency, p95 | <250 ms |

Proposed reference environment: 4 vCPU, 16 GB RAM, SSD storage. These are unverified engineering targets, not performance guarantees. Define a reproducible workload, simulation tick load, data distribution, request mix and measurement conditions in the roadmap/test plan before using these targets as release evidence.

## MVP-030 — Definition of Playable

A player must complete this end-to-end acceptance scenario without administrative intervention:

1. Create an account and join a world.
2. Order initial hardware and receive the delivery.
3. Assemble a computer and configure its network.
4. Install an operating system and deploy a service.
5. Found a company and obtain a first customer.
6. Receive payment for the first invoice.
7. Detect and resolve a hardware failure.
8. Reinvest profits and expand infrastructure.
9. Leave the game and later resume the persistent state.

The scenario must use actual game actions and authoritative state, not mocked success responses. Run the applicable development acceptance gates, including isolation, security, migration and regression tests, before release. Record evidence and outstanding limitations honestly.

## Deferred scope and final review

The MVP is intentionally broader than a minimal proof of concept but remains a bounded first playable release. Advanced workflows, external automation integrations, immersive 3D, advanced virtualization, complex corporate structures, advanced trading, own energy generation, clan/world transfers (ARC-051) and Education Mode (GD-061) remain future scope. Additional capabilities from the long-term specifications are not automatically MVP commitments. The final cross-document review must reconcile dependencies and any ambiguous scope, particularly the progression content available in the first release, shared company permissions, status page scope and technology-era constraints. The roadmap will break the MVP into independently testable implementation milestones without relaxing its final acceptance criteria.
