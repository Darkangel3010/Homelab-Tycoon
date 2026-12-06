# Homelab Tycoon — UI Design Specification

Specification baseline v1.0 — see [SPECIFICATION.md](SPECIFICATION.md) for scope precedence and review status.

**Version:** 1.0.0  
**Status:** Approved design decisions; implementation details and examples remain provisional.  
**Scope:** UI-001–UI-050  
**Related documents:** GAME_DESIGN.md, SIMULATION.md, ARCHITECTURE.md, DATA_MODEL.md, API.md

The interface is a client of the authoritative game API. All presentation modes use the same simulation, permissions and economic rules. This document describes the target experience, not a commitment to implement every feature in the MVP. English and German are initial supported languages; additional translations should remain possible.

## Foundation and navigation

### UI-001 — Basic design
Combine a modern infrastructure management interface with a tycoon game. Provide light and dark themes, customizable dashboards, consistent icons and semantic status indicators, compact and comfortable density options, and restrained animation. The interface should feel like a game while retaining the usability of professional IT tools.

### UI-002 — Presentation modes
- **Lite:** tables, simple charts and reduced animation for mobile and older hardware.
- **Standard:** interactive topology, rack graphics and full dashboards.
- **Immersive:** optional navigable 3D data centers and animated infrastructure.

All modes expose equivalent core actions and information. Graphics quality confers no gameplay advantage. The 3D experience is an enhancement, not a required interaction path.

### UI-003 — Main navigation
Provide a collapsible and customizable navigation area for Dashboard, My Companies, Infrastructure, LiteBox, LiteWatch, LiteVault, LiteOps, Service Desk, Marketplace, Finance, World Map, The Daily Packet, Community, Achievements and Settings. Respect world feature availability, technology era and permissions; explain unavailable functions where useful without revealing hidden content.

RM-002 world selection shows entry, invitation redemption, or application actions according to the server-provided enrollment state. World administration provides localized controls for policy, invitations and application decisions within the administrator’s scope. See REV-013.

### UI-004 — Global status bar
Keep active world, simulation date/time, active player/company context, wallet balance, infrastructure availability and open/critical ticket counts readily accessible. Provide entry points for search, terminal, chat, notifications and account settings. Clearly distinguish personal and company balances, and simulated time from real time where relevant.

### UI-005 — Custom dashboards
Provide movable, resizable and savable widgets for device health, CPU, memory, storage, energy, traffic, incidents and other authorized metrics. Support personal layouts and, later, community sharing through the marketplace. Widgets use the API and respect data freshness and permission boundaries.

### UI-006 — Workspaces
Allow multiple saved workspaces, including NOC, SOC, Operations, Management, Service Desk and Homelab presets. Players can create their own and switch quickly. Preserve relevant layouts and context without leaking data between companies or worlds.

### UI-007 — Global search and command palette
Provide a keyboard-accessible command palette, initially proposed as Ctrl+K, for finding devices, tickets, sites and actions. Offer contextual actions such as opening a terminal, viewing monitoring or related incidents. Search only authorized resources and distinguish navigation from state-changing commands.

### UI-008 — Keyboard-first and shortcut management
All core workflows must be operable without a mouse, including rack installation, wiring and topology operations. Provide editable shortcuts, duplicate-binding detection, warnings for known browser/OS conflicts, per-shortcut disabling, reset to defaults, import/export of personal shortcut profiles and support for different keyboard layouts. Context-specific shortcuts must preserve terminal semantics (e.g. Ctrl+C interrupts a simulated process). Browser-reserved combinations cannot always be intercepted; offer alternatives.

Illustrative defaults: Ctrl+K command palette; Alt+1–5 dashboard/infrastructure/LiteBox/LiteWatch/Service Desk; Alt+T terminal; Alt+N notifications; Ctrl+Enter confirm where appropriate; Escape close; ? shortcut help. These defaults are provisional. Destructive or financial actions retain appropriate confirmation and validation.

### UI-009 — Workspace window manager
Support tabs, split views, multiple terminals, movable/resizable panels, saved arrangements and fullscreen views. Provide keyboard equivalents to pointer-based window operations. Advanced layouts may be delivered incrementally.

### UI-010 — Terminal management
Support multiple simulated SSH and console sessions, terminal tabs, search, command history and adjustable font size. Clearly label device, company and world context. Sessions are simulations, not arbitrary access to real server shells.

### UI-011 — Accessibility
Provide screen-reader-compatible controls, visible keyboard focus, scalable text, color-independent status semantics and reduced-motion options. Preserve focus during dialogs and updates. Graphical views require accessible alternatives for their essential information and actions.

### UI-012 — Progressive Web App
Support installation as a PWA with app icon, standalone display and optional push notifications where supported. The server simulation continues independently of the browser. Do not imply offline changes have been applied; connection recovery follows UI-049.

