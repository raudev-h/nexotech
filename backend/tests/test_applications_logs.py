"""Logs without candidate data (T-BE-06.04, spec 002 §12, CA-API-34, RNF-BE-29).

Everything runs through the real routes with ``committed_client``: its engine
is ``build_engine`` (``hide_parameters``, ``_strip_error_detail``), the one
production uses. The ``db_session`` engine does not have those options.
``caplog`` sits on the root logger, so it also gets ``uvicorn.error``,
``sqlalchemy.*`` and ``httpx``/``httpcore`` records (which keep their own
WARNING level, plan P-04).

The simultaneous duplicate email is in ``test_applications_concurrency.py``;
here the sequential one. Stage-change logs are in ``test_applications_stage.py``
and ``test_recruiter_applications_stage.py``; reject ones also in
``test_recruiter_applications_reject.py`` (this file adds the end-to-end one).
"""

import logging
import traceback

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import get_code_host_verifier
from app.core.ports import AccountCheck, AccountCheckOutcome
from app.integrations.code_hosts import HttpCodeHostVerifier
from app.main import app
from app.models import Application, Recruiter, Skill
from app.seed.loader import load_catalog, seed_catalog
from app.services import applications as applications_service
from tests.fakes import FakeCodeHostVerifier
from tests.helpers import published_opening

NAME = "Lucía Gómez"
EMAIL = "Lucia@Example.com"
USERNAME = "zqoctocat"
NOTE = "nota-interna-zq-secreta"
TRACKING_URL = "/v1/applications/tracking"
SQLA = ("sqlalchemy", "sqlalchemy.engine", "sqlalchemy.engine.Engine")
GITHUB_TOKEN = "ghp_zqSecretProviderToken123"
# Lowercase: the logs are compared in lowercase. Name and email in every
# spelling the code could write (accented, folded, padded).
CANDIDATE_DATA = (
    "lucía",
    "lucia",
    "gómez",
    "gomez",
    "example.com",
    USERNAME,
    NOTE,
)


@pytest.fixture(autouse=True)
def debug_logging(caplog):
    """Root and capture handler at DEBUG, SQLAlchemy statements lifted to INFO."""
    caplog.set_level(logging.DEBUG)
    defaults = {name: logging.getLogger(name).getEffectiveLevel() for name in SQLA}
    # SQLAlchemy pins its loggers to WARNING, so a root DEBUG alone hides its
    # statements. INFO shows each statement and its (hidden) parameters, which
    # is what ``hide_parameters`` protects. Result rows are DEBUG: see the
    # guard test ``test_sqlalchemy_loggers_stay_above_debug...``.
    # httpx/httpcore are NOT lifted: their level is under test.
    caplog.set_level(logging.DEBUG, logger="sqlalchemy")
    caplog.set_level(logging.INFO, logger="sqlalchemy.engine.Engine")
    # ``set_level(..., logger=...)`` also sets the capture handler level: put it
    # back to DEBUG or the app's own DEBUG records would never reach caplog.
    caplog.handler.setLevel(logging.DEBUG)
    return defaults


@pytest.fixture
async def seeded(committed_client, committed_auth_headers, committed_session_factory):
    async with committed_session_factory() as session:
        recruiter = (await session.scalars(select(Recruiter))).one()
        await seed_catalog(session, load_catalog())
        slugs = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        opening = await published_opening(session, recruiter, slugs)
        await session.commit()
        return {
            "skill_id": str(slugs["fastapi"]),
            "url": f"/v1/job-openings/{opening.id}/applications",
            "headers": committed_auth_headers,
        }


@pytest.fixture
def verifier():
    fake = FakeCodeHostVerifier()
    app.dependency_overrides[get_code_host_verifier] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)


def form(**overrides) -> dict:
    data = {
        "candidate_name": NAME,
        "candidate_email": EMAIL,
        "preferred_language": "es",
        "github_username": USERNAME,
        "repo_analysis_consent": True,
    }
    return data | overrides


def logged(caplog) -> str:
    """Message, formatted text (with tracebacks) and raw args of every record."""
    parts = [caplog.text]
    for record in caplog.records:
        parts.append(record.getMessage())
        parts.append(str(record.args))
        parts.append(str(record.exc_text or ""))
    return "\n".join(parts).lower()


