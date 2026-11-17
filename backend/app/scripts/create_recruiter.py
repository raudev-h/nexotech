"""Create a recruiter account, or reset its name and password (CA-B-01-05).

    uv run python -m app.scripts.create_recruiter --email ana@example.com --full-name "Ana Pérez"

The password is read from ``RECRUITER_PASSWORD`` or asked with a hidden
prompt. It is never accepted as an argument (it would stay in the shell
history) and never printed or logged.
"""

import argparse
import asyncio
import getpass
import os
import sys
from collections.abc import Callable, Mapping

from pydantic import BaseModel, EmailStr, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import dispose_engine, get_sessionmaker
from app.schemas.auth import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from app.services import recruiters as recruiters_service

PASSWORD_ENV_VAR = "RECRUITER_PASSWORD"


class RecruiterAccount(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(
        min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH, repr=False
    )


def read_password(
    environ: Mapping[str, str], prompt: Callable[[str], str] = getpass.getpass
) -> str:
    return environ.get(PASSWORD_ENV_VAR) or prompt("Password: ")


async def create_recruiter(session: AsyncSession, account: RecruiterAccount) -> None:
    await recruiters_service.create_or_update(
        session,
        email=account.email,
        full_name=account.full_name,
        password=account.password,
    )


async def _run(
    account: RecruiterAccount, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    async with session_factory() as session:
        await create_recruiter(session, account)
    await dispose_engine()


def main(
    argv: list[str] | None = None,
    *,
    environ: Mapping[str, str] = os.environ,
    prompt: Callable[[str], str] = getpass.getpass,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.scripts.create_recruiter")
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    args = parser.parse_args(argv)

    try:
        account = RecruiterAccount(
            email=args.email,
            full_name=args.full_name,
            password=read_password(environ, prompt),
        )
    except ValidationError as error:
        fields = sorted({str(item["loc"][0]) for item in error.errors()})
        print(f"Invalid {', '.join(fields)}", file=sys.stderr)
        return 1

    asyncio.run(_run(account, session_factory or get_sessionmaker()))
    print(f"Recruiter {account.email} saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