## Infrastructure and diagnostics

### UI-013 — Infrastructure views
Offer inventory tables, physical infrastructure, logical topology, dependency graphs, geographic views, racks and optional 3D views. All views share canonical resource identifiers and authoritative data; avoid separate inventories for each representation.

### UI-014 — Interactive rack view
Show front/rear views, rack units, free space, equipment, LEDs, network and power connectors, temperature and power draw. Support drag-and-drop and keyboard/form-based placement. Validate capacity and compatibility via the API. Example: a 12U rack with switches, firewall, hypervisors, storage and UPS.

### UI-015 — Interactive network topology
Provide selectable physical and logical layers: Layer 1, Layer 2, Layer 3, BGP, VLANs, VRFs and service dependencies. Highlight active, degraded and interrupted paths using labels or line styles in addition to colors. Support traffic-path highlighting and authorized device drill-downs. Offer an equivalent accessible list or table.

### UI-016 — Virtual cabling
Provide a connection assistant for selecting endpoints, port types, free ports, transceiver compatibility, cable type/length, supported speed and power constraints. The simulation may permit physically possible but technically inappropriate connections, producing modeled faults. Explain warnings without silently correcting the player's decisions.

### UI-017 — Device inspector
Selecting a device exposes hardware, configuration, interfaces, metrics, logs, vulnerabilities, history and related tickets. Provide direct links to LiteBox, LiteWatch, LiteVault, LiteOps and the terminal when authorized. Preserve selection and context across related views.

### UI-018 — Hardware configurator
Support assembly of PCs, servers, storage systems and modular network equipment using compatible chassis, mainboards, CPUs, RAM, drives, network cards and power supplies as appropriate. Show price, compatibility and estimated consumption. Save configurations as blueprints, order multiple units and share approved blueprints. Actual catalog availability follows the technology era.

### UI-019 — Hardware comparison
Compare multiple products by technical specifications, condition, warranty, purchase price, power consumption and estimated operating costs/TCO. Clearly label assumptions and estimates; distinguish new and used hardware.

### UI-020 — IPAM interface
LiteBox provides hierarchical IPv4/IPv6 prefixes, utilization, free subnet discovery, reservations, VLANs, VRFs and conflict detection. Respect the central world registry and delegated visibility defined in DM-012; private address overlap in separate routing contexts is valid. Do not disclose another tenant's internal allocations.

### UI-021 — Virtual operating systems
Expose relevant simulated interfaces by system type: desktop UI, Linux terminal, network CLI/web UI, firewall management UI, hypervisor console and storage dashboard. These are modeled experiences rather than full real operating systems. Available commands and actions depend on the installed virtual product and era.

### UI-022 — Log explorer
LiteWatch offers filterable logs, severity, timestamps, live tailing, saved searches and links to resources and incidents. Show only collected and authorized data. Distinguish stale/disconnected streams and avoid exposing secrets. Example queries and syntax are provisional.

### UI-023 — Historical troubleshooting
Provide a read-only timeline to reconstruct failures, prior configurations, routing changes, service impacts and automation executions. Historical depth depends on monitoring coverage and retained data. This is diagnostic time travel, not a rollback of the live world.

## Operations and business management

### UI-024 — Service Desk
Support ticket tables and Kanban boards with status, priorities, SLA timers, assignments, comments, affected devices and customers. Provide keyboard alternatives to moving cards. Keep shared incident references consistent with the data model.

### UI-025 — Major incident dashboard
Show affected customers/services, incident duration, estimated SLA risk and event timeline. Provide a shared communication view for authorized staff and partner companies. Distinguish observed impact from estimates and prevent exposure of unrelated tenant information.

### UI-026 — Change management
Provide a calendar of planned changes and maintenance windows, affected services, risk assessments, approvals, configuration diffs and rollback plans. Keep the workflow optional for small homelabs unless applicable contracts or world rules require it.

### UI-027 — Financial dashboard
Show income, expenses, profit, margin, expense categories and historical development. Separate personal, company and authorized consolidated holding views. Use the authoritative ledger and fictional currencies; label reporting periods and distinguish forecasts from realized values.

### UI-028 — Capacity planning
Show physical, allocated, reserved and used resources where applicable: rack units, power, cooling, storage, bandwidth and address space. Provide utilization thresholds and growth forecasts based on historical demand and reservations when sufficient data exists. Explain overcommit and unavailable forecasts.

### UI-029 — What-if planning
Allow hypothetical infrastructure investments without purchasing or modifying live resources. Examples include adding servers, checking cooling headroom, estimating solar payback, comparing hardware efficiency and assessing customer capacity. Results are estimates based on a snapshot of the current simulation, not guaranteed outcomes. Applying a plan requires explicit confirmation and fresh validation.

