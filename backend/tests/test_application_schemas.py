"""T-BE-02.01: input schema of the application form (pure Pydantic, no DB)."""

import uuid

import pytest
from pydantic import ValidationError

from app.models.enums import PreferredLanguage
from app.schemas.applications import ApplicationCreate
from app.schemas.common import HTML_NOT_ALLOWED_ERROR_TYPE


def body(**overrides):
    data = {
        "candidate_name": "Ana Pérez",
        "candidate_email": "ana@example.com",
        "preferred_language": "es",
    }
    data.update(overrides)
    return data


def error_types(data) -> set[str]:
    with pytest.raises(ValidationError) as exc:
        ApplicationCreate.model_validate(data)
    return {e["type"] for e in exc.value.errors()}


def test_minimal_payload_is_valid_with_defaults():
    # spec 002 §10.1 (defaults)
    data = ApplicationCreate.model_validate(body())
    assert data.github_username is None
    assert data.gitlab_username is None
    assert data.declared_skill_ids == []
    assert data.repo_analysis_consent is False
    assert data.preferred_language == PreferredLanguage.ES


def test_full_payload_is_valid():
    # spec 002 §10.1
    ids = [uuid.uuid4(), uuid.uuid4()]
    data = ApplicationCreate.model_validate(
        body(
            github_username="ana-dev",
            gitlab_username="ana_dev.x",
            declared_skill_ids=[str(i) for i in ids],
            preferred_language="en",
            repo_analysis_consent=True,
        )
    )
    assert data.github_username == "ana-dev"
    assert data.gitlab_username == "ana_dev.x"
    assert data.declared_skill_ids == ids
    assert data.preferred_language == PreferredLanguage.EN
    assert data.repo_analysis_consent is True


def test_empty_candidate_name_is_rejected():
    # spec 002 §10.1 candidate_name; CA-API-23
    assert error_types(body(candidate_name="")) == {"string_too_short"}


def test_whitespace_only_candidate_name_is_rejected():
    # spec 002 §10.1 candidate_name (trimmed, then 1-100)
    assert error_types(body(candidate_name="   ")) == {"string_too_short"}


def test_candidate_name_is_trimmed():
    # spec 002 §10.1 candidate_name
    data = ApplicationCreate.model_validate(body(candidate_name="  Ana  "))
    assert data.candidate_name == "Ana"


def test_candidate_name_of_100_characters_is_accepted():
    # spec 002 §10.1 candidate_name
    ApplicationCreate.model_validate(body(candidate_name="a" * 100))


def test_candidate_name_of_101_characters_is_rejected():
    # spec 002 §10.1 candidate_name; CA-API-23
    assert error_types(body(candidate_name="a" * 101)) == {"string_too_long"}


def test_candidate_name_with_html_is_rejected():
    # spec 002 §10.1 candidate_name; CA-API-23
    assert error_types(body(candidate_name="<script>x</script>")) == {
        HTML_NOT_ALLOWED_ERROR_TYPE
    }


def test_candidate_name_with_null_character_is_rejected():
    # spec 002 §10.1 candidate_name (no null character)
    assert error_types(body(candidate_name="Ana\x00")) == {"null_character"}


def test_candidate_email_is_trimmed_and_lowercased():
    # spec 002 §10.1 candidate_email
    data = ApplicationCreate.model_validate(
        body(candidate_email="  Ana.Perez@Example.COM  ")
    )
    assert data.candidate_email == "ana.perez@example.com"


def test_invalid_candidate_email_is_rejected():
    # spec 002 §10.1 candidate_email
    assert error_types(body(candidate_email="not-an-email")) == {"value_error"}


def test_candidate_email_longer_than_254_characters_is_rejected():
    # spec 002 §10.1 candidate_email (<= 254). email-validator enforces the
    # limit as well, so the error type may come from either check.
    long_email = "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + "." + "d" * 63 + ".com"
    assert len(long_email) > 254
    assert error_types(body(candidate_email=long_email))


