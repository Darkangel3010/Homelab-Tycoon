# RM-003 simulation engine

## Clock semantics

- **Real time** is PostgreSQL's UTC wall clock. It continues during maintenance and
  appears in the authorized world clock view.
- **Simulation time** is a persisted integer number of milliseconds since world
  creation. Each due tick credits observed operational time up to one configured
  tick interval, then applies the world's integer speed multiplier. A delay greater
  than two intervals skips the gap. A faster world does not poll more frequently.
- **Technology time** accumulates the same credited operational milliseconds
  before the speed multiplier. The independent starting year and seconds per
  technology year determine the displayed era. The defaults are 2000 and 14 days
  per technology year. Changes to era configuration change the era projection at
  the next read. They preserve both elapsed counters. Research and catalog rules
  belong to later milestones.
- Pausing, resuming, deactivating, reactivating and editing clock settings reset
  the observation baseline while preserving elapsed clocks, completed effects and
  deadlines. An administrator can apply configuration with a version check.
- A starting or recovering worker establishes a fresh continuity baseline. It
  skips each world's gap if the last observation predates that baseline. A
  PostgreSQL restart or observed connectivity failure resets continuity. Healthy
  peer workers can continue processing during a worker restart. In deployments
  with uninterrupted PostgreSQL and only a brief undetected interruption, elapsed
  time is bounded by the normal one-interval credit. There is no replay of a
  detected platform outage or conversion of real downtime into SLA penalties.
  Exact measured catch-up and SLA policy can be revisited with the maintainer
  when SLA mechanics are introduced. The conservative default needs no change
  to approved milestone scope.

## Processing and isolation

PostgreSQL owns the clocks, scheduled deadlines, completions and event log. The
worker claims one world per transaction in deadline order using skip-locked row
locks. After locking, it rechecks the persisted deadline. It dispatches only due
tasks for that world in stable deadline and key order. Tasks use unique world and
task keys. An event record, completion and optional next occurrence commit with
the clock. Rollback restores the prior state and retries preserve the same
deterministic outcome. Event deadlines use simulation milliseconds independently
of browser requests or worker poll frequency. Processing occurs on or after the
first credited tick reaching the deadline and can lag under a bounded backlog.

The engine schedules a neutral diagnostic sample every 300 simulated seconds.
Its versioned seed algorithm depends on the configured seed and the stable task
key. Replay reproduces payloads for equivalent seeds, task keys and deadlines.
Wall timestamps and event UUIDs identify the actual execution and are generated
independently. The internal enqueue operation also supports one-shot events.
The only handler in RM-003 is the sample. Hardware, billing, incidents, and
external delivery adapters belong to later milestones.

## API and operations

- `GET /api/v1/worlds/{world_id}/simulation` is an authorized player snapshot
  that requires world entry and the existing browser cookie. The selected-world
  panel reads committed snapshots in English or German.
- `GET /api/v1/admin/worlds/{world_id}/simulation` provides scoped diagnostics
  including observed time, next tick and next task deadline.
- `PATCH /api/v1/admin/worlds/{world_id}/simulation` is an audited, versioned
  configuration operation restricted to world administrators. Cookie and CSRF
  requirements apply. Clients cannot assign elapsed time, completions or events.
- `GET /api/v1/admin/worlds/{world_id}/simulation/events` returns the latest 25
  diagnostic events for that world. The OpenAPI document describes the contracts.

Compose starts `worker` without publishing a port. Use `docker compose ps worker`
and `docker compose logs worker` to see worker health and structured processing or
database error records. The health probe checks the local loop heartbeat and
PostgreSQL access. The API has its own readiness contract. Valkey is not in the
worker's processing path. `SIM_POLL_SECONDS`, `SIM_WORLD_BATCH` and
`SIM_TASK_BATCH` bound each worker's polling and transaction work. Clock tick
intervals are configured per world. Backlog can be identified by comparing a
world's next task deadline to its committed elapsed time.

Revision `20261206_0005` initializes clocks and diagnostic schedules for current
worlds and automatically initializes newly created worlds. Before schema
rollback, stop the worker and API writers and take a verified PostgreSQL backup.
Downgrading removes simulation records and preserves RM-002 worlds and identities.
Follow the additional closed-world rules in [Core platform operations](CORE_PLATFORM.md)
for downgrade below revision 0004.
