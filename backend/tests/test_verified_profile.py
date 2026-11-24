"""Pure verified-profile logic (plan 003 P-03, spec 003 §9, §11.1, §11.2). No database."""

import dataclasses
import random
from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.models.enums import (
    AnalysisStatus,
    EvidenceLevel,
    EvidenceSource,
    OwnershipStatus,
    SkillCategory,
)
from app.services.verified_profile import (
    DetectedSkillProfile,
    EvidenceLink,
    ProfileAccount,
    ProfileEvidence,
    ProfileSkill,
    VerifiedProfile,
    build_verified_profile,
    evidence_level,
)

NOW = datetime(2025, 6, 15, 12, 0, tzinfo=UTC)
VERIFIED_AT = datetime(2025, 6, 1, 9, 0, tzinfo=UTC)

FASTAPI = ProfileSkill("fastapi", "FastAPI", SkillCategory.FRAMEWORK)
PYTHON = ProfileSkill("python", "Python", SkillCategory.LANGUAGE)
POSTGRES = ProfileSkill("postgresql", "PostgreSQL", SkillCategory.DATABASE)
DOCKER = ProfileSkill("docker", "Docker", SkillCategory.TOOL)
AWS = ProfileSkill("aws", "AWS", SkillCategory.CLOUD)


def det(repo, when, *, skill=FASTAPI, path="pyproject.toml"):
    return ProfileEvidence(
        skill=skill,
        source=EvidenceSource.DETECTED,
        repository_full_name=repo,
        repository_url=f"https://github.com/{repo}",
        file_path=path,
        evidence_url=None
        if path is None
        else f"https://github.com/{repo}/blob/main/{path}",
        last_activity_at=when,
    )


def dec(skill):
    return ProfileEvidence(
        skill=skill,
        source=EvidenceSource.DECLARED,
        repository_full_name=None,
        repository_url=None,
        file_path=None,
        evidence_url=None,
        last_activity_at=None,
    )


def build(
    evidences,
    *,
    status=AnalysisStatus.COMPLETED,
    username="laura",
    verified=None,
    now=NOW,
    n=2,
    m=12,
):
    return build_verified_profile(status, username, verified, evidences, now, n, m)


# ---------------------------------------------------------------- evidence_level


def level(evidences, now=NOW, n=2, m=12):
    return evidence_level(evidences, now, n, m)


def test_evidence_level_without_evidences_is_weak():
    assert level([]) == EvidenceLevel.WEAK


# (now, months, activity of the recent repo, expected)
DATE_CASES = [
    # CA-F1-03-01: exactly at the cutoff counts (inclusive)
    (NOW, 12, datetime(2024, 6, 15, 12, 0, tzinfo=UTC), EvidenceLevel.STRONG),
    # one second before the cutoff does not
    (NOW, 12, datetime(2024, 6, 15, 11, 59, 59, tzinfo=UTC), EvidenceLevel.WEAK),
    (NOW, 12, NOW, EvidenceLevel.STRONG),
    # activity after now counts as recent
    (NOW, 12, NOW + timedelta(days=3), EvidenceLevel.STRONG),
    # 29 Feb now, M=12 -> 28 Feb of the previous (non-leap) year
    (
        datetime(2024, 2, 29, 12, 0, tzinfo=UTC),
        12,
        datetime(2023, 2, 28, 12, 0, tzinfo=UTC),
        EvidenceLevel.STRONG,
    ),
    (
        datetime(2024, 2, 29, 12, 0, tzinfo=UTC),
        12,
        datetime(2023, 2, 28, 11, 59, 59, tzinfo=UTC),
        EvidenceLevel.WEAK,
    ),
    # 31 Mar now, M=1 -> 28 Feb (non-leap) / 29 Feb (leap)
    (
        datetime(2025, 3, 31, 8, 30, tzinfo=UTC),
        1,
        datetime(2025, 2, 28, 8, 30, tzinfo=UTC),
        EvidenceLevel.STRONG,
    ),
    (
        datetime(2025, 3, 31, 8, 30, tzinfo=UTC),
        1,
        datetime(2025, 2, 28, 8, 29, 59, tzinfo=UTC),
        EvidenceLevel.WEAK,
    ),
    (
        datetime(2024, 3, 31, 8, 30, tzinfo=UTC),
        1,
        datetime(2024, 2, 29, 8, 30, tzinfo=UTC),
        EvidenceLevel.STRONG,
    ),
    (
        datetime(2024, 3, 31, 8, 30, tzinfo=UTC),
        1,
        datetime(2024, 2, 29, 8, 29, 59, tzinfo=UTC),
        EvidenceLevel.WEAK,
    ),
    # 31 May, M=3 -> 28 Feb
    (
        datetime(2025, 5, 31, 0, 0, tzinfo=UTC),
        3,
        datetime(2025, 2, 28, 0, 0, tzinfo=UTC),
        EvidenceLevel.STRONG,
    ),
    (
        datetime(2025, 5, 31, 0, 0, tzinfo=UTC),
        3,
        datetime(2025, 2, 27, 23, 59, 59, tzinfo=UTC),
        EvidenceLevel.WEAK,
    ),
    # 31 Aug, M=1 -> 31 Jul exists, no clamp
    (
        datetime(2025, 8, 31, 12, 0, tzinfo=UTC),
        1,
        datetime(2025, 7, 31, 12, 0, tzinfo=UTC),
        EvidenceLevel.STRONG,
    ),
    (
        datetime(2025, 8, 31, 12, 0, tzinfo=UTC),
        1,
        datetime(2025, 7, 31, 11, 59, 59, tzinfo=UTC),
        EvidenceLevel.WEAK,
    ),
    # crossing the year, M=24
    (NOW, 24, datetime(2023, 6, 15, 12, 0, tzinfo=UTC), EvidenceLevel.STRONG),
    (NOW, 24, datetime(2023, 6, 15, 11, 59, 59, tzinfo=UTC), EvidenceLevel.WEAK),
]


