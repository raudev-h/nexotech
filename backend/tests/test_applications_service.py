"""Applications service: job opening and evidence source checks (T-BE-02.02).

Spec 002-postulaciones §10.2 steps 2 to 4. Service-level tests, without HTTP.
Later steps (duplicate email, declared skills, external check, persistence) are
out of scope: no test here depends on them.
"""

import uuid

import pytest

from app.core.exceptions import (
    ApplicationRequiresEvidenceSourceException,
    JobOpeningNotAcceptingApplicationsException,
    JobOpeningNotFoundException,
    RepoAnalysisConsentRequiredException,
)
from app.core.ports import AccountCheck, AccountCheckOutcome
from app.models.enums import CodeHostingProvider
from app.schemas.applications import ApplicationCreate
from app.services import applications as applications_service
from app.services import job_openings as job_openings_service
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import create

MISSING_ID = "00000000-0000-4000-8000-000000000000"


def form(**overrides) -> ApplicationCreate:
    data = {
        "candidate_name": "Lucía Gómez",
        "candidate_email": "lucia@example.com",
        "preferred_language": "es",
    }
    return ApplicationCreate.model_validate(data | overrides)


async def draft_opening(db_session, recruiter, skills):
    return await create(db_session, recruiter, skills)


async def published_opening(db_session, recruiter, skills):
    opening = await draft_opening(db_session, recruiter, skills)
    await job_openings_service.publish(db_session, str(opening.id))
    return opening


async def closed_opening(db_session, recruiter, skills):
    opening = await published_opening(db_session, recruiter, skills)
    await job_openings_service.close(db_session, str(opening.id))
    return opening


async def apply(db_session, raw_id: str, data: ApplicationCreate, verifier):
    return await applications_service.create(db_session, raw_id, data, verifier)


# --- step 2: job opening exists and is not a draft -----------------------------------


async def test_apply_to_nonexistent_job_opening_raises_job_opening_not_found(
    db_session,
):
    # spec 002 §10.2 step 2 · CA-B-07-02
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotFoundException):
        await apply(db_session, MISSING_ID, form(github_username="octocat"), verifier)
    assert verifier.calls == []


async def test_apply_to_draft_job_opening_raises_job_opening_not_found(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 2 · CA-B-07-02
    opening = await draft_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotFoundException):
        await apply(
            db_session,
            str(opening.id),
            form(github_username="octocat", repo_analysis_consent=True),
            verifier,
        )
    assert verifier.calls == []


@pytest.mark.parametrize("raw_id", ["not-a-uuid", "123", "' OR 1=1 --"])
async def test_apply_with_non_uuid_job_opening_id_raises_job_opening_not_found(
    db_session, raw_id
):
    # spec 002 §10.2 step 2 · CA-API-21
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotFoundException):
        await apply(db_session, raw_id, form(github_username="octocat"), verifier)
    assert verifier.calls == []


async def test_nonexistent_job_opening_takes_precedence_over_missing_evidence(
    db_session,
):
    # spec 002 §10.2: resource first, then rules of the body
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotFoundException):
        await apply(db_session, MISSING_ID, form(), verifier)
    assert verifier.calls == []


async def test_draft_job_opening_takes_precedence_over_missing_evidence(
    db_session, recruiter, skills
):
    # spec 002 §10.2: 404 (step 2) before 422 (step 4)
    opening = await draft_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotFoundException):
        await apply(db_session, str(opening.id), form(), verifier)
    assert verifier.calls == []


# --- step 3: job opening is not closed -----------------------------------------------


async def test_apply_to_closed_job_opening_raises_not_accepting_applications(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 3 · CA-B-07-03
    opening = await closed_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotAcceptingApplicationsException):
        await apply(
            db_session,
            str(opening.id),
            form(github_username="octocat", repo_analysis_consent=True),
            verifier,
        )
    assert verifier.calls == []


