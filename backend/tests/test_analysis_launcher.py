"""``AnalysisLauncher`` (T-BE-04.01): spec 003 §6.2, §6.4, §14; CA-F1-01-18;
plan P-05, P-06.

Shape chosen by the tests (minimal injection, all keyword-only and optional)::

    AnalysisLauncher(session_factory=..., reader_factory=..., run=...)
    launcher.launch(application_id, mode, started_at=None)   # sync, returns at once
    await launcher.shutdown()
    launcher._tasks                                           # set of live tasks

``run`` has the signature of ``run_analysis`` minus the timeout:
``run(application_id, started_at, reader, session_factory)``. Defaults:
``get_sessionmaker()``, ``get_github_reader`` and ``run_analysis``, resolved
lazily. Claims are real (``committed_session_factory``); only ``run`` is a double,
except in the wiring test, which goes through ``run_analysis`` with a real
``HttpGitHubReader`` on ``httpx.MockTransport``.
"""

import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.integrations.github import HttpGitHubReader
from app.models import Application, Skill
from app.models.enums import AnalysisStatus
from app.repositories import applications as applications_repository
from app.seed.loader import load_catalog, seed_catalog
from app.services import analysis_launcher
from app.services import recruiters as recruiters_service
from app.services.analysis_launcher import AnalysisLauncher
from app.services.analysis_launcher import (
    get_analysis_launcher as real_get_analysis_launcher,
)
from tests.fakes import RecordingLauncher
from tests.helpers import T0, USERNAME, add_application, published_opening

EMAIL = "zq-lucia@example.com"
NAME = "Lucía Gómez"


async def _make_applications(factory, count: int) -> list[uuid.UUID]:
    """Committed ``pending`` applications, each with a GitHub account."""
    async with factory() as session:
        recruiter = await recruiters_service.create_or_update(
            session,
            email="ana@example.com",
            full_name="Ana Pérez",
            password="correct-horse-battery",
        )
        await seed_catalog(session, load_catalog())
        ids = {s.slug: s.id for s in (await session.scalars(select(Skill))).all()}
        opening = await published_opening(session, recruiter, ids)
        created = []
        for index in range(count):
            application = await add_application(
                session,
                opening.id,
                email=EMAIL if index == 0 else f"zq-{index}@example.com",
                github_username=USERNAME if index == 0 else f"zq-user-{index}",
                declared_skill_ids=[ids["fastapi"]],
            )
            created.append(application.id)
        await session.commit()
    return created


async def _snapshot(factory) -> dict[uuid.UUID, tuple[AnalysisStatus, datetime | None]]:
    async with factory() as session:
        rows = (
            await session.execute(
                select(
                    Application.id,
                    Application.analysis_status,
                    Application.analysis_started_at,
                ).execution_options(populate_existing=True)
            )
        ).all()
    return {row[0]: (row[1], row[2]) for row in rows}


async def _wait_until(predicate, timeout: float = 5) -> None:
    async with asyncio.timeout(timeout):
        while not predicate():
            await asyncio.sleep(0.01)


async def _settle() -> None:
    """Give any task that wrongly proceeds time to do it."""
    await asyncio.sleep(0.2)


class Runs:
    """A ``run`` double that records calls and can wait for a gate."""

    def __init__(self, gate: asyncio.Event | None = None, fail=None) -> None:
        self.gate = gate
        self.fail = fail or {}  # application_id -> exception instance
        self.calls: list[tuple] = []
        self.cancelled: list[uuid.UUID] = []
        self.done: list[uuid.UUID] = []

    async def __call__(self, application_id, started_at, reader, session_factory):
        self.calls.append((application_id, started_at, reader, session_factory))
        try:
            if self.gate is not None:
                await self.gate.wait()
            if application_id in self.fail:
                raise self.fail[application_id]
        except asyncio.CancelledError:
            self.cancelled.append(application_id)
            raise
        self.done.append(application_id)

    @property
    def ids(self) -> list[uuid.UUID]:
        return [call[0] for call in self.calls]


