# Core Platform operations

RM-002 provides local accounts, session management, account approval, world administration,
world-specific player identities, scoped API tokens, and audit records. The versioned API
contract is served at `/api/v1/openapi.json` and rendered at `/docs` on the backend port (8000 by default).

## Start and configure

1. Configure `SMTP_HOST`, `SMTP_PORT`, and `SMTP_SENDER` in the Compose environment. Set
   `SMTP_USERNAME` and `SMTP_PASSWORD` through private deployment configuration if the relay
   requires authentication. The default SMTP transport uses STARTTLS. Use plaintext SMTP
   only with an isolated development mail catcher.
2. Run `docker compose up --build --wait`. The backend migrates before accepting traffic.
3. Run `docker compose exec backend python -m app.platform.operator` to provision the first
   administrator. The command prompts for the password without echo and refuses to create a
   second administrator or overwrite an existing account.
4. Sign in as the administrator and create a world through the API. Create a main world with
   open access for self-service entry, or explicitly grant entry to individual accounts for a
   restricted world. Private and development worlds always require explicit grants.

The local HTTP stack binds the frontend and API on loopback. For an HTTPS installation, enable
`AUTH_SECURE_COOKIE=true` and route the UI and API through the same HTTPS origin. Apply privacy
controls to proxy logs, SMTP mailboxes, database backups and audit access. Keep the API's
CORS policy closed to untrusted origins.

`AUTH_REGISTRATION` accepts `public`, `invitation`, `approval`, or `closed`. Invitation mode requires an
administrator to preauthorize the mailbox. Approval mode creates a verified account that
cannot sign in until approved. Closed registration prevents new account creation. Existing accounts
can still sign in and recover passwords. Registration and recovery send a code to the mailbox, with a
generic browser acknowledgement. Users enter the code and set a password after delivery.
Codes expire after 20 minutes and are stored as verifiers. A username conflict at verification
returns `409 USERNAME_UNAVAILABLE` to the verified mailbox holder. The same code can be
submitted with a different username until expiry. Account creation, code consumption and
invitation redemption commit together. Recovery acknowledges all syntactically valid
addresses uniformly within the applicable rate limits. Only eligible, approved accounts
receive a recovery challenge and mail. SMTP delivery failures emit a generic operational log
entry and users can start the request again.

## Authentication and authorization

- Passwords are hashed with Argon2id. Login verifies a dummy hash for an unknown username and
  returns the same 401 error for unknown, invalid, and unapproved accounts.
- Login creates a new opaque session and revokes the browser's prior session. Sessions expire
  after `AUTH_SESSION_HOURS` (12 hours by default). Cookies are HttpOnly and SameSite=Strict.
  Sign out to revoke the current session, or use `GET /api/v1/auth/sessions` and
  `DELETE /api/v1/auth/sessions/{session_id}` to revoke an individual session. Suspension
  and password reset revoke all account sessions and API tokens.
- Cookie-authenticated mutations and anonymous authentication commands require
  `X-Homelab-Request: 1`. A browser's cross-origin preflight cannot grant that header in the
  default deployment. Authentication endpoints use configurable Valkey limits per operation,
  peer and identity and fail closed if Valkey is unavailable. Concurrent password hashing is
  bounded per API process. nginx replaces incoming forwarding headers using its observed
  client address. Uvicorn accepts forwarded addresses exclusively from nginx's fixed
  address on the Compose proxy network. The address and account-identity budgets are
  independent. Users sharing a NAT share the address budget and retain separate identity
  budgets. Direct backend connections and other network peers cannot supply an address override.
- Use `/api/v1/admin/worlds` to create and inspect worlds. Use the versioned update endpoint
  to rename or deactivate a world and the access endpoints to grant or revoke entry. Delegated
  world operators can rename their assigned world. Platform administration and world entry are
  separate permissions. Look up an account UUID through `GET /api/v1/admin/accounts/{username}`.
- `POST /api/v1/worlds/{world_id}/entry` resolves the account's own player for the requested
  world and creates it once if the account qualifies. Organization reads require a separate
  membership in the same world. Organization creation, membership management and gameplay
  workflows are assigned to later milestones.
- Create expiring personal or organization read tokens at
  `POST /api/v1/worlds/{world_id}/tokens`. Organization issuance requires owner, director or
  administrator membership. Use the returned value once for secure storage and subsequently
  present it as an Authorization bearer credential. Token listings contain metadata only.
  A token never inherits session or administrative privileges. Removing an organization
  membership deletes its tokens through a composite foreign key. World grant removal revokes
  that player's world tokens.
