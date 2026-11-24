"""Shapes shared by every endpoint (the error envelope and paginated lists)
and the text input rules reused by several resources."""

import re
from typing import Any

from pydantic import AfterValidator, BaseModel, Field
from pydantic_core import PydanticCustomError

NULL_CHARACTER_ERROR_TYPE = "null_character"
# Pydantic error type with its own API error code instead of the generic
# ``validation_error`` (see ``core/exceptions.py``). Defined here, not there,
# because ``core/exceptions.py`` already imports this module.
HTML_NOT_ALLOWED_ERROR_TYPE = "html_not_allowed"


def reject_null_character(value: str) -> str:
    """PostgreSQL cannot store U+0000 in text columns: reject it as input
    instead of letting the driver fail with a 500."""
    if "\x00" in value:
        raise PydanticCustomError(
            NULL_CHARACTER_ERROR_TYPE, "The null character is not allowed"
        )
    return value


NoNullCharacter = AfterValidator(reject_null_character)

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


def reject_html(value: str) -> str:
    if _HTML_TAG.search(value):
        raise PydanticCustomError(
            HTML_NOT_ALLOWED_ERROR_TYPE, "HTML tags are not allowed"
        )
    return value


def blank_to_none(value: str | None) -> str | None:
    return value or None


class ErrorResponse(BaseModel):
    """Body of every error response (RNF-BE-22).

    ``code`` is a stable English identifier the frontend translates;
    ``message`` is a developer hint and is never shown to users.
    ``fields`` maps an input field to codes (not texts) describing what failed.
    """

    code: str = Field(examples=["validation_error"])
    message: str
    fields: dict[str, list[str]] | None = None


class Page[T](BaseModel):
    """One page of a list (RNF-BE-13: never more than 50 items)."""

    items: list[T]
    total: int
    page: int
    page_size: int


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI ``responses`` entries documenting ``ErrorResponse`` bodies."""
    return {status_code: {"model": ErrorResponse} for status_code in status_codes}


def name_sort_key(item: Any) -> str:
    """Sort key for skills listed by name, ignoring case (001 and 002 agree)."""
    return str(item.name).lower()