@pytest.fixture
async def launcher_for(committed_session_factory):
    created: list[AnalysisLauncher] = []

    def build(run, reader_factory=None, session_factory=None) -> AnalysisLauncher:
        launcher = AnalysisLauncher(
            session_factory=session_factory or committed_session_factory,
            reader_factory=reader_factory or object,
            run=run,
        )
        created.append(launcher)
        return launcher

    yield build
    for launcher in created:
        await launcher.shutdown()


# --- concurrency (CA-F1-01-18, spec §6.2, P-06) ---------------------------


async def test_fourth_analysis_does_not_claim_until_one_finishes(
    committed_session_factory, launcher_for
):
    # spec 003 CA-F1-01-18, §6.2, plan P-06
    ids = await _make_applications(committed_session_factory, 4)
    gate = asyncio.Event()
    runs = Runs(gate)
    launcher = launcher_for(runs)

    for application_id in ids:
        launcher.launch(application_id, "created")
    await _wait_until(lambda: len(runs.calls) == 3)
    await _settle()

    snapshot = await _snapshot(committed_session_factory)  # another connection
    running = {i for i, (s, _) in snapshot.items() if s == AnalysisStatus.RUNNING}
    assert running == set(runs.ids)
    assert len(running) == 3
    waiting = (set(ids) - running).pop()
    assert snapshot[waiting] == (AnalysisStatus.PENDING, None)
    assert len(runs.calls) == 3

    gate.set()
    await _wait_until(lambda: len(runs.done) == 4)
    snapshot = await _snapshot(committed_session_factory)
    assert {s for s, _ in snapshot.values()} == {AnalysisStatus.RUNNING}
    assert runs.ids[3] == waiting  # it was the one that waited


async def test_launch_returns_without_waiting_for_the_analysis(
    committed_session_factory, launcher_for
):
    # spec 003 §6.2 "la respuesta no espera" (RNF-BE-10)
    (application_id,) = await _make_applications(committed_session_factory, 1)
    runs = Runs(asyncio.Event())
    launcher = launcher_for(runs)

    result = launcher.launch(application_id, "created")

    assert result is None
    assert runs.calls == []  # the task has not even had a turn yet
    assert len(launcher._tasks) == 1


async def test_database_is_not_in_use_while_run_executes(
    committed_session_factory, launcher_for
):
    # spec 003 §6.2: the database only to claim and to save
    (application_id,) = await _make_applications(committed_session_factory, 1)
    pool = committed_session_factory.kw["bind"].sync_engine.pool
    checked_out_in_run: list[int] = []

    async def run(application_id, started_at, reader, session_factory):
        checked_out_in_run.append(pool.checkedout())

    launcher = launcher_for(run)
    launcher.launch(application_id, "created")
    await _wait_until(lambda: not launcher._tasks)

    assert checked_out_in_run == [0]


# --- claiming (P-06, §6.4) ---------------------------------------------------


async def test_task_claims_with_a_short_committed_session_and_passes_started_at(
    committed_session_factory, launcher_for
):
    # spec 003 §6.2, plan P-06: the claim is committed and its started_at goes to run
    (application_id,) = await _make_applications(committed_session_factory, 1)
    runs = Runs()
    launcher = launcher_for(runs)
    before = datetime.now(UTC)

    launcher.launch(application_id, "created")
    await _wait_until(lambda: len(runs.done) == 1)

    (status, started_at) = (await _snapshot(committed_session_factory))[application_id]
    assert status == AnalysisStatus.RUNNING
    assert started_at is not None
    assert before - timedelta(seconds=1) <= started_at <= datetime.now(UTC)
    assert runs.calls[0][1] == started_at


