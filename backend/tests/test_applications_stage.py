"""Stage change in the applications service (T-BE-05.01, CA-API-33).

Spec 002 §8 (stages, H-02), §10.5 (order: body -> application with FOR UPDATE ->
transition), §14 RF-B-09. Service-level tests, without HTTP.
"""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.core.exceptions import (
    ApplicationNotFoundException,
    InvalidStageTransitionException,
)
from app.models import Application
from app.models.enums import ApplicationStage as Stage
from app.services import applications as applications_service
from tests.helpers import (
    add_application,
    closed_opening,
    count_statements,
    published_opening,
)

MISSING_ID = "00000000-0000-4000-8000-000000000000"
ORDER = [Stage.RECEIVED, Stage.IN_REVIEW, Stage.INTERVIEW, Stage.OFFER]
TARGETS = ORDER[1:]  # /stage never targets received or rejected (spec §8)

FORWARD = [(current, new) for i, current in enumerate(ORDER) for new in ORDER[i + 1 :]]
NOT_FORWARD = [
    (current, new)
    for i, current in enumerate(ORDER)
    for new in ORDER[: i + 1]
    if new in TARGETS
]
FROM_REJECTED = [(Stage.REJECTED, new) for new in TARGETS]


def ids(pairs):
    return [f"{a.value}->{b.value}" for a, b in pairs]


async def stored_stage(db_session, application_id) -> Stage:
    result = await db_session.execute(
        select(Application.stage).where(Application.id == application_id)
    )
    return result.scalar_one()


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


@pytest.mark.parametrize(("current", "new"), FORWARD, ids=ids(FORWARD))
async def test_change_stage_moves_forward_including_skipping_stages(
    db_session, opening, current, new
):
    # spec 002 §8 · CA-B-09-03 (received->offer and the other skips are allowed)
    application = await add_application(db_session, opening.id, stage=current)
    application_id = application.id

    result = await applications_service.change_stage(
        db_session, str(application_id), new
    )

    assert result.id == application_id
    assert result.stage == new
    assert await stored_stage(db_session, application_id) == new


async def test_change_stage_returns_the_detail_with_its_relations(
    db_session, opening, skills
):
    # plan §7.4: the route answers with the detail, so it must be fully loaded
    application = await add_application(
        db_session, opening.id, declared_skill_ids=[skills["fastapi"]]
    )
    application_id = application.id

    result = await applications_service.change_stage(
        db_session, str(application_id), Stage.IN_REVIEW
    )

    assert result.job_opening.id == opening.id
    assert [e.skill_id for e in result.skill_evidence] == [skills["fastapi"]]
    assert result.candidate_email == "lucia@example.com"


@pytest.mark.parametrize(("current", "new"), NOT_FORWARD, ids=ids(NOT_FORWARD))
async def test_change_stage_backwards_or_to_the_same_stage_raises_409(
    db_session, opening, current, new
):
    # spec 002 §8 · CA-B-09-04 · CA-API-33
    application = await add_application(db_session, opening.id, stage=current)
    application_id = application.id

    with pytest.raises(InvalidStageTransitionException) as error:
        await applications_service.change_stage(db_session, str(application_id), new)

    assert error.value.status_code == 409
    assert error.value.code == "invalid_stage_transition"


@pytest.mark.parametrize(("current", "new"), FROM_REJECTED, ids=ids(FROM_REJECTED))
async def test_change_stage_of_a_rejected_application_raises_409(
    db_session, opening, current, new
):
    # spec 002 §8: rejected is final · CA-B-09-04
    application = await add_application(db_session, opening.id, stage=current)
    application_id = application.id

    with pytest.raises(InvalidStageTransitionException) as error:
        await applications_service.change_stage(db_session, str(application_id), new)

    assert error.value.code == "invalid_stage_transition"


@pytest.mark.parametrize(
    ("current", "new"),
    NOT_FORWARD + FROM_REJECTED,
    ids=ids(NOT_FORWARD + FROM_REJECTED),
)
async def test_invalid_stage_transition_does_not_modify_the_row(
    db_session, opening, current, new
):
    # spec 002 §8, §10.5: nothing is saved on a 409
    application = await add_application(
        db_session,
        opening.id,
        stage=current,
    )
    application_id = application.id
    before = (
        await db_session.execute(
            select(Application.stage, Application.updated_at).where(
                Application.id == application_id
            )
        )
    ).one()

    with pytest.raises(InvalidStageTransitionException):
        await applications_service.change_stage(db_session, str(application_id), new)

    db_session.expire_all()
    after = (
        await db_session.execute(
            select(Application.stage, Application.updated_at).where(
                Application.id == application_id
            )
        )
    ).one()
    assert after == before
    assert after.stage == current


@pytest.mark.parametrize(
    ("current", "new"),
    [(Stage.RECEIVED, Stage.REJECTED), (Stage.OFFER, Stage.REJECTED)],
    ids=["received->rejected", "offer->rejected"],
)
async def test_change_stage_to_rejected_is_not_a_stage_change(
    db_session, opening, current, new
):
    # spec 002 §8: rejecting goes through /reject; /stage never targets rejected
    application = await add_application(db_session, opening.id, stage=current)
    application_id = application.id

    with pytest.raises(InvalidStageTransitionException):
        await applications_service.change_stage(db_session, str(application_id), new)

    db_session.expire_all()
    assert await stored_stage(db_session, application_id) == current


