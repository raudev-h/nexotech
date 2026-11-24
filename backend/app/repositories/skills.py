"""Queries on the skill catalog."""

import uuid
from collections.abc import Iterable, Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Skill
from app.schemas.skills import SkillSeed


async def list_catalog_terms(session: AsyncSession) -> list[tuple[str, list[str]]]:
    """Name and detection aliases of every skill, for the foreign-skill check of
    the feedback (spec 005 plan P-07). One query."""
    result = await session.execute(select(Skill.name, Skill.detection_aliases))
    return [(name, list(aliases)) for name, aliases in result.all()]


async def list_ordered(session: AsyncSession) -> Sequence[Skill]:
    # Case-insensitive and independent of the database locale.
    name_order = func.lower(Skill.name).collate("C")
    result = await session.scalars(select(Skill).order_by(Skill.category, name_order))
    return result.all()


async def get_by_ids(
    session: AsyncSession, skill_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, Skill]:
    ids = set(skill_ids)
    if not ids:
        return {}
    result = await session.scalars(select(Skill).where(Skill.id.in_(ids)))
    return {skill.id: skill for skill in result}


async def get_by_slugs(session: AsyncSession, slugs: Iterable[str]) -> dict[str, Skill]:
    result = await session.scalars(select(Skill).where(Skill.slug.in_(set(slugs))))
    return {skill.slug: skill for skill in result}


async def count(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(Skill)) or 0


async def upsert_by_slug(session: AsyncSession, seeds: Iterable[SkillSeed]) -> None:
    """Insert new skills and update existing ones by slug. Never deletes."""
    rows = [
        {
            "slug": seed.slug,
            "name": seed.name,
            "category": seed.category.value,
            "detection_aliases": seed.detection_aliases,
            "learning_resources": seed.learning_resources_json(),
        }
        for seed in seeds
    ]
    if not rows:
        return
    statement = insert(Skill).values(rows)
    statement = statement.on_conflict_do_update(
        index_elements=[Skill.slug],
        set_={
            "name": statement.excluded.name,
            "category": statement.excluded.category,
            "detection_aliases": statement.excluded.detection_aliases,
            "learning_resources": statement.excluded.learning_resources,
            "updated_at": func.now(),
        },
    )
    await session.execute(statement)
