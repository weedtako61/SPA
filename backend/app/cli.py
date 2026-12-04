"""Administrative CLI: seed the catalog and create the first admin account."""

from __future__ import annotations

import argparse
import asyncio
from getpass import getpass

from argon2 import PasswordHasher
from pydantic import EmailStr, TypeAdapter
from sqlalchemy import select

from app.database import immediate_session
from app.models import AdminSession, AdminUser, utc_now
from app.services.seed import seed_reference_data

_password_hasher = PasswordHasher()
_email_adapter = TypeAdapter(EmailStr)


async def _validate_password(password: str, confirmation: str) -> None:
    if len(password) < 12:
        raise ValueError("Пароль должен содержать не менее 12 символов")
    if password != confirmation:
        raise ValueError("Пароли не совпадают")


async def _create_admin(email: str, password: str) -> None:
    normalized_email = str(_email_adapter.validate_python(email)).lower()
    if len(password) < 12:
        raise ValueError("Пароль должен содержать не менее 12 символов")
    async with immediate_session() as session:
        existing = await session.scalar(
            select(AdminUser).where(AdminUser.email == normalized_email)
        )
        if existing is not None:
            raise ValueError("Администратор с таким email уже существует")
        session.add(AdminUser(
            email=normalized_email,
            password_hash=_password_hasher.hash(password),
            role="owner",
            is_active=True,
        ))


async def _reset_admin_password(email: str, password: str) -> None:
    normalized_email = str(_email_adapter.validate_python(email)).lower()
    if len(password) < 12:
        raise ValueError("Пароль должен содержать не менее 12 символов")
    async with immediate_session() as session:
        admin = await session.scalar(
            select(AdminUser).where(AdminUser.email == normalized_email)
        )
        if admin is None:
            raise ValueError("Администратор с таким email не найден")
        admin.password_hash = _password_hasher.hash(password)
        # Revoke all existing sessions so a password reset takes effect immediately.
        sessions = await session.scalars(
            select(AdminSession).where(
                AdminSession.admin_id == admin.id,
                AdminSession.revoked_at.is_(None),
            )
        )
        for admin_session in sessions:
            admin_session.revoked_at = utc_now()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("seed", help="Заполнить каталог начальными данными")
    subparsers.add_parser("create-admin", help="Создать учётную запись владельца")
    subparsers.add_parser(
        "reset-admin-password",
        help="Установить новый пароль существующему администратору",
    )
    return parser.parse_args()


async def _run(command: str) -> None:
    if command == "seed":
        await seed_reference_data()
        print("Начальные данные AQUASPA добавлены.")
        return
    if command == "create-admin":
        email = input("Email администратора: ").strip()
        password = getpass("Пароль (не менее 12 символов): ")
        confirmation = getpass("Повторите пароль: ")
        await _validate_password(password, confirmation)
        await _create_admin(email, password)
        print(f"Администратор {email.lower()} создан.")
        return
    if command == "reset-admin-password":
        email = input("Email существующего администратора: ").strip()
        password = getpass("Новый пароль (не менее 12 символов): ")
        confirmation = getpass("Повторите новый пароль: ")
        await _validate_password(password, confirmation)
        await _reset_admin_password(email, password)
        print(f"Пароль администратора {email.lower()} успешно изменён.")
        return
    raise ValueError("Неизвестная команда")


def main() -> None:
    args = _parse_args()
    asyncio.run(_run(args.command))


if __name__ == "__main__":
    main()
