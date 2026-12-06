"""Offline administrator provisioning for operators with database access."""

from getpass import getpass

from sqlalchemy import text

from app.db.session import engine
from app.platform.identity import Completion, Registration
from app.platform.security import PASSWORDS, audit, row


def main() -> None:
    try:
        enrollment = Registration(username=input("Username: "), email=input("Email: "))
        password = getpass("Password: ")
        if password != getpass("Repeat password: "):
            raise ValueError
        Completion(code="x" * 43, password=password)
    except ValueError:
        raise SystemExit("Invalid account input or password mismatch") from None
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(202612060002)"))
        if row(conn, "SELECT id FROM identity.accounts WHERE role='administrator' LIMIT 1"):
            raise SystemExit("An administrator already exists")
        created = row(
            conn,
            """INSERT INTO identity.accounts (username,email,password_hash,role,approved)
               VALUES (:username,:email,:password,'administrator',true)
               ON CONFLICT DO NOTHING RETURNING id""",
            username=enrollment.username.lower(),
            email=enrollment.email.lower(),
            password=PASSWORDS.hash(password),
        )
        if created is None:
            raise SystemExit("Account conflicts with an existing identity")
        audit(conn, "administrator.provisioned", created.id, target=created.id)


if __name__ == "__main__":
    main()