- `GET /api/v1/admin/audit` gives platform administrators a paginated, read-only view of audit
  events. The audit table stores actor, world/organization, target, action and UTC timestamp.
  Invitation creation, repeated requests and redemption refer to a stable opaque invitation ID.
  It has no password, token, email, header, or request body column.

## Additional reverse proxies

The default proxy subnet is `172.31.246.0/28` with nginx at `172.31.246.2`. Set
`PROXY_SUBNET`, `PROXY_DYNAMIC_RANGE`, and `PROXY_FRONTEND_IP` together if that range is
already in use. Keep the nginx address inside the subnet and outside the dynamic range.
Keep the proxy network limited to nginx and the API. Run plain HTTP only on the local
development stack and enable secure cookies on HTTPS installations.

When an additional edge proxy terminates TLS, make it the sole ingress to nginx over a
private link. Have the edge replace incoming forwarding headers with the address it
observes. Configure nginx's real-IP module to accept the resulting `X-Forwarded-For`
only from the edge's exact private address (`set_real_ip_from` and
`real_ip_header X-Forwarded-For`). Keep recursive trust disabled when the edge
sends a single address. Avoid trusting a Docker gateway or shared subnet where other
clients can originate requests. If a distinct trusted edge peer cannot be guaranteed,
leave nginx's real-IP processing disabled and expect the edge to share one address
budget. Keep Uvicorn's trust limited to nginx. For stand-alone backends with no proxy,
use an empty `FORWARDED_ALLOW_IPS` setting.

## Independent world enrollment

