"""Recruiter list and detail with the spec 003 fields (T-BE-05.04).

Spec 003 §7.4, §9, §11.1, §11.3, §14, §16; CA-F1-04-01, 02, 03, CA-F1-07-04.
Real routes and database, authenticated as the recruiter. ``/stage`` and
``/reject`` carry the same fields; their value-level tests are T-BE-05.05.
"""

from datetime import UTC, datetime, timedelta
from urllib.parse import quote

import pytest

from app.main import app
from app.models import SkillEvidence
from app.models.enums import (
    AnalysisError,
    AnalysisStatus,
    CodeHostingProvider,
    EvidenceSource,
)
from tests.helpers import (
    DETAIL_KEYS,
    RECENT_ACTIVITY,
    add_application,
    count_statements,
    logged,
    published_opening,
)

USERNAME = "zq-pat-user"
VERIFIED_AT = datetime(2031, 2, 3, 4, 5, 6, tzinfo=UTC)
ACTIVITY = RECENT_ACTIVITY  # relative to now: the 12-month window must not expire
FINISHED_AT = ACTIVITY - timedelta(hours=1)
PROFILE_KEYS = {"account", "detected_skills", "declared_only_skills"}
DETECTED_KEYS = {
    "skill",
    "evidence_level",
    "verified_evidence_level",
    "repository_count",
    "last_activity_at",
    "evidence",
}
EVIDENCE_KEYS = {"repository_full_name", "repository_url", "file_path", "evidence_url"}


def detail_url(application_id) -> str:
    return f"/v1/recruiter/applications/{application_id}"


def list_url(opening_id) -> str:
    return f"/v1/recruiter/job-openings/{opening_id}/applications"


def evidence_row(application_id, skill_id, repo, path, activity=ACTIVITY):
    """Detected row. ``path=None`` is a language proof: the link is the repo."""
    base = f"https://github.com/{repo}"
    return SkillEvidence(
        application_id=application_id,
        skill_id=skill_id,
        source=EvidenceSource.DETECTED,
        provider=CodeHostingProvider.GITHUB,
        repository_full_name=repo,
        repository_url=base,
        file_path=path,
        # §7.4: encoded by segment; ``file_path`` stays as it is in the repo.
        evidence_url=(
            base if path is None else f"{base}/blob/main/{quote(path, safe='/')}"
        ),
        last_activity_at=activity,
    )


def queries(statements: list[str]) -> list[str]:
    """Without the test fixture's savepoint bookkeeping."""
    return [s for s in statements if "SAVEPOINT" not in s]


@pytest.fixture
async def opening(db_session, recruiter, skills):
    return await published_opening(db_session, recruiter, skills)


async def make(
    db_session,
    opening,
    skills,
    *,
    email="lucia@example.com",
    username=USERNAME,
    status=AnalysisStatus.COMPLETED,
    error=None,
    verified_at=None,
    declared=(),
    rows=(),
) -> str:
    """Application with its analysis state and evidence; commits.

    ``rows`` are ``(slug, repo, path)`` or ``(slug, repo, path, activity)``."""
    application = await add_application(
        db_session,
        opening.id,
        email,
        github_username=username,
        declared_skill_ids=[skills[slug] for slug in declared],
    )
    if username is not None:
        application.analysis_status = status
        application.analysis_error = error
        application.github_ownership_verified_at = verified_at
        if status in (AnalysisStatus.COMPLETED, AnalysisStatus.FAILED):
            application.analysis_finished_at = FINISHED_AT
    for slug, repo, path, *activity in rows:
        db_session.add(
            evidence_row(application.id, skills[slug], repo, path, *activity)
        )
    await db_session.commit()
    return str(application.id)


async def get_detail(client, auth_headers, application_id) -> dict:
    response = await client.get(detail_url(application_id), headers=auth_headers)
    assert response.status_code == 200, response.text
    return response.json()


# --- detail: completed ------------------------------------------------------------


