"""Logs without candidate data across spec 004 (T-BE-06.02).

spec 004 §9, CA-API-46, RNF-BE-29, plan 004 §8: creating an application, saving
an analysis, a failing ``recompute_fit`` and the recompute command (with an
opening that fails) leave no names, emails, usernames or evidence URLs in the
logs, SQL statements and their parameters included (``debug_logging``).

Already covered elsewhere and not repeated here: ``recompute_fit`` alone
(``test_recompute_fit.py``), the failing create (``test_fit_on_create.py``) and
the command's normal run at DEBUG (``test_recompute_fit_scores.py``). What those
lack, and this module adds: the success paths of create and of the save with SQL
parameters visible, the failing save and the failing opening under
``debug_logging``, and a failure message that itself carries candidate data.

``debug_logging`` goes first in each signature so the engines of the committed
fixtures are built after the SQLAlchemy loggers were lifted.
"""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.api.dependencies import get_code_host_verifier
from app.main import app
from app.models import Skill
from app.scripts import recompute_fit_scores as command
from app.seed.loader import load_catalog, seed_catalog
from app.services import fit_scores
from app.services import recruiters as recruiters_service
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import (
    USERNAME,
    HookedReader,
    add_application,
    api_reader,
    body,
    detected,
    logged,
    published_opening,
    run,
)

pytestmark = pytest.mark.usefixtures("clean_analysis_settings")

CANDIDATE_SECRETS = (
    "lucía",
    "lucia",
    "gómez",
    "gomez",
    "example.com",
    "octocat",
    USERNAME,
    "zq-owner",
    "zq-secret-repo",
    "requirements.txt",
    "github.com",
)
LEAKY_MESSAGE = "failed for Lucía Gómez <lucia@example.com> octocat https://github.com/zq-owner/zq-secret-repo"


@pytest.fixture(autouse=True)
def thresholds_env(monkeypatch, clean_analysis_settings):
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "2")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "12")


def assert_clean(caplog, *, ids=()):
    assert any(r.name.startswith("sqlalchemy") for r in caplog.records)  # DEBUG ran
    text = logged(caplog)
    for identifier in ids:
        assert str(identifier) in text, identifier
    for secret in CANDIDATE_SECRETS:
        assert secret.lower() not in text, f"{secret!r} reached the logs"


# --- create ---------------------------------------------------------------------


async def test_successful_create_with_account_and_skills_logs_no_candidate_data(
    debug_logging, caplog, committed_client, committed_opening
):
    # spec 004 §7.2, §9, CA-API-46: the cache is written in the create transaction
    verifier = FakeCodeHostVerifier()
    app.dependency_overrides[get_code_host_verifier] = lambda: verifier
    try:
        caplog.clear()
        response = await committed_client.post(
            committed_opening["url"],
            json=body(declared_skill_ids=[committed_opening["skill_id"]]),
        )
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)
    assert response.status_code == 201, response.text
    assert_clean(caplog)


# --- save of an analysis ----------------------------------------------------------


@pytest.mark.parametrize("scenario", ["completed", "failed"])
async def test_saving_an_analysis_with_the_recompute_logs_no_candidate_data(
    debug_logging, caplog, claimed_application, scenario
):
    # spec 004 §9, CA-API-46: save + real recompute, SQL parameters visible
    reader = (
        api_reader()
        if scenario == "completed"
        else HookedReader(responses={("list_repositories", USERNAME): []})
    )
    caplog.clear()
    await run(claimed_application, reader)
    assert_clean(caplog, ids=[claimed_application["id"]])


# --- recompute command ---------------------------------------------------------------


async def test_command_with_a_failing_opening_logs_no_candidate_data_at_debug(
    debug_logging, caplog, committed_session_factory, monkeypatch
):
    # spec 004 §7.4, CA-F3-01-10, CA-API-46: the failing opening is logged with its
    # id only, the others are recomputed, SQL parameters visible
    async with committed_session_factory() as session:
        recruiter = await recruiters_service.create_or_update(
            session, email="ana@example.com", full_name="Ana", password="pw-123456789"
        )
        await seed_catalog(session, load_catalog())
        skills = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        openings = []
        for _ in range(2):
            opening = await published_opening(session, recruiter, skills)
            candidate = await add_application(
                session,
                opening.id,
                f"cand{len(openings)}@example.com",
                github_username=USERNAME,
                declared_skill_ids=[skills["fastapi"]],
            )
            row = detected(
                candidate.id, skills["fastapi"], repo="zq-owner/zq-secret-repo"
            )
            row.last_activity_at = datetime.now(UTC) - timedelta(days=30)
            session.add(row)
            openings.append(opening.id)
        await session.commit()
    bad_id = openings[0]
    real = fit_scores.recompute_job_opening

    async def flaky(session, job_opening_id, *, now):
        count = await real(session, job_opening_id, now=now)
        if job_opening_id == bad_id:
            raise RuntimeError(LEAKY_MESSAGE)
        return count

    monkeypatch.setattr(fit_scores, "recompute_job_opening", flaky)
    caplog.clear()

    summary = await command.recompute_all(committed_session_factory)

    assert list(summary.failed_openings) == [bad_id]
    assert summary.recomputed_openings == 1
    assert_clean(caplog, ids=[bad_id])


@pytest.mark.parametrize("exception", [RuntimeError, ValueError])
async def test_failing_recompute_in_the_save_logs_id_type_and_stack_without_message(
    debug_logging, caplog, claimed_application, monkeypatch, exception
):
    # spec 004 §9, CA-F3-01-12, CA-API-46, plan 004 §8: the save logs the
    # application id, the exception type and the stack lines, never the message
    async def failing(session, application_id, *, now):
        raise exception(LEAKY_MESSAGE)

    monkeypatch.setattr(fit_scores, "recompute_fit", failing)
    caplog.clear()

    await run(claimed_application, api_reader())  # must not raise

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    message = errors[0].getMessage()
    assert str(claimed_application["id"]) in message
    assert exception.__name__ in message
    assert errors[0].exc_info is None
    assert errors[0].exc_text is None
    assert ".py" in message and "line " in message  # stack lines are kept
    assert_clean(caplog, ids=[claimed_application["id"]])