async def test_lost_claim_ends_without_calling_run(
    committed_session_factory, launcher_for
):
    # spec 003 §6.2 "la tarea original lo ve al reclamar y no hace nada"
    (application_id,) = await _make_applications(committed_session_factory, 1)
    async with committed_session_factory() as session:
        taken = await applications_repository.claim_for_analysis(
            session, application_id, "created", T0
        )
        await session.commit()
    runs = Runs()
    launcher = launcher_for(runs)

    launcher.launch(application_id, "created")
    await _wait_until(lambda: not launcher._tasks)
    await _settle()

    assert runs.calls == []
    assert (await _snapshot(committed_session_factory))[application_id] == (
        AnalysisStatus.RUNNING,
        taken,
    )


async def test_mode_is_passed_to_the_claim(committed_session_factory, launcher_for):
    # spec 003 §6.2, plan P-06: sweep only claims a stuck analysis; a fresh
    # pending one is not stuck, so the same row that "created" would claim is not
    (application_id,) = await _make_applications(committed_session_factory, 1)
    runs = Runs()
    launcher = launcher_for(runs)

    launcher.launch(application_id, "sweep")
    await _wait_until(lambda: not launcher._tasks)
    await _settle()

    assert runs.calls == []
    assert (await _snapshot(committed_session_factory))[application_id] == (
        AnalysisStatus.PENDING,
        None,
    )


async def test_launch_with_started_at_does_not_claim_and_passes_it_to_run(
    committed_session_factory, launcher_for
):
    # spec 003 §6.4, plan P-06: the endpoint already claimed; the task does not
    (application_id,) = await _make_applications(committed_session_factory, 1)
    runs = Runs()
    launcher = launcher_for(runs)

    launcher.launch(application_id, "relaunch", started_at=T0)
    await _wait_until(lambda: len(runs.done) == 1)

    assert runs.calls[0][:2] == (application_id, T0)
    # The row was left alone: a claim would have made it running.
    assert (await _snapshot(committed_session_factory))[application_id] == (
        AnalysisStatus.PENDING,
        None,
    )


async def test_relaunch_waits_for_a_free_slot(committed_session_factory, launcher_for):
    # spec 003 §6.2: 3 at a time also for relaunches (the task waits for a slot)
    ids = await _make_applications(committed_session_factory, 4)
    gate = asyncio.Event()
    runs = Runs(gate)
    launcher = launcher_for(runs)

    for application_id in ids[:3]:
        launcher.launch(application_id, "created")
    launcher.launch(ids[3], "relaunch", started_at=T0)
    await _wait_until(lambda: len(runs.calls) == 3)
    await _settle()
    assert len(runs.calls) == 3

    gate.set()
    await _wait_until(lambda: len(runs.done) == 4)
    assert runs.ids[3] == ids[3]


# --- injected pieces ------------------------------------------------------------


async def test_each_run_gets_a_new_reader_and_the_injected_session_factory(
    committed_session_factory, launcher_for
):
    # spec 003 §6.2; plan P-06 "un lector nuevo"
    ids = await _make_applications(committed_session_factory, 2)
    runs = Runs()
    readers: list[object] = []

    def reader_factory():
        readers.append(object())
        return readers[-1]

    launcher = launcher_for(runs, reader_factory=reader_factory)
    for application_id in ids:
        launcher.launch(application_id, "created")
    await _wait_until(lambda: len(runs.done) == 2)

    passed = [call[2] for call in runs.calls]
    assert len(readers) == 2
    assert passed[0] is not passed[1]
    assert {id(r) for r in passed} == {id(r) for r in readers}
    assert all(call[3] is committed_session_factory for call in runs.calls)


