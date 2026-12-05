# Homelab Tycoon — Game Design Document

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

> Start in your basement. Build your infrastructure. Become the cloud.

| Document | Value |
|---|---|
| Version | 1.0.0 |
| Status | Pre-production design baseline |
| Date | 2026-12-04 |
| Project | [Homelab Tycoon](https://github.com/Darkangel3010/Homelab-Tycoon) |
| Planned public domain | `homelab-tycoon.net` |

## 1. Vision and design principles

Homelab Tycoon is a persistent, real-time, browser-based infrastructure and business simulation inspired by classic browser games such as HackTheNet. Players begin with modest hardware and build, operate, troubleshoot and monetize virtual IT infrastructure. They may become global cloud providers, specialist service businesses, independent consultants or remain hobby administrators indefinitely.

- Gameplay first; learning happens naturally through meaningful decisions. The approximate 70/30 gameplay/learning split is a design intention, not a measured requirement.
- Simulate technical details only where they create meaningful gameplay. Avoid unnecessary protocol, hardware-generation and bureaucratic complexity.
- Beginner and expert players share the same simulation and economy. Assistance changes the interface, not the underlying rules.
- The world continues while players are offline. Real-time does not mean real-world waiting durations.
- Cooperation and economic competition take precedence over hostile player interactions.
- No permanent financial game over and no pay-to-win.
- Fictional commercial brands and products; real technical concepts and standards where useful. Check fictional names for conflicts before release.
- All infrastructure, money, vulnerabilities and operational actions are simulated. No genuine shell execution, packet forwarding or access to real customer systems is implied.

### Scope and decision convention

`GD-001` through `GD-060` are stable design identifiers retained from the planning discussion. Sub-identifiers extend their parent without renumbering. This document consolidates the agreed direction; numerical examples and implementation details remain proposals unless explicitly stated. The final eight topics (GD-053–060) were proposed together; the public status-page extension was explicitly requested, while the other individual mechanics still warrant confirmation. No feature is represented as implemented.

Delivery horizons used below are editorial recommendations, not release commitments: **MVP** (first playable loop), **Core** (expanded game), **Later** (advanced systems or endgame), **Extension** (optional future expansion). The exact MVP is to be approved separately.

## 2. Core gameplay and progression

The recurring gameplay loop is: acquire hardware → assemble and configure → deploy services → acquire customers → operate and troubleshoot → earn revenue → reinvest and optimize.

A proposed starting kit is a used desktop, a small switch, a basic home router, an internet subscription, modest capital, no installed operating system and no customers. Starting specifications must match the world's technology era. Earlier examples of a 4-core CPU, 8 GB RAM, 500 GB HDD, 50/10 Mbit/s connection and €500 capital are illustrative only and must not be used unchanged in an early-internet world.

Progression can range from hobby admin to advanced homelab, hosting provider, colocation operator and global cloud provider. These are illustrative paths rather than mandatory levels or unlock gates. There is no fixed ending.

## 3. Design decisions

### GD-001 — Device management [MVP]

Hybrid management at game level, constrained by device capabilities. Consumer devices generally expose simplified GUI management; small-business and prosumer devices may combine GUI, CLI and API; enterprise CLI-oriented devices primarily expose CLI, while controller-managed enterprise devices may expose GUI and API. Servers may offer CLI and optional GUI. Management protocols, configuration backups, firmware and supported features belong to the device definition. A game-level assistant may help with a CLI-only device without inventing a native device GUI. All supported interfaces operate on the same simulated state.

### GD-002 — Fictional manufacturers and products [MVP]

Use fictional brands, models, logos, operating-system product names and certification names. Real technical standards such as DNS, DHCP, BGP and OSPF remain usable. Different vendors may have different management interfaces and CLI dialects. Names including LiteBox, LiteWatch, NetForge and The Daily Packet are working names pending clearance. Do not copy real vendor branding or assume fictional names are automatically legally safe.

### GD-003 — Hardware lifecycle [MVP/Core]

Support new, used and refurbished hardware, warranty, wear, failures, end of sale and end of support. Old equipment can remain operational but may cost more in energy, maintenance or security exposure. Include used-equipment markets and later player-to-player sales. PCs and servers are modular; networking appliances initially tend to be complete devices, with modular enterprise chassis later.

### GD-004 — Components and compatibility [MVP/Core]

Use a data-driven component catalogue with structured attributes, tags and a compatibility rule matrix rather than hard-coded product pairings. Components include chassis, mainboards, CPUs, RAM, HDDs, SSDs, NICs, HBAs, RAID controllers, PSUs, cooling and GPUs. Validate sockets or slots, memory type/ECC, form factor, ports, available slots, power and cooling budgets. Results are compatible, limited (e.g. reduced performance), or incompatible. Tags classify products; explicit rules and attributes determine technical compatibility. Include a fictional modern server slot-CPU architecture optimized for cooling and airflow, distinct from historical slot CPUs. Community hardware packs are a potential later extension.

### GD-005 — Real-time and action duration [MVP]

Persistent server-side simulation, with accelerated action durations. Configuration and cabling may be immediate; booting, installation, firmware updates, assembly and shipping take short periods. Proposed examples: boot 10–30 s, OS installation 1–3 min, express shipping 1–5 min, standard shipping 10–30 min, specialist shipping 30–60 min; major construction may take hours. All timing must be configurable and balanced. Avoid real-world multi-day parcel waits. A roughly ten-second simulation tick was discussed as a technical starting point, not a fixed architecture decision.

### GD-006 — Economy and recovery [MVP/Core]

Revenue comes from one-off jobs, recurring contracts and market transactions. Expenses include energy, connectivity, rent, software, hardware, maintenance and staff. No irreversible player bankruptcy or financial game over. Financial difficulty may reduce credit access, require prepayment, worsen purchasing terms or lead to service downgrades and expiring licences. Recovery paths include selling hardware, reducing costs, free software and small support jobs. Preserve basic access and an achievable route to earning money even after severe losses.

### GD-007 — Technology evolution [Core/Later]

The world continuously introduces hardware, software, standards and new business fields. New technologies can have trade-offs, higher prices and early reliability issues. Older products remain usable and may become cheaper or unsupported. Later sectors include AI computing, ISP services, managed security, industrial IT/OT, edge computing and hardware manufacturing.

### GD-008 — Specialization [Core]

No mandatory career path. Players may combine, change or specialize in cloud, storage, ISP, SaaS, DNS, backup, colocation, security, managed services, hardware distribution and other sectors. A SaaS provider may rent all infrastructure from other providers. Inter-provider dependencies affect availability and economics.

#### GD-008.1 — Managed service providers

Support a business with little owned infrastructure that earns from remote support, troubleshooting, managed firewall/monitoring, patching, on-call support, automation, audits and consulting. Contracts may be per ticket, project, system, time or recurring fee. Customers grant scoped, revocable and optionally time-limited permissions; record changes in audit logs. Access ends when revoked or when the contract expires. Both NPC and player customers are supported.

### GD-009 — NPC economic safety net [MVP/Core]

NPC customers create demand; NPC providers and merchants guarantee baseline access to services and hardware. NPCs remain permanently present even if players dominate a sector. Private or single-player worlds must remain viable. Player competition can displace NPC market share but cannot eliminate the baseline safety net.

### GD-010 — Locations and geographic world [Core]

Support multiple simultaneous locations: rooms, basements, garages, offices, server rooms, colocation, owned data centres and edge sites. Keep earlier sites for labs or backup. A fictional world map with countries, cities and regions should resemble real geographic trade-offs: northern regions may have inexpensive cooling and moderate electricity costs, but distant users experience higher latency; other regions vary in energy, land, climate, demand, connectivity and hazards. These are balancing characteristics, not claims about actual countries. Model capacity, power, cooling, rent, security and physical connectivity. Geography and routes affect latency; support geo-redundancy and disaster recovery. Seasonal effects are a later possibility.

### GD-011 — Virtual internet [Core/Later]

Model private/public IPv4 and IPv6, AS numbers, transit, peering, IXPs, fibre links, bandwidth, latency, packet loss and reachability. Beginners purchase a simple ISP connection; advanced providers may obtain prefixes and AS numbers and build networks. IPv4 scarcity emerges over world history, with rising prices and later transfers/leasing; IPv6 becomes increasingly available and prevalent. Virtual registries, CGNAT, dual stack, NAT64/DNS64 and RPKI are progressive capabilities. All addresses and routes belong to the simulated world.

### GD-012 — Technology eras [Core]

Start early in IT history (roughly late 1990s/early 2000s as a proposed reference). Use a fictional shared technology timeline, not a rigid reproduction of historical release dates.

| Era | Illustrative technologies |
|---|---|
| 0 — Early Internet | Modems, ISDN, 10/100 Ethernet, IDE, historical slot CPUs |
| 1 — Broadband | DSL, Gigabit Ethernet, SATA, early WLAN |
| 2 — Virtualization | Multicore CPUs, SSDs, hypervisors, 10G |
| 3 — Cloud | IPv4 scarcity, IPv6 adoption, containers, SDN |
| 4 — Automation | IaC, Kubernetes-like orchestration, NVMe, 100G |
| 5 — AI | GPU clusters, 400/800G, immersion cooling |
| 6 — Future | Modern server slot CPUs and fictional future technologies |

A world can start in a selected era; new players enter the current world era rather than replaying obsolete technologies.

### GD-013 — Skills, certifications and research [Core]

Optional skill trees and practical certifications in networking, systems, virtualization, storage, security, automation, datacentre and business. No artificial lock on fundamental technical configuration: a knowledgeable player can configure BGP without certification. Benefits may include reputation, discounts, partner programmes, faster routine work and additional contracts. Some customers require certifications and pay more; qualified employees may satisfy these requirements. Global releases, individual learning and later player-led research are distinct systems.

### GD-014 — Staff and automation [Core]

Hire helpdesk, sysadmins, network/security engineers, technicians, sales and automation specialists with different skills and wages. Combine staff and automation freely; neither is mandatory. Staff can act offline within delegated permissions, predefined runbooks and escalation rules. Typical flow: detect → ticket → automated remediation → verify → staff escalation → player alert if unresolved. Closing tickets requires appropriate verification.

### GD-015 — Contracts and SLAs [Core]

Offer built-in SLA templates and custom editable contracts; save and reuse templates and negotiate individual conditions. Include availability, bandwidth, latency, data location, encryption, staffing/certifications, redundancy, backup, response and restoration times, support coverage and pricing. Higher commitments earn higher revenue but increase risk. A 30-day availability window gives illustrative downtime budgets of 432 min at 99%, 43.2 min at 99.9%, 4.32 min at 99.99%, and 25.92 s at 99.999%. The finest SLA must be measurable even if the simulation uses ticks; measurement design remains open. Define penalties and remedies later.

### GD-016 — Reputation and measurable KPIs [Core]

Derive reputation primarily from objective events rather than arbitrary star votes. Include MTTA, first response time, MTTR (restoration), first-contact resolution, resolution rate, weighted resolution completeness, reopen rate, SLA compliance, availability, change failure rate, CSAT and NPS. Track time to first meaningful response and resolution, not merely ticket closure. Multiple root causes may have different weights; unresolved causes can recur. Do not automatically reveal hidden causes to players. Weight KPIs by business model: MSPs emphasize resolution and response; ISPs availability/performance; storage data integrity. NPS uses recommendation ratings (promoters minus detractors as percentages), distinct from operational KPIs. Exact formulas, windows, sample sizes, severity weights and anti-gaming rules remain open.

### GD-017 — Simplified IT service management [Core]

Provide incidents, problems, changes, service requests, maintenance windows, root-cause analysis, post-mortems and knowledge base where useful. Keep processes lightweight and optional unless contractual requirements demand them. Increase process complexity only where it creates meaningful decisions.

### GD-018 — Automation [Core/Later]

Progress from schedules, backup/updates and templates to playbooks, event-driven remediation, scaling and self-healing. Provide graphical workflow and constrained YAML-based editors operating on the same simulated action model. Example: failed web service → restart → wait → health check → ticket and Discord notification on failure. No execution of arbitrary real commands. Players may share or sell playbooks and configuration templates on a community marketplace.

### GD-019 — Communication [Core]

Integrated chat with joinable public, private, company and project rooms. Suggested channels: general, off-topic, help, networking, systems, hardware-search, hardware-offers, service-search, service-offers, playbooks, peering and recruitment. Link game objects, listings, jobs and playbooks directly in messages. Include moderation, reporting, blocking and spam controls. Discord complements rather than replaces in-game communication.

### GD-020 — Companies and cooperation [Core]

Players can found shared companies, create project-based joint ventures or enter partnerships while retaining independent businesses. Companies may share capital, staff and equipment; joint ventures have project budgets, assets and negotiated profit splits. Define roles, permissions, ownership, agreements and exit rules with simplified administration.

#### GD-020.1 — Multiple companies and accounts

One player may own or hold stakes in multiple companies. Keep personal funds separate from company accounts, assets, contracts, employees, expenses and reputation. Support capital contributions, withdrawals/distributions, loans, equity and intercompany invoicing. Example: an ISP owner creates a separate datacentre company and rents racks from it. Avoid complex real-world accounting and prevent money-creation exploits through related-party transfers.

### GD-021 — Cooperation and security [Core; Extension for PvP]

Launch with cooperative multiplayer and economic competition. Security incidents are generated by the simulation, not hostile players. No unsolicited player attacks or destruction. Optional future security expansion may consider consensual PvP, isolated CTFs or authorized tests; no such feature is required for launch.

### GD-022 — Dynamic events [MVP/Core]

Include component failure, heat, power failure, fibre cuts, vulnerabilities, NPC DDoS, routing outages, demand shifts, supply shortages and energy-price changes. Distinguish self-caused, random, regional and global events. Propagate impacts through actual dependencies: a regional blackout may leave a datacentre online on diesel but disable one of its two ISPs, reducing bandwidth and potentially violating SLAs. Good engineering mitigates rather than eliminates risk.

#### GD-022.1 — Discord incident notifications

Use structured, formatted Discord embeds with incident/event ID, severity, region/site, power status, fuel reserve, provider status, remaining capacity, customer impact and SLA risk where relevant. Include links to incident and topology views, configurable severity filters, grouping, escalation and recovery messages. Start with webhooks; interactive acknowledgement and other authenticated actions may use a later bot. Do not leak private infrastructure data to unapproved channels.

### GD-023 — Shared-risk domains and redundancy [Core]

Model shared physical routes and ducts (SRLG), upstreams, power substations/circuits, cooling, chassis, hypervisors, storage and geographic hazards. Three ISPs in the same duct are not three independent paths. Track route diversity and offer guaranteed diverse paths as premium services. A dependency map and SPOF analysis help expose risks. Redundancy is about independence, not merely quantity.

### GD-024 — LiteBox infrastructure management [Core]

Integrated lightweight DCIM/IPAM and source-of-truth interface: IP addresses, racks/HE, ports, cables, VLANs/VRFs, fibre routes, PDUs, power circuits, dependencies and SPOF analysis. Generate documentation from simulated state where possible. GUI, CLI and 3D views use the same authoritative infrastructure state rather than maintaining conflicting copies.

### GD-025 — LiteWatch monitoring [MVP/Core]

Include free ICMP monitoring for ten IPs. Additional hosted monitoring capabilities use virtual-currency subscription plans; self-hosted simulated monitoring is an alternative with resource and maintenance costs. Player providers can sell monitoring services. Support ICMP, HTTP, SNMP, agents, service checks, flow, logs and synthetic probes as eras permit. Paid plans may vary limits, intervals, retention, probes and escalation. Free Discord alerting and proposed 100/1,000-IP paid tiers, 5/25 virtual currency per day are illustrative, not final pricing. Without monitoring, customer reports may be the first indication of an outage.

#### GD-025.1 — LiteWatch Security and Patch

Modular vulnerability inventory, software/firmware version matching, patch status, alerting and remediation workflows. Use fictional vulnerability identifiers such as HTVE and understandable severity scores. Integrate with LiteBox, incidents, automation and Discord. Other modules include Core, Metrics, Network, Logs and Synthetic.

#### GD-025.2 — LiteWatch Logs

Central logging inspired by log-management and observability tools: classic syslog, search/filter/archive, analytics, SIEM-style correlation, metrics/logs/traces and later anomaly detection. Simulate storage, CPU, memory and bandwidth costs, retention and logging levels. Availability depends on technology era.

### GD-026 — Software licensing [Core]

Simulate open source, community editions, subscriptions, perpetual licences, per-core, per-socket, per-user and per-device licensing; support contracts, LTS and update channels. Fictional vendors may change licensing terms over time, affecting migration and business choices. These are in-game models, distinct from the real project's AGPL licence.

### GD-027 — Software companies [Later]

Players may develop and market simulated OSs, hypervisors, firewalls, monitoring, backup, management, automation and business applications using staff, research budgets and feature modules rather than writing real operating systems. Choose licensing and support models. Products can have defects, security issues and maintenance obligations. Development is constrained by the shared technology timeline.

### GD-028 — Shared hardware/software chronology [MVP/Core]

Products have release dates, era, end-of-sale/life/support dates, minimum and recommended requirements, architecture and dependencies. Hardware and software availability follow the same world timeline. Distinguish temporal availability from technical compatibility: older equipment may run newer software if requirements are met, but future products cannot appear early. Avoid implausible default pairings across eras.

### GD-029 — Software repositories and updates [Core]

Simulated package managers, repositories, stable/testing/development channels, LTS, dependencies, mirrors, offline repositories, signatures, upgrades, downgrades and rollback. Mirrors may be a business service. Updates can fail; tested changes and snapshots reduce recovery cost.

### GD-030 — Achievements and profiles [Core]

Players may pin selected achievements to public profiles. Profiles show selected stats, specialization, certifications, company interests and reputation. Include serious, humorous and hidden achievements. Negative-event achievements must not grant financial rewards. Examples: Friday Afternoon Deployment, The Legendary Excavator, Never Change a Running System, It's Always DNS, Five Nines, Automated Myself Out of a Job, Cheap Hardware Expensive Electricity, Legacy Survivor and Nordic Enterprise Cooling. Loading-screen tip: “It's not a mistake. It's an unscheduled disaster recovery exercise.”

### GD-031 — Energy and waste heat [Core/Later]

Model electricity consumption, tariffs, cooling, UPS, generators and fuel. Later add solar, batteries, wind, hydro, gas, nuclear/SMR and future fusion as abstract energy assets. Heat exchangers and heat pumps can recover server waste heat for district heating, with seasonal demand and contracts. Players may operate separate energy companies and sell power or heat. No detailed reactor simulation is intended. Achievements include My Servers Heat the Neighborhood, Powered by Atoms, Unlimited Power and I Just Wanted a NAS.

### GD-032 — Sustainability and efficiency [Later]

Track PUE, carbon emissions, WUE, recovered heat and own-energy share. Customers may set sustainability requirements and pay premiums. Different energy mixes remain valid choices with cost, location and reliability trade-offs. Exact metrics and calculation boundaries remain to be designed.

### GD-033 — Alternative datacentres [Later]

Plan for underwater, offshore, underground/bunker and modular container datacentres. Underwater facilities trade lower cooling costs for costly installation, maintenance, subsea links and environmental constraints. Offshore sites may combine wind power and seawater cooling; bunkers offer physical protection; containers enable modular expansion. Keep these out of the MVP while allowing future location types. Achievement ideas: 20,000 Leagues Under the Cloud, Gone Fishing and The Internet of Fish.

### GD-034 — Operating systems and virtual filesystems [MVP/Core]

Offer fictional stable Unix-like, enterprise Linux-like, rolling-release, lightweight, desktop/server, BSD-like, network, firewall, hypervisor and storage OS families as eras permit. Each has requirements, stability, licensing, support and package availability. Support assisted installation, constrained manual CLI installation and later PXE/templates. Each simulated computer has an isolated logical filesystem with relevant paths, partitions, mounts, users, permissions, configurations and logs. Store only game-relevant data and metadata, not the entire advertised disk capacity. Simulate space exhaustion, network shares, snapshots and backups. Commands such as `ls`, `cd`, `cat`, `grep` and `systemctl` operate only on the virtual model; no real shell or host filesystem access.

### GD-035 — Software and services [MVP/Core]

Model DNS (zones and records), DHCP (pools and leases), web (virtual hosts and TLS), mail, databases, file shares, NTP, directory services, reverse proxies and backups. Services consume simulated resources and have functional dependencies; running does not imply correctly configured or reachable. Provide Basic (presets/assistants), Advanced (individual GUI/CLI parameters) and Expert (supported configuration syntax) modes as appropriate to each product. Assistants explain their actions. Mode changes preserve configuration and progress.

### GD-036 — Tutorial and learning [MVP]

Provide an optional, skippable practical tutorial: build a PC, connect router and switch, install an OS, configure DHCP and DNS, publish a website, create a backup and diagnose a first incident. Offer context-sensitive explanations and an integrated wiki. Prior real-world IT knowledge is not required.

### GD-037 — Network simulation [MVP/Core/Later]

Use a simplified OSI model with layer dependencies and meaningful reachability and performance outcomes, not per-packet simulation. Layer 1: ports, cable/media types, transceivers and link rates. Layer 2: MAC, VLANs, trunks, STP and LACP. Layer 3: addressing, routing, OSPF, BGP and VRFs. Layer 4: TCP/UDP ports and filtering. WLAN: channels, coverage, interference and roaming. WAN: connections, VPNs and later MPLS/SD-WAN. Allow manual port-to-port cabling with compatible transceivers and optional automatic cabling for beginners. Devices expose only era-appropriate supported features. A lower-layer failure affects dependent higher-layer services.

### GD-038 — Player assistance modes [MVP]

Global, changeable Beginner, Advanced and Expert modes. Beginner defaults to guided setup, cable selection, hardware compatibility help, address suggestions and explanations. Advanced offers detailed parameters and optional helpers. Expert exposes supported device-specific commands and configuration files. The modes do not change simulation rules, economy, technical capacity or multiplayer eligibility. Preserve existing configuration when switching modes; retain compatibility validation for all users.

### GD-039 — Virtualization and overcommitment [Core/Later]

Introduce type-1/type-2 hypervisors, VMs, containers, virtual switches, snapshots, templates, pools, live migration, HA/clusters and PCIe/GPU passthrough according to technology era. Overcommitment is a deliberate economic mechanic across compute, memory, storage and ISP bandwidth. Examples: 4:1 CPU, 1.5:1 RAM, 2:1 storage and 10:1 bandwidth; these are illustrative, not prescribed ratios. Excess simultaneous demand can cause latency, loss, resource exhaustion or outage. Dedicated and guaranteed capacity contracts restrict overcommitment and pay premiums.

### GD-040 — Storage and data management [MVP/Core/Later]

Support local disks, RAID, NAS (NFS/SMB), SAN (iSCSI/Fibre Channel), distributed storage, S3-compatible object storage, tape archives, thin provisioning, deduplication and compression by era. Distinguish hardware/software RAID and filesystem redundancy; model usable capacity, performance, rebuild time, wear and failure. RAID is not a backup.

#### GD-040.1 — Storage media and interfaces

Include IDE/PATA, SCSI, SATA, SAS, NVMe and future fictional interface families; do not model each individual interface generation (e.g. Ultra320, SATA II) unless it provides meaningful gameplay. Separate medium, interface, protocol and form factor; retain 2.5/3.5-inch, M.2, U.2/U.3 and EDSFF where relevant. Product attributes express capacity, throughput, IOPS, latency, power, heat, endurance, wear and hot-swap/dual-port capabilities. RPM and flash type can be useful product attributes, not compulsory sub-simulations. Validate controllers, backplanes, ports and drives through the compatibility matrix, including supported SATA-on-SAS configurations and limits. Beginner mode recommends compatible hardware. Cache/BBU and HBA/RAID options are relevant where meaningful.

### GD-041 — Backup and disaster recovery [Core]

Support full, incremental and differential backups, schedules, retention, integrity verification, restore tests, encryption and immutability as technology permits. Media include HDD, SSD, optical disc, magnetic tape, removable HDD and remote storage. Physical media may be transported between locations or stored at the owner's home; later offer secure media vaults and external backup providers. Model transfer time, capacity, recovery time, loss/damage risk and storage cost. Support RPO/RTO commitments and teach the 3-2-1 principle. Successful backup does not guarantee successful restore. Achievements: Sneakernet Administrator and Honey, Where Is My Backup?

### GD-042 — Customer acquisition [MVP/Core]

Customers arrive through recommendations, marketplaces, direct enquiries, advertising, tenders, sales staff and partnerships. Tenders specify technical requirements, budgets, contracts and SLA conditions. NPC scoring weighs price, reputation, technical fit, support and potentially energy efficiency. Cheapest does not automatically win. Illustrative weights: price 30%, reputation 25%, technical fit 25%, support/SLA 15%, energy 5%. Actual weights vary by customer and are subject to balancing.

### GD-043 — Dynamic customers [Core]

Customers grow, change requirements, request upgrades, renew or terminate contracts and switch providers. Technology changes demand; NPC customers may face financial difficulties. Satisfied customers can refer others and request additional services. Contract lifecycle and notice rules must be predictable and fair.

### GD-044 — Competition and market dynamics [Core]

Model supply and demand across sectors and regions. Oversupply reduces achievable prices; underserved markets create opportunities. Provide market-analysis views. Preserve NPC baseline supply and anti-manipulation safeguards. Exact price formation is a balancing task.

### GD-045 — Dedicated and exclusive infrastructure [Core]

Offer shared, reserved, dedicated and exclusive capacity: physical servers, private racks/cages/suites, dedicated connections, guaranteed power, storage and compute. Customers may pay for unoccupied expansion capacity, e.g. a reserved 42U rack initially using only 12U. Exclusive capacity cannot be resold or overcommitted to another customer. Air-gapped infrastructure is deferred to a possible security extension.

### GD-046 — Acquisitions and review commission [Later]

Players can buy companies, divisions or equity, including assets, contracts, employees, liabilities and existing problems. All acquisitions require review before completion. A commission of randomly selected eligible players evaluates concentration/monopoly risk, obligations and manipulation. Proposed rules: three or five volunteers, conflict-of-interest exclusions, reasoned majority decision, approval/rejection/conditions, small virtual compensation, time limit and NPC fallback; appeal to a new commission. Small trades/minority stakes may have thresholds or exemptions to define. Technical/economic due diligence reveals risks; distinguish required regulatory review from optional detailed buyer inspection. No acquisition should stall indefinitely in a small private world.

#### GD-046.1 — Company marketplace

Both player and NPC companies may be sold or merged, in whole or part. NPC sale reasons include retirement, succession, poor finances, strategic change, outdated technology or attractive growth. Companies exist before listing; support fixed-price listings, auctions and individual offers. NPCs may make voluntary acquisition offers to players. A career in acquiring, improving and reselling companies is possible. Achievements include The IT Renovator and Collecting Companies Like Pokémon.

### GD-047 — Dynamic NPC companies and news [Core/Later]

NPC companies form at irregular intervals, influenced by era, region, activity and market gaps; they expand, fail, merge, exit and change ownership. Model capital, competence, risk appetite, pricing, investment and innovation using rules rather than requiring AI models. NPC density adjusts to world activity and must not crowd out players. A fictional news outlet, The Daily Packet, reports business events, hardware releases, vulnerabilities and trends, with an optional Discord news feed.

### GD-048 — Rankings and statistics [Core]

Separate player and company statistics. Rank by financial performance, infrastructure, networking, reliability, customer service, energy efficiency, innovation, automation and community contributions. Filter by region and specialization. Small specialist firms can lead a category without being the richest provider. Define scoring and anti-abuse rules separately.

### GD-049 — Persistent and seasonal worlds [Core/Later]

Main World is permanent with no scheduled reset. Separate Speed Worlds run accelerated, repeatable seasons with their own progression, economy and rankings. Speed settings may accelerate technology, delivery and billing without affecting the Main World.

#### GD-049.1 — Seasonal rewards

Rank-based multipliers apply to the next season only; starting capital is the proposed target. Example: first 1.20x, second–third 1.15x, fourth–tenth 1.10x, top quarter 1.05x, others 1.00x (highest qualifying tier wins). Do not compound multipliers indefinitely; tune for fairness and recognize multiple categories. No money or hardware transfers into the Main World.

#### GD-049.2 — Season history

Retain season results, titles, achievements and selected profile badges across resets. Economic state is world-specific; profiles may display season history.

### GD-050 — Configurable self-hosted worlds [Core]

World operators can configure speed, starting capital and era, incident frequency, NPC density, difficulty, season length and reset rules. Support small/private worlds with NPC fallback. Optional challenge seasons may adjust energy prices, address scarcity or incident patterns. Do not mix economies across independent worlds.

### GD-051 — Offline play and vacation [Core]

The simulation continues while players are offline. Vacation mode can pause new customer enquiries and delegate operations to staff and automation, but does not confer invulnerability. Long inactivity does not automatically delete accounts; contracts may expire. Provide a return summary, configurable notifications, quiet hours and escalation. Balance recovery so real-life absences do not irreversibly destroy progress. Exact protection and inactivity policies remain open.

### GD-052 — Monetization [Project policy]

Free self-hosting and a free-to-play official world; voluntary donations permitted. No real-money purchase of game currency or gameplay advantages; avoid advertising where possible. Optional later cosmetic purchases may include rack colours, RGB, room decoration, dashboard themes, profile frames and branding. Cosmetics must not affect capacity, performance or economic outcomes. No pay-to-win. Real project funding is separate from simulated in-game subscriptions.

### GD-053 — Domains and registrars [Proposed; Core/Later]

Virtual TLDs, registries, registration/renewal, transfers, resale, nameservers, DNSSEC and expiry. Domain registrars/resellers can be a specialization. Virtual domains are isolated from real DNS; registering one in-game does not acquire a real domain.

Basic domain search, registration, renewal, expiry and delegation are MVP scope; advanced transfers, resale, DNSSEC and registrar specialization are deferred unless explicitly included by MVP.md.

### GD-054 — Telephony and communications [Proposed; Later]

Introduce classic telephone services followed by VoIP, SIP trunks, virtual PBX, number management and hosted PBX/UCaaS, billed by usage or seats. Availability follows technology eras.

### GD-055 — Diagnostics and refurbishment [Proposed; Core/Later]

Diagnose failed hardware, repair/replace components, refurbish and resell with condition information. A refurbishment business is a possible specialization; model time, parts and achievable quality rather than detailed electronics repair.

### GD-056 — Development and test environments [Proposed; Core]

Support development, testing, staging and production infrastructure. Test configuration and updates before rollout to reduce risk at the expense of extra resources. Integrate with snapshots, change management and automation.

### GD-057 — Blueprints and marketplace [Proposed; Core/Later]

Save/share/sell complete infrastructure blueprints with bill of materials, logical topology, VLANs and supported configuration templates. Help beginners deploy working systems while allowing experts to monetize designs in virtual currency. Validate era, compatibility, costs and permissions before deployment.

### GD-058 — Public status pages [Core/Later]

Provide company status pages with current service state, historical availability, incidents and maintenance. Players can opt in to a real, publicly reachable, read-only page without requiring a game account, e.g. `https://status.homelab-tycoon.net/bifrost-cloud/`. A unique company or player slug identifies the page. Publish only explicitly approved simulation data; label it clearly as fictional infrastructure. Separate simulated status pages from actual game-server health. Proposed related public profile URLs: `https://profile.homelab-tycoon.net/racknerd/`. Exact URL routing, visibility controls, moderation and caching are architecture tasks. Public page exposure must never expose private logs, credentials or customer information.

Apply the five visibility levels in UI-041 and DM-046. Basic status publication is included as defined in MVP-028; advanced branding and reporting are later.

### GD-059 — Physical logistics [Proposed; Core/Later]

Transport hardware and spare parts between locations, maintain inventories and replacement stock, choose delivery services and express options. On-site spares reduce restoration time; delivery durations remain playable rather than real-world multi-day waits. Integrate physical backup transport.

### GD-060 — Insurance [Proposed; Later]

Optional policies cover defined hardware, natural-event or business interruption losses in return for recurring virtual premiums. Terms can vary with infrastructure quality, loss history, coverage and deductibles. Define exclusions and anti-abuse rules during balancing. Do not turn insurance into a mandatory administrative burden.

### GD-061 — Education Mode [Later]

Offer closed classroom and training worlds using the same authoritative simulation, with teacher-scoped administration, individual and group assignments, reusable scenarios, controlled fault injection, checkpoints and reset, configurable assessment criteria and learning progress. Cover hardware, networking, Linux-like administration, security, virtualization, storage, ITSM, economics and automation. Teachers may manage only assigned learning environments; protect student data and isolate educational economies from competitive worlds. Allow sharing of validated scenario packages and optional future Moodle integration. No separate simulation engine or MVP dependency.

## 4. Proposed delivery boundaries

These are a planning aid; `MVP.md` will define the accepted implementation scope.

| Horizon | Goal | Illustrative scope |
|---|---|---|
| MVP | One complete playable loop | One location, basic catalogue and assembly, era-appropriate router/switch/PC, logical filesystem and OS, simple networking/services, NPC contracts, money, monitoring and incidents, guided and manual interaction, persistent state, 2D rack and topology views; immersive 3D deferred |
| Core | A connected IT economy | Multiple sites, richer hardware/software, virtualization, backups, LiteBox/LiteWatch, SLAs, KPIs, marketplace, chat, players/companies, automation, world events, Discord, eras |
| Later | Advanced specializations and endgame | BGP/transit at scale, dynamic firms and acquisitions, seasonal worlds, manufacturing, energy, advanced datacentres, alternative locations, new sectors |
| Extension | Optional additional mechanics | Consensual security gameplay, air-gapped infrastructure and other separately approved additions |

Do not implement every design point in the first release. Design extension boundaries early without building unused systems. Retain the complete design as a backlog.

## 5. Cross-cutting requirements for subsequent design

- One authoritative simulation state; presentation and interface modes do not duplicate or bypass rules.
- Data-driven catalogues, era gating, compatibility, site types, event types and service definitions.
- Persistent real-time world with bounded, configurable processing; define tick precision, downtime recovery and scheduling in `SIMULATION.md`.
- Company and world isolation, scoped authorization, auditable financial transactions and service-access permissions.
- Deterministic or reproducible tests for economy, network dependencies, compatibility and incidents.
- Safe virtual CLI/playbook execution, not arbitrary execution of host commands or network requests.
- Separate real service health from simulated incidents and public status data.
- Proposed stack: Three.js, Python/FastAPI, PostgreSQL, WebSockets, Discord webhooks and Docker/Compose. Not yet an architectural commitment.

## 6. Open decisions and next documents

1. Confirm the remaining individually unapproved GD-053–057 and GD-059–060 proposals, and clarify whether fictional or real geographic names are preferred (current baseline: fictional geography inspired by real regions).
2. Define exact simulation clocks, era progression, tick/event resolution, offline processing and scaling behavior in `SIMULATION.md`.
3. Approve economy formulas, prices, initial conditions, SLA penalties, KPI weights and seasonal reward caps in a balancing specification.
4. Define authoritative state, API, database model, multiplayer authorization and safe simulated execution in `ARCHITECTURE.md`, `API.md` and `DATA_MODEL.md`.
5. Define navigation, mobile usability, 3D interactions, terminal and beginner assistance in `UI_DESIGN.md`.
6. Establish contributor and Codex rules, testing and CI in `AGENTS.md`, `CONTRIBUTING.md` and `TESTING.md`.
7. Define the first playable release and acceptance criteria in `MVP.md` and `ROADMAP.md`.

## 7. Project identity

- Repository: `Darkangel3010/Homelab-Tycoon`.
- Project code licence: GNU AGPL v3.0; documentation and asset licensing to be confirmed separately before release.
- Public domain ordered: `homelab-tycoon.net`; DNS/deployment not verified in this document.
- Visual previews are AI-generated concept art, not actual gameplay.
- English project documentation; multilingual game UI is a proposed direction.
- No code, commit, push or deployment is implied by this document.

> Your servers never sleep. Neither do your customers.
>
> Because apparently, managing infrastructure at work wasn't enough.
