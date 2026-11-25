"""The fit cache is written when an application is created (T-BE-02.02):
spec 004 §7.1 (demo example), §7.2 (first row of the callers table), §8.3, §9,
§16, plan P-06..P-08; CA-F3-01-05; spec 002 §4, §10.2, §12, RNF-BE-10.

Demo opening: FastAPI and PostgreSQL required, Docker preferred (max 7).
Everything is read back from a fresh session of ``committed_session_factory``,
so a missing commit, or a cache only living in the request session, shows up.
The only double is ``fit_scores.recompute_fit`` (patched through its module
where a test needs it to fail); the verifier is the usual fake.
"""

import asyncio
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.api.dependencies import get_code_host_verifier
from app.main import app
from app.models import Application, Skill, SkillEvidence
from app.models.enums import AnalysisStatus
from app.schemas.applications import ApplicationCreate
from app.services import applications as applications_service
from app.services import fit_scores
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import (
    EMAIL,
    NAME,
    body,
    count_statements,
    logged,
    published_opening,
    race,
)

CANDIDATE_SECRETS = ("lucía", "lucia", "gómez", "gomez", "example.com", "octocat")
SERVICE_FORM = {
    "candidate_name": NAME,
    "candidate_email": "lucia@example.com",
    "preferred_language": "es",
}


@pytest.fixture
def fake_verifier():
    fake = FakeCodeHostVerifier()
    app.dependency_overrides[get_code_host_verifier] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)


@pytest.fixture
async def slugs(committed_opening, committed_session_factory) -> dict[str, str]:
    async with committed_session_factory() as session:
        return {s.slug: str(s.id) for s in (await session.scalars(select(Skill)))}


async def stored_applications(factory) -> list[Application]:
    async with factory() as session:
        return list((await session.scalars(select(Application))).all())


async def post(client, opening, **overrides):
    return await client.post(opening["url"], json=body(**overrides))


def decimal(value) -> Decimal:
    return Decimal(str(value))


# --- CA-F3-01-05 through the API ----------------------------------------------------


async def test_api_candidate_b_declaring_the_three_skills_gets_25_and_does_not_cover(
    committed_client,
    committed_session_factory,
    committed_opening,
    fake_verifier,
    slugs,
):
    # spec 004 §7.1 (candidate B) · CA-F3-01-05
    response = await post(
        committed_client,
        committed_opening,
        github_username=None,
        repo_analysis_consent=False,
        declared_skill_ids=[slugs["fastapi"], slugs["postgresql"], slugs["docker"]],
    )
    assert response.status_code == 201, response.text
    [saved] = await stored_applications(committed_session_factory)
    assert saved.fit_score == Decimal("25.00")
    assert saved.covers_all_required_skills is False


async def test_api_no_declared_skills_with_github_account_gets_0_and_does_not_cover(
    committed_client,
    committed_session_factory,
    committed_opening,
    fake_verifier,
):
    # spec 004 §7.1 (candidate D) · CA-F3-01-05: 0.00 is a stored score, not NULL
    response = await post(committed_client, committed_opening)
    assert response.status_code == 201, response.text
    [saved] = await stored_applications(committed_session_factory)
    assert saved.fit_score is not None
    assert saved.fit_score == Decimal("0.00")
    assert saved.covers_all_required_skills is False


async def test_api_fit_computed_at_equals_created_at(
    committed_client, committed_session_factory, committed_opening, fake_verifier
):
    # spec 004 §7.2, plan P-08 · CA-F3-01-05 (exact equality, microseconds included)
    response = await post(committed_client, committed_opening)
    assert response.status_code == 201, response.text
    [saved] = await stored_applications(committed_session_factory)
    assert isinstance(saved.created_at, datetime)
    assert saved.fit_computed_at == saved.created_at


