"""Application rules (spec 002-postulaciones §10.2, plan §7.3)."""

import asyncio
import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ApplicationAlreadyExistsException,
    ApplicationNotFoundException,
    ApplicationRequiresEvidenceSourceException,
    CodeHostUnavailableException,
    InvalidCodeHostAccountsException,
    InvalidDeclaredSkillsException,
    InvalidStageTransitionException,
    JobOpeningNotAcceptingApplicationsException,
    RejectionReasonRequiredException,
    RepoAnalysisConsentRequiredException,
)
from app.core.ports import (
    AccountCheck,
    AccountCheckOutcome,
    CodeHostVerifier,
    LLMProvider,
)
from app.core.security import hash_session_token, new_session_token
from app.models import Application, Skill, SkillEvidence
from app.models.application import UNIQUE_JOB_OPENING_EMAIL_CONSTRAINT
from app.models.enums import (
    AnalysisStatus,
    ApplicationSort,
    ApplicationStage,
    EvidenceSource,
    JobOpeningStatus,
)
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.schemas.applications import (
    ApplicationCreate,
    CandidateVerifiedProfile,
    CandidateVisibleStage,
    FitCount,
    FitDetail,
    FitRequirement,
    RecruiterVerifiedProfile,
    RejectRequest,
)
from app.services import (
    analysis_launcher,
    analysis_settings,
    feedback_drafts,
    fit_scores,
)
from app.services import job_openings as job_openings_service
from app.services.feedback_settings import get_feedback_overdue_days
from app.services.fit import RequirementFit, calculate_fit
from app.services.verified_profile import (
    MAX_EVIDENCE_LINKS,
    ProfileEvidence,
    VerifiedProfile,
    build_verified_profile,
)

MAX_DECLARED_SKILLS = 15
INVALID_ACCOUNT_OUTCOMES = frozenset(
    {AccountCheckOutcome.USER_NOT_FOUND, AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION}
)

# Forward-only pipeline (spec 002 §8); ``rejected`` is outside it and final.
STAGE_ORDER = (
    ApplicationStage.RECEIVED,
    ApplicationStage.IN_REVIEW,
    ApplicationStage.INTERVIEW,
    ApplicationStage.OFFER,
)

logger = logging.getLogger(__name__)

FEEDBACK_DRAFT_HOOK_FAILED = "feedback_draft_on_reject_failed"


@dataclass(frozen=True)
class CreatedApplication:
    application: Application
    # Plain token: shown once to the candidate, only its hash is stored (§7).
    tracking_token: str


async def _load_declared_skills(
    session: AsyncSession, skill_ids: Sequence[uuid.UUID]
) -> list[Skill]:
    """All declared-skill rules at once, reported under ``declared_skill_ids``."""
    reasons: list[str] = []
    fields: dict[str, list[str]] = {}

    if len(skill_ids) > MAX_DECLARED_SKILLS:
        reasons.append("too_many_declared_skills")
    if len(set(skill_ids)) != len(skill_ids):
        reasons.append("duplicate_skill")
    # The catalog is only queried for a list that could be valid: an oversized
    # one would exceed the driver's 32 767 query parameters and fail as a 503.
    skills: dict[uuid.UUID, Skill] = {}
    if len(skill_ids) <= MAX_DECLARED_SKILLS:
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
        fields["declared_skill_ids"] = reasons
        raise InvalidDeclaredSkillsException(fields=fields)
    return [skills[skill_id] for skill_id in skill_ids]


async def _check_github_account(
    verifier: CodeHostVerifier, username: str | None
) -> AccountCheck | None:
    """Checks the GitHub account, if any, within the deadline (spec §6.4, §6.5).

    ``None`` when the form has no account. Raises 422 for an account that does
    not exist or is an organization, and 503 when it could not be checked;
    nothing is saved in either case.
    """
    if not username:
        return None
    try:
        async with asyncio.timeout(verifier.timeout_seconds):
            check = await verifier.verify(username)
    except TimeoutError:
        # Never the username: it is personal data (RNF-BE-29).
        logger.warning("github check timed out")
        check = AccountCheck(AccountCheckOutcome.UNAVAILABLE)

    fields = {"github_username": [check.outcome.value]}
    if check.outcome in INVALID_ACCOUNT_OUTCOMES:
        raise InvalidCodeHostAccountsException(fields=fields)
    if check.outcome == AccountCheckOutcome.UNAVAILABLE:
        raise CodeHostUnavailableException(fields=fields)
    return check


def _violated_constraint(error: IntegrityError) -> str | None:
    """Constraint name from the asyncpg exception that SQLAlchemy's adapter
    keeps in ``orig.orig`` (the adapter itself has no ``constraint_name``)."""
    return getattr(getattr(error.orig, "orig", None), "constraint_name", None)


