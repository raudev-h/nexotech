"""Phase 2: recruiter sessions (RF-B-01)."""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.core import security
from app.core.exceptions import InvalidCredentialsException
from app.models import RecruiterSession
from app.scripts import create_recruiter as create_recruiter_script
from app.seed.loader import seed_recruiter
from app.services import auth as auth_service
from tests.conftest import RECRUITER_PASSWORD

# --- T-BE-02.03 · passwords ---------------------------------------------------


def test_rnf_be_03_passwords_use_argon2id_and_never_store_the_password():
    password_hash = security.hash_password("s3cret-password")
    assert password_hash.startswith("$argon2id$")
    assert "s3cret-password" not in password_hash
    assert security.verify_password(password_hash, "s3cret-password")
    assert not security.verify_password(password_hash, "other-password")


def test_verify_password_rejects_a_malformed_hash():
    assert not security.verify_password("not-a-hash", "whatever")


def test_ca_b_01_09_dummy_hash_is_verifiable():
    assert security.get_dummy_password_hash().startswith("$argon2id$")
    assert not security.verify_password(
        security.get_dummy_password_hash(), "any-password"
    )


# --- T-BE-02.04 · session tokens ------------------------------------------------


def test_ca_b_01_06_session_token_has_256_bits_and_is_stored_as_sha256():
    tokens = {security.new_session_token() for _ in range(100)}
    assert len(tokens) == 100
    token = tokens.pop()
    assert len(token) >= 43  # 32 bytes in url-safe base64
    token_hash = security.hash_session_token(token)
    assert len(token_hash) == 64
    assert int(token_hash, 16) >= 0
    assert token not in token_hash
    assert security.SESSION_TTL <= timedelta(hours=8)


# --- T-BE-02.05 / 02.06 · login service ------------------------------------------


async def test_ca_b_01_01_login_creates_a_session(db_session, recruiter):
    now = datetime.now(UTC)
    issued = await auth_service.login(
        db_session,
        email="ANA@example.com",
        password=RECRUITER_PASSWORD,
        client_ip="203.0.113.1",
        now=now,
    )
    assert issued.recruiter.id == recruiter.id
    assert issued.expires_at == now + timedelta(hours=8)
    stored = await db_session.scalar(select(RecruiterSession))
    assert stored.token_hash == security.hash_session_token(issued.token)


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("nobody@example.com", RECRUITER_PASSWORD),
        ("ana@example.com", "wrong-password"),
    ],
)
async def test_ca_api_17_unknown_email_and_wrong_password_fail_the_same(
    db_session, recruiter, email, password
):
    with pytest.raises(InvalidCredentialsException):
        await auth_service.login(
            db_session, email=email, password=password, client_ip="203.0.113.1"
        )


async def test_ca_api_18_inactive_recruiter_cannot_log_in(db_session, recruiter):
    recruiter.is_active = False
    await db_session.commit()
    with pytest.raises(InvalidCredentialsException):
        await auth_service.login(
            db_session,
            email=recruiter.email,
            password=RECRUITER_PASSWORD,
            client_ip="203.0.113.1",
        )


async def test_ca_b_01_09_unknown_email_still_verifies_a_hash(db_session, monkeypatch):
    verified_hashes = []

    def spy(password_hash, password):
        verified_hashes.append(password_hash)
        return False

    monkeypatch.setattr(auth_service, "verify_password", spy)
    with pytest.raises(InvalidCredentialsException):
        await auth_service.login(
            db_session,
            email="nobody@example.com",
            password=RECRUITER_PASSWORD,
            client_ip="203.0.113.1",
        )
    assert verified_hashes == [security.get_dummy_password_hash()]


async def test_login_removes_expired_sessions_of_the_recruiter(db_session, recruiter):
    past = datetime.now(UTC) - timedelta(days=2)
    await auth_service.login(
        db_session,
        email=recruiter.email,
        password=RECRUITER_PASSWORD,
        client_ip="203.0.113.1",
        now=past,
    )
    await auth_service.login(
        db_session,
        email=recruiter.email,
        password=RECRUITER_PASSWORD,
        client_ip="203.0.113.1",
    )
    sessions = await db_session.scalar(
        select(func.count()).select_from(RecruiterSession)
    )
    assert sessions == 1


# --- T-BE-02.07 · POST /v1/auth/login ---------------------------------------------


async def test_ca_b_01_01_login_endpoint_returns_the_session(client, recruiter):
    response = await client.post(
        "/v1/auth/login",
        json={"email": "Ana@Example.com", "password": RECRUITER_PASSWORD},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"token", "expires_at", "recruiter"}
    assert body["recruiter"] == {
        "id": str(recruiter.id),
        "email": "ana@example.com",
        "full_name": "Ana Pérez",
    }
    expires_at = datetime.fromisoformat(body["expires_at"])
    assert expires_at <= datetime.now(UTC) + timedelta(hours=8)


@pytest.mark.parametrize(
    "credentials",
    [
        {"email": "nobody@example.com", "password": RECRUITER_PASSWORD},
        {"email": "ana@example.com", "password": "wrong-password"},
    ],
)
async def test_ca_b_01_02_invalid_credentials_do_not_say_which_field(
    client, recruiter, credentials
):
    response = await client.post("/v1/auth/login", json=credentials)
    assert response.status_code == 401
    assert response.json() == {
        "code": "invalid_credentials",
        "message": "Invalid email or password",
    }


@pytest.mark.parametrize(
    ("credentials", "field"),
    [
        ({"email": "not-an-email", "password": RECRUITER_PASSWORD}, "email"),
        ({"email": "ana@example.com", "password": "short"}, "password"),
        ({"email": "ana@example.com", "password": "x" * 129}, "password"),
    ],
)
async def test_ca_b_01_08_login_validates_email_and_password_length(
    client, credentials, field
):
    response = await client.post("/v1/auth/login", json=credentials)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert field in response.json()["fields"]


