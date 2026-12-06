"""Platform credentials and request authorization."""

from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from secrets import token_urlsafe
from threading import BoundedSemaphore
from typing import Annotated, Any, Literal, NoReturn
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, Header, Request
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import Connection, RowMapping, text

from app.core.config import get_settings
from app.db.session import engine

COOKIE = "ht_session"
PASSWORDS = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=1)
DUMMY_HASH = PASSWORDS.hash(token_urlsafe())
PASSWORD_SLOTS = BoundedSemaphore(4)
cookie_auth = APIKeyCookie(name=COOKIE, auto_error=False)
bearer_auth = HTTPBearer(auto_error=False)


class PlatformError(Exception):
    def __init__(self, status: int, code: str, message_key: str) -> None:
        self.status = status
        self.code = code
        self.message_key = message_key


def unauthorized() -> NoReturn:
    raise PlatformError(401, "UNAUTHENTICATED", message_key="errors.unauthenticated")


def denied() -> NoReturn:
    raise PlatformError(403, "FORBIDDEN", message_key="errors.forbidden")


def missing() -> NoReturn:
    raise PlatformError(404, "NOT_FOUND", message_key="errors.not_found")


def unavailable() -> NoReturn:
    raise PlatformError(503, "SERVICE_UNAVAILABLE", message_key="errors.api_unavailable")


def transaction() -> Iterator[Connection]:
    with engine.begin() as conn:
        yield conn


DB = Annotated[Connection, Depends(transaction, scope="function")]


def row(conn: Connection, query: str, **values: Any) -> RowMapping | None:
    return conn.execute(text(query), values).mappings().one_or_none()


def audit(
    conn: Connection,
    action: str,
    actor: UUID | None = None,
    *,
    world: UUID | None = None,
    organization: UUID | None = None,
    target: UUID | None = None,
) -> None:
    conn.execute(
        text("""INSERT INTO audit.events (action, actor_id, world_id, organization_id, target_id)
                 VALUES (:action, :actor, :world, :organization, :target)"""),
        dict(action=action, actor=actor, world=world, organization=organization, target=target),
    )


def verifier(secret: str) -> str:
    return sha256(secret.encode()).hexdigest()


def hash_password(password: str) -> str:
    if not PASSWORD_SLOTS.acquire(blocking=False):
        unavailable()
    try:
        return PASSWORDS.hash(password)
    finally:
        PASSWORD_SLOTS.release()


def password_matches(encoded: str, password: str) -> bool:
    if not PASSWORD_SLOTS.acquire(blocking=False):
        unavailable()
    try:
        return PASSWORDS.verify(encoded, password)
    except VerificationError:
        return False
    finally:
        PASSWORD_SLOTS.release()


CSRF_HEADER = "X-Homelab-Request"


def csrf(_: Annotated[Literal["1"], Header(alias=CSRF_HEADER)]) -> None:
    """Require a header that cross-origin browser scripts need preflight permission to send."""


def throttle(request: Request, operation: str, identity: str) -> None:
    settings = get_settings()
    peer = request.client.host if request.client else "unknown"
    with Redis.from_url(settings.valkey_url, socket_timeout=1, socket_connect_timeout=1) as redis:
        try:
            with redis.pipeline() as pipe:
                for bucket, value in (("peer", peer), ("identity", identity)):
                    key = f"ht:auth:{operation}:{bucket}:{verifier(value)}"
                    pipe.incr(key)
                    pipe.expire(key, settings.auth_rate_window, nx=True)
                per_peer, _, per_identity, _ = pipe.execute()
        except RedisError:
            unavailable()
    if per_peer > settings.auth_peer_limit or per_identity > settings.auth_identity_limit:
        raise PlatformError(429, "RATE_LIMITED", message_key="errors.rate_limited")


@dataclass(frozen=True)
class Principal:
    account: UUID
    role: str
    credential: UUID
    world: UUID | None = None
    player: UUID | None = None
    organization: UUID | None = None
    scope: str | None = None


def current(
    conn: DB,
    request: Request,
    cookie: Annotated[str | None, Depends(cookie_auth)],
    bearer: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_auth)],
) -> Principal:
    if "authorization" in request.headers:
        if bearer is None or len(bearer.credentials) != 43:
            unauthorized()
        token = row(
            conn,
            """SELECT t.id, t.world_id, t.player_id, t.organization_id, t.scope, a.id AS account_id
               FROM identity.api_tokens t
               JOIN worlds.players p ON (p.id,p.world_id) = (t.player_id,t.world_id)
               JOIN identity.accounts a ON a.id = p.account_id
               WHERE verifier = :verifier AND revoked_at IS NULL AND expires_at > now()
                 AND a.approved""",
            verifier=verifier(bearer.credentials),
        )
        if token is None:
            unauthorized()
        return Principal(
            token.account_id,
            "player",
            token.id,
            token.world_id,
            token.player_id,
            token.organization_id,
            token.scope,
        )
    return session_principal(conn, cookie)


def session_principal(conn: Connection, cookie: str | None) -> Principal:
    if cookie is None or len(cookie) != 43:
        unauthorized()
    session = row(
        conn,
        """SELECT a.id AS account_id, a.role, s.id FROM identity.sessions s
           JOIN identity.accounts a ON a.id = s.account_id
           WHERE verifier = :verifier AND revoked_at IS NULL AND expires_at > now() AND
           a.approved""",
        verifier=verifier(cookie),
    )
    if session is None:
        unauthorized()
    return Principal(session.account_id, session.role, session.id)


Actor = Annotated[Principal, Depends(current)]


def session_only(
    conn: DB, request: Request, cookie: Annotated[str | None, Depends(cookie_auth)]
) -> Principal:
    if "authorization" in request.headers:
        denied()
    return session_principal(conn, cookie)


Browser = Annotated[Principal, Depends(session_only)]


def session_write(actor: Browser, _: Annotated[None, Depends(csrf)]) -> Principal:
    return actor


BrowserWrite = Annotated[Principal, Depends(session_write)]


def administrator(actor: Browser) -> Principal:
    if actor.role != "administrator":
        denied()
    return actor


Admin = Annotated[Principal, Depends(administrator)]


def administrator_write(actor: Admin, _: Annotated[None, Depends(csrf)]) -> Principal:
    return actor


AdminWrite = Annotated[Principal, Depends(administrator_write)]