async def test_detail_completed_has_the_new_fields_and_exact_shape(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §11.1, §11.3 · CA-F1-04-01
    application_id = await make(
        db_session,
        opening,
        skills,
        declared=["docker"],
        rows=[("python", "zq-owner/zq-one", "requirements.txt")],
    )
    data = await get_detail(client, auth_headers, application_id)
    assert set(data) == DETAIL_KEYS
    assert data["analysis_status"] == "completed"
    assert data["analysis_error"] is None
    assert datetime.fromisoformat(data["analysis_finished_at"]) == FINISHED_AT
    profile = data["verified_profile"]
    assert set(profile) == PROFILE_KEYS
    assert set(profile["account"]) == {
        "username",
        "ownership_status",
        "ownership_verified_at",
    }
    [python] = profile["detected_skills"]
    assert set(python) == DETECTED_KEYS
    assert set(python["skill"]) == {"slug", "name", "category"}
    [proof] = python["evidence"]
    assert set(proof) == EVIDENCE_KEYS


async def test_detail_orders_detected_skills_by_category_then_name(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §11.1 · CA-F1-04-01. Inserted out of order on purpose.
    rows = [
        (slug, "zq-owner/zq-one", "f.txt")
        for slug in ("docker", "postgresql", "fastapi", "python", "django")
    ]
    application_id = await make(db_session, opening, skills, rows=rows)
    profile = (await get_detail(client, auth_headers, application_id))[
        "verified_profile"
    ]
    assert [d["skill"]["slug"] for d in profile["detected_skills"]] == [
        "python",  # language
        "django",  # framework: Django before FastAPI
        "fastapi",
        "postgresql",  # database
        "docker",  # tool
    ]
    assert [d["skill"]["category"] for d in profile["detected_skills"]] == [
        "language",
        "framework",
        "framework",
        "database",
        "tool",
    ]


async def test_detail_levels_strong_and_weak_without_verified_account(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §9 · CA-F1-04-01: 2 repos + recent -> strong; 1 repo -> weak
    application_id = await make(
        db_session,
        opening,
        skills,
        rows=[
            ("python", "zq-owner/zq-one", "requirements.txt"),
            ("python", "zq-owner/zq-two", "pyproject.toml"),
            ("fastapi", "zq-owner/zq-one", "requirements.txt"),
        ],
    )
    profile = (await get_detail(client, auth_headers, application_id))[
        "verified_profile"
    ]
    assert profile["account"]["ownership_status"] == "not_verified"
    assert profile["account"]["ownership_verified_at"] is None
    python, fastapi = profile["detected_skills"]
    assert (python["evidence_level"], python["repository_count"]) == ("strong", 2)
    assert (fastapi["evidence_level"], fastapi["repository_count"]) == ("weak", 1)
    assert python["verified_evidence_level"] is None
    assert fastapi["verified_evidence_level"] is None
    assert datetime.fromisoformat(python["last_activity_at"]) == ACTIVITY


async def test_detail_with_a_verified_account_has_both_levels_and_the_date(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §9, §11.1
    application_id = await make(
        db_session,
        opening,
        skills,
        verified_at=VERIFIED_AT,
        rows=[
            ("python", "zq-owner/zq-one", "requirements.txt"),
            ("python", "zq-owner/zq-two", "pyproject.toml"),
            ("fastapi", "zq-owner/zq-one", "requirements.txt"),
        ],
    )
    profile = (await get_detail(client, auth_headers, application_id))[
        "verified_profile"
    ]
    assert profile["account"]["username"] == USERNAME
    assert profile["account"]["ownership_status"] == "verified"
    assert (
        datetime.fromisoformat(profile["account"]["ownership_verified_at"])
        == VERIFIED_AT
    )
    python, fastapi = profile["detected_skills"]
    assert python["verified_evidence_level"] == "strong"
    assert fastapi["verified_evidence_level"] == "weak"  # present, not null


async def test_detail_shows_at_most_five_proofs_from_the_most_recent_repos(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §11.1 (H-33) · CA-F1-04-01. Repo N is N days older than repo 0.
    rows = [
        ("python", f"zq-owner/zq-repo{n}", "req.txt", ACTIVITY - timedelta(days=n))
        for n in (3, 6, 0, 5, 1, 4, 2)
    ]
    application_id = await make(db_session, opening, skills, rows=rows)
    [python] = (await get_detail(client, auth_headers, application_id))[
        "verified_profile"
    ]["detected_skills"]
    assert python["repository_count"] == 7  # the total, not the shown
    assert [p["repository_full_name"] for p in python["evidence"]] == [
        f"zq-owner/zq-repo{n}" for n in range(5)
    ]


async def test_detail_links_a_file_proof_to_the_file_and_a_language_to_the_repo(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §7.4: language -> file_path null, evidence_url = the repo
    application_id = await make(
        db_session,
        opening,
        skills,
        rows=[
            ("python", "zq-owner/zq-one", None),
            ("fastapi", "zq-owner/zq-one", "app/req uirements.txt"),
        ],
    )
    python, fastapi = (await get_detail(client, auth_headers, application_id))[
        "verified_profile"
    ]["detected_skills"]
    assert python["evidence"] == [
        {
            "repository_full_name": "zq-owner/zq-one",
            "repository_url": "https://github.com/zq-owner/zq-one",
            "file_path": None,
            "evidence_url": "https://github.com/zq-owner/zq-one",
        }
    ]
    assert fastapi["evidence"] == [
        {
            "repository_full_name": "zq-owner/zq-one",
            "repository_url": "https://github.com/zq-owner/zq-one",
            "file_path": "app/req uirements.txt",
            "evidence_url": (
                "https://github.com/zq-owner/zq-one/blob/main/app/req%20uirements.txt"
            ),
        }
    ]


async def test_detail_skill_without_activity_date_has_null_date_and_weak_level(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §9: no known activity is never "recent"; the date stays null
    application_id = await make(
        db_session,
        opening,
        skills,
        rows=[
            ("python", "zq-owner/zq-one", "a.txt", None),
            ("python", "zq-owner/zq-two", "b.txt", None),
        ],
    )
    [python] = (await get_detail(client, auth_headers, application_id))[
        "verified_profile"
    ]["detected_skills"]
    assert python["last_activity_at"] is None
    assert python["evidence_level"] == "weak"
    assert python["repository_count"] == 2


async def test_detail_completed_without_evidence_has_empty_lists_not_null(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §11.1: always this shape; [] is a value, not null
    application_id = await make(db_session, opening, skills)
    data = await get_detail(client, auth_headers, application_id)
    profile = data["verified_profile"]
    assert profile["detected_skills"] == []
    assert profile["declared_only_skills"] == []
    assert profile["account"]["username"] == USERNAME
    assert data["declared_skills"] == []


# --- detail: declared vs detected ---------------------------------------------------


async def test_detail_declared_and_detected_skill_is_not_repeated(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §11.1 · CA-F1-07-04 (and CA-F1-07-03)
    application_id = await make(
        db_session,
        opening,
        skills,
        declared=["python", "docker"],
        rows=[("python", "zq-owner/zq-one", "requirements.txt")],
    )
    data = await get_detail(client, auth_headers, application_id)
    profile = data["verified_profile"]
    assert [d["skill"]["slug"] for d in profile["detected_skills"]] == ["python"]
    assert profile["declared_only_skills"] == [
        {"slug": "docker", "name": "Docker", "category": "tool"}
    ]
    # declared_skills keeps its 002 shape and lists all of them
    assert {s["slug"] for s in data["declared_skills"]} == {"python", "docker"}
    assert all(set(s) == {"slug", "name"} for s in data["declared_skills"])


# --- detail: not completed ----------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (AnalysisStatus.PENDING, None),
        (AnalysisStatus.RUNNING, None),
        (AnalysisStatus.FAILED, AnalysisError.RATE_LIMITED),
    ],
)
async def test_detail_not_completed_has_no_detected_skills_and_declared_stay(
    client, auth_headers, db_session, opening, skills, status, error
):
    # spec 003 §11.1 · CA-F1-04-02, CA-F1-07-04. Stray rows must stay hidden, and
    # the declared python is then declared-only (it is not shown as detected).
    application_id = await make(
        db_session,
        opening,
        skills,
        status=status,
        error=error,
        declared=["python", "docker"],
        rows=[("python", "zq-owner/zq-repo", "req.txt")],
    )
    data = await get_detail(client, auth_headers, application_id)
    assert data["analysis_status"] == status.value
    assert data["analysis_error"] == (error.value if error else None)
    profile = data["verified_profile"]
    assert profile["detected_skills"] == []
    assert [s["slug"] for s in profile["declared_only_skills"]] == ["python", "docker"]
    assert profile["account"]["username"] == USERNAME


async def test_detail_failed_returns_reason_and_finish_date(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §6.3, §11.3
    application_id = await make(
        db_session,
        opening,
        skills,
        status=AnalysisStatus.FAILED,
        error=AnalysisError.NETWORK_ERROR,
    )
    data = await get_detail(client, auth_headers, application_id)
    assert data["analysis_status"] == "failed"
    assert data["analysis_error"] == "network_error"
    assert datetime.fromisoformat(data["analysis_finished_at"]) == FINISHED_AT


@pytest.mark.parametrize("status", [AnalysisStatus.PENDING, AnalysisStatus.RUNNING])
async def test_detail_in_progress_has_null_error_and_finish_date(
    client, auth_headers, db_session, opening, skills, status
):
    # spec 003 §11.3
    application_id = await make(db_session, opening, skills, status=status)
    data = await get_detail(client, auth_headers, application_id)
    assert data["analysis_error"] is None
    assert data["analysis_finished_at"] is None


async def test_detail_without_account_has_a_profile_with_null_account(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §11.1 · CA-F1-04-05 (the database does not accept "" as username)
    application_id = await make(
        db_session, opening, skills, username=None, declared=["docker"]
    )
    data = await get_detail(client, auth_headers, application_id)
    assert set(data) == DETAIL_KEYS
    assert data["analysis_status"] == "not_applicable"
    assert data["analysis_error"] is None
    assert data["analysis_finished_at"] is None
    profile = data["verified_profile"]
    assert profile["account"] is None
    assert profile["detected_skills"] == []
    assert [s["slug"] for s in profile["declared_only_skills"]] == ["docker"]


# --- /stage and /reject carry the same fields (T-BE-05.05) ------------------------

ACTIONS = [
    pytest.param("stage", {"stage": "in_review"}, id="stage"),
    pytest.param("reject", {"reasons": ["other"]}, id="reject"),
]


async def act(client, auth_headers, application_id, action, body) -> dict:
    response = await client.post(
        f"/v1/recruiter/applications/{application_id}/{action}",
        json=body,
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize(("action", "body"), ACTIONS)
async def test_stage_and_reject_return_the_completed_analysis_and_detected_skills(
    client, auth_headers, db_session, opening, skills, action, body
):
    # spec 003 §11.1, §11.3 · CA-F1-04-06
    application_id = await make(
        db_session,
        opening,
        skills,
        verified_at=VERIFIED_AT,
        declared=["docker"],
        rows=[("python", "zq-owner/zq-one", "requirements.txt")],
    )
    data = await act(client, auth_headers, application_id, action, body)
    assert data["analysis_status"] == "completed"
    assert data["analysis_error"] is None
    assert datetime.fromisoformat(data["analysis_finished_at"]) == FINISHED_AT
    profile = data["verified_profile"]
    assert profile["account"]["username"] == USERNAME
    assert profile["account"]["ownership_status"] == "verified"
    [python] = profile["detected_skills"]
    assert python["skill"]["slug"] == "python"
    assert python["evidence_level"] == "weak"  # one repository
    assert python["verified_evidence_level"] == "weak"
    assert python["repository_count"] == 1
    assert datetime.fromisoformat(python["last_activity_at"]) == ACTIVITY
    assert python["evidence"] == [
        {
            "repository_full_name": "zq-owner/zq-one",
            "repository_url": "https://github.com/zq-owner/zq-one",
            "file_path": "requirements.txt",
            "evidence_url": "https://github.com/zq-owner/zq-one/blob/main/requirements.txt",
        }
    ]
    assert [s["slug"] for s in profile["declared_only_skills"]] == ["docker"]


@pytest.mark.parametrize(("action", "body"), ACTIONS)
async def test_stage_and_reject_return_the_failed_analysis_reason(
    client, auth_headers, db_session, opening, skills, action, body
):
    # spec 003 §6.3, §11.3 · CA-F1-04-06. Stray evidence stays hidden.
    application_id = await make(
        db_session,
        opening,
        skills,
        status=AnalysisStatus.FAILED,
        error=AnalysisError.RATE_LIMITED,
        rows=[("python", "zq-owner/zq-one", "requirements.txt")],
    )
    data = await act(client, auth_headers, application_id, action, body)
    assert data["analysis_status"] == "failed"
    assert data["analysis_error"] == "rate_limited"
    assert datetime.fromisoformat(data["analysis_finished_at"]) == FINISHED_AT
    assert data["verified_profile"]["detected_skills"] == []


# --- detail: queries and logs -------------------------------------------------------


async def test_detail_does_not_add_queries_per_skill_or_proof(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §21, plan P-14: evidence and skills load with the application
    few = await make(
        db_session,
        opening,
        skills,
        email="few@example.com",
        rows=[("python", "zq-owner/zq-one", "a.txt")],
    )
    many = await make(
        db_session,
        opening,
        skills,
        email="many@example.com",
        declared=["docker", "git"],
        rows=[
            (slug, f"zq-owner/zq-repo{n}", "a.txt")
            for slug in ("python", "fastapi", "postgresql", "redis")
            for n in range(3)
        ],
    )
    db_session.expire_all()
    with count_statements(db_session) as few_statements:
        await get_detail(client, auth_headers, few)
    db_session.expire_all()
    with count_statements(db_session) as many_statements:
        await get_detail(client, auth_headers, many)
    assert len(queries(many_statements)) == len(queries(few_statements))


async def test_detail_does_not_log_users_repos_paths_or_links(
    client, auth_headers, db_session, opening, skills, caplog, debug_logging
):
    # spec 003 §14, 002 §12
    application_id = await make(
        db_session,
        opening,
        skills,
        verified_at=VERIFIED_AT,
        rows=[("python", "zq-owner/zq-repo", "secret-req.txt")],
    )
    caplog.clear()
    await get_detail(client, auth_headers, application_id)
    text = logged(caplog)
    for leaked in (
        USERNAME,
        "zq-owner",
        "zq-repo",
        "secret-req.txt",
        "github.com",
        "lucia@example.com",
    ):
        assert leaked.lower() not in text, leaked


# --- list ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (AnalysisStatus.PENDING, None),
        (AnalysisStatus.RUNNING, None),
        (AnalysisStatus.COMPLETED, None),
        (AnalysisStatus.FAILED, AnalysisError.NETWORK_ERROR),
    ],
)
async def test_list_items_have_the_analysis_status(
    client, auth_headers, db_session, opening, skills, status, error
):
    # spec 003 §11.3 · CA-F1-04-03
    await make(db_session, opening, skills, status=status, error=error)
    response = await client.get(list_url(opening.id), headers=auth_headers)
    assert response.status_code == 200, response.text
    [item] = response.json()["items"]
    assert item["analysis_status"] == status.value
    assert set(item) == {
        "id",
        "candidate_name",
        "created_at",
        "stage",
        "github_username",
        "analysis_status",
        # spec 004 §8.1
        "fit_score",
        "covers_all_required_skills",
        "feedback_overdue",  # spec 005 RF-F6-05.1
    }


async def test_list_item_without_account_is_not_applicable(
    client, auth_headers, db_session, opening, skills
):
    # spec 003 §6.1, §11.3 · CA-F1-04-03
    await make(db_session, opening, skills, username=None)
    [item] = (await client.get(list_url(opening.id), headers=auth_headers)).json()[
        "items"
    ]
    assert item["analysis_status"] == "not_applicable"


async def test_list_does_not_load_evidence_nor_add_queries(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 003 §11.3, plan §6.1: no new relations in the list
    plain = await published_opening(db_session, recruiter, skills)
    rich = await published_opening(db_session, recruiter, skills)
    await make(db_session, plain, skills, email="p0@example.com")
    for n in range(3):
        await make(
            db_session,
            rich,
            skills,
            email=f"r{n}@example.com",
            declared=["docker"],
            rows=[("python", "zq-owner/zq-one", "a.txt")],
        )
    plain_url, rich_url = list_url(plain.id), list_url(rich.id)
    db_session.expire_all()
    with count_statements(db_session) as plain_statements:
        await client.get(plain_url, headers=auth_headers)
    db_session.expire_all()
    with count_statements(db_session) as rich_statements:
        response = await client.get(rich_url, headers=auth_headers)
    assert response.json()["total"] == 3
    assert len(queries(rich_statements)) == len(queries(plain_statements))
    assert not [s for s in rich_statements if "skill_evidence" in s], rich_statements
    assert "verified_profile" not in response.text
    assert "zq-owner" not in response.text


# --- contract -----------------------------------------------------------------------


def _schemas() -> dict:
    return app.openapi()["components"]["schemas"]


def _ref(name: str) -> dict:
    return {"$ref": f"#/components/schemas/{name}"}


def test_openapi_application_summary_has_a_required_analysis_status():
    # spec 003 plan §6.1
    schema = _schemas()["ApplicationSummary"]
    assert schema["properties"]["analysis_status"] == _ref("AnalysisStatus")
    assert "analysis_status" in schema["required"]


def test_openapi_application_detail_has_the_analysis_fields_and_profile():
    # spec 003 plan §6.1, §6.3
    schema = _schemas()["ApplicationDetail"]
    properties = schema["properties"]
    assert set(properties) == DETAIL_KEYS
    assert set(schema["required"]) == DETAIL_KEYS
    assert properties["analysis_status"] == _ref("AnalysisStatus")
    assert properties["verified_profile"] == _ref("RecruiterVerifiedProfile")
    assert _ref("AnalysisError") in properties["analysis_error"]["anyOf"]
    assert {"type": "null"} in properties["analysis_error"]["anyOf"]
    finished = properties["analysis_finished_at"]["anyOf"]
    assert {"type": "string", "format": "date-time"} in finished
    assert {"type": "null"} in finished


def test_openapi_recruiter_verified_profile_has_the_spec_shape():
    # spec 003 §11.1, plan §6.3
    schemas = _schemas()
    profile = schemas["RecruiterVerifiedProfile"]
    assert set(profile["properties"]) == PROFILE_KEYS
    assert set(profile["required"]) == PROFILE_KEYS
    account = profile["properties"]["account"]["anyOf"]
    assert _ref("RecruiterAccount") in account
    assert {"type": "null"} in account
    assert profile["properties"]["detected_skills"]["items"] == _ref(
        "RecruiterDetectedSkill"
    )
    assert profile["properties"]["declared_only_skills"]["items"] == _ref(
        "ProfileSkill"
    )
    detected_skill = schemas["RecruiterDetectedSkill"]
    assert set(detected_skill["properties"]) == DETECTED_KEYS
    assert set(detected_skill["required"]) == DETECTED_KEYS
    assert detected_skill["properties"]["evidence"]["items"] == _ref("EvidenceItem")
    item = schemas["EvidenceItem"]
    assert set(item["properties"]) == EVIDENCE_KEYS
    assert set(item["required"]) == EVIDENCE_KEYS
    assert {"type": "null"} in item["properties"]["file_path"]["anyOf"]
    assert set(schemas["RecruiterAccount"]["required"]) == {
        "username",
        "ownership_status",
        "ownership_verified_at",
    }


# --- /stage and /reject re-read the evidence after the commit -----------------------


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("stage", {"stage": "in_review"}),
        ("reject", {"reasons": ["other"], "internal_note": None}),
    ],
)
async def test_stage_and_reject_return_the_full_profile_after_the_commit(
    client, auth_headers, db_session, opening, skills, path, body
):
    # The response is built from a re-read after the commit (spec 003 §11.1).
    application_id = await make(
        db_session,
        opening,
        skills,
        verified_at=VERIFIED_AT,
        rows=[("python", "zq-owner/zq-one", "requirements.txt")],
    )
    response = await client.post(
        f"{detail_url(application_id)}/{path}", json=body, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["analysis_status"] == "completed"
    assert datetime.fromisoformat(data["analysis_finished_at"]) == FINISHED_AT
    profile = data["verified_profile"]
    assert profile["account"]["username"] == USERNAME
    assert [p["file_path"] for p in profile["detected_skills"][0]["evidence"]] == [
        "requirements.txt"
    ]
