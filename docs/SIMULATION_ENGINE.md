# RM-003 simulation engine

## Clock semantics and continuity

- **Real time** is PostgreSQL wall time, returned as a UTC instant. It continues
  during maintenance. World eligibility and elapsed calculations use the
  operational clock below, even when wall time steps forward or backward.
- **Operational time** is the number of evidenced microseconds applied to
  the PostgreSQL clock. Each publisher records host-monotonic intervals in
  its own PostgreSQL row. A separate transaction applies their union under
  the single continuity-row lock. A world lock or a blocked clock update
  cannot roll back a publisher's committed observations.
- **Simulation and technology time** are world-local. A tick settles all
  operational credit since the prior world observation. Simulation time
  multiplies that credit by the world's integer speed. Technology time uses
  unscaled credit. Both retain sub-millisecond remainders in PostgreSQL.
  Skipped tick samples and deferred world work preserve their accrued credit.
- Creation, deactivation, reactivation, pause and rate changes establish a
  clock boundary inside the world transaction. The old settings receive
  earned time through that boundary. Inactive and paused worlds resume at
  the boundary. A no-op keeps the version and baseline.
- Logical deadlines stay in the monotonic domain through wall time changes.
  The API derives the displayed next tick instant from the current real time
  and remaining logical duration on every read. Recovery credits recorded
  operational time only. Future SLA accounting remains a separate decision.

### Publication and recovery

On the supported Linux deployment, publishers with the same boot ID share a
monotonic clock. Registration acquires the projection row lock and assigns a
distinct PostgreSQL session advisory lock to each publisher. After registration
the publisher commits observations independently of that lock on the projection.
Consecutive observations less than 15 seconds apart cover a half-open interval.
A longer gap in observations starts a new interval. Short, prompt retries on a
surviving connection retain observations across statement rollback. PostgreSQL
multirange union makes resubmission and overlapping samples idempotent.

The projection contains the operational total and a monotonic cursor. Transaction
isolation is PostgreSQL READ COMMITTED. While holding the projection lock, the
reader checks session registrations, then reads the journals in a new statement.
A closed session's last committed observation is therefore visible. The reader
sums only coverage beyond the cursor. It can skip an uncovered interval after
every live publisher has reported through it. It can immediately advance
further through contiguous proven coverage. A joining publisher cannot seal a
hole which an incumbent could still fill. Fold rollback leaves all evidence
available to the next reader. Publishers trim applied ranges and the reader
removes fully applied journals of disconnected sessions.

A same-host replacement with an overlapping fresh witness can extend that
witness to its registration instant. After the last publisher disconnects, the
next registration applies all remaining committed intervals and starts a fresh
baseline. PostgreSQL restart releases all advisory registrations. A publisher
on another boot can take over only after the prior registrations disappear.
The gap between incomparable clocks receives zero credit. A process killed
before its sample commits can recover only coverage another session witnessed.
If a stalled session holds open an unresolved gap, inspect worker health and
replace the stalled publisher so its final evidence can be drained.

An API host on the publisher's boot uses a fresh live witness for its
monotonic boundary. An API host on a different boot takes a ticket from a
PostgreSQL sequence while holding the projection lock. Sequence allocation is
immediately visible and survives transaction rollback. With sequence cache
size one, each request and retry gets a distinct ticket in allocation order.

Each publisher reads the issued ticket before taking its monotonic sample,
then commits the ticket, sample and journal ranges together. The API waits up
to four seconds for a live publisher to acknowledge its ticket. All live
registrations share one source boot, so the latest live sample in that
snapshot is at least as recent as the acknowledged observation. The API
measures the wait on its own host. Committing a pre-request sample during
the wait cannot satisfy the request. The PostgreSQL statement timeout bounds
individual lock waits.

An uninitialized deployment or a local source boot with no publishers can
use the fully drained frozen clock. A known remote source without a live
publisher returns HTTP 503. An unresolved interval can stall the shared
projection for all active worlds until the witness recovers or disconnects.
The progress probe reports the stall once the clock lease expires.
If reconciliation fails, the API returns HTTP 503 with `SERVICE_UNAVAILABLE`.
The world, clock settings, version and audit records roll back together.
Clients can retry with the previous version.

Tick dispatch reads the committed projection and claims both the world and
its clock. Controls of existing worlds take the world lock before the
projection lock. Recording an observation requires neither lock.

## Processing, fairness and failures

A world row lock serializes ticks, handlers and administrative transitions.
Workers request nonblocking row locks on the world and its clock in the same
ordered claim. A conflict on either row skips that candidate. Workers recheck
eligibility after the claim and retain the locks through clock settlement,
task effects and dispatch-order updates. Runnable worlds are ordered by least
recently dispatched, then by logical tick deadline and world ID. Each claim can settle a tick and dispatch a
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
A statement cancellation or lock timeout in the task savepoint rolls back that
occurrence and yields the world after updating dispatch order. Its retry budget
is intact. Other worlds can use the next claim. Prior successful occurrences in
the batch and clock settlement still commit atomically with the claim.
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
  activity using a monotonic heartbeat. The worker atomically replaces the
  heartbeat after each completed dispatch transaction, including empty claims
  and claims that yield on a task timeout. The limit is three poll intervals
  plus five seconds. A process suspended during processing stops refreshing the
  heartbeat and fails the probe when it expires. A graceful stop removes it.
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


### Publisher evidence migration

Revision `20261207_0008` adds an empty publisher journal. Stop all previous
writers and verify a database backup before upgrading. Existing world IDs,
clocks, release floors, rational anchors, events and the operational total
are preserved. The first new publisher starts a fresh observation segment.

To downgrade, stop all API and worker writers. Apply the remaining journals
with the 0008 code in a one-off backend container connected to the database.

```sh
docker compose run --rm --no-deps backend python -m app.simulation.worker --drain
```

The 0008 downgrade requires an empty journal. The drain command reports failure if any publisher remains registered.
Use `alembic downgrade 20261206_0007` after draining. Earlier revision guards,
including the REV-014 protection for pace history, still apply.

Revision `20261212_0009` adds the observation-request sequence and an acknowledgement
column initialized to zero on existing journals. Stop API and worker writers
before upgrading or downgrading. This revision preserves pending coverage,
the applied watermark, world clocks and audit history in both directions.
Downgrading to 0008 removes the remote-control handshake. Keep remote clock
controls disabled on that version until upgrading again.
