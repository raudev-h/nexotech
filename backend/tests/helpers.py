"""Builders shared by the job opening and application tests."""

import asyncio
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select, update

from app.core.ports import RepositoryInfo, TreeEntry
from app.models import Application, JobOpening, Recruiter, Skill, SkillEvidence
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    ApplicationStage,
    CodeHostingProvider,
    EvidenceSource,
    PreferredLanguage,
)
from app.repositories import applications as applications_repository
from app.schemas.job_openings import JobOpeningCreate
from app.seed.loader import load_catalog, seed_catalog
from app.services import job_openings as job_openings_service
from app.services.analysis import run_analysis
from tests.fakes import FakeGitHubReader

DESCRIPTION = "Buscamos backend Python para APIs con FastAPI.\nRemoto, equipo pequeño."


def payload(skills: dict[str, uuid.UUID], **overrides) -> dict:
    data = {
        "title": "Backend Python semi-senior",
        "description": DESCRIPTION,
        "seniority_level": "semi_senior",
        "work_mode": "remote",
        "location": None,
        "requirements": [
            {"skill_id": str(skills["fastapi"]), "requirement_type": "required"},
            {"skill_id": str(skills["postgresql"]), "requirement_type": "required"},
            {"skill_id": str(skills["docker"]), "requirement_type": "preferred"},
        ],
    }
    return data | overrides


async def create(
    db_session, recruiter: Recruiter, skills: dict[str, uuid.UUID], **overrides
) -> JobOpening:
    return await job_openings_service.create(
        db_session,
        JobOpeningCreate.model_validate(payload(skills, **overrides)),
        recruiter,
    )


async def published_opening(
    db_session, recruiter: Recruiter, skills: dict[str, uuid.UUID]
) -> JobOpening:
    opening = await create(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    return opening


async def seed_published_opening(session) -> tuple[JobOpening, dict[str, uuid.UUID]]:
    """Seed catalog plus a published opening of the only recruiter, without commit.

    For the ``committed_*`` tests, which seed through their own session.
    """
    recruiter = (await session.scalars(select(Recruiter))).one()
    await seed_catalog(session, load_catalog())
    slugs = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
    return await published_opening(session, recruiter, slugs), slugs


async def closed_opening(
    db_session, recruiter: Recruiter, skills: dict[str, uuid.UUID]
) -> JobOpening:
    opening = await published_opening(db_session, recruiter, skills)
    await job_openings_service.close(db_session, str(opening.id))
    return opening


def asgi_client(app: FastAPI) -> AsyncClient:
    """In-process HTTP client (replaces Starlette's deprecated TestClient)."""
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )


async def add_application(
    db_session,
    job_opening_id: uuid.UUID,
    email: str = "lucia@example.com",
    *,
    stage: ApplicationStage | None = None,
    created_at: datetime | None = None,
    declared_skill_ids: Sequence[uuid.UUID] = (),
    github_username: str | None = None,
    rejection_reasons: list[str] | None = None,
    rejection_internal_note: str | None = None,
) -> Application:
    """Insert an application straight with the model (bypasses the service).

    The database stores emails in lowercase (``email_is_lowercase``), so ``email``
    must already be lowercase. With an account, consent and ``analysis_status``
    are set to satisfy the CHECKs; a rejected stage without reasons gets
    ``["other"]``. Flushes, does not commit.
    """
    has_accounts = bool(github_username)
    application = Application(
        job_opening_id=job_opening_id,
        candidate_name="Lucía Gómez",
        candidate_email=email,
        preferred_language=PreferredLanguage.ES,
        tracking_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        github_username=github_username,
        repo_analysis_consent=has_accounts,
        analysis_status=(
            AnalysisStatus.PENDING if has_accounts else AnalysisStatus.NOT_APPLICABLE
        ),
        rejection_internal_note=rejection_internal_note,
    )
    if created_at is not None:
        application.created_at = created_at
    if stage is not None:
        application.stage = stage
        if stage == ApplicationStage.REJECTED and not rejection_reasons:
            rejection_reasons = ["other"]  # ck_applications_rejected_has_reasons
    if rejection_reasons:
        application.rejection_reasons = rejection_reasons
    db_session.add(application)
    await db_session.flush()
    for skill_id in declared_skill_ids:
        db_session.add(
            SkillEvidence(
                application_id=application.id,
                skill_id=skill_id,
                source=EvidenceSource.DECLARED,
            )
        )
    await db_session.flush()
    return application


