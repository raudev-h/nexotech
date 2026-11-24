"""Pure selection and detection functions, no network or database (spec 003 §7.5)."""

import json
import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

from app.core.ports import RepositoryInfo, TreeEntry

# Spec 003 §7.2: closed set of file names, compared case-insensitively (§7.3).
FILES_TO_READ = frozenset(
    {
        "requirements.txt",
        "pyproject.toml",
        "package.json",
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
    }
)
# Spec 003 §7.2: files over 100 KB are skipped; 100 KB = 100 * 1024 bytes.
MAX_FILE_BYTES = 100 * 1024
# Spec 003 §7.2: at most 5 files per repository.
MAX_FILES_PER_REPOSITORY = 5


def select_repositories(
    listed: Sequence[RepositoryInfo],
    pinned: Sequence[RepositoryInfo],
    username: str,
    maximum: int,
) -> list[RepositoryInfo]:
    """Pick the repositories to analyse (spec 003 §7.1).

    Valid repositories are not forks, not archived and owned by ``username``
    (case-insensitive). Valid pinned ones come first in their order, then the
    listed ones by ``last_activity_at`` descending (ties by ``full_name``
    case-insensitive ascending). Repeated ``full_name`` (case-insensitive) keep
    their first valid appearance. At most ``maximum`` are returned.
    """
    owner = username.casefold()

    def is_valid(repository: RepositoryInfo) -> bool:
        return (
            not repository.is_fork
            and not repository.is_archived
            and repository.owner.casefold() == owner
        )

    # Two stable sorts: name ascending first, then date descending.
    listed_sorted = sorted(listed, key=lambda r: (r.full_name.casefold(), r.full_name))
    listed_sorted.sort(key=lambda r: r.last_activity_at, reverse=True)

    selected: list[RepositoryInfo] = []
    seen: set[str] = set()
    for repository in [*pinned, *listed_sorted]:
        key = repository.full_name.casefold()
        if not is_valid(repository) or key in seen:
            continue
        seen.add(key)
        selected.append(repository)
        if len(selected) >= maximum:
            break
    return selected


def select_files_to_read(tree: Sequence[TreeEntry]) -> list[str]:
    """Pick the files to read from a repository tree (spec 003 §7.2).

    Only files whose name is in the closed set (case-insensitive), at the root
    or in a first-level folder, with a known size of at most ``MAX_FILE_BYTES``.
    Root files come first, then the rest, each group sorted by path. At most
    ``MAX_FILES_PER_REPOSITORY`` paths are returned.
    """
    candidates = [
        entry.path
        for entry in tree
        if entry.is_file
        and entry.path.count("/") <= 1
        and entry.path.rsplit("/", 1)[-1].casefold() in FILES_TO_READ
        and entry.size_bytes is not None
        and entry.size_bytes <= MAX_FILE_BYTES
    ]
    candidates.sort(key=lambda path: ("/" in path, path.casefold(), path))
    return candidates[:MAX_FILES_PER_REPOSITORY]


# Spec 003 §7.3: the package name ends at the first of these or at whitespace.
_PACKAGE_END = re.compile(r"[\[<>=!~;@\s]")
_INLINE_COMMENT = re.compile(r"\s#.*")
_PACKAGE_JSON_SECTIONS = ("dependencies", "devDependencies", "peerDependencies")


def _strip_bom(text: str) -> str:
    return text.removeprefix("\ufeff")


def normalize_package(raw: str) -> str:
    """Reduce a dependency specifier to its package name (spec 003 §7.3).

    Cuts at the first ``[ < > = ! ~ ; @`` (except a leading ``@`` of a scoped
    package) or whitespace, then ``_`` becomes ``-`` and the name is lowercased.
    """
    text = raw.strip()
    scope = "@" if text.startswith("@") else ""
    name = _PACKAGE_END.split(text[len(scope) :], maxsplit=1)[0]
    return (scope + name).lower().replace("_", "-")


def parse_requirements(text: str) -> set[str]:
    """Package names of a ``requirements.txt`` (spec 003 §7.3).

    Lines starting with ``-`` or ``#`` are ignored; each line is cut at its
    first ``#``.
    """
    packages: set[str] = set()
    for line in _strip_bom(text).splitlines():
        line = line.strip()
        if line.startswith(("-", "#")):
            continue
        name = normalize_package(line.split("#", 1)[0])
        if name:
            packages.add(name)
    return packages


def _names_from_list(value: Any) -> set[str] | None:
    """Names from a list of requirement strings; non-strings are ignored."""
    if not isinstance(value, list):
        return None
    names = {normalize_package(item) for item in value if isinstance(item, str)}
    names.discard("")
    return names


def _names_from_table(value: Any) -> set[str] | None:
    """Normalized keys of a table (Poetry dependencies)."""
    if not isinstance(value, dict):
        return None
    names = {normalize_package(key) for key in value}
    names.discard("")
    return names