async def test_api_declared_only_required_skills_score_but_do_not_cover(
    committed_client,
    committed_session_factory,
    committed_opening,
    fake_verifier,
    slugs,
):
    # spec 004 §7.1 (Q-01): declared = 0.25 and never covers: (0.75 + 0.75) / 7
    response = await post(
        committed_client,
        committed_opening,
        github_username=None,
        repo_analysis_consent=False,
        declared_skill_ids=[slugs["fastapi"], slugs["postgresql"]],
    )
    assert response.status_code == 201, response.text
    [saved] = await stored_applications(committed_session_factory)
    assert saved.fit_score == Decimal("21.43")
    assert saved.covers_all_required_skills is False


async def test_api_declared_skill_the_opening_does_not_ask_for_scores_zero(
    committed_client,
    committed_session_factory,
    committed_opening,
    fake_verifier,
    slugs,
):
    # spec 004 §7.1 (unrequested evidence is ignored) · CA-F3-01-04
    response = await post(
        committed_client,
        committed_opening,
        github_username=None,
        repo_analysis_consent=False,
        declared_skill_ids=[slugs["python"]],
    )
    assert response.status_code == 201, response.text
    [saved] = await stored_applications(committed_session_factory)
    assert saved.fit_score == Decimal("0.00")
    assert saved.fit_computed_at == saved.created_at


# --- provisional score with a GitHub account ----------------------------------------


async def test_api_github_account_stores_the_provisional_score_and_stays_pending(
    committed_client,
    committed_session_factory,
    committed_opening,
    fake_verifier,
    slugs,
):
    # spec 004 §7.2 (first row) · spec 003 §6.1: declared only, analysis pending
    response = await post(
        committed_client,
        committed_opening,
        declared_skill_ids=[slugs["fastapi"], slugs["postgresql"], slugs["docker"]],
    )
    assert response.status_code == 201, response.text
    [saved] = await stored_applications(committed_session_factory)
    assert saved.github_username == "octocat"
    assert saved.analysis_status == AnalysisStatus.PENDING
    assert saved.fit_score == Decimal("25.00")
    assert saved.covers_all_required_skills is False
    assert saved.fit_computed_at == saved.created_at
    assert saved.analysis_finished_at is None


# --- same behaviour through the service ---------------------------------------------


async def test_service_create_persists_the_cache_with_the_application(
    committed_session_factory, committed_opening, slugs
):
    # spec 004 §7.2 · CA-F3-01-05: committed together with the application
    raw_id = committed_opening["url"].split("/")[3]
    data = ApplicationCreate.model_validate(
        SERVICE_FORM
        | {
            "declared_skill_ids": [
                slugs["fastapi"],
                slugs["postgresql"],
                slugs["docker"],
            ]
        }
    )
    async with committed_session_factory() as session:
        created = await applications_service.create(
            session, raw_id, data, FakeCodeHostVerifier()
        )
        application_id = created.application.id
    async with committed_session_factory() as fresh:
        saved = await fresh.get(Application, application_id)
        assert saved.fit_score == Decimal("25.00")
        assert saved.covers_all_required_skills is False
        assert saved.fit_computed_at == saved.created_at
        assert saved.analysis_status == AnalysisStatus.NOT_APPLICABLE


async def test_service_create_calls_recompute_fit_with_created_at_as_now(
    committed_session_factory, committed_opening, slugs, monkeypatch
):
    # plan P-08: now = application.created_at, application id from the flush
    real = fit_scores.recompute_fit
    calls = []

    async def spy(session, application_id, *, now):
        application = await session.get(Application, application_id)
        calls.append((application_id, now, application.created_at))
        await real(session, application_id, now=now)

    monkeypatch.setattr(fit_scores, "recompute_fit", spy)
    raw_id = committed_opening["url"].split("/")[3]
    data = ApplicationCreate.model_validate(
        SERVICE_FORM | {"declared_skill_ids": [slugs["fastapi"]]}
    )
    async with committed_session_factory() as session:
        created = await applications_service.create(
            session, raw_id, data, FakeCodeHostVerifier()
        )
    [(application_id, now, created_at)] = calls
    assert application_id == created.application.id
    assert now == created_at
    assert now is not None


