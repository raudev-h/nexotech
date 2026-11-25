"""Rejection in the applications service (T-BE-05.03, CA-API-31, CA-F6-01-01/02).

Spec 002 §8 (reject from any active stage, rejected is final, H-02), §10.5
(order: body -> application with FOR UPDATE -> transition), §12, plan P-06.
Service-level tests, without HTTP.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.core.exceptions import (
    ApplicationNotFoundException,
    InvalidStageTransitionException,
    RejectionReasonRequiredException,
)
from app.models import Application
from app.models.enums import ApplicationStage as Stage
from app.models.enums import JobOpeningStatus
from app.schemas.applications import RejectRequest
from app.services import applications as applications_service
from tests.helpers import (
    add_application,
    closed_opening,
    count_statements,
    published_opening,
)

MISSING_ID = "00000000-0000-4000-8000-000000000000"
ACTIVE = [Stage.RECEIVED, Stage.IN_REVIEW, Stage.INTERVIEW, Stage.OFFER]
SECRET_NOTE = "nota interna secreta"


def reject_body(reasons=("other",), internal_note=None) -> RejectRequest:
    return RejectRequest.model_validate(
        {"reasons": list(reasons), "internal_note": internal_note}
    )


async def stored(db_session, application_id):
    return (
        await db_session.execute(
            select(
                Application.stage,
                Application.rejection_reasons,
                Application.rejection_internal_note,
                Application.updated_at,
            ).where(Application.id == application_id)
        )
    ).one()


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


@pytest.mark.parametrize("current", ACTIVE, ids=lambda s: s.value)
async def test_reject_from_every_active_stage_stores_stage_reasons_and_note(
    db_session, opening, current
):
    # spec 002 §8 (also from offer) · CA-F6-01-01 · CA-API-31
    application = await add_application(db_session, opening.id, stage=current)
    application_id = application.id

    result = await applications_service.reject(
        db_session,
        str(application_id),
        reject_body(["missing_required_skills", "other"], "Sin experiencia"),
    )

    assert result.id == application_id
    assert result.stage == Stage.REJECTED
    assert result.rejection_reasons == ["missing_required_skills", "other"]
    assert result.rejection_internal_note == "Sin experiencia"
    row = await stored(db_session, application_id)
    assert row.stage == Stage.REJECTED
    assert row.rejection_reasons == ["missing_required_skills", "other"]
    assert row.rejection_internal_note == "Sin experiencia"


async def test_reject_without_a_note_stores_null(db_session, opening):
    # spec 002 §10.1: the note is optional
    application = await add_application(db_session, opening.id)
    application_id = application.id

    result = await applications_service.reject(
        db_session, str(application_id), reject_body()
    )

    assert result.rejection_internal_note is None
    assert (await stored(db_session, application_id)).rejection_internal_note is None


@pytest.mark.parametrize("blank", ["", " ", " \t\n "])
async def test_reject_with_a_blank_note_stores_null(db_session, opening, blank):
    # spec 002 §10.1 · CA-API-31: blank note -> NULL
    application = await add_application(db_session, opening.id)
    application_id = application.id

    await applications_service.reject(
        db_session, str(application_id), reject_body(internal_note=blank)
    )

    db_session.expire_all()
    assert (await stored(db_session, application_id)).rejection_internal_note is None


async def test_reject_returns_the_detail_with_its_relations(
    db_session, opening, skills
):
    # plan §7.4: the route answers with the detail, so it must be fully loaded
    application = await add_application(
        db_session, opening.id, declared_skill_ids=[skills["fastapi"]]
    )
    application_id = application.id

    result = await applications_service.reject(
        db_session, str(application_id), reject_body()
    )

    assert result.job_opening.id == opening.id
    assert [e.skill_id for e in result.skill_evidence] == [skills["fastapi"]]
    assert result.candidate_email == "lucia@example.com"


async def test_reject_works_with_a_closed_job_opening(db_session, recruiter, skills):
    # spec 002 §8: the opening status does not matter
    closed = await closed_opening(db_session, recruiter, skills)
    application = await add_application(db_session, closed.id)

    result = await applications_service.reject(
        db_session, str(application.id), reject_body()
    )

    assert result.stage == Stage.REJECTED
    assert result.job_opening.status == JobOpeningStatus.CLOSED


async def test_rejecting_twice_raises_409_and_keeps_the_first_rejection(
    db_session, opening
):
    # spec 002 §8 (rejected is final) · CA-API-31
    application = await add_application(db_session, opening.id)
    application_id = application.id
    await applications_service.reject(
        db_session, str(application_id), reject_body(["other"], "primera")
    )
    db_session.expire_all()
    before = await stored(db_session, application_id)

    with pytest.raises(InvalidStageTransitionException) as error:
        await applications_service.reject(
            db_session,
            str(application_id),
            reject_body(["position_filled"], "segunda"),
        )

    assert error.value.status_code == 409
    assert error.value.code == "invalid_stage_transition"
    db_session.expire_all()
    assert await stored(db_session, application_id) == before
    assert before.rejection_reasons == ["other"]
    assert before.rejection_internal_note == "primera"


async def test_rejecting_an_already_rejected_row_locks_before_deciding(
    db_session, opening
):
    # spec 002 §10.5: lock first, then check the transition
    application = await add_application(db_session, opening.id, stage=Stage.REJECTED)
    application_id = application.id
    db_session.expire_all()

    with (
        count_statements(db_session) as statements,
        pytest.raises(InvalidStageTransitionException),
    ):
        await applications_service.reject(
            db_session, str(application_id), reject_body()
        )

    assert any("FOR UPDATE OF applications" in s for s in statements)


async def test_reject_without_reasons_raises_rejection_reason_required(
    db_session, opening
):
    # plan P-06 · spec 002 §11 · CA-F6-01-02
    application = await add_application(db_session, opening.id)
    application_id = application.id

    with pytest.raises(RejectionReasonRequiredException) as error:
        await applications_service.reject(
            db_session, str(application_id), reject_body([], SECRET_NOTE)
        )

    assert error.value.status_code == 422
    assert error.value.code == "rejection_reason_required"
    db_session.expire_all()
    row = await stored(db_session, application_id)
    assert row.stage == Stage.RECEIVED
    assert row.rejection_reasons == []
    assert row.rejection_internal_note is None


async def test_empty_reasons_are_checked_before_reading_the_application(db_session):
    # plan P-06 · spec 002 §10.5: body first, so no query at all
    with (
        count_statements(db_session) as statements,
        pytest.raises(RejectionReasonRequiredException),
    ):
        await applications_service.reject(db_session, MISSING_ID, reject_body([]))

    assert statements == []


async def test_empty_reasons_win_over_a_malformed_id(db_session):
    # spec 002 §10.5: the body is checked before the application (404)
    with pytest.raises(RejectionReasonRequiredException):
        await applications_service.reject(db_session, "not-a-uuid", reject_body([]))


async def test_empty_reasons_on_a_rejected_application_raise_422_not_409(
    db_session, opening
):
    # spec 002 §10.5: body -> application -> transition
    application = await add_application(db_session, opening.id, stage=Stage.REJECTED)

    with pytest.raises(RejectionReasonRequiredException):
        await applications_service.reject(
            db_session, str(application.id), reject_body([])
        )


async def test_reject_with_a_nonexistent_id_raises_not_found(db_session):
    # spec 002 §11 application_not_found
    with pytest.raises(ApplicationNotFoundException) as error:
        await applications_service.reject(db_session, MISSING_ID, reject_body())

    assert error.value.status_code == 404
    assert error.value.code == "application_not_found"


@pytest.mark.parametrize("raw_id", ["not-a-uuid", "123", "", "' OR 1=1 --"])
async def test_reject_with_a_non_uuid_id_raises_not_found_without_querying(
    db_session, raw_id
):
    # same as change_stage: a malformed id never reaches the database
    with (
        count_statements(db_session) as statements,
        pytest.raises(ApplicationNotFoundException),
    ):
        await applications_service.reject(db_session, raw_id, reject_body())

    assert statements == []


async def test_reject_reads_the_application_with_for_update(db_session, opening):
    # spec 002 §8 (H-02), §10.5
    application = await add_application(db_session, opening.id)
    application_id = application.id
    db_session.expire_all()

    with count_statements(db_session) as statements:
        await applications_service.reject(
            db_session, str(application_id), reject_body()
        )

    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    assert any("FOR UPDATE OF applications" in s for s in selects)


async def test_reject_sets_updated_at_after_created_at(db_session, opening):
    # spec 002 §10.5; plan §7.4 (onupdate): created_at/updated_at moved to the past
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

    result = await applications_service.reject(
        db_session, str(application_id), reject_body()
    )

    assert result.created_at == past
    assert result.updated_at > result.created_at


async def test_reject_commits_the_rejection(db_session, opening):
    # spec 002 §10.5: persisted; a rollback afterwards cannot undo it
    application = await add_application(db_session, opening.id)
    application_id = application.id

    await applications_service.reject(
        db_session, str(application_id), reject_body(["position_filled"], "nota")
    )
    await db_session.rollback()

    row = await stored(db_session, application_id)
    assert row.stage == Stage.REJECTED
    assert row.rejection_reasons == ["position_filled"]
    assert row.rejection_internal_note == "nota"


@pytest.mark.parametrize("outcome", ["200", "409", "422", "404"])
async def test_reject_logs_no_candidate_data_nor_the_note(
    db_session, opening, caplog, outcome
):
    # spec 002 §12: no email, name, username or internal note in logs
    stage = Stage.REJECTED if outcome == "409" else Stage.RECEIVED
    application = await add_application(
        db_session, opening.id, stage=stage, github_username="lucia-gh"
    )
    raw_id = MISSING_ID if outcome == "404" else str(application.id)
    reasons = [] if outcome == "422" else ["other"]
    caplog.set_level(logging.DEBUG)

    try:
        await applications_service.reject(
            db_session, raw_id, reject_body(reasons, SECRET_NOTE)
        )
    except (
        InvalidStageTransitionException,
        RejectionReasonRequiredException,
        ApplicationNotFoundException,
    ):
        pass

    for secret in ("lucia@example.com", "Lucía", "Gómez", "lucia-gh", SECRET_NOTE):
        assert secret not in caplog.text


# --- on_application_rejected hook (T-BE-05.04, spec 002 §4, CA-F6-01-01) ---


@pytest.fixture
def rejected_hook(monkeypatch, db_session):
    """Spy on ``on_application_rejected``; records ``(id, in_transaction)``.

    ``in_transaction`` is read inside the call: after ``commit()`` the session has
    no transaction, after a flush without commit it still has one.
    """
    calls: list[tuple] = []

    async def spy(session, application_id, provider):
        in_transaction = db_session.in_transaction()
        calls.append((application_id, in_transaction))

    monkeypatch.setattr(applications_service, "on_application_rejected", spy)
    return calls


async def test_on_application_rejected_is_called_once_with_the_id(
    db_session, opening, rejected_hook
):
    # spec 002 §4 · plan §7.4
    application = await add_application(db_session, opening.id)
    application_id = application.id
    await applications_service.reject(db_session, str(application_id), reject_body())
    assert [call[0] for call in rejected_hook] == [application_id]


async def test_on_application_rejected_is_called_after_the_commit(
    db_session, opening, rejected_hook
):
    # spec 002 §4 "se llama después del commit": no open transaction in the call
    application = await add_application(db_session, opening.id)
    await applications_service.reject(db_session, str(application.id), reject_body())
    [(_, in_transaction)] = rejected_hook
    assert in_transaction is False


async def test_on_application_rejected_sees_the_rejection_already_saved(
    db_session, opening, monkeypatch
):
    # spec 002 §4: when the hook runs, the row is already rejected and committed
    application = await add_application(db_session, opening.id)
    application_id = application.id
    seen = []

    async def spy(session, received_id, provider):
        await db_session.rollback()
        seen.append(await stored(db_session, received_id))

    monkeypatch.setattr(applications_service, "on_application_rejected", spy)
    await applications_service.reject(
        db_session, str(application_id), reject_body(["position_filled"], "nota")
    )
    [row] = seen
    assert row.stage == Stage.REJECTED
    assert row.rejection_reasons == ["position_filled"]


@pytest.mark.parametrize("outcome", ["409", "422", "404", "malformed-id"])
async def test_on_application_rejected_is_not_called_when_reject_fails(
    db_session, opening, rejected_hook, outcome
):
    # spec 002 §4: only a rejection that was saved calls the hook
    stage = Stage.REJECTED if outcome == "409" else Stage.RECEIVED
    application = await add_application(db_session, opening.id, stage=stage)
    raw_id = {
        "404": MISSING_ID,
        "malformed-id": "not-a-uuid",
    }.get(outcome, str(application.id))
    reasons = [] if outcome == "422" else ["other"]
    with pytest.raises(
        (
            InvalidStageTransitionException,
            RejectionReasonRequiredException,
            ApplicationNotFoundException,
        )
    ):
        await applications_service.reject(db_session, raw_id, reject_body(reasons))
    assert rejected_hook == []


async def test_on_application_rejected_is_not_called_when_the_commit_fails(
    db_session, opening, rejected_hook, monkeypatch
):
    # spec 002 §4: nothing saved, nothing announced
    application = await add_application(db_session, opening.id)

    async def failing_commit():
        raise RuntimeError("commit failed")

    monkeypatch.setattr(db_session, "commit", failing_commit)
    with pytest.raises(RuntimeError, match="commit failed"):
        await applications_service.reject(
            db_session, str(application.id), reject_body()
        )
    assert rejected_hook == []


@pytest.mark.parametrize(
    "error",
    [RuntimeError("zq-hook-failure"), ValueError("x"), OSError("x"), KeyError("x")],
    ids=lambda e: type(e).__name__,
)
async def test_a_failing_on_application_rejected_still_returns_the_detail(
    db_session, opening, monkeypatch, error
):
    # spec 002 §4 "si falla, la operación sigue siendo exitosa" · plan §7.4
    application = await add_application(db_session, opening.id)
    application_id = application.id

    async def failing(session, received_id, provider):
        raise error

    monkeypatch.setattr(applications_service, "on_application_rejected", failing)
    result = await applications_service.reject(
        db_session, str(application_id), reject_body(["other"], "nota")
    )

    assert result.id == application_id
    assert result.stage == Stage.REJECTED
    await db_session.rollback()
    row = await stored(db_session, application_id)
    assert row.stage == Stage.REJECTED
    assert row.rejection_internal_note == "nota"


async def test_a_failing_on_application_rejected_logs_the_id_and_code_without_traceback_or_data(
    db_session, opening, monkeypatch, caplog
):
    # spec 002 §4 "el error se registra sin datos del candidato", §12
    application = await add_application(
        db_session, opening.id, github_username="lucia-gh"
    )
    application_id = application.id

    async def failing(session, received_id, provider):
        raise RuntimeError("zq-hook-failure")

    monkeypatch.setattr(applications_service, "on_application_rejected", failing)
    caplog.set_level(logging.DEBUG)
    await applications_service.reject(
        db_session, str(application_id), reject_body(["other"], SECRET_NOTE)
    )

    records = [
        r
        for r in caplog.records
        if r.name == "app.services.applications" and r.levelno >= logging.ERROR
    ]
    assert len(records) == 1
    [record] = records
    # plan 005 P-19: no traceback (it could carry the prose or the note)
    assert record.exc_info is None
    assert str(application_id) in record.getMessage()
    assert "feedback_draft_on_reject_failed" in record.getMessage()
    assert "Traceback" not in logging.Formatter().format(record)
    assert "zq-hook-failure" not in caplog.text
    all_text = "\n".join(
        r.getMessage() + " " + str(r.args) + " " + logging.Formatter().format(r)
        for r in caplog.records
    )
    for secret in ("lucia@example.com", "Lucía", "Gómez", "lucia-gh", SECRET_NOTE):
        assert secret not in all_text


async def test_a_cancelled_on_application_rejected_is_not_swallowed(
    db_session, opening, monkeypatch
):
    # plan §7.4: same protection as on_application_created (``except Exception``)
    application = await add_application(db_session, opening.id)

    async def cancelled(session, received_id, provider):
        raise asyncio.CancelledError

    monkeypatch.setattr(applications_service, "on_application_rejected", cancelled)
    with pytest.raises(asyncio.CancelledError):
        await applications_service.reject(
            db_session, str(application.id), reject_body()
        )


async def test_the_default_on_application_rejected_generates_the_draft(
    db_session, opening
):
    # spec 005 P-19: the extension point now generates the draft (no provider: template)
    application = await add_application(db_session, opening.id, stage=Stage.REJECTED)
    application_id = application.id
    await db_session.commit()
    assert (
        await applications_service.on_application_rejected(
            db_session, application_id, None
        )
        is None
    )
    await db_session.rollback()
    row = await db_session.get(Application, application_id, populate_existing=True)
    assert row.feedback_text
