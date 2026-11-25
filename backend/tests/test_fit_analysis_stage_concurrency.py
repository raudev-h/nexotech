"""Saving an analysis and changing the stage at the same time (T-BE-06.01).

spec 004 §7.2 and §13.2 (Q-10), CA-F3-04-03: ``save_analysis_result`` recomputes
the cache with the row locked ``FOR UPDATE``; a simultaneous ``/stage`` waits for
that lock, then applies its change on top of the saved analysis. The lock is
never held during the GitHub calls (RNF-BE-11).

Real commits, one connection per session and per request (``committed_*``).
Only GitHub and the hook that holds the lock are doubles.
"""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Application, SkillEvidence
from app.models.enums import AnalysisStatus, ApplicationStage, EvidenceSource
from app.services import fit_scores
from app.services.analysis import AnalysisOutcome, save_analysis_result
from tests.helpers import api_reader, race, run

SAVE_NOW = datetime(2030, 6, 1, 12, 10, tzinfo=UTC)
WAIT = 10  # seconds: a failure becomes an error, never a hang
SETTLE = 0.5  # how long "still waiting" is observed
DECLARED_ONLY = Decimal("10.71")  # FastAPI declared: 0.75 / 7 (spec 004 §7.1)

pytestmark = pytest.mark.usefixtures("clean_analysis_settings")


@pytest.fixture(autouse=True)
def thresholds_env(monkeypatch, clean_analysis_settings):
    monkeypatch.setenv("EVIDENCE_STRONG_MIN_REPOSITORIES", "2")
    monkeypatch.setenv("EVIDENCE_RECENT_ACTIVITY_MONTHS", "12")


@pytest.fixture
async def application(committed_auth_headers, claimed_application):
    """Claimed application (stage ``received``) and the recruiter's headers."""
    return {**claimed_application, "headers": committed_auth_headers}


def reject_call(client, application):
    return client.post(
        f"/v1/recruiter/applications/{application['id']}/reject",
        json={"reasons": ["other"]},
        headers=application["headers"],
    )


def stage_call(client, application, target="interview"):
    return client.post(
        f"/v1/recruiter/applications/{application['id']}/stage",
        json={"stage": target},
        headers=application["headers"],
    )


async def row(application) -> Application:
    async with application["factory"]() as session:
        found = await session.scalar(
            select(Application)
            .where(Application.id == application["id"])
            .execution_options(populate_existing=True)
        )
        session.expunge_all()
        return found


async def detected_count(application) -> int:
    async with application["factory"]() as session:
        return len(
            (
                await session.scalars(
                    select(SkillEvidence).where(
                        SkillEvidence.application_id == application["id"],
                        SkillEvidence.source == EvidenceSource.DETECTED,
                    )
                )
            ).all()
        )


def holding_recompute(monkeypatch):
    """``recompute_fit`` that stops inside the save transaction (row locked)
    until ``release`` is set. Returns (``locked`` event, ``release`` event)."""
    real = fit_scores.recompute_fit
    locked, release = asyncio.Event(), asyncio.Event()

    async def holding(session, application_id, *, now):
        result = await real(session, application_id, now=now)
        locked.set()
        await asyncio.wait_for(release.wait(), timeout=WAIT)
        return result

    monkeypatch.setattr(fit_scores, "recompute_fit", holding)
    return locked, release


