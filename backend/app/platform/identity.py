"""Local account enrollment, recovery and browser session lifecycle."""

import logging
import smtplib
import ssl
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import engine
from app.platform.security import (
    COOKIE,
    DB,
    DUMMY_HASH,
    Admin,
    AdminWrite,
    Browser,
    BrowserWrite,
    PlatformError,
    audit,
    csrf,
    denied,
    hash_password,
    missing,
    password_matches,
    row,
    throttle,
    unauthorized,
    unavailable,
)

from .security import verifier

router = APIRouter(tags=["identity"])
Username = Annotated[str, Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_.-]+$")]
Email = Annotated[
    str, Field(max_length=254, pattern=r"^[a-zA-Z0-9_.+%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
]
Password = Annotated[str, Field(min_length=12, max_length=128)]
Code = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{43}$")]


class Address(BaseModel):
    email: Email


class Registration(Address):
    username: Username


class Completion(BaseModel):
    code: Code
    password: Password


class Verification(Completion):
    username: Username | None = None


class Login(BaseModel):
    username: Username
    password: Annotated[str, Field(min_length=1, max_length=128)]


class Account(BaseModel):
    username: str
    role: Literal["player", "administrator"]


class AdminAccount(Account):
    id: UUID
    approved: bool


class Approval(BaseModel):
    approved: bool


def send_code(email: str, code: str) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["From"] = settings.smtp_sender
    message["To"] = email
    message["Subject"] = "Homelab Tycoon"
    # The body contains only the technical, single-use code.
    message.set_content(code)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as smtp:
            if settings.smtp_starttls:
                smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logging.getLogger(__name__).warning("Account code delivery failed")


def require_mail() -> None:
    if not get_settings().smtp_host or not get_settings().smtp_sender:
        unavailable()


def insert_challenge(conn: Connection, purpose: str, email: str, username: str) -> str:
    code = token_urlsafe(32)
    conn.execute(text("DELETE FROM identity.challenges WHERE expires_at <= now()"))
    conn.execute(
        text("""INSERT INTO identity.challenges (verifier, purpose, email, username, expires_at)
                 VALUES (:verifier, :purpose, :email, :username, now() + interval '20 minutes')"""),
        dict(verifier=verifier(code), purpose=purpose, email=email, username=username),
    )
    return code


@router.post("/auth/register", status_code=202, dependencies=[Depends(csrf)])
def register(body: Registration, request: Request, conn: DB, tasks: BackgroundTasks) -> None:
    email, username = body.email.lower(), body.username.lower()
    throttle(request, "register", email)
    if get_settings().auth_registration == "closed":
        return
    require_mail()
    # Issuing codes to duplicate addresses preserves the same observable response.
    if (
        get_settings().auth_registration == "invitation"
        and row(
            conn,
            "SELECT email FROM identity.invitations WHERE email = :email AND redeemed_at IS NULL",
            email=email,
        )
        is None
    ):
        return
    tasks.add_task(send_code, email, insert_challenge(conn, "register", email, username))


def consume(conn: DB, code: str, purpose: str) -> tuple[str, str]:
    challenge = row(
        conn,
        """DELETE FROM identity.challenges WHERE verifier = :verifier AND purpose = :purpose
           AND expires_at > now() RETURNING email, username""",
        verifier=verifier(code),
        purpose=purpose,
    )
    if challenge is None:
        raise PlatformError(400, "INVALID_CODE", message_key="errors.invalid_code")
    return str(challenge.email), str(challenge.username)


@router.post("/auth/verify", status_code=204, dependencies=[Depends(csrf)])
def verify(body: Verification, request: Request, conn: DB) -> None:
    throttle(request, "verify", verifier(body.code))
    mode = get_settings().auth_registration
    if mode == "closed":
        denied()
    email, requested_name = consume(conn, body.code, "register")
    if row(conn, "SELECT id FROM identity.accounts WHERE email=:email", email=email):
        return
    invitation = None
    if mode == "invitation":
        invitation = row(
            conn,
            "SELECT id FROM identity.invitations "
            "WHERE email=:email AND redeemed_at IS NULL FOR UPDATE",
            email=email,
        )
        if invitation is None:
            # A concurrent redemption may have created this account while we waited.
            if row(conn, "SELECT id FROM identity.accounts WHERE email=:email", email=email):
                return
            denied()
    account = row(
        conn,
        """INSERT INTO identity.accounts (username,email,password_hash,approved)
           VALUES (:username,:email,:password,:approved) ON CONFLICT DO NOTHING RETURNING id""",
        username=(body.username or requested_name).lower(),
        email=email,
        password=hash_password(body.password),
        approved=mode != "approval",
    )
    if account is None:
        if row(conn, "SELECT id FROM identity.accounts WHERE email=:email", email=email):
            return
        # The transaction rolls back challenge consumption, allowing the same mailbox
        # holder to submit another username until the original challenge expires.
        raise PlatformError(409, "USERNAME_UNAVAILABLE", message_key="errors.username_unavailable")
    if invitation is not None:
        conn.execute(
            text("UPDATE identity.invitations SET redeemed_at=now() WHERE id=:id"),
            {"id": invitation.id},
        )
        audit(conn, "account.invitation_redeemed", account.id, target=invitation.id)
    audit(conn, "account.registered", account.id, target=account.id)


def deliver_recovery(email: str) -> None:
    code = None
    try:
        with engine.begin() as conn:
            account = row(
                conn,
                "SELECT id FROM identity.accounts WHERE email=:email AND approved",
                email=email,
            )
            if account is not None:
                code = insert_challenge(conn, "reset", email, "")
    except SQLAlchemyError:
        logging.getLogger(__name__).warning("Account recovery storage unavailable")
        return
    if code is not None:
        send_code(email, code)


@router.post("/auth/reset", status_code=202, dependencies=[Depends(csrf)])
def request_reset(body: Address, request: Request, _: DB, tasks: BackgroundTasks) -> None:
    email = body.email.lower()
    throttle(request, "reset", email)
    require_mail()
    # Perform eligibility checks and any delivery after the identical public response.
    tasks.add_task(deliver_recovery, email)


def revoke_account_credentials(conn: Connection, account_id: UUID) -> None:
    conn.execute(
        text(
            "UPDATE identity.sessions SET revoked_at = now() "
            "WHERE account_id = :id AND revoked_at IS NULL"
        ),
        {"id": account_id},
    )
    conn.execute(
        text("""UPDATE identity.api_tokens t SET revoked_at = now() FROM worlds.players p
                WHERE (t.player_id,t.world_id) = (p.id,p.world_id)
                AND p.account_id = :id AND t.revoked_at IS NULL"""),
        {"id": account_id},
    )


@router.post("/auth/reset/complete", status_code=204, dependencies=[Depends(csrf)])
def reset(body: Completion, request: Request, conn: DB) -> None:
    throttle(request, "reset-complete", verifier(body.code))
    row(
        conn,
        """SELECT a.id FROM identity.accounts a JOIN identity.challenges c ON c.email=a.email
                 WHERE c.verifier=:verifier AND c.purpose='reset' FOR UPDATE OF a""",
        verifier=verifier(body.code),
    )
    email, _ = consume(conn, body.code, "reset")
    account = row(
        conn,
        """UPDATE identity.accounts SET password_hash = :password WHERE email = :email AND approved
           RETURNING id""",
        password=hash_password(body.password),
        email=email,
    )
    if account:
        revoke_account_credentials(conn, account.id)
        conn.execute(
            text("DELETE FROM identity.challenges WHERE email = :email AND purpose = 'reset'"),
            {"email": email},
        )
        audit(conn, "account.password_reset", account.id, target=account.id)


@router.post(
    "/auth/login",
    dependencies=[Depends(csrf)],
)
def login(body: Login, request: Request, response: Response, conn: DB) -> Account:
    username = body.username.lower()
    throttle(request, "login", username)
    account = row(
        conn,
        "SELECT id, username, role, approved, password_hash FROM identity.accounts WHERE "
        "username = :username",
        username=username,
    )
    if not password_matches(account.password_hash if account else DUMMY_HASH, body.password):
        unauthorized()
    if account is None or not account.approved:
        unauthorized()
    # Serialize credential issuance with approval changes and password resets.
    locked = row(
        conn,
        "SELECT approved,password_hash FROM identity.accounts WHERE id = :id FOR UPDATE",
        id=account.id,
    )
    if locked is None or not locked.approved or locked.password_hash != account.password_hash:
        unauthorized()
    prior = request.cookies.get(COOKIE)
    if prior and len(prior) == 43:
        conn.execute(
            text(
                "UPDATE identity.sessions SET revoked_at = now() "
                "WHERE verifier = :verifier AND revoked_at IS NULL"
            ),
            {"verifier": verifier(prior)},
        )
    secret = token_urlsafe(32)
    settings = get_settings()
    lifetime = timedelta(hours=settings.auth_session_hours)
    session = row(
        conn,
        """INSERT INTO identity.sessions (account_id, verifier, expires_at)
           VALUES (:account,:verifier,:expires) RETURNING id""",
        account=account.id,
        verifier=verifier(secret),
        expires=datetime.now(UTC) + lifetime,
    )
    if session is None:
        raise RuntimeError("Expected a row from INSERT RETURNING")
    audit(conn, "session.created", account.id, target=session.id)
    response.set_cookie(
        COOKIE,
        secret,
        max_age=int(lifetime.total_seconds()),
        httponly=True,
        secure=settings.auth_secure_cookie,
        samesite="strict",
        path="/api/v1",
    )
    return Account(username=account.username, role=account.role)


@router.get("/auth/me")
def me(conn: DB, actor: Browser) -> Account:
    account = row(
        conn, "SELECT username, role FROM identity.accounts WHERE id = :id", id=actor.account
    )
    return Account.model_validate(account)


@router.post("/auth/logout", status_code=204)
def logout(response: Response, conn: DB, actor: BrowserWrite) -> None:
    conn.execute(
        text("UPDATE identity.sessions SET revoked_at = now() WHERE id = :id"),
        {"id": actor.credential},
    )
    audit(conn, "session.revoked", actor.account, target=actor.credential)
    response.delete_cookie(
        COOKIE,
        path="/api/v1",
        secure=get_settings().auth_secure_cookie,
        httponly=True,
        samesite="strict",
    )


@router.post("/admin/invitations", status_code=204)
def invite(body: Address, conn: DB, actor: AdminWrite) -> None:
    candidate = uuid4()
    invitation = row(
        conn,
        """INSERT INTO identity.invitations (email,id) VALUES (:email,:id)
           ON CONFLICT (email) DO UPDATE SET email=excluded.email RETURNING id""",
        email=body.email.lower(),
        id=candidate,
    )
    if invitation is None:
        raise RuntimeError("Expected invitation ID")
    action = "account.invited" if invitation.id == candidate else "account.invitation_repeated"
    audit(conn, action, actor.account, target=invitation.id)


@router.put("/admin/accounts/{username}/approval", status_code=204)
def approve(username: Username, body: Approval, conn: DB, actor: AdminWrite) -> None:
    account = row(
        conn,
        """UPDATE identity.accounts SET approved = :approved WHERE username = :username
        AND role = 'player'
           RETURNING id""",
        approved=body.approved,
        username=username.lower(),
    )
    if account is None:
        missing()
    if not body.approved:
        revoke_account_credentials(conn, account.id)
    audit(
        conn,
        "account.approved" if body.approved else "account.suspended",
        actor.account,
        target=account.id,
    )


@router.get("/admin/accounts/{username}")
def lookup_account(username: Username, conn: DB, _: Admin) -> AdminAccount:
    account = row(
        conn,
        "SELECT id,username,role,approved FROM identity.accounts WHERE username=:username",
        username=username.lower(),
    )
    if account is None:
        missing()
    return AdminAccount.model_validate(account)


class SessionInfo(BaseModel):
    id: UUID
    expires_at: datetime


@router.get("/auth/sessions")
def sessions(conn: DB, actor: Browser) -> list[SessionInfo]:
    rows = conn.execute(
        text("""SELECT id,expires_at FROM identity.sessions WHERE account_id=:account
                AND revoked_at IS NULL AND expires_at > now() ORDER BY expires_at DESC"""),
        {"account": actor.account},
    )
    return [SessionInfo.model_validate(item) for item in rows.mappings()]


@router.delete("/auth/sessions/{session_id}", status_code=204)
def revoke_session(session_id: UUID, conn: DB, actor: BrowserWrite) -> None:
    revoked = row(
        conn,
        """UPDATE identity.sessions SET revoked_at=now() WHERE id=:id AND account_id=:account
           AND revoked_at IS NULL RETURNING id""",
        id=session_id,
        account=actor.account,
    )
    if revoked is None:
        missing()
    audit(conn, "session.revoked", actor.account, target=session_id)


class AuditEvent(BaseModel):
    id: int
    occurred_at: datetime
    actor_id: UUID | None
    world_id: UUID | None
    organization_id: UUID | None
    target_id: UUID | None
    action: str
    previous_technology_year_seconds: int | None
    new_technology_year_seconds: int | None


@router.get("/admin/audit")
def audit_events(
    conn: DB, _: Admin, before: Annotated[int | None, Field(ge=1, le=9223372036854775807)] = None
) -> list[AuditEvent]:
    events = conn.execute(
        text("""SELECT id,occurred_at,actor_id,world_id,organization_id,target_id,action,
                       previous_technology_year_seconds,new_technology_year_seconds
                FROM audit.events WHERE id < coalesce(CAST(:before AS bigint), 9223372036854775807)
                ORDER BY id DESC LIMIT 100"""),
        {"before": before},
    )
    return [AuditEvent.model_validate(item) for item in events.mappings()]