### UI-030 — Notes and documentation
Provide Markdown notes, checklists, personal tasks and links to devices, tickets and sites. Support private notes and shared company documentation with explicit access controls. Render user content safely.

## Marketplace, logistics and world

### UI-031 — Marketplace
Organize hardware, software, connectivity, hosting, real estate, community content and services into categories. Filter by price, condition, delivery time, seller rating and technical properties where applicable. Distinguish new/used goods and player/NPC offers when relevant. Purchases follow authoritative marketplace rules.

### UI-032 — Orders and logistics
Show order confirmation, payment, preparation, transit, delivery and inventory availability, with estimated arrival. Support destination assignment and views for returns, repairs and warranty cases. Clearly show delayed or failed shipments and distinguish estimated arrival from confirmed delivery.

### UI-033 — Interactive world map and shipment tracking
Provide layers for regions/cities, own and publicly visible data centers, fiber routes, internet exchanges, energy supply/prices, land prices, demand, weather and regional risks. Respect visibility permissions.

Include a small collapsible shipment-tracking bar whenever authorized open deliveries exist. Show active shipment count, order reference, contents summary, state, estimated arrival and progress. Selecting a shipment highlights its route and approximate position on the map. Provide company and destination filters, delay indicators and optional delivery notification sound. Hide the bar when no open shipments exist. Position and progress derive from the simplified logistics model; individual vehicles need not be fully simulated. Truck, ship, rail and air transport visuals are possible later extensions. Tracking is also accessible from the order details and via keyboard/list controls.

### UI-034 — Technology timeline
Display released technologies, product lifecycle and announced developments on an interactive timeline. Use the authoritative technology catalog rather than hardcoded illustrative release years. Respect world era and undisclosed future content.

### UI-035 — The Daily Packet
Present a fictional IT newspaper covering technology, infrastructure incidents, market developments and business news. Generate articles from actual world events and publicly visible player activity. Clearly distinguish in-game news from real-world information.

### UI-036 — Company organization chart
Visualize holdings, subsidiaries, departments and employees. Provide authorized access to ownership, permissions, financial data and company statistics. Represent shared ownership accurately rather than assuming every company has a single parent.

### UI-037 — Staff management
Show employee skills, certifications, salary, tasks, working hours and training progress. Support staff development from junior to senior roles and assignment of work according to the simulation and company permissions.

## Communication, profiles and progression

### UI-038 — Notification center
Group notifications into infrastructure/incidents, orders/deliveries, finance/contracts, security, community/news and technology releases. Allow category priorities, muting and external notification preferences. Preserve read and acknowledgment state where applicable.

### UI-039 — Chat and communication
Support world, company, clan and private group channels plus direct messages. Allow links to devices, tickets, offers and configurations without granting access to the linked resource. Include moderation, reporting and blocking consistent with the community API.

### UI-040 — Community profiles
Provide opt-in public profiles with player title, membership, companies, achievements and certifications as selected by the player. Allow pinned achievements and customizable presentation. Do not publish private infrastructure or personal account information by default.

### UI-041 — Internal and external status pages
Allow multiple independently configured status pages per company, with logo, theme, service states, maintenance announcements and availability history. Visibility is explicitly selectable per page and service:

| Visibility | Audience |
|---|---|
| Private | Creator only |
| Internal | Authorized company staff |
| Restricted | Selected customers and partners |
| World Public | Players in the relevant world |
| External Public | Real internet visitors, where enabled by the operator |

A company can operate a detailed internal NOC page and a simplified public customer page simultaneously. External publication must be explicit, use sanitized allowlisted fields, and avoid private addresses, credentials, confidential customer details and private incidents. Internal visibility does not imply external publication. Enforce permissions server-side and support revocation.

### UI-042 — Achievement management
Provide categories, progress, rarity, unlocked achievements and optional tiered series (e.g. bronze through diamond). Hidden achievements remain hidden until unlocked according to game rules. Allow selected achievements to be pinned to profiles.

### UI-043 — Leaderboards
Offer financial, reliability, green IT, networking, automation, customer service, community and private homelab categories. Separate by world, season and company size where appropriate. Smaller specialized businesses should have meaningful opportunities; scoring definitions and eligibility require balancing and anti-abuse rules.

## Learning, personalization and quality

### UI-044 — Onboarding and tutorials
Offer guided beginner onboarding, a shortened introduction for experienced IT players and free entry without mandatory tutorials. Learning modules remain accessible later. Education Mode is a separate future extension (GD-061).

### UI-045 — Integrated documentation and CLI manual pages
Provide a searchable help portal with hardware manuals, command references, protocol explanations, architectural examples and API documentation. Offer contextual help (proposed F1 shortcut, with configurable fallback). Documentation respects the active technology era, installed virtual software and supported commands.

