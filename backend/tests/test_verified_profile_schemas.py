"""T-BE-05.02: verified profile output schemas (spec 003 §11.1, §11.2; plan §6.3, V-04).

Pure Pydantic, no HTTP and no database. Ordering, levels and the 5-proof limit
live in ``services/verified_profile.py`` (tested in test_verified_profile.py);
here only the shape and the construction from its result are checked.

Constructor: ``model_validate(domain_profile)`` (``from_attributes``) on
``RecruiterVerifiedProfile`` and ``CandidateVerifiedProfile``.
"""

import json
from datetime import UTC, datetime

import pytest
from pydantic import BaseModel, ValidationError

from app.models.enums import (
    AnalysisStatus,
    EvidenceLevel,
    EvidenceSource,
    OwnershipCheckResult,
    OwnershipStatus,
    SkillCategory,
)
from app.schemas.applications import (
    CandidateAccount,
    CandidateDetectedSkill,
    CandidateVerifiedProfile,
    EvidenceItem,
    OwnershipCheck,
    ProfileSkill,
    RecruiterAccount,
    RecruiterDetectedSkill,
    RecruiterVerifiedProfile,
)
from app.services import verified_profile as domain

VERIFIED_AT = datetime(2026, 11, 22, 10, 0, tzinfo=UTC)
LAST_ACTIVITY = datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
USERNAME = "laura-dev"
REPO = "laura-dev/secret-repo"

FASTAPI = domain.ProfileSkill("fastapi", "FastAPI", SkillCategory.FRAMEWORK)
DOCKER = domain.ProfileSkill("docker", "Docker", SkillCategory.TOOL)
PYTHON = domain.ProfileSkill("python", "Python", SkillCategory.LANGUAGE)


def link(path="pyproject.toml"):
    return domain.EvidenceLink(
        REPO,
        f"https://github.com/{REPO}",
        path,
        f"https://github.com/{REPO}"
        if path is None
        else f"https://github.com/{REPO}/blob/main/{path}",
    )


def detected(
    skill=FASTAPI,
    *,
    count=3,
    level=EvidenceLevel.STRONG,
    verified=None,
    when=LAST_ACTIVITY,
    evidence=None,
):
    return domain.DetectedSkillProfile(
        skill=skill,
        repository_count=count,
        last_activity_at=when,
        evidence_level=level,
        verified_evidence_level=verified,
        evidence=tuple(evidence if evidence is not None else [link()]),
    )


def full_profile():
    return domain.VerifiedProfile(
        account=domain.ProfileAccount(USERNAME, OwnershipStatus.VERIFIED, VERIFIED_AT),
        detected_skills=(
            detected(FASTAPI, verified=EvidenceLevel.STRONG),
            detected(PYTHON, count=1, level=EvidenceLevel.WEAK, verified=None),
        ),
        declared_only_skills=(DOCKER,),
    )


def empty_profile(account=None):
    return domain.VerifiedProfile(
        account=account, detected_skills=(), declared_only_skills=()
    )


def fields(model: type[BaseModel]) -> set[str]:
    return set(model.model_fields)


def json_of(model: BaseModel) -> dict:
    # Same serialization FastAPI uses for the response.
    return json.loads(model.model_dump_json())


def all_keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in all_keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in all_keys(v)}
    return set()


# ---- existence and fields (spec 003 §11.1, §11.2; plan §6.3) ----


def test_profile_skill_has_slug_name_and_category():
    # spec 003 §11.1
    assert fields(ProfileSkill) == {"slug", "name", "category"}


def test_evidence_item_has_the_four_link_fields_and_no_provider():
    # spec 003 §11.1; plan V-04
    assert fields(EvidenceItem) == {
        "repository_full_name",
        "repository_url",
        "file_path",
        "evidence_url",
    }


def test_recruiter_detected_skill_fields():
    # spec 003 §11.1
    assert fields(RecruiterDetectedSkill) == {
        "skill",
        "evidence_level",
        "verified_evidence_level",
        "repository_count",
        "last_activity_at",
        "evidence",
    }