# --- same transaction: a failing recompute leaves nothing ---------------------------


class Boom(RuntimeError):
    pass


def failing_recompute(monkeypatch, calls=None):
    async def boom(session, application_id, *, now):
        if calls is not None:
            calls.append(application_id)
        raise Boom("recompute failed")

    monkeypatch.setattr(fit_scores, "recompute_fit", boom)


async def test_service_recompute_failure_creates_no_application_and_no_hook(
    committed_session_factory, committed_opening, slugs, monkeypatch
):
    # spec 004 §7.2 (same transaction), spec 002 §4 (hook only after commit)
    calls, hooks = [], []

    async def hook(application_id):
        hooks.append(application_id)

    failing_recompute(monkeypatch, calls)
    monkeypatch.setattr(applications_service, "on_application_created", hook)
    raw_id = committed_opening["url"].split("/")[3]
    data = ApplicationCreate.model_validate(
        SERVICE_FORM
        | {
            "github_username": "octocat",
            "repo_analysis_consent": True,
            "declared_skill_ids": [slugs["fastapi"]],
        }
    )
    with pytest.raises(Boom):
        async with committed_session_factory() as session:
            await applications_service.create(
                session, raw_id, data, FakeCodeHostVerifier()
            )
    assert len(calls) == 1
    assert hooks == []
    assert await stored_applications(committed_session_factory) == []
    async with committed_session_factory() as fresh:
        # the declared evidence row of the rolled back application is gone too
        assert await fresh.scalar(select(func.count(SkillEvidence.id))) == 0


async def test_api_recompute_failure_answers_500_saves_nothing_and_logs_no_candidate_data(
    committed_client,
    committed_session_factory,
    committed_opening,
    fake_verifier,
    slugs,
    monkeypatch,
    debug_logging,
    caplog,
):
    # spec 004 §7.2, §9; spec 002 §12 (RNF-BE-29): global handler, no personal data
    hooks = []

    async def hook(application_id):
        hooks.append(application_id)

    failing_recompute(monkeypatch)
    monkeypatch.setattr(applications_service, "on_application_created", hook)
    caplog.clear()
    response = await post(
        committed_client,
        committed_opening,
        declared_skill_ids=[slugs["fastapi"]],
    )
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    for secret in CANDIDATE_SECRETS:
        assert secret not in response.text.lower()
    assert hooks == []
    assert await stored_applications(committed_session_factory) == []
    # the capture works (statements of the request are there) and stays clean
    assert any(r.name.startswith("sqlalchemy") for r in caplog.records)
    text = logged(caplog)
    for secret in CANDIDATE_SECRETS:
        assert secret not in text, f"{secret!r} reached the logs"


# --- IntegrityError path ------------------------------------------------------------


async def test_duplicate_email_still_answers_409_and_no_half_written_cache(
    committed_client,
    committed_session_factory,
    committed_opening,
    fake_verifier,
    slugs,
    monkeypatch,
):
    # spec 002 §10.2 step 5 · spec 004 §7.2: the pre-check 409 never reaches recompute
    first = await post(
        committed_client, committed_opening, declared_skill_ids=[slugs["fastapi"]]
    )
    assert first.status_code == 201, first.text
    calls = []
    real = fit_scores.recompute_fit

    async def spy(session, application_id, *, now):
        calls.append(application_id)
        await real(session, application_id, now=now)

    monkeypatch.setattr(fit_scores, "recompute_fit", spy)
    second = await post(
        committed_client,
        committed_opening,
        candidate_email=EMAIL.upper(),
        declared_skill_ids=[slugs["docker"]],
    )
    assert second.status_code == 409
    assert second.json()["code"] == "application_already_exists"
    assert calls == []
    [saved] = await stored_applications(committed_session_factory)
    assert saved.fit_score == Decimal("10.71")  # untouched: FastAPI declared only


