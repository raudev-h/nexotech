"""Applications repository: ``email_exists`` (T-BE-02.03),
``get_by_tracking_token_hash`` (T-BE-03.02) and ``list_for_job_opening``
(T-BE-04.01), plan §7.2."""

import uuid

from sqlalchemy import event, inspect, select
from sqlalchemy.orm import selectinload

from app.core.security import hash_session_token
from app.models import Application, SkillEvidence
from app.models.enums import CodeHostingProvider, EvidenceSource
from app.repositories import applications as applications_repository
from tests.helpers import add_application, create, published_opening


async def test_email_exists_is_true_for_the_same_email_in_the_same_job_opening(
    db_session, recruiter, skills
):
    # spec 002 §10.2 step 5
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "lucia@example.com")
    assert await applications_repository.email_exists(
        db_session, opening.id, "lucia@example.com"
    )


async def test_email_exists_is_false_for_another_email(db_session, recruiter, skills):
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id, "otra@example.com")
    assert not await applications_repository.email_exists(
        db_session, opening.id, "lucia@example.com"
    )


async def test_email_exists_is_false_for_the_same_email_in_another_job_opening(
    db_session, recruiter, skills
):
    # CA-API-22
    first = await create(db_session, recruiter, skills)
    second = await create(db_session, recruiter, skills)
    await add_application(db_session, first.id, "lucia@example.com")
    assert not await applications_repository.email_exists(
        db_session, second.id, "lucia@example.com"
    )


async def test_email_exists_is_false_without_applications(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    assert not await applications_repository.email_exists(
        db_session, opening.id, "lucia@example.com"
    )
    assert not await applications_repository.email_exists(
        db_session, uuid.uuid4(), "lucia@example.com"
    )


def declared(application, skill_id) -> SkillEvidence:
    return SkillEvidence(
        application_id=application.id,
        skill_id=skill_id,
        source=EvidenceSource.DECLARED,
    )


def detected(application, skill_id) -> SkillEvidence:
    # CHECK detected_has_repository_data: provider and repo/evidence urls are required.
    return SkillEvidence(
        application_id=application.id,
        skill_id=skill_id,
        source=EvidenceSource.DETECTED,
        provider=CodeHostingProvider.GITHUB,
        repository_full_name="octocat/hello",
        repository_url="https://github.com/octocat/hello",
        evidence_url="https://github.com/octocat/hello",
    )


# --- get_by_tracking_token_hash (T-BE-03.02, plan §7.2) -----------------------------


async def test_repository_finds_the_application_by_token_hash_with_relations_loaded(
    db_session, recruiter, skills
):
    # spec 002 §7, plan §7.2: lazy="raise" relations must be usable after the call
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(declared(application, skills["fastapi"]))
    await db_session.flush()

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert found.id == application.id
    assert found.job_opening.id == opening.id
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]
    assert found.skill_evidence[0].skill.id == skills["fastapi"]
    assert found.skill_evidence[0].skill.name


async def test_repository_loads_only_declared_evidence_not_detected(
    db_session, recruiter, skills
):
    # plan §7.2: selectinload(skill_evidence.and_(source == declared))
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add_all(
        [
            declared(application, skills["fastapi"]),
            detected(application, skills["docker"]),
            detected(application, skills["fastapi"]),
        ]
    )
    await db_session.flush()

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DECLARED]
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]


