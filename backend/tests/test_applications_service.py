"""Applications service (T-BE-02.02 to T-BE-02.06, T-BE-03.01 to T-BE-03.02).

Steps 2 to 11 of plan §7.3 (spec 002-postulaciones §10.2, §9.1 "Al crear"):
job opening, evidence source, duplicate email, declared skills, the external
account check with a common deadline (§6.4, §6.5), saving the application and
the ``on_application_created`` hook; then ``candidate_visible_stage`` (T-BE-03.01)
and ``get_for_tracking`` (T-BE-03.02). Service-level tests, without HTTP.
"""

import asyncio
import hashlib
import logging
import re
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    ApplicationAlreadyExistsException,
    ApplicationNotFoundException,
    ApplicationRequiresEvidenceSourceException,
    CodeHostUnavailableException,
    InvalidCodeHostAccountsException,
    InvalidDeclaredSkillsException,
    JobOpeningNotAcceptingApplicationsException,
    JobOpeningNotFoundException,
    RepoAnalysisConsentRequiredException,
)
from app.core.ports import AccountCheck, AccountCheckOutcome
from app.core.security import hash_session_token
from app.models import Application, Skill, SkillEvidence
from app.models.enums import (
    AnalysisStatus,
    ApplicationStage,
    CodeHostingProvider,
    EvidenceSource,
    PreferredLanguage,
)
from app.repositories import applications as applications_repository
from app.repositories import skills as skills_repository
from app.schemas.applications import ApplicationCreate, CandidateVisibleStage
from app.services import applications as applications_service
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import (
    add_application,
    closed_opening,
    count_statements,
    create,
    published_opening,
)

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


async def apply(db_session, raw_id: str, data: ApplicationCreate, verifier):
    return await applications_service.create(db_session, raw_id, data, verifier)


# --- step 2: job opening exists and is not a draft -----------------------------------


async def test_apply_to_nonexistent_job_opening_raises_job_opening_not_found(
    db_session,
):
    # spec 002 §10.2 step 2 · CA-API-21
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotFoundException):
        await apply(db_session, MISSING_ID, form(github_username="octocat"), verifier)
    assert verifier.calls == []


async def test_apply_to_draft_job_opening_raises_job_opening_not_found(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 2 · CA-API-21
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
    # spec 002 §10.2 step 3 · CA-API-21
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
    # spec 002 §10.2 step 4 · CA-B-07-02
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
    # The double returns valid for it so this holds with the external check.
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


# --- step 5: one application per email and job opening -------------------------------


async def count_applications(db_session) -> int:
    return await db_session.scalar(select(func.count()).select_from(Application))


async def test_same_email_in_the_same_job_opening_raises_already_exists(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5 · CA-B-07-09 (sequential part)
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "lucia@example.com")
    verifier = FakeCodeHostVerifier()
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(
            db_session,
            str(opening.id),
            form(declared_skill_ids=[skills["fastapi"]]),
            verifier,
        )
    assert verifier.calls == []
    assert await count_applications(db_session) == 1


@pytest.mark.parametrize(
    "email", ["LUCIA@EXAMPLE.COM", "Lucia@Example.com", "  lucia@example.com  "]
)
async def test_same_email_with_other_case_or_spaces_raises_already_exists(
    db_session, recruiter, skills, email
):
    # spec 002 §10.2 step 5 · CA-B-07-09 "sin distinguir mayúsculas". The database
    # only accepts lowercase emails (email_is_lowercase), so the stored row is
    # lowercase and the form arrives in another case: the schema normalises it
    # (§10.1) and the service must still find the duplicate.
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "lucia@example.com")
    verifier = FakeCodeHostVerifier()
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(
            db_session,
            str(opening.id),
            form(candidate_email=email, declared_skill_ids=[skills["fastapi"]]),
            verifier,
        )
    assert verifier.calls == []


