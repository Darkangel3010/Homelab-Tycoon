from redis.asyncio import Redis

from app.core.config import get_settings
from app.db.session import database_is_ready


async def valkey_is_ready() -> bool:
    client = Redis.from_url(get_settings().valkey_url, decode_responses=True)
    try:
        return bool(await client.ping())
    except Exception:
        return False
    finally:
        await client.aclose()


async def dependencies_are_ready() -> bool:
    database_ready, cache_ready = await database_is_ready(), await valkey_is_ready()
    return database_ready and cache_ready