def test_candidate_detected_skill_fields():
    # spec 003 §11.2
    assert fields(CandidateDetectedSkill) == {
        "skill",
        "evidence_level",
        "verified_evidence_level",
        "repository_count",
        "last_activity_at",
    }


def test_recruiter_account_fields_have_no_provider():
    # spec 003 §11.1; plan V-04
    assert fields(RecruiterAccount) == {
        "username",
        "ownership_status",
        "ownership_verified_at",
    }


def test_candidate_account_only_has_ownership_status():
    # spec 003 §11.2
    assert fields(CandidateAccount) == {"ownership_status"}


def test_verified_profile_fields_are_account_detected_and_declared_only():
    # spec 003 §11.1, §11.2; plan V-04 (account, not accounts)
    expected = {"account", "detected_skills", "declared_only_skills"}
    assert fields(RecruiterVerifiedProfile) == expected
    assert fields(CandidateVerifiedProfile) == expected


def test_ownership_check_only_has_result():
    # plan §6.3, V-04
    assert fields(OwnershipCheck) == {"result"}


@pytest.mark.parametrize("result", list(OwnershipCheckResult))
def test_ownership_check_accepts_every_result_value(result):
    # spec 003 §11.4; includes "unavailable"
    assert json_of(OwnershipCheck(result=result)) == {"result": result.value}


def test_ownership_check_rejects_an_unknown_result():
    # spec 003 §11.4
    with pytest.raises(ValidationError):
        OwnershipCheck(result="maybe")


# ---- nullability and "always this shape" (spec 003 §11.1, H-21) ----


@pytest.mark.parametrize("model", [RecruiterVerifiedProfile, CandidateVerifiedProfile])
def test_verified_profile_fields_are_all_required(model):
    # spec 003 §11.1: "siempre esta forma": no field may be omitted
    required = set(model.model_json_schema()["required"])
    assert required == {"account", "detected_skills", "declared_only_skills"}


@pytest.mark.parametrize("model", [RecruiterVerifiedProfile, CandidateVerifiedProfile])
def test_verified_profile_account_is_nullable(model):
    # spec 003 §11.1: account null without a GitHub account
    options = model.model_json_schema()["properties"]["account"]["anyOf"]
    assert {"type": "null"} in options


@pytest.mark.parametrize("model", [RecruiterDetectedSkill, CandidateDetectedSkill])
def test_detected_skill_nullable_fields(model):
    # spec 003 §11.1: verified_evidence_level may be null; last_activity_at comes
    # from a nullable column
    props = model.model_json_schema()["properties"]
    for name in ("verified_evidence_level", "last_activity_at"):
        assert {"type": "null"} in props[name]["anyOf"], name
    assert (
        "anyOf" not in props["evidence_level"]
        or {"type": "null"} not in props["evidence_level"]["anyOf"]
    )
    assert "anyOf" not in props["repository_count"]


def test_recruiter_account_verified_at_is_nullable_and_username_is_not():
    # spec 003 §11.1
    props = RecruiterAccount.model_json_schema()["properties"]
    assert {"type": "null"} in props["ownership_verified_at"]["anyOf"]
    assert "anyOf" not in props["username"]


def test_evidence_item_only_file_path_is_nullable():
    # spec 003 §7.4, §11.1: a language row has no file; the rest is always present
    item = EvidenceItem(
        repository_full_name=REPO,
        repository_url=f"https://github.com/{REPO}",
        file_path=None,
        evidence_url=f"https://github.com/{REPO}",
    )
    assert json_of(item)["file_path"] is None
    props = EvidenceItem.model_json_schema()["properties"]
    assert {"type": "null"} in props["file_path"]["anyOf"]
    for name in ("repository_full_name", "repository_url", "evidence_url"):
        assert "anyOf" not in props[name], name


@pytest.mark.parametrize(
    "name", ["repository_full_name", "repository_url", "evidence_url"]
)
def test_evidence_item_rejects_null_for_the_required_fields(name):
    data = {
        "repository_full_name": REPO,
        "repository_url": f"https://github.com/{REPO}",
        "file_path": None,
        "evidence_url": f"https://github.com/{REPO}",
        name: None,
    }
    with pytest.raises(ValidationError):
        EvidenceItem.model_validate(data)


