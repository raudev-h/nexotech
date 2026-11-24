"""Applications repository: ``email_exists`` (T-BE-02.03),
``get_by_tracking_token_hash`` (T-BE-03.02), ``list_for_job_opening``
(T-BE-04.01) and ``get`` (T-BE-04.03), plan §7.2."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import set_committed_value

from app.core.security import hash_session_token
from app.models import Application, SkillEvidence
from app.models.enums import CodeHostingProvider, EvidenceSource
from app.repositories import applications as applications_repository
from tests.helpers import (
    add_application,
    count_statements,
    create,
    published_opening,
)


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


async def test_repository_loads_declared_and_detected_evidence(
    db_session, recruiter, skills
):
    # 003 plan P-14 (replaces 002 §7.2's declared-only filter)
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
    assert sorted(e.source.value for e in found.skill_evidence) == [
        "declared",
        "detected",
        "detected",
    ]


async def test_repository_returns_detected_evidence_without_declared_skills(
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
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DETECTED]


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


async def test_repository_overwrites_evidence_already_loaded_in_the_session_by_token(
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
    # stale, narrower collection in the session (no pending delete-orphan)
    set_committed_value(loaded[0], "skill_evidence", loaded[0].skill_evidence[:1])
    assert len(loaded[0].skill_evidence) == 1

    found = await applications_repository.get_by_tracking_token_hash(
        db_session, application.tracking_token_hash
    )

    assert found is not None
    assert len(found.skill_evidence) == 3


# --- listing (T-BE-04.01) ----------------------------------------------------


async def list_repository(session, job_opening_id, *, offset=0, limit=20, stage=None):
    return await applications_repository.list_for_job_opening(
        session, job_opening_id, stage=stage, offset=offset, limit=limit
    )


async def test_repository_returns_applications_without_relationships_loaded(
    db_session, recruiter, skills
):
    # plan §7.2: no relationships loaded
    opening = await published_opening(db_session, recruiter, skills)
    await add_application(db_session, opening.id, f"c{0}@example.com")
    db_session.expunge_all()  # drop the identity map so nothing is preloaded
    items, _ = await list_repository(db_session, opening.id)
    assert len(items) == 1
    assert {"job_opening", "skill_evidence"} <= inspect(items[0]).unloaded


async def test_repository_lists_with_one_round_trip(db_session, recruiter, skills):
    # T-BE-07.03: the total comes with the page (window COUNT), not apart.
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await add_application(db_session, opening.id, f"c{n}@example.com")
    with count_statements(db_session) as statements:
        items, total = await list_repository(db_session, opening.id, limit=2)
    assert len(statements) == 1
    assert (len(items), total) == (2, 3)


async def test_repository_page_past_the_end_still_returns_the_total(
    db_session, recruiter, skills
):
    # An empty page has no row to carry the window COUNT: one extra COUNT.
    opening = await published_opening(db_session, recruiter, skills)
    for n in range(3):
        await add_application(db_session, opening.id, f"c{n}@example.com")
    with count_statements(db_session) as statements:
        items, total = await list_repository(db_session, opening.id, offset=20)
    assert (list(items), total) == ([], 3)
    assert len(statements) == 2


async def test_repository_empty_first_page_needs_no_extra_count(
    db_session, recruiter, skills
):
    opening = await published_opening(db_session, recruiter, skills)
    with count_statements(db_session) as statements:
        items, total = await list_repository(db_session, opening.id)
    assert (list(items), total) == ([], 0)
    assert len(statements) == 1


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
    assert sorted(e.source.value for e in found.skill_evidence) == [
        "declared",
        "detected",
    ]
    assert all(e.skill.name for e in found.skill_evidence)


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
    # stale, narrower collection in the session (no pending delete-orphan)
    set_committed_value(loaded[0], "skill_evidence", loaded[0].skill_evidence[:1])
    assert len(loaded[0].skill_evidence) == 1

    found = await applications_repository.get(db_session, application.id)

    assert found is not None
    assert len(found.skill_evidence) == 3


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
    assert sorted(e.skill_id for e in found.skill_evidence) == sorted(
        [skills["fastapi"], skills["docker"]]
    )
    assert all(e.skill.name for e in found.skill_evidence)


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
        with count_statements(db_session) as statements:
            await applications_repository.get(db_session, application.id, **kwargs)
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


@pytest.mark.parametrize("for_update", [False, True])
async def test_repository_get_runs_three_statements(
    db_session, recruiter, skills, for_update
):
    # P-14 alternative (measured in production, spec 003 §21): application with
    # its opening, then the evidence with its skill: 2 statements (+1, 004).
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(declared(application, skills["fastapi"]))
    db_session.add(declared(application, skills["postgresql"]))
    await db_session.flush()
    db_session.expunge_all()
    with count_statements(db_session) as statements:
        found = await applications_repository.get(
            db_session, application.id, for_update=for_update
        )
    # spec 004 plan P-14: + 1 statement for the opening's requirements
    assert len(statements) == 3
    # One application, both skills once.
    assert sorted(e.skill.slug for e in found.skill_evidence) == [
        "fastapi",
        "postgresql",
    ]
    assert found.job_opening.id == opening.id


async def test_repository_tracking_lookup_runs_two_statements(
    db_session, recruiter, skills
):
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(declared(application, skills["fastapi"]))
    await db_session.flush()
    db_session.expunge_all()
    with count_statements(db_session) as statements:
        found = await applications_repository.get_by_tracking_token_hash(
            db_session, application.tracking_token_hash
        )
    assert len(statements) == 2
    assert [e.skill.slug for e in found.skill_evidence] == ["fastapi"]


async def test_repository_detail_statements_do_not_grow_with_the_evidence(
    db_session, recruiter, skills
):
    # No N+1: 3 statements (2 of 003 P-14 + requirements) with 1, 20 and 100 rows.
    opening = await create(db_session, recruiter, skills)
    counts = []
    for rows, email in (
        (1, "a@example.com"),
        (20, "b@example.com"),
        (100, "c@example.com"),
    ):
        application = await add_application(db_session, opening.id, email)
        db_session.add(declared(application, skills["fastapi"]))
        for n in range(rows - 1):
            evidence = detected(application, skills["python"])
            evidence.repository_full_name = f"octocat/repo{n}"
            evidence.repository_url = f"https://github.com/octocat/repo{n}"
            evidence.evidence_url = f"https://github.com/octocat/repo{n}/a.txt"
            db_session.add(evidence)
        await db_session.flush()
        db_session.expunge_all()
        with count_statements(db_session) as statements:
            found = await applications_repository.get(db_session, application.id)
        assert len(found.skill_evidence) == rows
        counts.append(len(statements))
    assert counts == [3, 3, 3]


async def test_repository_detail_does_not_select_the_opening_description(
    db_session, recruiter, skills
):
    # The opening columns repeated per evidence row cost round trips (P-14).
    opening = await create(db_session, recruiter, skills)
    application = await add_application(db_session, opening.id)
    db_session.add(declared(application, skills["fastapi"]))
    await db_session.flush()
    for lookup, argument in (
        (applications_repository.get, application.id),
        (
            applications_repository.get_by_tracking_token_hash,
            application.tracking_token_hash,
        ),
    ):
        db_session.expunge_all()
        with count_statements(db_session) as statements:
            found = await lookup(db_session, argument)
        assert "job_openings_1.description" not in statements[0]
        assert "job_openings_1.title" in statements[0]
        assert "description" in inspect(found.job_opening).unloaded


async def test_verify_ownership_keeps_the_first_date(db_session, recruiter, skills):
    # spec 003 §8.2: the first verification wins
    opening = await create(db_session, recruiter, skills)
    application = await add_application(
        db_session, opening.id, "lucia@example.com", github_username="octocat"
    )
    first = datetime(2026, 1, 1, tzinfo=UTC)
    await applications_repository.verify_ownership(db_session, application.id, first)
    await applications_repository.verify_ownership(
        db_session, application.id, first + timedelta(days=1)
    )
    await db_session.refresh(application)
    assert application.github_ownership_verified_at == first
