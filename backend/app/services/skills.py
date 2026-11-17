"""Skill catalog use cases (RF-B-02). The catalog is read-only from the API."""

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Skill
from app.repositories import skills as skills_repository


async def list_catalog(session: AsyncSession) -> Sequence[Skill]:
    return await skills_repository.list_ordered(session)