# --- unexpected errors (orchestrator decision) --------------------------------


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("invalid configuration"),
        ValueError("bad value"),
        OSError("socket closed"),
        OperationalError("SELECT 1", {}, Exception("connection lost")),
    ],
)
async def test_unexpected_error_in_run_is_logged_with_only_the_id_and_launcher_goes_on(
    error, committed_session_factory, launcher_for, caplog
):
    # spec 003 §6.2, §14; orchestrator decision (logger.exception, id only)
    ids = await _make_applications(committed_session_factory, 2)
    runs = Runs(fail={ids[0]: error})
    launcher = launcher_for(runs)
    caplog.set_level(logging.DEBUG)

    launcher.launch(ids[0], "created")
    await _wait_until(lambda: not launcher._tasks)
    launcher.launch(ids[1], "created")
    await _wait_until(lambda: not launcher._tasks and len(runs.done) == 1)

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert errors[0].exc_info is not None  # logger.exception
    message = errors[0].getMessage()
    assert str(ids[0]) in message
    for private in (EMAIL, NAME, USERNAME, "Lucía"):
        assert private not in message
    assert runs.done == [ids[1]]  # the next launch still ran


async def test_failing_tasks_release_their_slot(
    committed_session_factory, launcher_for
):
    # spec 003 §6.2: three failures must not leave the semaphore exhausted
    ids = await _make_applications(committed_session_factory, 4)
    runs = Runs(fail={i: RuntimeError("boom") for i in ids[:3]})
    launcher = launcher_for(runs)

    for application_id in ids[:3]:
        launcher.launch(application_id, "created")
    await _wait_until(lambda: not launcher._tasks)
    launcher.launch(ids[3], "created")
    await _wait_until(lambda: runs.done == [ids[3]])


async def test_error_while_claiming_is_logged_and_does_not_stop_the_launcher(
    committed_session_factory, launcher_for, caplog
):
    # spec 003 §6.2, §14: a database error is not in the family run_analysis handles
    ids = await _make_applications(committed_session_factory, 2)
    calls = {"n": 0}

    def flaky_factory():
        calls["n"] += 1
        if calls["n"] == 1:
            raise OperationalError("UPDATE", {}, Exception("connection lost"))
        return committed_session_factory()

    runs = Runs()
    launcher = launcher_for(runs, session_factory=flaky_factory)
    caplog.set_level(logging.DEBUG)

    launcher.launch(ids[0], "created")
    await _wait_until(lambda: not launcher._tasks)
    launcher.launch(ids[1], "created")
    await _wait_until(lambda: runs.done == [ids[1]])

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert str(ids[0]) in errors[0].getMessage()
    for private in (EMAIL, NAME, USERNAME):
        assert private not in errors[0].getMessage()
    assert runs.ids == [ids[1]]
    # The failed claim left the row pending (nothing half-done).
    assert (await _snapshot(committed_session_factory))[ids[0]][0] == (
        AnalysisStatus.PENDING
    )


# --- launch argument validation ------------------------------------------------


async def test_relaunch_without_started_at_is_rejected(launcher_for):
    # spec 003 §6.4: a relaunch always carries the started_at already claimed
    launcher = launcher_for(Runs())

    with pytest.raises(ValueError):
        launcher.launch(uuid.uuid4(), "relaunch")

    assert launcher._tasks == set()


async def test_unknown_mode_is_rejected(launcher_for):
    launcher = launcher_for(Runs())

    with pytest.raises(ValueError):
        launcher.launch(uuid.uuid4(), "bogus")  # type: ignore[arg-type]

    assert launcher._tasks == set()


# --- the set of live tasks and shutdown ----------------------------------------


async def test_live_tasks_are_kept_until_they_finish_and_then_removed(
    committed_session_factory, launcher_for
):
    # plan P-05: without a reference the collector could drop a running task
    (application_id,) = await _make_applications(committed_session_factory, 1)
    gate = asyncio.Event()
    runs = Runs(gate)
    launcher = launcher_for(runs)

    launcher.launch(application_id, "created")
    await _wait_until(lambda: len(runs.calls) == 1)
    assert len(launcher._tasks) == 1

    gate.set()
    await _wait_until(lambda: not launcher._tasks)
    assert launcher._tasks == set()


