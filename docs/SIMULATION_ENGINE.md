# RM-003 simulation engine

## Clock semantics and continuity

- **Real time** is PostgreSQL wall time, returned as a UTC instant. It continues
  during maintenance. World eligibility and elapsed calculations use the
  operational clock below, even when wall time steps forward or backward.
- **Operational time** is a PostgreSQL watermark in microseconds. A separate
  publisher samples Linux monotonic time every second. Its transaction
  serializes on the continuity row and commits the watermark, clock-source
  boot ID, monotonic sample and PostgreSQL restart identity together. Processing
  can lag or skip locked worlds while publication continues.
- **Simulation and technology time** are world-local. A tick settles all
  operational credit since the prior world observation. Simulation time
  multiplies that credit by the world's integer speed. Technology time uses
  unscaled credit. Both retain sub-millisecond remainders in PostgreSQL.
  Skipped tick samples and deferred world work preserve their accrued credit.
- World creation starts at the latest committed operational sample. A world
  deactivation settles the earned interval atomically with the world change.
  Reactivation establishes a fresh baseline and excludes inactive time. An administrator's pause, resume, speed or cadence change serializes
  with processing on the world row. A change settles the active interval at
  the old speed before applying the new configuration. A resume starts at the
  current baseline. A no-op keeps the version and baseline. Controls on the
  publishing host can settle to the current monotonic instant while a publisher
  is live. A control on another host uses the latest committed sample.
- On the supported Compose deployment, publishers share a Linux boot and
  monotonic namespace. PostgreSQL session advisory registrations provide
  overlapping workers with continuous timing evidence. Losing the last
  publisher session, restarting PostgreSQL, changing the publishing host, or
  losing monotonic samples for 15 seconds starts a fresh observation segment.
  World state still receives credit already committed before the gap.
  Recoverable database transaction errors roll back the sample on the same
  registered session. Prompt retries preserve the monotonic interval.
  Short interruptions that leave the publisher session alive and go
  unobserved between samples are indistinguishable from normal operation.
  A standby on a different host can process committed work and publish after
  the previous host's publisher registrations disappear. Host handoff skips
  the unobserved gap between monotonic domains. Use overlapping replacements
  on the same host for lossless handoff. If a publishing host stalls while its
  session stays open, fail health and stop that publisher before host failover.
- Logical deadlines stay in the monotonic domain through wall time changes.
  The API derives the displayed next tick instant from the current real time
  and remaining logical duration on every read. Recovery credits recorded
  operational time only. Future SLA accounting remains a separate decision.

## Processing, fairness and failures

A world row lock serializes ticks, handlers and administrative transitions.
Workers claim with skip-locked row locks and recheck eligibility after acquiring
the lock. Runnable worlds are ordered by least recently dispatched, then by
logical tick deadline and world ID. Each claim can settle a tick and dispatch a
bounded task batch. Due tasks remain independently eligible after the tick, so
follow-up batches drain overdue work without advancing the clocks twice. Task
selection is ordered by durable simulation deadline and task key.

PostgreSQL owns scheduled deadlines, completions and the world-scoped event log.
Each recurring series has a stable world-local identity. The first occurrence
uses its scheduling key. Successors use an unambiguous series/deadline key in a
reserved namespace and have a unique world, series and deadline constraint.
The built-in series produces neutral diagnostic samples every 300 simulated
seconds. Outcomes use a versioned seed algorithm and stable occurrence keys.
Event UUIDs and real timestamps describe the actual execution.

A task savepoint groups the event, completion and successor. Handler failure
rolls back these writes and durably defers the failed occurrence by one
operational second, then two seconds on a second failure. A third failure
quarantines the occurrence. Its series stops scheduling successors at that
occurrence. Unrelated eligible work continues. PostgreSQL connectivity and
transaction failures restart processing without assigning a handler failure.
If the outer transaction is interrupted, effects and failure accounting roll
back with it. An already committed occurrence cannot execute again.

