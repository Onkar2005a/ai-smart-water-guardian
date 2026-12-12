from __future__ import annotations

import argparse
import getpass
import os
from uuid import uuid4

from dotenv import load_dotenv
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from backend.app.core.security import hash_secret
from database.models import AuditLog, Role, User, UserRole


def bootstrap_admin() -> None:
    load_dotenv(os.environ.get("AIWG_MIGRATION_ENV_FILE", ".env.migration"), override=False)
    migration_url = os.environ.get("MIGRATION_DATABASE_URL")
    if not migration_url:
        raise SystemExit("MIGRATION_DATABASE_URL is required for one-time administrator bootstrap.")
    engine = create_engine(migration_url, pool_pre_ping=True)
    try:
        email = input("Administrator email: ").strip()
        display_name = input("Administrator display name: ").strip()
        password = getpass.getpass("New administrator password (12+ characters): ")
        confirmation = getpass.getpass("Confirm password: ")
        try:
            email = str(TypeAdapter(EmailStr).validate_python(email))
        except ValidationError as exc:
            raise SystemExit("A valid email address is required.") from exc
        if not display_name or len(display_name) > 160:
            raise SystemExit("Display name must contain 1 to 160 characters.")
        if len(password) < 12 or len(password) > 128 or password != confirmation:
            raise SystemExit("Password confirmation failed or password length must be 12 to 128 characters.")
        with Session(engine) as db:
            lock_result = db.execute(text("""
                DECLARE @result int;
                EXEC @result = sys.sp_getapplock
                    @Resource = N'AIWG.AdminBootstrap',
                    @LockMode = 'Exclusive',
                    @LockOwner = 'Transaction',
                    @LockTimeout = 10000;
                SELECT @result;
            """)).scalar_one()
            if lock_result < 0:
                raise SystemExit("Could not obtain the one-time administrator bootstrap lock.")
            admin_role = db.scalar(select(Role).where(Role.code == "admin"))
            if admin_role is not None and db.scalar(select(UserRole.user_id).where(UserRole.role_id == admin_role.id)) is not None:
                raise SystemExit("An administrator is already assigned; bootstrap is one-time and has stopped.")
            normalized = email.casefold()
            if not email or not display_name or db.scalar(select(User.id).where(User.email_normalized == normalized)):
                raise SystemExit("Email/name is invalid or the account already exists.")
            if admin_role is None:
                admin_role = Role(id=uuid4(), code="admin", description="Global administrator")
                db.add(admin_role)
                db.flush()
            user = User(email=email, email_normalized=normalized, display_name=display_name, password_hash=hash_secret(password))
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role_id=admin_role.id))
            db.add(AuditLog(actor_user_id=user.id, action="admin.bootstrap", resource_type="user", resource_id=str(user.id)))
            db.commit()
            print("Administrator account created. Store its password in your approved credential manager.")
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="aiwg-backend")
    parser.add_argument("command", choices=["bootstrap-admin"])
    command = parser.parse_args().command
    if command == "bootstrap-admin":
        bootstrap_admin()


if __name__ == "__main__":
    main()
