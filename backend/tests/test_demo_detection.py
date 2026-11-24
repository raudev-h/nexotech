"""Demo data check: the real catalog on the pinned repos of the demo accounts.

Spec 003 CA-F1-02-11 (v0.5). Pure logic, no network and no database.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.core.ports import RepositoryInfo, TreeEntry
from app.models.enums import AnalysisStatus, EvidenceSource
from app.seed.loader import load_catalog
from app.services.analysis_settings import (
    DEFAULT_EVIDENCE_LANGUAGE_MIN_SHARE,
    DEFAULT_EVIDENCE_RECENT_ACTIVITY_MONTHS,
    DEFAULT_EVIDENCE_STRONG_MIN_REPOSITORIES,
)
from app.services.skill_detection import (
    CatalogSkill,
    RepositoryContent,
    detect_skills,
    select_files_to_read,
)
from app.services.verified_profile import (
    ProfileEvidence,
    ProfileSkill,
    build_verified_profile,
)

FIXTURE = Path(__file__).parent / "data" / "demo_repositories.json"
NOW = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)  # capture date of the fixture
LIVE_CANDIDATE = "raudev-h"  # spec 003 §13.2: the live application, declares Docker


def _load_contents():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    contents = []
    for item in data["repositories"]:
        raw = item["repository"]
        info = RepositoryInfo(
            full_name=raw["full_name"],
            url=raw["url"],
            default_branch=raw["default_branch"],
            last_activity_at=datetime.fromisoformat(raw["last_activity_at"]),
            is_fork=raw["is_fork"],
            is_archived=raw["is_archived"],
            owner=raw["owner"],
        )
        tree = tuple(
            TreeEntry(path=e["path"], is_file=e["is_file"], size_bytes=e["size_bytes"])
            for e in item["tree"]
        )
        contents.append(
            RepositoryContent(
                repository=info,
                languages=item["languages"],
                tree=tree,
                files=item["files"],
            )
        )
    return contents


@pytest.fixture(scope="module")
def contents():
    return _load_contents()


@pytest.fixture(scope="module")
def seeds():
    return load_catalog()


@pytest.fixture(scope="module")
def detected(contents, seeds):
    catalog = [CatalogSkill(s.slug, tuple(s.detection_aliases)) for s in seeds]
    return detect_skills(contents, catalog, DEFAULT_EVIDENCE_LANGUAGE_MIN_SHARE)


def test_demo_detection_finds_fastapi_and_postgresql_but_not_docker(detected):
    # CA-F1-02-11, spec 003 §7
    slugs = {e.skill_slug for e in detected}
    assert {"fastapi", "postgresql"} <= slugs
    assert "docker" not in slugs


def test_demo_profile_shows_detected_skills_and_docker_as_declared_only(
    contents, seeds
):
    # CA-F1-02-11, spec 003 §9, §11.1, §13.2: only the live candidate's repos
    catalog = [CatalogSkill(s.slug, tuple(s.detection_aliases)) for s in seeds]
    own = [c for c in contents if c.repository.owner == LIVE_CANDIDATE]
    detected = detect_skills(own, catalog, DEFAULT_EVIDENCE_LANGUAGE_MIN_SHARE)
    skills = {s.slug: ProfileSkill(s.slug, s.name, s.category) for s in seeds}
    evidences = [
        ProfileEvidence(
            skill=skills[e.skill_slug],
            source=EvidenceSource.DETECTED,
            repository_full_name=e.repository_full_name,
            repository_url=e.repository_url,
            file_path=e.file_path,
            evidence_url=e.evidence_url,
            last_activity_at=e.last_activity_at,
        )
        for e in detected
    ]
    evidences.append(
        ProfileEvidence(
            skill=skills["docker"],
            source=EvidenceSource.DECLARED,
            repository_full_name=None,
            repository_url=None,
            file_path=None,
            evidence_url=None,
            last_activity_at=None,
        )
    )
    profile = build_verified_profile(
        AnalysisStatus.COMPLETED,
        LIVE_CANDIDATE,
        None,
        evidences,
        NOW,
        DEFAULT_EVIDENCE_STRONG_MIN_REPOSITORIES,
        DEFAULT_EVIDENCE_RECENT_ACTIVITY_MONTHS,
    )
    detected_slugs = {d.skill.slug for d in profile.detected_skills}
    assert {"fastapi", "postgresql"} <= detected_slugs
    assert "docker" not in detected_slugs
    assert [s.slug for s in profile.declared_only_skills] == ["docker"]


def test_demo_fixture_has_only_root_first_level_and_workflow_paths(contents):
    # CA-F1-02-11, spec 003 §7.2
    assert contents
    for content in contents:
        for entry in content.tree:
            depth = entry.path.count("/")
            in_workflows = depth == 2 and entry.path.casefold().startswith(
                ".github/workflows/"
            )
            assert depth <= 1 or in_workflows, (
                content.repository.full_name,
                entry.path,
            )


def test_demo_fixture_files_are_only_those_chosen_by_select_files_to_read(contents):
    # CA-F1-02-11, spec 003 §7.2
    for content in contents:
        assert set(content.files) == set(select_files_to_read(content.tree)), (
            content.repository.full_name
        )
