"""Public repository_key helper reused by feature 004 to count repos."""

from app.models.enums import EvidenceSource, SkillCategory
from app.services import verified_profile
from app.services.verified_profile import ProfileEvidence, ProfileSkill


def _evidence(name: str) -> ProfileEvidence:
    return ProfileEvidence(
        skill=ProfileSkill(
            slug="python", name="Python", category=SkillCategory.LANGUAGE
        ),
        source=EvidenceSource.DETECTED,
        repository_full_name=name,
        repository_url=f"https://github.com/{name}",
        file_path=None,
        evidence_url=None,
        last_activity_at=None,
    )


def test_repository_key_is_importable_from_verified_profile():
    # spec 004 §5 (plan P-04)
    assert callable(verified_profile.repository_key)


def test_repository_key_ignores_case():
    # spec 004 plan P-04
    assert verified_profile.repository_key(
        _evidence("Owner/Repo")
    ) == verified_profile.repository_key(_evidence("owner/repo"))


def test_repository_key_is_casefolded_full_name():
    assert verified_profile.repository_key(_evidence("Owner/Repo")) == "owner/repo"


def test_repository_key_differs_for_different_repositories():
    assert verified_profile.repository_key(
        _evidence("owner/repo-a")
    ) != verified_profile.repository_key(_evidence("owner/repo-b"))
