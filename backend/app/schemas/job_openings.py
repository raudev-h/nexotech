"""Job openings: input validation and output shapes (RF-B-03 to RF-B-06, RF-B-11).

Rules that need the database or the current state (requirements, location by
work mode, editable fields by status) live in ``services/job_openings.py``.
"""

import re
import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.core.exceptions import HTML_NOT_ALLOWED_ERROR_TYPE
from app.models import JobOpening
from app.models.enums import (
    JobOpeningStatus,
    RequirementType,
    SeniorityLevel,
    WorkMode,
)
from app.schemas.common import NoNullCharacter
from app.schemas.skills import SkillRef

TITLE_MIN_LENGTH = 3
TITLE_MAX_LENGTH = 120
DESCRIPTION_MIN_LENGTH = 20
DESCRIPTION_MAX_LENGTH = 5000
LOCATION_MAX_LENGTH = 120

# HTML elements (WHATWG living standard) plus obsolete ones browsers still
# parse. Only these names count as an opening tag, so generics written in
# technical job ads (List<String>, Promise<void>, Vec<T>) are plain text.
HTML_ELEMENTS = frozenset(
    [
        "a",
        "abbr",
        "address",
        "area",
        "article",
        "aside",
        "audio",
        "b",
        "base",
        "bdi",
        "bdo",
        "blockquote",
        "body",
        "br",
        "button",
        "canvas",
        "caption",
        "cite",
        "code",
        "col",
        "colgroup",
        "data",
        "datalist",
        "dd",
        "del",
        "details",
        "dfn",
        "dialog",
        "div",
        "dl",
        "dt",
        "em",
        "embed",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "form",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "head",
        "header",
        "hgroup",
        "hr",
        "html",
        "i",
        "iframe",
        "img",
        "input",
        "ins",
        "kbd",
        "label",
        "legend",
        "li",
        "link",
        "main",
        "map",
        "mark",
        "math",
        "menu",
        "meta",
        "meter",
        "nav",
        "noscript",
        "object",
        "ol",
        "optgroup",
        "option",
        "output",
        "p",
        "param",
        "picture",
        "pre",
        "progress",
        "q",
        "rp",
        "rt",
        "ruby",
        "s",
        "samp",
        "script",
        "search",
        "section",
        "select",
        "slot",
        "small",
        "source",
        "span",
        "strong",
        "style",
        "sub",
        "summary",
        "sup",
        "svg",
        "table",
        "tbody",
        "td",
        "template",
        "textarea",
        "tfoot",
        "th",
        "thead",
        "time",
        "title",
        "tr",
        "track",
        "u",
        "ul",
        "var",
        "video",
        "wbr",
        "acronym",
        "applet",
        "basefont",
        "bgsound",
        "big",
        "blink",
        "center",
        "dir",
        "font",
        "frame",
        "frameset",
        "image",
        "isindex",
        "keygen",
        "marquee",
        "menuitem",
        "nobr",
        "noembed",
        "noframes",
        "plaintext",
        "rb",
        "rtc",
        "strike",
        "tt",
        "xmp",
    ]
)

# Rejected (CA-B-03-10): "<" + a known element name followed by a space, "/"
# or ">"; any closing tag "</x"; and "<!" (comments, doctype, CDATA). Case
# does not matter: browsers parse <SCRIPT> like <script>.
_HTML_TAG = re.compile(
    r"<!|</[a-z]|<(?:"
    + "|".join(sorted(HTML_ELEMENTS, key=len, reverse=True))
    + r")(?=[\s/>])",
    re.IGNORECASE,
)


def _reject_html(value: str) -> str:
    if _HTML_TAG.search(value):
        raise PydanticCustomError(
            HTML_NOT_ALLOWED_ERROR_TYPE, "HTML tags are not allowed"
        )
    return value


def _blank_to_none(value: str | None) -> str | None:
    return value or None


# strip_whitespace runs before the length check, so a value made only of
# spaces is empty and fails min_length (CA-B-03-05).
Title = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=TITLE_MIN_LENGTH, max_length=TITLE_MAX_LENGTH
    ),
    NoNullCharacter,
    AfterValidator(_reject_html),
]
Description = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=DESCRIPTION_MIN_LENGTH,
        max_length=DESCRIPTION_MAX_LENGTH,
    ),
    NoNullCharacter,
    AfterValidator(_reject_html),
]
Location = Annotated[
    Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=LOCATION_MAX_LENGTH),
        NoNullCharacter,
    ]
    | None,
    AfterValidator(_blank_to_none),
]


class RequirementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: uuid.UUID
    requirement_type: RequirementType


class JobOpeningCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description
    seniority_level: SeniorityLevel
    work_mode: WorkMode
    location: Location = None
    requirements: list[RequirementIn]


class JobOpeningUpdate(BaseModel):
    """Partial update: only the fields present in the body are applied.

    Fields other than ``location`` cannot be sent as ``null``: their default
    is ``None`` only to tell "absent" from "present".
    """

    model_config = ConfigDict(extra="forbid")

    title: Title = None  # type: ignore[assignment]
    description: Description = None  # type: ignore[assignment]
    seniority_level: SeniorityLevel = None  # type: ignore[assignment]
    work_mode: WorkMode = None  # type: ignore[assignment]
    location: Location = None
    requirements: list[RequirementIn] = None  # type: ignore[assignment]

    @model_validator(mode="after")
    def _not_empty(self) -> Self:
        if not self.model_fields_set:
            raise PydanticCustomError("empty_update", "No field to update")
        return self


def _sorted_skills(
    job_opening: JobOpening, requirement_type: RequirementType
) -> list[SkillRef]:
    skills = [
        requirement.skill
        for requirement in job_opening.requirements
        if requirement.requirement_type == requirement_type
    ]
    skills.sort(key=lambda skill: skill.name.lower())
    return [SkillRef.model_validate(skill) for skill in skills]


class JobOpeningSummary(BaseModel):
    id: uuid.UUID
    title: str
    seniority_level: SeniorityLevel
    work_mode: WorkMode
    location: str | None
    status: JobOpeningStatus
    published_at: datetime | None
    updated_at: datetime
    required_skills: list[SkillRef]

    @classmethod
    def from_model(cls, job_opening: JobOpening) -> Self:
        return cls(
            id=job_opening.id,
            title=job_opening.title,
            seniority_level=job_opening.seniority_level,
            work_mode=job_opening.work_mode,
            location=job_opening.location,
            status=job_opening.status,
            published_at=job_opening.published_at,
            updated_at=job_opening.updated_at,
            required_skills=_sorted_skills(job_opening, RequirementType.REQUIRED),
        )


class JobOpeningDetail(JobOpeningSummary):
    description: str
    preferred_skills: list[SkillRef]
    created_at: datetime
    closed_at: datetime | None

    @classmethod
    def from_model(cls, job_opening: JobOpening) -> Self:
        summary = JobOpeningSummary.from_model(job_opening)
        return cls(
            **summary.model_dump(),
            description=job_opening.description,
            preferred_skills=_sorted_skills(job_opening, RequirementType.PREFERRED),
            created_at=job_opening.created_at,
            closed_at=job_opening.closed_at,
        )