async def test_change_stage_with_a_nonexistent_id_raises_not_found(db_session):
    # spec 002 §10.5 · §11 application_not_found
    with pytest.raises(ApplicationNotFoundException) as error:
        await applications_service.change_stage(db_session, MISSING_ID, Stage.OFFER)

    assert error.value.status_code == 404
    assert error.value.code == "application_not_found"


@pytest.mark.parametrize("raw_id", ["not-a-uuid", "123", "", "' OR 1=1 --"])
async def test_change_stage_with_a_non_uuid_id_raises_not_found(db_session, raw_id):
    # spec 002 §10.5: a malformed id is a 404, like get_for_recruiter
    with pytest.raises(ApplicationNotFoundException):
        await applications_service.change_stage(db_session, raw_id, Stage.OFFER)


async def test_change_stage_works_with_a_closed_job_opening(
    db_session, recruiter, skills
):
    # spec 002 §8 · CA-B-09-06: the opening status does not matter
    closed = await closed_opening(db_session, recruiter, skills)
    application = await add_application(db_session, closed.id)
    application_id = application.id

    result = await applications_service.change_stage(
        db_session, str(application_id), Stage.INTERVIEW
    )

    assert result.stage == Stage.INTERVIEW
    assert result.job_opening.status == closed.status


async def test_change_stage_sets_updated_at_after_created_at(db_session, opening):
    # spec 002 §14 CA-B-09-03; plan §11: the client fixture runs in one transaction,
    # so created_at and updated_at are first moved to the past with an UPDATE
    application = await add_application(db_session, opening.id)
    application_id = application.id
    past = datetime.now(UTC) - timedelta(days=2)
    await db_session.execute(
        update(Application)
        .where(Application.id == application_id)
        .values(created_at=past, updated_at=past)
        .execution_options(synchronize_session=False)
    )
    db_session.expire_all()

    result = await applications_service.change_stage(
        db_session, str(application_id), Stage.IN_REVIEW
    )

    assert result.created_at == past
    assert result.updated_at > result.created_at
    assert result.updated_at > past


async def test_change_stage_reads_the_application_with_for_update(db_session, opening):
    # spec 002 §8 (H-02), §10.5: the row is locked before the transition is checked
    application = await add_application(db_session, opening.id)
    application_id = application.id
    db_session.expire_all()

    with count_statements(db_session) as statements:
        await applications_service.change_stage(
            db_session, str(application_id), Stage.IN_REVIEW
        )

    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    assert any("FOR UPDATE OF applications" in s for s in selects)


async def test_a_rejected_transition_also_locks_before_deciding(db_session, opening):
    # spec 002 §10.5: lock first, then check the transition (so two requests queue)
    application = await add_application(db_session, opening.id, stage=Stage.OFFER)
    application_id = application.id
    db_session.expire_all()

    with (
        count_statements(db_session) as statements,
        pytest.raises(InvalidStageTransitionException),
    ):
        await applications_service.change_stage(
            db_session, str(application_id), Stage.IN_REVIEW
        )

    assert any("FOR UPDATE OF applications" in s for s in statements)


async def test_change_stage_with_a_non_uuid_id_does_not_query(db_session):
    # same as get_for_recruiter: a malformed id never reaches the database
    with (
        count_statements(db_session) as statements,
        pytest.raises(ApplicationNotFoundException),
    ):
        await applications_service.change_stage(db_session, "not-a-uuid", Stage.OFFER)

    assert statements == []


@pytest.mark.parametrize("new", [Stage.IN_REVIEW, Stage.RECEIVED], ids=["200", "409"])
async def test_change_stage_logs_no_candidate_data(db_session, opening, caplog, new):
    # spec 002 §12: no email, name, usernames or notes in logs, on success or 409
    application = await add_application(
        db_session,
        opening.id,
        github_username="lucia-gh",
        gitlab_username="lucia-gl",
        rejection_internal_note="nota interna secreta",
    )
    application_id = application.id
    caplog.set_level(logging.DEBUG)

    try:
        await applications_service.change_stage(db_session, str(application_id), new)
    except InvalidStageTransitionException:
        pass

    text = caplog.text
    for secret in (
        "lucia@example.com",
        "Lucía",
        "Gómez",
        "lucia-gh",
        "lucia-gl",
        "nota interna secreta",
    ):
        assert secret not in text


async def test_change_stage_commits_the_new_stage(db_session, opening):
    # spec 002 §10.5: the change is persisted; a rollback afterwards cannot undo it
    application = await add_application(db_session, opening.id)
    application_id = application.id

    await applications_service.change_stage(
        db_session, str(application_id), Stage.OFFER
    )
    await db_session.rollback()

    assert await stored_stage(db_session, application_id) == Stage.OFFER
