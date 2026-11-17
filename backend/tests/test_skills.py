"""Phase 1: skill catalog, seed and GET /v1/skills (RF-B-02)."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.models.enums import SkillCategory
from app.repositories import skills as skills_repository
from app.schemas.skills import LearningResource, SkillCatalogSeed, SkillSeed
from app.seed.loader import load_catalog, seed_catalog

DEMO_SKILLS = {
    "python", "fastapi", "postgresql", "docker", "sqlalchemy", "git", "gitlab-ci",
    "github-actions", "javascript", "typescript", "react", "nodejs", "redis", "linux",
}  # fmt: skip


def skill_seed(**overrides) -> dict:
    data = {
        "slug": "fastapi",
        "name": "FastAPI",
        "category": "framework",
        "detection_aliases": ["fastapi"],
        "learning_resources": [
            {"title": "Docs", "url": "https://fastapi.tiangolo.com/", "language": "en"}
        ],
    }
    return data | overrides


def error_types(error: ValidationError) -> set[str]:
    return {item["type"] for item in error.errors()}


# --- T-BE-01.01 · schemas -----------------------------------------------------


def test_valid_seed_entry():
    assert SkillSeed.model_validate(skill_seed()).slug == "fastapi"


@pytest.mark.parametrize("alias", ["FastAPI", "fast api", ""])
def test_ca_b_02_04_alias_must_be_lowercase_without_spaces(alias):
    with pytest.raises(ValidationError):
        SkillSeed.model_validate(skill_seed(detection_aliases=[alias]))


def test_ca_b_02_04_alias_cannot_repeat_inside_a_skill():
    with pytest.raises(ValidationError) as error:
        SkillSeed.model_validate(skill_seed(detection_aliases=["fastapi", "fastapi"]))
    assert "duplicate_alias" in error_types(error.value)


def test_ca_b_02_04_alias_belongs_to_a_single_skill():
    other = skill_seed(slug="starlette", name="Starlette")
    with pytest.raises(ValidationError) as error:
        SkillCatalogSeed.model_validate([skill_seed(), other])
    assert "duplicate_alias" in error_types(error.value)


@pytest.mark.parametrize("count", [0, 4])
def test_ca_b_02_05_one_to_three_learning_resources(count):
    resource = {"title": "Docs", "url": "https://example.com/", "language": "en"}
    with pytest.raises(ValidationError):
        SkillSeed.model_validate(skill_seed(learning_resources=[resource] * count))


def test_ca_b_02_05_learning_resource_url_must_be_https():
    with pytest.raises(ValidationError) as error:
        LearningResource(title="Docs", url="http://example.com/", language="en")
    assert "url_must_be_https" in error_types(error.value)


def test_learning_resource_language_is_es_or_en():
    with pytest.raises(ValidationError):
        LearningResource(title="Docs", url="https://example.com/", language="fr")


# --- T-BE-01.02 / 01.03 · skills.json -----------------------------------------


def test_ca_b_02_06_catalog_has_30_skills_and_every_demo_skill():
    catalog = load_catalog()
    slugs = {skill.slug for skill in catalog}
    assert len(catalog) >= 30
    assert DEMO_SKILLS <= slugs


def test_ca_b_02_03_catalog_covers_every_category():
    assert {skill.category for skill in load_catalog()} == set(SkillCategory)


# --- T-BE-01.04 / 01.05 · repository and seed ---------------------------------


async def test_ca_api_01_seed_twice_does_not_duplicate(db_session):
    catalog = load_catalog()
    await seed_catalog(db_session, catalog)
    first_count = await skills_repository.count(db_session)
    await seed_catalog(db_session, catalog)
    assert await skills_repository.count(db_session) == first_count == len(catalog)


async def test_ca_b_02_07_seed_updates_and_never_deletes(db_session):
    await seed_catalog(db_session, [SkillSeed.model_validate(skill_seed())])
    await seed_catalog(db_session, [SkillSeed.model_validate(skill_seed(name="Fast"))])
    other = SkillSeed.model_validate(
        skill_seed(slug="flask", name="Flask", detection_aliases=["flask"])
    )
    await seed_catalog(db_session, [other])
    skills = await skills_repository.get_by_slugs(db_session, ["fastapi", "flask"])
    assert skills["fastapi"].name == "Fast"
    assert set(skills) == {"fastapi", "flask"}


async def test_invalid_catalog_file_writes_nothing(db_session, tmp_path: Path):
    path = tmp_path / "skills.json"
    path.write_text(json.dumps([skill_seed(detection_aliases=["Bad Alias"])]))
    with pytest.raises(ValidationError):
        catalog = load_catalog(path)
        await seed_catalog(db_session, catalog)
    assert await skills_repository.count(db_session) == 0


# --- T-BE-01.06 · GET /v1/skills ----------------------------------------------


async def test_ca_api_03_catalog_without_aliases_or_resources(client, db_session):
    await seed_catalog(db_session, load_catalog())
    response = await client.get("/v1/skills")
    assert response.status_code == 200
    skills = response.json()
    assert len(skills) == len(load_catalog())
    assert set(skills[0]) == {"id", "slug", "name", "category"}
    order = [(skill["category"], skill["name"].lower()) for skill in skills]
    assert order == sorted(order)


async def test_ca_b_02_01_catalog_is_read_only(client):
    for method in ("post", "put", "patch", "delete"):
        response = await client.request(method, "/v1/skills")
        assert response.status_code == 405
