"""Job opening rules: creation, edits by status, lifecycle and visibility
(RF-B-03 to RF-B-06, RF-B-11).

Every operation validates everything before touching the session, and saves
the job opening and its requirements in one transaction.
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    InvalidJobRequirementsException,
    InvalidStatusTransitionException,
    JobOpeningNotDeletableException,
    JobOpeningNotEditableException,
    JobOpeningNotFoundException,
    ValidationException,
)
from app.models import JobOpening, JobOpeningRequirement, Recruiter
from app.models.enums import (
    JobOpeningStatus,
    RequirementType,
    SeniorityLevel,
    WorkMode,
)
from app.repositories import job_openings as job_openings_repository
from app.repositories import skills as skills_repository
from app.schemas.job_openings import JobOpeningCreate, JobOpeningUpdate, RequirementIn

MAX_REQUIREMENTS = 20
PUBLISHED_EDITABLE_FIELDS = frozenset({"title", "description"})
WORK_MODES_REQUIRING_LOCATION = frozenset({WorkMode.ONSITE, WorkMode.HYBRID})
PUBLICLY_VISIBLE_STATUSES = frozenset(
    {JobOpeningStatus.PUBLISHED, JobOpeningStatus.CLOSED}
)


async def on_requirements_changed(job_opening_id: uuid.UUID) -> None:
    """Extension point for F3: recompute match scores. Does nothing yet."""


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _parse_id(raw_id: str) -> uuid.UUID:
    """A malformed id is just a job opening that does not exist (404, not 422)."""
    try:
        return uuid.UUID(raw_id)
    except ValueError:
        raise JobOpeningNotFoundException() from None


async def _get_or_404(
    session: AsyncSession,
    raw_id: str,
    *,
    for_update: bool = False,
    with_requirements: bool = True,
) -> JobOpening:
    job_opening = await job_openings_repository.get(
        session,
        _parse_id(raw_id),
        for_update=for_update,
        with_requirements=with_requirements,
    )
    if job_opening is None:
        raise JobOpeningNotFoundException()
    return job_opening


async def _reload(session: AsyncSession, job_opening_id: uuid.UUID) -> JobOpening:
    job_opening = await job_openings_repository.get(session, job_opening_id)
    if job_opening is None:  # pragma: no cover - just written in this transaction
        raise JobOpeningNotFoundException()
    return job_opening


async def _build_requirements(
    session: AsyncSession, items: Sequence[RequirementIn]
) -> list[JobOpeningRequirement]:
    """All requirement rules at once, reported under ``invalid_job_requirements``."""
    reasons: list[str] = []
    fields: dict[str, list[str]] = {}
    skill_ids = [item.skill_id for item in items]

    if len(items) > MAX_REQUIREMENTS:
        reasons.append("too_many_requirements")
    if len(set(skill_ids)) != len(skill_ids):
        reasons.append("duplicate_skill")
    if not any(item.requirement_type == RequirementType.REQUIRED for item in items):
        reasons.append("missing_required_skill")
    # The catalog is only queried for a list that could be valid: an oversized
    # one would exceed the driver's 32 767 query parameters and fail as a 503.
    skills = {}
    if len(items) <= MAX_REQUIREMENTS:
        skills = await skills_repository.get_by_ids(session, skill_ids)
        unknown_ids = [
            str(skill_id)
            for skill_id in dict.fromkeys(skill_ids)
            if skill_id not in skills
        ]
        if unknown_ids:
            reasons.append("unknown_skill")
            fields["unknown_skill_ids"] = unknown_ids

    if reasons:
        fields["requirements"] = reasons
        raise InvalidJobRequirementsException(fields=fields)
    return [
        JobOpeningRequirement(
            skill=skills[item.skill_id], requirement_type=item.requirement_type
        )
        for item in items
    ]


def _check_location(work_mode: WorkMode, location: str | None) -> None:
    if work_mode in WORK_MODES_REQUIRING_LOCATION and not location:
        raise ValidationException(fields={"location": ["missing"]})


def _not_editable(fields: set[str]) -> JobOpeningNotEditableException:
    return JobOpeningNotEditableException(
        fields={field: ["not_editable"] for field in sorted(fields)}
    )


# --- Recruiter panel ---------------------------------------------------------


async def create(
    session: AsyncSession, data: JobOpeningCreate, recruiter: Recruiter
) -> JobOpening:
    requirements = await _build_requirements(session, data.requirements)
    _check_location(data.work_mode, data.location)
    job_opening = JobOpening(
        title=data.title,
        description=data.description,
        seniority_level=data.seniority_level,
        work_mode=data.work_mode,
        location=data.location,
        status=JobOpeningStatus.DRAFT,
        created_by_recruiter_id=recruiter.id,
        requirements=requirements,
    )
    await job_openings_repository.add(session, job_opening)
    await session.commit()
    return await _reload(session, job_opening.id)


async def get_for_recruiter(session: AsyncSession, raw_id: str) -> JobOpening:
    return await _get_or_404(session, raw_id)


async def get_existing_id(session: AsyncSession, raw_id: str) -> uuid.UUID:
    """Id of an existing job opening in any status, without loading it.

    Raises ``JobOpeningNotFoundException`` (404) for a missing or malformed id.
    """
    job_opening_id = _parse_id(raw_id)
    if not await job_openings_repository.exists(session, job_opening_id):
        raise JobOpeningNotFoundException()
    return job_opening_id


async def list_for_recruiter(
    session: AsyncSession,
    *,
    offset: int,
    limit: int,
    status: JobOpeningStatus | None = None,
) -> tuple[Sequence[JobOpening], int]:
    return await job_openings_repository.list_all(
        session, offset=offset, limit=limit, status=status
    )


async def update(
    session: AsyncSession, raw_id: str, data: JobOpeningUpdate
) -> JobOpening:
    """Draft: everything. Published: title and description. Closed: nothing.
    Last save wins; there is no conflict detection (CA-B-03-12)."""
    job_opening = await _get_or_404(session, raw_id, for_update=True)
    fields = set(data.model_fields_set)

    if job_opening.status == JobOpeningStatus.CLOSED:
        raise _not_editable(fields)
    if job_opening.status == JobOpeningStatus.PUBLISHED:
        blocked = fields - PUBLISHED_EDITABLE_FIELDS
        if blocked:
            raise _not_editable(blocked)

    new_requirements = None
    if "requirements" in fields:
        new_requirements = await _build_requirements(session, data.requirements)
    _check_location(
        data.work_mode if "work_mode" in fields else job_opening.work_mode,
        data.location if "location" in fields else job_opening.location,
    )

    for field in fields - {"requirements"}:
        setattr(job_opening, field, getattr(data, field))
    if new_requirements is not None:
        job_opening.requirements.clear()
        await session.flush()
        job_opening.requirements.extend(new_requirements)
    job_opening.updated_at = func.now()
    await session.commit()

    if new_requirements is not None:
        await on_requirements_changed(job_opening.id)
    return await _reload(session, job_opening.id)


async def publish(
    session: AsyncSession, raw_id: str, *, now: datetime | None = None
) -> JobOpening:
    job_opening = await _get_or_404(session, raw_id, for_update=True)
    if job_opening.status != JobOpeningStatus.DRAFT:
        raise InvalidStatusTransitionException()
    job_opening.status = JobOpeningStatus.PUBLISHED
    job_opening.published_at = now or _utcnow()
    await session.commit()
    return await _reload(session, job_opening.id)


async def close(
    session: AsyncSession, raw_id: str, *, now: datetime | None = None
) -> JobOpening:
    """Closing keeps the job opening and its applications (CA-B-04-05)."""
    job_opening = await _get_or_404(session, raw_id, for_update=True)
    if job_opening.status != JobOpeningStatus.PUBLISHED:
        raise InvalidStatusTransitionException()
    job_opening.status = JobOpeningStatus.CLOSED
    job_opening.closed_at = now or _utcnow()
    await session.commit()
    return await _reload(session, job_opening.id)


async def delete(session: AsyncSession, raw_id: str) -> None:
    job_opening = await _get_or_404(session, raw_id, for_update=True)
    if job_opening.status != JobOpeningStatus.DRAFT:
        raise JobOpeningNotDeletableException()
    await job_openings_repository.delete(session, job_opening)
    await session.commit()


# --- Public landing ------------------------------------------------------------


async def get_public(
    session: AsyncSession, raw_id: str, *, with_requirements: bool = True
) -> JobOpening:
    """Published and closed openings; a draft does not exist publicly."""
    job_opening = await _get_or_404(
        session, raw_id, with_requirements=with_requirements
    )
    if job_opening.status not in PUBLICLY_VISIBLE_STATUSES:
        raise JobOpeningNotFoundException()
    return job_opening


async def list_public(
    session: AsyncSession,
    *,
    offset: int,
    limit: int,
    seniority_level: SeniorityLevel | None = None,
    skill_slug: str | None = None,
) -> tuple[Sequence[JobOpening], int]:
    return await job_openings_repository.list_published(
        session,
        offset=offset,
        limit=limit,
        seniority_level=seniority_level,
        skill_slug=skill_slug,
    )
