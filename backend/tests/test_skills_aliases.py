"""T-BE-00.06: catalog aliases match the three forms of spec 003 §7.3."""

import re

import pytest

from app.seed.loader import load_catalog

COMPOSE_NAMES = {
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
}
# A dotfile alias needs an inner separator (".gitlab-ci.yml"): ".something" alone
# is read as a misspelt extension like ".csproj", so ".dockerignore" would fail.
TOKEN = re.compile(
    r"^(@[a-z0-9._-]+/)?[a-z0-9][a-z0-9._#+-]*$|^\.[a-z0-9]+[._-][a-z0-9._-]+$"
)
EXTENSION = re.compile(r"^\*\.[a-z0-9]+(\.[a-z0-9]+)*$")
FOLDER = re.compile(r"^[a-z0-9._-]+(/[a-z0-9._-]+)*/$")
BARE_EXTENSION = re.compile(r"^\.[a-z0-9]+$")


def catalog_aliases() -> dict[str, list[str]]:
    return {skill.slug: list(skill.detection_aliases) for skill in load_catalog()}


def all_aliases() -> list[tuple[str, str]]:
    return [
        (slug, alias)
        for slug, aliases in catalog_aliases().items()
        for alias in aliases
    ]


def aliases_of(slug: str) -> list[str]:
    return catalog_aliases()[slug]


def is_valid_form(alias: str) -> bool:
    return bool(TOKEN.match(alias) or EXTENSION.match(alias) or FOLDER.match(alias))


# --- forms (spec 003 §7.3, CA-F1-02-03) -------------------------------------


def test_every_alias_has_one_of_the_three_forms():
    # spec 003 §7.3
    invalid = [
        (slug, alias) for slug, alias in all_aliases() if not is_valid_form(alias)
    ]
    assert invalid == []


def test_no_alias_is_a_bare_extension_without_asterisk():
    # spec 003 §7.3
    bare = [
        (slug, alias) for slug, alias in all_aliases() if BARE_EXTENSION.match(alias)
    ]
    assert bare == []


@pytest.mark.parametrize(
    "alias",
    [
        ".csproj",
        ".github/workflows",
        "@azure",
        "Docker",
        " docker",
        "a/b",
        "*",
        "foo*",
        "*.",
        "*csproj",
    ],
)
def test_form_checker_rejects_invalid_shapes(alias):
    # spec 003 §7.3 (guards the helper itself)
    assert not is_valid_form(alias)


@pytest.mark.parametrize(
    "alias",
    [
        "fastapi",
        "dockerfile",
        "*.csproj",
        ".github/workflows/",
        "src/",
        ".gitlab-ci.yml",
        "c#",
        "@angular/core",
    ],
)
def test_form_checker_accepts_valid_shapes(alias):
    # spec 003 §7.3
    assert is_valid_form(alias)


# --- concrete changes (spec 003 §7.3) ---------------------------------------


def test_dotnet_skill_uses_csproj_glob():
    # spec 003 §7.3
    aliases = aliases_of("csharp")
    assert "*.csproj" in aliases
    assert ".csproj" not in aliases


def test_github_actions_matches_the_workflows_folder():
    # spec 003 §7.3
    aliases = aliases_of("github-actions")
    assert ".github/workflows/" in aliases
    assert ".github/workflows" not in aliases


def test_gitlab_ci_remains_a_skill():
    # spec 003 §7.3
    assert "gitlab-ci" in catalog_aliases()


def test_docker_recognises_dockerfile_and_the_four_compose_names():
    # spec 003 §7.3
    aliases = set(aliases_of("docker"))
    assert "dockerfile" in aliases
    assert COMPOSE_NAMES <= aliases


def test_postgresql_recognises_the_postgres_image():
    # spec 003 §7.3
    assert "postgres" in aliases_of("postgresql")


def test_mongodb_recognises_the_mongo_image():
    # spec 003 §7.3
    assert "mongo" in aliases_of("mongodb")


def test_google_cloud_recognises_google_cloud_storage():
    # spec 003 §7.3
    assert "google-cloud-storage" in aliases_of("gcp")


# --- demo (CA-F1-02-11) -----------------------------------------------------


def test_demo_skills_match_package_image_and_compose_file():
    # spec 003 CA-F1-02-11
    assert "fastapi" in aliases_of("fastapi")
    assert "postgres" in aliases_of("postgresql")
    docker = set(aliases_of("docker"))
    assert {"dockerfile", "docker-compose.yml"} <= docker