def candidate_visible_stage(application: Application) -> CandidateVisibleStage:
    """Stage shown to the candidate (spec 002 §8.1, CA-B-08-04).

    A rejection is not visible until its feedback is published, so the
    candidate does not learn it before the explanation arrives.
    """
    if application.stage == ApplicationStage.RECEIVED:
        return CandidateVisibleStage.RECEIVED
    if (
        application.stage == ApplicationStage.REJECTED
        and application.feedback_published_at is not None
    ):
        return CandidateVisibleStage.REJECTED
    return CandidateVisibleStage.IN_REVIEW


def feedback_overdue(application: Application) -> bool:
    """Spec 005 §5: ``N`` is read from ``FEEDBACK_OVERDUE_DAYS`` on each use and
    the clock is the database's, loaded with the row (``database_now``)."""
    if application.database_now is None:
        return False
    return feedback_drafts.is_feedback_overdue(
        application, application.database_now, get_feedback_overdue_days()
    )


def _profile_evidences(application: Application) -> list[ProfileEvidence]:
    """Domain rows of the profile. Needs ``skill_evidence`` with its skill loaded."""
    return [fit_scores.profile_evidence(row) for row in application.skill_evidence]


def _build_profile(application: Application) -> VerifiedProfile:
    return build_verified_profile(
        application.analysis_status,
        application.github_username,
        application.github_ownership_verified_at,
        _profile_evidences(application),
        datetime.now(UTC),
        analysis_settings.get_evidence_strong_min_repositories(),
        analysis_settings.get_evidence_recent_activity_months(),
    )


def candidate_verified_profile(application: Application) -> CandidateVerifiedProfile:
    """Profile the candidate sees (spec 003 §11.2)."""
    return CandidateVerifiedProfile.model_validate(_build_profile(application))


def recruiter_verified_profile(application: Application) -> RecruiterVerifiedProfile:
    """Profile the recruiter sees, with evidence links (spec 003 §11.1)."""
    return RecruiterVerifiedProfile.model_validate(_build_profile(application))


def _fit_requirement(item: RequirementFit) -> FitRequirement:
    """``evidence_count`` is the total; only the first 5 links go out (spec 004 §8.2)."""
    return FitRequirement(
        skill=item.skill,
        requirement_type=item.requirement_type,
        status=item.status,
        repository_count=item.repository_count,
        latest_activity_at=item.latest_activity_at,
        evidence_count=item.evidence_count,
        evidence=item.evidence[:MAX_EVIDENCE_LINKS],
    )


def fit_detail(application: Application) -> FitDetail | None:
    """Fit of the recruiter detail (spec 004 §8.2, §7.3). ``None`` without a cached
    score. ``score`` and ``covers_all_required_skills`` are the cached ones; the
    rest is calculated with ``reference_time = fit_computed_at`` so the states are
    the ones the score was computed with. Needs the opening's requirements and
    the evidence loaded (``applications_repository.get``)."""
    if (
        application.fit_score is None
        or application.covers_all_required_skills is None
        or application.fit_computed_at is None
    ):
        return None
    result = calculate_fit(
        fit_scores.requirements_input(application.job_opening.requirements),
        [fit_scores.profile_evidence(row) for row in application.skill_evidence],
        reference_time=application.fit_computed_at,
        thresholds=fit_scores.thresholds(),
    )
    return FitDetail(
        score=float(application.fit_score),
        covers_all_required_skills=application.covers_all_required_skills,
        computed_at=application.fit_computed_at,
        required=FitCount(covered=result.required_covered, total=result.required_total),
        preferred=FitCount(
            covered=result.preferred_covered, total=result.preferred_total
        ),
        requirements=[_fit_requirement(item) for item in result.requirements],
    )


async def get_for_tracking(session: AsyncSession, token: str | None) -> Application:
    """Spec §7: the token is not validated by format. Without it there is no
    query; an unknown one gives the same 404. Neither token nor hash is logged."""
    if not token:
        raise ApplicationNotFoundException()
    application = await applications_repository.get_by_tracking_token_hash(
        session, hash_session_token(token)
    )
    if application is None:
        raise ApplicationNotFoundException()
    return application


def _parse_application_id(raw_id: str) -> uuid.UUID:
    """A malformed id is just an application that does not exist (404, not 422)."""
    try:
        return uuid.UUID(raw_id)
    except ValueError:
        raise ApplicationNotFoundException() from None


async def _get_or_404(
    session: AsyncSession, raw_id: str, *, for_update: bool = False
) -> Application:
    application = await applications_repository.get(
        session, _parse_application_id(raw_id), for_update=for_update
    )
    if application is None:
        raise ApplicationNotFoundException()
    return application


