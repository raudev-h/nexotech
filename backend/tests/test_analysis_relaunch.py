"""Relaunch seen from the task (T-BE-06.01): spec 003 §6.1, §6.4, §14;
CA-F1-01-12; plan P-06.

* Before reading from GitHub the task checks that the ``started_at`` it was given
  is still the row's (a newer claim means another task owns the analysis): if not,
  it reads nothing and touches nothing.
* After a relaunch through the endpoint, when the task finishes the ``detected``
  evidence are the new ones and the ``declared`` stay.
"""

import logging

from sqlalchemy import select, update

from app.models import Application, Skill, SkillEvidence
from app.models.enums import AnalysisError, AnalysisStatus, EvidenceSource
from tests.helpers import (
    USERNAME,
    HookedReader,
    api_expected,
    api_reader,
    declared_slugs,
    detected,
    detected_rows,
    logged,
    reclaim,
    run,
    state,
)


async def started_at_of(claimed_application):
    async with claimed_application["factory"]() as session:
        row = await session.get(
            Application, claimed_application["id"], populate_existing=True
        )
        return row.analysis_started_at


async def test_task_with_a_superseded_started_at_reads_nothing_and_changes_nothing(
    claimed_application, caplog
):
    # spec 003 §6.1, plan P-06: a newer claim took the row
    newer = await reclaim(claimed_application)
    reader = HookedReader()
    caplog.set_level(logging.DEBUG)
    await run(claimed_application, reader)  # the old started_at

    assert reader.calls == []
    assert await started_at_of(claimed_application) == newer["started"]
    assert (await state(claimed_application))[0] == AnalysisStatus.RUNNING
    assert await detected_rows(claimed_application) == []
    assert USERNAME not in logged(caplog)


async def test_task_with_the_current_started_at_still_reads(claimed_application):
    # control for the test above: the check does not block the owner
    reader = api_reader()
    await run(claimed_application, reader)
    assert reader.calls
    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED


async def test_task_after_a_manual_relaunch_replaces_detected_and_keeps_declared(
    claimed_application,
    committed_client,
    committed_auth_headers,
    recording_launcher,
):
    # spec 003 §6.4 · CA-F1-01-12: through the real endpoint, then the real task
    factory = claimed_application["factory"]
    async with factory() as session:
        fastapi_id = await session.scalar(
            select(Skill.id).where(Skill.slug == "fastapi")
        )
        # a failed row carrying a stale detected evidence (safety-net case, §6.1)
        session.add(detected(claimed_application["id"], fastapi_id, repo="old/old"))
        await session.execute(
            update(Application)
            .where(Application.id == claimed_application["id"])
            .values(
                analysis_status=AnalysisStatus.FAILED,
                analysis_error=AnalysisError.NETWORK_ERROR,
                analysis_attempts=3,
            )
        )
        await session.commit()

    response = await committed_client.post(
        f"/v1/recruiter/applications/{claimed_application['id']}/analysis",
        headers=committed_auth_headers,
    )
    assert response.status_code == 202, response.text
    ((application_id, mode, started_at),) = recording_launcher.launched
    assert (application_id, mode) == (claimed_application["id"], "relaunch")

    await run({**claimed_application, "started": started_at}, api_reader())

    assert (await state(claimed_application))[0] == AnalysisStatus.COMPLETED
    assert await detected_rows(claimed_application) == api_expected()
    assert await declared_slugs(claimed_application) == ["fastapi"]
    async with factory() as session:
        sources = (
            await session.scalars(
                select(SkillEvidence.source).where(
                    SkillEvidence.application_id == claimed_application["id"]
                )
            )
        ).all()
    assert EvidenceSource.DECLARED in sources
