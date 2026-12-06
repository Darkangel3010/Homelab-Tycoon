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

`AUTH_REGISTRATION` accepts `public`, `invitation`, or `approval`. Invitation mode requires an
administrator to preauthorize the mailbox. Approval mode creates a verified account that
cannot sign in until approved. Registration and recovery send a code to the mailbox, with a
generic browser acknowledgement. Users enter the code and set a password after delivery.
Codes expire after 20 minutes, are stored as verifiers, and can be consumed once. SMTP
delivery failure emits a generic operational log entry and users can start the request again.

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
  bounded per API process. Requests behind the development
  nginx share the nginx peer budget. The application does not trust a client-supplied forwarding
  header for peer identity.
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
  It has no password, token, email, header, or request body column.

## Acceptance environment

Use a fresh disposable project and synthetic data. The test overlay publishes PostgreSQL,
Valkey and the test mailbox to loopback for the test runners.

```sh
docker compose -p ht-rm002 -f compose.yaml -f compose.acceptance.yaml up --build -d --wait
docker compose -p ht-rm002 exec -T backend alembic current
docker compose -p ht-rm002 exec -T backend alembic downgrade 20261205_0001
docker compose -p ht-rm002 exec -T backend alembic upgrade head
```

With the locked development dependencies installed, run the real database tests before the
browser test so the synthetic open world exists.

```sh
cd backend
HT_PLATFORM_INTEGRATION=1 \
DATABASE_URL=postgresql+psycopg://homelab:change-me-for-local-development@127.0.0.1:15432/homelab_tycoon \
VALKEY_URL=redis://127.0.0.1:16379/0 pytest
cd ../frontend
HT_ACCEPTANCE_MAIL=http://127.0.0.1:18025 npx playwright test
```

From the repository root, run `bash scripts/scan-compose-images.sh -p ht-rm002 -f compose.yaml -f compose.acceptance.yaml`
to scan the four runtime images and the patched test mailbox. Migration downgrade deletes the RM-002 schemas and the data
inside them. Exercise downgrade on disposable data and back up authoritative PostgreSQL data
before any downgrade of a persistent installation.