async def test_closed_job_opening_takes_precedence_over_missing_evidence(
    db_session, recruiter, skills
):
    # spec 002 §10.2: 409 (step 3) before 422 (step 4)
    opening = await closed_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotAcceptingApplicationsException):
        await apply(db_session, str(opening.id), form(), verifier)
    assert verifier.calls == []


async def test_closed_job_opening_takes_precedence_over_missing_consent(
    db_session, recruiter, skills
):
    # spec 002 §10.2: 409 (step 3) before 422 (step 4)
    opening = await closed_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotAcceptingApplicationsException):
        await apply(
            db_session, str(opening.id), form(github_username="octocat"), verifier
        )
    assert verifier.calls == []


# --- step 4: evidence source and consent ---------------------------------------------


async def test_apply_without_accounts_or_skills_raises_requires_evidence_source(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 4 · CA-API-21
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(ApplicationRequiresEvidenceSourceException):
        await apply(db_session, str(opening.id), form(), verifier)
    assert verifier.calls == []


async def test_apply_with_empty_usernames_and_skills_raises_requires_evidence_source(
    db_session, recruiter, skills
):
    # spec 002 §10.1: "" counts as null; §10.2 step 4
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(ApplicationRequiresEvidenceSourceException):
        await apply(
            db_session,
            str(opening.id),
            form(github_username="", gitlab_username="", declared_skill_ids=[]),
            verifier,
        )
    assert verifier.calls == []


async def test_consent_without_accounts_or_skills_still_requires_evidence_source(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 4: consent is not an evidence source
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(ApplicationRequiresEvidenceSourceException):
        await apply(
            db_session, str(opening.id), form(repo_analysis_consent=True), verifier
        )
    assert verifier.calls == []


@pytest.mark.parametrize(
    "accounts",
    [
        {"github_username": "octocat"},
        {"gitlab_username": "tanuki"},
        {"github_username": "octocat", "gitlab_username": "tanuki"},
    ],
)
async def test_apply_with_account_and_consent_omitted_raises_consent_required(
    db_session, recruiter, skills, accounts
):
    # spec 002 §10.2 step 4 · CA-API-25 (consent omitted, default false)
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(RepoAnalysisConsentRequiredException):
        await apply(db_session, str(opening.id), form(**accounts), verifier)
    assert verifier.calls == []


async def test_apply_with_account_and_consent_false_raises_consent_required(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 4 · CA-API-25
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(RepoAnalysisConsentRequiredException):
        await apply(
            db_session,
            str(opening.id),
            form(github_username="octocat", repo_analysis_consent=False),
            verifier,
        )
    assert verifier.calls == []


async def test_account_and_declared_skill_without_consent_raises_consent_required(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 4: a declared skill does not waive the consent for an
    # account (the skill is not validated yet: that is step 6)
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(RepoAnalysisConsentRequiredException):
        await apply(
            db_session,
            str(opening.id),
            form(github_username="octocat", declared_skill_ids=[uuid.uuid4()]),
            verifier,
        )
    assert verifier.calls == []


# --- a valid request gets past steps 2 to 4 -------------------------------------------


async def test_declared_skill_without_accounts_passes_steps_2_to_4(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 4: a declared skill is an evidence source and, with no
    # account, consent is not required. No account means no external call.
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    await apply(
        db_session,
        str(opening.id),
        form(declared_skill_ids=[skills["fastapi"]]),
        verifier,
    )
    assert verifier.calls == []


async def test_account_with_consent_passes_steps_2_to_4(db_session, recruiter, skills):
    # spec 002 §10.2 step 4: an account with consent is a valid evidence source.
    # The double returns valid for it so this holds once the external check exists.
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier(
        results={
            (CodeHostingProvider.GITHUB, "octocat"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="octocat"
            )
        }
    )
    await apply(
        db_session,
        str(opening.id),
        form(github_username="octocat", repo_analysis_consent=True),
        verifier,
    )
