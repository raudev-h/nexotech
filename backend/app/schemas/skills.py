"""Skill catalog: public output and the seed file format (RF-B-02)."""

import uuid
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    RootModel,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.models.enums import PreferredLanguage, SkillCategory

# Same rule as the ck_skills_slug_format CHECK and the skills.slug column.
SLUG_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
SLUG_MAX_LENGTH = 60
MIN_LEARNING_RESOURCES = 1
MAX_LEARNING_RESOURCES = 3


class SkillRef(BaseModel):
    """A skill inside another resource (e.g. a job opening requirement)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str


class SkillOut(SkillRef):
    """Public catalog entry. Aliases and learning resources stay internal."""

    category: SkillCategory


def _require_https(url: HttpUrl) -> HttpUrl:
    if url.scheme != "https":
        raise PydanticCustomError("url_must_be_https", "The URL must use https")
    return url


def _require_lowercase(alias: str) -> str:
    if alias != alias.lower():
        raise PydanticCustomError("alias_not_lowercase", "Aliases must be lowercase")
    return alias


Alias = Annotated[
    str,
    Field(min_length=1, max_length=80, pattern=r"^\S+$"),
    AfterValidator(_require_lowercase),
]


class LearningResource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    url: Annotated[HttpUrl, AfterValidator(_require_https)]
    language: PreferredLanguage


class SkillSeed(BaseModel):
    """One entry of ``app/seed/skills.json``."""

    model_config = ConfigDict(extra="forbid")

    slug: str = Field(max_length=SLUG_MAX_LENGTH, pattern=SLUG_PATTERN)
    name: str = Field(min_length=1, max_length=60)
    category: SkillCategory
    detection_aliases: list[Alias]
    learning_resources: list[LearningResource] = Field(
        min_length=MIN_LEARNING_RESOURCES, max_length=MAX_LEARNING_RESOURCES
    )

    @model_validator(mode="after")
    def _aliases_are_unique(self) -> Self:
        if len(set(self.detection_aliases)) != len(self.detection_aliases):
            raise PydanticCustomError(
                "duplicate_alias", "An alias is repeated in {slug}", {"slug": self.slug}
            )
        return self

    def learning_resources_json(self) -> list[dict[str, str]]:
        return [
            resource.model_dump(mode="json") for resource in self.learning_resources
        ]


class SkillCatalogSeed(RootModel[list[SkillSeed]]):
    """The whole seed file: slugs, names and aliases are unique catalog-wide."""

    @model_validator(mode="after")
    def _catalog_is_consistent(self) -> Self:
        seen: dict[str, set[str]] = {"slug": set(), "name": set(), "alias": set()}
        for skill in self.root:
            values = {
                "slug": [skill.slug],
                "name": [skill.name],
                "alias": skill.detection_aliases,
            }
            for kind, items in values.items():
                for item in items:
                    if item in seen[kind]:
                        raise PydanticCustomError(
                            f"duplicate_{kind}",
                            "Duplicate {kind} in the catalog: {value}",
                            {"kind": kind, "value": item},
                        )
                    seen[kind].add(item)
        return self
