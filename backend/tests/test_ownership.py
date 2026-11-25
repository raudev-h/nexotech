"""T-BE-07.02 and T-BE-07.03: ownership verification, service and endpoint.

Spec 003 §8.2, §8.3, §11.4, §14; CA-F1-06-02..07, CA-F1-06-10, CA-API-37.
Real routes and database. Only GitHub is a double (``FakeGitHubReader``), except
the wiring tests, which use the real ``HttpGitHubReader`` on ``MockTransport``.
"""

import re
import time
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import select, text

from app.api.dependencies import get_code_host_verifier, get_github_reader
from app.core import rate_limit
from app.core.exceptions import TooManyOwnershipChecksException
from app.core.ports import GitHubReadError, GitHubReadErrorKind
from app.integrations.github import new_github_reader
from app.main import app
from app.models import Application
from app.models.enums import OwnershipStatus
from app.services import ownership
from tests.fakes import FakeCodeHostVerifier, FakeGitHubReader
from tests.helpers import (
    OpeningRef,
    body,
    logged,
    published_opening,
    stored,
    url,
)

PATH = "/v1/applications/tracking/ownership-verification"
HEADER = "X-Tracking-Token"
USERNAME = "zq-own-user"
BIO_KEY = ("get_bio", USERNAME)
SECRET_BIO = "zq-secret-bio-text"
OLD_DATE = datetime(2030, 1, 2, 3, 4, 5, tzinfo=UTC)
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


@pytest.fixture
def reader():
    """The double behind ``get_github_reader``; every bio read goes through it."""
    fake = FakeGitHubReader()
    app.dependency_overrides[get_github_reader] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_github_reader, None)


def set_bio(reader, bio):
    reader.responses[BIO_KEY] = bio


