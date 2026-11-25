"""``feedback_overdue`` (T-BE-04.02): spec 005 §5, RF-F6-05.1, .3, .4,
CA-F6-05-01, 03, 04; plan P-25.

Pure rule (``is_feedback_overdue``), then the API (list and detail, also with a
closed opening) and the database clock that arrives with the query itself.
"""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select, update

from app.models import Application
from app.models.enums import ApplicationStage as Stage
from app.repositories import applications as applications_repository
from app.services import feedback_drafts
from tests.helpers import (
    add_application,
    closed_opening,
    count_statements,
    published_opening,
)

NOW = datetime(2030, 1, 10, 12, 0, tzinfo=UTC)
DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)


def rejected(*, ago, published_at=None, stage=Stage.REJECTED, text="Hola"):
    return SimpleNamespace(
        stage=stage,
        rejected_at=None if ago is None else NOW - ago,
        feedback_published_at=published_at,
        feedback_text=text,
    )


# --- pure rule ----------------------------------------------------------------------


def test_72_hours_and_one_minute_is_overdue():
    # CA-F6-05-01
    assert (
        feedback_drafts.is_feedback_overdue(rejected(ago=3 * DAY + MINUTE), NOW, 3)
        is True
    )


def test_one_second_past_72_hours_is_overdue():
    # spec §5: strictly greater than N x 24 h
    assert feedback_drafts.is_feedback_overdue(
        rejected(ago=3 * DAY + timedelta(seconds=1)), NOW, 3
    )


def test_exactly_72_hours_is_not_overdue():
    # CA-F6-05-01
    assert feedback_drafts.is_feedback_overdue(rejected(ago=3 * DAY), NOW, 3) is False


def test_72_hours_minus_one_minute_is_not_overdue():
    assert (
        feedback_drafts.is_feedback_overdue(rejected(ago=3 * DAY - MINUTE), NOW, 3)
        is False
    )


def test_just_rejected_is_not_overdue():
    assert (
        feedback_drafts.is_feedback_overdue(rejected(ago=timedelta(0)), NOW, 3) is False
    )


def test_without_rejected_at_is_not_overdue():
    # RF-F6-05.3, CA-F6-05-03
    assert feedback_drafts.is_feedback_overdue(rejected(ago=None), NOW, 3) is False


def test_published_is_not_overdue_however_old():
    # CA-F6-05-03
    row = rejected(ago=30 * DAY, published_at=NOW - DAY)
    assert feedback_drafts.is_feedback_overdue(row, NOW, 3) is False


@pytest.mark.parametrize(
    "stage", [s for s in Stage if s != Stage.REJECTED], ids=lambda s: s.value
)
def test_a_not_rejected_application_is_not_overdue(stage):
    # spec §5: only rejected applications are pending
    row = rejected(ago=30 * DAY, stage=stage)
    assert feedback_drafts.is_feedback_overdue(row, NOW, 3) is False


@pytest.mark.parametrize("text", [None, ""], ids=["no-text", "empty-text"])
def test_an_empty_draft_that_was_never_published_is_still_overdue(text):
    # falsy-but-not-published: the rule looks at publication, not at the text
    assert (
        feedback_drafts.is_feedback_overdue(rejected(ago=4 * DAY, text=text), NOW, 3)
        is True
    )


@pytest.mark.parametrize(
    "days,ago,expected",
    [
        (1, DAY + MINUTE, True),
        (1, DAY, False),
        (7, 4 * DAY, False),
        (7, 7 * DAY, False),
        (7, 7 * DAY + MINUTE, True),
    ],
)
def test_the_limit_is_the_days_argument(days, ago, expected):
    # CA-F6-05-01 with another N
    assert feedback_drafts.is_feedback_overdue(rejected(ago=ago), NOW, days) is expected


def test_the_pure_rule_does_not_read_the_environment(monkeypatch):
    # N comes from the caller (the service reads FEEDBACK_OVERDUE_DAYS)
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "1")
    assert feedback_drafts.is_feedback_overdue(rejected(ago=2 * DAY), NOW, 3) is False


def test_the_rule_does_not_change_the_application():
    row = rejected(ago=10 * DAY)
    before = vars(row).copy()
    feedback_drafts.is_feedback_overdue(row, NOW, 3)
    assert vars(row) == before


# --- API ------------------------------------------------------------------------------


def list_url(opening_id) -> str:
    return f"/v1/recruiter/job-openings/{opening_id}/applications"


def detail_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}"


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def make(
    db_session,
    opening,
    *,
    ago,
    stage=Stage.REJECTED,
    published=False,
    email="lucia@example.com",
):
    """A rejected application, ``ago`` after ``now()`` of the database clock.

    The test transaction is one, so ``now()`` is the same value the request will
    read: ``ago`` is exact."""
    row = await add_application(db_session, opening.id, email=email, stage=stage)
    values = {
        "rejected_at": None if ago is None else func.now() - ago,
        "feedback_text": "Borrador" if stage == Stage.REJECTED else None,
    }
    if published:
        values["feedback_published_at"] = func.now() - timedelta(hours=1)
    await db_session.execute(
        update(Application).where(Application.id == row.id).values(**values)
    )
    await db_session.commit()
    return row.id


async def flags(client, headers, opening_id, application_id):
    listed = await client.get(list_url(opening_id), headers=headers)
    detailed = await client.get(detail_url(application_id), headers=headers)
    assert listed.status_code == 200, listed.text
    assert detailed.status_code == 200, detailed.text
    [item] = [i for i in listed.json()["items"] if i["id"] == str(application_id)]
    return item["feedback_overdue"], detailed.json()["feedback_overdue"]


