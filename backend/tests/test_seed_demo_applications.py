"""T-BE-08.01 · ``--with-demo-applications`` (spec 003 §13.2; plan P-17; RNF-BE-31).

Assumed entry point (the spec names only the CLI flag): the loader function
``app.seed.loader.seed_demo_applications(session, environ)``, a sibling of
``seed_recruiter(session, environ)``. It reads ``SEED_DEMO_GITHUB_USERNAME`` and
``SEED_FRONTEND_URL`` from ``environ``, adds the applications to the demo job
opening, commits, and writes the tracking links with ``print()``.
"""

import logging
import re

import pytest
from sqlalchemy import delete, func, select

from app.core.security import hash_session_token
from app.models import Application, SkillEvidence
from app.models.enums import AnalysisStatus, ApplicationStage, EvidenceSource
from app.seed.loader import seed_demo_job_opening
from tests.helpers import logged

USERNAME = "team-member-zq"
FRONTEND = "https://front.example.test"
DEFAULT_FRONTEND = "https://nexotech.anielvarela64.workers.dev"
LINK = re.compile(r"^(?P<base>\S+)/tracking#(?P<token>\S+)$", re.MULTILINE)


@pytest.fixture
async def demo_opening(db_session, recruiter, skills):
    assert await seed_demo_job_opening(db_session, recruiter) is True


async def seed_demo_applications(session, environ):
    # Imported late so each test fails on its own while the function is missing.
    from app.seed import loader

    return await loader.seed_demo_applications(session, environ)


def env(**overrides: str) -> dict[str, str]:
    base = {"SEED_DEMO_GITHUB_USERNAME": USERNAME, "SEED_FRONTEND_URL": FRONTEND}
    return {k: v for k, v in (base | overrides).items() if v is not None}


async def applications(db_session) -> list[Application]:
    result = await db_session.scalars(select(Application))
    return list(result)


async def declared(db_session, application: Application) -> set:
    rows = await db_session.scalars(
        select(SkillEvidence).where(SkillEvidence.application_id == application.id)
    )
    return {(row.skill_id, row.source) for row in rows}


def links(out: str) -> list[re.Match]:
    return list(LINK.finditer(out))


# --- the applications -----------------------------------------------------------------


async def test_seed_creates_the_demo_account_application_in_pending_with_consent(
    db_session, demo_opening, capsys
):
    # spec 003 §13.2; plan P-17
    await seed_demo_applications(db_session, env())
    with_account = [a for a in await applications(db_session) if a.github_username]
    assert len(with_account) == 1
    application = with_account[0]
    assert application.github_username == USERNAME
    assert application.repo_analysis_consent is True
    assert application.analysis_status == AnalysisStatus.PENDING
    assert application.stage == ApplicationStage.RECEIVED


async def test_seed_account_candidate_declares_docker(
    db_session, demo_opening, skills, capsys
):
    # spec 003 CA-F1-02-11: the demo candidate declares Docker
    await seed_demo_applications(db_session, env())
    (application,) = [a for a in await applications(db_session) if a.github_username]
    assert await declared(db_session, application) == {
        (skills["docker"], EvidenceSource.DECLARED)
    }


async def test_seed_creates_three_synthetic_candidates_with_only_declared_skills(
    db_session, demo_opening, capsys
):
    # spec 003 §13.2: "dos o tres"; tasks: "tres candidatos sintéticos"
    await seed_demo_applications(db_session, env())
    synthetic = [a for a in await applications(db_session) if not a.github_username]
    assert len(synthetic) == 3
    for application in synthetic:
        assert application.repo_analysis_consent is False
        assert application.analysis_status == AnalysisStatus.NOT_APPLICABLE
        evidence = await declared(db_session, application)
        assert evidence
        assert {source for _, source in evidence} == {EvidenceSource.DECLARED}