def assert_no_leak(caplog, *extra: str, text: str | None = None) -> None:
    """``text``: a snapshot taken before the test's own verification queries
    (their SQL logs would otherwise show the hash the test went to read)."""
    text = logged(caplog) if text is None else text
    for secret in (*CANDIDATE_DATA, *extra):
        assert secret.lower() not in text, f"{secret!r} reached the logs"


async def stored_hash(factory) -> str:
    async with factory() as session:
        return (await session.scalars(select(Application.tracking_token_hash))).one()


async def count_applications(factory) -> int:
    async with factory() as session:
        return await session.scalar(select(func.count(Application.id)))


# --- success, 422, 503, duplicate, tracking, reject --------------------------------


async def test_create_success_logs_no_candidate_data_nor_the_token(
    committed_client, committed_session_factory, seeded, verifier, caplog
):
    # spec 002 §12 · CA-API-34 (crear con éxito)
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    response = await committed_client.post(seeded["url"], json=form())

    assert response.status_code == 201, response.text
    token = response.json()["tracking_token"]
    # Not vacuous: the SQL of the insert was logged (parameters hidden).
    assert any(r.name.startswith("sqlalchemy") for r in caplog.records)
    # The capture handler really lets DEBUG records through.
    assert any(r.levelno == logging.DEBUG for r in caplog.records)
    snapshot = logged(caplog)
    assert_no_leak(
        caplog, token, await stored_hash(committed_session_factory), text=snapshot
    )
    # The write was really committed (fresh session), not just flushed.
    assert await count_applications(committed_session_factory) == 1


async def test_create_with_padded_email_and_declared_skill_logs_nothing_of_it(
    committed_client, seeded, verifier, caplog
):
    # spec 002 §12 · whitespace-padded values must not be logged either
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging
    response = await committed_client.post(
        seeded["url"],
        json=form(
            candidate_email="  LUCIA@Example.COM \t",
            candidate_name=f" {NAME}\n",
            declared_skill_ids=[seeded["skill_id"]],
        ),
    )
    assert response.status_code == 201, response.text
    assert_no_leak(caplog, response.json()["tracking_token"])


@pytest.mark.parametrize(
    "overrides",
    [
        {"candidate_email": "zq-not-an-email"},
        {"candidate_name": "<b>Lucía zq-sent</b>"},
        {"github_username": "zq sent value!"},
        {"preferred_language": "zq-sent"},
        {"candidate_name": {"zq-sent": "Lucía Gómez"}},
        {"candidate_email": ["zq-sent@example.com"]},
        {"candidate_name": 0},
        {"repo_analysis_consent": "zq-sent"},
    ],
    ids=[
        "email",
        "html-name",
        "username",
        "language",
        "dict-name",
        "list-email",
        "zero-name",
        "consent",
    ],
)
async def test_422_returns_no_sent_value_and_logs_none(
    committed_client, committed_session_factory, seeded, verifier, caplog, overrides
):
    # spec 002 §12 · CA-API-34 (422 sin el valor enviado) · validation_fields
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    response = await committed_client.post(seeded["url"], json=form(**overrides))

    assert response.status_code == 422, response.text
    body = response.text.lower()
    assert "zq-sent" not in body
    assert "zq sent" not in body
    assert "zq-not-an-email" not in body
    for secret in ("lucía", "lucia@", "gómez", "example.com"):
        assert secret not in body
    assert set(response.json()) <= {"code", "message", "fields"}
    assert_no_leak(caplog, "zq-sent", "zq sent", "zq-not-an-email")
    assert await count_applications(committed_session_factory) == 0


async def test_422_without_evidence_source_logs_no_candidate_data(
    committed_client, seeded, verifier, caplog
):
    # spec 002 §12 · 422 raised by the service, not by the schema
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging
    response = await committed_client.post(
        seeded["url"], json=form(github_username=None, repo_analysis_consent=False)
    )
    assert response.status_code == 422
    assert response.json()["code"] == "application_requires_evidence_source"
    assert_no_leak(caplog, USERNAME)


