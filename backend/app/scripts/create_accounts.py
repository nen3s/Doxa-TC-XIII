"""Create the standard Doxa user accounts."""

import argparse
import os
from uuid import uuid4

from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import Role
from app.core.security import hash_password
from app.models.tables import User


ACCOUNTS = (
    ("nassim@doxa.dz", "Nassim Hamdi", Role.MANAGER, "Commercial", []),
    ("karim@doxa.dz", "Karim Boudiaf", Role.MANAGER, "IT", []),
    ("lamia@doxa.dz", "Lamia Ferhat", Role.MANAGER, "Marketing", []),
    ("samira@doxa.dz", "Samira Aoudia", Role.DRH, "RH", []),
    ("ines@doxa.dz", "Inès Bensalem", Role.RECRUITER, "RH", []),
    ("yasmine@doxa.dz", "Yasmine Rahmani", Role.RECRUITER, "RH", []),
    ("coord@doxa.dz", "Coordinateur Évaluations", Role.INTERNAL_EVALUATOR, "RH", []),
    (
        "mehdi@doxa.dz",
        "Mehdi Kaci",
        Role.OPERATIONAL_EVALUATOR,
        "IT",
        ["Architecture logicielle", "Python", "Backend"],
    ),
    (
        "evaluator2@doxa.dz",
        "Sofia Mansouri",
        Role.OPERATIONAL_EVALUATOR,
        "IT",
        ["PostgreSQL", "Bases de données"],
    ),
    (
        "evaluator3@doxa.dz",
        "Reda Slimani",
        Role.OPERATIONAL_EVALUATOR,
        "IT",
        ["Frontend"],
    ),
    ("admin@doxa.dz", "Admin Doxa", Role.ADMIN, None, []),
)


def _database_url() -> str:
    url = get_settings().database_url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def _accounts_password() -> str:
    password = os.environ.get("ACCOUNTS_PASSWORD")
    if password is None or len(password) < 10:
        raise SystemExit("Set ACCOUNTS_PASSWORD to a password of at least 10 characters.")
    if len(password.encode("utf-8")) > 72:
        raise SystemExit("ACCOUNTS_PASSWORD must be at most 72 UTF-8 bytes for bcrypt.")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show the accounts that would be created without committing them",
    )
    args = parser.parse_args()
    password = _accounts_password()
    engine = create_engine(_database_url())
    rows: list[tuple[str, str, str]] = []

    try:
        with Session(engine, autoflush=False) as session:
            for email, full_name, role, department, skills in ACCOUNTS:
                existing = session.scalar(
                    select(User).where(func.lower(User.email) == email.lower())
                )
                if existing:
                    print(f"Skipped existing account: {email}")
                    rows.append((email, role.value, str(existing.id)))
                    continue

                user_id = uuid4()
                user = User(
                    id=user_id,
                    email=email,
                    password_hash=hash_password(password),
                    full_name=full_name,
                    role=role,
                    department=department,
                    skills=skills,
                    is_active=True,
                )
                if args.dry_run:
                    print(f"Would create account: {email}")
                else:
                    session.add(user)
                    print(f"Created account: {email}")
                rows.append((email, role.value, str(user_id)))

            if args.dry_run:
                session.rollback()
                print("Dry run: no accounts were committed.")
                print(
                    "User IDs in the table are previews and will be regenerated on a real run."
                )
            else:
                try:
                    session.commit()
                except IntegrityError as exc:
                    session.rollback()
                    raise SystemExit(
                        "Could not create accounts because an email already exists or "
                        "a database constraint failed."
                    ) from exc
    finally:
        engine.dispose()

    print("\nemail | role | user id")
    for email, role, user_id in rows:
        print(f"{email} | {role} | {user_id}")


if __name__ == "__main__":
    main()