Expose UNIX-style manual pages through simulated CLI environments where appropriate. For example, `man ip`, `man ping` and `man systemctl` display documentation for supported virtual commands, including synopsis, options, examples and related commands. Support command-specific help and searchable manual indexes where appropriate to the virtual OS; do not imply unsupported real commands are implemented. Network devices may provide their own native CLI help conventions. The external `htctl` client should also offer `--help` and, where distributed, manual pages for its real client commands. Keep help content synchronized with supported behavior and distinguish virtual from real client documentation.

### UI-046 — Settings and personalization
Support themes, typography, accent colors, keyboard/mouse/touch preferences, terminal colors/font/cursor, graphics quality, animation, languages and locale formats, audio categories, navigation, widgets and workspace layouts. Allow personal settings import/export with versioned validation; never export credentials with layout preferences.

### UI-047 — Responsive design
Adapt to phones (monitoring, tickets, deliveries), tablets (infrastructure management), desktops (full workspace), ultrawide screens (parallel views) and multiple monitors (separate browser windows). All core functions remain reachable on small screens; advanced visualizations may use equivalent simplified views.

### UI-048 — Sound design
Optional server fans, disks, relays, UPS alarms, network equipment, tickets and delivery sounds. Allow per-category volume and muting. Essential alerts must remain understandable without sound; respect reduced-distraction preferences.

### UI-049 — Performance and connection state
Show disconnection and stale metrics clearly. Reconnect automatically, recover authorized subscriptions and restore workspaces. Avoid duplicate orders or other state-changing actions through the API's idempotency mechanisms. Offer reduced rendering for weak hardware. Browser disconnection does not stop server-side simulation. Do not silently replay ambiguous financial or destructive actions.

### UI-050 — Unified design system
Use shared components, design tokens, tables, dialogs, forms, status indicators and interaction conventions. New modules should integrate naturally rather than invent separate UI patterns. Keep the frontend consistent with the API-first architecture and accessible interaction requirements.

## Appendix A — Proposed achievement concepts

These are design ideas, not final balancing or achievement catalog entries.

| Name | Proposed condition |
|---|---|
| Who Needs a Mouse? | Play for one hour using only keyboard input. |
| BTW, I Use Arch | Manage a virtual data center exclusively through the terminal (hidden; exact criteria TBD). |
| It Was DNS. Again. | Establish DNS as the root cause of a complex incident. |
| Never Touch a Running System | Operate a data center for 30 simulation days without unplanned configuration changes while meeting applicable SLAs. |
| I Started in My Basement | Grow an initial homelab into a group with at least five subsidiaries. |
| Where Is My Package?! | Check a shipment at least 20 times before arrival (anti-abuse and accessibility considerations TBD). |

## Appendix B — Proposed acceptance scenarios

These are implementation-review proposals; apply them to the relevant delivery milestone rather than treating all target features as MVP requirements.

1. Complete core installation, cabling, configuration and navigation without pointer input.
2. Rebind a shortcut, detect duplicate bindings, disable it and restore defaults; preserve terminal Ctrl+C behavior.
3. Switch between Lite and Standard views without changing authoritative simulation state or access rights.
4. Open a device from topology, rack and inventory views and verify consistent identity and state.
5. Verify delegated IPAM views do not reveal another tenant's internal allocations.
6. Run a what-if plan without purchasing or reserving live resources.
7. Track an open shipment from order list and map; verify the bar disappears when no open shipments remain and delays update correctly.
8. Create distinct internal and external status pages; verify unauthenticated visitors cannot see internal data and revocation takes effect.
9. Reconnect after a network interruption without duplicating an order; mark stale metrics appropriately.
10. Navigate the core UI on a small screen and with a screen reader; verify non-color status cues.
11. Open a virtual manual page for an available command and ensure its options match the simulated behavior; provide useful feedback for unavailable commands.
12. Verify world and company switching updates search, widgets, subscriptions and workspaces without cross-context data leakage.

## Appendix C — Cross-document review notes

- Preserve GD-061 (Education Mode) and ARC-051 (World Migration / Clan Transfer) in the final cross-document review; both remain future features.
- Align shipment tracking with logistics state and map visibility in SIMULATION.md, DATA_MODEL.md and API.md.
- Align internal/restricted/world/external status page publication with permission scopes, public API and data model rules.
- Align configurable shortcuts, notes, workspaces and UI preferences with persisted settings; align manual pages with virtual command catalogs and external CLI documentation.
- Align proposed achievements with the final achievement registry and balancing rules.
- Finalize MVP scope, milestone assignment, exact shortcuts, visual tokens, catalog values and performance targets in the subsequent planning phase. No mockup figures or sample dates are normative.
