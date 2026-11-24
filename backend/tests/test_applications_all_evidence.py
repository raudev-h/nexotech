"""Detail and tracking loads bring ALL the evidence (T-BE-05.01, plan P-14).

``_with_detail_relations()`` stops filtering ``source == declared``; the
``declared_skills`` of tracking, detail and ``/stage`` still hold only the
declared ones (spec 002 §9.1, §9.2). The query count must not grow with the
number of evidence rows (spec 003 §21, no N+1): 2 statements, the application
with its opening (id, title and status only) and the evidence with its skill
(selectinload, P-14's alternative, applied after measuring in production).
The single joinedload of T-BE-07.03 repeated the whole rows on each evidence
row and cost ~3 network round trips.
"""

import pytest
from sqlalchemy import update
from sqlalchemy.orm.attributes import set_committed_value

from app.core.security import hash_session_token
from app.models import Application, SkillEvidence
from app.models.enums import CodeHostingProvider, EvidenceSource
from app.repositories import applications as applications_repository
from tests.helpers import add_application, count_statements, published_opening

TOKEN = "token-for-the-all-evidence-tests"
# P-14's alternative: application + opening, then the evidence (selectinload);
# spec 004 plan P-14 adds the opening's requirements: one more statement, no more.
EXPECTED_STATEMENTS = 3


def declared_row(application_id, skill_id) -> SkillEvidence:
    return SkillEvidence(
        application_id=application_id,
        skill_id=skill_id,
        source=EvidenceSource.DECLARED,
    )


def detected_row(application_id, skill_id, n: int) -> SkillEvidence:
    # CHECK detected_has_repository_data; a distinct file_path per row keeps
    # uq_skill_evidence_detected_once happy for the same skill.
    return SkillEvidence(
        application_id=application_id,
        skill_id=skill_id,
        source=EvidenceSource.DETECTED,
        provider=CodeHostingProvider.GITHUB,
        repository_full_name="octocat/hello",
        repository_url="https://github.com/octocat/hello",
        file_path=f"src/file_{n}.py",
        evidence_url=f"https://github.com/octocat/hello/blob/main/src/file_{n}.py",
    )


async def seed_evidence(db_session, application, skills, total: int):
    """``total`` rows: 1 declared (python) when total >= 1, the rest detected
    across several skills."""
    slugs = ["python", "fastapi", "docker", "postgresql", "react"]
    rows = []
    if total >= 1:
        rows.append(declared_row(application.id, skills["python"]))
    for n in range(total - 1):
        rows.append(detected_row(application.id, skills[slugs[n % len(slugs)]], n))
    if total >= 3:  # a second declared one, so the mix is not 1 + N detected
        rows[1] = declared_row(application.id, skills["docker"])
    db_session.add_all(rows)
    await db_session.flush()
    return rows


async def make_application(db_session, recruiter, skills, total: int):
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(
        db_session, opening.id, github_username="octocat"
    )
    await db_session.execute(
        update(Application)
        .where(Application.id == application.id)
        .values(tracking_token_hash=hash_session_token(TOKEN))
    )
    await seed_evidence(db_session, application, skills, total)
    db_session.expunge_all()  # nothing preloaded: lazy="raise" must not fire
    return application.id


# --- repository: all the evidence, with its skill ------------------------------


async def fetch(db_session, how, application_id):
    if how == "get":
        return await applications_repository.get(db_session, application_id)
    if how == "get_for_update":
        return await applications_repository.get(
            db_session, application_id, for_update=True
        )
    return await applications_repository.get_by_tracking_token_hash(
        db_session, hash_session_token(TOKEN)
    )


LOADERS = ["get", "get_for_update", "tracking"]


@pytest.mark.parametrize("how", LOADERS)
async def test_load_returns_declared_and_detected_evidence_with_their_skill(
    db_session, recruiter, skills, how
):
    # plan P-14, spec 003 §11.2
    application_id = await make_application(db_session, recruiter, skills, 6)
    found = await fetch(db_session, how, application_id)
    assert found is not None
    sources = sorted(e.source.value for e in found.skill_evidence)
    assert sources == [
        "declared",
        "declared",
        "detected",
        "detected",
        "detected",
        "detected",
    ]
    # lazy="raise": reading the skill would raise if it were not loaded
    assert all(e.skill.slug and e.skill.name for e in found.skill_evidence)
    assert found.job_opening.id


@pytest.mark.parametrize("how", LOADERS)
async def test_load_with_only_detected_evidence_returns_them_not_an_empty_list(
    db_session, recruiter, skills, how
):
    # falsy edge: no declared rows must not hide the detected ones (P-14)
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(
        db_session, opening.id, github_username="octocat"
    )
    await db_session.execute(
        update(Application)
        .where(Application.id == application.id)
        .values(tracking_token_hash=hash_session_token(TOKEN))
    )
    db_session.add(detected_row(application.id, skills["docker"], 0))
    await db_session.flush()
    application_id = application.id
    db_session.expunge_all()
    found = await fetch(db_session, how, application_id)
    assert [e.source for e in found.skill_evidence] == [EvidenceSource.DETECTED]
    assert found.skill_evidence[0].skill.slug == "docker"


@pytest.mark.parametrize("how", LOADERS)
async def test_load_without_any_evidence_returns_an_empty_list(
    db_session, recruiter, skills, how
):
    application_id = await make_application(db_session, recruiter, skills, 0)
    found = await fetch(db_session, how, application_id)
    assert found is not None
    assert found.skill_evidence == []