# ---- construction from the domain result ----


def spec_example_profile():
    api = "laura-dev/api"
    return domain.VerifiedProfile(
        account=domain.ProfileAccount(
            "laura-dev", OwnershipStatus.VERIFIED, VERIFIED_AT
        ),
        detected_skills=(
            domain.DetectedSkillProfile(
                skill=FASTAPI,
                repository_count=3,
                last_activity_at=LAST_ACTIVITY,
                evidence_level=EvidenceLevel.STRONG,
                verified_evidence_level=EvidenceLevel.STRONG,
                evidence=(
                    domain.EvidenceLink(
                        api,
                        f"https://github.com/{api}",
                        "pyproject.toml",
                        f"https://github.com/{api}/blob/main/pyproject.toml",
                    ),
                ),
            ),
        ),
        declared_only_skills=(DOCKER,),
    )


def compact(value) -> str:
    return json.dumps(value, separators=(",", ":"))


def test_recruiter_profile_matches_the_literal_spec_example():
    # spec 003 §11.1, byte for byte (key order included)
    expected = compact(
        {
            "account": {
                "username": "laura-dev",
                "ownership_status": "verified",
                "ownership_verified_at": "2026-11-22T10:00:00Z",
            },
            "detected_skills": [
                {
                    "skill": {
                        "slug": "fastapi",
                        "name": "FastAPI",
                        "category": "framework",
                    },
                    "evidence_level": "strong",
                    "verified_evidence_level": "strong",
                    "repository_count": 3,
                    "last_activity_at": "2026-10-02T12:00:00Z",
                    "evidence": [
                        {
                            "repository_full_name": "laura-dev/api",
                            "repository_url": "https://github.com/laura-dev/api",
                            "file_path": "pyproject.toml",
                            "evidence_url": "https://github.com/laura-dev/api/blob/main/pyproject.toml",
                        }
                    ],
                }
            ],
            "declared_only_skills": [
                {"slug": "docker", "name": "Docker", "category": "tool"}
            ],
        }
    )
    actual = RecruiterVerifiedProfile.model_validate(
        spec_example_profile()
    ).model_dump_json()
    assert actual == expected


def test_candidate_profile_matches_the_literal_spec_example():
    # spec 003 §11.2, byte for byte
    expected = compact(
        {
            "account": {"ownership_status": "verified"},
            "detected_skills": [
                {
                    "skill": {
                        "slug": "fastapi",
                        "name": "FastAPI",
                        "category": "framework",
                    },
                    "evidence_level": "strong",
                    "verified_evidence_level": "strong",
                    "repository_count": 3,
                    "last_activity_at": "2026-10-02T12:00:00Z",
                }
            ],
            "declared_only_skills": [
                {"slug": "docker", "name": "Docker", "category": "tool"}
            ],
        }
    )
    actual = CandidateVerifiedProfile.model_validate(
        spec_example_profile()
    ).model_dump_json()
    assert actual == expected


def test_recruiter_profile_from_domain_has_the_spec_example_shape():
    # spec 003 §11.1
    body = json_of(RecruiterVerifiedProfile.model_validate(full_profile()))
    assert body == {
        "account": {
            "username": USERNAME,
            "ownership_status": "verified",
            "ownership_verified_at": "2026-11-22T10:00:00Z",
        },
        "detected_skills": [
            {
                "skill": {
                    "slug": "fastapi",
                    "name": "FastAPI",
                    "category": "framework",
                },
                "evidence_level": "strong",
                "verified_evidence_level": "strong",
                "repository_count": 3,
                "last_activity_at": "2026-10-02T12:00:00Z",
                "evidence": [
                    {
                        "repository_full_name": REPO,
                        "repository_url": f"https://github.com/{REPO}",
                        "file_path": "pyproject.toml",
                        "evidence_url": f"https://github.com/{REPO}/blob/main/pyproject.toml",
                    }
                ],
            },
            {
                "skill": {"slug": "python", "name": "Python", "category": "language"},
                "evidence_level": "weak",
                "verified_evidence_level": None,
                "repository_count": 1,
                "last_activity_at": "2026-10-02T12:00:00Z",
                "evidence": [
                    {
                        "repository_full_name": REPO,
                        "repository_url": f"https://github.com/{REPO}",
                        "file_path": "pyproject.toml",
                        "evidence_url": f"https://github.com/{REPO}/blob/main/pyproject.toml",
                    }
                ],
            },
        ],
        "declared_only_skills": [
            {"slug": "docker", "name": "Docker", "category": "tool"}
        ],
    }