@pytest.mark.parametrize(
    "ago,published,expected",
    [
        (3 * DAY + MINUTE, False, True),
        (3 * DAY, False, False),
        (3 * DAY - MINUTE, False, False),
        (None, False, False),
        (30 * DAY, True, False),
    ],
    ids=["72h+1min", "exactly-72h", "72h-1min", "no-rejected_at", "published"],
)
async def test_list_and_detail_carry_feedback_overdue(
    client, auth_headers, db_session, opening, ago, published, expected
):
    # CA-F6-05-01, 03 · RF-F6-05.1, .3 · exactly-72h relies on one transaction clock
    row_id = await make(db_session, opening, ago=ago, published=published)
    assert await flags(client, auth_headers, opening.id, row_id) == (expected, expected)


async def test_feedback_overdue_is_a_boolean_not_null_for_every_row(
    client, auth_headers, db_session, opening
):
    # falsy value: False must be present, not omitted
    await make(db_session, opening, ago=None, email="a@example.com")
    await make(
        db_session, opening, ago=None, stage=Stage.RECEIVED, email="b@example.com"
    )
    response = await client.get(list_url(opening.id), headers=auth_headers)
    items = response.json()["items"]
    assert len(items) == 2
    assert all(item["feedback_overdue"] is False for item in items)


async def test_a_not_rejected_application_is_not_overdue_in_the_api(
    client, auth_headers, db_session, opening
):
    # spec §5: only rejected
    row_id = await make(db_session, opening, ago=30 * DAY, stage=Stage.IN_REVIEW)
    assert await flags(client, auth_headers, opening.id, row_id) == (False, False)


async def test_feedback_overdue_also_in_a_closed_opening(
    client, auth_headers, db_session, recruiter, skills
):
    # CA-F6-05-01 · RF-F6-05.1 "también si la vacante está cerrada"
    closed = await closed_opening(db_session, recruiter, skills)
    late = await make(db_session, closed, ago=3 * DAY + MINUTE, email="a@example.com")
    exact = await make(db_session, closed, ago=3 * DAY, email="b@example.com")
    assert await flags(client, auth_headers, closed.id, late) == (True, True)
    assert await flags(client, auth_headers, closed.id, exact) == (False, False)


async def test_the_limit_comes_from_feedback_overdue_days(
    client, auth_headers, db_session, opening, monkeypatch
):
    # CA-F6-05-01 with N read from FEEDBACK_OVERDUE_DAYS on each use
    one_day = await make(db_session, opening, ago=DAY + MINUTE, email="a@example.com")
    four_days = await make(db_session, opening, ago=4 * DAY, email="b@example.com")
    assert await flags(client, auth_headers, opening.id, one_day) == (False, False)
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "1")
    assert await flags(client, auth_headers, opening.id, one_day) == (True, True)
    assert await flags(client, auth_headers, opening.id, four_days) == (True, True)
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "7")
    assert await flags(client, auth_headers, opening.id, four_days) == (False, False)


async def test_going_past_the_limit_changes_nothing_in_the_row(
    client, auth_headers, db_session, opening
):
    # CA-F6-05-04 · RF-F6-05.4: reading never writes text or publication
    row_id = await make(db_session, opening, ago=30 * DAY)
    opening_id = opening.id  # the snapshots expire every instance
    columns = (
        Application.feedback_text,
        Application.feedback_published_at,
        Application.rejected_at,
        Application.updated_at,
    )

    async def snapshot():
        await db_session.rollback()  # only what was committed counts
        db_session.expire_all()
        return (
            await db_session.execute(select(*columns).where(Application.id == row_id))
        ).one()

    before = await snapshot()
    assert await flags(client, auth_headers, opening_id, row_id) == (True, True)
    after = await snapshot()

    assert after == before
    assert after.feedback_text == "Borrador"
    assert after.feedback_published_at is None


# --- the database clock arrives with the query (P-25) ------------------------------------


def without_savepoints(statements):
    # The fixture session opens a SAVEPOINT on the first statement after a
    # commit: it is not a query of the repository.
    return [
        s
        for s in statements
        if not s.lstrip().upper().startswith(("SAVEPOINT", "RELEASE"))
    ]


async def test_list_loads_database_now_in_the_same_statement(db_session, opening):
    # plan P-25 · T-BE-04.02: no extra round trip
    await make(db_session, opening, ago=DAY, email="a@example.com")
    await make(db_session, opening, ago=DAY, email="b@example.com")
    opening_id = opening.id
    db_session.expire_all()

    with count_statements(db_session) as statements:
        rows, total = await applications_repository.list_for_job_opening(
            db_session, opening_id, stage=None, offset=0, limit=20
        )
        clocks = [row.database_now for row in rows]  # must not lazy-load

    queries = without_savepoints(statements)
    assert total == 2
    assert len(queries) == 1, statements
    assert queries[0].lstrip().upper().startswith("SELECT")
    assert "applications.id" in queries[0].lower()
    assert "now()" in queries[0].lower()
    assert all(isinstance(c, datetime) and c.tzinfo is not None for c in clocks)


async def test_get_loads_database_now_without_an_extra_query(db_session, opening):
    # plan P-25 · T-BE-04.02
    row_id = await make(db_session, opening, ago=DAY)
    db_session.expire_all()

    with count_statements(db_session) as statements:
        row = await applications_repository.get(db_session, row_id)
        clock = row.database_now

    # The clock comes in the statement that reads the row, never on its own.
    clock_statements = [
        s for s in without_savepoints(statements) if "now()" in s.lower()
    ]
    assert clock_statements, statements
    assert all("applications.id" in s.lower() for s in clock_statements), statements
    assert isinstance(clock, datetime) and clock.tzinfo is not None
