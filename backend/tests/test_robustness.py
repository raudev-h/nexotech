"""Phase 6: HTML, login rate limit, public filters and secrets in logs."""

import logging
from datetime import UTC, datetime, timedelta

import pytest

from app.core.client_ip import describe_forwarded_for, get_client_ip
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


# --- CA-B-01-07 · client IP behind the proxy (docs/decisions.md, 19-20 Nov 2026) -----
# Public addresses (8.8.8.8, 1.1.1.1, 9.9.9.9) stand for clients; the documentation
# ranges (203.0.113.0/24…) are not global, so they would be skipped like proxies.


def _request(headers: list[tuple[bytes, bytes]], client=("10.0.0.5", 1234)):
    from starlette.requests import Request

    return Request({"type": "http", "headers": headers, "client": client})


@pytest.mark.parametrize(
    ("forwarded_for", "expected"),
    [
        (b"8.8.8.8", "8.8.8.8"),
        # Internal proxies append private addresses after the client.
        (b"8.8.8.8, 10.1.2.3", "8.8.8.8"),
        (b"8.8.8.8, 10.1.2.3, 100.64.0.7", "8.8.8.8"),
        # The client wrote the first entries; the edge proxy appended the real one.
        (b"9.9.9.9, 1.1.1.1, 8.8.8.8, 10.1.2.3", "8.8.8.8"),
        (b"9.9.9.9,8.8.8.8 ,10.1.2.3", "8.8.8.8"),
        (b"not-an-ip, 8.8.8.8, 10.1.2.3", "8.8.8.8"),
    ],
)
def test_ca_b_01_07_client_ip_is_the_last_public_entry(forwarded_for, expected):
    request = _request([(b"x-forwarded-for", forwarded_for)])
    assert get_client_ip(request) == expected


def test_ca_b_01_07_client_ip_joins_repeated_forwarded_headers():
    request = _request(
        [(b"x-forwarded-for", b"9.9.9.9"), (b"x-forwarded-for", b"8.8.8.8, 10.1.2.3")]
    )
    assert get_client_ip(request) == "8.8.8.8"


@pytest.mark.parametrize(
    "headers",
    [
        [],
        [(b"x-forwarded-for", b" , ")],
        [(b"x-forwarded-for", b"10.0.0.1, 192.168.1.1")],
    ],
)
def test_client_ip_without_public_forwarded_entry_is_the_connection(headers):
    assert get_client_ip(_request(headers)) == "10.0.0.5"


def test_client_ip_without_connection_is_unknown():
    assert get_client_ip(_request([], client=None)) == "unknown"


def test_forwarded_for_summary_has_no_addresses():
    request = _request([(b"x-forwarded-for", b"9.9.9.9, 8.8.8.8, 10.1.2.3")])
    summary = describe_forwarded_for(request)
    assert summary == "x-forwarded-for: 3 entries, global=[True, True, False]"
    assert "8.8.8.8" not in summary


async def test_ca_b_01_07_forged_forwarded_for_does_not_bypass_the_limit(
    client, recruiter
):
    email = recruiter.email
    for attempt in range(5):
        response = await client.post(
            "/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
            headers={"X-Forwarded-For": f"9.9.9.{attempt}, 8.8.8.8, 10.1.2.3"},
        )
        assert response.status_code == 401
    response = await client.post(
        "/v1/auth/login",
        json={"email": email, "password": RECRUITER_PASSWORD},
        headers={"X-Forwarded-For": "9.9.9.99, 8.8.8.8, 10.1.2.3"},
    )
    assert response.status_code == 429


async def test_ca_b_01_07_another_client_behind_the_same_proxy_is_not_blocked(
    client, recruiter
):
    email = recruiter.email
    for _ in range(5):
        await client.post(
            "/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
            headers={"X-Forwarded-For": "8.8.8.8, 10.1.2.3"},
        )
    response = await client.post(
        "/v1/auth/login",
        json={"email": email, "password": RECRUITER_PASSWORD},
        headers={"X-Forwarded-For": "1.1.1.1, 10.1.2.3"},
    )
    assert response.status_code == 200


def test_limiter_prunes_stale_keys(monkeypatch):
    from app.core import rate_limit

    monkeypatch.setattr(rate_limit, "PRUNE_THRESHOLD", 3)
    limiter = LoginRateLimiter()
    start = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    for index in range(3):
        limiter.acquire_attempt((f"user{index}@example.com", "ip"), start)
    limiter.acquire_attempt(("late@example.com", "ip"), start + timedelta(hours=1))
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


