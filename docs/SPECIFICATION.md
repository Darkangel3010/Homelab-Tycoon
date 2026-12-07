# Specification baseline v1.0

Approved planning direction; package adoption and implementation acceptance remain separate. Game release target remains v0.1.0. This is a specification revision, not a software release.

## Authority and scope

- GAME_DESIGN, SIMULATION, ARCHITECTURE, DATA_MODEL, API and UI_DESIGN define product behavior, invariants and long-term design.
- MVP.md determines first-release scope and overrides older illustrative delivery horizons, not safety or integrity requirements. ROADMAP.md defines implementation order. DEVELOPMENT.md and root AGENTS.md govern workflow and quality. This document records precedence and approved review resolutions.
- Stable IDs never change. Examples, dates, prices, endpoint shapes and performance targets remain provisional where marked. Material unresolved contradictions require owner decision; do not silently discard features.
- REQUIREMENTS.md tracks all 392 primary decisions; PROGRESS.md tracks execution. No automatic push, merge or publication.

## Review resolutions

| ID | Resolution |
|---|---|
| REV-001 | Root AGENTS.md verified in prior repository check. |
| REV-002 | MVP scope and roadmap precedence defined here. |
| REV-003 | Lite/Standard and 2D for MVP; immersive 3D deferred. |
| REV-004 | API errors use stable code, translation key and named parameters. |
| REV-005 | ARC-051 controlled compatible-world migration is future only. |
| REV-006 | 2000 proposed classic start; 1998 configurable alternative. |
| REV-007 | Five status-page audiences, per-page/service rules, opt-in external publishing. Basic status pages assigned to MVP; advanced customization deferred. |
| REV-008 | Nightly, alpha, beta, rc and stable. |
| REV-009 | Basic domain registration, renewal, expiry and delegation assigned to MVP. |
| REV-010 | Basic HTVE and patch status in MVP; advanced security deferred. |
| REV-011 | Developer/test worlds in MVP; player sandbox later. |
| REV-012 | Monetary persistence in integer minor units. |
| REV-013 | RM-002 uses independent platform registration and per-world enrollment policies. Both support public, invitation-only, approval-based and closed modes. A global account retains a separate player identity in each world. See ARC-011–ARC-015, DM-002, API-003 and MVP-003. |
| REV-014 | RM-003 technology pace changes apply prospectively. Settle the prior rate atomically at a reconciled operational boundary, preserve fractional era position and reached release thresholds, and audit the previous and new pace. Simulation speed and technology pace are independent. A transition with unresolved elapsed credit must return a retryable failure. The starting era sets initial release eligibility at world creation. Product lifecycle restrictions remain independent. See SIM-003, SIM-004, DM-001, API-041, API-043 and MVP-026. |

## Deferred additions

GD-061 Education Mode and ARC-051 World Migration are incorporated into their primary specifications. Neither requires implementation for MVP. The full Swabian pack is planned, with English/German and independently installable language packs mandatory for MVP.

## Documents

- [GAME_DESIGN.md](GAME_DESIGN.md)
- [SIMULATION.md](SIMULATION.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [DATA_MODEL.md](DATA_MODEL.md)
- [API.md](API.md)
- [UI_DESIGN.md](UI_DESIGN.md)
- [DEVELOPMENT.md](DEVELOPMENT.md)
- [MVP.md](MVP.md)
- [ROADMAP.md](ROADMAP.md)
- [AGENTS.md](../AGENTS.md)
- [REQUIREMENTS.md](REQUIREMENTS.md)
- [PROGRESS.md](PROGRESS.md)

## Verification limits

This package applies the approved targeted review resolutions to the available source documents. It is not a full formal consistency proof, implementation review or game test. The maintainer should inspect the diff before adoption. Current milestone status is tracked in PROGRESS.md.
