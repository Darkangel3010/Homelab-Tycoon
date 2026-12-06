"""Verify the rollback guard without changing the acceptance stack's revision."""

import os
from importlib import import_module

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.session import engine

pytestmark = pytest.mark.skipif(
    os.environ.get("HT_PLATFORM_INTEGRATION") != "1", reason="requires isolated PostgreSQL"
)


def test_closed_world_downgrade_blocks_unentered_grants_and_preserves_members() -> None:
    migration = import_module("migrations.versions.20261206_0004_world_enrollment")
    with engine.connect() as conn, conn.begin() as transaction:
        accounts = (
            conn.execute(
                text("""INSERT INTO identity.accounts (username,email,password_hash,approved)
                  VALUES ('migration-member','member@example.test','fixture',true),
                         ('migration-pending','pending@example.test','fixture',true)
                  RETURNING id""")
            )
            .scalars()
            .all()
        )
        world = conn.scalar(
            text("""INSERT INTO worlds.worlds (name,access,kind,enrollment)
                VALUES ('Rollback fixture','open','main','closed') RETURNING id""")
        )
        member, pending = accounts
        player = conn.scalar(
            text("INSERT INTO worlds.players (world_id,account_id) VALUES (:w,:a) RETURNING id"),
            {"w": world, "a": member},
        )
        conn.execute(
            text("""INSERT INTO worlds.access_grants (world_id,account_id,role)
              VALUES (:w,:member,'administrator'),(:w,:pending,'player')"""),
            {"w": world, "member": member, "pending": pending},
        )
        with Operations.context(MigrationContext.configure(conn)):
            with (
                pytest.raises(DBAPIError, match="closed worlds have grants without players"),
                conn.begin_nested(),
            ):
                migration.downgrade()
            assert (
                conn.scalar(text("SELECT enrollment FROM worlds.worlds WHERE id=:w"), {"w": world})
                == "closed"
            )
            conn.execute(
                text("DELETE FROM worlds.access_grants WHERE world_id=:w AND account_id=:a"),
                {"w": world, "a": pending},
            )
            migration.downgrade()
        assert (
            conn.scalar(text("SELECT access FROM worlds.worlds WHERE id=:w"), {"w": world})
            == "restricted"
        )
        assert (
            conn.scalar(
                text("SELECT role FROM worlds.access_grants WHERE world_id=:w AND account_id=:a"),
                {"w": world, "a": member},
            )
            == "operator"
        )
        assert (
            conn.scalar(
                text("SELECT id FROM worlds.players WHERE world_id=:w AND account_id=:a"),
                {"w": world, "a": member},
            )
            == player
        )
        assert conn.scalar(text("SELECT to_regclass('worlds.enrollment_applications') IS NULL"))
        transaction.rollback()
