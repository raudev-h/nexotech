"""Sweep loop and ``lifespan`` (T-BE-04.04): spec 003 §6.2, §14; plan P-05, P-07.

Shape chosen by the tests::

    await analysis_service.run_sweep_loop(
        session_factory, launcher, interval_seconds=120, now=<callable -> datetime>
    )

in ``app/services/analysis.py``. One pass = open a session from
``session_factory``, ``sweep_stuck_analyses(session, now())`` (looked up in the
module at call time) and ``launcher.launch(id, "sweep")`` for each id. The first
pass runs at once; then it sleeps ``interval_seconds``. An ``Exception`` in a
pass is logged with ``logger.exception`` and the loop goes on. Cancelling ends it.

The ``lifespan`` (app/main.py) first validates the analysis settings
(``RuntimeError`` aborts startup), then starts the loop with
``analysis_launcher.get_analysis_launcher()`` and, on exit, cancels the loop and
awaits ``launcher.shutdown()`` (before closing the HTTP client and the engine).
Extra approved by Raúl: settings are validated at startup (spec §10.1 says "at
first use").
"""

import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.main import app as fastapi_app
from app.models import Application
from app.models.enums import AnalysisStatus
from app.services import analysis as analysis_service
from app.services import analysis_launcher
from tests.fakes import RecordingLauncher
from tests.helpers import add_analysis_application

NOW = datetime(2030, 6, 1, 12, 0, tzinfo=UTC)
FAST = 0.01
SETTING_NAMES = (
    "ANALYSIS_MAX_REPOSITORIES",
    "EVIDENCE_STRONG_MIN_REPOSITORIES",
    "EVIDENCE_RECENT_ACTIVITY_MONTHS",
    "EVIDENCE_LANGUAGE_MIN_SHARE",
    "GITHUB_RATE_LIMIT_RESERVE",
)
SECRET_EMAIL = "zq-secret@example.com"


class _FakeSession:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, *exc):
        return False


def _fake_factory():
    return _FakeSession()


