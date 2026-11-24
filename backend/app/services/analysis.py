"""Running and saving a repository analysis (spec 003 §6.1, §6.2, §6.3, §7,
§10, §14, plan P-04, P-06, P-08)."""

import logging
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.ports import GitHubReader, GitHubReadError, RepositoryInfo
from app.models import SkillEvidence
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    CodeHostingProvider,
    EvidenceSource,
)
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.services import analysis_settings
from app.services.skill_detection import (
    MAX_FILE_BYTES,
    CatalogSkill,
    DetectedEvidence,
    RepositoryContent,
    detect_skills,
    select_files_to_read,
    select_repositories,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalysisOutcome:
    status: AnalysisStatus
    error: AnalysisError | None = None
    evidence: Sequence[DetectedEvidence] = ()


async def run_analysis(
    application_id: uuid.UUID,
    started_at: datetime,
    reader: GitHubReader,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Analyse the candidate's public repositories and save the outcome.

    The database is used in short sessions only: one to read the username and
    the catalog (before talking to GitHub) and one to save. No session is open
    while waiting for the reader (spec 003 §6.2). Logs never carry candidate
    data (§14).
    """
    async with session_factory() as session:
        target = await applications_repository.get_analysis_target(
            session, application_id
        )
        # A running analysis always has a username (table CHECK), so a
        # missing one only means the row is gone.
        if target is None or target[0] is None:
            logger.warning(
                "analysis skipped: application not found (application=%s)",
                application_id,
            )
            return
        username = target[0]
        catalog = [
            CatalogSkill(slug=skill.slug, aliases=tuple(skill.detection_aliases))
            for skill in await skills_repository.list_ordered(session)
        ]

    selected = await _select_repositories(reader, username)
    if not selected:
        outcome = AnalysisOutcome(AnalysisStatus.FAILED, AnalysisError.NO_PUBLIC_REPOS)
    else:
        contents = [await _read_repository(reader, item) for item in selected]
        evidence = detect_skills(
            contents, catalog, analysis_settings.get_evidence_language_min_share()
        )
        outcome = AnalysisOutcome(AnalysisStatus.COMPLETED, evidence=evidence)
    await save_analysis_result(
        session_factory, application_id, started_at, outcome, datetime.now(UTC)
    )


async def _call_with_retry[T](call: Callable[[], Awaitable[T]]) -> T:
    """Single entry point of every GitHub request. T-BE-03.04 adds retries,
    the failure classes, the request counters and the deadline here."""
    return await call()


async def _select_repositories(
    reader: GitHubReader, username: str
) -> list[RepositoryInfo]:
    """Repositories to analyse (spec 003 §7.1). An empty listing skips the
    pinned request: there is nothing to select."""
    await _call_with_retry(reader.rate_limit_remaining)
    listed = await _call_with_retry(lambda: reader.list_repositories(username))
    if not listed:
        return []
    try:
        pinned = await _call_with_retry(
            lambda: reader.list_pinned_repositories(username)
        )
    except GitHubReadError:
        pinned = []  # T-BE-03.04 logs it and classifies the failure.
    return select_repositories(
        listed, pinned, username, analysis_settings.get_analysis_max_repositories()
    )


async def _read_repository(
    reader: GitHubReader, repository: RepositoryInfo
) -> RepositoryContent:
    full_name = repository.full_name
    branch = repository.default_branch
    languages = await _call_with_retry(lambda: reader.get_languages(full_name))
    tree = await _call_with_retry(lambda: reader.get_tree(full_name, branch))
    files: dict[str, str] = {}
    for path in select_files_to_read(tree):
        text = await _call_with_retry(
            lambda path=path: reader.get_file(full_name, branch, path)
        )
        # The limit is in UTF-8 bytes; a bigger file is dropped unparsed.
        if text is not None and len(text.encode()) <= MAX_FILE_BYTES:
            files[path] = text
    return RepositoryContent(
        repository=repository, languages=languages, tree=tuple(tree), files=files
    )


async def save_analysis_result(
    session_factory: async_sessionmaker[AsyncSession],
    application_id: uuid.UUID,
    started_at: datetime,
    outcome: AnalysisOutcome,
    now: datetime,
) -> bool:
    """Save the outcome only if this run still owns the analysis: the row is
    ``running`` with exactly ``started_at`` (a newer claim changed it).

    Locks the row, replaces the ``detected`` evidence (a ``failed`` outcome
    stores none) and sets status, error and ``analysis_finished_at`` in one
    commit. Returns ``False`` (nothing changed) if the run lost ownership. An
    error while writing propagates and the session rolls back. Logs carry only
    the application id (spec 003 §14).

    ``started_at`` must be timezone-aware (it comes from the ``RETURNING`` of
    ``claim_for_analysis``). Evidence whose skill slug is not in the catalog is
    skipped (spec 003 §7.4: only catalog skills are stored) and counted in a log.
    """
    async with session_factory() as session:
        application = await applications_repository.get_for_analysis_save(
            session, application_id
        )
        if (
            application is None
            or application.analysis_status != AnalysisStatus.RUNNING
            or application.analysis_started_at != started_at
        ):
            logger.warning(
                "analysis result discarded: not found or not the current run (application=%s)",
                application_id,
            )
            return False
        failed = outcome.status == AnalysisStatus.FAILED
        rows = (
            []
            if failed
            else await _build_rows(session, application_id, outcome.evidence)
        )
        await applications_repository.replace_detected_evidence(
            session, application_id, rows
        )
        application.analysis_status = outcome.status
        application.analysis_error = outcome.error
        application.analysis_finished_at = now
        await session.commit()
    return True


async def _build_rows(
    session: AsyncSession,
    application_id: uuid.UUID,
    evidence: Sequence[DetectedEvidence],
) -> list[SkillEvidence]:
    """Resolve slugs to skills with one query, in the save transaction."""
    if not evidence:
        return []
    skills = await skills_repository.get_by_slugs(
        session, (item.skill_slug for item in evidence)
    )
    rows = []
    skipped = 0
    for item in evidence:
        skill = skills.get(item.skill_slug)
        if skill is None:
            skipped += 1
            continue
        rows.append(
            SkillEvidence(
                application_id=application_id,
                skill_id=skill.id,
                source=EvidenceSource.DETECTED,
                provider=CodeHostingProvider.GITHUB,
                repository_full_name=item.repository_full_name,
                repository_url=item.repository_url,
                file_path=item.file_path,
                evidence_url=item.evidence_url,
                last_activity_at=item.last_activity_at,
            )
        )
    if skipped:
        logger.warning(
            "detected evidence skipped, skill not in catalog "
            "(application=%s, skipped=%d)",
            application_id,
            skipped,
        )
    return rows