async def test_tasks_are_removed_after_failed_claim_and_after_error(
    committed_session_factory, launcher_for
):
    # plan P-05: every way of ending removes the task
    ids = await _make_applications(committed_session_factory, 2)
    async with committed_session_factory() as session:
        await applications_repository.claim_for_analysis(session, ids[1], "created", T0)
        await session.commit()
    runs = Runs(fail={ids[0]: RuntimeError("boom")})
    launcher = launcher_for(runs)

    launcher.launch(ids[0], "created")  # run raises
    launcher.launch(ids[1], "created")  # claim lost
    await _wait_until(lambda: not launcher._tasks)

    assert launcher._tasks == set()


async def test_shutdown_cancels_running_and_waiting_tasks_and_waits_for_them(
    committed_session_factory, launcher_for, caplog
):
    # spec 003 §6.2 "al apagarse ... se cancelan"; CancelledError is not an error
    ids = await _make_applications(committed_session_factory, 4)
    runs = Runs(asyncio.Event())  # never released
    launcher = launcher_for(runs)
    caplog.set_level(logging.DEBUG)
    for application_id in ids:
        launcher.launch(application_id, "created")
    await _wait_until(lambda: len(runs.calls) == 3)
    tasks = set(launcher._tasks)
    assert len(tasks) == 4

    await launcher.shutdown()

    assert all(task.done() for task in tasks)  # waited, not just asked
    assert all(task.cancelled() for task in tasks)
    assert launcher._tasks == set()
    assert sorted(runs.cancelled) == sorted(runs.ids)
    assert len(runs.cancelled) == 3
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
    snapshot = await _snapshot(committed_session_factory)
    waiting = (set(ids) - set(runs.ids)).pop()
    assert snapshot[waiting] == (AnalysisStatus.PENDING, None)  # never claimed


async def test_shutdown_without_tasks_and_twice_does_nothing(launcher_for):
    # spec 003 §6.2: the lifespan may call it with nothing running
    launcher = launcher_for(Runs())

    async with asyncio.timeout(1):
        await launcher.shutdown()
        await launcher.shutdown()

    assert launcher._tasks == set()


async def test_shutdown_with_finished_and_failed_tasks_does_not_raise(
    committed_session_factory, launcher_for
):
    # spec 003 §6.2: tasks that already ended must not break the shutdown
    ids = await _make_applications(committed_session_factory, 2)
    runs = Runs(fail={ids[0]: RuntimeError("boom")})
    launcher = launcher_for(runs)
    launcher.launch(ids[0], "created")
    launcher.launch(ids[1], "created")
    await _wait_until(lambda: not launcher._tasks)

    await launcher.shutdown()


# --- one instance per process and the suite fixture --------------------------


def test_default_launcher_can_be_built_without_a_loop_or_a_database():
    # plan P-05: defaults are resolved lazily (get_engine pattern)
    launcher = AnalysisLauncher()

    assert launcher._tasks == set()


def test_get_analysis_launcher_returns_the_same_instance():
    # plan P-05: one per process, like get_engine
    real_get_analysis_launcher.cache_clear()
    try:
        first = real_get_analysis_launcher()
        assert isinstance(first, AnalysisLauncher)
        assert real_get_analysis_launcher() is first
    finally:
        real_get_analysis_launcher.cache_clear()


def test_suite_fixture_replaces_the_launcher_with_the_recording_one(
    recording_launcher,
):
    # plan P-05: autouse fixture, like reset_login_rate_limiter
    launcher = analysis_launcher.get_analysis_launcher()

    assert isinstance(launcher, RecordingLauncher)
    assert launcher is recording_launcher
    assert analysis_launcher.get_analysis_launcher() is launcher


def test_recording_launcher_only_notes_id_mode_and_started_at():
    # plan P-05 / tests/fakes.py
    launcher = RecordingLauncher()
    application_id = uuid.uuid4()

    launcher.launch(application_id, "created")
    launcher.launch(application_id, "relaunch", started_at=T0)

    assert launcher.launched == [
        (application_id, "created", None),
        (application_id, "relaunch", T0),
    ]


async def test_recording_launcher_shutdown_is_awaitable():
    await RecordingLauncher().shutdown()