# --- T-BE-02.08 · current session ---------------------------------------------------


async def test_ca_api_16_session_token_opens_the_session(client, auth_headers):
    response = await client.get("/v1/auth/session", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["recruiter"]["email"] == "ana@example.com"
    assert "token" not in response.json()


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer "},
        {"Authorization": "Basic YW5hOnB3"},
        {"Authorization": "Bearer not-a-real-token"},
    ],
)
async def test_ca_api_19_missing_or_unknown_token_is_rejected(client, headers):
    response = await client.get("/v1/auth/session", headers=headers)
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"


async def test_ca_api_19_expired_session_is_rejected(client, db_session, recruiter):
    issued = await auth_service.login(
        db_session,
        email=recruiter.email,
        password=RECRUITER_PASSWORD,
        client_ip="203.0.113.1",
        now=datetime.now(UTC) - timedelta(hours=9),
    )
    response = await client.get(
        "/v1/auth/session", headers={"Authorization": f"Bearer {issued.token}"}
    )
    assert response.status_code == 401


async def test_deactivated_recruiter_loses_open_sessions(
    client, db_session, recruiter, auth_headers
):
    recruiter.is_active = False
    await db_session.commit()
    response = await client.get("/v1/auth/session", headers=auth_headers)
    assert response.status_code == 401


# --- T-BE-02.09 · logout --------------------------------------------------------------


async def test_ca_b_01_04_logout_invalidates_the_token(
    client, db_session, auth_headers
):
    response = await client.post("/v1/auth/logout", headers=auth_headers)
    assert response.status_code == 204
    assert (
        await db_session.scalar(select(func.count()).select_from(RecruiterSession)) == 0
    )
    after = await client.get("/v1/auth/session", headers=auth_headers)
    assert after.status_code == 401


async def test_logout_without_session_is_rejected(client):
    response = await client.post("/v1/auth/logout")
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"


# --- T-BE-02.10 · account script ------------------------------------------------------


async def test_ca_b_01_05_script_creates_an_account(db_session):
    account = create_recruiter_script.RecruiterAccount(
        email="Luis@Example.com", full_name="Luis", password="script-password"
    )
    await create_recruiter_script.create_recruiter(db_session, account)
    issued = await auth_service.login(
        db_session,
        email="luis@example.com",
        password="script-password",
        client_ip="203.0.113.1",
    )
    assert issued.recruiter.full_name == "Luis"


def test_ca_b_01_05_script_reads_the_password_from_env_and_never_prints_it(
    monkeypatch, capsys, caplog
):
    saved = []

    async def fake_run(account, session_factory):
        saved.append(account)

    monkeypatch.setattr(create_recruiter_script, "_run", fake_run)
    with caplog.at_level(logging.DEBUG):
        exit_code = create_recruiter_script.main(
            ["--email", "luis@example.com", "--full-name", "Luis"],
            environ={"RECRUITER_PASSWORD": "env-password-123"},
            prompt=lambda _: pytest.fail("must not prompt when the env var is set"),
            session_factory=object(),
        )
    assert exit_code == 0
    assert saved[0].password == "env-password-123"
    output = capsys.readouterr()
    assert "env-password-123" not in output.out + output.err + caplog.text
    assert "env-password-123" not in repr(saved[0])


def test_script_prompts_when_the_env_var_is_missing(monkeypatch):
    saved = []

    async def fake_run(account, session_factory):
        saved.append(account)

    monkeypatch.setattr(create_recruiter_script, "_run", fake_run)
    create_recruiter_script.main(
        ["--email", "luis@example.com", "--full-name", "Luis"],
        environ={},
        prompt=lambda _: "prompted-password",
        session_factory=object(),
    )
    assert saved[0].password == "prompted-password"


def test_script_rejects_a_short_password(capsys):
    exit_code = create_recruiter_script.main(
        ["--email", "luis@example.com", "--full-name", "Luis"],
        environ={"RECRUITER_PASSWORD": "short"},
        session_factory=object(),
    )
    assert exit_code == 1
    assert "short" not in capsys.readouterr().err.replace("Invalid password", "")


# --- T-BE-02.11 · seed recruiter ------------------------------------------------------


async def test_ca_api_02_seed_without_env_does_not_create_a_recruiter(
    db_session, caplog
):
    assert await seed_recruiter(db_session, {}) is None
    assert "SEED_RECRUITER_EMAIL" in caplog.text


async def test_ca_api_16_seed_recruiter_can_log_in(client, db_session):
    await seed_recruiter(
        db_session,
        {
            "SEED_RECRUITER_EMAIL": "demo@example.com",
            "SEED_RECRUITER_PASSWORD": "demo-password-1",
        },
    )
    login = await client.post(
        "/v1/auth/login",
        json={"email": "demo@example.com", "password": "demo-password-1"},
    )
    assert login.status_code == 200
    session_info = await client.get(
        "/v1/auth/session",
        headers={"Authorization": f"Bearer {login.json()['token']}"},
    )
    assert session_info.status_code == 200


@pytest.mark.parametrize("password", ["short", "x" * 129])
async def test_seed_rejects_a_password_the_login_would_reject(
    db_session, caplog, password
):
    created = await seed_recruiter(
        db_session,
        {
            "SEED_RECRUITER_EMAIL": "demo@example.com",
            "SEED_RECRUITER_PASSWORD": password,
        },
    )
    assert created is None
    assert "Invalid password" in caplog.text
    assert password not in caplog.text
