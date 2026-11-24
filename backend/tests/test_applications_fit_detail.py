"""``fit`` in the recruiter detail, ``/stage`` and ``/reject`` (T-BE-04.01 to 04.03).

Spec 004 §7.3, §8.2, §8.3, §16; plan P-14, P-15, P-16, risk 1; CA-F3-02-02,
-03, -05, -12, CA-API-45, CA-API-47.

Demo opening: FastAPI and PostgreSQL required, Docker preferred. The fit cache
columns are written straight on the row so each test fixes what the detail must
read; evidence rows go in through the model.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update

from app.core.security import hash_session_token
from app.main import app
from app.models import Application
from app.repositories import applications as applications_repository
from tests.helpers import (
    RECENT_ACTIVITY,
    add_application,
    count_statements,
    create,
    detected,
    published_opening,
)

COMPUTED_AT = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)
FIT_KEYS = {
    "score",
    "covers_all_required_skills",
    "computed_at",
    "required",
    "preferred",
    "requirements",
}
REQUIREMENT_KEYS = {
    "skill",
    "requirement_type",
    "status",
    "repository_count",
    "latest_activity_at",
    "evidence_count",
    "evidence",
}
EVIDENCE_KEYS = {"repository_full_name", "repository_url", "file_path", "evidence_url"}
TRACKING_TOKEN = "token-for-the-fit-detail-tests"


def detail_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}"


def stage_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/stage"


def reject_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}/reject"


async def set_cache(
    db_session, application, *, score="50.00", covers=False, computed_at=COMPUTED_AT
):
    await db_session.execute(
        update(Application)
        .where(Application.id == application.id)
        .values(
            fit_score=None if score is None else Decimal(score),
            covers_all_required_skills=covers if score is not None else None,
            fit_computed_at=computed_at if score is not None else None,
        )
    )
    await db_session.flush()


def evidence_at(application_id, skill_id, n, when=RECENT_ACTIVITY, repo=None):
    row = detected(
        application_id,
        skill_id,
        repo=repo or f"zq-owner/repo-{n}",
        path=f"file_{n}.txt",
    )
    row.last_activity_at = when
    return row


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def fetch_all(client, auth_headers, application_id) -> dict[str, dict]:
    """The three responses that carry the detail, keyed by endpoint."""
    got = await client.get(detail_url(application_id), headers=auth_headers)
    staged = await client.post(
        stage_url(application_id), json={"stage": "in_review"}, headers=auth_headers
    )
    rejected = await client.post(
        reject_url(application_id), json={"reasons": ["other"]}, headers=auth_headers
    )
    for response in (got, staged, rejected):
        assert response.status_code == 200, response.text
    return {
        "detail": got.json(),
        "stage": staged.json(),
        "reject": rejected.json(),
    }


# --- null -----------------------------------------------------------------------------


async def test_detail_fit_is_null_when_the_cache_is_null(
    client, auth_headers, db_session, opening
):
    # spec 004 §8.2 · CA-F3-02-02
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    response = await client.get(detail_url(row.id), headers=auth_headers)
    assert response.status_code == 200, response.text
    assert "fit" in response.json()
    assert response.json()["fit"] is None


async def test_stage_and_reject_return_fit_null_when_the_cache_is_null(
    client, auth_headers, db_session, opening
):
    # spec 004 §8.2, plan P-16 (the key is present, with value null)
    row = await add_application(db_session, opening.id)
    await db_session.commit()
    responses = await fetch_all(client, auth_headers, row.id)
    for name, data in responses.items():
        assert "fit" in data, name
        assert data["fit"] is None, name


async def test_detail_fit_with_a_zero_score_is_an_object_not_null(
    client, auth_headers, db_session, opening
):
    # falsy edge: 0.00 is a stored score, so fit is not null (spec 004 §7.1, D)
    row = await add_application(db_session, opening.id)
    await set_cache(db_session, row, score="0.00", covers=False)
    await db_session.commit()
    data = (await client.get(detail_url(row.id), headers=auth_headers)).json()
    assert data["fit"] is not None
    assert data["fit"]["score"] == 0
    assert data["fit"]["covers_all_required_skills"] is False


# --- shape and cache --------------------------------------------------------------------


async def test_detail_fit_has_the_contract_shape_and_the_cached_values(
    client, auth_headers, db_session, opening, skills
):
    # spec 004 §8.2 · CA-F3-02-02, CA-F3-02-03: score and covers come from the cache
    row = await add_application(db_session, opening.id, github_username="octocat")
    db_session.add(evidence_at(row.id, skills["fastapi"], 1))
    db_session.add(evidence_at(row.id, skills["fastapi"], 2))
    await set_cache(db_session, row, score="67.86", covers=True)
    await db_session.commit()

    data = (await client.get(detail_url(row.id), headers=auth_headers)).json()
    fit = data["fit"]
    assert set(fit) == FIT_KEYS
    # the cached values, not what the evidence would give (fastapi alone is not 67.86)
    assert fit["score"] == 67.86
    assert isinstance(fit["score"], float)
    assert fit["covers_all_required_skills"] is True
    assert fit["computed_at"].startswith("2026-11-01T10:00:00")
    assert fit["required"] == {"covered": 1, "total": 2}
    assert fit["preferred"] == {"covered": 0, "total": 1}
    # required first, then preferred, by slug (spec 004 §7.1)
    assert [r["skill"]["slug"] for r in fit["requirements"]] == [
        "fastapi",
        "postgresql",
        "docker",
    ]
    first = fit["requirements"][0]
    assert set(first) == REQUIREMENT_KEYS
    assert set(first["skill"]) == {"slug", "name", "category"}
    assert first["requirement_type"] == "required"
    assert first["status"] == "met"
    assert first["repository_count"] == 2
    assert first["evidence_count"] == 2
    assert [set(e) for e in first["evidence"]] == [EVIDENCE_KEYS, EVIDENCE_KEYS]
    assert [r["requirement_type"] for r in fit["requirements"]] == [
        "required",
        "required",
        "preferred",
    ]


async def test_detail_fit_score_and_covers_are_the_cached_even_if_they_disagree_with_the_evidence(
    client, auth_headers, db_session, opening, skills
):
    # spec 004 §8.2: the cache wins (the command fixes stale ones, CA-F3-02-06)
    row = await add_application(db_session, opening.id)
    await set_cache(db_session, row, score="99.99", covers=True)
    await db_session.commit()
    fit = (await client.get(detail_url(row.id), headers=auth_headers)).json()["fit"]
    assert fit["score"] == 99.99
    assert fit["covers_all_required_skills"] is True
    assert fit["required"] == {"covered": 0, "total": 2}


async def test_detail_fit_declared_requirement_has_no_evidence_to_link(
    client, auth_headers, db_session, opening, skills
):
    # spec 004 §8.2 (declared state) · CA-F3-02-02
    row = await add_application(
        db_session, opening.id, declared_skill_ids=[skills["docker"]]
    )
    await set_cache(db_session, row, score="10.71", covers=False)
    await db_session.commit()
    fit = (await client.get(detail_url(row.id), headers=auth_headers)).json()["fit"]
    docker = next(r for r in fit["requirements"] if r["skill"]["slug"] == "docker")
    assert docker["status"] == "declared"
    assert docker["repository_count"] == 0
    assert docker["latest_activity_at"] is None
    assert docker["evidence_count"] == 0
    assert docker["evidence"] == []
    fastapi = next(r for r in fit["requirements"] if r["skill"]["slug"] == "fastapi")
    assert fastapi["status"] == "no_evidence"


async def test_detail_fit_evidence_is_cut_to_five_but_evidence_count_is_the_total(
    client, auth_headers, db_session, opening, skills
):
    # spec 004 §8.2, §7.1 order · CA-F3-02-03, CA-F3-02-08: the 5 kept are the first
    # by last_activity_at DESC with NULLs last. Rows 3 and 7 have no date.
    row = await add_application(db_session, opening.id, github_username="octocat")
    for n in (5, 2, 7, 0, 6, 3, 1, 4):  # inserted out of order on purpose
        when = None if n in (3, 7) else RECENT_ACTIVITY - timedelta(days=n)
        db_session.add(evidence_at(row.id, skills["fastapi"], n, when=when))
    await set_cache(db_session, row, score="50.00", covers=False)
    await db_session.commit()
    fit = (await client.get(detail_url(row.id), headers=auth_headers)).json()["fit"]
    fastapi = fit["requirements"][0]
    assert fastapi["skill"]["slug"] == "fastapi"
    assert [e["repository_full_name"] for e in fastapi["evidence"]] == [
        f"zq-owner/repo-{n}" for n in (0, 1, 2, 4, 5)
    ]
    assert fastapi["evidence_count"] == 8
    assert fastapi["repository_count"] == 8


async def test_detail_fit_with_exactly_five_evidence_items_is_not_cut(
    client, auth_headers, db_session, opening, skills
):
    # boundary of the cap of 5 (spec 004 §8.2)
    row = await add_application(db_session, opening.id, github_username="octocat")
    for n in range(5):
        db_session.add(evidence_at(row.id, skills["fastapi"], n))
    await set_cache(db_session, row)
    await db_session.commit()
    fastapi = (await client.get(detail_url(row.id), headers=auth_headers)).json()[
        "fit"
    ]["requirements"][0]
    assert len(fastapi["evidence"]) == 5
    assert fastapi["evidence_count"] == 5


async def test_detail_fit_evidence_of_other_skills_is_not_listed_under_a_requirement(
    client, auth_headers, db_session, opening, skills
):
    # evidence of a skill the opening does not ask for is ignored (spec 004 §7.1)
    row = await add_application(db_session, opening.id, github_username="octocat")
    db_session.add(evidence_at(row.id, skills["react"], 1))
    await set_cache(db_session, row)
    await db_session.commit()
    fit = (await client.get(detail_url(row.id), headers=auth_headers)).json()["fit"]
    assert len(fit["requirements"]) == 3
    assert all(r["evidence_count"] == 0 for r in fit["requirements"])


async def test_stage_and_reject_return_the_same_fit_as_the_detail(
    client, auth_headers, db_session, opening, skills
):
    # spec 004 plan P-16 · CA-F3-02-02
    row = await add_application(db_session, opening.id, github_username="octocat")
    for n in range(2):
        db_session.add(evidence_at(row.id, skills["fastapi"], n))
    await set_cache(db_session, row, score="42.50", covers=False)
    await db_session.commit()
    responses = await fetch_all(client, auth_headers, row.id)
    assert responses["detail"]["fit"] is not None
    assert responses["detail"]["fit"]["score"] == 42.5
    assert responses["stage"]["fit"] == responses["detail"]["fit"]
    assert responses["reject"]["fit"] == responses["detail"]["fit"]


# --- reference_time = fit_computed_at (spec 004 §7.3) -----------------------------------


async def test_detail_fit_states_do_not_change_when_the_clock_passes_the_recent_limit(
    client, auth_headers, db_session, opening, skills, monkeypatch
):
    # spec 004 §7.3 · CA-F3-02-05: the evidence was recent when the cache was
    # written; today it is older than the 12 months, and the state must not move.
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "1")
    computed_at = datetime.now(UTC) - timedelta(days=800)
    row = await add_application(db_session, opening.id, github_username="octocat")
    db_session.add(
        evidence_at(row.id, skills["fastapi"], 1, when=computed_at - timedelta(days=30))
    )
    await set_cache(
        db_session, row, score="38.46", covers=False, computed_at=computed_at
    )
    await db_session.commit()

    fit = (await client.get(detail_url(row.id), headers=auth_headers)).json()["fit"]
    fastapi = fit["requirements"][0]
    assert fastapi["skill"]["slug"] == "fastapi"
    assert fastapi["status"] == "met"
    assert fit["required"]["covered"] == 1
    assert fit["score"] == 38.46


async def test_detail_fit_evidence_already_old_at_computed_at_stays_partial(
    client, auth_headers, db_session, opening, skills, monkeypatch
):
    # the other side of §7.3: the reference is computed_at, not "always recent"
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "1")
    computed_at = datetime.now(UTC) - timedelta(days=100)
    row = await add_application(db_session, opening.id, github_username="octocat")
    db_session.add(
        evidence_at(
            row.id, skills["fastapi"], 1, when=computed_at - timedelta(days=500)
        )
    )
    await set_cache(
        db_session, row, score="19.23", covers=False, computed_at=computed_at
    )
    await db_session.commit()
    fit = (await client.get(detail_url(row.id), headers=auth_headers)).json()["fit"]
    assert fit["requirements"][0]["status"] == "partial"


@pytest.mark.parametrize("how", ["stage", "reject"])
async def test_stage_and_reject_use_computed_at_as_the_reference_time(
    client, auth_headers, db_session, opening, skills, monkeypatch, how
):
    # spec 004 §7.3, plan P-16
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "1")
    computed_at = datetime.now(UTC) - timedelta(days=800)
    row = await add_application(db_session, opening.id, github_username="octocat")
    db_session.add(
        evidence_at(row.id, skills["fastapi"], 1, when=computed_at - timedelta(days=30))
    )
    await set_cache(
        db_session, row, score="38.46", covers=False, computed_at=computed_at
    )
    await db_session.commit()
    if how == "stage":
        response = await client.post(
            stage_url(row.id), json={"stage": "in_review"}, headers=auth_headers
        )
    else:
        response = await client.post(
            reject_url(row.id), json={"reasons": ["other"]}, headers=auth_headers
        )
    assert response.status_code == 200, response.text
    assert response.json()["fit"]["requirements"][0]["status"] == "met"


# --- T-BE-04.01 · requirements loaded with the detail -----------------------------------


async def big_application(db_session, recruiter, skills, requirements=10, evidence=30):
    """Opening with ``requirements`` requirements and an application with
    ``evidence`` detected rows spread over them; the fit cache is set."""
    slugs = sorted(skills)[:requirements]
    opening = await create(
        db_session,
        recruiter,
        skills,
        requirements=[
            {
                "skill_id": str(skills[slug]),
                "requirement_type": "required" if i < 3 else "preferred",
            }
            for i, slug in enumerate(slugs)
        ],
    )
    from app.services import job_openings as job_openings_service

    await job_openings_service.publish(db_session, str(opening.id))
    row = await add_application(db_session, opening.id, github_username="octocat")
    for n in range(evidence):
        db_session.add(evidence_at(row.id, skills[slugs[n % len(slugs)]], n))
    await set_cache(db_session, row, score="50.00", covers=False)
    await db_session.commit()
    return row.id


async def test_repository_get_loads_requirements_with_their_skill(
    db_session, recruiter, skills
):
    # plan P-14 · CA-F3-02-12: lazy="raise" would fire if anything were missing
    application_id = await big_application(db_session, recruiter, skills, 4, 4)
    db_session.expunge_all()
    for for_update in (False, True):
        found = await applications_repository.get(
            db_session, application_id, for_update=for_update
        )
        requirements = found.job_opening.requirements
        assert len(requirements) == 4
        assert all(
            r.skill.slug and r.skill.name and r.skill.category for r in requirements
        )
        assert all(e.skill.slug for e in found.skill_evidence)
        db_session.expunge_all()


async def test_repository_get_issues_one_more_statement_than_before_for_requirements(
    db_session, recruiter, skills
):
    # plan P-14: "una consulta más" (selectinload of the requirements)
    application_id = await big_application(db_session, recruiter, skills, 10, 30)
    db_session.expunge_all()
    with count_statements(db_session) as statements:
        found = await applications_repository.get(db_session, application_id)
    assert len(found.job_opening.requirements) == 10
    assert len(found.skill_evidence) == 30
    # The fixture session opens a SAVEPOINT on the first statement after the
    # commit of big_application: it is not a query of the repository.
    queries = [s for s in statements if not s.lstrip().upper().startswith("SAVEPOINT")]
    assert len(queries) == 3, statements  # 003 P-14 alternative: 2, +1 here


async def test_detail_statements_do_not_grow_with_requirements_or_evidence(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 004 §16, risk 1 · CA-F3-02-12: no query per requirement or per evidence
    counts = []
    for requirements, evidence in ((2, 3), (10, 30)):
        application_id = await big_application(
            db_session, recruiter, skills, requirements, evidence
        )
        db_session.expunge_all()
        with count_statements(db_session) as statements:
            response = await client.get(
                detail_url(application_id), headers=auth_headers
            )
        assert response.status_code == 200, response.text
        assert len(response.json()["fit"]["requirements"]) == requirements
        counts.append(len(statements))
    assert counts[0] == counts[1], counts


async def test_detail_with_10_requirements_and_30_evidence_has_a_bounded_statement_count(
    client, auth_headers, db_session, recruiter, skills
):
    # absolute bound next to the relative one above: a per-item query would
    # push 40 statements in
    application_id = await big_application(db_session, recruiter, skills, 10, 30)
    db_session.expunge_all()
    with count_statements(db_session) as statements:
        response = await client.get(detail_url(application_id), headers=auth_headers)
    assert response.status_code == 200, response.text
    assert len(statements) <= 8, statements


@pytest.mark.parametrize("how", ["stage", "reject"])
async def test_stage_and_reject_statements_do_not_grow_with_requirements_or_evidence(
    client, auth_headers, db_session, recruiter, skills, how
):
    # spec 004 §16, plan P-16: same load (get(for_update=True)), no N+1
    counts = []
    for requirements, evidence in ((2, 3), (10, 30)):
        application_id = await big_application(
            db_session, recruiter, skills, requirements, evidence
        )
        db_session.expunge_all()
        with count_statements(db_session) as statements:
            if how == "stage":
                response = await client.post(
                    stage_url(application_id),
                    json={"stage": "in_review"},
                    headers=auth_headers,
                )
            else:
                response = await client.post(
                    reject_url(application_id),
                    json={"reasons": ["other"]},
                    headers=auth_headers,
                )
        assert response.status_code == 200, response.text
        assert len(response.json()["fit"]["requirements"]) == requirements
        counts.append(len(statements))
    assert counts[0] == counts[1], counts


# --- OpenAPI (CA-API-47) ----------------------------------------------------------------


def test_openapi_application_detail_declares_fit_as_nullable_fit_detail():
    # spec 004 §8.2 · CA-API-47
    schemas = app.openapi()["components"]["schemas"]
    fit = schemas["ApplicationDetail"]["properties"]["fit"]
    refs = [option.get("$ref") for option in fit["anyOf"]]
    assert "#/components/schemas/FitDetail" in refs
    assert {"type": "null"} in fit["anyOf"]
    assert "fit" in schemas["ApplicationDetail"]["required"]


def test_openapi_declares_the_fit_models_with_their_fields():
    # plan P-15 · CA-API-47
    schemas = app.openapi()["components"]["schemas"]
    assert set(schemas["FitDetail"]["properties"]) == FIT_KEYS
    for name in ("ApplicationSort", "EvidenceLevel", "MatchExplanation"):
        assert name in schemas
    assert set(schemas["FitCount"]["properties"]) == {"covered", "total"}
    assert set(schemas["FitRequirement"]["properties"]) == REQUIREMENT_KEYS
    status = schemas["FitRequirement"]["properties"]["status"]
    assert status["$ref"] == "#/components/schemas/MatchExplanation"
    items = schemas["FitRequirement"]["properties"]["evidence"]["items"]
    assert items["$ref"] == "#/components/schemas/EvidenceItem"
    skill = schemas["FitRequirement"]["properties"]["skill"]
    assert skill["$ref"] == "#/components/schemas/ProfileSkill"


# --- T-BE-04.03 · nothing from F3 in the tracking (spec 004 §8.3, CA-API-45) -------------

F3_NAMES = ("fit", "covers_all_required_skills")


async def test_tracking_json_has_no_fit_even_when_the_cache_is_filled(
    client, db_session, opening, skills
):
    # spec 004 §8.3 · CA-API-45 (RF-B-08, CA-B-08-02): the cache is there, the
    # candidate must not see it. The create flow is covered in test_fit_on_create.py.
    row = await add_application(db_session, opening.id, github_username="octocat")
    db_session.add(evidence_at(row.id, skills["fastapi"], 1))
    await set_cache(db_session, row, score="67.86", covers=True)
    await db_session.execute(
        update(Application)
        .where(Application.id == row.id)
        .values(tracking_token_hash=hash_session_token(TRACKING_TOKEN))
    )
    await db_session.commit()

    response = await client.get(
        "/v1/applications/tracking", headers={"X-Tracking-Token": TRACKING_TOKEN}
    )
    assert response.status_code == 200, response.text
    data = response.json()
    for name in ("fit", "fit_score", "covers_all_required_skills", "fit_computed_at"):
        assert name not in data
    text = response.text.lower()
    assert "fit" not in text
    assert "covers" not in text
    assert "67.86" not in text


def test_openapi_tracking_response_schema_has_no_f3_fields():
    # spec 004 §8.3 · CA-API-45: not in the published schema either
    schemas = app.openapi()["components"]["schemas"]
    tracking = schemas["ApplicationTracking"]
    assert not {"fit", "fit_score", "covers_all_required_skills"} & set(
        tracking["properties"]
    )
    operation = app.openapi()["paths"]["/v1/applications/tracking"]["get"]
    ok = operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert ok["$ref"] == "#/components/schemas/ApplicationTracking"


def test_openapi_tracking_schema_does_not_reach_the_fit_models():
    # CA-API-45: no nested model of the tracking response leads to F3 data
    schemas = app.openapi()["components"]["schemas"]
    seen: set[str] = set()
    pending = ["ApplicationTracking"]
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        text = str(schemas[name])
        for ref in {
            part.split("'")[0] for part in text.split("#/components/schemas/")[1:]
        }:
            pending.append(ref)  # noqa: PERF402
    assert not seen & {"FitDetail", "FitCount", "FitRequirement", "MatchExplanation"}
    for name in seen:
        assert not {"fit", "fit_score", "covers_all_required_skills"} & set(
            schemas[name].get("properties", {})
        ), name