def test_candidate_profile_from_domain_has_the_spec_example_shape():
    # spec 003 §11.2
    body = json_of(CandidateVerifiedProfile.model_validate(full_profile()))
    assert body == {
        "account": {"ownership_status": "verified"},
        "detected_skills": [
            {
                "skill": {
                    "slug": "fastapi",
                    "name": "FastAPI",
                    "category": "framework",
                },
                "evidence_level": "strong",
                "verified_evidence_level": "strong",
                "repository_count": 3,
                "last_activity_at": "2026-10-02T12:00:00Z",
            },
            {
                "skill": {"slug": "python", "name": "Python", "category": "language"},
                "evidence_level": "weak",
                "verified_evidence_level": None,
                "repository_count": 1,
                "last_activity_at": "2026-10-02T12:00:00Z",
            },
        ],
        "declared_only_skills": [
            {"slug": "docker", "name": "Docker", "category": "tool"}
        ],
    }


@pytest.mark.parametrize("model", [RecruiterVerifiedProfile, CandidateVerifiedProfile])
def test_profile_keeps_the_order_the_service_gave(model):
    # spec 003 §11.1: ordering is the service's; the schema must not reorder
    profile = domain.VerifiedProfile(
        account=domain.ProfileAccount(USERNAME, OwnershipStatus.VERIFIED, VERIFIED_AT),
        detected_skills=(detected(PYTHON), detected(FASTAPI)),
        declared_only_skills=(PYTHON, DOCKER, FASTAPI),
    )
    body = json_of(model.model_validate(profile))
    assert [d["skill"]["slug"] for d in body["detected_skills"]] == [
        "python",
        "fastapi",
    ]
    assert [s["slug"] for s in body["declared_only_skills"]] == [
        "python",
        "docker",
        "fastapi",
    ]


@pytest.mark.parametrize("model", [RecruiterVerifiedProfile, CandidateVerifiedProfile])
def test_profile_without_account_has_null_account_and_empty_lists(model):
    # spec 003 §11.1 (H-21): same shape, account null, never omitted
    body = json_of(model.model_validate(empty_profile()))
    assert body == {"account": None, "detected_skills": [], "declared_only_skills": []}


@pytest.mark.parametrize("model", [RecruiterVerifiedProfile, CandidateVerifiedProfile])
def test_profile_without_account_keeps_declared_only_skills(model):
    # spec 003 §11.1: without account: declared ones remain
    profile = domain.VerifiedProfile(None, (), (DOCKER,))
    body = json_of(model.model_validate(profile))
    assert body["account"] is None
    assert body["declared_only_skills"] == [
        {"slug": "docker", "name": "Docker", "category": "tool"}
    ]


@pytest.mark.parametrize("model", [RecruiterDetectedSkill, CandidateDetectedSkill])
def test_zero_repository_count_is_kept_not_turned_into_null(model):
    # edge case: falsy non-string (0) must survive
    data = {
        "skill": {"slug": "fastapi", "name": "FastAPI", "category": "framework"},
        "evidence_level": "weak",
        "verified_evidence_level": None,
        "repository_count": 0,
        "last_activity_at": None,
        "evidence": [],
    }
    body = json_of(model.model_validate(data))
    assert body["repository_count"] == 0
    assert body["last_activity_at"] is None
    assert body["verified_evidence_level"] is None


