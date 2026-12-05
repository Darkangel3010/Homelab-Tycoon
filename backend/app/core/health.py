from asyncio import gather

from fastapi.concurrency import run_in_threadpool
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.db.session import database_is_ready


async def valkey_is_ready() -> bool:
    client = Redis.from_url(get_settings().valkey_url, socket_connect_timeout=1, socket_timeout=1)
    try:
        return bool(await client.ping())
    except RedisError:
        return False
    finally:
        await client.aclose()


async def dependencies_are_ready() -> bool:
    database_ready, cache_ready = await gather(
        run_in_threadpool(database_is_ready), valkey_is_ready()
    )
    return database_ready and cache_ready