async def test_seed_synthetic_candidates_have_distinct_declared_skills(
    db_session, demo_opening, capsys
):
    # spec 003 §13.2: "distintas entre sí"
    await seed_demo_applications(db_session, env())
    synthetic = [a for a in await applications(db_session) if not a.github_username]
    sets = [
        frozenset(skill for skill, _ in await declared(db_session, a))
        for a in synthetic
    ]
    assert len(set(sets)) == 3


async def test_seed_application_emails_are_distinct_lowercase_and_not_real_domains(
    db_session, demo_opening, capsys
):
    # RNF-BE-31: nothing of third parties; synthetic data only
    await seed_demo_applications(db_session, env())
    emails = [a.candidate_email for a in await applications(db_session)]
    assert len(emails) == 4
    assert len(set(emails)) == 4
    assert all(email == email.lower() for email in emails)
    assert all(
        email.endswith(("@example.com", "@example.org", "@example.net"))
        for email in emails
    )


async def test_seed_marks_nothing_as_verified(db_session, demo_opening, capsys):
    # spec 003 §13.2: "El seed no marca nada como verificado"
    await seed_demo_applications(db_session, env())
    rows = await applications(db_session)
    assert rows
    assert all(a.github_ownership_verified_at is None for a in rows)


async def test_seed_does_not_launch_any_analysis(
    db_session, demo_opening, recording_launcher, capsys
):
    # spec 003 §13.2: created in pending; the production sweep analyses them (§6.2)
    await seed_demo_applications(db_session, env())
    assert recording_launcher.launched == []


async def test_seed_applications_belong_to_the_demo_job_opening(
    db_session, demo_opening, capsys
):
    from app.repositories import job_openings as job_openings_repository
    from app.seed.loader import DEMO_JOB_OPENING_TITLE

    await seed_demo_applications(db_session, env())
    opening_id = await job_openings_repository.get_id_by_title(
        db_session, DEMO_JOB_OPENING_TITLE
    )
    rows = await applications(db_session)
    assert len(rows) == 4
    assert {a.job_opening_id for a in rows} == {opening_id}


async def test_seed_commits_the_applications(db_session, demo_opening, capsys):
    # savepoint fixture + autoflush can hide a missing commit: roll back and re-read
    await seed_demo_applications(db_session, env())
    await db_session.rollback()
    assert len(await applications(db_session)) == 4


# --- the tracking links ----------------------------------------------------------------


async def test_seed_prints_one_tracking_link_per_new_application(
    db_session, demo_opening, capsys
):
    # spec 003 §13.2; plan P-17
    await seed_demo_applications(db_session, env())
    found = links(capsys.readouterr().out)
    assert len(found) == 4
    assert {m["base"] for m in found} == {FRONTEND}
    assert len({m["token"] for m in found}) == 4


async def test_seed_printed_tokens_match_the_stored_hashes(
    db_session, demo_opening, capsys
):
    await seed_demo_applications(db_session, env())
    tokens = [m["token"] for m in links(capsys.readouterr().out)]
    stored = {a.tracking_token_hash for a in await applications(db_session)}
    assert {hash_session_token(token) for token in tokens} == stored


async def test_seed_frontend_url_defaults_when_missing(
    db_session, demo_opening, capsys
):
    # plan P-17: default https://nexotech.anielvarela64.workers.dev
    await seed_demo_applications(db_session, env(SEED_FRONTEND_URL=None))
    found = links(capsys.readouterr().out)
    assert len(found) == 4
    assert {m["base"] for m in found} == {DEFAULT_FRONTEND}


async def test_seed_frontend_url_trailing_slash_is_dropped(
    db_session, demo_opening, capsys
):
    await seed_demo_applications(db_session, env(SEED_FRONTEND_URL=f"{FRONTEND}/"))
    out = capsys.readouterr().out
    assert "//tracking" not in out
    assert {m["base"] for m in links(out)} == {FRONTEND}


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
async def test_seed_frontend_url_defaults_when_blank(
    db_session, demo_opening, capsys, blank
):
    await seed_demo_applications(db_session, env(SEED_FRONTEND_URL=blank))
    assert {m["base"] for m in links(capsys.readouterr().out)} == {DEFAULT_FRONTEND}