## API and operations

Player clock snapshots require world entry and the existing browser cookie.
World administrators can inspect simulation diagnostics and recent events
through the versioned API. Versioned controls remain audited and require the
cookie and CSRF header. Clients can request configuration updates. Elapsed
time, events and outcomes remain server-authoritative. The selected-world
panel renders committed clock snapshots in English and German.

- `python -m app.simulation.worker --live` checks recent local processing loop
  activity using a monotonic heartbeat. The limit is three poll intervals plus
  five seconds.
- `python -m app.simulation.worker --health` also checks PostgreSQL, the
  continuity sample, overdue ticks or runnable backlog, and quarantined
  occurrences. Active worlds fail progress health when continuity expires,
  a tick or runnable backlog is overdue by more than the greater of 15 seconds
  and the loop heartbeat limit, or an active world has a quarantined
  occurrence. Timing starts when an enqueued task is already due or when
  settlement first makes a task runnable, including before its first dispatch.
  A healthy empty deployment or a deployment with only paused or
  inactive worlds has no progress obligation. The Compose worker probe uses
  this combined health check.
- Inspect `docker compose ps worker`, structured publisher, processing and
  task failure logs, and the world-admin simulation API. The API reports the
  next wall-time tick projection, pending task deadline and quarantine count.
  Failure logs carry world ID, attempt number, quarantine state and exception
  type. Inspect quarantined rows in PostgreSQL with an operator account after
  correcting the handler. Schedule controlled recovery with verified backups.
- `SIM_POLL_SECONDS`, `SIM_WORLD_BATCH` and `SIM_TASK_BATCH` bound worker cadence
  and transaction work. Publishers use a separate fixed cadence. Valkey is
  outside the authoritative processing path.

Revision `20261206_0006` preserves prior clocks, scheduled keys and committed
events while adding operational and retry state. Rollback requires stopped
writers and a verified PostgreSQL backup. Rolling back to revision 0005 loses
continuity, fractional remainder, retry and quarantine details. Terminal
quarantines become legacy completed records to prevent accidental dispatch.
Use the newer worker for general recurring-series processing. Rolling back
below revision 0005 removes simulation records and preserves RM-002 worlds and
identities. See [core platform operations](CORE_PLATFORM.md) for earlier schemas.

## Technology pace and eligibility (REV-014)

World creation sets the initial technology year in the creation transaction.
The default initial year is 2000, and a world created for 1998 begins with
release eligibility through 1998. Administrative corrections after creation
preserve the reached release year.

The default pace is one technology year per 14 days of operational time.
A pace change settles active time using the old rate while holding the world
lock, then saves the accrued fraction of a year as a reduced rational number
and anchors the new rate at the settled technology counter. Per-tick work
continues to accumulate integer microseconds. The engine converts elapsed
time exactly when reading the era or establishing a new pace anchor. Neither
ticks nor rate changes round away fractional progress.

A pace-only change preserves tick cadence. No-op edits preserve clock state,
version and audit history. Paused and inactive worlds accumulate no credit.
The audit event records the old and new seconds per technology year alongside
the scoped world and actor. The API's `technology_year` is the current era and
`technology_release_year` is the highest reached year, including after an
explicit administrative starting-era correction. A future release gate should
use the latter field as its time threshold. Product lifecycle restrictions
remain independent. Catalog and release-gate integration belong to RM-004.

Revision `20261206_0007` preserves legacy elapsed counters, current era and
fractional progress by applying the existing pace to the entire legacy
counter, including the fractional millisecond. Pre-upgrade history contains
the current pace and counter. It does not record enough information to
reconstruct eras reached under earlier configurations. Stop writers and
verify a PostgreSQL backup before migrating. A downgrade to revision 0006
rejects states whose era position, release history or pace audit detail would
be lost. Restore a verified pre-upgrade backup if rollback is required after
such changes.
