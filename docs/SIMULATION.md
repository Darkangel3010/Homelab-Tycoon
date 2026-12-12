# Homelab Tycoon — Simulation Design Document

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

> Complexity in gameplay, simplicity in implementation.

| Document | Value |
|---|---|
| Version | 1.0.0 |
| Status | Pre-production design baseline |
| Project | [Homelab Tycoon](https://github.com/Darkangel3010/Homelab-Tycoon) |
| Related specification | [GAME_DESIGN.md](GAME_DESIGN.md) |

## 1. Purpose and conventions

This document specifies how the persistent virtual world behaves. It complements the game design rather than replacing it. The simulation is authoritative, server-side, data-driven and independent of presentation. Simulate outcomes and meaningful technical dependencies, not full operating systems, packet streams, physical processes or human behaviour. All infrastructure, funds, traffic, commands and vulnerabilities are virtual.

SIM-001 through SIM-050 are stable identifiers from the planning discussion. Subsections preserve additional decisions without renumbering. The agreed direction is the baseline; exact formulas, intervals, probabilities, thresholds and prices are provisional balancing parameters. SIM-045–050 were presented together and received positive overall feedback; their detailed implementation remains subject to architecture review. Nothing here implies that a feature has been implemented. Delivery horizons (MVP, Core, Later) are proposed, not release commitments.

## 2. Simulation clock and execution

### SIM-001 — Hybrid simulation engine [MVP]

Combine periodic ticks for resource utilisation and accumulated quantities, event-driven processing for state changes and incidents, and scheduled jobs for deliveries, backups, updates and billing. The server alone validates actions and determines the authoritative world state. Browser clients submit intentions and display results; they cannot assign balances, resources or elapsed time. The same rules serve GUI, terminal, automation and multiplayer. Persist state and publish committed changes to interested clients and notification adapters.

### SIM-002 — Simulation intervals [MVP]

Use separate configurable cadences according to the cost and urgency of each computation. Do not iterate over every entity for every tick. Skip irrelevant work (e.g. CPU usage for powered-off hardware) and recompute unchanged routing only when necessary.

| Process | Initial proposed cadence |
|---|---|
| Player actions, network configuration | Event-driven |
| CPU, RAM, traffic | 5 seconds |
| Temperature | 10 seconds |
| Energy consumption | 30 seconds |
| Wear, customer satisfaction | 5 minutes |
| Market development | 15 minutes |
| NPC business decisions | 15–60 minutes |
| Technology progression | Global schedule |

These intervals are not accuracy guarantees. SLA durations and task completion must use elapsed simulation time rather than counting ticks; critical transitions may occur between periodic samples.

Workers skip worlds with a locked world or clock row and continue processing other eligible worlds. A skipped world retains its elapsed credit and task deadlines.

### SIM-003 — Real, simulation and technology time [MVP/Core]

Distinguish wall-clock time, simulation time for operational/economic processes, and technology time for the global product timeline. The persistent main world advances while players are offline. Speed worlds use configurable multipliers; a fivefold speed does not require fivefold polling frequency. Technology advances on a global schedule augmented by research and milestones, with era-compatible hardware and software catalogues (GD-012, GD-013, GD-028). New players enter the current world era.

Proposed main-world technology pace: one technology year per 14 real days, starting at an illustrative 1998-equivalent era. Thus 2000 follows after 28 days, 2010 after 168 days, 2020 after 308 days, and 2040 after 588 days. This pace is adjustable. A 30-minute simulated delivery would take 6 real minutes at 5× speed; the exact relationship between billing periods and world clocks requires balancing. Technology years are not literal hardware operating hours.

MVP-004 proposes 2000 as the classic start; 1998 is an alternative illustrative era. Both require compatible starting content and are configurable; the clock example above is not a mandated default.

REV-014 applies technology pace changes prospectively. Settle accrued active
time at the previous rate and keep the exact fractional era position in the
same transaction as the change and its audit event. Technology pace and
simulation speed are independent. Preserve reached release thresholds across
configuration changes. A control on another host requires a source observation
taken after that particular request began. This applies to technology pace,
simulation speed, pause, resume, deactivation and reactivation. A delayed
commit of an earlier sample cannot authorize the change. Failed reconciliation
returns HTTP 503 and rolls back state, versions and audit entries.
Product lifecycle rules still apply.

### SIM-004 — Persistence and recovery [MVP]

For RM-003, committed publisher observations establish operational time.
Overlapping observations count once. A lifecycle or rate transition requires
a reconciled boundary. Ambiguous credit remains pending and the client can
retry a rejected change. PostgreSQL lock contention preserves the occurrence's
handler retry budget. See [clock recovery](SIMULATION_ENGINE.md#publication-and-recovery).

Persist world state, task deadlines and financial transactions across restarts. Completed transactions must not be repeated during recovery. Planned maintenance may pause a world. Real game-server downtime must not count as simulated SLA violations. Define consistent pause/resume and recovery semantics; the exact catch-up policy remains open. Recovery must not create duplicate deliveries, charges or rewards.

## 3. Resources and facilities

### SIM-005 — Resource calculation [MVP]

Represent CPU capacity by architecture, core count and a relative performance index; RAM by capacity and demand; storage by capacity, throughput and IOPS; networks by throughput and latency; GPUs by compute capacity and VRAM. Services declare baseline and workload-dependent demand. Power and cooling are derived from operating conditions. Track requested versus served demand so overload remains visible even when utilisation is capped. Any constrained resource can reduce service quality; no need to emulate machine instructions.

An illustrative web workload uses CPU demand 8 + 0.32 × concurrent users (percent of example capacity), RAM 2 + 0.045 × users (GB), storage 100 + 12 × users (IOPS), and network 2.5 × users (Mbit/s). These are example coefficients only, not universal service formulas. For a basic prototype, the worst demand/capacity ratio can drive a bounded quality estimate; explicit failures and service dependencies take precedence.

### SIM-006 — Dynamic workload profiles [Core]

Customer profiles generate time-varying demand: office workloads peak during working hours, gaming in evenings/weekends, backups at night, AI training may remain consistently high, and industrial workloads follow shifts. Shops, news and releases can experience spikes. Add seasonal and event-driven demand. Overcommitment is useful when peaks do not coincide, but correlated demand can overload shared capacity. Use aggregate workload profiles rather than simulating individual users.

### SIM-007 — Resource priorities and reservations [Core]

Support best effort, low, normal, high and guaranteed service classes. Apply priorities to shared compute, storage and network capacity during contention. Guaranteed capacity is genuinely reserved and must not be sold twice; exclusive resources remain unavailable to unrelated tenants even when idle (GD-039, GD-045). Distinguish reservations from actual utilisation and allow oversubscription of non-guaranteed capacity. Exact allocation and fairness policies remain to be defined.

### SIM-008 — Power consumption [MVP]

Hardware definitions include off, standby, idle and load-dependent power. Example server profile: 0 W off, 8 W standby, 85 W idle and 245 W at full load, with linear interpolation as a first approximation. Aggregate equipment and infrastructure power without double counting PSU losses or cooling. Energy in kWh is integrated from kW over simulated operating hours; cost follows the applicable tariff. For an illustrative PUE-based model, total facility power = IT power × PUE. If explicit facility loads are modelled, calculate PUE from those loads instead of adding it again. Distinguish instantaneous power (W/kW) from energy (Wh/kWh).

### SIM-009 — Temperature and cooling [MVP/Core]

Use a simplified room-level thermal model driven by equipment heat, ambient conditions, season and cooling capacity. Hot/cold aisle layout improves cooling efficiency. Do not simulate individual device positions, airflow, thermal hotspots or detailed thermodynamics. Device-specific thresholds yield normal operation, increased fan demand, accelerated wear, thermal throttling and emergency shutdown. The simplified model must reward adequate cooling and sensible facility design. Exact thermal formulas are balancing work.

### SIM-010 — Electrical distribution [Core]

Represent site connection limits, circuits, breakers, PDUs, A/B supplies, UPS capacity, generator capacity and fuel, and later on-site generation. Circuit or PDU overload may interrupt attached equipment. Backup sources have finite capacity and runtime; dual feeds only provide redundancy when their upstream dependencies are sufficiently independent. Simulate power availability and aggregate consumption, not detailed electrical engineering. Future energy/heat sales use the same resource accounting (GD-031–033).

## 4. Reliability and hardware lifecycle

### SIM-011 — Hardware wear [MVP/Core]

Each relevant component has a bounded health state (0–100%) influenced by age, operating hours, workload, temperature, product quality and maintenance. Wear progresses according to elapsed simulation time. Maintenance reduces applicable risks but cannot reverse all physical ageing. New hardware is not immune to failures. Avoid per-tick rounding artefacts and retain enough precision for slow accumulation.

### SIM-012 — Diagnostics and early warning [Core]

Expose applicable SMART-like status, operating hours, health estimates, temperature and risk warnings through device diagnostics and LiteWatch. Warning signals may precede a failure but are not guaranteed. The authoritative health state and what monitoring reveals may differ. Monitoring offers an advantage without automatically disclosing the exact next failure or hidden cause. Use fictional diagnostic examples consistent with the relevant device and era.

### SIM-013 — Failure probabilities [Core]

Distinguish soft failures (restart or software correction), degraded operation, and hard failures (repair/replacement). Derive risk from component health, operating conditions, reliability profile and controlled randomness. Manufacturers and series may have distinct reliability. Exact probabilities are not yet approved. When probabilities are defined per unit time, preserve comparable risk across tick lengths and world speeds rather than rolling an unchanged chance every tick.

### SIM-014 — Product quality and series [Core]

Support budget, consumer, prosumer, enterprise and mission-critical product classes as illustrative catalogue categories. Reliability, suitability for continuous operation, price and efficiency vary by model and production series, not only manufacturer. Premium products can have defective batches. Generate recall, firmware and warranty events or replacement programmes; report relevant news through The Daily Packet and applicable installed-device alerts through LiteWatch. Brand and product names remain fictional.

### SIM-015 — Repair and maintenance [Core]

Support restart, cleaning, preventive maintenance, replacement, repair, RMA and refurbishment as distinct actions with cost, duration and applicable outcomes. Cleaning improves relevant cooling conditions; component replacement replaces the affected item; refurbishment may restore some condition but should not erase unrelated age or risk. Warranty and stock availability affect cost and lead time. Avoid detailed repair-shop mechanics unless they provide gameplay value.

## 5. Network simulation

### SIM-016 — Network graph and convergence [MVP/Core]

Model devices/interfaces and physical or logical connections as a graph. Connections have capacity, current load, latency, loss, status and shared risk references. VLANs, routing and security policy constrain reachability; a physical path alone is insufficient. Determine valid paths and bottlenecks and invalidate only affected areas after changes. Simulate routing convergence delays and faster detection/failover where supported. No full routing daemon or real packet forwarding is required.

### SIM-017 — Layer 2 switching [MVP/Core]

Model access and trunk ports, VLAN membership/tagging, simplified MAC learning, STP/RSTP, LACP, MTU, port security and PoE. Loops can cause aggregate broadcast storms and degraded service; STP may block redundant paths to prevent them. Link aggregation adds aggregate capacity and redundancy subject to member state; a single flow need not receive the entire bundle capacity. Keep forwarding and learning abstract and era-/device-dependent.

### SIM-018 — Layer 3 routing [Core]

Support static routes and simplified RIP, OSPF, IS-IS, BGP, BFD, VRRP, VRF and ECMP according to era and device capabilities. Model connected networks, route reachability, relevant costs, policy and convergence. BGP uses AS paths and peering/transit policy; VRFs isolate routing domains; VRRP provides gateway failover; BFD accelerates detection rather than selecting routes. Avoid implementing complete protocol state machines. Introduce advanced protocols incrementally after basic routing works.

### SIM-019 — Network diagnostics [MVP/Core]

Generate virtual ping, traceroute, dig/nslookup, interface status, routes, VLAN/MAC/STP and BGP summary outputs from authoritative simulated state. Commands are device-specific and subject to permissions and management reachability. Diagnostics reflect the current observable state, not hidden incident causes. They must never execute host shell commands or probe real networks. Virtual packet diagnosis is specified under SIM-020.

### SIM-020 — Aggregate traffic and packet diagnosis [Core]

Represent traffic flows with source, destination, protocol/ports, requested data rate, priority and valid path. Allocate bandwidth and account for latency, loss, QoS, filtering and billing in aggregate. Support virtual tcpdump and a Wireshark-like viewer with representative synthetic packet/handshake records derived from the simulated state (e.g. DNS/DHCP failures), not actual packet capture. Clearly identify synthetic traces. No real packet-level engine is needed.

### SIM-021 — Wireless networking [Core]

Use simplified coverage and interference, influenced by standard, band, channel, distance, transmit power, number of clients and security settings. Support SSIDs, VLAN mapping, guest networks, controllers and roaming where available. Abstract coverage into areas; do not model detailed wall materials or radio propagation. Wireless capacity is shared and depends on active clients and interference.

### SIM-022 — Firewall and network security [MVP/Core]

Apply simplified stateful/stateless filtering, ACLs, zones, NAT, port forwarding, VPN and later IDS/IPS/DDoS mitigation to simulated flows. Consider rule ordering, translation and applicable direction; deny traffic when policy disallows it. Security processing has capacity costs, potentially lowering throughput. System-generated security incidents only at launch; no hostile player-to-player attacks (GD-021). Do not implement real exploit execution.

### SIM-023 — Network hardware performance [Core]

Catalogue devices with applicable port speeds, switching/routing/firewall/IPS throughput, session limits, routing/MAC-table capacities and PoE budgets. Use aggregate thresholds to constrain service rather than emulating hardware internals. Link speed does not imply equal firewall or routing throughput. Device class and enabled features affect effective limits.

### SIM-024 — Cabling and transceivers [MVP/Core]

Represent copper Ethernet, singlemode/multimode fibre, DAC/AOC, coaxial, telephone, wireless/radio and serial management links as appropriate to the era. Use structured compatibility rules for connector, supported rate, reach and transceiver type. Vendor-specific module restrictions may be a simple compatibility flag/rule. Avoid exhaustive standards generations and optical physics. Beginner assistants select compatible options; expert players may choose manually.

## 6. Services and dependencies

### SIM-025 — Software service model [MVP]

Services declare resource demand, configuration, dependencies, capacity, version, licence and process state (running, stopped, degraded, failed). Evaluate functional configuration separately from process status. For DNS, verify reachability, records and resources instead of processing every request. Use the same approach for web, DHCP, databases, mail and other services. Shared catalogue definitions and virtual file/configuration state must support GUI, terminal and automation.

### SIM-026 — Dependency propagation [MVP/Core]

Maintain explicit dependencies among services, network paths, hosts, storage, electricity and external providers. Propagate changes through affected dependencies and support alternative/redundant dependencies rather than treating every dependency as mandatory. For example, a shop may require a web service, database, DNS and storage; failure of a shared dependency can affect multiple customers. Prevent endless recomputation in cyclic dependency structures. Reuse the model for physical shared-risk groups, LiteBox and incident correlation.

### SIM-027 — Service quality and status [MVP]

Derive a central service-quality result with operational, degraded, partial outage and major outage states. A running process may be unreachable, misconfigured or overloaded. Use one quality/status model for LiteWatch, tickets, SLA accounting, public status pages and Discord; each consumer receives only permitted and observable data. Exact status thresholds and partial-outage accounting remain configurable balancing decisions.

## 7. Economy and NPCs

### SIM-028 — Economy and transactions [MVP]

Revenue: contracts, jobs, hardware/software sales, infrastructure rental, services and later energy sales. Costs: energy, connectivity, hardware, software, facilities, staff, maintenance, loans and insurance. Separate personal, company and joint-venture accounts. Each transaction has a unique identifier and an auditable record. Transfers must conserve funds except for explicit sources/sinks in the game economy. No permanent financial game over; recovery opportunities remain available (GD-006). No tax, VAT or country-specific accounting simulation.

### SIM-029 — Billing [MVP/Core]

Support one-off, recurring, usage-based, reserved-capacity and success-based billing. Accumulate metered usage and settle it in defined periods instead of creating a transaction on every sample. Exclusive resources are billed according to reservations even when unused. Billing and refunds must be restart-safe and must not charge twice. Currency precision, rounding, credit terms and period lengths are architecture/balancing decisions.

### SIM-030 — Supply and demand [Core]

Market conditions depend on supply, demand, geography, era and global events. NPCs adjust prices within configurable bounds; players choose their own prices. Maintain basic NPC supply and prevent market dynamics from permanently blocking recovery or access to essentials. Do not require a complete real-world economic model. Detailed pricing curves and anti-manipulation rules remain open.

### SIM-031 — Financial forecasts [Core]

Present estimated income, recurring expenses and expected net result over a selected simulated time window. Show the projected operating-cost impact of new equipment and services. Base forecasts on known tariffs, contracts and expected load; explicitly label assumptions and exclude unknown future incidents. Provide beginner-friendly breakdowns rather than full accounting statements. Example: 2,450 in revenue minus 1,820 in expenses yields 630 in projected surplus, in virtual currency.

### SIM-032 — NPC behaviour [Core]

NPC companies follow the same basic economy and relevant infrastructure constraints, with cheaper aggregate simulation. Rule-based profiles include conservative, aggressive, budget, premium, innovative and sustainable. Vary risk appetite, pricing, investment, maintenance and technology adoption. No LLM is required. NPC decisions must not bypass fundamental resource and financial constraints merely because they are automated.

### SIM-033 — Dynamic markets and company population [Core]

Periodically evaluate regional demand, supply, competition and technology trends. Create new NPC firms at irregular intervals when opportunities arise; existing firms can expand, merge, become unprofitable, close or offer themselves for sale. Preserve baseline availability and tune NPC population to world activity. Player and NPC acquisitions follow agreed review rules (GD-046–047). Avoid creating companies solely at the moment of sale; they should have an economic history where practical.

### SIM-034 — Event generation [Core]

Events can target a component, device, site, company, region or entire world. Examples include disk failure, PSU failure, power outage, licence changes, regional blackout and global vulnerability or supply crisis. Define event probability, severity, duration, applicability and effects. Global events propagate through actual shared dependencies, not arbitrary lists of players. Keep random, player-caused and cascading effects distinguishable.

### SIM-035 — Fairness and randomness [Core]

Reduce clustering of unrelated severe random events, especially for newcomers. Reward maintenance and independent redundancy. Regional/global events still affect genuinely exposed locations; self-caused failures and resulting cascades are not magically suppressed. Preserve recovery paths after bad luck. Define severity/cooldown rules and the newcomer protection period during balancing. Do not hide an infrastructure flaw just to make a player lucky.

## 8. Operations and alerting

### SIM-036 — Incident management [Core]

Separate metrics, events, alerts and incidents. Brief CPU peaks may be metrics only; sustained overload can warn; predictive disk failures can create preventive tickets; unreachable services can create incidents. Correlate related failures into a major incident instead of creating hundreds of unrelated tickets. Record timeline, state, scope, ownership and resolution. A ticket closing does not by itself restore service.

#### SIM-036.1 — Cross-company incident correlation

One shared incident has one immutable global identifier. Each affected player/company sees its own impact and responsibility, with its display name appended to the visible reference (e.g. INC-00842-BIFROST). Use immutable internal identifiers, not mutable names, for relationships and access control. Company-specific views include affected resources, SLAs and local actions; they do not disclose competitors' private infrastructure. Update linked views when the global event ends, but retain unresolved local issues. Correlation should avoid duplicate ticket floods while preserving separate ownership and accounting.

### SIM-037 — Escalation and remediation [Core]

Allow configurable escalation from LiteWatch detection and event correlation to runbooks, NPC staff and the player. A sample chain attempts automated recovery, verifies the outcome, assigns an unresolved incident to qualified staff, then escalates to Discord or another selected channel. Respect permissions, retry limits, task queues and escalation delays. Automatic remediation should not repeatedly restart or modify healthy systems. The player can configure or override escalation within their authority.

### SIM-038 — SLA and KPI calculation [Core]

Measure contract-relevant availability, duration/severity of degradation, customer scope, maintenance exclusions, first response and restoration times. Apply the customer's agreed terms, compensation and reputation effects. Measure actual service restoration, not merely ticket closure. Real hosting outages of the game itself do not count as virtual downtime. Support GD-016 operational KPIs (response/restoration times, resolution completeness, reopen rate, SLA compliance, availability, CSAT/NPS). Exact weighting, partial outage rules, measurement windows and minimum sample sizes remain open. A simple availability measure is eligible available time divided by eligible observation time; define eligibility and degraded-service treatment explicitly before implementation.

### SIM-039 — Observability and detection [Core]

Separate authoritative world truth from player-visible evidence. Without monitoring, a customer may report the first symptom. ICMP reveals reachability; SNMP can reveal interface state; agents expose service/resource metrics; logs and dependency mapping help identify probable causes. LiteWatch plans and installed capabilities (GD-025) determine observation coverage and frequency. Beginner mode provides explanatory help, not a different underlying simulation. Never expose hidden cause data simply because the engine knows it.

### SIM-040 — Notification adapters [MVP/Core]

Provide a modular notification interface. In-game notifications are foundational; Discord formatted embeds, email, browser push and generic webhooks are high-priority integrations. Telegram, ntfy, Gotify and Matrix are later candidates. Channels are opt-in/configurable by event type, severity, company and escalation level, with grouping, quiet hours, deduplication and recovery messages. Discord alerts should include incident reference, company/site, known cause or symptom, affected dependencies, capacity, backup-power state/runtime when known, customer/SLA impact and links to the game. Interactive acknowledgement is a later bot capability, not a plain webhook feature. External delivery failures must not block simulation. Protect private data and webhook credentials; outbound integration security is an architecture requirement.

## 9. Tasks, personnel and changes

### SIM-041 — NPC employees [Core]

Employees have skills, experience, working hours, utilisation, reliability and qualifications. Assign tasks according to permission, availability and competence. Skill affects completion time and quality; qualified workers may satisfy premium customer requirements. NPC staff can act offline through permitted workflows. Combine personnel with automation. Omit detailed personal moods, leave applications and HR bureaucracy; costs and availability suffice.

### SIM-042 — Task scheduling [MVP]

Use a shared model for long-running actions: installation, delivery, backup, updates, migration, repair and employee work. Record start/due times, progress, priority, required resources, dependencies and applicable pause/cancel rules. Persist tasks across restarts. Prevent conflicting actions or double allocation of resources. Cancellation consequences depend on the task; an already completed purchase cannot simply be erased. Immediate commands need not become long-running jobs.

### SIM-043 — Change risk [Core]

Changes have different potential impacts (DNS record change, RAM upgrade, OS upgrade, core firmware, storage migration). Risk derives from compatibility, preparation, redundancy and known defects. Record relevant changes and resulting incidents. NPC employees may make skill-dependent mistakes. Correct player actions must not fail because of arbitrary dice rolls; existing hardware, software or environmental problems may still affect the result. Reward preparation and expertise.

### SIM-044 — Validation, test and rollback [Core]

Provide syntax/compatibility validation, isolated test environments, snapshots and supported rollback paths. Validation does not guarantee production behaviour. Test environments consume resources as appropriate; snapshots preserve applicable prior state, not unrelated economy or global time. Some changes require recovery rather than simple reversal (e.g. failed firmware update). Maintain the distinction between correct actions and pre-existing failure conditions from SIM-043.

## 10. Scale, reproducibility and world administration

### SIM-045 — Performance and aggregation [MVP/Core]

Avoid unnecessary work: powered-off devices use minimal processing, idle devices reduced processing, active services regular updates, and changed dependencies targeted recalculation. NPC infrastructure may use coarse aggregation provided economic and technical outcomes remain consistent. Rendering does not drive simulation. A large virtual datacenter (illustratively 10,000 servers) is a design motivation, not a verified capacity target. Establish measured load-test budgets during architecture design before promising scale.

### SIM-046 — Reproducibility [MVP]

Use controlled pseudo-random streams and persist seeds/state or generated outcomes as needed. Reproduce failures and compare balancing with recorded inputs, time, configuration/catalogue versions and event ordering. A seed alone is insufficient if processing order differs. Support deterministic automated tests and debugging without exposing exploitable future random outcomes to players.

### SIM-047 — World simulation profiles [Core]

Offer configurable Relaxed, Standard and Hardcore profiles for world operators. Relaxed may have rarer failures, slower wear, lower economic pressure, more tolerant customers and higher starting capital; Hardcore reverses these tendencies. Standard is the reference balancing profile. Profiles affect the world rules; Beginner/Advanced/Expert modes affect assistance and presentation only. Players in one world share the same underlying rules. Exact profile parameters are provisional.

### SIM-048 — Historical data and retention [Core]

Proposed metric resolutions: five seconds for the latest hour, one minute up to 24 hours, fifteen minutes up to 30 days, and daily aggregates thereafter. Keep only the resolution required for gameplay and diagnostics. LiteWatch subscription/installation limits govern player-visible history, independently of internal accounting needs. Preserve required financial, contract, achievement and important incident records separately. Aggregation must not erase SLA outage durations or misrepresent peaks; exact retention and storage budgets remain open.

### SIM-049 — World administration [Core]

Provide a separate operator interface for real server health, simulation load, event management, diagnostics and balancing controls. Administrative actions are authorised and audited; operators must not silently favour their companies. Clearly separate real platform monitoring from fictional infrastructure monitoring. Changes to live rules should be versioned and their effective time recorded. Detailed roles and operational tooling belong in the architecture and security specifications.

### SIM-050 — Sandbox worlds [Later]

Provide isolated test worlds with unlimited virtual funds, selectable technology era, manual fault injection, adjustable speed and pause. Sandbox results do not affect public leaderboards, main-world economy or seasonal rewards. Players may experiment with designs before deploying them in production worlds. Developers can use controlled scenarios for integration and regression tests. Isolation and data-copy rules must prevent resource or financial transfer into competitive worlds.

MVP includes isolated developer/test worlds and private worlds (MVP-003, DEV-014). The richer player-facing resettable sandbox, unlimited funds and fault-injection product are deferred; development fixtures must never affect competitive worlds.

## 11. Cross-cutting invariants and test scenarios

The following are derived engineering guardrails for architecture review, not additional numbered gameplay decisions.

- One authoritative state; UI modes must produce equivalent valid outcomes for the same configuration.
- Units and time domains are explicit; changing tick length must not multiply energy charges or failure risk.
- Transactions, task completion and external notification delivery need appropriate deduplication and recovery semantics.
- Resource reservations, ownership and permissions apply across all interfaces and companies.
- Observability is not omniscience; public views and external alerts disclose only authorised information.
- Virtual terminals, playbooks and traces never execute real host commands or network operations.
- Data-driven catalogues, compatibility, era gates, service profiles, event types and parameters should be extensible without implementing unused endgame systems.

| Scenario | Expected behaviour |
|---|---|
| Close browser during installation | Task continues on server and completes once |
| Restart game server during billing | No duplicate charge; no fictional SLA penalty from actual downtime |
| Increase simulation speed | Due times and metered quantities advance consistently |
| Correct VLAN vs incorrect VLAN | Reachability reflects configuration; correct action has no arbitrary failure |
| Shared fibre duct severed | All dependent links fail; independent paths may recover after convergence |
| Regional blackout | Only exposed facilities/providers fail or enter backup mode; remaining uplinks may saturate |
| Overcommitted host or ISP | Contention reduces service quality while valid reservations are protected |
| Unused exclusive rack capacity | Cannot be rented to a different customer |
| Disk warning without monitoring | Hidden warning is not automatically disclosed to the player |
| Correlated regional incident | One global incident, company-scoped views and separate SLA accounting |
| Partial remediation | Unresolved local fault remains open after common incident recovery |
| Sandbox transaction | Does not modify main-world money or ranking |
| Identical recorded test inputs | Reproducible simulation outcomes under supported deterministic conditions |

## 12. Outstanding decisions and next documents

1. Confirm exact clock mappings, pause/catch-up behaviour, technology schedule and event ordering.
2. Define resource allocation, service quality, wear, thermal, market, risk and KPI formulas in a balancing specification; approve all numerical defaults separately.
3. Choose process boundaries, scheduler, persistence, transaction model, dependency representation, event delivery and scaling strategy in `ARCHITECTURE.md`.
4. Define entity schemas, stable identifiers, tenant isolation, virtual execution safety and API contracts in `DATA_MODEL.md` and `API.md`.
5. Define notification transport security, retry limits and privacy; specify real platform versus simulated monitoring.
6. Establish reproducibility, load testing and scenario acceptance criteria in `TESTING.md`.
7. Approve MVP scope and roadmap separately. Start with a minimal playable loop; advanced multiplayer, energy, underwater facilities and other endgame mechanics remain extensions until prioritised.

No code, commit, push or deployment is implied by this document.

> Because apparently, managing infrastructure at work wasn't enough.
