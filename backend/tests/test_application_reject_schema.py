"""T-BE-05.03: ``RejectRequest`` input schema (pure Pydantic, no DB).

Spec 002 §10.1 (rows ``internal_note`` and ``reasons``), plan P-06, P-07, P-10.
"""

import pytest
from pydantic import ValidationError

from app.models.enums import RejectionReason
from app.schemas.applications import RejectRequest
from app.schemas.common import HTML_NOT_ALLOWED_ERROR_TYPE

REASONS = ["missing_required_skills", "seniority_mismatch", "position_filled", "other"]


def body(**overrides):
    data = {"reasons": ["other"]}
    data.update(overrides)
    return data


def errors_of(data) -> list[dict]:
    with pytest.raises(ValidationError) as exc:
        RejectRequest.model_validate(data)
    return exc.value.errors()


def error_types(data) -> set[str]:
    return {e["type"] for e in errors_of(data)}


def test_minimal_payload_is_valid_and_the_note_defaults_to_none():
    # spec 002 §10.1
    data = RejectRequest.model_validate(body())
    assert data.reasons == [RejectionReason.OTHER]
    assert data.internal_note is None


@pytest.mark.parametrize("reason", REASONS)
def test_every_rejection_reason_is_accepted(reason):
    # spec 002 §10.1: values of the enum
    assert RejectRequest.model_validate(body(reasons=[reason])).reasons == [
        RejectionReason(reason)
    ]


def test_all_reasons_together_keep_their_order():
    data = RejectRequest.model_validate(body(reasons=list(reversed(REASONS))))
    assert [r.value for r in data.reasons] == list(reversed(REASONS))


@pytest.mark.parametrize("reason", ["unknown", "OTHER", "", " other", None, 1, []])
def test_unknown_reason_is_rejected(reason):
    # spec 002 §10.1 · CA-API-31
    errors = errors_of(body(reasons=[reason]))
    assert [(e["type"], e["loc"]) for e in errors] == [("enum", ("reasons", 0))]


def test_repeated_reasons_are_rejected_with_duplicate_value():
    # spec 002 §10.1 · plan P-07 · CA-API-31
    errors = errors_of(body(reasons=["other", "seniority_mismatch", "other"]))
    assert {e["type"] for e in errors} == {"duplicate_value"}
    assert errors[0]["loc"] == ("reasons",)


def test_a_repeated_reason_as_enum_member_is_also_rejected():
    assert error_types(body(reasons=[RejectionReason.OTHER, "other"])) == {
        "duplicate_value"
    }


def test_empty_reasons_are_accepted_by_the_schema():
    # plan P-06: the service raises rejection_reason_required, not the schema
    assert RejectRequest.model_validate(body(reasons=[])).reasons == []


@pytest.mark.parametrize("value", [None, 0, False, "", {}, "other"])
def test_reasons_that_are_not_a_list_are_rejected(value):
    # falsy non-list values must not pass as "empty"
    assert errors_of(body(reasons=value))[0]["loc"] == ("reasons",)


def test_missing_reasons_is_rejected():
    # plan §6.3: reasons has no default; absent -> validation_error
    errors = errors_of({})
    assert [(e["type"], e["loc"]) for e in errors] == [("missing", ("reasons",))]


def test_note_of_2000_characters_is_valid():
    # spec 002 §10.1 · CA-API-31
    note = "a" * 2000
    assert RejectRequest.model_validate(body(internal_note=note)).internal_note == note


def test_note_of_2001_characters_is_rejected():
    # spec 002 §10.1 · CA-API-31
    errors = errors_of(body(internal_note="a" * 2001))
    assert errors[0]["loc"] == ("internal_note",)
    assert errors[0]["type"] == "string_too_long"


def test_note_over_the_limit_only_after_padding_is_trimmed_first():
    # 2000 chars plus spaces: the trim runs before the length check (like Location)
    note = "a" * 2000
    data = RejectRequest.model_validate(body(internal_note=f"  {note}\n"))
    assert data.internal_note == note


@pytest.mark.parametrize(
    "note",
    ["", " ", "   ", "\t", "\n", " \t\n ", "\r\n", " ", "  \t"],
    ids=repr,
)
def test_blank_note_becomes_none(note):
    # spec 002 §10.1 · CA-API-31 (the note is stored as NULL)
    assert RejectRequest.model_validate(body(internal_note=note)).internal_note is None


def test_null_note_is_none():
    assert RejectRequest.model_validate(body(internal_note=None)).internal_note is None


def test_note_is_trimmed_at_both_ends_and_inner_text_is_kept():
    # spec 002 §10.1
    data = RejectRequest.model_validate(body(internal_note=" \t Sin  experiencia\n "))
    assert data.internal_note == "Sin  experiencia"


@pytest.mark.parametrize("note", [0, False, [], {}, 1, ["x"]], ids=repr)
def test_note_that_is_not_a_string_is_rejected_even_if_falsy(note):
    # falsy non-strings must not be turned into None
    assert errors_of(body(internal_note=note))[0]["loc"] == ("internal_note",)


@pytest.mark.parametrize(
    "note",
    [
        "<script>alert(1)</script>",
        "hola <b>negrita</b>",
        "</div>",
        "<!-- comentario -->",
        "<IMG src=x>",
        "   <p>texto",
    ],
)
def test_note_with_html_is_rejected(note):
    # spec 002 §10.1 · §11 html_not_allowed
    assert error_types(body(internal_note=note)) == {HTML_NOT_ALLOWED_ERROR_TYPE}


@pytest.mark.parametrize("note", ["usa List<String> en Java", "a < b y c > d"])
def test_note_with_generics_or_comparisons_is_plain_text(note):
    # same HTML rule as the job opening: only real element names count
    assert RejectRequest.model_validate(body(internal_note=note)).internal_note == note


@pytest.mark.parametrize("note", ["nota\x00", "\x00", "a\x00b"])
def test_note_with_null_character_is_rejected(note):
    # spec 002 §10.1: PostgreSQL cannot store U+0000
    assert error_types(body(internal_note=note)) == {"null_character"}


def test_extra_field_is_rejected():
    # spec 002 §10.1: extra="forbid"
    errors = errors_of(body(stage="rejected"))
    assert [(e["type"], e["loc"]) for e in errors] == [("extra_forbidden", ("stage",))]


def test_validation_errors_do_not_echo_the_note_in_the_message():
    # spec 002 §12: the 422 never returns the value sent (internal note is private)
    secret = "<script>secreto-interno</script>"
    errors = errors_of(body(internal_note=secret))
    assert "secreto-interno" not in str([e["msg"] for e in errors])