async def test_seed_frontend_url_is_trimmed(db_session, demo_opening, capsys):
    await seed_demo_applications(db_session, env(SEED_FRONTEND_URL=f"  {FRONTEND}\n"))
    assert {m["base"] for m in links(capsys.readouterr().out)} == {FRONTEND}


async def test_seed_never_writes_tokens_or_personal_data_through_logging(
    db_session, demo_opening, capsys, caplog, debug_logging
):
    # spec 003 §13.2 "nunca en un log"; §14; RNF-BE-29
    await seed_demo_applications(db_session, env())
    tokens = [m["token"] for m in links(capsys.readouterr().out)]
    assert len(tokens) == 4
    rows = await applications(db_session)
    text = logged(caplog)
    for token in tokens:
        assert token.lower() not in text
    assert "/tracking" not in text
    for application in rows:
        assert application.candidate_email.lower() not in text
        assert application.candidate_name.lower() not in text
    assert USERNAME not in text
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


# --- idempotence and existing emails -------------------------------------------------------


async def test_seed_is_idempotent_and_prints_no_link_the_second_time(
    db_session, demo_opening, capsys
):
    await seed_demo_applications(db_session, env())
    capsys.readouterr()
    await seed_demo_applications(db_session, env())
    assert links(capsys.readouterr().out) == []
    count = await db_session.scalar(select(func.count()).select_from(Application))
    assert count == 4
    evidence = await db_session.scalar(select(func.count()).select_from(SkillEvidence))
    assert evidence == 10  # 3 x 3 declared + docker of the account candidate


async def test_seed_second_run_warns_that_the_links_cannot_be_recovered(
    db_session, demo_opening, capsys, caplog
):
    # plan P-17: "avisa de que su enlace no se puede recuperar"
    await seed_demo_applications(db_session, env())
    first = [m["token"] for m in links(capsys.readouterr().out)]
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        await seed_demo_applications(db_session, env())
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert any("cannot be recovered" in r.getMessage() for r in warnings)
    text = logged(caplog)
    assert all(token.lower() not in text for token in first)
    for application in await applications(db_session):
        assert application.candidate_email.lower() not in text


async def test_seed_leaves_an_existing_email_untouched_and_prints_only_new_links(
    db_session, demo_opening, capsys, caplog
):
    # tasks: "si ya existe el email en la vacante, la deja y avisa"
    await seed_demo_applications(db_session, env())
    capsys.readouterr()
    rows = await applications(db_session)
    keep = next(a for a in rows if a.github_username is None)
    keep_id = keep.id
    gone = next(a for a in rows if a.github_username is None and a.id != keep_id)
    keep_hash = keep.tracking_token_hash
    keep.stage = ApplicationStage.IN_REVIEW
    await db_session.execute(delete(Application).where(Application.id == gone.id))
    await db_session.flush()
    db_session.expire_all()

    with caplog.at_level(logging.WARNING):
        await seed_demo_applications(db_session, env())

    out_links = links(capsys.readouterr().out)
    assert len(out_links) == 1
    assert hash_session_token(out_links[0]["token"]) != keep_hash
    again = await db_session.scalar(
        select(Application).where(Application.id == keep_id)
    )
    assert again.stage == ApplicationStage.IN_REVIEW
    assert again.tracking_token_hash == keep_hash
    assert len(await applications(db_session)) == 4
    assert [r for r in caplog.records if r.levelno == logging.WARNING]


# --- without SEED_DEMO_GITHUB_USERNAME -------------------------------------------------------


