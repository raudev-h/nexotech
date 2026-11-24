"""Running and saving a repository analysis (spec 003 §6.1, §6.2, §6.3, §7,
§10, §14, plan P-04, P-06, P-08)."""

import asyncio
import logging
import time
import traceback
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import (
    AnalysisNotRelaunchableException,
    ApplicationNotFoundException,
)
from app.core.ports import (
    GitHubReader,
    GitHubReadError,
    GitHubReadErrorKind,
    RepositoryInfo,
)
from app.models import Application, SkillEvidence
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    CodeHostingProvider,
    EvidenceSource,
)
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.services import analysis_launcher, analysis_settings, applications
from app.services.analysis_launcher import AnalysisLauncher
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
    timeout_seconds: float = 60,
) -> None:
    """Analyse the candidate's public repositories and save the outcome.

    The database is used in short sessions only: one to read the username and
    the catalog (before talking to GitHub) and one to save. No session is open
    while waiting for the reader (spec 003 §6.2). Logs never carry candidate
    data (§14).

    ``timeout_seconds`` covers the whole GitHub read (not each request) and not
    the save; on expiry the analysis ends ``failed``/``network_error``. The
    settings are read once, before any GitHub call (spec 003 §6.5, §10). A failure
    while saving is not re-raised (ERROR log + final INFO with ``saved=False``).
    """
    started_monotonic = time.monotonic()
    reserve = analysis_settings.get_github_rate_limit_reserve()
    max_repositories = analysis_settings.get_analysis_max_repositories()
    language_min_share = analysis_settings.get_evidence_language_min_share()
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
        # A newer claim (a relaunch, a sweep) owns the analysis: read nothing
        # (spec 003 §6.1, plan P-06).
        if target[1] != AnalysisStatus.RUNNING or target[2] != started_at:
            logger.info(
                "analysis skipped: not the current run (application=%s)",
                application_id,
            )
            return
        username = target[0]
        catalog = [
            CatalogSkill(slug=skill.slug, aliases=tuple(skill.detection_aliases))
            for skill in await skills_repository.list_ordered(session)
        ]

    run_state = _RunState(reserve=reserve)
    outcome = await _analyse_account(
        application_id,
        reader,
        username,
        catalog,
        run_state,
        max_repositories,
        language_min_share,
        timeout_seconds,
    )
    try:
        saved = await save_analysis_result(
            session_factory, application_id, started_at, outcome, datetime.now(UTC)
        )
    except Exception as error:  # noqa: BLE001 - any save failure is logged and survived
        # Whole save rolled back (hook included). Log the id, the exception
        # type and the stack lines without the message: a background save
        # failure is logged nowhere else, so file/line are kept to diagnose it,
        # but the message could carry candidate data (spec 004 §9, RNF-BE-29).
        # format_tb leaves out chained exceptions' messages too.
        logger.error(
            "analysis save failed (application=%s, error=%s)\n%s",
            application_id,
            type(error).__name__,
            "".join(traceback.format_tb(error.__traceback__)),
        )
        saved = False
    logger.info(
        "analysis finished (application=%s, duration_ms=%d, requests=%d, "
        "skipped_repositories=%d, skipped_files=%d, status=%s, error=%s, "
        "saved=%s)",
        application_id,
        (time.monotonic() - started_monotonic) * 1000,
        run_state.requests,
        run_state.skipped_repositories,
        run_state.skipped_files,
        outcome.status.value,
        outcome.error.value if outcome.error else None,
        saved,
    )


class _AnalysisCut(Exception):
    """Internal: the account cannot go on; the analysis ends ``failed`` with
    ``error``. Never leaves ``run_analysis``."""

    def __init__(self, error: AnalysisError, remaining: int = 0):
        super().__init__(error.value)
        self.error = error
        self.remaining = remaining


@dataclass
class _RunState:
    """Counters for the final INFO log (spec §6.3)."""

    reserve: int = 0
    requests: int = 0
    skipped_repositories: int = 0
    skipped_files: int = 0


