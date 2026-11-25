"""Contract of create (201) and tracking with the spec 003 fields (T-BE-05.03).

Spec 003 §8.1, §11.2, §11.3, §14, §16; CA-F1-06-01, CA-F1-04-02, CA-F1-04-04,
CA-F1-04-05. Real routes and database; only the account check is a double.
"""

import re
from datetime import UTC, datetime

import pytest

from app.main import app
from app.models.enums import AnalysisError, AnalysisStatus
from tests.helpers import (
    NAME,
    RECENT_ACTIVITY,
    OpeningRef,
    body,
    detected,
    logged,
    published_opening,
    stored,
    url,
)

TRACKING_URL = "/v1/applications/tracking"
TRACKING_HEADER = "X-Tracking-Token"
CODE_FORMAT = re.compile(r"^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{2}$")
USERNAME = "zq-pat-user"
VERIFIED_AT = datetime(2031, 2, 3, 4, 5, 6, tzinfo=UTC)
CANDIDATE_PROFILE_KEYS = {"account", "detected_skills", "declared_only_skills"}
TRACKING_KEYS = {
    "job_opening",
    "applied_at",
    "stage",
    "declared_skills",
    "analysis_status",
    "analysis_error",
    "ownership_challenge_code",
    "verified_profile",
    "feedback",  # spec 005 RF-F6-04.10
}


@pytest.fixture
async def opening(db_session, recruiter, skills):
    job_opening = await published_opening(db_session, recruiter, skills)
    return OpeningRef(id=job_opening.id, title=job_opening.title)