# --- production path ---------------------------------------------------------


@pytest.mark.usefixtures("clean_analysis_settings")
async def test_real_wiring_runs_run_analysis_with_a_real_reader_and_logs_no_private_data(
    committed_session_factory, caplog, monkeypatch
):
    # spec 003 §6.2, §14; plan P-06: default run (run_analysis), real
    # HttpGitHubReader on MockTransport, real claim and save
    # The reader refuses to call GitHub without a token; never depend on the
    # developer's .env (CI has none).
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test-secret-token")
    (application_id,) = await _make_applications(committed_session_factory, 1)
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        if request.url.path == "/rate_limit":
            return httpx.Response(
                200, json={"resources": {"core": {"remaining": 5000}}}
            )
        if request.url.path == "/graphql":
            return httpx.Response(
                200, json={"data": {"user": {"pinnedItems": {"nodes": []}}}}
            )
        return httpx.Response(200, json=[])

    caplog.set_level(logging.DEBUG)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="https://api.github.com"
    ) as client:
        # The defaults, resolved where the launcher looks them up.
        monkeypatch.setattr(
            analysis_launcher, "get_sessionmaker", lambda: committed_session_factory
        )
        monkeypatch.setattr(
            analysis_launcher, "new_github_reader", lambda: HttpGitHubReader(client)
        )
        launcher = AnalysisLauncher()
        try:
            launcher.launch(application_id, "created")
            await _wait_until(lambda: not launcher._tasks)
        finally:
            await launcher.shutdown()

    assert "/rate_limit" in requested
    status, _ = (await _snapshot(committed_session_factory))[application_id]
    assert status not in (AnalysisStatus.PENDING, AnalysisStatus.RUNNING)
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for private in (EMAIL, NAME, USERNAME, "Lucía"):
        assert private not in logged


# --- one live task per application id (extra A, spec 003 §6.2) -------------------


class _Gate:
    """``run`` double that records calls and waits for ``release()``."""

    def __init__(self) -> None:
        self.calls: list[uuid.UUID] = []
        self.event = asyncio.Event()
        self.fail = False

    async def run(self, application_id, started_at, reader, session_factory):
        self.calls.append(application_id)
        await self.event.wait()
        if self.fail:
            raise RuntimeError("boom")


def _gated_launcher(gate: _Gate) -> AnalysisLauncher:
    # "relaunch" with a started_at skips the claim: no database needed
    return AnalysisLauncher(
        session_factory=object(), reader_factory=lambda: object(), run=gate.run
    )


async def _settle() -> None:
    for _ in range(5):
        await asyncio.sleep(0)


async def test_launch_of_an_id_with_a_running_task_is_ignored():
    # extra A: the sweep/created must not duplicate a task that is still running
    gate = _Gate()
    launcher = _gated_launcher(gate)
    application_id = uuid.uuid4()

    launcher.launch(application_id, "relaunch", T0)
    await _settle()
    launcher.launch(application_id, "sweep")
    launcher.launch(application_id, "created")
    await _settle()
    gate.event.set()
    await _settle()

    assert gate.calls == [application_id]
    assert len(launcher._tasks) == 0
    assert launcher._live == {}


async def test_relaunch_is_never_ignored_even_with_a_live_task():
    # the endpoint already claimed the row: dropping it would leave a 202 without
    # analysis until the sweep
    gate = _Gate()
    launcher = _gated_launcher(gate)
    application_id = uuid.uuid4()

    launcher.launch(application_id, "relaunch", T0)
    await _settle()
    launcher.launch(application_id, "relaunch", T0)
    await _settle()
    gate.event.set()
    await _settle()

    assert gate.calls == [application_id, application_id]
    assert launcher._live == {}