async def test_provider_503_logs_no_candidate_data(
    committed_client, committed_session_factory, seeded, verifier, caplog
):
    # spec 002 §6.3, §12 · CA-API-34 (503 del proveedor)
    verifier.results[USERNAME] = AccountCheck(AccountCheckOutcome.UNAVAILABLE)
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    response = await committed_client.post(seeded["url"], json=form())

    assert response.status_code == 503
    assert response.json()["code"] == "code_host_unavailable"
    assert_no_leak(caplog)
    assert await count_applications(committed_session_factory) == 0


async def test_sequential_duplicate_email_logs_no_candidate_data(
    committed_client, committed_session_factory, seeded, verifier, caplog
):
    # spec 002 §10.2, §12 · CA-API-34 (email duplicado, secuencial)
    first = await committed_client.post(seeded["url"], json=form())
    assert first.status_code == 201, first.text
    token = first.json()["tracking_token"]
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    second = await committed_client.post(
        seeded["url"], json=form(candidate_email="  LUCIA@example.com ")
    )

    assert second.status_code == 409
    assert second.json()["code"] == "application_already_exists"
    assert_no_leak(caplog, token)
    assert await count_applications(committed_session_factory) == 1


@pytest.mark.parametrize("valid", [True, False], ids=["found", "unknown-token"])
async def test_tracking_logs_no_token_nor_candidate_data(
    committed_client, committed_session_factory, seeded, verifier, caplog, valid
):
    # spec 002 §7, §12 · CA-API-34 (seguimiento, token en X-Tracking-Token)
    created = await committed_client.post(seeded["url"], json=form())
    assert created.status_code == 201, created.text
    token = created.json()["tracking_token"]
    sent = token if valid else "zq-unknown-token-value"
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    response = await committed_client.get(
        TRACKING_URL, headers={"X-Tracking-Token": sent}
    )

    assert response.status_code == (200 if valid else 404)
    snapshot = logged(caplog)
    assert_no_leak(
        caplog,
        token,
        sent,
        await stored_hash(committed_session_factory),
        text=snapshot,
    )


async def test_reject_with_note_logs_no_candidate_data_nor_the_note(
    committed_client, committed_session_factory, seeded, verifier, caplog
):
    # spec 002 §9.2, §12 · CA-API-34 (descarte con nota)
    created = await committed_client.post(seeded["url"], json=form())
    assert created.status_code == 201, created.text
    token = created.json()["tracking_token"]
    application_id = created.json()["application_id"]
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    response = await committed_client.post(
        f"/v1/recruiter/applications/{application_id}/reject",
        json={"reasons": ["other"], "internal_note": NOTE},
        headers=seeded["headers"],
    )

    assert response.status_code == 200, response.text
    assert response.json()["rejection_internal_note"] == NOTE
    detail = await committed_client.get(
        f"/v1/recruiter/applications/{application_id}", headers=seeded["headers"]
    )
    assert detail.status_code == 200
    snapshot = logged(caplog)
    assert_no_leak(
        caplog, token, await stored_hash(committed_session_factory), text=snapshot
    )


def test_sqlalchemy_loggers_stay_above_debug_so_result_rows_are_not_logged(
    debug_logging, caplog
):
    # spec 002 §12 · RNF-BE-29: hide_parameters hides bound parameters, not the
    # result rows (name, email, token hash, note) that SQLAlchemy writes when
    # ``sqlalchemy.engine`` is at DEBUG. With the root at DEBUG (as caplog sets
    # it) they must stay at WARNING or higher: first as found at import, then
    # after build_engine runs (``debug_logging`` lifted them for the other tests).
    from app.db.session import build_engine

    for name, level in debug_logging.items():
        assert level >= logging.WARNING, f"{name} is at level {level} by default"
        caplog.set_level(level, logger=name)  # undo the lift; caplog restores it
    engine = build_engine()
    try:
        for name in SQLA:
            assert logging.getLogger(name).getEffectiveLevel() >= logging.WARNING, name
        # ``echo="debug"`` logs rows through the engine's own logger, whatever
        # the standard loggers say.
        assert not engine.sync_engine.logger.isEnabledFor(logging.DEBUG)
    finally:
        engine.sync_engine.dispose()


