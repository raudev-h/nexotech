"""Pure selection and detection functions, no network or database (spec 003 §7.5)."""

from collections.abc import Sequence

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
