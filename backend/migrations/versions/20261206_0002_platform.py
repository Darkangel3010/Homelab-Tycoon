"""Add platform identity, world access, scoped credentials and audit records."""

from alembic import op

revision = "20261206_0002"
down_revision = "20261205_0001"
branch_labels = None
depends_on = None

DDL = (
    "CREATE SCHEMA identity",
    "CREATE SCHEMA worlds",
    "CREATE SCHEMA organizations",
    "CREATE SCHEMA audit",
    """CREATE TABLE identity.accounts (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        username varchar(32) NOT NULL UNIQUE,
        email varchar(254) NOT NULL UNIQUE,
        password_hash text NOT NULL,
        role text NOT NULL DEFAULT 'player' CHECK (role IN ('player','administrator')),
        approved boolean NOT NULL,
        CHECK (username = lower(username) AND email = lower(email))
    )""",
    """CREATE TABLE identity.invitations (email varchar(254) PRIMARY KEY)""",
    """CREATE TABLE identity.challenges (
        verifier char(64) PRIMARY KEY,
        purpose text NOT NULL CHECK (purpose IN ('register','reset')),
        email varchar(254) NOT NULL,
        username varchar(32) NOT NULL,
        expires_at timestamptz NOT NULL
    )""",
    "CREATE INDEX challenges_expiry ON identity.challenges (expires_at)",
    """CREATE TABLE identity.sessions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        verifier char(64) NOT NULL UNIQUE,
        account_id uuid NOT NULL REFERENCES identity.accounts,
        expires_at timestamptz NOT NULL,
        revoked_at timestamptz
    )""",
    "CREATE INDEX sessions_account ON identity.sessions (account_id)",
    """CREATE TABLE worlds.worlds (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        name varchar(80) NOT NULL,
        access text NOT NULL CHECK (access IN ('open','restricted')),
        kind text NOT NULL CHECK (kind IN ('main','private','development')),
        active boolean NOT NULL DEFAULT true,
        version integer NOT NULL DEFAULT 1 CHECK (version > 0),
        CHECK (kind = 'main' OR access = 'restricted')
    )""",
    """CREATE TABLE worlds.access_grants (
        world_id uuid NOT NULL REFERENCES worlds.worlds,
        account_id uuid NOT NULL REFERENCES identity.accounts,
        role text NOT NULL CHECK (role IN ('player','operator')),
        PRIMARY KEY (world_id, account_id)
    )""",
    """CREATE TABLE worlds.players (
        id uuid NOT NULL DEFAULT gen_random_uuid(),
        world_id uuid NOT NULL REFERENCES worlds.worlds,
        account_id uuid NOT NULL REFERENCES identity.accounts,
        PRIMARY KEY (id, world_id),
        UNIQUE (world_id, account_id)
    )""",
    """CREATE TABLE organizations.organizations (
        id uuid NOT NULL DEFAULT gen_random_uuid(),
        world_id uuid NOT NULL REFERENCES worlds.worlds,
        name varchar(80) NOT NULL,
        PRIMARY KEY (id, world_id)
    )""",
    """CREATE TABLE organizations.memberships (
        world_id uuid NOT NULL,
        organization_id uuid NOT NULL,
        player_id uuid NOT NULL,
        role text NOT NULL CHECK (role IN
            ('owner','director','administrator','operator','engineer','helpdesk','read_only')),
        PRIMARY KEY (world_id, organization_id, player_id),
        FOREIGN KEY (organization_id, world_id) REFERENCES organizations.organizations,
        FOREIGN KEY (player_id, world_id) REFERENCES worlds.players
    )""",
    """CREATE TABLE identity.api_tokens (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        verifier char(64) NOT NULL UNIQUE,
        player_id uuid NOT NULL,
        world_id uuid NOT NULL,
        organization_id uuid,
        scope text NOT NULL CHECK (scope IN ('player:read','organization:read')),
        expires_at timestamptz NOT NULL,
        revoked_at timestamptz,
        FOREIGN KEY (player_id, world_id) REFERENCES worlds.players,
        FOREIGN KEY (organization_id, world_id, player_id) REFERENCES organizations.memberships
            (organization_id, world_id, player_id) ON DELETE CASCADE,
        CHECK ((organization_id IS NULL) = (scope = 'player:read'))
    )""",
    "CREATE INDEX api_tokens_player ON identity.api_tokens (world_id, player_id)",
    """CREATE TABLE audit.events (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        occurred_at timestamptz NOT NULL DEFAULT now(),
        actor_id uuid REFERENCES identity.accounts,
        world_id uuid REFERENCES worlds.worlds,
        organization_id uuid,
        target_id uuid,
        action text NOT NULL,
        FOREIGN KEY (organization_id, world_id) REFERENCES organizations.organizations,
        CHECK (organization_id IS NULL OR world_id IS NOT NULL)
    )""",
)


def upgrade() -> None:
    for statement in DDL:
        op.execute(statement)


def downgrade() -> None:
    for name in (
        "audit.events",
        "identity.api_tokens",
        "organizations.memberships",
        "organizations.organizations",
        "worlds.players",
        "worlds.access_grants",
        "worlds.worlds",
        "identity.sessions",
        "identity.challenges",
        "identity.invitations",
        "identity.accounts",
    ):
        op.drop_table(name.split(".")[1], schema=name.split(".")[0])
    for schema in ("audit", "organizations", "worlds", "identity"):
        op.execute(f"DROP SCHEMA {schema}")
