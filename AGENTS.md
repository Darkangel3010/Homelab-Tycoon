# AGENTS.md — Homelab Tycoon

## Read before working

Follow `docs/DEVELOPMENT.md` (DEV-001–DEV-030) and the approved product specifications in `docs/`: GAME_DESIGN.md, SIMULATION.md, ARCHITECTURE.md, DATA_MODEL.md, API.md, UI_DESIGN.md, and MVP.md / ROADMAP.md. Read `docs/SPECIFICATION.md` for precedence, `docs/REQUIREMENTS.md` for traceability and `docs/PROGRESS.md` for the current handoff. Read applicable ADRs. Preserve immutable requirement IDs. If specifications conflict materially, document the conflict and request a decision; do not silently choose a new product direction.

## Work autonomously within the assigned milestone

Plan, implement, test, fix, document and locally commit the complete assigned milestone. Use existing module interfaces and the approved architecture. Choose ordinary implementation details independently. Do not remove approved mechanics, silently reduce scope, implement deferred features unnecessarily or make fundamental architectural changes without approval. Preserve unrelated user work. Ask only for genuine blockers, material decisions or missing authorization.

## Non-negotiable engineering rules

- Server-authoritative simulation and API-first design. Enforce world, tenant and object authorization server-side on every relevant operation.
- Simulated terminals, network and automation are isolated from real host execution and real targets. Never commit secrets, expose them in logs or use real credentials in fixtures.
- Keep economy, exclusive reservations and concurrent mutations transactional and consistent; ensure idempotency where required. Use versioned schema migrations and preserve existing worlds.
- Keep balancing, hardware and technology content in validated versioned data, not scattered constants.
- Use English for source and engineering documentation. **All authored player-visible prose uses translation keys or localized content records.** English is canonical; German is official; Swabian is the first planned community pack. Support English fallback, validate keys and placeholders, preserve technical syntax and identifiers. Language packs are data only. See DEV-022 for API, CLI and content rules.
- Keep dependencies pinned, compatible with AGPL-3.0 and subject to security review. Preserve self-hosting and no mandatory telemetry.
- Use the documented lint, typing, unit, integration, end-to-end and security checks. Test failure paths and deterministic simulation behavior. Never disable checks simply to pass CI.

## Git and review

Use focused feature branches and Conventional Commits. Include applicable requirement IDs (`Refs: DM-010, UI-018`) and truthful trailers (`Generated-by: OpenAI Codex`, `Reviewed-by: pending` until actually reviewed). Do not invent attribution. Local commits are permitted for the assigned work. No automatic push, merge, release, force push or destructive history change. Final approval belongs to project owners.

## Definition of done and handoff

Meet the assigned acceptance criteria, run applicable mandatory checks, verify security and isolation, test migrations when relevant, update docs and requirement tracking, and create local commits. Known critical defects or failed/unexecuted mandatory checks block acceptance. Explicitly report deferred features, limitations and blockers; no fake implementations or test results.

Persist a handoff in the repository after every milestone: implemented IDs, changed components, actual test commands and results, outstanding work, commit references and next milestone. A new session must be able to resume without relying on chat history. Report readiness for owner review rather than claiming owner approval.