def test_recruiter_skill_with_empty_evidence_list_serializes_empty_list():
    # edge case: [] is kept, not dropped or null
    profile = domain.VerifiedProfile(
        domain.ProfileAccount(USERNAME, OwnershipStatus.NOT_VERIFIED, None),
        (detected(evidence=[]),),
        (),
    )
    body = json_of(RecruiterVerifiedProfile.model_validate(profile))
    assert body["detected_skills"][0]["evidence"] == []


def test_recruiter_not_verified_account_has_null_verified_at():
    # spec 003 §11.1: not_verified -> ownership_verified_at null (present)
    profile = empty_profile(
        domain.ProfileAccount(USERNAME, OwnershipStatus.NOT_VERIFIED, None)
    )
    body = json_of(RecruiterVerifiedProfile.model_validate(profile))
    assert body["account"] == {
        "username": USERNAME,
        "ownership_status": "not_verified",
        "ownership_verified_at": None,
    }


def test_candidate_not_verified_account_shows_only_the_status():
    # spec 003 §11.2
    profile = empty_profile(
        domain.ProfileAccount(USERNAME, OwnershipStatus.NOT_VERIFIED, None)
    )
    body = json_of(CandidateVerifiedProfile.model_validate(profile))
    assert body["account"] == {"ownership_status": "not_verified"}


def test_skill_with_missing_evidence_file_keeps_null_path_and_repo_url():
    # spec 003 §11.1: language evidence has no file; its url is the repo's
    profile = domain.VerifiedProfile(
        domain.ProfileAccount(USERNAME, OwnershipStatus.VERIFIED, VERIFIED_AT),
        (detected(evidence=[link(path=None)]),),
        (),
    )
    item = json_of(RecruiterVerifiedProfile.model_validate(profile))["detected_skills"][
        0
    ]["evidence"][0]
    assert item["file_path"] is None
    assert item["evidence_url"] == f"https://github.com/{REPO}"


def test_five_evidence_items_pass_through_unchanged():
    # spec 003 §11.1 (H-33): the 5 limit is the service's; the schema keeps what it gets
    links = [link(f"f{i}.toml") for i in range(5)]
    profile = domain.VerifiedProfile(
        domain.ProfileAccount(USERNAME, OwnershipStatus.VERIFIED, VERIFIED_AT),
        (detected(evidence=links),),
        (),
    )
    evidence = json_of(RecruiterVerifiedProfile.model_validate(profile))[
        "detected_skills"
    ][0]["evidence"]
    assert [e["file_path"] for e in evidence] == [f"f{i}.toml" for i in range(5)]


def test_built_from_the_real_service_output_end_to_end():
    # production path: the schema is built from build_verified_profile's result
    def row(repo, when):
        return domain.ProfileEvidence(
            skill=FASTAPI,
            source=EvidenceSource.DETECTED,
            repository_full_name=repo,
            repository_url=f"https://github.com/{repo}",
            file_path="pyproject.toml",
            evidence_url=f"https://github.com/{repo}/blob/main/pyproject.toml",
            last_activity_at=when,
        )

    profile = domain.build_verified_profile(
        AnalysisStatus.COMPLETED,
        USERNAME,
        VERIFIED_AT,
        [row("a/one", LAST_ACTIVITY), row("a/two", LAST_ACTIVITY)],
        datetime(2026, 11, 24, tzinfo=UTC),
        2,
        12,
    )
    recruiter = json_of(RecruiterVerifiedProfile.model_validate(profile))
    candidate = json_of(CandidateVerifiedProfile.model_validate(profile))
    skill = recruiter["detected_skills"][0]
    assert skill["evidence_level"] == "strong"
    assert skill["verified_evidence_level"] == "strong"
    assert skill["repository_count"] == 2
    assert len(skill["evidence"]) == 2
    assert "evidence" not in candidate["detected_skills"][0]


# ---- candidate versions drop username, verified_at and evidence (D4) ----


@pytest.mark.parametrize("name", ["username", "ownership_verified_at"])
def test_candidate_account_has_no_recruiter_only_field(name):
    # spec 003 §11.2
    assert name not in CandidateAccount.model_fields