async def _wait_until(predicate, timeout: float = 3.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate():
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError("condition not reached in time")
        await asyncio.sleep(0.005)


def _start(launcher, *, interval=FAST, factory=_fake_factory, now=lambda: NOW):
    return asyncio.create_task(
        analysis_service.run_sweep_loop(
            factory, launcher, interval_seconds=interval, now=now
        )
    )


async def _stop(task: asyncio.Task) -> None:
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


def _scripted_sweep(monkeypatch, results):
    """Replace ``sweep_stuck_analyses``: each call pops the next result (an
    exception is raised); once exhausted, returns ``[]``. Returns the call log."""
    calls: list[datetime] = []
    queue = list(results)

    async def fake(session, now):
        calls.append(now)
        if queue:
            item = queue.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item
        return []

    monkeypatch.setattr(analysis_service, "sweep_stuck_analyses", fake)
    return calls


# --- the loop ------------------------------------------------------------------


async def test_loop_sweeps_at_startup_without_waiting_for_the_first_interval(
    monkeypatch,
):
    # spec 003 §6.2: "al arrancar y después cada 2 minutos"
    first, second = uuid.uuid4(), uuid.uuid4()
    calls = _scripted_sweep(monkeypatch, [[first, second]])
    launcher = RecordingLauncher()

    task = _start(launcher, interval=3600)
    try:
        await _wait_until(lambda: len(launcher.launched) == 2)
    finally:
        await _stop(task)

    assert len(calls) == 1
    assert launcher.launched == [(first, "sweep", None), (second, "sweep", None)]


async def test_loop_sweeps_again_every_interval(monkeypatch):
    # spec 003 §6.2
    ids = [uuid.uuid4() for _ in range(3)]
    calls = _scripted_sweep(monkeypatch, [[ids[0]], [ids[1]], [ids[2]]])
    launcher = RecordingLauncher()

    task = _start(launcher)
    try:
        await _wait_until(lambda: len(launcher.launched) == 3)
    finally:
        await _stop(task)

    assert [item[0] for item in launcher.launched] == ids
    assert {item[1] for item in launcher.launched} == {"sweep"}
    assert len(calls) >= 3


async def test_loop_does_not_sweep_again_before_the_interval_passes(monkeypatch):
    # spec 003 §6.2: the pause is the interval, not a busy loop
    calls = _scripted_sweep(monkeypatch, [])
    task = _start(RecordingLauncher(), interval=3600)
    try:
        await _wait_until(lambda: len(calls) == 1)
        await asyncio.sleep(0.1)
    finally:
        await _stop(task)

    assert len(calls) == 1


async def test_loop_passes_the_now_from_its_clock_to_the_sweep(monkeypatch):
    # plan P-07: sweep_stuck_analyses(session, now)
    calls = _scripted_sweep(monkeypatch, [])
    task = _start(RecordingLauncher(), now=lambda: NOW)
    try:
        await _wait_until(lambda: len(calls) >= 1)
    finally:
        await _stop(task)

    assert calls[0] == NOW


async def test_loop_default_clock_is_the_real_utc_now(monkeypatch):
    # spec 003 §6.2: without ``now`` the sweep uses the current time
    calls = _scripted_sweep(monkeypatch, [])
    before = datetime.now(UTC)
    task = asyncio.create_task(
        analysis_service.run_sweep_loop(
            _fake_factory, RecordingLauncher(), interval_seconds=3600
        )
    )
    try:
        await _wait_until(lambda: len(calls) >= 1)
    finally:
        await _stop(task)

    assert before <= calls[0] <= datetime.now(UTC) + timedelta(seconds=1)
    assert calls[0].tzinfo is not None


async def test_loop_error_in_sweep_is_logged_and_next_pass_goes_on(monkeypatch, caplog):
    # spec 003 §6.2, §14; T-BE-04.04: an error in a pass does not stop the loop
    later = uuid.uuid4()
    _scripted_sweep(monkeypatch, [RuntimeError(f"boom {SECRET_EMAIL}"), [later]])
    launcher = RecordingLauncher()

    with caplog.at_level(logging.DEBUG):
        task = _start(launcher)
        try:
            await _wait_until(lambda: len(launcher.launched) == 1)
        finally:
            await _stop(task)

    assert launcher.launched == [(later, "sweep", None)]
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert errors[0].exc_info is not None


async def test_loop_database_error_opening_the_session_is_logged_and_loop_goes_on(
    monkeypatch, caplog
):
    # spec 003 §6.2: errors "de BD" outside sweep_stuck_analyses (opening the
    # session) are also caught
    later = uuid.uuid4()
    _scripted_sweep(monkeypatch, [[later]])
    opened = {"count": 0}

    def factory():
        opened["count"] += 1
        if opened["count"] == 1:
            raise OperationalError("SELECT 1", {}, Exception("db down"))
        return _FakeSession()

    launcher = RecordingLauncher()
    with caplog.at_level(logging.DEBUG):
        task = _start(launcher, factory=factory)
        try:
            await _wait_until(lambda: len(launcher.launched) == 1)
        finally:
            await _stop(task)

    assert launcher.launched == [(later, "sweep", None)]
    assert any(r.levelno >= logging.ERROR for r in caplog.records)


async def test_loop_error_in_launch_is_logged_and_next_pass_goes_on(
    monkeypatch, caplog
):
    # spec 003 §6.2: errors "de launch" are caught too
    first, later = uuid.uuid4(), uuid.uuid4()
    _scripted_sweep(monkeypatch, [[first], [later]])

    class FailingOnce(RecordingLauncher):
        def launch(self, application_id, mode, started_at=None):
            if application_id == first:
                raise RuntimeError("launch failed")
            super().launch(application_id, mode, started_at)

    launcher = FailingOnce()
    with caplog.at_level(logging.DEBUG):
        task = _start(launcher)
        try:
            await _wait_until(lambda: len(launcher.launched) == 1)
        finally:
            await _stop(task)

    assert launcher.launched == [(later, "sweep", None)]
    assert any(r.levelno >= logging.ERROR and r.exc_info for r in caplog.records)


async def test_loop_errors_log_no_candidate_data(monkeypatch, caplog):
    # spec 003 §14: the log line of a failed pass carries no candidate data
    # (the exception text is not part of the message either)
    _scripted_sweep(monkeypatch, [RuntimeError(SECRET_EMAIL), []])
    with caplog.at_level(logging.DEBUG):
        task = _start(RecordingLauncher())
        try:
            await _wait_until(
                lambda: any(r.levelno >= logging.ERROR for r in caplog.records)
            )
        finally:
            await _stop(task)

    assert any(r.levelno >= logging.ERROR for r in caplog.records)
    for record in caplog.records:
        assert SECRET_EMAIL not in record.getMessage()


async def test_cancelling_the_loop_while_sleeping_ends_it_without_error(
    monkeypatch, caplog
):
    # spec 003 §6.2: on shutdown the loop is cancelled
    calls = _scripted_sweep(monkeypatch, [])
    with caplog.at_level(logging.DEBUG):
        task = _start(RecordingLauncher(), interval=3600)
        await _wait_until(lambda: len(calls) == 1)
        task.cancel()
        results = await asyncio.gather(task, return_exceptions=True)

    assert task.done()
    assert results[0] is None or isinstance(results[0], asyncio.CancelledError)
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


async def test_cancelling_the_loop_in_the_middle_of_a_sweep_is_not_logged_as_error(
    monkeypatch, caplog
):
    # CancelledError is not an Exception to log and swallow: the loop must end
    started = asyncio.Event()

    async def blocked(session, now):
        started.set()
        await asyncio.sleep(3600)
        return []

    monkeypatch.setattr(analysis_service, "sweep_stuck_analyses", blocked)
    with caplog.at_level(logging.DEBUG):
        task = _start(RecordingLauncher())
        await asyncio.wait_for(started.wait(), 3)
        task.cancel()
        results = await asyncio.wait_for(
            asyncio.gather(task, return_exceptions=True), 3
        )

    assert task.done()
    assert results[0] is None or isinstance(results[0], asyncio.CancelledError)
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


async def test_loop_with_real_database_launches_the_stuck_analysis(
    committed_session_factory,
):
    # production path: real session factory and real sweep_stuck_analyses;
    # now is far in the future so the pending row created "now" is stuck
    async with committed_session_factory() as session:
        recruiter, skills = await _recruiter_and_skills(session)
        application = await add_analysis_application(
            session,
            recruiter,
            skills,
            status=AnalysisStatus.PENDING,
            created_at=NOW - timedelta(minutes=30),
        )
        await session.commit()
        application_id = application.id

    launcher = RecordingLauncher()
    task = _start(
        launcher, interval=3600, factory=committed_session_factory, now=lambda: NOW
    )
    try:
        await _wait_until(lambda: len(launcher.launched) >= 1)
    finally:
        await _stop(task)

    assert launcher.launched == [(application_id, "sweep", None)]
    async with committed_session_factory() as session:
        row = await session.scalar(
            select(Application).where(Application.id == application_id)
        )
    # the sweep only returns ids: the claim belongs to the launcher's task
    assert row.analysis_status == AnalysisStatus.PENDING


async def _recruiter_and_skills(session):
    from app.models import Skill
    from app.seed.loader import load_catalog, seed_catalog
    from app.services import recruiters as recruiters_service

    recruiter = await recruiters_service.create_or_update(
        session,
        email="ana@example.com",
        full_name="Ana Pérez",
        password="correct-horse-battery",
    )
    await seed_catalog(session, load_catalog())
    skills = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
    return recruiter, skills


# --- lifespan --------------------------------------------------------------------


class _OrderedLauncher(RecordingLauncher):
    def __init__(self) -> None:
        super().__init__()
        self.shutdown_calls = 0
        self.loop_alive_at_shutdown: bool | None = None

    async def shutdown(self) -> None:
        self.shutdown_calls += 1
        self.loop_alive_at_shutdown = _sweep_loop_alive()


def _sweep_loop_alive() -> bool:
    return any(
        "run_sweep_loop" in repr(task.get_coro()) and not task.done()
        for task in asyncio.all_tasks()
    )


@pytest.mark.usefixtures("clean_analysis_settings")
async def test_lifespan_starts_the_loop_with_the_process_launcher(monkeypatch):
    # spec 003 §6.2, plan P-07: the sweep runs at startup with the real
    # launcher got through the module (so the suite's recording one is used)
    launcher = _OrderedLauncher()
    monkeypatch.setattr(analysis_launcher, "get_analysis_launcher", lambda: launcher)
    found = uuid.uuid4()
    _scripted_sweep(monkeypatch, [[found]])

    async with fastapi_app.router.lifespan_context(fastapi_app):
        await _wait_until(lambda: len(launcher.launched) == 1)
        assert _sweep_loop_alive()

    assert launcher.launched == [(found, "sweep", None)]


@pytest.mark.usefixtures("clean_analysis_settings")
async def test_lifespan_exit_cancels_the_loop_and_shuts_the_launcher_down(
    monkeypatch,
):
    # spec 003 §6.2, T-BE-04.04: cancel the loop, then ``await launcher.shutdown()``
    launcher = _OrderedLauncher()
    monkeypatch.setattr(analysis_launcher, "get_analysis_launcher", lambda: launcher)
    calls = _scripted_sweep(monkeypatch, [])

    async with fastapi_app.router.lifespan_context(fastapi_app):
        await _wait_until(lambda: len(calls) >= 1)

    assert launcher.shutdown_calls == 1
    # the loop must already be stopped when shutdown runs: otherwise it could
    # launch a task after the launcher drained
    assert launcher.loop_alive_at_shutdown is False
    assert _sweep_loop_alive() is False


@pytest.mark.usefixtures("clean_analysis_settings")
async def test_lifespan_exit_does_not_log_errors(monkeypatch, caplog):
    # cancelling the loop on shutdown is normal, not an ERROR
    monkeypatch.setattr(
        analysis_launcher, "get_analysis_launcher", lambda: _OrderedLauncher()
    )
    calls = _scripted_sweep(monkeypatch, [])

    with caplog.at_level(logging.DEBUG):
        async with fastapi_app.router.lifespan_context(fastapi_app):
            await _wait_until(lambda: len(calls) >= 1)

    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


@pytest.mark.usefixtures("clean_analysis_settings")
async def test_lifespan_still_closes_the_http_client(monkeypatch):
    # the 002 shutdown side effects remain after adding the loop
    from app.integrations.code_hosts import get_http_client

    monkeypatch.setattr(
        analysis_launcher, "get_analysis_launcher", lambda: _OrderedLauncher()
    )
    _scripted_sweep(monkeypatch, [])

    async with fastapi_app.router.lifespan_context(fastapi_app):
        client = get_http_client()
        assert client.is_closed is False

    assert client.is_closed is True


# --- settings validation at startup (extra B) --------------------------------------


@pytest.mark.usefixtures("clean_analysis_settings")
async def test_lifespan_starts_with_default_settings(monkeypatch):
    # spec 003 §10.1: nothing set means defaults, startup works
    monkeypatch.setattr(
        analysis_launcher, "get_analysis_launcher", lambda: _OrderedLauncher()
    )
    _scripted_sweep(monkeypatch, [])

    async with fastapi_app.router.lifespan_context(fastapi_app):
        pass


@pytest.mark.usefixtures("clean_analysis_settings")
async def test_lifespan_starts_with_valid_settings_including_reserve_zero(
    monkeypatch,
):
    # CA-API-41: GITHUB_RATE_LIMIT_RESERVE=0 is valid
    monkeypatch.setattr(
        analysis_launcher, "get_analysis_launcher", lambda: _OrderedLauncher()
    )
    _scripted_sweep(monkeypatch, [])
    monkeypatch.setenv("ANALYSIS_MAX_REPOSITORIES", "5")
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "3")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "6")
    monkeypatch.setenv("EVIDENCE_LANGUAGE_MIN_SHARE", "100")
    monkeypatch.setenv("GITHUB_RATE_LIMIT_RESERVE", "0")

    async with fastapi_app.router.lifespan_context(fastapi_app):
        pass