async def _analyse_account(
    application_id: uuid.UUID,
    reader: GitHubReader,
    username: str,
    catalog: list[CatalogSkill],
    run_state: _RunState,
    max_repositories: int,
    language_min_share: float,
    timeout_seconds: float,
) -> AnalysisOutcome:
    """Read the account from GitHub within the deadline and detect the skills.
    Never raises for a GitHub or deadline failure: it returns a ``failed``
    outcome."""
    try:
        async with asyncio.timeout(timeout_seconds) as deadline:
            selected = await _select_repositories(
                reader, username, run_state, max_repositories
            )
            if not selected:
                outcome = AnalysisOutcome(
                    AnalysisStatus.FAILED, AnalysisError.NO_PUBLIC_REPOS
                )
            else:
                contents = []
                for item in selected:
                    content = await _read_repository(reader, item, run_state)
                    if content is not None:
                        contents.append(content)
                # Every selected repository may have been skipped: still
                # completed (``no_public_repos`` is decided by the selection,
                # spec 003 §6.3).
                evidence = detect_skills(contents, catalog, language_min_share)
                outcome = AnalysisOutcome(AnalysisStatus.COMPLETED, evidence=evidence)
    except _AnalysisCut as cut:
        if cut.error == AnalysisError.RATE_LIMITED:
            logger.warning(
                "analysis stopped: rate limit reserve reached "
                "(application=%s, remaining=%d, reserve=%d)",
                application_id,
                cut.remaining,
                run_state.reserve,
            )
        # A failed outcome stores no detected evidence.
        outcome = AnalysisOutcome(AnalysisStatus.FAILED, cut.error)
    except TimeoutError:
        # Anything else raising TimeoutError is not our deadline: propagate.
        if not deadline.expired():
            raise
        logger.warning("analysis deadline exceeded (application=%s)", application_id)
        outcome = AnalysisOutcome(AnalysisStatus.FAILED, AnalysisError.NETWORK_ERROR)
    return outcome


def _cut_for(error: GitHubReadError) -> _AnalysisCut:
    """Failure class to stored error (spec 003 §6.3). A ``repository`` error on
    a call that is not about one repository is not expected: ``unexpected``."""
    match error.kind:
        case GitHubReadErrorKind.TRANSIENT:
            return _AnalysisCut(AnalysisError.NETWORK_ERROR)
        case GitHubReadErrorKind.RATE_LIMITED:
            return _AnalysisCut(AnalysisError.RATE_LIMITED)
        case _:
            return _AnalysisCut(AnalysisError.UNEXPECTED_ERROR)


async def _call_with_retry[T](
    call: Callable[[], Awaitable[T]],
    run_state: _RunState,
    reader: GitHubReader | None = None,
) -> T:
    """Single entry point of every GitHub request: a ``transient`` failure is
    retried once. Any ``GitHubReadError`` that remains is raised for the caller
    to skip or to cut the account.

    With ``reader`` (a REST call) the reserve is checked after each response:
    on success, on a ``repository`` failure and on every ``transient`` one,
    also the last (spec 003 §6.5)."""
    attempts = 0
    while True:
        attempts += 1
        run_state.requests += 1
        try:
            result = await call()
        except GitHubReadError as error:
            retry = error.kind == GitHubReadErrorKind.TRANSIENT and attempts == 1
            if reader is not None and error.kind in (
                GitHubReadErrorKind.TRANSIENT,
                GitHubReadErrorKind.REPOSITORY,
            ):
                _check_reserve(reader, run_state)
            if not retry:
                raise
        else:
            if reader is not None:
                _check_reserve(reader, run_state)
            return result


def _below_reserve(remaining: int | None, reserve: int) -> bool:
    """``remaining`` is below the reserve (spec 003 §6.5). Reserve 0 disables
    the check; no header (``None``) never stops."""
    return reserve > 0 and remaining is not None and remaining < reserve


def _check_reserve(reader: GitHubReader, run_state: _RunState) -> None:
    """Stop if the last REST response left fewer requests than the reserve."""
    remaining = reader.last_rate_limit_remaining
    if _below_reserve(remaining, run_state.reserve):
        raise _AnalysisCut(AnalysisError.RATE_LIMITED, remaining or 0)


async def _call_for_account[T](
    call: Callable[[], Awaitable[T]],
    run_state: _RunState,
    reader: GitHubReader | None = None,
) -> T:
    """A request that is not about a single repository: any failure cuts the
    account. ``reader`` makes it a REST call with the reserve check."""
    try:
        return await _call_with_retry(call, run_state, reader)
    except GitHubReadError as error:
        raise _cut_for(error) from None


async def _call_for_repository[T](
    reader: GitHubReader, call: Callable[[], Awaitable[T]], run_state: _RunState
) -> T | None:
    """A request about one repository (or file): ``repository`` returns
    ``None`` (the caller skips it), any other class cuts the account. The
    reserve is checked after the call, also when it was skipped."""
    try:
        return await _call_with_retry(call, run_state, reader)
    except GitHubReadError as error:
        if error.kind == GitHubReadErrorKind.REPOSITORY:
            return None
        raise _cut_for(error) from None


async def _select_repositories(
    reader: GitHubReader, username: str, run_state: _RunState, max_repositories: int
) -> list[RepositoryInfo]:
    """Repositories to analyse (spec 003 §7.1). An empty listing skips the
    pinned request: there is nothing to select."""
    remaining = await _call_for_account(reader.rate_limit_remaining, run_state)
    if _below_reserve(remaining, run_state.reserve):
        raise _AnalysisCut(AnalysisError.RATE_LIMITED, remaining)
    listed = await _call_for_account(
        lambda: reader.list_repositories(username), run_state, reader
    )
    if not listed:
        return []
    try:
        pinned = await _call_with_retry(
            lambda: reader.list_pinned_repositories(username), run_state
        )
    except GitHubReadError as error:
        # Any class: the pinned repositories are an extra, go on with recent.
        logger.warning(
            "pinned repositories unavailable, using recent ones (kind=%s, status=%s)",
            error.kind.value,
            error.status_code,
        )
        pinned = []
    return select_repositories(listed, pinned, username, max_repositories)


