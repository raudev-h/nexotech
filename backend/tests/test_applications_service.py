"""Applications service: checks before persistence (T-BE-02.02 to T-BE-02.04).

Spec 002-postulaciones §10.2 steps 2 to 8: job opening, evidence source,
duplicate email, declared skills and the external account check with a common
deadline (§6.4, §6.5). Service-level tests, without HTTP. Persistence (later
steps) is out of scope: no test here depends on it.
"""

import asyncio
import logging
import time
import uuid

import pytest
from sqlalchemy import func, select

from app.core.exceptions import (
    ApplicationAlreadyExistsException,
    ApplicationRequiresEvidenceSourceException,
    CodeHostUnavailableException,
    InvalidCodeHostAccountsException,
    InvalidDeclaredSkillsException,
    JobOpeningNotAcceptingApplicationsException,
    JobOpeningNotFoundException,
    RepoAnalysisConsentRequiredException,
)
from app.core.ports import AccountCheck, AccountCheckOutcome
from app.models import Application
from app.models.enums import CodeHostingProvider
from app.repositories import skills as skills_repository
from app.schemas.applications import ApplicationCreate
from app.services import applications as applications_service
from app.services import job_openings as job_openings_service
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import add_application, create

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
    # spec 002 §10.2 step 7 / plan §7.3 (P-05): no DB transaction held open during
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