async def get_for_recruiter(
    session: AsyncSession, raw_application_id: str
) -> Application:
    """Spec §9.2, §10.5: any opening status; a missing or malformed id is a 404."""
    return await _get_or_404(session, raw_application_id)


async def change_stage(
    session: AsyncSession, raw_id: str, new_stage: ApplicationStage
) -> Application:
    """Spec §8, §10.5: moves forward in ``STAGE_ORDER``, skipping allowed. The row
    is locked before deciding, so two concurrent requests queue. ``rejected`` is
    final and is not a valid target (it has its own rejection flow)."""
    application = await _get_or_404(session, raw_id, for_update=True)
    if (
        application.stage not in STAGE_ORDER
        or new_stage not in STAGE_ORDER
        or STAGE_ORDER.index(new_stage) <= STAGE_ORDER.index(application.stage)
    ):
        raise InvalidStageTransitionException()
    application.stage = new_stage
    await session.commit()
    return await _get_or_404(session, raw_id)


async def reject(
    session: AsyncSession,
    raw_id: str,
    body: RejectRequest,
    provider: LLMProvider | None = None,
) -> Application:
    """Spec §8, §10.5: from any active stage; ``rejected`` is final. Order: body
    (no query), application with ``FOR UPDATE``, transition. Neither the note nor
    candidate data is logged."""
    if not body.reasons:
        raise RejectionReasonRequiredException()
    application = await _get_or_404(session, raw_id, for_update=True)
    if application.stage == ApplicationStage.REJECTED:
        raise InvalidStageTransitionException()
    application.stage = ApplicationStage.REJECTED
    application.rejection_reasons = [reason.value for reason in body.reasons]
    application.rejection_internal_note = body.internal_note
    # Database clock, like ``updated_at``: the overdue mark compares it with
    # the database ``now()`` (spec 005 §5, RF-F6-05).
    application.rejected_at = func.now()
    application_id = application.id
    await session.commit()
    # The rejection is already saved: a failure in the hook must not become a
    # 500 (spec §12). Same protection as ``on_application_created``.
    try:
        await on_application_rejected(session, application_id, provider)
    except Exception:  # noqa: BLE001 - any failure leaves the rejection saved (spec §12)
        # No exc_info and no message: they may carry candidate data (P-19).
        logger.error("%s application=%s", FEEDBACK_DRAFT_HOOK_FAILED, application_id)
        await session.rollback()
    return await _get_or_404(session, raw_id)


async def save_feedback(session: AsyncSession, raw_id: str, text: str) -> Application:
    """Spec 005 §10 (plan P-21): saves the text of the feedback."""
    await feedback_drafts.save_text(session, _parse_application_id(raw_id), text)
    return await _get_or_404(session, raw_id)


async def generate_feedback(
    session: AsyncSession,
    raw_id: str,
    provider: LLMProvider | None,
    *,
    discard_edits: bool,
) -> Application:
    """Spec 005 §10 (plan P-18, P-20): generates or regenerates the draft."""
    await feedback_drafts.generate_draft(
        session, _parse_application_id(raw_id), provider, discard_edits=discard_edits
    )
    return await _get_or_404(session, raw_id)


async def publish_feedback(
    session: AsyncSession, raw_id: str, text: str
) -> Application:
    """Spec 005 §10 (plan P-22): publishes the sent text."""
    await feedback_drafts.publish(session, _parse_application_id(raw_id), text)
    return await _get_or_404(session, raw_id)


async def list_for_job_opening(
    session: AsyncSession,
    raw_job_opening_id: str,
    *,
    offset: int,
    limit: int,
    stage: ApplicationStage | None = None,
    sort: ApplicationSort = ApplicationSort.NEWEST,
    only_covering: bool = False,
) -> tuple[list[Application], int]:
    """Spec §9.2: any opening status (a draft just has none); only a missing or
    malformed id is a 404."""
    job_opening_id = await job_openings_service.get_existing_id(
        session, raw_job_opening_id
    )
    return await applications_repository.list_for_job_opening(
        session,
        job_opening_id,
        stage=stage,
        offset=offset,
        limit=limit,
        sort=sort,
        only_covering=only_covering,
    )


async def on_application_created(application_id: uuid.UUID) -> None:
    """Launches the analysis in the background (spec 003 §6.1). ``create`` calls it
    after the commit, only with a GitHub account, and logs the traceback if it
    raises (spec 002 §12). The launcher is reached through its module so tests can
    replace ``get_analysis_launcher``."""
    analysis_launcher.get_analysis_launcher().launch(application_id, "created")