# --- real GitHub client on MockTransport (plan P-04) -------------------------------


def _ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"type": "User", "login": USERNAME})


def _server_error(request: httpx.Request) -> httpx.Response:
    return httpx.Response(502, text=f"bad gateway for {request.url}")


def _network_error(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(f"cannot connect to {request.url}", request=request)


def _decoding_error(request: httpx.Request) -> httpx.Response:
    raise httpx.DecodingError(f"bad body of {request.url}", request=request)


@pytest.mark.parametrize(
    ("handler", "status"),
    [
        (_ok, 201),
        (_server_error, 503),
        (_network_error, 503),
        (_decoding_error, 503),
    ],
    ids=["200", "502", "connect-error", "decoding-error"],
)
async def test_real_github_client_leaves_no_username_nor_token_in_the_logs(
    committed_client, seeded, caplog, monkeypatch, handler, status
):
    # plan P-04 · spec 002 §6.3, §12 · CA-API-34: httpx logs the full URL (the
    # username) in INFO; its logger must stay at WARNING in the real path.
    monkeypatch.setenv("GITHUB_TOKEN", GITHUB_TOKEN)
    github = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    real = HttpCodeHostVerifier(client=github)
    app.dependency_overrides[get_code_host_verifier] = lambda: real
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging
    try:
        response = await committed_client.post(seeded["url"], json=form())
    finally:
        app.dependency_overrides.pop(get_code_host_verifier, None)
        await github.aclose()

    assert response.status_code == status, response.text
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
    assert logging.getLogger("httpcore").getEffectiveLevel() >= logging.WARNING
    extra = [GITHUB_TOKEN]
    if status == 201:
        extra.append(response.json()["tracking_token"])
    assert_no_leak(caplog, *extra)
    assert GITHUB_TOKEN not in response.text


# --- unexpected IntegrityError (CHECK, not the unique constraint) ------------------


@pytest.fixture
def bad_token_hash(monkeypatch):
    """Make the insert violate ``ck_applications_tracking_token_hash_format``.

    The failing row (name, email, username) goes into the Postgres DETAIL.
    """
    monkeypatch.setattr(
        applications_service, "hash_session_token", lambda token: "not-a-hex-digest"
    )


async def test_unexpected_check_violation_returns_500_internal_error_without_detail(
    committed_client,
    committed_session_factory,
    seeded,
    verifier,
    bad_token_hash,
    caplog,
):
    # spec 002 §12 · plan §9 (Logs) · RNF-BE-29
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging

    response = await committed_client.post(seeded["url"], json=form())

    assert response.status_code == 500
    data = response.json()
    assert data["code"] == "internal_error"
    body = response.text.lower()
    for secret in (*CANDIDATE_DATA, "failing row", "detail", "check constraint"):
        assert secret not in body
    assert_no_leak(caplog, "failing row")
    assert await count_applications(committed_session_factory) == 0


async def test_unexpected_check_violation_traceback_has_no_postgres_detail(
    committed_session_factory, seeded, verifier, bad_token_hash, caplog
):
    # spec 002 §12 · plan §9: what uvicorn.error writes for the re-raised error
    # (ServerErrorMiddleware answers 500 and re-raises; uvicorn logs the
    # traceback with its cause chain) and what the app loggers wrote.
    caplog.clear()  # drop the fixtures' own records; DEBUG is set by debug_logging
    transport = ASGITransport(app=app, raise_app_exceptions=True)
    with pytest.raises(IntegrityError) as raised:
        async with AsyncClient(transport=transport, base_url="http://test") as http:
            await http.post(seeded["url"], json=form())

    # It is the CHECK that failed, so the test is not passing by accident.
    assert "violates check constraint" in str(raised.value)
    assert "tracking_token_hash_format" in str(raised.value)
    uvicorn_log = logging.getLogger("uvicorn.error")
    uvicorn_log.error("Exception in ASGI application\n", exc_info=raised.value)
    rendered = "".join(traceback.format_exception(raised.value)).lower()
    assert "failing row" not in rendered
    assert "detail:" not in rendered
    assert_no_leak(caplog, "failing row")
    assert any(r.name == "uvicorn.error" for r in caplog.records)
