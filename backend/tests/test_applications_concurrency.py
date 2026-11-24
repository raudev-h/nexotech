"""Concurrent applications with the same email (T-BE-06.02, spec 002 §10.2).

Real commits and one connection per request (``committed_client``). A
``asyncio.Barrier(2)`` inside the verifier double holds both requests after the
step-5 email check and before the insert, so the unique constraint is the only
barrier left.
"""

import asyncio
from collections.abc import Iterator

import pytest
from sqlalchemy import func, select

from app.api.dependencies import get_code_host_verifier
from app.main import app
from app.models import Application, SkillEvidence
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import logged, race


@pytest.fixture
def barrier_verifier() -> Iterator[FakeCodeHostVerifier]:
    fake = FakeCodeHostVerifier(
        barrier=asyncio.Barrier(2),
        # The barrier wait runs inside the service timeout: keep it above the
        # fake's 1.5 s default (flaky on slow runners) and below the gather one.
        timeout_seconds=10,
    )
    app.dependency_overrides[get_code_host_verifier] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)


def form(email: str, skill_id: str) -> dict:
    return {
        "candidate_name": "Lucía Gómez",
        "candidate_email": email,
        "preferred_language": "es",
        "github_username": "octocat",
        "repo_analysis_consent": True,
        "declared_skill_ids": [skill_id],
    }


def post_all(client, url, bodies):
    return [client.post(url, json=body) for body in bodies]


async def assert_one_winner(responses, factory, verifier):
    statuses = sorted(r.status_code for r in responses)
    assert statuses == [201, 409], [r.text for r in responses]
    loser = next(r for r in responses if r.status_code == 409)
    assert loser.json()["code"] == "application_already_exists"
    # Both really crossed the email check and reached the verifier together.
    assert len(verifier.calls) == 2
    async with factory() as session:
        assert (await session.scalar(select(func.count(Application.id)))) == 1
        application = (await session.scalars(select(Application))).one()
        evidence = (await session.scalars(select(SkillEvidence))).all()
        assert [e.application_id for e in evidence] == [application.id]


@pytest.mark.parametrize(
    "second_email",
    ["lucia@example.com", "LUCIA@EXAMPLE.COM", "  Lucia@Example.com  "],
    ids=["same", "other-case", "padded-and-case"],
)
async def test_two_simultaneous_applications_with_same_email_give_201_and_409(
    committed_client,
    committed_session_factory,
    barrier_verifier,
    committed_opening,
    second_email,
):
    # spec 002 §10.2 · CA-B-07-09 (email normalized by the schema: strip + lower)
    responses = await race(
        *post_all(
            committed_client,
            committed_opening["url"],
            [
                form("lucia@example.com", committed_opening["skill_id"]),
                form(second_email, committed_opening["skill_id"]),
            ],
        )
    )

    await assert_one_winner(responses, committed_session_factory, barrier_verifier)


async def test_losing_simultaneous_application_does_not_log_email_or_db_detail(
    committed_client,
    committed_session_factory,
    barrier_verifier,
    committed_opening,
    debug_logging,
    caplog,
):
    # spec 002 §12 · RNF-BE-29 / CA-API-34: the Postgres DETAIL carries the email.
    # Today the IntegrityError -> 409 branch logs nothing of its own (service,
    # "Not logged"); this guards that no new log there, nor the SQLAlchemy one
    # (built from args[0]; _strip_error_detail in app/db/session.py clears
    # `detail`), lets the email or the DETAIL through.
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    responses = await race(
        *post_all(
            committed_client,
            committed_opening["url"],
            [form("lucia@example.com", committed_opening["skill_id"])] * 2,
        )
    )

    await assert_one_winner(responses, committed_session_factory, barrier_verifier)
    # The capture really works: the SQLAlchemy statements of the race are there.
    assert any(r.name.startswith("sqlalchemy") for r in caplog.records)
    text = logged(caplog)
    for secret in ("lucia", "example.com", "detail", "key ("):
        assert secret not in text, f"{secret!r} reached the logs"
