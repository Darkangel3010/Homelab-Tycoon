"""Disposable databases for schema and multi-session clock tests."""

from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.db.session import engine


@pytest.fixture
def migration_database():
    name = f"technology_migration_{uuid4().hex}"
    # Database creation and removal may wait for a checkpoint. Keep this allowance
    # limited to the fixture's administrative connection.
    with create_engine(
        engine.url,
        poolclass=NullPool,
        isolation_level="AUTOCOMMIT",
        connect_args={"options": "-c statement_timeout=30000"},
    ).connect() as admin:
        admin.exec_driver_sql(f"CREATE DATABASE {name}")
        isolated = create_engine(
            engine.url.set(database=name),
            poolclass=NullPool,
            connect_args={"options": "-c statement_timeout=2000 -c timezone=UTC"},
        )
        try:
            yield isolated
        finally:
            isolated.dispose()
            admin.exec_driver_sql(f"DROP DATABASE {name}")


@pytest.fixture
def clock_database(migration_database):
    scripts = ScriptDirectory.from_config(Config("alembic.ini"))
    with migration_database.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            for script in reversed(list(scripts.walk_revisions("base", "head"))):
                script.module.upgrade()
    return migration_database