def _pyproject_names(data: dict[str, Any]) -> set[str] | None:
    """Collect the names of every dependency section.

    A section that is absent adds nothing; one with an unexpected type makes
    the whole file not interpretable (``None``).
    """
    names: set[str] = set()

    def read_lists(container: Any) -> bool:
        if not isinstance(container, dict):
            return False
        for value in container.values():
            found = _names_from_list(value)
            if found is None:
                return False
            names.update(found)
        return True

    def read_table(container: dict[str, Any], key: str) -> bool:
        if key not in container:
            return True
        found = _names_from_table(container[key])
        if found is None:
            return False
        names.update(found)
        return True

    project = data.get("project", {})
    tool = data.get("tool", {})
    if not isinstance(project, dict) or not isinstance(tool, dict):
        return None
    poetry = tool.get("poetry", {})
    if not isinstance(poetry, dict):
        return None

    if "dependencies" in project:
        found = _names_from_list(project["dependencies"])
        if found is None:
            return None
        names.update(found)
    if "optional-dependencies" in project and not read_lists(
        project["optional-dependencies"]
    ):
        return None
    if "dependency-groups" in data and not read_lists(data["dependency-groups"]):
        return None
    if not read_table(poetry, "dependencies") or not read_table(
        poetry, "dev-dependencies"
    ):
        return None
    groups = poetry.get("group", {})
    if not isinstance(groups, dict):
        return None
    for group in groups.values():
        if not isinstance(group, dict) or not read_table(group, "dependencies"):
            return None
    return names


def parse_pyproject(text: str) -> set[str] | None:
    """Package names of a ``pyproject.toml`` (spec 003 §7.2, §7.3).

    Reads ``[project]`` dependencies and optional-dependencies,
    ``[dependency-groups]`` (strings only) and the Poetry dependency tables.
    Returns ``None`` when the file cannot be interpreted.
    """
    try:
        data = tomllib.loads(_strip_bom(text))
        return _pyproject_names(data)
    except (ValueError, RecursionError):  # TOMLDecodeError is a ValueError
        return None


def parse_package_json(text: str) -> set[str] | None:
    """Dependency names of a ``package.json`` (spec 003 §7.2).

    Reads the keys of ``dependencies``, ``devDependencies`` and
    ``peerDependencies``. Returns ``None`` when the file cannot be interpreted.
    """
    try:
        data = json.loads(_strip_bom(text))
    except (ValueError, RecursionError):  # JSONDecodeError is a ValueError
        return None
    if not isinstance(data, dict):
        return None
    names: set[str] = set()
    for section in _PACKAGE_JSON_SECTIONS:
        if section not in data:
            continue
        if not isinstance(data[section], dict):
            return None
        names.update(key.strip().lower() for key in data[section])
    names.discard("")
    return names


def parse_compose_images(text: str) -> set[str]:
    """Image names of a compose file, line by line (spec 003 §7.3).

    Only lines that start with ``image:`` count. Quotes are removed, images
    with ``$`` are skipped and the name is what follows the last ``/`` and
    precedes ``:`` or ``@``.
    """
    images: set[str] = set()
    for line in _strip_bom(text).splitlines():
        line = _INLINE_COMMENT.sub("", line.strip())
        if not line.startswith("image:"):
            continue
        value = line.removeprefix("image:").strip().strip("\"'")
        if "$" in value:
            continue
        name = re.split(r"[:@]", value.rsplit("/", 1)[-1], maxsplit=1)[0]
        if name:
            images.add(name.lower())
    return images


# Column sizes of ``skill_evidence``; they must match ``models/skill_evidence.py``.
MAX_FULL_NAME_LENGTH = 255
MAX_REPOSITORY_URL_LENGTH = 500
MAX_FILE_PATH_LENGTH = 500
MAX_EVIDENCE_URL_LENGTH = 1000

# Spec 003 §7.3: the only second-level folder whose files are looked at.
_WORKFLOWS_FOLDER = ".github/workflows/"
# Spec 003 §7.2: GitHub reports Docker as a language, but Docker is detected by file.
_IGNORED_LANGUAGES = frozenset({"dockerfile"})


@dataclass(frozen=True)
class CatalogSkill:
    """A catalog skill with its aliases (spec 003 §7.3)."""

    slug: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class RepositoryContent:
    """Everything read from one repository, input of ``detect_skills``.

    ``languages`` maps the language name to its percentage; ``files`` maps the
    path of each file read to its text.
    """

    repository: RepositoryInfo
    languages: Mapping[str, float]
    tree: tuple[TreeEntry, ...]
    files: Mapping[str, str]