async def test_old_task_finishing_does_not_release_the_newer_entry():
    gate = _Gate()
    launcher = _gated_launcher(gate)
    application_id = uuid.uuid4()

    launcher.launch(application_id, "relaunch", T0)
    old = launcher._live[application_id]
    await _settle()
    launcher.launch(application_id, "relaunch", T0)
    new = launcher._live[application_id]
    assert new is not old

    old.cancel()
    await asyncio.gather(old, return_exceptions=True)
    await _settle()

    assert launcher._live.get(application_id) is new
    launcher.launch(application_id, "sweep")
    assert launcher._live[application_id] is new
    gate.event.set()
    await _settle()
    assert launcher._live == {}


async def test_launch_of_an_id_waiting_for_the_semaphore_is_ignored():
    # extra A: "esperando el semáforo o corriendo"
    gate = _Gate()
    launcher = _gated_launcher(gate)
    busy = [uuid.uuid4() for _ in range(3)]
    waiting = uuid.uuid4()
    for application_id in busy:
        launcher.launch(application_id, "relaunch", T0)
    await _settle()
    launcher.launch(waiting, "relaunch", T0)
    await _settle()
    assert waiting not in gate.calls

    launcher.launch(waiting, "sweep")
    assert len(launcher._tasks) == 4
    gate.event.set()
    await _settle()

    assert gate.calls.count(waiting) == 1


async def test_id_is_released_when_its_task_finishes_and_can_launch_again():
    # extra A: after the task ends the id can be launched again
    gate = _Gate()
    launcher = _gated_launcher(gate)
    application_id = uuid.uuid4()

    launcher.launch(application_id, "relaunch", T0)
    await _settle()
    gate.event.set()
    await _settle()
    launcher.launch(application_id, "relaunch", T0)
    await _settle()

    assert gate.calls == [application_id, application_id]


async def test_id_is_released_when_its_task_fails():
    # extra A: a failed task must not block the id forever
    gate = _Gate()
    gate.fail = True
    launcher = _gated_launcher(gate)
    application_id = uuid.uuid4()

    launcher.launch(application_id, "relaunch", T0)
    await _settle()
    gate.event.set()
    await _settle()
    launcher.launch(application_id, "relaunch", T0)
    await _settle()

    assert gate.calls == [application_id, application_id]


async def test_id_is_released_when_its_task_is_cancelled_by_shutdown():
    # extra A: shutdown cancels the task; the id is free afterwards
    gate = _Gate()
    launcher = _gated_launcher(gate)
    application_id = uuid.uuid4()

    launcher.launch(application_id, "relaunch", T0)
    await _settle()
    await launcher.shutdown()
    launcher.launch(application_id, "relaunch", T0)
    await _settle()

    assert gate.calls == [application_id, application_id]
    await launcher.shutdown()


async def test_id_is_released_when_the_claim_finds_nothing_to_do(
    committed_session_factory,
):
    # extra A, production path: real claim; an unknown id returns early
    # (claim gives None) and must free the id
    gate = _Gate()
    launcher = AnalysisLauncher(
        session_factory=committed_session_factory,
        reader_factory=lambda: object(),
        run=gate.run,
    )
    application_id = uuid.uuid4()

    launcher.launch(application_id, "sweep")
    for _ in range(100):
        if not launcher._tasks:
            break
        await asyncio.sleep(0.01)
    launcher.launch(application_id, "sweep")
    # the second launch was not ignored: it created a task (the id was free)
    assert len(launcher._tasks) == 1
    assert application_id in launcher._live
    for _ in range(100):
        if not launcher._tasks:
            break
        await asyncio.sleep(0.01)

    assert gate.calls == []
    assert launcher._tasks == set()
    assert launcher._live == {}


async def test_different_ids_are_not_blocked_by_each_other():
    # extra A: dedupe is per id
    gate = _Gate()
    launcher = _gated_launcher(gate)
    first, second = uuid.uuid4(), uuid.uuid4()

    launcher.launch(first, "relaunch", T0)
    launcher.launch(second, "relaunch", T0)
    await _settle()
    gate.event.set()
    await _settle()

    assert sorted(gate.calls) == sorted([first, second])