@pytest.mark.parametrize("now, months, activity, expected", DATE_CASES)
def test_evidence_level_recent_activity_window_edges(now, months, activity, expected):
    # CA-F1-03-01, CA-F1-03-03, spec 003 §9
    old = datetime(2000, 1, 1, tzinfo=UTC)
    evs = [det("a/one", activity), det("a/two", old)]
    assert level(evs, now=now, n=2, m=months) == expected


def test_evidence_level_does_not_depend_on_which_repo_is_the_recent_one():
    # CA-F1-03-01: "alguno" with recent activity
    old = datetime(2000, 1, 1, tzinfo=UTC)
    evs = [det("a/one", old), det("a/two", NOW)]
    assert level(evs) == EvidenceLevel.STRONG


# (repos with their last activity, n, m, expected)
THRESHOLD_CASES = [
    ([("a/x", 1)], 2, 12, EvidenceLevel.WEAK),
    ([("a/x", 1), ("a/y", 1)], 2, 12, EvidenceLevel.STRONG),
    ([("a/x", 1), ("a/y", 20)], 2, 12, EvidenceLevel.STRONG),
    ([("a/x", 13), ("a/y", 20)], 2, 12, EvidenceLevel.WEAK),
    # CA-F1-03-03: other thresholds
    ([("a/x", 1)], 1, 1, EvidenceLevel.STRONG),
    ([("a/x", 2)], 1, 1, EvidenceLevel.WEAK),
    ([("a/x", 1), ("a/y", 1)], 3, 24, EvidenceLevel.WEAK),
    ([("a/x", 1), ("a/y", 1), ("a/z", 1)], 3, 24, EvidenceLevel.STRONG),
    ([("a/x", 23), ("a/y", 30), ("a/z", 30)], 3, 24, EvidenceLevel.STRONG),
    ([("a/x", 25), ("a/y", 30), ("a/z", 30)], 3, 24, EvidenceLevel.WEAK),
    ([("a/x", 14), ("a/y", 15)], 2, 12, EvidenceLevel.WEAK),
    ([("a/x", 14), ("a/y", 15)], 2, 16, EvidenceLevel.STRONG),
]