async def add_analysis_application(
    db_session,
    recruiter,
    skills,
    *,
    status: AnalysisStatus = AnalysisStatus.PENDING,
    created_at: datetime | None = None,
    started_at: datetime | None = None,
    attempts: int = 0,
    github_username: str | None = "lucia-dev",
    opening=None,
) -> Application:
    """Application with the analysis columns set directly (claim and sweep
    tests). Uses ``opening`` or creates one; each call gets its own email.
    Finished statuses get a ``analysis_finished_at`` of 2030-06-01 11:00 UTC."""
    opening = opening or await create(db_session, recruiter, skills)
    application = await add_application(
        db_session,
        opening.id,
        email=f"{uuid.uuid4().hex[:12]}@example.com",
        github_username=github_username,
        created_at=created_at,
    )
    application.analysis_status = status
    application.analysis_started_at = started_at
    application.analysis_attempts = attempts
    # ck_applications_analysis_error_only_when_failed
    if status == AnalysisStatus.FAILED:
        application.analysis_error = AnalysisError.NETWORK_ERROR
    if status in (AnalysisStatus.COMPLETED, AnalysisStatus.FAILED):
        application.analysis_finished_at = datetime(2030, 6, 1, 11, 0, tzinfo=UTC)
    await db_session.flush()
    return application


@contextmanager
def count_statements(session) -> Iterator[list[str]]:
    """Collect every SQL statement sent to the database inside the ``with``."""
    statements: list[str] = []

    def capture(conn, cursor, statement, *args):
        statements.append(statement)

    sync_engine = session.bind.sync_engine
    event.listen(sync_engine, "before_cursor_execute", capture)
    try:
        yield statements
    finally:
        event.remove(sync_engine, "before_cursor_execute", capture)


MISSING_ID = "00000000-0000-4000-8000-000000000000"

DETAIL_KEYS = {
    "id",
    "job_opening",
    "candidate_name",
    "candidate_email",
    "github_username",
    "repo_analysis_consent",
    "preferred_language",
    "stage",
    "declared_skills",
    "rejection_reasons",
    "rejection_internal_note",
    "created_at",
    "updated_at",
    # spec 003 §11.3
    "analysis_status",
    "analysis_error",
    "analysis_finished_at",
    "verified_profile",
    # spec 004 §8.2
    "fit",
    # spec 005 §6, plan P-26
    "feedback",
    "feedback_overdue",
}


SQLALCHEMY_LOGGERS = ("sqlalchemy", "sqlalchemy.engine", "sqlalchemy.engine.Engine")
GATHER_TIMEOUT_SECONDS = 20  # a failure becomes an error, never a hang


async def race(*calls):
    """Run the requests at the same time (``committed_client`` tests)."""
    return await asyncio.wait_for(
        asyncio.gather(*calls), timeout=GATHER_TIMEOUT_SECONDS
    )


def logged(caplog) -> str:
    """Message, formatted text (with tracebacks) and raw args of every record."""
    parts = [caplog.text]
    for record in caplog.records:
        parts.append(record.getMessage())
        parts.append(str(record.args))
        parts.append(str(record.exc_text or ""))
    return "\n".join(parts).lower()


# Relative to now so the 12-month "recent activity" window never expires (spec 003 §9).
RECENT_ACTIVITY = datetime.now(UTC).replace(microsecond=0) - timedelta(days=10)


