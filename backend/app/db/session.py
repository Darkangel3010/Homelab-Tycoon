from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.core.config import get_settings


def create_database_engine() -> Engine:
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        hide_parameters=True,
        pool_timeout=2,
        connect_args={"connect_timeout": 2, "options": "-c statement_timeout=2000 -c timezone=UTC"},
    )


engine = create_database_engine()


def database_is_ready() -> bool:
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
    except SQLAlchemyError:
        return False
    return True


async def close_database() -> None:
    engine.dispose()


def retryable_transaction(error: DBAPIError) -> bool:
    return getattr(error.orig, "sqlstate", None) in {"57014", "55P03", "40001", "40P01"}