async def apply(client, opening, **overrides) -> dict:
    response = await client.post(url(opening.id), json=body(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


async def track(client, token):
    return await client.get(TRACKING_URL, headers={TRACKING_HEADER: token})


async def seed(
    db_session,
    opening,
    skills,
    *,
    status=AnalysisStatus.COMPLETED,
    error=None,
    rows=(),
    verified_at=None,
):
    """Set the analysis state of the only application and add detected rows.

    ``rows`` are ``(slug, repo, path)``. Commits, like the analysis does."""
    [saved] = await stored(db_session, opening.id)
    saved.analysis_status = status
    saved.analysis_error = error
    saved.github_ownership_verified_at = verified_at
    for slug, repo, path in rows:
        db_session.add(detected(saved.id, skills[slug], repo, path))
    await db_session.commit()
    return saved


# --- 201 ------------------------------------------------------------------------


async def test_create_with_an_account_returns_the_ownership_challenge_code(
    client, verifier, opening, db_session
):
    # spec 003 §8.1, §11.3 · CA-F1-06-01
    data = await apply(client, opening)
    assert set(data) == {
        "application_id",
        "tracking_token",
        "job_opening",
        "ownership_challenge_code",
    }
    code = data["ownership_challenge_code"]
    assert CODE_FORMAT.fullmatch(code)
    assert "nexotech" not in code.lower()
    [saved] = await stored(db_session, opening.id)
    assert saved.ownership_challenge_code == code


@pytest.mark.parametrize("username", [None, ""])
async def test_create_without_an_account_returns_a_null_code(
    client, verifier, opening, skills, username
):
    # spec 003 §11.3 · CA-F1-06-01. "" is the falsy non-None way to say "none".
    data = await apply(
        client,
        opening,
        github_username=username,
        repo_analysis_consent=False,
        declared_skill_ids=[str(skills["docker"])],
    )
    assert "ownership_challenge_code" in data
    assert data["ownership_challenge_code"] is None


async def test_each_application_gets_its_own_code(client, verifier, opening):
    # spec 003 §8.3 (per application, H-17)
    first = await apply(client, opening)
    second = await apply(client, opening, candidate_email="otra@example.com")
    assert first["ownership_challenge_code"] != second["ownership_challenge_code"]


# --- tracking: new fields ---------------------------------------------------------


async def test_tracking_with_an_account_in_pending_has_an_empty_profile(
    client, verifier, opening, db_session, skills
):
    # spec 003 §11.2, §11.3 · CA-F1-04-02, CA-F1-04-05
    created = await apply(client, opening, declared_skill_ids=[str(skills["docker"])])
    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == TRACKING_KEYS
    assert data["analysis_status"] == "pending"
    assert data["analysis_error"] is None
    assert data["ownership_challenge_code"] == created["ownership_challenge_code"]
    profile = data["verified_profile"]
    assert set(profile) == CANDIDATE_PROFILE_KEYS
    assert profile["account"] == {"ownership_status": "not_verified"}
    assert profile["detected_skills"] == []
    assert [s["slug"] for s in profile["declared_only_skills"]] == ["docker"]
    assert set(profile["declared_only_skills"][0]) == {"slug", "name", "category"}
    assert profile["declared_only_skills"][0]["category"] == "tool"
    # declared_skills keeps its 002 shape
    assert data["declared_skills"] == [{"slug": "docker", "name": "Docker"}]


@pytest.mark.parametrize("status", [AnalysisStatus.PENDING, AnalysisStatus.RUNNING])
async def test_tracking_hides_stored_evidence_until_completed(
    client, verifier, opening, db_session, skills, status
):
    # spec 003 §11.1 (detected_skills is [] until completed) · CA-F1-04-02
    created = await apply(client, opening)
    await seed(
        db_session,
        opening,
        skills,
        status=status,
        rows=[("python", "zq-owner/zq-repo", "req.txt")],
    )
    data = (await track(client, created["tracking_token"])).json()
    assert data["analysis_status"] == status.value
    assert data["verified_profile"]["detected_skills"] == []


async def test_tracking_completed_returns_levels_and_order_of_the_candidate_profile(
    client, verifier, opening, db_session, skills
):
    # spec 003 §9, §11.2 · CA-F1-04-04, CA-F1-07-03
    created = await apply(
        client,
        opening,
        declared_skill_ids=[str(skills["docker"]), str(skills["python"])],
    )
    await seed(
        db_session,
        opening,
        skills,
        rows=[  # inserted out of order on purpose
            ("fastapi", "zq-owner/zq-one", "requirements.txt"),
            ("python", "zq-owner/zq-one", "requirements.txt"),
            ("python", "zq-owner/zq-two", "pyproject.toml"),
        ],
    )
    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["analysis_status"] == "completed"
    assert data["analysis_error"] is None
    profile = data["verified_profile"]
    assert profile["account"] == {"ownership_status": "not_verified"}
    python, fastapi = profile["detected_skills"]  # language before framework
    assert python["skill"]["slug"] == "python"
    assert python["skill"]["category"] == "language"
    assert python["evidence_level"] == "strong"  # 2 repos, recent activity
    assert python["verified_evidence_level"] is None  # account not verified
    assert python["repository_count"] == 2
    assert datetime.fromisoformat(python["last_activity_at"]) == RECENT_ACTIVITY
    assert fastapi["skill"]["slug"] == "fastapi"
    assert fastapi["evidence_level"] == "weak"  # one repo
    assert fastapi["repository_count"] == 1
    for skill in (python, fastapi):
        assert set(skill) == {
            "skill",
            "evidence_level",
            "verified_evidence_level",
            "repository_count",
            "last_activity_at",
        }
    # detected wins over declared; declared_skills still lists both
    assert [s["slug"] for s in profile["declared_only_skills"]] == ["docker"]
    assert {s["slug"] for s in data["declared_skills"]} == {"docker", "python"}


async def test_tracking_with_a_verified_account_shows_both_levels_and_no_date(
    client, verifier, opening, db_session, skills
):
    # spec 003 §9, §11.2
    created = await apply(client, opening)
    await seed(
        db_session,
        opening,
        skills,
        verified_at=VERIFIED_AT,
        rows=[
            ("python", "zq-owner/zq-one", "requirements.txt"),
            ("python", "zq-owner/zq-two", "pyproject.toml"),
        ],
    )
    profile = (await track(client, created["tracking_token"])).json()[
        "verified_profile"
    ]
    assert profile["account"] == {"ownership_status": "verified"}
    [python] = profile["detected_skills"]
    assert python["evidence_level"] == "strong"
    assert python["verified_evidence_level"] == "strong"


async def test_tracking_failed_returns_the_reason_and_an_empty_profile(
    client, verifier, opening, db_session, skills
):
    # spec 003 §6.3, §11.3 · CA-F1-04-02
    created = await apply(client, opening, declared_skill_ids=[str(skills["docker"])])
    await seed(
        db_session,
        opening,
        skills,
        status=AnalysisStatus.FAILED,
        error=AnalysisError.RATE_LIMITED,
        rows=[("python", "zq-owner/zq-repo", "req.txt")],
    )
    data = (await track(client, created["tracking_token"])).json()
    assert data["analysis_status"] == "failed"
    assert data["analysis_error"] == "rate_limited"
    profile = data["verified_profile"]
    assert profile["detected_skills"] == []
    assert [s["slug"] for s in profile["declared_only_skills"]] == ["docker"]


@pytest.mark.parametrize("username", [None, ""])
async def test_tracking_without_an_account_has_a_profile_with_null_account(
    client, verifier, opening, skills, username
):
    # spec 003 §11.1, §11.3 · CA-F1-04-05
    created = await apply(
        client,
        opening,
        github_username=username,
        repo_analysis_consent=False,
        declared_skill_ids=[str(skills["docker"])],
    )
    response = await track(client, created["tracking_token"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == TRACKING_KEYS
    assert data["analysis_status"] == "not_applicable"
    assert data["analysis_error"] is None
    assert data["ownership_challenge_code"] is None
    profile = data["verified_profile"]
    assert set(profile) == CANDIDATE_PROFILE_KEYS
    assert profile["account"] is None
    assert profile["detected_skills"] == []
    assert [s["slug"] for s in profile["declared_only_skills"]] == ["docker"]


async def test_tracking_without_an_account_ignores_stray_detected_rows(
    client, verifier, opening, db_session, skills
):
    # spec 003 §11.1: no account, no detected skills, even if rows exist
    created = await apply(
        client,
        opening,
        github_username=None,
        repo_analysis_consent=False,
        declared_skill_ids=[str(skills["docker"])],
    )
    [saved] = await stored(db_session, opening.id)
    db_session.add(detected(saved.id, skills["python"]))
    await db_session.commit()
    profile = (await track(client, created["tracking_token"])).json()[
        "verified_profile"
    ]
    assert profile["account"] is None
    assert profile["detected_skills"] == []


# --- privacy ----------------------------------------------------------------------

FORBIDDEN_TEXT = (
    USERNAME,
    "zq-owner",
    "zq-repo",
    "req.txt",
    "github.com",
    "http",
    "2031-02-03",
    "lucia@example.com",
    NAME.lower(),
)
FORBIDDEN_KEYS = {
    "username",
    "github_username",
    "ownership_verified_at",
    "github_ownership_verified_at",
    "evidence",
    "evidence_url",
    "repository_url",
    "repository_full_name",
    "file_path",
}


def all_keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from all_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from all_keys(item)


@pytest.mark.parametrize("verified", [False, True])
async def test_create_and_tracking_bodies_leak_no_user_repo_link_or_date(
    client, verifier, opening, db_session, skills, verified
):
    # spec 003 §11.2, §14 · CA-F1-04-04, CA-F1-04-05 (D4)
    created = await client.post(url(opening.id), json=body(github_username=USERNAME))
    assert created.status_code == 201
    token = created.json()["tracking_token"]
    await seed(
        db_session,
        opening,
        skills,
        verified_at=VERIFIED_AT if verified else None,
        rows=[
            ("python", "zq-owner/zq-repo", "req.txt"),
            ("python", "zq-owner/zq-other", "req.txt"),
        ],
    )
    tracking = await track(client, token)
    assert tracking.status_code == 200
    assert tracking.json()["verified_profile"]["detected_skills"]  # not vacuous
    for response in (created, tracking):
        text = response.text.lower()
        for leaked in FORBIDDEN_TEXT:
            assert leaked.lower() not in text, (leaked, response.url)
        assert set(all_keys(response.json())) & FORBIDDEN_KEYS == set()


# --- logs -------------------------------------------------------------------------


async def test_create_and_tracking_do_not_log_the_code_or_the_evidence(
    client, verifier, opening, db_session, skills, caplog, debug_logging
):
    # spec 003 §14: neither the verification code, repos nor paths in the log
    caplog.clear()
    created = await client.post(url(opening.id), json=body(github_username=USERNAME))
    code = created.json()["ownership_challenge_code"]
    await seed(
        db_session,
        opening,
        skills,
        rows=[("python", "zq-owner/zq-repo", "req.txt")],
    )
    await track(client, created.json()["tracking_token"])
    text = logged(caplog)
    for leaked in (code, "zq-owner", "zq-repo", "req.txt", "github.com"):
        assert leaked.lower() not in text


# --- contract ---------------------------------------------------------------------


def _schemas() -> dict:
    return app.openapi()["components"]["schemas"]


def _ref(name: str) -> dict:
    return {"$ref": f"#/components/schemas/{name}"}


def _is_nullable_string(schema: dict) -> bool:
    options = schema.get("anyOf", [])
    return {"type": "string"} in options and {"type": "null"} in options


def test_openapi_application_created_has_the_nullable_code():
    # spec 003 plan §6.1
    schema = _schemas()["ApplicationCreated"]
    assert _is_nullable_string(schema["properties"]["ownership_challenge_code"])
    assert "ownership_challenge_code" in schema["required"]


def test_openapi_application_tracking_has_the_new_fields():
    # spec 003 plan §6.1, §6.3
    schema = _schemas()["ApplicationTracking"]
    properties = schema["properties"]
    assert set(properties) == TRACKING_KEYS
    assert set(schema["required"]) == TRACKING_KEYS
    assert properties["verified_profile"] == _ref("CandidateVerifiedProfile")
    assert properties["analysis_status"] == _ref("AnalysisStatus")
    assert {"$ref": "#/components/schemas/AnalysisError"} in properties[
        "analysis_error"
    ]["anyOf"]
    assert {"type": "null"} in properties["analysis_error"]["anyOf"]
    assert _is_nullable_string(properties["ownership_challenge_code"])
    schemas = _schemas()
    assert set(schemas["AnalysisStatus"]["enum"]) == {s.value for s in AnalysisStatus}
    assert set(schemas["AnalysisError"]["enum"]) == {e.value for e in AnalysisError}


def test_openapi_candidate_profile_publishes_no_evidence_fields():
    # spec 003 §11.2, plan §6.3: a field that never arrives is not in the contract
    schemas = _schemas()
    detected_props = set(schemas["CandidateDetectedSkill"]["properties"])
    assert "evidence" not in detected_props
    assert set(schemas["CandidateAccount"]["properties"]) == {"ownership_status"}
    assert set(schemas["CandidateVerifiedProfile"]["properties"]) == (
        CANDIDATE_PROFILE_KEYS
    )


def test_openapi_tracking_route_still_returns_application_tracking():
    responses = app.openapi()["paths"][TRACKING_URL]["get"]["responses"]
    assert responses["200"]["content"]["application/json"]["schema"] == _ref(
        "ApplicationTracking"
    )
