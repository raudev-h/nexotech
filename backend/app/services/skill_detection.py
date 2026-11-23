"""Pure selection and detection functions, no network or database (spec 003 §7.5)."""

import json
import re
import tomllib
from collections.abc import Sequence
from typing import Any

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