def test_candidate_detected_skill_has_no_evidence_field():
    # spec 003 §11.2
    assert "evidence" not in CandidateDetectedSkill.model_fields


def test_candidate_profile_json_has_no_username_verified_at_or_evidence_keys():
    # spec 003 §11.2, §14: checked on the serialized JSON of a full example
    keys = all_keys(json_of(CandidateVerifiedProfile.model_validate(full_profile())))
    assert not keys & {
        "username",
        "ownership_verified_at",
        "evidence",
        "repository_full_name",
        "repository_url",
        "file_path",
        "evidence_url",
    }


def test_candidate_profile_json_leaks_no_values_of_the_candidate_github():
    # spec 003 §11.2, §14: no username, repo names, links, file paths or dates
    text = CandidateVerifiedProfile.model_validate(full_profile()).model_dump_json()
    for secret in (USERNAME, REPO, "github.com", "pyproject.toml", "2026-11-22"):
        assert secret not in text, secret


def test_candidate_profile_json_schema_has_no_sensitive_properties():
    # spec 003 §11.2: the published contract has no such field either
    schema = CandidateVerifiedProfile.model_json_schema()
    props = {
        name
        for definition in schema["$defs"].values()
        for name in definition.get("properties", {})
    }
    assert not props & {
        "username",
        "ownership_verified_at",
        "evidence",
        "repository_full_name",
        "repository_url",
        "file_path",
        "evidence_url",
    }
    assert "EvidenceItem" not in schema["$defs"]
    assert "RecruiterAccount" not in schema["$defs"]


def test_candidate_profile_does_not_include_recruiter_data_fields():
    # spec 003 §11.2, D4 / H-16 of 002: no name, email or notes anywhere
    props = {
        name
        for definition in CandidateVerifiedProfile.model_json_schema()["$defs"].values()
        for name in definition.get("properties", {})
    } | fields(CandidateVerifiedProfile)
    assert not props & {
        "candidate_name",
        "candidate_email",
        "github_username",
        "rejection_internal_note",
        "rejection_reasons",
        "tracking_token",
    }


def test_recruiter_and_candidate_versions_are_distinct_classes():
    # spec 003 §11.1: guards against the two versions being the same class
    assert RecruiterAccount is not CandidateAccount
    assert RecruiterDetectedSkill is not CandidateDetectedSkill
    assert RecruiterVerifiedProfile is not CandidateVerifiedProfile


# ---- published enums ----


@pytest.mark.parametrize(
    ("model", "name", "enum"),
    [
        (RecruiterVerifiedProfile, "EvidenceLevel", EvidenceLevel),
        (CandidateVerifiedProfile, "EvidenceLevel", EvidenceLevel),
        (RecruiterVerifiedProfile, "OwnershipStatus", OwnershipStatus),
        (CandidateVerifiedProfile, "OwnershipStatus", OwnershipStatus),
        (OwnershipCheck, "OwnershipCheckResult", OwnershipCheckResult),
    ],
)
def test_enums_are_named_definitions_in_the_json_schema(model, name, enum):
    # plan §6.3: published as named enums, not inlined literals
    definition = model.model_json_schema()["$defs"][name]
    assert definition["enum"] == [member.value for member in enum]


def test_evidence_level_property_references_the_named_enum():
    # plan §6.3: the field points to the definition
    props = RecruiterDetectedSkill.model_json_schema()["properties"]
    assert props["evidence_level"] == {"$ref": "#/$defs/EvidenceLevel"}
    assert {"$ref": "#/$defs/EvidenceLevel"} in props["verified_evidence_level"][
        "anyOf"
    ]


def test_invalid_evidence_level_is_rejected():
    # spec 003 §9: only strong or weak
    with pytest.raises(ValidationError):
        CandidateDetectedSkill.model_validate(
            {
                "skill": {"slug": "x", "name": "X", "category": "tool"},
                "evidence_level": "medium",
                "verified_evidence_level": None,
                "repository_count": 1,
                "last_activity_at": None,
            }
        )