async def apply(client, opening, **overrides) -> dict:
    response = await client.post(
        url(opening.id), json=body(github_username=USERNAME, **overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


async def verify(client, token, **kwargs):
    return await client.post(PATH, headers={HEADER: token}, **kwargs)


def bio_calls(reader) -> list:
    return [call for call in reader.calls if call[0] == "get_bio"]


@pytest.fixture
async def candidate(client, verifier, opening):
    return await apply(client, opening)


def account_status(data) -> str:
    return data["verified_profile"]["account"]["ownership_status"]


async def saved_date(db_session, application_id):
    [row] = [a for a in await stored(db_session) if str(a.id) == application_id]
    await db_session.refresh(row)
    return row.github_ownership_verified_at


# --- 200 with the code in the bio -------------------------------------------------


async def test_verify_with_the_code_in_the_bio_marks_the_account_verified(
    client, reader, candidate, db_session
):
    # spec 003 §8.1, §8.2 · CA-F1-06-02
    set_bio(reader, f"hola {candidate['ownership_challenge_code']} adios")
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["ownership_check"] == {"result": "verified"}
    assert account_status(data) == OwnershipStatus.VERIFIED
    assert await saved_date(db_session, candidate["application_id"]) is not None
    assert response.headers["cache-control"] == "no-store"
    assert reader.calls == [("get_bio", (USERNAME,))]


async def test_verify_body_is_the_tracking_plus_ownership_check(
    client, reader, candidate
):
    # spec 003 §11.4 · CA-API-37
    set_bio(reader, candidate["ownership_challenge_code"])
    data = (await verify(client, candidate["tracking_token"])).json()
    assert set(data) == TRACKING_KEYS | {"ownership_check"}
    # same candidate version as the tracking: no username, no verification date
    assert set(data["verified_profile"]["account"]) == {"ownership_status"}
    assert USERNAME not in str(data)


async def test_verify_matches_when_the_bio_has_several_codes(
    client, verifier, reader, opening
):
    # spec 003 §8.2: a bio may carry the codes of several applications
    first = await apply(client, opening)
    second = await apply(client, opening, candidate_email="otra@example.com")
    set_bio(
        reader,
        f"{first['ownership_challenge_code']} | {second['ownership_challenge_code']}",
    )
    for application in (first, second):
        response = await verify(client, application["tracking_token"])
        assert response.json()["ownership_check"] == {"result": "verified"}


# --- 200 without the code ---------------------------------------------------------


@pytest.mark.parametrize(
    "bio",
    ["", "   \n\t ", "otra cosa", "ZQ-never-matches"],
)
async def test_verify_without_the_code_returns_code_not_found_and_stays_unverified(
    client, reader, candidate, db_session, bio
):
    # spec 003 §8.2 · CA-F1-06-03. "" is a bio that exists but is empty.
    set_bio(reader, bio)
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["ownership_check"] == {"result": "code_not_found"}
    assert account_status(data) == OwnershipStatus.NOT_VERIFIED
    assert await saved_date(db_session, candidate["application_id"]) is None


async def test_verify_with_only_part_of_the_code_is_code_not_found(
    client, reader, candidate
):
    # spec 003 §8.2: "el código exacto"
    set_bio(reader, candidate["ownership_challenge_code"][:-1])
    data = (await verify(client, candidate["tracking_token"])).json()
    assert data["ownership_check"] == {"result": "code_not_found"}


async def test_verify_of_a_user_that_no_longer_exists_returns_user_not_found(
    client, reader, candidate, db_session
):
    # spec 003 §8.2 · CA-F1-06-03: get_bio -> None (404)
    set_bio(reader, None)
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 200, response.text
    assert response.json()["ownership_check"] == {"result": "user_not_found"}
    assert account_status(response.json()) == OwnershipStatus.NOT_VERIFIED
    assert await saved_date(db_session, candidate["application_id"]) is None


# --- 503 -----------------------------------------------------------------------


@pytest.mark.parametrize("kind", list(GitHubReadErrorKind))
async def test_verify_when_the_bio_cannot_be_read_returns_503(
    client, reader, candidate, db_session, kind
):
    # spec 003 §8.2 step 5 · CA-F1-06-04: any class of read failure
    set_bio(reader, GitHubReadError(kind))
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 503
    assert response.json()["code"] == "code_host_unavailable"
    assert response.headers["cache-control"] == "no-store"
    assert await saved_date(db_session, candidate["application_id"]) is None


async def test_a_slow_bio_read_past_the_002_deadline_returns_503_and_counts(
    client, reader, candidate, db_session, monkeypatch
):
    # spec 003 §8.2 step 5: the deadline is CODE_HOST_VERIFY_TIMEOUT_SECONDS
    monkeypatch.setenv("CODE_HOST_VERIFY_TIMEOUT_SECONDS", "0.05")
    reader.delay_seconds = 30
    set_bio(reader, "never read")
    started = time.monotonic()
    response = await verify(client, candidate["tracking_token"])
    assert time.monotonic() - started < 5
    assert response.status_code == 503
    assert response.json()["code"] == "code_host_unavailable"
    assert await saved_date(db_session, candidate["application_id"]) is None
    reader.delay_seconds = 0
    for _ in range(4):
        assert (await verify(client, candidate["tracking_token"])).status_code == 200
    assert (await verify(client, candidate["tracking_token"])).status_code == 429


# --- already verified: no call, no count ------------------------------------------


async def test_verify_of_an_already_verified_account_does_not_call_github(
    client, reader, candidate, db_session
):
    # spec 003 §8.2 step 4 · CA-F1-06-05
    set_bio(reader, candidate["ownership_challenge_code"])
    await verify(client, candidate["tracking_token"])
    first_date = await saved_date(db_session, candidate["application_id"])
    reader.calls.clear()
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 200, response.text
    assert response.json()["ownership_check"] is None  # key present, GitHub not called
    assert account_status(response.json()) == OwnershipStatus.VERIFIED
    assert reader.calls == []
    assert await saved_date(db_session, candidate["application_id"]) == first_date


async def test_already_verified_checks_do_not_count_towards_the_limit(
    client, reader, candidate
):
    # spec 003 §8.2 · CA-F1-06-05
    set_bio(reader, candidate["ownership_challenge_code"])
    await verify(client, candidate["tracking_token"])
    for _ in range(10):
        response = await verify(client, candidate["tracking_token"])
        assert response.status_code == 200, response.text
        assert response.json()["ownership_check"] is None
    assert len(bio_calls(reader)) == 1


async def test_verified_account_stays_verified_after_the_code_is_removed(
    client, reader, candidate, db_session
):
    # spec 003 §8.3 "No caduca" (Q6)
    set_bio(reader, candidate["ownership_challenge_code"])
    await verify(client, candidate["tracking_token"])
    first_date = await saved_date(db_session, candidate["application_id"])
    set_bio(reader, "sin codigo")
    response = await verify(client, candidate["tracking_token"])
    assert account_status(response.json()) == OwnershipStatus.VERIFIED
    assert await saved_date(db_session, candidate["application_id"]) == first_date


# --- limit --------------------------------------------------------------------


async def test_the_sixth_check_that_calls_github_returns_429(client, reader, candidate):
    # spec 003 §8.2 step 3 · CA-F1-06-06
    set_bio(reader, "sin codigo")
    for _ in range(5):
        assert (await verify(client, candidate["tracking_token"])).status_code == 200
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 429
    assert response.json()["code"] == "too_many_ownership_checks"
    assert "10 minutes" in response.json()["message"]
    assert response.headers["cache-control"] == "no-store"
    assert len(bio_calls(reader)) == 5  # the sixth did not call GitHub


async def test_while_blocked_even_a_correct_bio_is_refused_and_not_verified(
    client, reader, candidate, db_session
):
    # spec 003 §8.2 step 3 comes before reading the bio
    set_bio(reader, "sin codigo")
    for _ in range(5):
        await verify(client, candidate["tracking_token"])
    set_bio(reader, candidate["ownership_challenge_code"])
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 429
    assert await saved_date(db_session, candidate["application_id"]) is None


async def test_failed_reads_count_towards_the_limit(client, reader, candidate):
    # plan P-10: acquire_attempt is never released, so 503s count too
    set_bio(reader, GitHubReadError(GitHubReadErrorKind.TRANSIENT))
    for _ in range(5):
        assert (await verify(client, candidate["tracking_token"])).status_code == 503
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 429


async def test_the_limit_is_per_application_and_leaves_login_untouched(
    client, reader, candidate, opening
):
    # spec 003 §8.2 "para esa postulación"; plan P-10
    other = await apply(client, opening, candidate_email="otra@example.com")
    set_bio(reader, "sin codigo")
    for _ in range(6):
        await verify(client, candidate["tracking_token"])
    key = (candidate["application_id"], "ownership")
    now = datetime.now(UTC)
    assert rate_limit.get_ownership_rate_limiter().is_blocked(key, now)
    assert not rate_limit.login_rate_limiter.is_blocked(key, now)
    assert (await verify(client, other["tracking_token"])).status_code == 200


async def test_no_account_and_unknown_token_do_not_count_towards_the_limit(
    client, verifier, reader, opening, skills
):
    # spec 003 §8.2: steps 1 and 2 do not call the provider
    no_account = await client.post(
        url(opening.id),
        json=body(
            github_username=None,
            repo_analysis_consent=False,
            declared_skill_ids=[str(skills["fastapi"])],
        ),
    )
    token = no_account.json()["tracking_token"]
    for _ in range(7):
        assert (await verify(client, token)).status_code == 409
        assert (await verify(client, "unknown")).status_code == 404
    key = (no_account.json()["application_id"], "ownership")
    assert not rate_limit.get_ownership_rate_limiter().is_blocked(
        key, datetime.now(UTC)
    )
    assert reader.calls == []


# --- per application (H-17) ---------------------------------------------------


async def test_verifying_one_application_leaves_the_same_account_unverified_in_another(
    client, verifier, reader, opening, db_session
):
    # spec 003 §8.3 H-17 · CA-F1-06-07
    first = await apply(client, opening)
    second = await apply(client, opening, candidate_email="impostor@example.com")
    assert first["ownership_challenge_code"] != second["ownership_challenge_code"]
    set_bio(reader, first["ownership_challenge_code"])
    assert (await verify(client, first["tracking_token"])).json()[
        "ownership_check"
    ] == {"result": "verified"}
    # the bio holds only the first code: the second application does not match
    response = await verify(client, second["tracking_token"])
    assert response.json()["ownership_check"] == {"result": "code_not_found"}
    assert account_status(response.json()) == OwnershipStatus.NOT_VERIFIED
    assert await saved_date(db_session, second["application_id"]) is None
    tracking = await client.get(
        "/v1/applications/tracking", headers={HEADER: second["tracking_token"]}
    )
    assert account_status(tracking.json()) == OwnershipStatus.NOT_VERIFIED


# --- 404 and 409 (CA-API-37) --------------------------------------------------


async def test_verify_without_the_token_header_returns_404(client, reader, candidate):
    # spec 003 §8.2 step 1 · CA-API-37
    response = await client.post(PATH)
    assert response.status_code == 404
    assert response.json()["code"] == "application_not_found"
    assert response.headers["cache-control"] == "no-store"
    assert reader.calls == []


@pytest.mark.parametrize("token", ["", " ", "\t\n", "no-such-token"])
async def test_verify_with_an_empty_or_unknown_token_returns_404(
    client, reader, candidate, token
):
    # spec 003 §8.2 step 1 · CA-API-37
    response = await verify(client, token)
    assert response.status_code == 404
    assert response.json()["code"] == "application_not_found"
    assert response.headers["cache-control"] == "no-store"
    assert reader.calls == []


async def test_verify_of_an_application_without_an_account_returns_409(
    client, verifier, reader, opening, skills
):
    # spec 003 §8.2 step 2 · CA-API-37
    created = await client.post(
        url(opening.id),
        json=body(
            github_username=None,
            repo_analysis_consent=False,
            declared_skill_ids=[str(skills["fastapi"])],
        ),
    )
    assert created.status_code == 201, created.text
    response = await verify(client, created.json()["tracking_token"])
    assert response.status_code == 409
    assert response.json()["code"] == "application_has_no_accounts"
    assert response.headers["cache-control"] == "no-store"
    assert reader.calls == []


async def test_verify_with_a_token_of_another_application_checks_that_one(
    client, reader, candidate, opening
):
    # the token picks the application: no id in the path or body
    other = await apply(client, opening, candidate_email="otra@example.com")
    set_bio(reader, other["ownership_challenge_code"])
    response = await verify(client, candidate["tracking_token"], json={"x": 1})
    assert response.json()["ownership_check"] == {"result": "code_not_found"}


# --- logs (spec §14, CA-F1-06-10) ----------------------------------------------


@pytest.mark.parametrize("outcome", ["verified", "code_not_found", "unavailable"])
async def test_verify_leaves_no_bio_code_user_or_token_in_the_log(
    client, reader, candidate, debug_logging, caplog, outcome
):
    # spec 003 §14 · CA-F1-06-10, CA-API-39
    code = candidate["ownership_challenge_code"]
    set_bio(
        reader,
        {
            "verified": f"{SECRET_BIO} {code}",
            "code_not_found": SECRET_BIO,
            "unavailable": GitHubReadError(GitHubReadErrorKind.TRANSIENT),
        }[outcome],
    )
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == (503 if outcome == "unavailable" else 200)
    text = logged(caplog)
    for secret in (SECRET_BIO, code, USERNAME, candidate["tracking_token"]):
        assert secret.lower() not in text


async def test_the_bio_is_not_stored_in_the_database(
    client, reader, candidate, db_session
):
    # spec 003 §8.2, §14 · CA-F1-06-10
    set_bio(reader, f"{SECRET_BIO} {candidate['ownership_challenge_code']}")
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 200, response.text
    [row] = await stored(db_session)
    assert SECRET_BIO not in repr(row.__dict__)
    dump = await db_session.execute(
        text("SELECT row_to_json(a)::text FROM applications a")
    )
    assert SECRET_BIO not in dump.scalar_one()


async def test_no_transaction_is_open_while_the_bio_is_read(
    db_session, candidate, reader
):
    # the pooled connection is not held while waiting on GitHub (as 002 step 7)
    in_transaction = []
    original = reader.get_bio

    async def spy(username):
        in_transaction.append(db_session.in_transaction())
        return await original(username)

    reader.get_bio = spy
    await ownership.verify(db_session, reader, candidate["tracking_token"])
    assert in_transaction == [False]


async def test_a_check_that_fills_the_limit_during_the_commit_blocks_this_one(
    db_session, candidate, reader, monkeypatch
):
    # spec 003 §8.2 · CA-F1-06-06: a concurrent request may use the fifth check
    # while this one awaits the commit; this one must not call GitHub (429).
    limiter = rate_limit.get_ownership_rate_limiter()
    key = (candidate["application_id"], "ownership")
    now = datetime.now(UTC)
    for _ in range(rate_limit.OWNERSHIP_MAX_CHECKS - 1):
        assert limiter.acquire_attempt(key, now)
    original_commit = db_session.commit

    async def concurrent_check_during_commit():
        assert limiter.acquire_attempt(key, datetime.now(UTC))
        await original_commit()

    monkeypatch.setattr(db_session, "commit", concurrent_check_during_commit)
    calls = []
    original_get_bio = reader.get_bio

    async def spy(username):
        calls.append(username)
        return await original_get_bio(username)

    reader.get_bio = spy
    with pytest.raises(TooManyOwnershipChecksException):
        await ownership.verify(db_session, reader, candidate["tracking_token"])
    assert calls == []


# --- production wiring: real HttpGitHubReader on MockTransport -------------------


def use_http_reader(handler):
    transport = httpx.MockTransport(handler)
    http = httpx.AsyncClient(transport=transport, base_url="https://api.github.com")
    app.dependency_overrides[get_github_reader] = lambda: new_github_reader(http)


@pytest.fixture
def clean_reader_override(monkeypatch):
    # The real reader refuses to call GitHub without a token (503): set one, so
    # these tests reach the mocked transport.
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test-token")
    yield
    app.dependency_overrides.pop(get_github_reader, None)


async def test_verify_through_the_real_reader_with_the_code_in_the_bio(
    client, verifier, opening, clean_reader_override, db_session
):
    # spec 003 §8.2 · CA-F1-06-02, the production path
    candidate = await apply(client, opening)
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return httpx.Response(
            200,
            json={
                "login": USERNAME,
                "bio": f"x {candidate['ownership_challenge_code']}",
            },
        )

    use_http_reader(handler)
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 200, response.text
    assert response.json()["ownership_check"] == {"result": "verified"}
    assert seen == [f"/users/{USERNAME}"]
    assert await saved_date(db_session, candidate["application_id"]) is not None


@pytest.mark.parametrize(
    ("status", "content", "expected"),
    [(404, b"{}", "user_not_found"), (200, b'{"bio": null}', "code_not_found")],
)
async def test_verify_through_the_real_reader_maps_404_and_null_bio(
    client, verifier, opening, clean_reader_override, status, content, expected
):
    # spec 003 §8.2: 404 -> user_not_found; bio null (no bio) -> code_not_found
    candidate = await apply(client, opening)
    use_http_reader(lambda request: httpx.Response(status, content=content))
    response = await verify(client, candidate["tracking_token"])
    assert response.status_code == 200, response.text
    assert response.json()["ownership_check"] == {"result": expected}


@pytest.mark.parametrize(
    "handler",
    [
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, content=b"not json"),
        lambda request: httpx.Response(200, json=["not", "an", "object"]),
        lambda request: httpx.Response(401),
        lambda request: httpx.Response(429, headers={"x-ratelimit-remaining": "0"}),
        lambda request: (_ for _ in ()).throw(httpx.ConnectTimeout("slow")),
        lambda request: (_ for _ in ()).throw(httpx.DecodingError("bad")),
    ],
    ids=["5xx", "bad-json", "not-an-object", "401", "429", "timeout", "decoding"],
)
async def test_verify_through_the_real_reader_maps_failures_to_503(
    client, verifier, opening, clean_reader_override, handler
):
    # spec 003 §8.2 step 5 · CA-F1-06-04: no httpx error escapes as a 500
    candidate = await apply(client, opening)
    calls = []

    def recording(request):
        calls.append(request)
        return handler(request)

    use_http_reader(recording)
    response = await verify(client, candidate["tracking_token"])
    assert len(calls) == 1
    assert response.status_code == 503, response.text
    assert response.json()["code"] == "code_host_unavailable"


# --- the write persists (committed sessions) -------------------------------------


async def test_a_verified_account_is_committed(
    committed_client, committed_opening, committed_session_factory
):
    # spec 003 §8.2: the date must survive the request's session (explicit commit)
    fake = FakeGitHubReader()
    app.dependency_overrides[get_github_reader] = lambda: fake
    app.dependency_overrides[get_code_host_verifier] = lambda: FakeCodeHostVerifier()
    try:
        created = await committed_client.post(
            committed_opening["url"], json=body(github_username=USERNAME)
        )
        assert created.status_code == 201, created.text
        data = created.json()
        fake.responses[BIO_KEY] = data["ownership_challenge_code"]
        response = await verify(committed_client, data["tracking_token"])
        assert response.status_code == 200, response.text
    finally:
        app.dependency_overrides.pop(get_github_reader, None)
        app.dependency_overrides.pop(get_code_host_verifier, None)
    async with committed_session_factory() as session:
        saved = (await session.scalars(select(Application))).one()
        assert saved.github_ownership_verified_at is not None


async def test_the_bio_code_pattern_is_a_hex_code_in_groups(candidate):
    # sanity of the fixture the tests above rely on (CA-F1-06-01)
    assert re.fullmatch(
        r"[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{2}", candidate["ownership_challenge_code"]
    )