def test_candidate_email_of_exactly_254_characters_is_accepted():
    # spec 002 §10.1 candidate_email (<= 254)
    email = "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + "." + "d" * 57 + ".com"
    assert len(email) == 254
    assert ApplicationCreate.model_validate(body(candidate_email=email))


def test_candidate_email_with_null_character_is_rejected():
    # spec 002 §10.1 (only \x00 is rejected as a control character)
    assert error_types(body(candidate_email="ana\x00@example.com")) == {"value_error"}


@pytest.mark.parametrize("field", ["github_username", "gitlab_username"])
@pytest.mark.parametrize(
    "value", ["ana/evil", "ana dev", " ana", "ana?x", "ana#x", "ana\n", "ana\x00"]
)
def test_username_with_slash_or_spaces_is_rejected(field, value):
    # spec 002 §10.1 usernames; CA-API-23
    assert error_types(body(**{field: value})) == {"string_pattern_mismatch"}


@pytest.mark.parametrize("field", ["github_username", "gitlab_username"])
def test_empty_username_becomes_none(field):
    # spec 002 §10.1 (an empty username counts as null)
    data = ApplicationCreate.model_validate(body(**{field: ""}))
    assert getattr(data, field) is None


def test_github_username_of_39_characters_is_accepted_and_40_rejected():
    # spec 002 §10.1 github_username (1-39)
    ApplicationCreate.model_validate(body(github_username="a" * 39))
    assert error_types(body(github_username="a" * 40)) == {"string_too_long"}


def test_github_username_rejects_underscore_and_dot():
    # spec 002 §10.1 github_username: [A-Za-z0-9-] only
    assert error_types(body(github_username="a_b")) == {"string_pattern_mismatch"}
    assert error_types(body(github_username="a.b")) == {"string_pattern_mismatch"}


def test_gitlab_username_length_limits_are_2_to_255():
    # spec 002 §10.1 gitlab_username (2-255)
    ApplicationCreate.model_validate(body(gitlab_username="ab"))
    ApplicationCreate.model_validate(body(gitlab_username="a" * 255))
    assert error_types(body(gitlab_username="a")) == {"string_too_short"}
    assert error_types(body(gitlab_username="a" * 256)) == {"string_too_long"}


@pytest.mark.parametrize("field", ["github_username", "gitlab_username"])
@pytest.mark.parametrize("value", [False, 0, []])
def test_falsy_non_string_username_is_rejected_not_turned_into_none(field, value):
    # only "" counts as null; other falsy values must fail the type check
    assert error_types(body(**{field: value})) == {"string_type"}


def test_declared_skill_ids_null_is_rejected():
    # spec 002 §10.1 declared_skill_ids; CA-API-23
    assert error_types(body(declared_skill_ids=None)) == {"list_type"}


def test_declared_skill_ids_with_non_uuid_element_is_rejected():
    # spec 002 §10.1 declared_skill_ids; CA-API-23
    assert error_types(body(declared_skill_ids=["not-a-uuid"])) == {"uuid_parsing"}


def test_invalid_preferred_language_is_rejected():
    # spec 002 §10.1 preferred_language (es or en)
    assert error_types(body(preferred_language="fr")) == {"enum"}


def test_declared_skill_ids_default_is_not_shared_between_instances():
    first = ApplicationCreate.model_validate(body())
    first.declared_skill_ids.append(uuid.uuid4())
    assert ApplicationCreate.model_validate(body()).declared_skill_ids == []


def test_missing_preferred_language_is_rejected():
    # spec 002 §10.1 preferred_language has no default
    data = body()
    del data["preferred_language"]
    assert error_types(data) == {"missing"}


def test_unknown_field_is_rejected():
    # spec 002 §10.1 (extra="forbid"); CA-API-23
    assert error_types(body(unexpected="x")) == {"extra_forbidden"}