async def test_repository_returns_an_empty_evidence_list_without_declared_skills(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(detected(application, skills["docker"]))
    await db_session.flush()

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert found.skill_evidence == []


async def test_repository_returns_none_for_an_unknown_hash(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    assert (
        await applications_repository.get_by_tracking_token_hash(
            db_session, hash_session_token("nobody-has-this-token")
        )
        is None
    )


async def test_repository_returns_only_declared_evidence_even_if_detected_is_already_loaded(
    db_session, recruiter, skills
):
    # plan §7.2: populate_existing must overwrite a collection already in the session
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add_all(
        [
            declared(application, skills["fastapi"]),
            detected(application, skills["docker"]),
            detected(application, skills["fastapi"]),
        ]
    )
    await db_session.flush()
    loaded = (
        await db_session.scalars(
            select(Application).options(selectinload(Application.skill_evidence))
        )
    ).all()
    assert len(loaded[0].skill_evidence) == 3

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DECLARED]


# --- listing (T-BE-04.01) ----------------------------------------------------


async def list_repository(session, job_opening_id, *, offset=0, limit=20, stage=None):
    return await applications_repository.list_for_job_opening(
        session, job_opening_id, stage=stage, offset=offset, limit=limit
    )


async def insert(db_session, job_opening_id, n: int):
    return await add_application(db_session, job_opening_id, f"c{n}@example.com")


async def test_repository_returns_applications_without_relationships_loaded(
    db_session, recruiter, skills
):
    # plan §7.2: no relationships loaded
    opening = await published_opening(db_session, recruiter, skills)
    await insert(db_session, opening.id, 0)
    db_session.expunge_all()  # drop the identity map so nothing is preloaded
    items, _ = await list_repository(db_session, opening.id)
    assert len(items) == 1
    assert {"job_opening", "skill_evidence"} <= inspect(items[0]).unloaded


async def test_repository_lists_with_two_round_trips(db_session, recruiter, skills):
    # plan §7.2: COUNT + page
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await insert(db_session, opening.id, n)
    statements: list[str] = []

    def count(conn, cursor, statement, *args):
        statements.append(statement)

    sync_engine = db_session.bind.sync_engine
    event.listen(sync_engine, "before_cursor_execute", count)
    try:
        await list_repository(db_session, opening.id)
    finally:
        event.remove(sync_engine, "before_cursor_execute", count)
    assert len(statements) == 2


async def test_repository_unknown_opening_id_returns_empty(db_session):
    # the 404 is the service's job; the repository just finds nothing
    items, total = await list_repository(db_session, uuid.uuid4())
    assert list(items) == []
    assert total == 0


# --- get (T-BE-04.03, plan §7.2) ---------------------------------------------


async def test_repository_get_finds_the_application_with_relations_loaded(
    db_session, recruiter, skills
):
    # spec 002 §9.2, plan §7.2: same loaders as get_by_tracking_token_hash
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add_all(
        [
            declared(application, skills["fastapi"]),
            detected(application, skills["docker"]),
        ]
    )
    await db_session.flush()
    db_session.expunge_all()  # nothing preloaded: lazy="raise" must not fire

    found = await applications_repository.get(db_session, application.id)

    assert found is not None
    assert found.id == application.id
    assert found.job_opening.id == opening.id
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DECLARED]
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]
    assert found.skill_evidence[0].skill.name


async def test_repository_get_overwrites_evidence_already_loaded_in_the_session(
    db_session, recruiter, skills
):
    # plan §7.2: populate_existing, like get_by_tracking_token_hash
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add_all(
        [
            declared(application, skills["fastapi"]),
            detected(application, skills["docker"]),
            detected(application, skills["fastapi"]),
        ]
    )
    await db_session.flush()
    loaded = (
        await db_session.scalars(
            select(Application).options(selectinload(Application.skill_evidence))
        )
    ).all()
    assert len(loaded[0].skill_evidence) == 3

    found = await applications_repository.get(db_session, application.id)

    assert found is not None
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DECLARED]


async def test_repository_get_returns_none_for_an_unknown_id(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    await add_application(db_session, opening.id)
    assert await applications_repository.get(db_session, uuid.uuid4()) is None


async def test_repository_get_for_update_returns_the_same_data(
    db_session, recruiter, skills
):
    # plan §7.2: with_for_update(of=Application); the lock itself is tested in phase 6
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add_all(
        [
            declared(application, skills["fastapi"]),
            detected(application, skills["docker"]),
        ]
    )
    await db_session.flush()
    db_session.expunge_all()

    found = await applications_repository.get(
        db_session, application.id, for_update=True
    )

    assert found is not None
    assert found.id == application.id
    assert found.job_opening.id == opening.id
    assert [e.skill_id for e in found.skill_evidence] == [skills["fastapi"]]
    assert found.skill_evidence[0].skill.name


async def test_repository_get_locks_the_application_row_only_with_for_update(
    db_session, recruiter, skills
):
    # plan §7.2: with_for_update(of=Application) only when asked
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(declared(application, skills["fastapi"]))
    await db_session.flush()

    async def statements_of(**kwargs) -> list[str]:
        db_session.expunge_all()
        statements: list[str] = []

        def capture(conn, cursor, statement, *args):
            statements.append(statement)

        sync_engine = db_session.bind.sync_engine
        event.listen(sync_engine, "before_cursor_execute", capture)
        try:
            await applications_repository.get(db_session, application.id, **kwargs)
        finally:
            event.remove(sync_engine, "before_cursor_execute", capture)
        return statements

    plain = await statements_of()
    locked = await statements_of(for_update=True)
    assert not any("FOR UPDATE" in s for s in plain)
    assert any("FOR UPDATE OF applications" in s for s in locked)


async def test_repository_get_for_update_returns_none_for_an_unknown_id(db_session):
    assert (
        await applications_repository.get(db_session, uuid.uuid4(), for_update=True)
        is None
    )


async def test_repository_get_runs_three_round_trips(db_session, recruiter, skills):
    # plan §7.2: application, job opening, declared evidence with skill
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(declared(application, skills["fastapi"]))
    await db_session.flush()
    db_session.expunge_all()
    statements: list[str] = []

    def count(conn, cursor, statement, *args):
        statements.append(statement)

    sync_engine = db_session.bind.sync_engine
    event.listen(sync_engine, "before_cursor_execute", count)
    try:
        await applications_repository.get(db_session, application.id)
    finally:
        event.remove(sync_engine, "before_cursor_execute", count)
    assert len(statements) == 3