async def test_ca_b_01_07_concurrent_attempts_cannot_skip_the_limit(monkeypatch):
    """Ten simultaneous wrong logins: only five reach the password check.

    The lookup yields to the event loop like a real query, so every request is
    in flight before any of them finishes. No database is touched.
    """
    import asyncio

    async def slow_unknown_email(session, email):
        await asyncio.sleep(0)  # an unknown email: the lookup finds nothing

    monkeypatch.setattr(
        auth_service.recruiters_repository, "get_by_email", slow_unknown_email
    )
    limiter = LoginRateLimiter()
    now = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)

    async def attempt(index: int) -> str:
        try:
            await auth_service.login(
                None,
                email="ana@example.com",
                password=f"wrong-password-{index}",
                client_ip="203.0.113.1",
                now=now,
                rate_limiter=limiter,
            )
        except InvalidCredentialsException:
            return "invalid_credentials"
        except TooManyAttemptsException:
            return "too_many_attempts"
        return "logged_in"

    results = await asyncio.gather(*(attempt(index) for index in range(10)))
    assert results.count("invalid_credentials") == 5
    assert results.count("too_many_attempts") == 5


@pytest.mark.parametrize(
    "text",
    [
        "Experiencia con List<String> y Map<K, V> en Java 17.",
        "TypeScript avanzado: Array<number>, Promise<void> y Record<string, T>.",
        "Rust: manejo de Vec<T>, Option<T> y Result<T, E> en servicios.",
        "Latencia p95 < 200 ms y consultas con x<y en índices compuestos.",
    ],
)
async def test_ca_b_03_10_generics_in_technical_ads_are_plain_text(
    client, auth_headers, skills, text
):
    response = await client.post(
        "/v1/recruiter/job-openings",
        json=payload(skills, description=text),
        headers=auth_headers,
    )
    assert response.status_code == 201
    assert response.json()["description"] == text


@pytest.mark.parametrize(
    "text",
    [
        "Imagen <IMG SRC=x onerror=alert(1)> en mayúsculas.",
        "Vector <svg/onload=alert(1)> sin espacio tras el nombre.",
        "Enlace <a href='https://example.com'>aquí</a> dentro.",
        "Cierre suelto </div> en medio del texto de la oferta.",
        # Known false positive: "object" is an HTML element (plan §4, G-02).
        "Java con List<Object> y genéricos en el dominio.",
    ],
)
def test_ca_b_03_10_html_elements_are_rejected_in_any_case(text):
    from pydantic import TypeAdapter, ValidationError

    from app.schemas.job_openings import Description

    with pytest.raises(ValidationError) as error:
        TypeAdapter(Description).validate_python(text)
    assert error.value.errors()[0]["type"] == "html_not_allowed"


# --- Fifth review: oversized lists and attempts that never checked a password ----


async def test_oversized_requirement_list_never_reaches_the_database(
    db_session, recruiter, monkeypatch
):
    """40 000 ids would exceed asyncpg's 32 767 parameters and fail as a 503."""
    import uuid

    from app.core.exceptions import InvalidJobRequirementsException
    from app.schemas.job_openings import JobOpeningCreate
    from app.services import job_openings as job_openings_service

    async def must_not_query(session, skill_ids):
        raise AssertionError("the catalog must not be queried")

    monkeypatch.setattr(
        job_openings_service.skills_repository, "get_by_ids", must_not_query
    )
    data = JobOpeningCreate.model_validate(
        {
            "title": "Backend",
            "description": "Descripción suficientemente larga.",
            "seniority_level": "junior",
            "work_mode": "remote",
            "requirements": [
                {"skill_id": str(uuid.uuid4()), "requirement_type": "required"}
                for _ in range(40_000)
            ],
        }
    )
    with pytest.raises(InvalidJobRequirementsException) as error:
        await job_openings_service.create(db_session, data, recruiter)
    assert error.value.fields == {"requirements": ["too_many_requirements"]}


async def test_attempts_that_never_checked_the_password_do_not_block(
    db_session, recruiter, monkeypatch
):
    """Five logins during a database outage must not lock the recruiter out."""
    from sqlalchemy.exc import OperationalError

    limiter = LoginRateLimiter()
    now = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    real_lookup = auth_service.recruiters_repository.get_by_email

    async def database_down(session, email):
        raise OperationalError("SELECT", {}, Exception("down"))

    monkeypatch.setattr(
        auth_service.recruiters_repository, "get_by_email", database_down
    )
    for _ in range(6):
        with pytest.raises(OperationalError):
            await login_at(db_session, now, RECRUITER_PASSWORD, limiter=limiter)

    monkeypatch.setattr(auth_service.recruiters_repository, "get_by_email", real_lookup)
    issued = await login_at(db_session, now, RECRUITER_PASSWORD, limiter=limiter)
    assert issued.token


def test_releasing_the_attempt_that_blocked_lifts_the_block():
    limiter = LoginRateLimiter()
    now = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    key = ("ana@example.com", "203.0.113.1")
    for _ in range(5):
        assert limiter.acquire_attempt(key, now)
    assert limiter.is_blocked(key, now)
    limiter.release_attempt(key, now)
    assert not limiter.is_blocked(key, now)
    assert limiter.acquire_attempt(key, now)
    assert limiter.is_blocked(key, now)
