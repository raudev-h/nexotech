"""Simultaneous stage changes and rejections (T-BE-06.03, spec 002 §8 H-02).

Real commits and one connection per request (``committed_client``). ``/stage`` and
``/reject`` read the row with ``SELECT ... FOR UPDATE``: the second request waits,
sees the new stage and gets 409. Nothing forces the interleaving (plan §11), so
each scenario is repeated on fresh applications to make a missing lock show up.
"""

import asyncio
import uuid

import pytest
from sqlalchemy import select

from app.models import Application, Recruiter, Skill
from app.models.enums import ApplicationStage
from app.seed.loader import load_catalog, seed_catalog
from tests.helpers import add_application, published_opening

GATHER_TIMEOUT_SECONDS = 20  # a failure becomes an error, never a hang
ITERATIONS = 8
BASE = "/v1/recruiter/applications"


async def seed_applications(factory, stage: ApplicationStage, count: int) -> list[str]:
    async with factory() as session:
        recruiter = (await session.scalars(select(Recruiter))).one()
        await seed_catalog(session, load_catalog())
        slugs = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        opening = await published_opening(session, recruiter, slugs)
        ids = []
        for i in range(count):
            application = await add_application(
                session, opening.id, f"cand{i}@example.com", stage=stage
            )
            ids.append(str(application.id))
        await session.commit()
        return ids


async def race(*calls):
    return await asyncio.wait_for(
        asyncio.gather(*calls), timeout=GATHER_TIMEOUT_SECONDS
    )


async def stored(factory, application_id: str) -> Application:
    async with factory() as session:
        return await session.get(Application, uuid.UUID(application_id))


def stage_call(client, headers, application_id, target):
    return client.post(
        f"{BASE}/{application_id}/stage", json={"stage": target}, headers=headers
    )


def reject_call(client, headers, application_id):
    return client.post(
        f"{BASE}/{application_id}/reject",
        json={"reasons": ["other"], "internal_note": "nota"},
        headers=headers,
    )


def assert_no_500(responses):
    assert all(r.status_code < 500 for r in responses), [r.text for r in responses]


@pytest.mark.parametrize(
    ("origin", "target"),
    [
        (ApplicationStage.RECEIVED, "interview"),
        (ApplicationStage.RECEIVED, "in_review"),
        (ApplicationStage.IN_REVIEW, "offer"),
    ],
)
async def test_two_simultaneous_stage_changes_to_same_stage_give_200_and_409(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    origin,
    target,
):
    # spec 002 §8 H-02 · CA-B-09-05
    ids = await seed_applications(committed_session_factory, origin, ITERATIONS)
    for application_id in ids:
        responses = await race(
            stage_call(
                committed_client, committed_auth_headers, application_id, target
            ),
            stage_call(
                committed_client, committed_auth_headers, application_id, target
            ),
        )

        assert sorted(r.status_code for r in responses) == [200, 409], [
            r.text for r in responses
        ]
        loser = next(r for r in responses if r.status_code == 409)
        assert loser.json()["code"] == "invalid_stage_transition"
        assert (await stored(committed_session_factory, application_id)).stage == target


async def test_two_simultaneous_rejections_give_200_and_409(
    committed_client, committed_auth_headers, committed_session_factory
):
    # spec 002 §8 H-02 (reject also reads FOR UPDATE)
    ids = await seed_applications(
        committed_session_factory, ApplicationStage.IN_REVIEW, ITERATIONS
    )
    for application_id in ids:
        responses = await race(
            reject_call(committed_client, committed_auth_headers, application_id),
            reject_call(committed_client, committed_auth_headers, application_id),
        )

        assert sorted(r.status_code for r in responses) == [200, 409], [
            r.text for r in responses
        ]
        loser = next(r for r in responses if r.status_code == 409)
        assert loser.json()["code"] == "invalid_stage_transition"
        row = await stored(committed_session_factory, application_id)
        assert row.stage == ApplicationStage.REJECTED
        assert row.rejection_reasons == ["other"]


async def test_simultaneous_reject_and_stage_never_give_500_and_row_is_coherent(
    committed_client, committed_auth_headers, committed_session_factory
):
    # spec 002 §8 H-02: /reject first -> 200+409 (rejected); /stage first -> 200+200.
    ids = await seed_applications(
        committed_session_factory, ApplicationStage.RECEIVED, ITERATIONS
    )
    for application_id in ids:
        stage_response, reject_response = await race(
            stage_call(
                committed_client, committed_auth_headers, application_id, "interview"
            ),
            reject_call(committed_client, committed_auth_headers, application_id),
        )

        assert_no_500([stage_response, reject_response])
        assert reject_response.status_code == 200, reject_response.text
        assert stage_response.status_code in (200, 409), stage_response.text
        row = await stored(committed_session_factory, application_id)
        # The CHECK ties `rejected` to having reasons; reject always runs last
        # or wins, so the final row is rejected with reasons either way.
        assert row.stage == ApplicationStage.REJECTED
        assert row.rejection_reasons == ["other"]
        if stage_response.status_code == 409:
            assert stage_response.json()["code"] == "invalid_stage_transition"