def detected(application_id, skill_id, repo="zq-owner/zq-repo", path="req.txt"):
    """Detected ``SkillEvidence`` row (the CHECK needs provider and urls)."""
    return SkillEvidence(
        application_id=application_id,
        skill_id=skill_id,
        source=EvidenceSource.DETECTED,
        provider=CodeHostingProvider.GITHUB,
        repository_full_name=repo,
        repository_url=f"https://github.com/{repo}",
        file_path=path,
        evidence_url=f"https://github.com/{repo}/blob/main/{path}",
        last_activity_at=RECENT_ACTIVITY,
    )


# --- run_analysis (shared by the test_analysis_* modules) ---------------------

USERNAME = "zq-lucia-dev"
T0 = datetime(2030, 6, 1, 12, 0, 0, 123456, tzinfo=UTC)
PUSHED = datetime(2030, 5, 1, 9, 30, tzinfo=UTC)


class HookedReader(FakeGitHubReader):
    """``FakeGitHubReader`` that awaits ``hook(method, args)`` on every call."""

    def __init__(self, *args, hook=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.hook = hook

    async def _respond(self, method, *args):
        if self.hook is not None:
            await self.hook(method, args)
        return await super()._respond(method, *args)


def repo(name, *, owner=USERNAME, pushed=PUSHED, branch="main", **extra):
    return RepositoryInfo(
        full_name=f"{owner}/{name}",
        url=f"https://github.com/{owner}/{name}",
        default_branch=branch,
        last_activity_at=pushed,
        is_fork=extra.get("is_fork", False),
        is_archived=extra.get("is_archived", False),
        owner=owner,
    )


def blob(path, size=10):
    return TreeEntry(path=path, is_file=True, size_bytes=size)


async def run(claimed_application, reader):
    await run_analysis(
        claimed_application["id"],
        claimed_application["started"],
        reader,
        claimed_application["factory"],
    )


async def state(claimed_application):
    async with claimed_application["factory"]() as session:
        application = await session.scalar(
            select(Application)
            .where(Application.id == claimed_application["id"])
            .execution_options(populate_existing=True)
        )
        return (
            application.analysis_status,
            application.analysis_error,
            application.analysis_finished_at,
        )


async def detected_rows(claimed_application):
    """(slug, repo, path, url, last_activity) of the detected evidence."""
    async with claimed_application["factory"]() as session:
        rows = (
            await session.execute(
                select(
                    Skill.slug,
                    SkillEvidence.repository_full_name,
                    SkillEvidence.file_path,
                    SkillEvidence.evidence_url,
                    SkillEvidence.last_activity_at,
                )
                .join(Skill, Skill.id == SkillEvidence.skill_id)
                .where(
                    SkillEvidence.application_id == claimed_application["id"],
                    SkillEvidence.source == EvidenceSource.DETECTED,
                )
            )
        ).all()
    return sorted(
        (tuple(r) for r in rows),
        key=lambda r: (r[0], r[1], r[2] is not None, r[2] or ""),
    )


async def declared_slugs(claimed_application):
    async with claimed_application["factory"]() as session:
        return (
            await session.scalars(
                select(Skill.slug)
                .join(SkillEvidence, Skill.id == SkillEvidence.skill_id)
                .where(
                    SkillEvidence.application_id == claimed_application["id"],
                    SkillEvidence.source == EvidenceSource.DECLARED,
                )
            )
        ).all()


async def reclaim(claimed_application, minutes=1):
    """Put the application back to ``pending`` and claim it again."""
    async with claimed_application["factory"]() as session:
        await session.execute(
            update(Application)
            .where(Application.id == claimed_application["id"])
            .values(
                analysis_status=AnalysisStatus.PENDING,
                analysis_started_at=None,
                analysis_finished_at=None,
                analysis_error=None,
                analysis_attempts=0,
            )
        )
        started = await applications_repository.claim_for_analysis(
            session,
            claimed_application["id"],
            "created",
            T0 + timedelta(minutes=minutes),
        )
        await session.commit()
    return {**claimed_application, "started": started}


API = repo("api")
API_TREE = [
    blob("requirements.txt"),
    blob("backend/pyproject.toml"),
    blob("Dockerfile"),
    TreeEntry(path="backend", is_file=False, size_bytes=None),
]


def api_reader(**kwargs):
    return HookedReader(
        responses={
            ("list_repositories", USERNAME): [API],
            ("get_languages", API.full_name): {"Python": 80.0, "Dockerfile": 20.0},
            ("get_tree", API.full_name, "main"): API_TREE,
            ("get_file", API.full_name, "main", "requirements.txt"): (
                "fastapi[standard]>=0.1\n"
            ),
        },
        **kwargs,
    )


def api_expected(last=PUSHED):
    base = "https://github.com/zq-lucia-dev/api"
    return sorted(
        [
            (
                "docker",
                API.full_name,
                "Dockerfile",
                f"{base}/blob/main/Dockerfile",
                last,
            ),
            (
                "fastapi",
                API.full_name,
                "requirements.txt",
                f"{base}/blob/main/requirements.txt",
                last,
            ),
            ("python", API.full_name, None, base, last),
            (
                "python",
                API.full_name,
                "backend/pyproject.toml",
                f"{base}/blob/main/backend/pyproject.toml",
                last,
            ),
            (
                "python",
                API.full_name,
                "requirements.txt",
                f"{base}/blob/main/requirements.txt",
                last,
            ),
        ],
        key=lambda r: (r[0], r[2] is not None, r[2] or ""),
    )


def key(rows):
    return sorted(rows, key=lambda r: (r[0], r[2] or "", r[1]))


EMAIL = "Lucia@Example.com"
NAME = "Lucía Gómez"


@dataclass(frozen=True)
class OpeningRef:
    id: uuid.UUID
    title: str


def url(job_opening_id) -> str:
    return f"/v1/job-openings/{job_opening_id}/applications"


def body(**overrides) -> dict:
    data = {
        "candidate_name": NAME,
        "candidate_email": EMAIL,
        "preferred_language": "es",
        "github_username": "octocat",
        "repo_analysis_consent": True,
    }
    return data | overrides


async def stored(db_session, job_opening_id=None) -> list[Application]:
    query = select(Application)
    if job_opening_id is not None:
        query = query.where(Application.job_opening_id == job_opening_id)
    return list((await db_session.scalars(query)).all())


# --- rejected application with a feedback draft (plan 005, T-BE-05.*) ----------------

FEEDBACK_NOTE = "NOTA_INTERNA_SENTINELA"
FEEDBACK_COLUMNS = (
    "feedback_text",
    "feedback_published_at",
    "feedback_source",
    "feedback_fallback_reason",
    "feedback_generated_without_analysis",
    "feedback_learning_path_shortened",
    "feedback_edited",
    "feedback_generated_at",
)


async def seed_rejected_application(factory, **columns) -> str:
    """Committed rejected application (with ``columns`` set on it) in a new
    published opening; needs the recruiter to exist already."""
    async with factory() as session:
        opening, slugs = await seed_published_opening(session)
        row = await add_application(
            session,
            opening.id,
            stage=ApplicationStage.REJECTED,
            rejection_internal_note=FEEDBACK_NOTE,
            declared_skill_ids=[slugs["fastapi"]],
        )
        if columns:
            await session.execute(
                update(Application).where(Application.id == row.id).values(**columns)
            )
        await session.commit()
        return str(row.id)


async def feedback_state(factory, application_id) -> dict:
    """The feedback columns as stored, read with a fresh session."""
    if isinstance(application_id, str):
        application_id = uuid.UUID(application_id)
    async with factory() as session:
        row = await session.scalar(
            select(Application)
            .where(Application.id == application_id)
            .execution_options(populate_existing=True)
        )
        return {name: getattr(row, name) for name in FEEDBACK_COLUMNS}
