"""Pure selection and detection functions, no network or database (spec 003 §7.5)."""

from collections.abc import Sequence

from app.core.ports import RepositoryInfo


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