async def on_analysis_saved(session: AsyncSession, application_id: uuid.UUID) -> None:
    """Recompute the application's fit cache (spec 004 §7.2) with
    ``analysis_finished_at`` as the reference time. ``save_analysis_result``
    calls it inside the save transaction, before the commit, with ``completed``
    and ``failed`` outcomes; if it raises, the whole save is rolled back (spec
    003 §4, spec 004 Q-10). It must not raise with
    candidate data in the message, nor let a DB error carrying it bubble up:
    ``run_analysis`` logs the id, the exception type and the stack without the
    message (plan 004 §8)."""
    # Identity map hit: the save already loaded the row, so this is not a query.
    application = await session.get(Application, application_id)
    if application is None:
        raise ValueError("application not found")
    await fit_scores.recompute_fit(
        session, application_id, now=application.analysis_finished_at
    )


async def on_application_rejected(
    session: AsyncSession, application_id: uuid.UUID, provider: LLMProvider | None
) -> None:
    """F6 hook: generate the feedback draft for the rejection (spec 005 RF-F6-02).
    ``reject`` catches anything it raises and logs only the id and a stable code."""
    await feedback_drafts.generate_draft(
        session, application_id, provider, discard_edits=False
    )


async def create(
    session: AsyncSession,
    raw_job_opening_id: str,
    data: ApplicationCreate,
    verifier: CodeHostVerifier,
) -> CreatedApplication:
    """Steps 2 to 11 of plan §7.3 (order of spec §10.2): checks, then the application and its declared
    skills and provisional fit score in one transaction, then the post-commit hook when there are accounts.
    The tracking token is returned in plain only here."""
    # Step 2: a malformed id, a missing opening and a draft are all a 404.
    # Requirements are not needed here: two round trips less on the endpoint
    # with the tightest budget (RNF-BE-10, final review).
    job_opening = await job_openings_service.get_public(
        session, raw_job_opening_id, with_requirements=False
    )
    # Step 3.
    if job_opening.status == JobOpeningStatus.CLOSED:
        raise JobOpeningNotAcceptingApplicationsException()
    # Step 4.
    has_account = bool(data.github_username)
    if not has_account and not data.declared_skill_ids:
        raise ApplicationRequiresEvidenceSourceException()
    if has_account and not data.repo_analysis_consent:
        raise RepoAnalysisConsentRequiredException()
    # Step 5.
    if await applications_repository.email_exists(
        session, job_opening.id, data.candidate_email
    ):
        raise ApplicationAlreadyExistsException()
    # Step 6.
    skills = await _load_declared_skills(session, data.declared_skill_ids)
    # Step 7: end the read transaction so the pooled connection is not held
    # while waiting on GitHub (P-05).
    await session.commit()
    # Step 8.
    github = await _check_github_account(verifier, data.github_username)
    # Step 9: the canonical username, not what the form sent.
    tracking_token = new_session_token()
    application = Application(
        job_opening=job_opening,
        candidate_name=data.candidate_name,
        candidate_email=data.candidate_email,
        github_username=github.canonical_username if github else None,
        repo_analysis_consent=data.repo_analysis_consent if github else False,
        preferred_language=data.preferred_language,
        stage=ApplicationStage.RECEIVED,
        tracking_token_hash=hash_session_token(tracking_token),
        analysis_status=(
            AnalysisStatus.PENDING if github else AnalysisStatus.NOT_APPLICABLE
        ),
        skill_evidence=[
            SkillEvidence(skill_id=skill.id, source=EvidenceSource.DECLARED)
            for skill in skills
        ],
    )
    # Step 10: one transaction for the application, its evidence and its
    # provisional fit score (spec 004 §7.2). ``created_at`` comes back from the
    # flush (RETURNING), so the score needs no extra SELECT. A failure of the
    # score rolls everything back and becomes a 500 (nothing saved, no hook).
    try:
        await applications_repository.add(session, application)
        await fit_scores.recompute_fit(
            session, application.id, now=application.created_at
        )
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        # Not logged: the Postgres DETAIL contains the candidate's email.
        if _violated_constraint(error) == UNIQUE_JOB_OPENING_EMAIL_CONSTRAINT:
            raise ApplicationAlreadyExistsException() from None
        raise
    except Exception:
        # Not only IntegrityError: do not leave the failed transaction open.
        await session.rollback()
        raise
    # Step 11. The application is already saved: a failure here must not become
    # a 500, or the candidate would lose the tracking token (spec §4).
    if github:
        try:
            await on_application_created(application.id)
        except Exception:
            logger.exception(
                "on_application_created failed for application %s", application.id
            )
    return CreatedApplication(application=application, tracking_token=tracking_token)