async def _read_repository(
    reader: GitHubReader, repository: RepositoryInfo, run_state: _RunState
) -> RepositoryContent | None:
    """Content of one repository, or ``None`` if it was skipped (spec 003 §6.3)."""
    full_name = repository.full_name
    branch = repository.default_branch
    languages = await _call_for_repository(
        reader, lambda: reader.get_languages(full_name), run_state
    )
    if languages is None:
        run_state.skipped_repositories += 1
        return None
    tree = await _call_for_repository(
        reader, lambda: reader.get_tree(full_name, branch), run_state
    )
    if tree is None:
        run_state.skipped_repositories += 1
        return None
    files: dict[str, str] = {}
    for path in select_files_to_read(tree):
        text = await _call_for_repository(
            reader,
            lambda path=path: reader.get_file(full_name, branch, path),
            run_state,
        )
        # ``None`` is a skipped file: a ``repository`` failure or, by the port
        # contract, a file that cannot be decoded.
        if text is None:
            run_state.skipped_files += 1
        # The limit is in UTF-8 bytes; a bigger file is dropped unparsed.
        elif len(text.encode()) <= MAX_FILE_BYTES:
            files[path] = text
        else:
            run_state.skipped_files += 1
    return RepositoryContent(
        repository=repository, languages=languages, tree=tuple(tree), files=files
    )


async def sweep_stuck_analyses(session: AsyncSession, now: datetime) -> list[uuid.UUID]:
    """One sweep pass (spec 003 §6.2, plan P-07): in one transaction, mark
    ``failed`` the stuck analyses that used all their starts and return the ids
    (oldest first, at most 20) of the ones that can be reclaimed. The caller
    claims and launches them. Logs only counts (§14).

    Does not call ``on_analysis_saved``: a stuck row has no detected evidence
    (a ``failed`` save leaves ``[]`` and only ``completed`` stores any), so
    there is nothing to recompute. And if the hook failed every time, calling
    it here would roll the pass back on each run, which is exactly why the row
    reached the cap."""
    exhausted = await applications_repository.fail_exhausted_stuck(session, now)
    stuck_ids = await applications_repository.list_stuck_ids(session, now)
    await session.commit()
    if exhausted:
        logger.warning("analysis sweep: marked failed (count=%d)", exhausted)
    return stuck_ids


async def run_sweep_loop(
    session_factory: async_sessionmaker[AsyncSession],
    launcher: AnalysisLauncher,
    interval_seconds: float = 120,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> None:
    """Sweep at startup and then every ``interval_seconds`` (spec 003 §6.2,
    plan P-07), launching each reclaimable id with mode ``sweep``. An error in
    a pass is logged (no candidate data, §14) and the loop goes on; cancelling
    ends it."""
    while True:
        try:
            async with session_factory() as session:
                stuck_ids = await sweep_stuck_analyses(session, now())
            for application_id in stuck_ids:
                launcher.launch(application_id, "sweep")
        except Exception:
            logger.exception("analysis sweep pass failed")
        await asyncio.sleep(interval_seconds)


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
    error while writing propagates and the session rolls back. After writing
    and flushing, it calls ``applications.on_analysis_saved(session, id)``
    inside the transaction, with the row still locked, for ``completed`` and
    ``failed`` outcomes and never when the save is discarded; if the hook
    raises, everything is rolled back and the error propagates. Logs carry only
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
        await session.flush()
        # Inside the transaction, resolved through the module (spec 003 §4).
        await applications.on_analysis_saved(session, application_id)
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


async def relaunch(session: AsyncSession, raw_id: str) -> Application:
    """Manual relaunch of a ``failed`` analysis (spec 003 §6.4, plan P-06).

    Claims the row under lock, commits and only then launches the task with the
    claimed ``started_at``. Not ``failed`` (or concurrently relaunched) is a 409.
    A failure of the launcher is logged, not raised: the claim is saved (like
    ``applications.create``) and the sweep recovers the row."""
    try:
        application_id = uuid.UUID(raw_id)
    except ValueError:
        # A malformed id is just an application that does not exist.
        raise ApplicationNotFoundException() from None
    started_at = await applications_repository.claim_for_relaunch(
        session, application_id, datetime.now(UTC)
    )
    if started_at is None:
        if (
            await applications_repository.get(
                session, application_id, with_requirements=False
            )
            is None
        ):
            raise ApplicationNotFoundException()
        raise AnalysisNotRelaunchableException()
    await session.commit()
    try:
        analysis_launcher.get_analysis_launcher().launch(
            application_id, "relaunch", started_at
        )
    except Exception:
        logger.exception("relaunch launch failed for application %s", application_id)
    return await applications.get_for_recruiter(session, raw_id)