@pytest.mark.parametrize("missing", [None, "", "   ", "\t\n"])
async def test_seed_without_demo_github_username_creates_only_the_declared_three_and_warns(
    db_session, demo_opening, capsys, caplog, missing
):
    # tasks: "sin SEED_DEMO_GITHUB_USERNAME crea solo las tres declaradas y avisa"
    with caplog.at_level(logging.WARNING):
        await seed_demo_applications(db_session, env(SEED_DEMO_GITHUB_USERNAME=missing))
    rows = await applications(db_session)
    assert len(rows) == 3
    assert all(a.github_username is None for a in rows)
    assert len(links(capsys.readouterr().out)) == 3
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert any("SEED_DEMO_GITHUB_USERNAME" in r.getMessage() for r in warnings)


@pytest.mark.parametrize(
    "invalid", ["aniel@github", "https://github.com/aniel", "a" * 40]
)
async def test_seed_invalid_demo_github_username_is_treated_as_unset(
    db_session, demo_opening, capsys, caplog, invalid
):
    with caplog.at_level(logging.WARNING):
        await seed_demo_applications(db_session, env(SEED_DEMO_GITHUB_USERNAME=invalid))
    rows = await applications(db_session)
    assert len(rows) == 3
    assert all(a.github_username is None for a in rows)
    assert len(links(capsys.readouterr().out)) == 3
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert any("SEED_DEMO_GITHUB_USERNAME" in r.getMessage() for r in warnings)
    assert invalid not in logged(caplog)


async def test_seed_without_the_demo_opening_creates_nothing_and_warns(
    db_session, capsys, caplog
):
    with caplog.at_level(logging.WARNING):
        created = await seed_demo_applications(db_session, env())
    assert created == 0
    assert await applications(db_session) == []
    assert links(capsys.readouterr().out) == []
    assert [r for r in caplog.records if r.levelno == logging.WARNING]


async def test_seed_trims_a_padded_demo_github_username(
    db_session, demo_opening, capsys
):
    await seed_demo_applications(
        db_session, env(SEED_DEMO_GITHUB_USERNAME=f"  {USERNAME}\t")
    )
    with_account = [a for a in await applications(db_session) if a.github_username]
    assert [a.github_username for a in with_account] == [USERNAME]


async def test_seed_adds_the_account_application_on_a_later_run_once_the_variable_is_set(
    db_session, demo_opening, capsys
):
    await seed_demo_applications(db_session, env(SEED_DEMO_GITHUB_USERNAME=None))
    capsys.readouterr()
    await seed_demo_applications(db_session, env())
    assert len(links(capsys.readouterr().out)) == 1
    assert len(await applications(db_session)) == 4


# --- CLI wiring ------------------------------------------------------------------------------


def test_cli_exposes_the_with_demo_applications_flag(monkeypatch):
    import app.seed.__main__ as cli

    seen: dict = {}

    async def fake_run(**kwargs):
        seen.update(kwargs)

    monkeypatch.setattr(cli, "run", fake_run)
    cli.main(["--with-demo-applications"])
    assert seen.get("with_demo_applications") is True
    seen.clear()
    cli.main([])
    assert seen.get("with_demo_applications") is False


async def test_cli_run_calls_seed_demo_applications_only_with_the_flag(monkeypatch):
    import app.seed.__main__ as cli

    calls: list[object] = []

    async def noop(*args, **kwargs):
        return None

    async def spy(session, environ):
        calls.append(environ)
        return 0

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

    monkeypatch.setattr(cli, "load_catalog", list)
    monkeypatch.setattr(cli, "get_sessionmaker", lambda: FakeSession)
    monkeypatch.setattr(cli, "seed_catalog", lambda *a: noop())
    monkeypatch.setattr(cli, "seed_recruiter", noop)
    monkeypatch.setattr(cli, "seed_demo_job_opening", noop)
    monkeypatch.setattr(cli, "dispose_engine", noop)
    monkeypatch.setattr(cli, "seed_demo_applications", spy)
    await cli.run(with_demo_job_openings=False, with_demo_applications=False)
    assert calls == []
    await cli.run(with_demo_job_openings=False, with_demo_applications=True)
    assert len(calls) == 1
