"""Add independent world enrollment policies without changing player identities."""

from alembic import op

revision = "20261206_0004"
down_revision = "20261206_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE worlds.worlds ADD COLUMN enrollment text")
    op.execute("""UPDATE worlds.worlds SET enrollment =
                  CASE WHEN access = 'open' THEN 'public' ELSE 'invitation' END""")
    op.execute("""ALTER TABLE worlds.worlds ALTER COLUMN enrollment SET NOT NULL,
                  ALTER COLUMN enrollment SET DEFAULT 'invitation',
                  ADD CONSTRAINT world_enrollment_valid CHECK (
                    enrollment IN ('public','invitation','approval','closed')
                    AND (enrollment <> 'public' OR access = 'open'))""")
    op.execute("""ALTER TABLE worlds.access_grants DROP CONSTRAINT access_grants_role_check,
                  ADD CONSTRAINT access_grants_role_check
                  CHECK (role IN ('player','operator','administrator'))""")
    op.execute("""CREATE TABLE worlds.enrollment_invitations (
                  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                  world_id uuid NOT NULL REFERENCES worlds.worlds,
                  account_id uuid NOT NULL REFERENCES identity.accounts,
                  created_at timestamptz NOT NULL DEFAULT now(),
                  expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
                  redeemed_at timestamptz,
                  revoked_at timestamptz,
                  CHECK (redeemed_at IS NULL OR revoked_at IS NULL))""")
    op.execute("""CREATE UNIQUE INDEX enrollment_invitation_pending
                  ON worlds.enrollment_invitations (world_id, account_id)
                  WHERE redeemed_at IS NULL AND revoked_at IS NULL""")
    op.execute("""CREATE TABLE worlds.enrollment_applications (
                  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                  world_id uuid NOT NULL REFERENCES worlds.worlds,
                  account_id uuid NOT NULL REFERENCES identity.accounts,
                  created_at timestamptz NOT NULL DEFAULT now(),
                  status text NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','approved','rejected')),
                  decided_at timestamptz,
                  CHECK ((status = 'pending') = (decided_at IS NULL)))""")
    op.execute("""CREATE UNIQUE INDEX enrollment_application_pending
                  ON worlds.enrollment_applications (world_id, account_id)
                  WHERE status = 'pending'""")
    op.execute("""CREATE INDEX enrollment_application_account
                  ON worlds.enrollment_applications (account_id, world_id, created_at DESC)""")


def downgrade() -> None:
    op.execute("LOCK TABLE worlds.worlds, worlds.access_grants, worlds.players IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$
                  BEGIN
                    IF EXISTS (
                      SELECT 1 FROM worlds.worlds w
                      JOIN worlds.access_grants g ON g.world_id=w.id
                      LEFT JOIN worlds.players p ON p.world_id=g.world_id AND p.account_id=g.account_id
                      WHERE w.enrollment='closed' AND p.id IS NULL
                    ) THEN
                      RAISE EXCEPTION 'Cannot downgrade: closed worlds have grants without players'
                        USING HINT = 'Back up the database and revoke affected grants before rollback.';
                    END IF;
                  END $$""")
    op.drop_table("enrollment_applications", schema="worlds")
    op.drop_table("enrollment_invitations", schema="worlds")
    op.execute("UPDATE worlds.access_grants SET role='operator' WHERE role='administrator'")
    op.execute("""ALTER TABLE worlds.access_grants DROP CONSTRAINT access_grants_role_check,
                  ADD CONSTRAINT access_grants_role_check CHECK (role IN ('player','operator'))""")
    # The old schema cannot express closed enrollment. Keep current players authorized
    # and keep every non-public world restricted on rollback.
    op.execute("""INSERT INTO worlds.access_grants (world_id,account_id,role)
                  SELECT p.world_id,p.account_id,'player' FROM worlds.players p
                  JOIN worlds.worlds w ON w.id=p.world_id
                  WHERE w.access='open' AND w.enrollment <> 'public'
                  ON CONFLICT DO NOTHING""")
    op.execute("UPDATE worlds.worlds SET access='restricted' WHERE enrollment <> 'public'")
    op.execute("ALTER TABLE worlds.worlds DROP COLUMN enrollment")