async def test_duplicate_email_with_account_and_consent_does_not_call_the_verifier(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5 before step 7 · CA-B-07-10
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(
            db_session,
            str(opening.id),
            form(github_username="octocat", repo_analysis_consent=True),
            verifier,
        )
    assert verifier.calls == []


async def test_same_email_in_another_job_opening_is_not_a_duplicate(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5 · CA-API-22
    first = await published_opening(db_session, recruiter, skills)
    second = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, first.id)
    verifier = FakeCodeHostVerifier()
    await apply(
        db_session,
        str(second.id),
        form(declared_skill_ids=[skills["fastapi"]]),
        verifier,
    )
    assert verifier.calls == []


async def test_other_email_in_the_same_job_opening_is_not_a_duplicate(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "otra@example.com")
    verifier = FakeCodeHostVerifier()
    await apply(
        db_session,
        str(opening.id),
        form(declared_skill_ids=[skills["fastapi"]]),
        verifier,
    )
    assert verifier.calls == []


async def test_closed_job_opening_takes_precedence_over_duplicate_email(
    db_session, recruiter, skills
):
    # spec 002 §10.2: 409 not accepting (step 3) before 409 duplicate (step 5)
    opening = await closed_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(JobOpeningNotAcceptingApplicationsException):
        await apply(
            db_session,
            str(opening.id),
            form(declared_skill_ids=[skills["fastapi"]]),
            verifier,
        )
    assert verifier.calls == []


async def test_missing_evidence_source_takes_precedence_over_duplicate_email(
    db_session, recruiter, skills
):
    # spec 002 §10.2: 422 (step 4) before 409 duplicate (step 5)
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(ApplicationRequiresEvidenceSourceException):
        await apply(db_session, str(opening.id), form(), verifier)
    assert verifier.calls == []


async def test_missing_consent_takes_precedence_over_duplicate_email(
    db_session, recruiter, skills
):
    # spec 002 §10.2: 422 (step 4) before 409 duplicate (step 5)
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    verifier = FakeCodeHostVerifier()
    with pytest.raises(RepoAnalysisConsentRequiredException):
        await apply(
            db_session, str(opening.id), form(github_username="octocat"), verifier
        )
    assert verifier.calls == []


async def test_duplicate_email_takes_precedence_over_invalid_declared_skills(
    db_session, recruiter, skills
):
    # spec 002 §10.2: 409 duplicate (step 5) before 422 skills (step 6)
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    verifier = FakeCodeHostVerifier()
    unknown = uuid.uuid4()
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(
            db_session,
            str(opening.id),
            form(declared_skill_ids=[unknown, unknown]),
            verifier,
        )
    assert verifier.calls == []


# --- step 6: declared skills ---------------------------------------------------------


async def expect_invalid_skills(db_session, opening, verifier, **overrides):
    with pytest.raises(InvalidDeclaredSkillsException) as error:
        await apply(db_session, str(opening.id), form(**overrides), verifier)
    assert verifier.calls == []
    assert await count_applications(db_session) == 0
    return error.value


async def test_exactly_15_valid_declared_skills_pass(db_session, recruiter, skills):
    # spec 002 §10.2 step 6: the limit is "más de 15"
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier()
    await apply(
        db_session,
        str(opening.id),
        form(declared_skill_ids=list(skills.values())[:15]),
        verifier,
    )
    assert verifier.calls == []


async def test_16_declared_skills_raise_too_many_declared_skills(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 6 · CA-F1-07-02. All 16 exist: only the count is wrong.
    opening = await published_opening(db_session, recruiter, skills)
    error = await expect_invalid_skills(
        db_session,
        opening,
        FakeCodeHostVerifier(),
        declared_skill_ids=list(skills.values())[:16],
    )
    assert error.fields == {"declared_skill_ids": ["too_many_declared_skills"]}


async def test_more_than_15_declared_skills_do_not_query_the_catalog(
    db_session, recruiter, skills, monkeypatch
):
    # spec 002 §10.2 step 6, plan §7.3: same technique as 001
    # (test_robustness.test_oversized_requirement_list_never_reaches_the_database).
    opening = await published_opening(db_session, recruiter, skills)

    async def must_not_query(session, skill_ids):
        raise AssertionError("the catalog must not be queried")

    monkeypatch.setattr(skills_repository, "get_by_ids", must_not_query)
    error = await expect_invalid_skills(
        db_session,
        opening,
        FakeCodeHostVerifier(),
        declared_skill_ids=[uuid.uuid4() for _ in range(40_000)],
    )
    assert error.fields == {"declared_skill_ids": ["too_many_declared_skills"]}


async def test_more_than_15_declared_skills_with_repeats_report_both_reasons(
    db_session, recruiter, skills, monkeypatch
):
    # spec 002 §10.3: all reasons at once. Unknown ids are not reported because the
    # catalog is not queried with more than 15.
    opening = await published_opening(db_session, recruiter, skills)

    async def must_not_query(session, skill_ids):
        raise AssertionError("the catalog must not be queried")

    monkeypatch.setattr(skills_repository, "get_by_ids", must_not_query)
    ids = [uuid.uuid4() for _ in range(15)]
    error = await expect_invalid_skills(
        db_session,
        opening,
        FakeCodeHostVerifier(),
        declared_skill_ids=[*ids, ids[0]],
    )
    assert error.fields == {
        "declared_skill_ids": ["too_many_declared_skills", "duplicate_skill"]
    }


async def test_repeated_declared_skill_raises_duplicate_skill(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 6 · CA-F1-07-02
    opening = await published_opening(db_session, recruiter, skills)
    error = await expect_invalid_skills(
        db_session,
        opening,
        FakeCodeHostVerifier(),
        declared_skill_ids=[skills["fastapi"], skills["docker"], skills["fastapi"]],
    )
    assert error.fields == {"declared_skill_ids": ["duplicate_skill"]}


async def test_unknown_declared_skill_raises_unknown_skill_with_its_id(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 6 · §10.3 · CA-F1-07-02
    opening = await published_opening(db_session, recruiter, skills)
    unknown = uuid.uuid4()
    error = await expect_invalid_skills(
        db_session,
        opening,
        FakeCodeHostVerifier(),
        declared_skill_ids=[skills["fastapi"], unknown],
    )
    assert error.fields == {
        "declared_skill_ids": ["unknown_skill"],
        "unknown_skill_ids": [str(unknown)],
    }


async def test_repeated_and_unknown_skills_report_both_reasons_and_ids_once(
    db_session, recruiter, skills
):
    # spec 002 §10.3 · CA-F1-07-02: all reasons, each unknown id listed once
    opening = await published_opening(db_session, recruiter, skills)
    unknown = uuid.uuid4()
    other_unknown = uuid.uuid4()
    error = await expect_invalid_skills(
        db_session,
        opening,
        FakeCodeHostVerifier(),
        declared_skill_ids=[unknown, skills["fastapi"], unknown, other_unknown],
    )
    assert error.fields["declared_skill_ids"] == ["duplicate_skill", "unknown_skill"]
    assert error.fields["unknown_skill_ids"] == [str(unknown), str(other_unknown)]
    assert set(error.fields) == {"declared_skill_ids", "unknown_skill_ids"}


async def test_exactly_15_declared_skills_all_unknown_query_the_catalog(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 6: at the limit the catalog is queried, so unknown ids
    # are reported
    opening = await published_opening(db_session, recruiter, skills)
    ids = [uuid.uuid4() for _ in range(15)]
    error = await expect_invalid_skills(
        db_session, opening, FakeCodeHostVerifier(), declared_skill_ids=ids
    )
    assert error.fields == {
        "declared_skill_ids": ["unknown_skill"],
        "unknown_skill_ids": [str(skill_id) for skill_id in ids],
    }


async def test_invalid_declared_skills_with_account_and_consent_do_not_call_verifier(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 6 before step 7 · CA-B-07-10
    opening = await published_opening(db_session, recruiter, skills)
    error = await expect_invalid_skills(
        db_session,
        opening,
        verifier := FakeCodeHostVerifier(),
        github_username="octocat",
        repo_analysis_consent=True,
        declared_skill_ids=[uuid.uuid4()],
    )
    assert error.fields["declared_skill_ids"] == ["unknown_skill"]
    assert verifier.calls == []


# --- steps 7 and 8: external check with a common deadline ----------------------------

GITHUB = CodeHostingProvider.GITHUB
GITLAB = CodeHostingProvider.GITLAB
NOT_FOUND = AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
ORGANIZATION = AccountCheck(AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION)
UNAVAILABLE = AccountCheck(AccountCheckOutcome.UNAVAILABLE)
HANGS = 5  # seconds: far beyond any deadline used here


async def apply_with_accounts(
    db_session, recruiter, skills, verifier, **overrides
) -> None:
    opening = await published_opening(db_session, recruiter, skills)
    await apply(
        db_session,
        str(opening.id),
        form(repo_analysis_consent=True, **overrides),
        verifier,
    )


async def expect_error(exception_type, db_session, recruiter, skills, verifier, **kw):
    with pytest.raises(exception_type) as exc_info:
        await apply_with_accounts(db_session, recruiter, skills, verifier, **kw)
    assert await count_applications(db_session) == 0
    return exc_info.value


BOTH = {"github_username": "gh", "gitlab_username": "gl"}


async def test_both_accounts_valid_does_not_raise(db_session, recruiter, skills):
    # spec 002 §6.4 (all valid)
    verifier = FakeCodeHostVerifier()
    await apply_with_accounts(db_session, recruiter, skills, verifier, **BOTH)
    assert sorted(verifier.calls, key=lambda c: c[0].value) == [
        (GITHUB, "gh"),
        (GITLAB, "gl"),
    ]


async def test_only_github_account_does_not_call_gitlab(db_session, recruiter, skills):
    # spec 002 §10.2 step 7: only the accounts present are checked
    verifier = FakeCodeHostVerifier()
    await apply_with_accounts(
        db_session, recruiter, skills, verifier, github_username="Octo-Cat"
    )
    assert verifier.calls == [(GITHUB, "Octo-Cat")]


async def test_only_gitlab_account_does_not_call_github(db_session, recruiter, skills):
    # spec 002 §10.2 step 7
    verifier = FakeCodeHostVerifier()
    await apply_with_accounts(
        db_session, recruiter, skills, verifier, gitlab_username="gl.user"
    )
    assert verifier.calls == [(GITLAB, "gl.user")]


async def test_user_not_found_raises_invalid_code_host_accounts(
    db_session, recruiter, skills
):
    # spec 002 §6.4, §10.3 · CA-B-07-06
    verifier = FakeCodeHostVerifier(results={(GITHUB, "gh"): NOT_FOUND})
    error = await expect_error(
        InvalidCodeHostAccountsException,
        db_session,
        recruiter,
        skills,
        verifier,
        github_username="gh",
    )
    assert error.fields == {"github_username": ["user_not_found"]}


async def test_account_is_organization_raises_invalid_code_host_accounts(
    db_session, recruiter, skills
):
    # spec 002 §6.4, §10.3
    verifier = FakeCodeHostVerifier(results={(GITLAB, "gl"): ORGANIZATION})
    error = await expect_error(
        InvalidCodeHostAccountsException,
        db_session,
        recruiter,
        skills,
        verifier,
        gitlab_username="gl",
    )
    assert error.fields == {"gitlab_username": ["account_is_organization"]}


async def test_one_invalid_and_one_valid_reports_only_the_invalid(
    db_session, recruiter, skills
):
    # spec 002 §6.4
    verifier = FakeCodeHostVerifier(results={(GITHUB, "gh"): ORGANIZATION})
    error = await expect_error(
        InvalidCodeHostAccountsException,
        db_session,
        recruiter,
        skills,
        verifier,
        **BOTH,
    )
    assert error.fields == {"github_username": ["account_is_organization"]}


async def test_both_accounts_invalid_report_both_reasons(db_session, recruiter, skills):
    # spec 002 §6.4 (all the reasons)
    verifier = FakeCodeHostVerifier(
        results={(GITHUB, "gh"): NOT_FOUND, (GITLAB, "gl"): ORGANIZATION}
    )
    error = await expect_error(
        InvalidCodeHostAccountsException,
        db_session,
        recruiter,
        skills,
        verifier,
        **BOTH,
    )
    assert error.fields == {
        "github_username": ["user_not_found"],
        "gitlab_username": ["account_is_organization"],
    }


async def test_invalid_and_unavailable_double_result_raises_422_with_both(
    db_session, recruiter, skills
):
    # spec 002 §6.4 · CA-B-07-06: the 422 wins and includes ``unavailable``
    verifier = FakeCodeHostVerifier(
        results={(GITHUB, "gh"): NOT_FOUND, (GITLAB, "gl"): UNAVAILABLE}
    )
    error = await expect_error(
        InvalidCodeHostAccountsException,
        db_session,
        recruiter,
        skills,
        verifier,
        **BOTH,
    )
    assert error.fields == {
        "github_username": ["user_not_found"],
        "gitlab_username": ["unavailable"],
    }


async def test_invalid_github_and_gitlab_timeout_keeps_the_github_result(
    db_session, recruiter, skills
):
    # spec 002 §6.5 (Q-01), §10.3 · CA-B-07-06, CA-B-07-08: a single timeout around
    # gather would lose the GitHub result and answer 503.
    verifier = FakeCodeHostVerifier(
        results={(GITHUB, "gh"): NOT_FOUND},
        delays={(GITLAB, "gl"): HANGS},
        timeout_seconds=0.1,
    )
    error = await expect_error(
        InvalidCodeHostAccountsException,
        db_session,
        recruiter,
        skills,
        verifier,
        **BOTH,
    )
    assert error.fields == {
        "github_username": ["user_not_found"],
        "gitlab_username": ["unavailable"],
    }


async def test_invalid_gitlab_and_github_timeout_keeps_the_gitlab_result(
    db_session, recruiter, skills
):
    # spec 002 §6.5 (Q-01) · CA-B-07-06, CA-B-07-08: symmetric case
    verifier = FakeCodeHostVerifier(
        results={(GITLAB, "gl"): ORGANIZATION},
        delays={(GITHUB, "gh"): HANGS},
        timeout_seconds=0.1,
    )
    error = await expect_error(
        InvalidCodeHostAccountsException,
        db_session,
        recruiter,
        skills,
        verifier,
        **BOTH,
    )
    assert error.fields == {
        "github_username": ["unavailable"],
        "gitlab_username": ["account_is_organization"],
    }


async def test_valid_account_and_timeout_on_the_other_raises_503_for_the_slow_one(
    db_session, recruiter, skills
):
    # spec 002 §6.4, §6.5 · CA-B-07-07, CA-B-07-08
    verifier = FakeCodeHostVerifier(delays={(GITLAB, "gl"): HANGS}, timeout_seconds=0.1)
    error = await expect_error(
        CodeHostUnavailableException, db_session, recruiter, skills, verifier, **BOTH
    )
    assert error.fields == {"gitlab_username": ["unavailable"]}


async def test_unavailable_double_result_alone_raises_503_with_its_field(
    db_session, recruiter, skills
):
    # spec 002 §6.4 · CA-B-07-07: ``unavailable`` result, not a timeout
    verifier = FakeCodeHostVerifier(results={(GITHUB, "gh"): UNAVAILABLE})
    error = await expect_error(
        CodeHostUnavailableException,
        db_session,
        recruiter,
        skills,
        verifier,
        github_username="gh",
    )
    assert error.fields == {"github_username": ["unavailable"]}


async def test_both_accounts_unavailable_raise_503_with_both_fields(
    db_session, recruiter, skills
):
    # spec 002 §6.4 · CA-B-07-07
    verifier = FakeCodeHostVerifier(
        results={(GITHUB, "gh"): UNAVAILABLE, (GITLAB, "gl"): UNAVAILABLE}
    )
    error = await expect_error(
        CodeHostUnavailableException, db_session, recruiter, skills, verifier, **BOTH
    )
    assert error.fields == {
        "github_username": ["unavailable"],
        "gitlab_username": ["unavailable"],
    }


async def test_both_accounts_timing_out_raise_503_with_both_fields(
    db_session, recruiter, skills
):
    # spec 002 §6.5 · CA-B-07-07, CA-B-07-08
    verifier = FakeCodeHostVerifier(delay_seconds=HANGS, timeout_seconds=0.1)
    error = await expect_error(
        CodeHostUnavailableException, db_session, recruiter, skills, verifier, **BOTH
    )
    assert error.fields == {
        "github_username": ["unavailable"],
        "gitlab_username": ["unavailable"],
    }


async def test_slow_verifier_with_both_accounts_responds_within_the_deadline(
    db_session, recruiter, skills
):
    # spec 002 §6.5 · CA-API-35, CA-B-07-08: 0.1 s deadline, answer < 0.4 s
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier(delay_seconds=HANGS, timeout_seconds=0.1)
    start = time.perf_counter()
    with pytest.raises(CodeHostUnavailableException):
        await apply(
            db_session,
            str(opening.id),
            form(repo_analysis_consent=True, **BOTH),
            verifier,
        )
    assert time.perf_counter() - start < 0.4


async def test_slow_verifier_with_one_account_responds_within_the_deadline(
    db_session, recruiter, skills
):
    # spec 002 §6.5 · CA-API-35
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier(delay_seconds=HANGS, timeout_seconds=0.1)
    start = time.perf_counter()
    with pytest.raises(CodeHostUnavailableException):
        await apply(
            db_session,
            str(opening.id),
            form(repo_analysis_consent=True, github_username="gh"),
            verifier,
        )
    assert time.perf_counter() - start < 0.4


async def test_accounts_are_checked_in_parallel(db_session, recruiter, skills):
    # spec 002 §6.5: a Barrier(2) only opens when both checks are in flight; run
    # one after the other, the first would wait until the deadline and become
    # ``unavailable``.
    verifier = FakeCodeHostVerifier(barrier=asyncio.Barrier(2), timeout_seconds=1.0)
    await apply_with_accounts(db_session, recruiter, skills, verifier, **BOTH)
    assert len(verifier.calls) == 2


class TransactionRecordingVerifier(FakeCodeHostVerifier):
    def __init__(self, session) -> None:
        super().__init__()
        self.session = session
        self.in_transaction: list[bool] = []

    async def verify(self, provider, username):
        self.in_transaction.append(self.session.in_transaction())
        return await super().verify(provider, username)


async def test_read_transaction_is_closed_before_calling_the_verifier(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 7 / plan §7.3 step 7 (P-05): no DB transaction held open during
    # the external call. In the test session ``commit()`` releases a savepoint and
    # the session autobegins again only on the next query, so
    # ``in_transaction()`` is False exactly when the service committed (or rolled
    # back) after its reads and before calling the verifier. The steps before
    # always read, so without that commit it would be True.
    opening = await published_opening(db_session, recruiter, skills)
    verifier = TransactionRecordingVerifier(db_session)
    await apply(
        db_session, str(opening.id), form(repo_analysis_consent=True, **BOTH), verifier
    )
    assert verifier.in_transaction == [False, False]


class NoDeadlineVerifier(FakeCodeHostVerifier):
    @property
    def timeout_seconds(self) -> float:
        raise RuntimeError("timeout_seconds must not be read without accounts")

    @timeout_seconds.setter
    def timeout_seconds(self, value: float) -> None:
        pass


async def test_without_accounts_the_deadline_is_never_read(
    db_session, recruiter, skills
):
    # plan §7.3 step 8 (same isolation as spec 002 §6.6): no accounts, no deadline;
    # a misconfigured timeout must not affect skill-only applications.
    opening = await published_opening(db_session, recruiter, skills)
    verifier = NoDeadlineVerifier()
    await apply(
        db_session,
        str(opening.id),
        form(declared_skill_ids=[skills["fastapi"]]),
        verifier,
    )
    assert verifier.calls == []


SERVICE_LOGGER = "app.services.applications"


def warnings_of(caplog) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if r.name == SERVICE_LOGGER and r.levelno == logging.WARNING
    ]


async def test_timed_out_account_logs_a_warning_with_provider_and_without_username(
    db_session, recruiter, skills, caplog
):
    # spec 002 §6.3 "timeout" row, §12: only the provider is logged
    caplog.set_level(logging.DEBUG)
    verifier = FakeCodeHostVerifier(
        delays={(GITLAB, "zq-slow-gl"): HANGS}, timeout_seconds=0.1
    )
    await expect_error(
        CodeHostUnavailableException,
        db_session,
        recruiter,
        skills,
        verifier,
        github_username="zq-fast-gh",
        gitlab_username="zq-slow-gl",
    )
    warnings = warnings_of(caplog)
    assert len(warnings) == 1
    assert "gitlab" in warnings[0].lower()
    assert "github" not in warnings[0].lower()
    assert "zq-slow-gl" not in caplog.text
    assert "zq-fast-gh" not in caplog.text


async def test_both_timed_out_accounts_log_one_warning_per_provider(
    db_session, recruiter, skills, caplog
):
    # spec 002 §6.3, §12
    caplog.set_level(logging.DEBUG)
    verifier = FakeCodeHostVerifier(delay_seconds=HANGS, timeout_seconds=0.1)
    await expect_error(
        CodeHostUnavailableException,
        db_session,
        recruiter,
        skills,
        verifier,
        github_username="zq-one-gh",
        gitlab_username="zq-two-gl",
    )
    warnings = warnings_of(caplog)
    assert len(warnings) == 2
    assert sum("github" in w.lower() for w in warnings) == 1
    assert sum("gitlab" in w.lower() for w in warnings) == 1
    assert "zq-one-gh" not in caplog.text
    assert "zq-two-gl" not in caplog.text


async def test_unavailable_result_without_timeout_adds_no_service_warning(
    db_session, recruiter, skills, caplog
):
    # plan §8: the service only logs the deadline cut-off; the
    # adapter logs its own unavailable results.
    caplog.set_level(logging.DEBUG)
    verifier = FakeCodeHostVerifier(results={(GITHUB, "zq-gh"): UNAVAILABLE})
    await expect_error(
        CodeHostUnavailableException,
        db_session,
        recruiter,
        skills,
        verifier,
        github_username="zq-gh",
    )
    assert warnings_of(caplog) == []


# --- steps 9 and 10: saving the application (T-BE-02.05) ------------------------------
#
# ``create`` returns ``CreatedApplication``: the saved ``Application`` as
# ``.application`` and the plain token as ``.tracking_token``; ``unpack`` reads both.
#
# About the test session: ``commit()`` in the service only releases a savepoint
# inside the test's outer transaction, and ``rollback()`` rolls back to the savepoint
# opened by the last autobegin. So a commit makes data survive a later service
# rollback (as in production), and anything the service did in ONE transaction is
# undone by ONE rollback: that is what the atomicity tests rely on.

URLSAFE_TOKEN = re.compile(r"^[A-Za-z0-9_-]{43}$")  # token_urlsafe(32), spec 002 §7


def unpack(result) -> tuple[Application, str]:
    return result.application, result.tracking_token


async def saved_applications(db_session):
    """Plain rows straight from the table: what Postgres stored, with no ORM
    instance involved (so the objects ``create`` returned are never refreshed)."""
    result = await db_session.execute(select(*Application.__table__.columns))
    return list(result.all())


async def evidence_of(db_session, application_id):
    result = await db_session.execute(
        select(*SkillEvidence.__table__.columns).where(
            SkillEvidence.application_id == application_id
        )
    )
    return list(result.all())


async def count_evidence(db_session) -> int:
    return await db_session.scalar(select(func.count()).select_from(SkillEvidence))


async def apply_ok(db_session, recruiter, skills, verifier=None, **overrides):
    """Applies to a fresh published opening; returns ``(opening, application, token)``."""
    opening = await published_opening(db_session, recruiter, skills)
    result = await apply(
        db_session,
        str(opening.id),
        form(**overrides),
        verifier or FakeCodeHostVerifier(),
    )
    application, token = unpack(result)
    return opening, application, token


async def test_saved_application_has_stage_received_and_the_form_data(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear" · CA-B-07-01
    opening, application, _ = await apply_ok(
        db_session,
        recruiter,
        skills,
        candidate_name="  Lucía Gómez ",
        candidate_email="  LUCIA@Example.com ",
        preferred_language="en",
        declared_skill_ids=[skills["fastapi"]],
    )
    [row] = await saved_applications(db_session)
    assert row.id == application.id
    assert row.job_opening_id == opening.id
    assert row.stage == ApplicationStage.RECEIVED
    assert row.candidate_name == "Lucía Gómez"
    assert row.candidate_email == "lucia@example.com"
    assert row.preferred_language == PreferredLanguage.EN
    # The router (T-BE-02.07) builds ``job_opening: {id, title}`` from the result;
    # the relationship is lazy="raise", so it must already be loaded.
    assert application.job_opening.id == opening.id
    assert application.job_opening.title == opening.title


async def test_application_with_accounts_is_saved_with_analysis_pending_and_consent(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear" (pending with any account)
    _, application, _ = await apply_ok(
        db_session,
        recruiter,
        skills,
        gitlab_username="gl.user",
        repo_analysis_consent=True,
    )
    [row] = await saved_applications(db_session)
    assert row.id == application.id
    assert row.analysis_status == AnalysisStatus.PENDING
    assert row.repo_analysis_consent is True
    assert row.github_username is None
    assert row.gitlab_username == "gl.user"


async def test_application_without_accounts_is_saved_with_analysis_not_applicable(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear" · CA-F1-07-01
    await apply_ok(db_session, recruiter, skills, declared_skill_ids=[skills["git"]])
    [row] = await saved_applications(db_session)
    assert row.analysis_status == AnalysisStatus.NOT_APPLICABLE
    assert row.repo_analysis_consent is False
    assert row.github_username is None
    assert row.gitlab_username is None


async def test_consent_true_without_accounts_is_saved_as_false(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear" · CA-API-25: reachable, the form has a declared skill
    await apply_ok(
        db_session,
        recruiter,
        skills,
        declared_skill_ids=[skills["git"]],
        repo_analysis_consent=True,
    )
    [row] = await saved_applications(db_session)
    assert row.repo_analysis_consent is False


async def test_canonical_github_username_is_saved_not_the_one_typed(
    db_session, recruiter, skills
):
    # spec 002 CA-B-07-04: the case returned by the API
    verifier = FakeCodeHostVerifier(
        results={
            (GITHUB, "octo-cat"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="Octo-Cat"
            )
        }
    )
    await apply_ok(
        db_session,
        recruiter,
        skills,
        verifier,
        github_username="octo-cat",
        repo_analysis_consent=True,
    )
    [row] = await saved_applications(db_session)
    assert row.github_username == "Octo-Cat"
    assert row.gitlab_username is None


async def test_canonical_gitlab_username_is_saved_not_the_one_typed(
    db_session, recruiter, skills
):
    # spec 002 CA-B-07-04
    verifier = FakeCodeHostVerifier(
        results={
            (GITLAB, "gl.user"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="GL.User"
            )
        }
    )
    await apply_ok(
        db_session,
        recruiter,
        skills,
        verifier,
        gitlab_username="gl.user",
        repo_analysis_consent=True,
    )
    [row] = await saved_applications(db_session)
    assert row.gitlab_username == "GL.User"
    assert row.github_username is None


async def test_both_canonical_usernames_are_saved_each_in_its_own_column(
    db_session, recruiter, skills
):
    # spec 002 CA-B-07-04: no mix-up between providers
    verifier = FakeCodeHostVerifier(
        results={
            (GITHUB, "gh"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="GH-Canonical"
            ),
            (GITLAB, "gl"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="GL-Canonical"
            ),
        }
    )
    await apply_ok(
        db_session, recruiter, skills, verifier, repo_analysis_consent=True, **BOTH
    )
    [row] = await saved_applications(db_session)
    assert row.github_username == "GH-Canonical"
    assert row.gitlab_username == "GL-Canonical"


# --- token (§7) ---


async def test_create_returns_a_plain_urlsafe_256_bit_token(
    db_session, recruiter, skills
):
    # spec 002 §7: secrets.token_urlsafe(32) (43 characters)
    _, _, token = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["git"]]
    )
    assert URLSAFE_TOKEN.match(token)


async def test_only_the_sha256_hex_of_the_token_is_saved(db_session, recruiter, skills):
    # spec 002 §7 · CA-B-07-01
    _, _, token = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["git"]]
    )
    [row] = await saved_applications(db_session)
    assert row.tracking_token_hash == hashlib.sha256(token.encode()).hexdigest()


async def test_the_plain_token_is_not_saved_in_any_column(
    db_session, recruiter, skills
):
    # spec 002 §7 "solo sha256(token)", RNF-BE-05
    _, _, token = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["git"]]
    )
    [row] = await saved_applications(db_session)
    for column in Application.__table__.columns:
        assert token not in str(getattr(row, column.key)), column.key


async def test_two_applications_get_different_tokens_and_hashes(
    db_session, recruiter, skills
):
    # spec 002 §7: 256 random bits per application
    opening = await published_opening(db_session, recruiter, skills)
    tokens = []
    for email in ("uno@example.com", "dos@example.com"):
        result = await apply(
            db_session,
            str(opening.id),
            form(candidate_email=email, declared_skill_ids=[skills["git"]]),
            FakeCodeHostVerifier(),
        )
        tokens.append(unpack(result)[1])
    assert tokens[0] != tokens[1]
    rows = await saved_applications(db_session)
    assert len({row.tracking_token_hash for row in rows}) == 2


# --- skill_evidence ---


async def test_one_declared_evidence_row_is_saved_per_declared_skill(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear" · CA-F1-07-01
    declared = [skills["fastapi"], skills["redis"], skills["linux"]]
    _, application, _ = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=declared
    )
    rows = await evidence_of(db_session, application.id)
    assert len(rows) == 3
    assert {row.skill_id for row in rows} == set(declared)
    assert {row.source for row in rows} == {EvidenceSource.DECLARED}


async def test_declared_evidence_rows_have_no_repository_data(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear": "sin datos de repo"
    _, application, _ = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )
    [row] = await evidence_of(db_session, application.id)
    assert row.provider is None
    assert row.repository_full_name is None
    assert row.repository_url is None
    assert row.file_path is None
    assert row.evidence_url is None
    assert row.last_activity_at is None


async def test_application_with_account_and_declared_skills_saves_only_declared_rows(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear": accounts add no evidence until F1 runs
    _, application, _ = await apply_ok(
        db_session,
        recruiter,
        skills,
        github_username="gh",
        repo_analysis_consent=True,
        declared_skill_ids=[skills["fastapi"], skills["redis"]],
    )
    rows = await evidence_of(db_session, application.id)
    assert {row.skill_id for row in rows} == {skills["fastapi"], skills["redis"]}
    assert {row.source for row in rows} == {EvidenceSource.DECLARED}


async def test_application_with_account_and_no_skills_saves_no_evidence(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "Al crear"
    _, application, _ = await apply_ok(
        db_session, recruiter, skills, github_username="gh", repo_analysis_consent=True
    )
    assert await evidence_of(db_session, application.id) == []


async def test_evidence_rows_are_only_saved_for_the_new_application(
    db_session, recruiter, skills
):
    # spec 002 §9.1: each application owns its declared rows
    opening = await published_opening(db_session, recruiter, skills)
    first = unpack(
        await apply(
            db_session,
            str(opening.id),
            form(candidate_email="uno@example.com", declared_skill_ids=[skills["git"]]),
            FakeCodeHostVerifier(),
        )
    )[0]
    second = unpack(
        await apply(
            db_session,
            str(opening.id),
            form(
                candidate_email="dos@example.com",
                declared_skill_ids=[skills["redis"], skills["linux"]],
            ),
            FakeCodeHostVerifier(),
        )
    )[0]
    assert {r.skill_id for r in await evidence_of(db_session, first.id)} == {
        skills["git"]
    }
    assert {r.skill_id for r in await evidence_of(db_session, second.id)} == {
        skills["redis"],
        skills["linux"],
    }


# --- one transaction and the unique email race (plan §7.3 step 10) ---


class DeletesSkillVerifier(FakeCodeHostVerifier):
    """Deletes a catalog skill while the external call is in flight.

    The declared skill passed step 6 (it existed); by plan §7.3 step 10 it is gone, so the
    ``skill_evidence`` insert fails on its foreign key. Committed, like another
    request would: in the test session that is a released savepoint, so it
    survives the service's rollback.
    """

    def __init__(self, session, skill_id) -> None:
        super().__init__()
        self.session = session
        self.skill_id = skill_id

    async def verify(self, provider, username):
        await self.session.execute(delete(Skill).where(Skill.id == self.skill_id))
        await self.session.commit()
        return await super().verify(provider, username)


async def test_failing_skill_evidence_insert_does_not_save_the_application(
    db_session, recruiter, skills
):
    # spec 002 §9.1 "una sola transacción", plan §7.3 step 10. If the service
    # committed the application before the evidence, it would stay (a released
    # savepoint); one transaction means one rollback undoes both.
    # spec 002 §10.2 "cualquier otro se relanza": the FK violation is an
    # IntegrityError of another constraint, so it is not turned into a 409.
    opening = await published_opening(db_session, recruiter, skills)
    verifier = DeletesSkillVerifier(db_session, skills["redis"])
    with pytest.raises(IntegrityError) as excinfo:
        await apply(
            db_session,
            str(opening.id),
            form(
                github_username="gh",
                repo_analysis_consent=True,
                declared_skill_ids=[skills["fastapi"], skills["redis"]],
            ),
            verifier,
        )
    # The failure comes from step 10 (the evidence insert), not from elsewhere.
    constraint = excinfo.value.orig.orig.constraint_name
    assert constraint == "fk_skill_evidence_skill_id_skills"
    await db_session.rollback()  # like get_session on a failed request
    assert await count_applications(db_session) == 0
    assert await count_evidence(db_session) == 0


async def test_duplicate_tracking_token_hash_is_reraised_not_a_conflict(
    db_session, recruiter, skills, monkeypatch
):
    # spec 002 §10.2 "cualquier otro se relanza": a unique violation of
    # ``tracking_token_hash`` is also an IntegrityError but not the email one. The
    # generator is forced to repeat a token already in use.
    opening = await published_opening(db_session, recruiter, skills)
    existing = await add_application(db_session, opening.id, "otra@example.com")
    existing.tracking_token_hash = hashlib.sha256(b"repeated").hexdigest()
    await db_session.flush()
    monkeypatch.setattr("secrets.token_urlsafe", lambda nbytes=None: "repeated")
    with pytest.raises(IntegrityError):
        await apply(
            db_session,
            str(opening.id),
            form(declared_skill_ids=[skills["git"]]),
            FakeCodeHostVerifier(),
        )
    await db_session.rollback()
    assert await count_applications(db_session) == 1


class RacingVerifier(FakeCodeHostVerifier):
    """Another request saves the same email while this one calls the code host."""

    def __init__(self, session, job_opening_id, email) -> None:
        super().__init__()
        self.session = session
        self.job_opening_id = job_opening_id
        self.email = email

    async def verify(self, provider, username):
        await add_application(self.session, self.job_opening_id, self.email)
        await self.session.commit()
        return await super().verify(provider, username)


async def test_duplicate_email_appearing_after_the_check_raises_already_exists(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5 vs plan §7.3 step 10 · CA-B-07-09 (concurrent part): the step 5
    # check passes, the other request commits during the external call, and the
    # unique constraint catches ours -> 409, never an IntegrityError / 500.
    opening = await published_opening(db_session, recruiter, skills)
    verifier = RacingVerifier(db_session, opening.id, "lucia@example.com")
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(
            db_session,
            str(opening.id),
            form(
                github_username="gh",
                repo_analysis_consent=True,
                declared_skill_ids=[skills["fastapi"]],
            ),
            verifier,
        )
    await db_session.rollback()  # like get_session on a failed request
    [survivor] = await saved_applications(db_session)  # only the other request's
    assert survivor.candidate_email == "lucia@example.com"
    assert survivor.github_username is None
    assert await count_evidence(db_session) == 0


# --- nothing saved on an earlier failure (steps 2 to 8) ---


async def assert_nothing_saved(db_session, applications=0):
    assert await count_applications(db_session) == applications
    assert await count_evidence(db_session) == 0


async def test_unknown_or_draft_job_opening_saves_nothing(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 2 (404)
    draft = await draft_opening(db_session, recruiter, skills)
    for raw_id in (MISSING_ID, str(draft.id)):
        with pytest.raises(JobOpeningNotFoundException):
            await apply(
                db_session,
                raw_id,
                form(declared_skill_ids=[skills["git"]]),
                FakeCodeHostVerifier(),
            )
    await assert_nothing_saved(db_session)


async def test_closed_job_opening_saves_nothing(db_session, recruiter, skills):
    # spec 002 §10.2 step 3 (409)
    opening = await closed_opening(db_session, recruiter, skills)
    with pytest.raises(JobOpeningNotAcceptingApplicationsException):
        await apply(
            db_session,
            str(opening.id),
            form(declared_skill_ids=[skills["git"]]),
            FakeCodeHostVerifier(),
        )
    await assert_nothing_saved(db_session)


async def test_duplicate_email_saves_no_second_application_or_evidence(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5 (409): "no se guarda nada"
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(
            db_session,
            str(opening.id),
            form(declared_skill_ids=[skills["git"]]),
            FakeCodeHostVerifier(),
        )
    await assert_nothing_saved(db_session, applications=1)


async def test_missing_evidence_or_consent_or_invalid_skills_save_nothing(
    db_session, recruiter, skills
):
    # spec 002 §10.2 steps 4 and 6 (422)
    opening = await published_opening(db_session, recruiter, skills)
    cases = [
        (ApplicationRequiresEvidenceSourceException, {}),
        (RepoAnalysisConsentRequiredException, {"github_username": "gh"}),
        (InvalidDeclaredSkillsException, {"declared_skill_ids": [uuid.uuid4()]}),
    ]
    for exception_type, overrides in cases:
        with pytest.raises(exception_type):
            await apply(
                db_session, str(opening.id), form(**overrides), FakeCodeHostVerifier()
            )
    await assert_nothing_saved(db_session)


async def test_account_checks_failing_save_nothing_even_with_declared_skills(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 7 (422 and 503): declared skills are not saved either
    opening = await published_opening(db_session, recruiter, skills)
    cases = [
        (InvalidCodeHostAccountsException, NOT_FOUND),
        (CodeHostUnavailableException, UNAVAILABLE),
    ]
    for exception_type, outcome in cases:
        verifier = FakeCodeHostVerifier(results={(GITHUB, "gh"): outcome})
        with pytest.raises(exception_type):
            await apply(
                db_session,
                str(opening.id),
                form(
                    github_username="gh",
                    repo_analysis_consent=True,
                    declared_skill_ids=[skills["fastapi"]],
                ),
                verifier,
            )
    await assert_nothing_saved(db_session)


# --- privacy (§12) ---


async def test_a_successful_application_logs_no_personal_data_or_token(
    db_session, recruiter, skills, caplog
):
    # spec 002 §12, RNF-BE-29: nothing personal and no token, at any level. Only
    # the application's own loggers are inspected: ``caplog.set_level(DEBUG)`` on
    # root also enables ``sqlalchemy.engine`` INFO logging, and the fixture engine
    # is not built with ``hide_parameters`` (production logs neither).
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier(
        results={
            (GITHUB, "zq-priv-gh"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="ZQ-Canonical-GH"
            )
        }
    )
    caplog.set_level(logging.DEBUG)
    result = await apply(
        db_session,
        str(opening.id),
        form(
            candidate_name="Zq Privada Nombre",
            candidate_email="zq.privado@example.com",
            github_username="zq-priv-gh",
            repo_analysis_consent=True,
            declared_skill_ids=[skills["fastapi"]],
        ),
        verifier,
    )
    _, token = unpack(result)
    app_text = "\n".join(
        record.getMessage() + " " + str(record.args)
        for record in caplog.records
        if record.name.startswith("app")
    )
    for private in (
        token,
        hashlib.sha256(token.encode()).hexdigest(),
        "zq.privado@example.com",
        "Zq Privada Nombre",
        "zq-priv-gh",
        "ZQ-Canonical-GH",
    ):
        assert private not in app_text


# --- on_application_created hook (T-BE-02.06, spec 002 §4) ---


@pytest.fixture
def created_hook(monkeypatch, db_session):
    """Spy on ``on_application_created``; records ``(id, in_transaction)`` per call.

    ``in_transaction`` is read inside the call. After ``session.commit()`` the
    session has no transaction (the test session's savepoint is released), while
    after a flush without commit it still has one: that tells "committed" apart
    from "flushed", which a read through the same connection could not (the
    fixture's outer transaction shares the connection, so uncommitted rows are
    visible to it).
    """
    calls: list[tuple[uuid.UUID, bool]] = []

    async def spy(application_id):
        calls.append((application_id, db_session.in_transaction()))

    monkeypatch.setattr(applications_service, "on_application_created", spy)
    return calls


GH_OK = {"github_username": "gh", "repo_analysis_consent": True}
GL_OK = {"gitlab_username": "gl", "repo_analysis_consent": True}
BOTH_OK = BOTH | {"repo_analysis_consent": True}


@pytest.mark.parametrize("accounts", [GH_OK, GL_OK, BOTH_OK], ids=["gh", "gl", "both"])
async def test_on_application_created_is_called_once_with_the_id_when_there_is_an_account(
    db_session, recruiter, skills, created_hook, accounts
):
    # spec 002 §4 · CA-B-07-11
    calls = created_hook
    _, application, _ = await apply_ok(db_session, recruiter, skills, **accounts)
    assert [call[0] for call in calls] == [application.id]


async def test_on_application_created_is_not_called_without_accounts(
    db_session, recruiter, skills, created_hook
):
    # spec 002 §4 "si hay alguna cuenta" · CA-B-07-11
    calls = created_hook
    await apply_ok(db_session, recruiter, skills, declared_skill_ids=[skills["git"]])
    assert calls == []


async def test_on_application_created_is_called_after_the_commit(
    db_session, recruiter, skills, created_hook
):
    # spec 002 §4 "se llama después del commit": no open transaction in the call
    # (it would be open if the call went before the final commit).
    calls = created_hook
    await apply_ok(db_session, recruiter, skills, **GH_OK)
    [(_, in_transaction)] = calls
    assert in_transaction is False


@pytest.mark.parametrize(
    "outcome", [NOT_FOUND, UNAVAILABLE], ids=["invalid_account_422", "unavailable_503"]
)
async def test_on_application_created_is_not_called_when_the_account_check_fails(
    db_session, recruiter, skills, created_hook, outcome
):
    # spec 002 §4: only for saved applications
    calls = created_hook
    verifier = FakeCodeHostVerifier(results={(GITHUB, "gh"): outcome})
    with pytest.raises(
        (InvalidCodeHostAccountsException, CodeHostUnavailableException)
    ):
        await apply_with_accounts(
            db_session, recruiter, skills, verifier, github_username="gh"
        )
    assert calls == []


async def test_on_application_created_is_not_called_on_duplicate_email(
    db_session, recruiter, skills, created_hook
):
    # spec 002 §4 · CA-B-07-09
    calls = created_hook
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "lucia@example.com")
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(db_session, str(opening.id), form(**GH_OK), FakeCodeHostVerifier())
    assert calls == []


async def test_on_application_created_is_not_called_on_the_duplicate_email_race(
    db_session, recruiter, skills, created_hook
):
    # spec 002 §4, plan §7.3 step 10: the 409 from the unique constraint
    calls = created_hook
    opening = await published_opening(db_session, recruiter, skills)
    verifier = RacingVerifier(db_session, opening.id, "lucia@example.com")
    with pytest.raises(ApplicationAlreadyExistsException):
        await apply(db_session, str(opening.id), form(**GH_OK), verifier)
    assert calls == []


async def test_on_application_created_is_not_called_when_saving_fails(
    db_session, recruiter, skills, created_hook
):
    # spec 002 §4: the evidence insert fails (FK), nothing is saved
    calls = created_hook
    opening = await published_opening(db_session, recruiter, skills)
    verifier = DeletesSkillVerifier(db_session, skills["redis"])
    with pytest.raises(IntegrityError):
        await apply(
            db_session,
            str(opening.id),
            form(**GH_OK, declared_skill_ids=[skills["redis"]]),
            verifier,
        )
    assert calls == []


async def test_on_application_created_is_not_called_on_early_checks_failures(
    db_session, recruiter, skills, created_hook
):
    # spec 002 §4: 404 / 422 before saving
    calls = created_hook
    with pytest.raises(JobOpeningNotFoundException):
        await apply(db_session, MISSING_ID, form(**GH_OK), FakeCodeHostVerifier())
    opening = await published_opening(db_session, recruiter, skills)
    with pytest.raises(ApplicationRequiresEvidenceSourceException):
        await apply(db_session, str(opening.id), form(), FakeCodeHostVerifier())
    assert calls == []


async def test_a_failing_on_application_created_does_not_fail_the_application(
    db_session, recruiter, skills, monkeypatch
):
    # spec 002 §4 "si falla, la operación sigue siendo exitosa" · CA-B-07-12
    async def failing(application_id):
        raise RuntimeError("zq-hook-failure")

    monkeypatch.setattr(applications_service, "on_application_created", failing)
    _, application, token = await apply_ok(db_session, recruiter, skills, **GH_OK)
    assert token
    [row] = await saved_applications(db_session)
    assert row.id == application.id
    assert row.tracking_token_hash == hashlib.sha256(token.encode()).hexdigest()


async def test_a_failing_on_application_created_logs_the_id_and_traceback_without_personal_data(
    db_session, recruiter, skills, monkeypatch, caplog
):
    # spec 002 §4 "el error se registra sin datos del candidato", §12 · CA-B-07-12
    async def failing(application_id):
        raise RuntimeError("zq-hook-failure")

    monkeypatch.setattr(applications_service, "on_application_created", failing)
    opening = await published_opening(db_session, recruiter, skills)
    verifier = FakeCodeHostVerifier(
        results={
            (GITHUB, "zq-priv-gh"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="ZQ-Canonical-GH"
            ),
            (GITLAB, "zq-priv-gl"): AccountCheck(
                AccountCheckOutcome.VALID, canonical_username="ZQ-Canonical-GL"
            ),
        }
    )
    caplog.set_level(logging.DEBUG)
    result = await apply(
        db_session,
        str(opening.id),
        form(
            candidate_name="Zq Privada Nombre",
            candidate_email="zq.privado@example.com",
            github_username="zq-priv-gh",
            gitlab_username="zq-priv-gl",
            repo_analysis_consent=True,
        ),
        verifier,
    )
    application, token = unpack(result)
    records = [
        record
        for record in caplog.records
        if record.name == "app.services.applications"
        and record.levelno >= logging.ERROR
    ]
    assert len(records) == 1
    [record] = records
    assert record.exc_info is not None
    assert record.exc_info[0] is RuntimeError
    assert str(application.id) in record.getMessage() + " " + str(record.args)
    formatted = logging.Formatter().format(record)
    assert "Traceback" in formatted
    all_text = "\n".join(
        r.getMessage() + " " + str(r.args) + " " + logging.Formatter().format(r)
        for r in caplog.records
        if r.name.startswith("app")
    )
    for private in (
        token,
        hashlib.sha256(token.encode()).hexdigest(),
        "zq.privado@example.com",
        "Zq Privada Nombre",
        "zq-priv-gh",
        "zq-priv-gl",
        "ZQ-Canonical-GH",
        "ZQ-Canonical-GL",
    ):
        assert private not in all_text


async def test_a_cancelled_on_application_created_is_not_swallowed(
    db_session, recruiter, skills, monkeypatch
):
    # plan §7.3 step 11: ``except Exception`` only; cancellation must propagate
    async def cancelled(application_id):
        raise asyncio.CancelledError

    monkeypatch.setattr(applications_service, "on_application_created", cancelled)
    with pytest.raises(asyncio.CancelledError):
        await apply_ok(db_session, recruiter, skills, **GH_OK)


# --- candidate_visible_stage (T-BE-03.01): pure, no database ---


def test_candidate_visible_stage_has_exactly_three_values():
    # spec 002 §8.1 · CA-B-08-04
    assert {stage.value for stage in CandidateVisibleStage} == {
        "received",
        "in_review",
        "rejected",
    }


VISIBLE_STAGE_CASES = [
    (ApplicationStage.RECEIVED, False, "received"),
    (ApplicationStage.IN_REVIEW, False, "in_review"),
    (ApplicationStage.INTERVIEW, False, "in_review"),
    (ApplicationStage.OFFER, False, "in_review"),
    (ApplicationStage.REJECTED, False, "in_review"),
    (ApplicationStage.REJECTED, True, "rejected"),
]


def test_candidate_visible_stage_table_covers_every_application_stage():
    # spec 002 §8.1: a new stage must get a row
    assert {case[0] for case in VISIBLE_STAGE_CASES} == set(ApplicationStage)


@pytest.mark.parametrize(
    ("stage", "feedback_published", "expected"),
    VISIBLE_STAGE_CASES,
    ids=[
        "received",
        "in_review",
        "interview",
        "offer",
        "rejected_feedback_unpublished",
        "rejected_feedback_published",
    ],
)
def test_candidate_visible_stage_follows_the_section_8_1_table(
    stage, feedback_published, expected
):
    # spec 002 §8.1 · CA-B-08-04
    application = Application(
        stage=stage,
        feedback_published_at=datetime.now(UTC) if feedback_published else None,
    )

    result = applications_service.candidate_visible_stage(application)

    assert result == CandidateVisibleStage(expected)
    assert isinstance(result, CandidateVisibleStage)


# --- get_for_tracking (T-BE-03.02, plan §7.2) -------------------------------------------


async def test_get_for_tracking_returns_the_application_of_a_valid_token(
    db_session, recruiter, skills
):
    # spec 002 §7 · CA-B-08-03
    _, application, token = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )

    found = await applications_service.get_for_tracking(db_session, token)

    assert found.id == application.id
    assert found.job_opening.id == application.job_opening_id
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]


@pytest.mark.parametrize("token", [None, ""])
async def test_get_for_tracking_without_token_raises_not_found_without_querying(
    db_session, monkeypatch, token
):
    # spec 002 §7: no header or empty -> 404 without hitting the database
    async def must_not_query(session, token_hash):
        raise AssertionError("the database must not be queried")

    monkeypatch.setattr(
        applications_repository, "get_by_tracking_token_hash", must_not_query
    )
    with pytest.raises(ApplicationNotFoundException) as error:
        await applications_service.get_for_tracking(db_session, token)
    assert error.value.status_code == 404
    assert error.value.code == "application_not_found"


@pytest.mark.parametrize(
    "token",
    [
        "abc",
        "a" * 500,
        "with spaces in it",
        "100%25-not-url-safe",
        "ñandú-€-日本語",
        "nul\x00byte",
    ],
    ids=["short", "500-chars", "spaces", "percent", "non-ascii", "nul"],
)
async def test_get_for_tracking_with_any_unknown_value_raises_application_not_found(
    db_session, recruiter, skills, token
):
    # spec 002 §7: not validated by format; hashed, looked up, same 404 (H-21 of 001)
    await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )
    with pytest.raises(ApplicationNotFoundException) as error:
        await applications_service.get_for_tracking(db_session, token)
    assert error.value.status_code == 404
    assert error.value.code == "application_not_found"


async def test_get_for_tracking_looks_up_by_the_session_token_hash(
    db_session, recruiter, skills, monkeypatch
):
    # spec 002 §7, RNF-BE-05: the hash is core.security.hash_session_token(token)
    seen = []
    real = applications_repository.get_by_tracking_token_hash

    async def spy(session, token_hash):
        seen.append(token_hash)
        return await real(session, token_hash)

    monkeypatch.setattr(applications_repository, "get_by_tracking_token_hash", spy)
    _, _, token = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )
    await applications_service.get_for_tracking(db_session, token)
    assert seen == [hash_session_token(token)]


# --- logs (spec §12) -----------------------------------------------------------------


async def test_get_for_tracking_never_logs_the_token_or_its_hash(
    db_session, recruiter, skills, caplog
):
    # spec 002 §12, RNF-BE-05
    _, _, token = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )
    unknown = "unknown-" + uuid.uuid4().hex
    with caplog.at_level(logging.DEBUG, logger="app"):
        await applications_service.get_for_tracking(db_session, token)
        for bad in (unknown, "", None):
            with pytest.raises(ApplicationNotFoundException):
                await applications_service.get_for_tracking(db_session, bad)
    for secret in (token, unknown):
        assert secret not in caplog.text
        assert hash_session_token(secret) not in caplog.text


# --- listing (T-BE-04.01) ----------------------------------------------------
# spec 002 §9.2, §12; plan §7.2.

BASE = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


async def list_service(session, raw_id, *, offset=0, limit=20, stage=None):
    return await applications_service.list_for_job_opening(
        session, raw_id, offset=offset, limit=limit, stage=stage
    )


# ordering (CA-B-09-01)


async def test_list_returns_newest_first(db_session, recruiter, skills):
    # spec 002 §9.2 "created_at DESC"; CA-B-09-01
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await add_application(
            db_session,
            opening.id,
            f"c{n}@example.com",
            created_at=BASE + timedelta(hours=n),
        )
    items, total = await list_service(db_session, str(opening.id))
    assert [a.candidate_email for a in items] == [
        "c2@example.com",
        "c1@example.com",
        "c0@example.com",
    ]
    assert total == 3


async def test_list_breaks_created_at_ties_by_id_descending(
    db_session, recruiter, skills
):
    # plan §7.2: created_at DESC, id DESC
    opening = await published_opening(db_session, recruiter, skills)
    rows = [
        await add_application(
            db_session, opening.id, f"c{n}@example.com", created_at=BASE
        )
        for n in range(6)
    ]
    items, _ = await list_service(db_session, str(opening.id))
    assert [a.id for a in items] == sorted((a.id for a in rows), reverse=True)


async def test_list_tie_break_is_stable_across_pages(db_session, recruiter, skills):
    # plan §7.2: without a total order the pages would repeat or skip rows
    opening = await published_opening(db_session, recruiter, skills)
    rows = [
        await add_application(
            db_session, opening.id, f"c{n}@example.com", created_at=BASE
        )
        for n in range(5)
    ]
    expected = sorted((a.id for a in rows), reverse=True)
    first, _ = await list_service(db_session, str(opening.id), offset=0, limit=2)
    second, _ = await list_service(db_session, str(opening.id), offset=2, limit=2)
    third, _ = await list_service(db_session, str(opening.id), offset=4, limit=2)
    assert [a.id for a in [*first, *second, *third]] == expected


# --- pagination (CA-API-29) --------------------------------------------------


async def test_list_total_counts_all_matching_and_page_slices(
    db_session, recruiter, skills
):
    # CA-API-29
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(5):
        await add_application(
            db_session,
            opening.id,
            f"c{n}@example.com",
            created_at=BASE + timedelta(hours=n),
        )
    items, total = await list_service(db_session, str(opening.id), offset=1, limit=2)
    assert total == 5
    assert [a.candidate_email for a in items] == ["c3@example.com", "c2@example.com"]


async def test_list_offset_past_the_end_returns_no_items_and_same_total(
    db_session, recruiter, skills
):
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await add_application(db_session, opening.id, f"c{n}@example.com")
    items, total = await list_service(db_session, str(opening.id), offset=10, limit=5)
    assert list(items) == []
    assert total == 3


# --- stage filter (CA-B-09-02, CA-API-29) ------------------------------------


async def test_list_filters_by_stage_and_total_matches_the_filter(
    db_session, recruiter, skills
):
    # CA-B-09-02
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(
        db_session, opening.id, f"c{0}@example.com", stage=ApplicationStage.INTERVIEW
    )
    await add_application(
        db_session, opening.id, f"c{1}@example.com", stage=ApplicationStage.RECEIVED
    )
    await add_application(
        db_session, opening.id, f"c{2}@example.com", stage=ApplicationStage.INTERVIEW
    )
    await add_application(
        db_session, opening.id, f"c{3}@example.com", stage=ApplicationStage.REJECTED
    )
    items, total = await list_service(
        db_session, str(opening.id), stage=ApplicationStage.INTERVIEW
    )
    assert {a.candidate_email for a in items} == {"c0@example.com", "c2@example.com"}
    assert all(a.stage == ApplicationStage.INTERVIEW for a in items)
    assert total == 2


async def test_list_filter_by_stage_paginates_over_the_filtered_set(
    db_session, recruiter, skills
):
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(4):
        await add_application(
            db_session,
            opening.id,
            f"c{n}@example.com",
            created_at=BASE + timedelta(hours=n),
            stage=ApplicationStage.OFFER,
        )
    await add_application(
        db_session, opening.id, f"c{9}@example.com", stage=ApplicationStage.RECEIVED
    )
    items, total = await list_service(
        db_session, str(opening.id), stage=ApplicationStage.OFFER, offset=3, limit=2
    )
    assert [a.candidate_email for a in items] == ["c0@example.com"]
    assert total == 4


async def test_list_filter_by_stage_without_matches_is_empty(
    db_session, recruiter, skills
):
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id, f"c{0}@example.com")
    items, total = await list_service(
        db_session, str(opening.id), stage=ApplicationStage.OFFER
    )
    assert list(items) == []
    assert total == 0


async def test_list_without_stage_includes_every_stage_including_rejected(
    db_session, recruiter, skills
):
    # spec §9.2: the recruiter sees the real stage, rejected included
    opening = await published_opening(db_session, recruiter, skills)
    for n, stage in enumerate(ApplicationStage):
        await add_application(db_session, opening.id, f"c{n}@example.com", stage=stage)
    items, total = await list_service(db_session, str(opening.id))
    assert {a.stage for a in items} == set(ApplicationStage)
    assert total == len(ApplicationStage)


# --- scope: only the requested opening ---------------------------------------


async def test_list_excludes_applications_of_other_job_openings(
    db_session, recruiter, skills
):
    # T-BE-04.01 "solo salen postulaciones de la vacante pedida"
    mine = await published_opening(db_session, recruiter, skills)
    other = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, mine.id, f"c{0}@example.com")
    await add_application(db_session, other.id, f"c{1}@example.com")
    await add_application(db_session, other.id, f"c{2}@example.com")
    items, total = await list_service(db_session, str(mine.id))
    assert [a.candidate_email for a in items] == ["c0@example.com"]
    assert total == 1


# --- opening status (§9.2 "en cualquier estado") -----------------------------


async def test_list_works_for_a_closed_job_opening(db_session, recruiter, skills):
    # CA-B-09-06 (listar)
    opening = await closed_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id, f"c{0}@example.com")
    items, total = await list_service(db_session, str(opening.id))
    assert len(items) == 1
    assert total == 1


async def test_list_of_a_draft_job_opening_is_empty(db_session, recruiter, skills):
    # spec §9.2: "Una vacante draft responde 200 con items: []" (no error)
    opening = await create(db_session, recruiter, skills)
    items, total = await list_service(db_session, str(opening.id))
    assert list(items) == []
    assert total == 0


async def test_list_of_a_draft_job_opening_does_not_filter_by_status(
    db_session, recruiter, skills
):
    # plan §7.2: no rule by opening status (decision 22 nov); a draft cannot
    # receive applications through the API (§6.2).
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id, f"c{0}@example.com")
    items, total = await list_service(db_session, str(opening.id))
    assert [a.candidate_email for a in items] == ["c0@example.com"]
    assert total == 1


