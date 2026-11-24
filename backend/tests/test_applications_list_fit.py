"""Recruiter list ordered and filtered by fit (spec 004 §8.1).

T-BE-03.01 (repository: CA-F3-03-01, CA-F3-03-02, CA-F3-03-03) and
T-BE-03.02 (HTTP contract: CA-API-43, CA-API-44, CA-API-49).
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update

from app.models import Application
from app.models.enums import ApplicationSort, ApplicationStage
from app.repositories import applications as applications_repository
from tests.helpers import (
    add_application,
    count_statements,
    published_opening,
)

BASE = datetime(2026, 11, 1, tzinfo=UTC)


def url(job_opening_id) -> str:
    return f"/v1/recruiter/job-openings/{job_opening_id}/applications"


async def make(
    db_session,
    opening_id,
    n,
    *,
    score=None,
    covers=None,
    stage=None,
    hours=None,
) -> Application:
    """Application ``n`` with a fit cache; ``created_at`` is BASE + hours."""
    application = await add_application(
        db_session,
        opening_id,
        f"fit{n}@example.com",
        stage=stage,
        created_at=BASE + timedelta(hours=n if hours is None else hours),
    )
    if score is not None or covers is not None:
        await db_session.execute(
            update(Application)
            .where(Application.id == application.id)
            .values(
                fit_score=None if score is None else Decimal(str(score)),
                covers_all_required_skills=covers,
                fit_computed_at=BASE,
            )
        )
        await db_session.refresh(application)
    return application


async def listing(
    session,
    opening_id,
    *,
    sort=ApplicationSort.NEWEST,
    only_covering=False,
    stage=None,
    offset=0,
    limit=20,
):
    return await applications_repository.list_for_job_opening(
        session,
        opening_id,
        stage=stage,
        offset=offset,
        limit=limit,
        sort=sort,
        only_covering=only_covering,
    )


def ids(items) -> list:
    return [item.id for item in items]


# --- repository: order (T-BE-03.01) -------------------------------------------


async def test_repository_best_fit_orders_by_score_descending_with_null_last(
    db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-01
    opening = await published_opening(db_session, recruiter, skills)
    low = await make(db_session, opening.id, 0, score=25, covers=False)
    none = await make(db_session, opening.id, 1)
    high = await make(db_session, opening.id, 2, score=90.5, covers=True)
    zero = await make(db_session, opening.id, 3, score=0, covers=False)  # 0 is not NULL

    items, total = await listing(db_session, opening.id, sort=ApplicationSort.BEST_FIT)

    assert ids(items) == [high.id, low.id, zero.id, none.id]
    assert total == 4


async def test_repository_best_fit_ties_break_by_created_at_then_id_descending(
    db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-01 / P-11
    opening = await published_opening(db_session, recruiter, skills)
    old = await make(db_session, opening.id, 0, score=50, covers=True, hours=0)
    new = await make(db_session, opening.id, 1, score=50, covers=True, hours=5)
    same_a = await make(db_session, opening.id, 2, score=50, covers=True, hours=3)
    same_b = await make(db_session, opening.id, 3, score=50, covers=True, hours=3)
    null_old = await make(db_session, opening.id, 4, hours=1)
    null_new = await make(db_session, opening.id, 5, hours=9)
    tied = sorted([same_a, same_b], key=lambda a: a.id, reverse=True)

    items, _ = await listing(db_session, opening.id, sort=ApplicationSort.BEST_FIT)

    assert ids(items) == [
        new.id,
        *ids(tied),
        old.id,
        null_new.id,
        null_old.id,
    ]


async def test_repository_best_fit_paginates_on_the_same_order(
    db_session, recruiter, skills
):
    # spec 004 §8.1: pages are slices of one total order
    opening = await published_opening(db_session, recruiter, skills)
    rows = [
        await make(db_session, opening.id, n, score=score, covers=True)
        for n, score in enumerate([10, 40, 30, 20])
    ]
    expected = [rows[1].id, rows[2].id, rows[3].id, rows[0].id]
    first, total = await listing(
        db_session, opening.id, sort=ApplicationSort.BEST_FIT, limit=2
    )
    second, _ = await listing(
        db_session, opening.id, sort=ApplicationSort.BEST_FIT, offset=2, limit=2
    )
    assert total == 4
    assert ids(first) + ids(second) == expected


async def test_repository_newest_keeps_the_order_of_002_ignoring_fit(
    db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-03: newest does not look at fit_score
    opening = await published_opening(db_session, recruiter, skills)
    first = await make(db_session, opening.id, 0, score=99, covers=True)
    second = await make(db_session, opening.id, 1)
    third = await make(db_session, opening.id, 2, score=1, covers=False)

    items, _ = await listing(db_session, opening.id, sort=ApplicationSort.NEWEST)

    assert ids(items) == [third.id, second.id, first.id]


# --- repository: filter (T-BE-03.01) ----------------------------------------


async def test_repository_only_covering_keeps_true_and_drops_false_and_null(
    db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-02: NULL (no cache) is not "covers"
    opening = await published_opening(db_session, recruiter, skills)
    yes = await make(db_session, opening.id, 0, score=80, covers=True)
    await make(db_session, opening.id, 1, score=95, covers=False)
    await make(db_session, opening.id, 2)

    items, total = await listing(db_session, opening.id, only_covering=True)

    assert ids(items) == [yes.id]
    assert total == 1


async def test_repository_only_covering_combines_with_stage_and_best_fit(
    db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-02
    opening = await published_opening(db_session, recruiter, skills)
    interview = ApplicationStage.INTERVIEW
    keep_low = await make(
        db_session, opening.id, 0, score=60, covers=True, stage=interview
    )
    keep_high = await make(
        db_session, opening.id, 1, score=70, covers=True, stage=interview
    )
    await make(db_session, opening.id, 2, score=99, covers=True)  # other stage
    await make(db_session, opening.id, 3, score=98, covers=False, stage=interview)
    await make(db_session, opening.id, 4, stage=interview)

    items, total = await listing(
        db_session,
        opening.id,
        sort=ApplicationSort.BEST_FIT,
        only_covering=True,
        stage=interview,
    )

    assert ids(items) == [keep_high.id, keep_low.id]
    assert total == 2


async def test_repository_total_counts_only_the_filtered_applications(
    db_session, recruiter, skills
):
    # spec 004 §8.1: total of the filtered list, not of the opening
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await make(db_session, opening.id, n, score=50, covers=True)
    for n in range(3, 8):
        await make(db_session, opening.id, n, score=10, covers=False)

    items, total = await listing(db_session, opening.id, only_covering=True, limit=2)
    assert (len(items), total) == (2, 3)

    past, past_total = await listing(
        db_session, opening.id, only_covering=True, offset=20
    )
    assert (list(past), past_total) == ([], 3)


@pytest.mark.parametrize("sort", list(ApplicationSort))
@pytest.mark.parametrize("only_covering", [False, True])
async def test_repository_list_with_fit_is_one_round_trip(
    db_session, recruiter, skills, sort, only_covering
):
    # spec 004 §8.1 / plan P-11: still one statement per page
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await make(db_session, opening.id, n, score=10 * n, covers=True)
    with count_statements(db_session) as statements:
        items, total = await listing(
            db_session, opening.id, sort=sort, only_covering=only_covering, limit=2
        )
    assert len(statements) == 1
    assert (len(items), total) == (2, 3)


# --- API: fields (T-BE-03.02) ---------------------------------------------------


async def test_list_items_carry_fit_score_as_number_and_covers_flag(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-API-43: 25.0, not "25.00"
    opening = await published_opening(db_session, recruiter, skills)
    scored = await make(db_session, opening.id, 0, score="25.00", covers=False)
    full = await make(db_session, opening.id, 1, score=100, covers=True)
    zero = await make(db_session, opening.id, 2, score=0, covers=False)

    response = await client.get(url(opening.id), headers=auth_headers)

    assert response.status_code == 200
    by_id = {item["id"]: item for item in response.json()["items"]}
    assert by_id[str(scored.id)]["fit_score"] == 25.0
    assert isinstance(by_id[str(scored.id)]["fit_score"], float)
    assert by_id[str(scored.id)]["covers_all_required_skills"] is False
    assert by_id[str(full.id)]["fit_score"] == 100.0
    assert by_id[str(full.id)]["covers_all_required_skills"] is True
    assert by_id[str(zero.id)]["fit_score"] == 0.0  # 0 is a score, not null
    assert by_id[str(zero.id)]["covers_all_required_skills"] is False
    assert '"25.00"' not in response.text


async def test_list_item_without_cache_has_null_fit_fields(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-API-43: the keys are present and null
    opening = await published_opening(db_session, recruiter, skills)
    await make(db_session, opening.id, 0)

    item = (await client.get(url(opening.id), headers=auth_headers)).json()["items"][0]

    assert "fit_score" in item
    assert "covers_all_required_skills" in item
    assert item["fit_score"] is None
    assert item["covers_all_required_skills"] is None


async def test_list_sort_best_fit_orders_the_response(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-01
    opening = await published_opening(db_session, recruiter, skills)
    low = await make(db_session, opening.id, 0, score=20, covers=False)
    none = await make(db_session, opening.id, 1)
    high = await make(db_session, opening.id, 2, score=80, covers=True)

    response = await client.get(
        f"{url(opening.id)}?sort=best_fit", headers=auth_headers
    )

    assert response.status_code == 200
    assert [i["id"] for i in response.json()["items"]] == [
        str(high.id),
        str(low.id),
        str(none.id),
    ]


async def test_list_default_sort_is_newest(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-03: default `newest`
    opening = await published_opening(db_session, recruiter, skills)
    old = await make(db_session, opening.id, 0, score=90, covers=True)
    new = await make(db_session, opening.id, 1)
    default = await client.get(url(opening.id), headers=auth_headers)
    explicit = await client.get(f"{url(opening.id)}?sort=newest", headers=auth_headers)
    expected = [str(new.id), str(old.id)]
    assert [i["id"] for i in default.json()["items"]] == expected
    assert [i["id"] for i in explicit.json()["items"]] == expected


async def test_list_only_covering_true_filters_and_total_follows(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-02
    opening = await published_opening(db_session, recruiter, skills)
    yes = await make(db_session, opening.id, 0, score=70, covers=True)
    await make(db_session, opening.id, 1, score=60, covers=False)
    await make(db_session, opening.id, 2)

    response = await client.get(
        f"{url(opening.id)}?only_covering_required_skills=true", headers=auth_headers
    )

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 1
    assert [i["id"] for i in body["items"]] == [str(yes.id)]


async def test_list_only_covering_false_keeps_everyone(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · "false" is the default (no filter)
    opening = await published_opening(db_session, recruiter, skills)
    await make(db_session, opening.id, 0, score=70, covers=True)
    await make(db_session, opening.id, 1)
    response = await client.get(
        f"{url(opening.id)}?only_covering_required_skills=false", headers=auth_headers
    )
    assert response.json()["total"] == 2


async def test_list_best_fit_filter_and_stage_work_together(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-F3-03-01 / CA-F3-03-02
    opening = await published_opening(db_session, recruiter, skills)
    interview = ApplicationStage.INTERVIEW
    low = await make(db_session, opening.id, 0, score=40, covers=True, stage=interview)
    high = await make(db_session, opening.id, 1, score=75, covers=True, stage=interview)
    await make(db_session, opening.id, 2, score=99, covers=True)
    await make(db_session, opening.id, 3, score=90, covers=False, stage=interview)

    response = await client.get(
        f"{url(opening.id)}?sort=best_fit&only_covering_required_skills=true"
        "&stage=interview",
        headers=auth_headers,
    )

    body = response.json()
    assert body["total"] == 2
    assert [i["id"] for i in body["items"]] == [str(high.id), str(low.id)]


# --- API: strict parameters (CA-API-49) ----------------------------------------


@pytest.mark.parametrize(
    "value", ["rating", "BEST_FIT", "Newest", "", "best-fit", " best_fit", "best_fit "]
)
async def test_list_unknown_sort_is_validation_error_on_sort(
    client, auth_headers, db_session, recruiter, skills, value
):
    # spec 004 §8.1 · CA-API-44 / CA-API-49
    opening = await published_opening(db_session, recruiter, skills)
    response = await client.get(
        url(opening.id), params={"sort": value}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert response.json()["fields"]["sort"] == ["enum"]


@pytest.mark.parametrize(
    "value",
    [
        "1",
        "0",
        "yes",
        "no",
        "on",
        "off",
        "True",
        "FALSE",
        "TRUE",
        "t",
        "y",
        "",
        " true",
    ],
)
async def test_list_only_covering_accepts_only_true_or_false_literals(
    client, auth_headers, db_session, recruiter, skills, value
):
    # spec 004 §8.1 · CA-API-49: FastAPI's bool would accept 1/yes/on
    opening = await published_opening(db_session, recruiter, skills)
    response = await client.get(
        url(opening.id),
        params={"only_covering_required_skills": value},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    fields = response.json()["fields"]
    assert fields["only_covering_required_skills"] == ["literal_error"]


async def test_list_invalid_params_report_each_field(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §8.1 · CA-API-44: both wrong -> both reported
    opening = await published_opening(db_session, recruiter, skills)
    response = await client.get(
        f"{url(opening.id)}?sort=x&only_covering_required_skills=1",
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert {"sort", "only_covering_required_skills"} <= set(response.json()["fields"])


def test_openapi_list_declares_sort_and_only_covering_parameters():
    # spec 004 §8.1 · CA-API-43: published in the contract
    from app.main import app

    schema = app.openapi()
    operation = schema["paths"][
        "/v1/recruiter/job-openings/{job_opening_id}/applications"
    ]["get"]
    params = {p["name"]: p for p in operation["parameters"]}
    assert "sort" in params
    assert "only_covering_required_skills" in params
    assert params["only_covering_required_skills"]["schema"]["default"] == "false"
    summary = schema["components"]["schemas"]["ApplicationSummary"]["properties"]
    assert any(
        option.get("type") == "number" for option in summary["fit_score"]["anyOf"]
    )
    assert "covers_all_required_skills" in summary