def _shift(k):
    total = NOW.year * 12 + (NOW.month - 1) - k
    return datetime(total // 12, total % 12 + 1, 15, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize("repos, n, m, expected", THRESHOLD_CASES)
def test_evidence_level_threshold_table(repos, n, m, expected):
    # CA-F1-03-01, CA-F1-03-03
    evs = [det(name, _shift(k)) for name, k in repos]
    assert level(evs, n=n, m=m) == expected


def test_evidence_level_detected_row_without_date_is_not_recent():
    evs = [det("a/x", None), det("a/y", None)]
    assert level(evs) == EvidenceLevel.WEAK
    assert level([*evs, det("a/z", NOW)]) == EvidenceLevel.STRONG


def test_evidence_level_rejects_naive_now():
    evs = [det("a/x", NOW), det("a/y", NOW)]
    with pytest.raises(ValueError):
        level(evs, now=NOW.replace(tzinfo=None))


def test_evidence_level_converts_now_to_utc_before_the_cutoff():
    # 2025-06-15 00:30 +02:00 is 2025-06-14 22:30 UTC; cutoff 2024-06-14 22:30 UTC
    plus_two = timezone(timedelta(hours=2))
    now = datetime(2025, 6, 15, 0, 30, tzinfo=plus_two)
    now_utc = now.astimezone(UTC)
    for activity, expected in (
        (datetime(2024, 6, 14, 22, 30, tzinfo=UTC), EvidenceLevel.STRONG),
        (datetime(2024, 6, 14, 22, 29, 59, tzinfo=UTC), EvidenceLevel.WEAK),
    ):
        evs = [det("a/one", activity), det("a/two", activity)]
        assert level(evs, now=now) == expected
        assert level(evs, now=now_utc) == expected


def test_profile_rejects_naive_now():
    with pytest.raises(ValueError):
        build([det("a/x", NOW)], now=NOW.replace(tzinfo=None))


def test_evidence_level_counts_same_repo_once():
    # CA-F1-03-02
    evs = [
        det("a/x", NOW, path="a.toml"),
        det("a/x", NOW, path="b.toml"),
        det("a/x", NOW, path=None),
    ]
    assert level(evs) == EvidenceLevel.WEAK


def test_evidence_level_same_repo_different_case_counts_once():
    # CA-F1-03-02, repository_full_name compared case-insensitively
    evs = [det("Laura/API", NOW), det("laura/api", NOW)]
    assert level(evs) == EvidenceLevel.WEAK


def test_evidence_level_two_repos_that_differ_only_by_owner_are_distinct():
    evs = [det("laura/api", NOW), det("pedro/api", NOW)]
    assert level(evs) == EvidenceLevel.STRONG


def test_evidence_level_does_not_depend_on_input_order():
    old = datetime(2000, 1, 1, tzinfo=UTC)
    evs = [det("a/x", old), det("a/y", NOW), det("a/y", old), det("A/Z", old)]
    expected = level(evs)
    rnd = random.Random(7)
    for _ in range(10):
        shuffled = list(evs)
        rnd.shuffle(shuffled)
        assert level(shuffled) == expected


def test_evidence_level_accepts_a_tuple_and_does_not_mutate_a_list():
    evs = [det("a/x", NOW), det("a/y", NOW)]
    snapshot = list(evs)
    assert level(tuple(evs)) == EvidenceLevel.STRONG
    assert level(evs) == EvidenceLevel.STRONG
    assert evs == snapshot


# ---------------------------------------------------------------- build_verified_profile


def test_profile_types_are_frozen_dataclasses():
    for cls in (
        ProfileSkill,
        ProfileEvidence,
        ProfileAccount,
        EvidenceLink,
        DetectedSkillProfile,
        VerifiedProfile,
    ):
        assert dataclasses.is_dataclass(cls)
    with pytest.raises(dataclasses.FrozenInstanceError):
        FASTAPI.slug = "other"


def test_profile_without_username_has_no_account_and_no_detected_skills():
    # CA-F1-04-05, spec 003 §11.1
    profile = build([det("a/x", NOW), det("a/y", NOW), dec(DOCKER)], username=None)
    assert profile.account is None
    assert profile.detected_skills == ()
    assert profile.declared_only_skills == (DOCKER,)


def test_profile_without_username_and_without_evidences_is_empty_but_complete():
    profile = build([], username=None, status=AnalysisStatus.NOT_APPLICABLE)
    assert profile == VerifiedProfile(
        account=None, detected_skills=(), declared_only_skills=()
    )


def test_profile_account_with_verification_date_is_verified():
    # CA-F1-03-04, spec 003 §8.3
    profile = build([], verified=VERIFIED_AT)
    assert profile.account == ProfileAccount(
        "laura", OwnershipStatus.VERIFIED, VERIFIED_AT
    )


def test_profile_account_without_verification_date_is_not_verified():
    profile = build([], verified=None)
    assert profile.account == ProfileAccount(
        "laura", OwnershipStatus.NOT_VERIFIED, None
    )


@pytest.mark.parametrize(
    "status",
    [
        AnalysisStatus.PENDING,
        AnalysisStatus.RUNNING,
        AnalysisStatus.FAILED,
        AnalysisStatus.NOT_APPLICABLE,
    ],
)
def test_profile_detected_skills_empty_unless_analysis_completed(status):
    # CA-F1-04-02, CA-F1-07-04
    profile = build(
        [det("a/x", NOW), det("a/y", NOW), dec(FASTAPI), dec(DOCKER)], status=status
    )
    assert profile.detected_skills == ()
    assert profile.account is not None
    assert set(profile.declared_only_skills) == {FASTAPI, DOCKER}


def test_profile_detected_skills_present_when_completed():
    profile = build([det("a/x", NOW)])
    assert [d.skill for d in profile.detected_skills] == [FASTAPI]


def test_profile_detected_skill_counts_repositories_and_latest_activity():
    # CA-F1-04-01
    t1, t2, t3 = _shift(5), _shift(2), _shift(9)
    evs = [
        det("a/x", t1, path="a"),
        det("a/x", t1, path="b"),
        det("a/y", t2),
        det("b/z", t3),
    ]
    (skill,) = build(evs).detected_skills
    assert skill.repository_count == 3
    assert skill.last_activity_at == t2


def test_profile_repository_count_ignores_case_of_repository_name():
    (skill,) = build([det("Laura/API", NOW), det("laura/api", NOW)]).detected_skills
    assert skill.repository_count == 1
    assert skill.evidence_level == EvidenceLevel.WEAK


def test_profile_evidence_level_uses_all_evidences_and_thresholds():
    # CA-F1-03-01, CA-F1-03-03
    evs = [det("a/x", NOW), det("a/y", NOW)]
    (strong,) = build(evs, n=2).detected_skills
    (weak,) = build(evs, n=3).detected_skills
    assert strong.evidence_level == EvidenceLevel.STRONG
    assert weak.evidence_level == EvidenceLevel.WEAK


def test_profile_evidence_level_uses_the_given_now_and_months():
    evs = [det("a/x", _shift(10)), det("a/y", _shift(10))]
    (a,) = build(evs, m=12).detected_skills
    (b,) = build(evs, m=6).detected_skills
    assert a.evidence_level == EvidenceLevel.STRONG
    assert b.evidence_level == EvidenceLevel.WEAK


def test_profile_verified_level_is_none_when_account_not_verified():
    # CA-F1-03-04
    (skill,) = build([det("a/x", NOW), det("a/y", NOW)], verified=None).detected_skills
    assert skill.evidence_level == EvidenceLevel.STRONG
    assert skill.verified_evidence_level is None


@pytest.mark.parametrize(
    "expected, evs",
    [
        (EvidenceLevel.STRONG, [det("a/x", NOW), det("a/y", NOW)]),
        (EvidenceLevel.WEAK, [det("a/x", NOW)]),
    ],
)
def test_profile_verified_level_equals_level_when_account_verified(expected, evs):
    # CA-F1-03-04
    (skill,) = build(evs, verified=VERIFIED_AT).detected_skills
    assert skill.evidence_level == expected
    assert skill.verified_evidence_level == expected


def test_profile_verification_changes_only_the_verified_level_without_new_analysis():
    # CA-F1-03-04
    evs = [det("a/x", NOW), det("a/y", NOW)]
    before = build(evs, verified=None)
    after = build(evs, verified=VERIFIED_AT)
    (b,), (a,) = before.detected_skills, after.detected_skills
    assert b.verified_evidence_level is None
    assert a.verified_evidence_level == EvidenceLevel.STRONG
    assert dataclasses.replace(a, verified_evidence_level=None) == b


def test_profile_level_changes_with_time_without_new_analysis():
    # spec 003 §9: computed on read
    evs = [det("a/x", NOW), det("a/y", NOW)]
    later = NOW + timedelta(days=400)
    assert build(evs, now=NOW).detected_skills[0].evidence_level == EvidenceLevel.STRONG
    assert build(evs, now=later).detected_skills[0].evidence_level == EvidenceLevel.WEAK


def test_profile_evidence_links_have_the_four_link_fields():
    # CA-F1-04-01, spec 003 §11.1
    (skill,) = build([det("laura/api", NOW)]).detected_skills
    assert skill.evidence == (
        EvidenceLink(
            repository_full_name="laura/api",
            repository_url="https://github.com/laura/api",
            file_path="pyproject.toml",
            evidence_url="https://github.com/laura/api/blob/main/pyproject.toml",
        ),
    )


def test_profile_evidence_is_a_tuple_of_at_most_five_links():
    # CA-F1-04-01, H-33
    evs = [det(f"a/r{i}", _shift(i)) for i in range(8)]
    (skill,) = build(evs).detected_skills
    assert isinstance(skill.evidence, tuple)
    assert len(skill.evidence) == 5
    assert skill.repository_count == 8


def test_profile_evidence_limit_is_five_rows_not_five_repositories():
    evs = [
        det(repo, _shift(k), path=f"f{i}.toml")
        for i, (repo, k) in enumerate(
            [("a/x", 1), ("a/x", 1), ("a/x", 2), ("a/y", 3), ("a/y", 3)] * 2
        )
    ]
    (skill,) = build(evs).detected_skills
    assert skill.repository_count == 2
    assert len(skill.evidence) == 5
    assert [(e.repository_full_name, e.file_path) for e in skill.evidence] == [
        ("a/x", "f0.toml"),
        ("a/x", "f1.toml"),
        ("a/x", "f5.toml"),
        ("a/x", "f6.toml"),
        ("a/x", "f2.toml"),
    ]


def test_profile_row_without_date_goes_last_and_skill_date_ignores_it():
    evs = [det("a/n", None), det("a/d", _shift(20))]
    (skill,) = build(evs).detected_skills
    assert [e.repository_full_name for e in skill.evidence] == ["a/d", "a/n"]
    assert skill.last_activity_at == _shift(20)
    (only_none,) = build([det("a/n", None)]).detected_skills
    assert only_none.last_activity_at is None
    assert [e.repository_full_name for e in only_none.evidence] == ["a/n"]


def test_profile_account_field_is_named_ownership_verified_at():
    account = build([], verified=VERIFIED_AT).account
    assert account.ownership_verified_at == VERIFIED_AT


def test_profile_evidence_keeps_five_most_recent_repositories_in_order():
    # CA-F1-04-01
    evs = [det(f"a/r{i}", _shift(i)) for i in range(8)]
    random.Random(3).shuffle(evs)
    (skill,) = build(evs).detected_skills
    assert [e.repository_full_name for e in skill.evidence] == [
        f"a/r{i}" for i in range(5)
    ]


def test_profile_evidence_with_up_to_five_repositories_keeps_all():
    evs = [det(f"a/r{i}", _shift(i)) for i in range(5)]
    (skill,) = build(evs).detected_skills
    assert len(skill.evidence) == 5


def test_profile_evidence_ties_break_by_repository_name_then_path_with_none_first():
    when = _shift(1)
    evs = [
        det("a/b", when, path="z.txt"),
        det("a/b", when, path=None),
        det("a/b", when, path="a.txt"),
        det("a/a", when, path="m.txt"),
    ]
    (skill,) = build(evs).detected_skills
    assert [(e.repository_full_name, e.file_path) for e in skill.evidence] == [
        ("a/a", "m.txt"),
        ("a/b", None),
        ("a/b", "a.txt"),
        ("a/b", "z.txt"),
    ]


def test_profile_skills_sorted_by_category_declaration_order_then_name_case_insensitive():
    # CA-F1-04-01
    zed = ProfileSkill("zed", "zed", SkillCategory.TOOL)
    abe = ProfileSkill("abe", "abe", SkillCategory.TOOL)
    evs = [
        det("a/x", NOW, skill=s)
        for s in (AWS, zed, DOCKER, POSTGRES, FASTAPI, PYTHON, abe)
    ]
    names = [d.skill.name for d in build(evs).detected_skills]
    assert names == ["Python", "FastAPI", "PostgreSQL", "abe", "Docker", "zed", "AWS"]


def test_profile_declared_only_sorted_like_detected_without_duplicates():
    # CA-F1-07-04
    evs = [dec(AWS), dec(DOCKER), dec(PYTHON), dec(DOCKER), dec(POSTGRES)]
    profile = build(evs)
    assert profile.declared_only_skills == (PYTHON, POSTGRES, DOCKER, AWS)


def test_profile_declared_and_detected_skill_appears_only_in_detected():
    # CA-F1-07-03
    evs = [dec(FASTAPI), det("a/x", NOW, skill=FASTAPI), dec(DOCKER)]
    profile = build(evs)
    assert [d.skill for d in profile.detected_skills] == [FASTAPI]
    assert profile.declared_only_skills == (DOCKER,)


def test_profile_declared_without_detection_goes_to_declared_only():
    # CA-F1-07-04
    profile = build([dec(FASTAPI), det("a/x", NOW, skill=PYTHON)])
    assert profile.declared_only_skills == (FASTAPI,)


def test_profile_declared_are_kept_when_analysis_failed_and_account_missing():
    profile = build([dec(DOCKER)], status=AnalysisStatus.FAILED, username=None)
    assert profile.declared_only_skills == (DOCKER,)
    assert profile.account is None


def test_profile_skills_are_grouped_by_slug_not_by_name():
    other = ProfileSkill("fastapi", "Fast API", SkillCategory.FRAMEWORK)
    evs = [det("a/x", NOW, skill=FASTAPI), det("a/y", NOW, skill=other)]
    (skill,) = build(evs).detected_skills
    assert skill.repository_count == 2


def test_profile_combined_case():
    # CA-F1-03-04, CA-F1-04-01, CA-F1-07-03, CA-F1-07-04
    evs = [
        det("laura/api", _shift(1), skill=FASTAPI),
        det("laura/web", _shift(2), skill=FASTAPI),
        det("laura/api", _shift(1), skill=PYTHON, path="requirements.txt"),
        det("laura/old", _shift(30), skill=AWS),
        dec(FASTAPI),
        dec(DOCKER),
        dec(POSTGRES),
    ]
    profile = build(evs, verified=VERIFIED_AT)
    assert profile.account == ProfileAccount(
        "laura", OwnershipStatus.VERIFIED, VERIFIED_AT
    )
    assert [d.skill.slug for d in profile.detected_skills] == [
        "python",
        "fastapi",
        "aws",
    ]
    py, fa, aws = profile.detected_skills
    assert (py.evidence_level, py.verified_evidence_level) == (EvidenceLevel.WEAK,) * 2
    assert (fa.evidence_level, fa.verified_evidence_level) == (
        EvidenceLevel.STRONG,
    ) * 2
    assert fa.repository_count == 2 and fa.last_activity_at == _shift(1)
    assert aws.evidence_level == EvidenceLevel.WEAK
    assert profile.declared_only_skills == (POSTGRES, DOCKER)


def test_profile_shape_is_the_same_with_and_without_account():
    # CA-F1-04-05
    evs = [det("a/x", NOW), dec(DOCKER)]
    with_account = build(evs)
    without = build(evs, username=None)
    assert type(with_account) is type(without) is VerifiedProfile
    assert [f.name for f in dataclasses.fields(with_account)] == [
        "account",
        "detected_skills",
        "declared_only_skills",
    ]
    assert isinstance(without.detected_skills, tuple)
    assert isinstance(without.declared_only_skills, tuple)


def test_profile_is_deterministic_with_input_in_another_order():
    evs = [
        det(f"a/r{i % 6}", _shift(i % 7), skill=s, path=f"f{i}")
        for i, s in enumerate([FASTAPI, PYTHON, AWS, DOCKER] * 4)
    ]
    evs += [dec(POSTGRES), dec(DOCKER), dec(FASTAPI)]
    expected = build(evs, verified=VERIFIED_AT)
    rnd = random.Random(11)
    for _ in range(10):
        shuffled = list(evs)
        rnd.shuffle(shuffled)
        assert build(shuffled, verified=VERIFIED_AT) == expected


def test_profile_does_not_mutate_its_input():
    evs = [det("a/y", NOW), det("a/x", NOW), dec(DOCKER)]
    snapshot = list(evs)
    build(evs)
    assert evs == snapshot
