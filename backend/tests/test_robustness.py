"""Phase 6: HTML, login rate limit, public filters and secrets in logs."""

import logging
from datetime import UTC, datetime, timedelta

import pytest

from app.core.exceptions import InvalidCredentialsException, TooManyAttemptsException
from app.core.rate_limit import LoginRateLimiter
from app.services import auth as auth_service
from app.services import job_openings as job_openings_service
from tests.conftest import RECRUITER_PASSWORD
from tests.helpers import create, payload

# --- T-BE-06.01 · HTML -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "<b>Backend</b> Python"),
        ("title", "Backend </script>"),
        ("description", "Descripción con <!-- comentario --> suficiente"),
        ("description", "Descripción larga con <img src=x onerror=alert(1)>"),
    ],
)
async def test_ca_b_03_10_html_is_rejected(client, auth_headers, skills, field, value):
    response = await client.post(
        "/v1/recruiter/job-openings",
        json=payload(skills, **{field: value}),
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "html_not_allowed"
    assert response.json()["fields"] == {field: ["html_not_allowed"]}


async def test_ca_b_03_10_plain_text_comparisons_and_newlines_are_allowed(
    client,
    auth_headers,
    skills,
):
    description = "Experiencia < 2 años no es problema.\nLatencia 1<2 ms.\n\nGracias."
    response = await client.post(
        "/v1/recruiter/job-openings",
        json=payload(skills, title="Backend a < b", description=description),
        headers=auth_headers,
    )
    assert response.status_code == 201
    assert response.json()["description"] == description


# --- T-BE-06.02 · login rate limit -------------------------------------------------------


async def login_at(db_session, now, password, *, ip="203.0.113.1", limiter):
    return await auth_service.login(
        db_session,
        email="ana@example.com",
        password=password,
        client_ip=ip,
        now=now,
        rate_limiter=limiter,
    )


async def test_ca_b_01_07_five_failures_block_for_15_minutes(db_session, recruiter):
    limiter = LoginRateLimiter()
    start = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    for minute in range(5):
        with pytest.raises(InvalidCredentialsException):
            await login_at(
                db_session,
                start + timedelta(minutes=minute),
                "wrong-password",
                limiter=limiter,
            )

    blocked_at = start + timedelta(minutes=5)
    with pytest.raises(TooManyAttemptsException):
        await login_at(db_session, blocked_at, RECRUITER_PASSWORD, limiter=limiter)
    with pytest.raises(TooManyAttemptsException):
        await login_at(
            db_session,
            start + timedelta(minutes=18),
            RECRUITER_PASSWORD,
            limiter=limiter,
        )

    # 15 minutes after the fifth failure the account accepts attempts again.
    issued = await login_at(
        db_session, start + timedelta(minutes=19), RECRUITER_PASSWORD, limiter=limiter
    )
    assert issued.token


async def test_failures_outside_the_window_do_not_count(db_session, recruiter):
    limiter = LoginRateLimiter()
    start = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    for minutes in (0, 5, 10, 16, 20):  # the first one expires before the fifth
        with pytest.raises(InvalidCredentialsException):
            await login_at(
                db_session,
                start + timedelta(minutes=minutes),
                "wrong-password",
                limiter=limiter,
            )
    issued = await login_at(
        db_session, start + timedelta(minutes=21), RECRUITER_PASSWORD, limiter=limiter
    )
    assert issued.token


async def test_the_block_is_per_email_and_ip(db_session, recruiter):
    limiter = LoginRateLimiter()
    now = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    for _ in range(5):
        with pytest.raises(InvalidCredentialsException):
            await login_at(db_session, now, "wrong-password", limiter=limiter)
    issued = await login_at(
        db_session, now, RECRUITER_PASSWORD, ip="198.51.100.7", limiter=limiter
    )
    assert issued.token


async def test_a_successful_login_resets_the_counter(db_session, recruiter):
    limiter = LoginRateLimiter()
    now = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    for _ in range(4):
        with pytest.raises(InvalidCredentialsException):
            await login_at(db_session, now, "wrong-password", limiter=limiter)
    await login_at(db_session, now, RECRUITER_PASSWORD, limiter=limiter)
    for _ in range(4):
        with pytest.raises(InvalidCredentialsException):
            await login_at(db_session, now, "wrong-password", limiter=limiter)
    assert (await login_at(db_session, now, RECRUITER_PASSWORD, limiter=limiter)).token


async def test_ca_b_01_07_sixth_attempt_gets_429(client, recruiter):
    # Read before the requests: a failed request rolls back and expires it.
    email = recruiter.email
    for _ in range(5):
        response = await client.post(
            "/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
        )
        assert response.status_code == 401
    response = await client.post(
        "/v1/auth/login",
        json={"email": email, "password": RECRUITER_PASSWORD},
    )
    assert response.status_code == 429
    assert response.json()["code"] == "too_many_attempts"


def test_limiter_prunes_stale_keys(monkeypatch):
    from app.core import rate_limit

    monkeypatch.setattr(rate_limit, "PRUNE_THRESHOLD", 3)
    limiter = LoginRateLimiter()
    start = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    for index in range(3):
        limiter.register_failure((f"user{index}@example.com", "ip"), start)
    limiter.register_failure(("late@example.com", "ip"), start + timedelta(hours=1))
    assert len(limiter._attempts) == 1


# --- T-BE-06.03 · public filters ------------------------------------------------------------


async def test_ca_b_05_07_filter_by_level_and_by_skill(
    client, db_session, recruiter, skills
):
    junior = await create(
        db_session,
        recruiter,
        skills,
        title="Junior React",
        seniority_level="junior",
        requirements=[
            {"skill_id": str(skills["react"]), "requirement_type": "required"},
            {"skill_id": str(skills["docker"]), "requirement_type": "preferred"},
        ],
    )
    senior = await create(
        db_session, recruiter, skills, title="Senior Python", seniority_level="senior"
    )
    for opening in (junior, senior):
        await job_openings_service.publish(db_session, str(opening.id))

    async def titles(query: str) -> list[str]:
        response = await client.get(f"/v1/job-openings?{query}")
        assert response.status_code == 200
        return sorted(item["title"] for item in response.json()["items"])

    assert await titles("seniority_level=junior") == ["Junior React"]
    assert await titles("skill=react") == ["Junior React"]
    # docker is preferred in one opening and preferred in the other one too.
    assert await titles("skill=docker") == ["Junior React", "Senior Python"]
    assert await titles("skill=fastapi") == ["Senior Python"]
    assert await titles("skill=docker&seniority_level=senior") == ["Senior Python"]
    assert await titles("skill=unknown-skill") == []


async def test_invalid_level_filter_is_validation_error(client):
    response = await client.get("/v1/job-openings?seniority_level=mid")
    assert response.status_code == 422


# --- T-BE-06.04 · secrets never logged --------------------------------------------------------


async def test_rnf_be_29_password_and_token_never_reach_the_logs(
    client, recruiter, caplog
):
    with caplog.at_level(logging.DEBUG):
        login = await client.post(
            "/v1/auth/login",
            json={"email": recruiter.email, "password": RECRUITER_PASSWORD},
        )
        token = login.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        await client.get("/v1/auth/session", headers=headers)
        await client.post("/v1/auth/logout", headers=headers)
        await client.post(
            "/v1/auth/login",
            json={"email": recruiter.email, "password": "wrong-password"},
        )
    assert caplog.records, "the requests should have produced some log records"
    assert RECRUITER_PASSWORD not in caplog.text
    assert "wrong-password" not in caplog.text
    assert token not in caplog.text


# --- Null character: PostgreSQL cannot store U+0000 in text --------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "Back\u0000end Python"),
        ("description", "Descripción suficientemente larga\u0000 con un nulo"),
        ("location", "La\u0000Habana"),
    ],
)
async def test_null_character_in_free_text_is_validation_error(
    client, auth_headers, skills, db_session, field, value
):
    response = await client.post(
        "/v1/recruiter/job-openings",
        json=payload(skills, **{field: value}),
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert response.json()["fields"] == {field: ["null_character"]}


@pytest.mark.parametrize("skill", ["%00", "fast%00api", "FastAPI", "-docker", "a" * 61])
async def test_public_skill_filter_must_look_like_a_slug(client, skill):
    response = await client.get(f"/v1/job-openings?skill={skill}")
    assert response.status_code == 422
    assert list(response.json()["fields"]) == ["skill"]


def test_account_full_name_rejects_the_null_character():
    from pydantic import ValidationError

    from app.schemas.auth import RecruiterAccount

    with pytest.raises(ValidationError) as error:
        RecruiterAccount(
            email="ana@example.com", full_name="Ana\u0000", password="long-password"
        )
    assert error.value.errors()[0]["type"] == "null_character"
