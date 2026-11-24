"""``get_for_analysis_save`` and ``replace_detected_evidence`` (T-BE-03.02):
spec 003 §6.1 (at save time), plan P-08 and §7.2. DB-backed, savepoint session."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, inspect, select

from app.models import SkillEvidence
from app.models.enums import AnalysisStatus, EvidenceSource
from app.repositories import applications as applications_repository
from tests.helpers import add_application, count_statements, create, detected

T1 = datetime(2030, 6, 1, 12, 0, tzinfo=UTC)


async def _application(db_session, recruiter, skills, email="lucia@example.com", **kw):
    opening = await create(db_session, recruiter, skills)
    return await add_application(
        db_session, opening.id, email, github_username="lucia-dev", **kw
    )


async def _evidence(db_session, application_id):
    rows = await db_session.scalars(
        select(SkillEvidence).where(SkillEvidence.application_id == application_id)
    )
    return list(rows)


async def test_get_for_analysis_save_returns_none_for_unknown_id(db_session):
    # spec 003 §6.1
    assert (
        await applications_repository.get_for_analysis_save(db_session, uuid.uuid4())
        is None
    )


async def test_get_for_analysis_save_locks_only_applications_and_loads_no_relations(
    db_session, recruiter, skills
):
    # plan P-08, §7.2
    application = await _application(db_session, recruiter, skills)
    db_session.expunge_all()
    with count_statements(db_session) as statements:
        found = await applications_repository.get_for_analysis_save(
            db_session, application.id
        )
    assert found is not None and found.id == application.id
    assert len(statements) == 1
    sql = statements[0].upper()
    assert "FOR UPDATE OF APPLICATIONS" in sql
    assert "JOIN" not in sql
    unloaded = inspect(found).unloaded
    assert {"job_opening", "skill_evidence"} <= unloaded


async def test_get_for_analysis_save_rereads_the_row_already_in_the_session(
    db_session, recruiter, skills
):
    # plan P-08: populate_existing; claim does not update loaded objects
    application = await _application(db_session, recruiter, skills)
    await db_session.commit()
    assert application.analysis_status == AnalysisStatus.PENDING
    started_at = await applications_repository.claim_for_analysis(
        db_session, application.id, "created", T1
    )
    assert application.analysis_started_at is None  # stale object, as documented
    found = await applications_repository.get_for_analysis_save(
        db_session, application.id
    )
    assert found.analysis_started_at == started_at == T1
    assert found.analysis_status == AnalysisStatus.RUNNING


async def test_replace_detected_evidence_replaces_only_that_applications_detected(
    db_session, recruiter, skills
):
    # plan §7.2
    mine = await _application(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )
    other = await _application(
        db_session,
        recruiter,
        skills,
        email="otra@example.com",
        declared_skill_ids=[skills["docker"]],
    )
    db_session.add_all(
        [
            detected(mine.id, skills["python"], path="old.txt"),
            detected(other.id, skills["python"], path="other.txt"),
        ]
    )
    await db_session.flush()

    await applications_repository.replace_detected_evidence(
        db_session,
        mine.id,
        [
            detected(mine.id, skills["fastapi"], path="new1"),
            detected(mine.id, skills["docker"], path="new2"),
        ],
    )
    await db_session.flush()

    mine_rows = await _evidence(db_session, mine.id)
    assert {(r.source, r.file_path) for r in mine_rows} == {
        (EvidenceSource.DECLARED, None),
        (EvidenceSource.DETECTED, "new1"),
        (EvidenceSource.DETECTED, "new2"),
    }
    other_rows = await _evidence(db_session, other.id)
    assert {(r.source, r.file_path) for r in other_rows} == {
        (EvidenceSource.DECLARED, None),
        (EvidenceSource.DETECTED, "other.txt"),
    }


async def test_replace_detected_evidence_with_empty_list_only_deletes(
    db_session, recruiter, skills
):
    # falsy value: [] is a valid "no skills"
    app = await _application(
        db_session, recruiter, skills, declared_skill_ids=[skills["fastapi"]]
    )
    db_session.add(detected(app.id, skills["python"]))
    await db_session.flush()
    await applications_repository.replace_detected_evidence(db_session, app.id, [])
    await db_session.flush()
    rows = await _evidence(db_session, app.id)
    assert [r.source for r in rows] == [EvidenceSource.DECLARED]
    assert await db_session.scalar(select(func.count()).select_from(SkillEvidence)) == 1