The maintainer approved [REV-013](SPECIFICATION.md#review-resolutions). The global account
UUID is stable across worlds. Each world creates a separate player UUID for that account.
Enrollment acts on the destination world only.

| World policy | New player enrollment |
|---|---|
| `public` | Signed-in accounts can enter a listed main world. |
| `invitation` | Redeem an unexpired invitation addressed to the signed-in account in that world. |
| `approval` | Submit an application and wait for an authorized administrator's decision. A duplicate pending submission returns the same application. A rejected applicant can submit again. |
| `closed` | Existing authorized players can enter. New player creation, invitation redemption and application approval are blocked, including for accounts with pre-existing grants and administrators. |

World visibility and enrollment are distinct. Restricted worlds remain off the browse list
unless an account has a grant, pending invitation or previous application. A restricted
approval world can receive applications from signed-in players given its world UUID. Sharing
the UUID allows a request and does not confer world access. Private and development worlds
remain restricted. An explicit platform administrator grant continues to allow entry outside
closed enrollment, preserving the legacy allowlist. Losing a grant to a restricted world
withdraws access without deleting the player or its persistent state. Grant withdrawal
atomically revokes world tokens and unused invitations and rejects pending applications.
Each invalidation is audited by opaque ID. An application previously decided cannot be
approved again. A fresh invitation or approved application restores the grant and reuses
the existing player UUID. Previously revoked tokens stay revoked.

World administrators manage policies and enrollment queues in assigned worlds only.
Platform administrators can create worlds and allocate or revoke world roles. The existing
operator role has no enrollment authority. The administration UI supports creation, role
assignment, policy changes, invitations, and application decisions. The creation form
submits the initial policy with the new world. Public enrollment is available for listed
main worlds. The player UI supports
application, invitation redemption and world entry. Pending requests remain dormant when
their policy is changed. Approval and invitation redemption may resume if the compatible
policy returns and the invitation has not expired or been revoked.

The endpoints below live under `/api/v1`. Player and administration endpoints require a
browser session, with the CSRF request header on writes.

| Method and path | Purpose |
|---|---|
| `GET /worlds` | World choices and enrollment actions for the current player account. |
| `POST /worlds/{world_id}/entry` | Enter as an existing player or create the first authorized player record. |
| `GET /worlds/manage` | List worlds manageable by the current administrator. |
| `GET /worlds/{world_id}/enrollment/queue` | List up to 100 invitations and 100 applications, with pending items first. |
| `PUT /worlds/{world_id}/enrollment/policy` | Set a policy using the world's current version. |
| `POST /worlds/{world_id}/enrollment/invitations` | Invite an existing approved account by username. |
| `DELETE /worlds/{world_id}/enrollment/invitations/{id}` | Revoke an unused invitation. |
| `POST /worlds/{world_id}/enrollment/invitations/{id}/redeem` | Redeem once for the invited account and world. |
| `POST /worlds/{world_id}/enrollment/applications` | Submit or retrieve the existing pending application. |
| `PUT /worlds/{world_id}/enrollment/applications/{id}` | Approve or reject a pending application. |

Invitation IDs are locators. The server verifies the signed-in account, world, policy,
expiry and lifecycle before admitting anyone. Policy updates serialize with enrollment
mutations. Audit events record actor, world, target and action, including policy transitions,
without invitation credentials or recipient contact information.

### Safe migration defaults

Revision `20261206_0004` maps legacy open worlds to `public` and restricted worlds to
`invitation`. It preserves existing account IDs, world/player IDs and access grants.
It creates no invitations or applications. Existing operator grants keep their original role.
A downgrade removes enrollment policy and history tables. Because the old schema cannot
represent closed enrollment, downgrade conservatively restricts all non-public worlds and
grants existing players access in worlds that were open. World administrator grants become
operator grants on downgrade.

The downgrade aborts before changing schema or data if a closed world still has an access
grant for an account without a player in that world. The old schema would let that
account create a new player. While still on the current revision, identify the affected
grants using the query below, review them with an administrator, and revoke them using
the platform access endpoint. Then stop API writers, take a verified PostgreSQL
backup and run the rollback. Existing authorized members retain their player UUID
and access.

```sql
SELECT g.world_id, g.account_id
FROM worlds.access_grants g
JOIN worlds.worlds w ON w.id = g.world_id
LEFT JOIN worlds.players p ON p.world_id = g.world_id AND p.account_id = g.account_id
WHERE w.enrollment = 'closed' AND p.id IS NULL;
```

Eligibility and player IDs remain stored separately for any future ARC-051
design.

## Local acceptance evidence

The REV-013 remediation passed 23 real-service Pytest tests, three Chromium tests
and three Vitest tests. The browser test checks the first committed policy for listed
approval, invitation and closed worlds. The API returns all supported methods in the
versioned 405 Allow header. Legacy migration fixtures retained their account, world and player IDs
and grants. PostgreSQL and Valkey outage tests verified sanitized HTTP 503 responses, and
recreation preserved enrollment and audit data. See [DEV-030 evidence](PROGRESS.md#rev-013-remediation-acceptance).

## Acceptance environment

The remediation run returned 19 Pytest and two Chromium passes. Separate dependency
outages preserved liveness and returned sanitized 503 responses from the affected endpoints.
See [DEV-030 evidence](PROGRESS.md#dev-030-remediation-evidence).

Use a fresh disposable project and synthetic data. The test overlay publishes PostgreSQL,
Valkey and the test mailbox to loopback for the test runners.

```sh
docker compose -p ht-rm002 -f compose.yaml -f compose.acceptance.yaml up --build -d --wait
docker compose -p ht-rm002 exec -T backend alembic current
docker compose -p ht-rm002 exec -T backend alembic downgrade 20261206_0003
docker compose -p ht-rm002 exec -T backend alembic downgrade 20261206_0002
docker compose -p ht-rm002 exec -T backend alembic downgrade 20261205_0001
docker compose -p ht-rm002 exec -T backend alembic upgrade head
```

With the locked development dependencies installed, run the real database tests before the
browser test so the synthetic open world exists.

```sh
cd backend
HT_PLATFORM_INTEGRATION=1 HT_PROXY_PROJECT=ht-rm002 \
DATABASE_URL=postgresql+psycopg://homelab:change-me-for-local-development@127.0.0.1:15432/homelab_tycoon \
VALKEY_URL=redis://127.0.0.1:16379/0 pytest
cd ../frontend
HT_ACCEPTANCE_MAIL=http://127.0.0.1:18025 HT_PROXY_PROJECT=ht-rm002 npx playwright test
```

From the repository root, run `bash scripts/scan-compose-images.sh -p ht-rm002 -f compose.yaml -f compose.acceptance.yaml`
to scan the four runtime images and the patched test mailbox. Downgrading revision `20261206_0003` removes invitation IDs and drops redeemed invitation
rows to prevent their reuse under the old schema. Downgrading to the RM-001 revision
deletes the RM-002 schemas and their data. Exercise downgrade on disposable data and back up authoritative PostgreSQL data
before any downgrade of a persistent installation.