@pytest.mark.parametrize("action", ["stage", "reject"])
async def test_stage_waits_for_a_save_that_holds_the_row_and_both_finish(
    committed_client, application, monkeypatch, action
):
    # spec 004 §13.2, CA-F3-04-03: /stage and /reject wait, then apply their
    # change on top of the saved analysis (cache is the analysis')
    locked, release = holding_recompute(monkeypatch)
    try:
        call = stage_call if action == "stage" else reject_call
        expected = (
            ApplicationStage.INTERVIEW
            if action == "stage"
            else ApplicationStage.REJECTED
        )
        outcome = AnalysisOutcome(status=AnalysisStatus.COMPLETED, evidence=[])
        save = asyncio.create_task(
            save_analysis_result(
                application["factory"],
                application["id"],
                application["started"],
                outcome,
                SAVE_NOW,
            )
        )
        await asyncio.wait_for(locked.wait(), timeout=WAIT)
        stage = asyncio.create_task(call(committed_client, application))

        done, _ = await asyncio.wait({stage}, timeout=SETTLE)
        assert not done, f"/{action} did not wait for the locked row"
        assert (
            await row(application)
        ).stage == ApplicationStage.RECEIVED  # not applied yet

        release.set()
        saved, response = await asyncio.wait_for(asyncio.gather(save, stage), WAIT)

        assert saved is True
        assert response.status_code == 200, response.text
        assert response.json()["stage"] == expected.value
        final = await row(application)
        assert final.stage == expected  # the request's change was applied
        assert final.analysis_status == AnalysisStatus.COMPLETED
        assert final.analysis_finished_at == SAVE_NOW
        # the cache is the one the analysis computed, not the pre-save one
        assert final.fit_score == DECLARED_ONLY
        assert final.fit_computed_at == SAVE_NOW
        assert final.covers_all_required_skills is False
    finally:
        release.set()


async def test_stage_response_shows_the_cache_of_the_saved_analysis(
    committed_client, application, monkeypatch
):
    # spec 004 §13.2: the /stage that waited reads the row after the save commit
    locked, release = holding_recompute(monkeypatch)
    try:
        save = asyncio.create_task(
            save_analysis_result(
                application["factory"],
                application["id"],
                application["started"],
                AnalysisOutcome(status=AnalysisStatus.COMPLETED, evidence=[]),
                SAVE_NOW,
            )
        )
        await asyncio.wait_for(locked.wait(), timeout=WAIT)
        stage = asyncio.create_task(stage_call(committed_client, application))
        await asyncio.wait({stage}, timeout=SETTLE)
        release.set()
        _, response = await asyncio.wait_for(asyncio.gather(save, stage), WAIT)

        body = response.json()
        assert body["analysis_status"] == "completed"
        assert body["fit"]["score"] == pytest.approx(10.71)
        assert body["fit"]["computed_at"] is not None
    finally:
        release.set()


async def test_stage_is_not_blocked_while_the_analysis_talks_to_github(
    committed_client, application
):
    # spec 004 §13.2 / RNF-BE-11: no lock during the GitHub calls
    reached, release = asyncio.Event(), asyncio.Event()

    async def hook(method, args):
        reached.set()
        await asyncio.wait_for(release.wait(), timeout=WAIT)

    reader = api_reader(hook=hook)
    analysis = asyncio.create_task(run(application, reader))
    try:
        await asyncio.wait_for(reached.wait(), timeout=WAIT)
        # stopped inside a GitHub call: the save has not happened
        assert (await row(application)).analysis_status == AnalysisStatus.RUNNING
        response = await asyncio.wait_for(
            stage_call(committed_client, application), timeout=SETTLE * 4
        )
        assert response.status_code == 200, response.text
        assert not analysis.done()
    finally:
        release.set()
        await asyncio.wait_for(analysis, WAIT)

    final = await row(application)
    assert final.stage == ApplicationStage.INTERVIEW
    assert final.analysis_status == AnalysisStatus.COMPLETED
    assert final.fit_computed_at == final.analysis_finished_at
    assert await detected_count(application) > 0


async def test_simultaneous_save_and_stage_without_forced_interleaving_both_finish(
    committed_client, application
):
    # spec 004 CA-F3-04-03: real recompute, no doubles, two simultaneous requests, no forced interleaving
    outcome = AnalysisOutcome(status=AnalysisStatus.COMPLETED, evidence=[])
    saved, response = await race(
        save_analysis_result(
            application["factory"],
            application["id"],
            application["started"],
            outcome,
            SAVE_NOW,
        ),
        stage_call(committed_client, application, "in_review"),
    )
    assert saved is True
    assert response.status_code == 200, response.text
    final = await row(application)
    assert final.stage == ApplicationStage.IN_REVIEW
    assert final.analysis_status == AnalysisStatus.COMPLETED
    assert final.fit_computed_at == SAVE_NOW
