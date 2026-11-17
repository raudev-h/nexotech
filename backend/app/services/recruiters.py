"""Recruiter accounts. There is no public sign-up: accounts come from the
seed or from ``app.scripts.create_recruiter`` (CA-B-01-05)."""

from anyio import to_thread
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import Recruiter
from app.repositories import recruiters as recruiters_repository


async def create_or_update(
    session: AsyncSession, *, email: str, full_name: str, password: str
) -> Recruiter:
    """Create the account, or reset its name and password if it exists."""
    email = email.lower()
    password_hash = await to_thread.run_sync(hash_password, password)
    recruiter = await recruiters_repository.get_by_email(session, email)
    if recruiter is None:
        recruiter = await recruiters_repository.add(
            session,
            Recruiter(email=email, full_name=full_name, password_hash=password_hash),
        )
    else:
        recruiter.full_name = full_name
        recruiter.password_hash = password_hash
    await session.commit()
    return recruiter