@pytest.mark.parametrize("how", ["get", "tracking"])
async def test_load_overwrites_a_narrower_collection_already_in_the_session(
    db_session, recruiter, skills, how
):
    # populate_existing: a copy loaded earlier with fewer rows must not stick
    application_id = await make_application(db_session, recruiter, skills, 4)
    first = await applications_repository.get(db_session, application_id)
    # Simulate a stale, partial collection without marking a row for deletion
    # (a pop() would delete it on autoflush: delete-orphan cascade).
    set_committed_value(first, "skill_evidence", first.skill_evidence[:-1])
    found = await fetch(db_session, how, application_id)
    assert len(found.skill_evidence) == 4


# --- no N+1 --------------------------------------------------------------------


@pytest.mark.parametrize("how", LOADERS)
async def test_load_runs_the_same_statements_with_1_20_and_100_evidence_rows(
    db_session, recruiter, skills, how
):
    # spec 003 §21, plan P-14: constant number of statements
    counts = []
    for total in (1, 20, 100):
        application_id = await make_application(db_session, recruiter, skills, total)
        with count_statements(db_session) as statements:
            found = await fetch(db_session, how, application_id)
        assert len(found.skill_evidence) == total
        assert all(e.skill.slug for e in found.skill_evidence)
        counts.append(len(statements))
        # TOKEN is reused: drop the first application's hash for the second run
        await db_session.execute(
            update(Application)
            .where(Application.id == application_id)
            .values(tracking_token_hash=hash_session_token(f"old-{total}"))
        )
    assert len(set(counts)) == 1, counts


@pytest.mark.parametrize("how", LOADERS)
async def test_load_runs_a_fixed_number_of_statements(
    db_session, recruiter, skills, how
):
    # P-14 alternative (measured in production): 2 statements; 004 P-14 adds one
    application_id = await make_application(db_session, recruiter, skills, 20)
    with count_statements(db_session) as statements:
        await fetch(db_session, how, application_id)
    # tracking does not load the requirements (spec 004 §8.3): one statement less
    expected = EXPECTED_STATEMENTS - 1 if how == "tracking" else EXPECTED_STATEMENTS
    assert len(statements) == expected, statements


# --- API: declared_skills holds only the declared ones ----------------------------


async def seed_committed(db_session, recruiter, skills, total: int):
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(
        db_session, opening.id, github_username="octocat"
    )
    await db_session.execute(
        update(Application)
        .where(Application.id == application.id)
        .values(tracking_token_hash=hash_session_token(TOKEN))
    )
    await seed_evidence(db_session, application, skills, total)
    await db_session.commit()
    return application.id


EXPECTED_DECLARED = [
    {"slug": "docker", "name": "Docker"},
    {"slug": "python", "name": "Python"},
]


def only_declared(items) -> list[dict]:
    return [{"slug": i["slug"], "name": i["name"]} for i in items]


async def test_tracking_declared_skills_has_only_the_declared_with_detected_seeded(
    client, db_session, recruiter, skills
):
    # spec 002 §9.1 + plan P-14: same content and order as before
    await seed_committed(db_session, recruiter, skills, 20)
    response = await client.get(
        "/v1/applications/tracking", headers={"X-Tracking-Token": TOKEN}
    )
    assert response.status_code == 200, response.text
    assert only_declared(response.json()["declared_skills"]) == EXPECTED_DECLARED
    assert len(response.json()["declared_skills"]) == 2


async def test_tracking_declared_skills_is_empty_when_only_detected_exist(
    client, db_session, recruiter, skills
):
    # falsy edge: [] must stay [] even though evidence rows exist
    opening = await published_opening(db_session, recruiter, skills)
    application = await add_application(
        db_session, opening.id, github_username="octocat"
    )
    await db_session.execute(
        update(Application)
        .where(Application.id == application.id)
        .values(tracking_token_hash=hash_session_token(TOKEN))
    )
    db_session.add(detected_row(application.id, skills["react"], 0))
    await db_session.commit()
    response = await client.get(
        "/v1/applications/tracking", headers={"X-Tracking-Token": TOKEN}
    )
    assert response.status_code == 200, response.text
    assert response.json()["declared_skills"] == []


async def test_detail_declared_skills_has_only_the_declared_with_detected_seeded(
    client, auth_headers, db_session, recruiter, skills
):
    # spec 002 §9.2 + plan P-14
    application_id = await seed_committed(db_session, recruiter, skills, 20)
    response = await client.get(
        f"/v1/recruiter/applications/{application_id}", headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert only_declared(response.json()["declared_skills"]) == EXPECTED_DECLARED


@pytest.mark.parametrize(
    ("action", "body"),
    [("stage", {"stage": "in_review"}), ("reject", {"reasons": ["other"]})],
)
async def test_stage_and_reject_responses_declared_skills_has_only_the_declared(
    client, auth_headers, db_session, recruiter, skills, action, body
):
    # P-14: /stage and /reject return the same detail
    application_id = await seed_committed(db_session, recruiter, skills, 20)
    response = await client.post(
        f"/v1/recruiter/applications/{application_id}/{action}",
        json=body,
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert only_declared(response.json()["declared_skills"]) == EXPECTED_DECLARED