# --- 404 ---------------------------------------------------------------------


async def test_list_for_a_nonexistent_job_opening_raises_not_found(db_session):
    # spec §9.2
    with pytest.raises(JobOpeningNotFoundException):
        await list_service(db_session, MISSING_ID)


@pytest.mark.parametrize("raw_id", ["not-a-uuid", "123", "", "' OR 1=1 --"])
async def test_list_for_a_non_uuid_job_opening_id_raises_not_found(db_session, raw_id):
    with pytest.raises(JobOpeningNotFoundException):
        await list_service(db_session, raw_id)


async def test_list_runs_three_queries(db_session, recruiter, skills):
    # plan §7.2: existence check + COUNT + page
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await add_application(db_session, opening.id, f"c{n}@example.com")
    with count_statements(db_session) as statements:
        await list_service(db_session, str(opening.id))
    assert len(statements) == 3


# --- get_for_recruiter (T-BE-04.03, plan §7.2) ----------------------------------------


async def test_get_for_recruiter_returns_the_application_by_id(
    db_session, recruiter, skills
):
    # spec 002 §9.2 · RF-B-09
    _, application, _ = await apply_ok(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )

    found = await applications_service.get_for_recruiter(
        db_session, str(application.id)
    )

    assert found.id == application.id
    assert found.job_opening.id == application.job_opening_id
    assert found.candidate_email == "lucia@example.com"
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]


async def test_get_for_recruiter_with_a_nonexistent_id_raises_not_found(db_session):
    # spec 002 §10.5
    with pytest.raises(ApplicationNotFoundException):
        await applications_service.get_for_recruiter(db_session, MISSING_ID)


@pytest.mark.parametrize("raw_id", ["not-a-uuid", "123", "", "' OR 1=1 --"])
async def test_get_for_recruiter_with_a_non_uuid_id_raises_not_found(
    db_session, raw_id
):
    # spec 002 §10.5
    with pytest.raises(ApplicationNotFoundException):
        await applications_service.get_for_recruiter(db_session, raw_id)


async def test_get_for_recruiter_with_a_non_uuid_id_does_not_query(
    db_session, monkeypatch
):
    # same as 001's _parse_id: a malformed id never reaches the database
    async def must_not_query(*args, **kwargs):
        raise AssertionError("the repository must not be called")

    monkeypatch.setattr(applications_repository, "get", must_not_query)
    with pytest.raises(ApplicationNotFoundException):
        await applications_service.get_for_recruiter(db_session, "not-a-uuid")