async def test_simultaneous_same_email_gives_201_and_409_and_only_the_winner_has_cache(
    committed_client,
    committed_session_factory,
    committed_opening,
    slugs,
    debug_logging,
    caplog,
):
    # spec 002 §10.2 (unique constraint is the last barrier) · spec 004 §7.2, §9:
    # the loser's IntegrityError is raised at the flush, before recompute, and the
    # winner's cache is complete. Same barrier technique as the 002 race test.
    fake = FakeCodeHostVerifier(barrier=asyncio.Barrier(2), timeout_seconds=10)
    app.dependency_overrides[get_code_host_verifier] = lambda: fake
    try:
        caplog.clear()
        responses = await race(
            *[
                committed_client.post(
                    committed_opening["url"],
                    json=body(declared_skill_ids=[slugs["fastapi"]]),
                )
                for _ in range(2)
            ]
        )
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)
    assert sorted(r.status_code for r in responses) == [201, 409], [
        r.text for r in responses
    ]
    loser = next(r for r in responses if r.status_code == 409)
    assert loser.json()["code"] == "application_already_exists"
    assert len(fake.calls) == 2
    [saved] = await stored_applications(committed_session_factory)
    assert saved.fit_score == Decimal("10.71")
    assert saved.fit_computed_at == saved.created_at
    text = logged(caplog)
    for secret in ("lucia", "example.com", "detail", "key ("):
        assert secret not in text, f"{secret!r} reached the logs"


# --- spec 004 §8.3: tracking does not change -----------------------------------------


async def test_tracking_response_has_no_fit_fields(
    committed_client, committed_opening, fake_verifier, slugs
):
    # spec 004 §8.3 (RF-B-08, CA-B-08-02)
    created = await post(
        committed_client,
        committed_opening,
        declared_skill_ids=[slugs["fastapi"]],
    )
    assert created.status_code == 201, created.text
    tracking = await committed_client.get(
        "/v1/applications/tracking",
        headers={"X-Tracking-Token": created.json()["tracking_token"]},
    )
    assert tracking.status_code == 200, tracking.text
    assert set(tracking.json()) == {
        "job_opening",
        "applied_at",
        "stage",
        "declared_skills",
        # spec 003 §11.2
        "analysis_status",
        "analysis_error",
        "verified_profile",
        "ownership_challenge_code",
        "feedback",  # spec 005 RF-F6-04.10
    }
    assert "fit" not in tracking.text.lower()
    assert "covers" not in tracking.text.lower()


# --- statement budget (RNF-BE-10, spec 004 §16, plan risk 2) -------------------------


async def test_create_issues_exactly_two_more_selects_than_without_recompute(
    db_session, recruiter, skills, monkeypatch
):
    # plan 004 riesgo 2 / P-07: requirements + evidence, nothing else
    opening = await published_opening(db_session, recruiter, skills)

    def selects(statements):
        return [s for s in statements if s.lstrip().upper().startswith("SELECT")]

    async def run_create(email):
        data = ApplicationCreate.model_validate(
            SERVICE_FORM
            | {"candidate_email": email, "declared_skill_ids": [skills["fastapi"]]}
        )
        with count_statements(db_session) as statements:
            await applications_service.create(
                db_session, str(opening.id), data, FakeCodeHostVerifier()
            )
        return selects(statements)

    async def no_op(session, application_id, *, now):
        return None

    with monkeypatch.context() as patch:
        patch.setattr(fit_scores, "recompute_fit", no_op)
        baseline = await run_create("baseline@example.com")
    with_recompute = await run_create("real@example.com")
    extra = [s for s in with_recompute if s not in baseline]
    assert len(with_recompute) == len(baseline) + 2, with_recompute
    assert sum("job_opening_requirements" in s for s in extra) == 1, extra
    assert sum("skill_evidence" in s for s in extra) == 1, extra