@pytest.mark.usefixtures("clean_analysis_settings")
@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("ANALYSIS_MAX_REPOSITORIES", "abc"),
        ("ANALYSIS_MAX_REPOSITORIES", "0"),
        ("EVIDENCE_STRONG_MIN_REPOSITORIES", "0"),
        ("EVIDENCE_STRONG_MIN_REPOSITORIES", "1.5"),
        ("EVIDENCE_RECENT_ACTIVITY_MONTHS", "-3"),
        ("EVIDENCE_LANGUAGE_MIN_SHARE", "0"),
        ("EVIDENCE_LANGUAGE_MIN_SHARE", "101"),
        ("GITHUB_RATE_LIMIT_RESERVE", "-1"),
        ("GITHUB_RATE_LIMIT_RESERVE", "mil"),
        # whitespace-only is not "empty": an operator typo must not pass as default
        ("ANALYSIS_MAX_REPOSITORIES", "   "),
        ("EVIDENCE_LANGUAGE_MIN_SHARE", "\t\n"),
        ("GITHUB_RATE_LIMIT_RESERVE", " "),
    ],
)
async def test_lifespan_with_invalid_setting_raises_runtime_error_and_starts_nothing(
    monkeypatch, name, value
):
    # extra B (approved): the app does not start with an invalid setting
    launcher = _OrderedLauncher()
    monkeypatch.setattr(analysis_launcher, "get_analysis_launcher", lambda: launcher)
    calls = _scripted_sweep(monkeypatch, [])
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError, match=name):
        async with fastapi_app.router.lifespan_context(fastapi_app):
            pytest.fail("the app must not start")

    assert calls == []
    assert launcher.launched == []
    assert _sweep_loop_alive() is False


@pytest.mark.usefixtures("clean_analysis_settings")
@pytest.mark.parametrize(
    "name",
    SETTING_NAMES,
)
@pytest.mark.parametrize("value", ["", " 7 "])
async def test_lifespan_accepts_empty_and_padded_values_like_the_getters(
    monkeypatch, name, value
):
    # an empty variable means the default; a value padded with spaces is an
    # integer for ``int()``. Startup must agree with the getters, not be stricter
    monkeypatch.setattr(
        analysis_launcher, "get_analysis_launcher", lambda: _OrderedLauncher()
    )
    _scripted_sweep(monkeypatch, [])
    monkeypatch.setenv(name, value)

    async with fastapi_app.router.lifespan_context(fastapi_app):
        pass