@dataclass(frozen=True)
class DetectedEvidence:
    """One piece of proof of a skill in a repository (spec 003 §7.4)."""

    skill_slug: str
    repository_full_name: str
    repository_url: str
    file_path: str | None
    evidence_url: str
    last_activity_at: datetime


def _is_searchable_depth(folded_path: str) -> bool:
    """Whether a case-folded path is at the root, one level deep or in workflows."""
    slashes = folded_path.count("/")
    if slashes <= 1:
        return True
    return slashes == 2 and folded_path.startswith(_WORKFLOWS_FOLDER)


def _folded_path_matches(folded_path: str, pattern: str) -> bool:
    """Match a case-folded path against a case-folded alias (depth not checked)."""
    if pattern.endswith("/"):
        return folded_path.startswith(pattern)
    name = folded_path.rsplit("/", 1)[-1]
    if pattern.startswith("*."):
        return name.endswith(pattern[1:])
    return name == pattern


def path_matches_alias(path: str, alias: str) -> bool:
    """Whether a tree path matches a catalog alias (spec 003 §7.3).

    ``nombre`` matches the file name, ``*.ext`` the extension and ``carpeta/``
    any file under that folder from the root, all case-insensitive. Only paths
    at the root or one level deep count, plus ``.github/workflows/``.
    """
    folded = path.casefold()
    if not _is_searchable_depth(folded):
        return False
    return _folded_path_matches(folded, alias.casefold())


def _tokens_of_file(path: str, text: str) -> set[str]:
    """Package or image names of a file read; empty if not interpretable."""
    name = path.rsplit("/", 1)[-1].casefold()
    if name not in FILES_TO_READ:
        return set()
    if name == "requirements.txt":
        return parse_requirements(text)
    if name == "pyproject.toml":
        return parse_pyproject(text) or set()
    if name == "package.json":
        return parse_package_json(text) or set()
    return parse_compose_images(text)


def _file_url(repository: RepositoryInfo, path: str) -> str:
    branch = "/".join(
        quote(part, safe="") for part in repository.default_branch.split("/")
    )
    file = "/".join(quote(part, safe="") for part in path.split("/"))
    return f"{repository.url}/blob/{branch}/{file}"


def _add_evidence(
    repository: RepositoryInfo,
    slug: str,
    file_path: str | None,
    found: set[tuple[str, str, str | None]],
    evidences: list[DetectedEvidence],
) -> None:
    """Append one evidence unless duplicated or not fitting its columns."""
    key = (slug, repository.full_name, file_path)
    if key in found:
        return
    if file_path is None:
        url = repository.url
    elif len(file_path) > MAX_FILE_PATH_LENGTH:
        return
    else:
        url = _file_url(repository, file_path)
    if len(url) > MAX_EVIDENCE_URL_LENGTH:
        return
    found.add(key)
    evidences.append(
        DetectedEvidence(
            skill_slug=slug,
            repository_full_name=repository.full_name,
            repository_url=repository.url,
            file_path=file_path,
            evidence_url=url,
            last_activity_at=repository.last_activity_at,
        )
    )


def detect_skills(
    repositories: Sequence[RepositoryContent],
    catalog: Sequence[CatalogSkill],
    language_min_share: float,
) -> list[DetectedEvidence]:
    """Detect skills from languages, tree paths and file contents (spec 003 §7.2-§7.5).

    Matches are exact, never substrings. Evidence is unique per
    (skill, repository, file) and one that does not fit its column is skipped.
    The result is sorted by skill, repository and path (no path first).
    """
    found: set[tuple[str, str, str | None]] = set()
    evidences: list[DetectedEvidence] = []

    for content in repositories:
        repository = content.repository
        if (
            len(repository.full_name) > MAX_FULL_NAME_LENGTH
            or len(repository.url) > MAX_REPOSITORY_URL_LENGTH
        ):
            continue

        languages = {
            name.casefold()
            for name, share in content.languages.items()
            if share >= language_min_share and name.casefold() not in _IGNORED_LANGUAGES
        }
        tokens_by_file = {
            path: _tokens_of_file(path, text) for path, text in content.files.items()
        }
        candidates = [
            (folded, entry.path)
            for entry in content.tree
            if entry.is_file and _is_searchable_depth(folded := entry.path.casefold())
        ]

        for skill in catalog:
            for alias in skill.aliases:
                folded = alias.casefold()
                if folded in languages:
                    _add_evidence(repository, skill.slug, None, found, evidences)
                for folded_path, path in candidates:
                    if _folded_path_matches(folded_path, folded):
                        _add_evidence(repository, skill.slug, path, found, evidences)
                for path, tokens in tokens_by_file.items():
                    if folded in tokens:
                        _add_evidence(repository, skill.slug, path, found, evidences)

    evidences.sort(
        key=lambda e: (
            e.skill_slug,
            e.repository_full_name,
            e.file_path is not None,
            e.file_path or "",
        )
    )
    return evidences
