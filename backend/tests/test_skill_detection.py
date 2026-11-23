"""Pure skill-detection logic (plan 003 P-02, spec 003 §7). No network, no database."""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.ports import RepositoryInfo, TreeEntry
from app.services.skill_detection import select_files_to_read, select_repositories

BASE = datetime(2025, 6, 1, 12, 0, tzinfo=UTC)


def repo(
    name,
    *,
    owner="ana",
    days=0,
    fork=False,
    archived=False,
    full_name=None,
):
    """Build a RepositoryInfo; ``days`` is how many days before BASE the last push was."""
    full = full_name or f"{owner}/{name}"
    return RepositoryInfo(
        full_name=full,
        url=f"https://github.com/{full}",
        default_branch="main",
        last_activity_at=BASE - timedelta(days=days),
        is_fork=fork,
        is_archived=archived,
        owner=owner,
    )


def names(result):
    return [r.full_name for r in result]


# --- Validity filters: spec 003 §7.1, §3 ---


def test_select_repositories_drops_forks_from_listed():
    # CA-F1-01-03, spec 003 §7.1
    result = select_repositories([repo("a"), repo("b", fork=True)], [], "ana", 10)
    assert names(result) == ["ana/a"]


def test_select_repositories_drops_archived_from_listed():
    # CA-F1-01-03, spec 003 §7.1
    result = select_repositories([repo("a"), repo("b", archived=True)], [], "ana", 10)
    assert names(result) == ["ana/a"]


def test_select_repositories_drops_foreign_owner_from_listed():
    # spec 003 §3, §7.1 (organization repos out)
    result = select_repositories([repo("a"), repo("b", owner="acme")], [], "ana", 10)
    assert names(result) == ["ana/a"]


def test_select_repositories_drops_foreign_pinned():
    # CA-F1-02-10, spec 003 §7.1 (pinned repos of others do not count)
    result = select_repositories([repo("a")], [repo("x", owner="other")], "ana", 10)
    assert names(result) == ["ana/a"]


def test_select_repositories_drops_pinned_fork():
    # spec 003 §7.1 (pinned: same conditions)
    result = select_repositories([], [repo("a", fork=True), repo("b")], "ana", 10)
    assert names(result) == ["ana/b"]


def test_select_repositories_drops_pinned_archived():
    # spec 003 §7.1
    result = select_repositories([], [repo("a", archived=True), repo("b")], "ana", 10)
    assert names(result) == ["ana/b"]


@pytest.mark.parametrize("owner", ["Ana", "ANA", "aNa"])
def test_select_repositories_owner_comparison_ignores_case_in_listed(owner):
    # spec 003 §7.1 (GitHub logins are case-insensitive)
    r = repo("a", owner=owner)
    assert select_repositories([r], [], "ana", 10) == [r]


@pytest.mark.parametrize("username", ["Ana", "ANA"])
def test_select_repositories_username_case_is_ignored(username):
    # spec 003 §7.1
    r = repo("a", owner="ana")
    assert select_repositories([r], [], username, 10) == [r]


def test_select_repositories_owner_comparison_ignores_case_in_pinned():
    # spec 003 §7.1
    r = repo("a", owner="ANA")
    assert select_repositories([], [r], "ana", 10) == [r]


def test_select_repositories_owner_that_only_contains_username_is_foreign():
    # spec 003 §7.1: exact match, never substring
    result = select_repositories(
        [repo("a", owner="ana2"), repo("b", owner="an")], [], "ana", 10
    )
    assert result == []


# --- Ordering: spec 003 §7.1 ---


def test_select_repositories_orders_listed_by_last_activity_desc():
    # spec 003 §7.1
    listed = [repo("old", days=30), repo("new", days=1), repo("mid", days=10)]
    assert names(select_repositories(listed, [], "ana", 10)) == [
        "ana/new",
        "ana/mid",
        "ana/old",
    ]


def test_select_repositories_breaks_date_tie_by_full_name():
    # spec 003 §7.1, H-29
    listed = [repo("c", days=5), repo("a", days=5), repo("b", days=5)]
    assert names(select_repositories(listed, [], "ana", 10)) == [
        "ana/a",
        "ana/b",
        "ana/c",
    ]


def test_select_repositories_date_tie_break_ignores_case():
    # spec 003 §7.1: identity is case-insensitive, so is the tie-break
    listed = [
        repo("Zeta", days=5, full_name="ana/Zeta"),
        repo("alpha", days=5, full_name="ana/alpha"),
    ]
    assert names(select_repositories(listed, [], "ana", 10)) == [
        "ana/alpha",
        "ana/Zeta",
    ]


def test_select_repositories_tie_break_does_not_override_newer_date():
    # spec 003 §7.1: the date wins over the name
    listed = [repo("a", days=5), repo("z", days=1)]
    assert names(select_repositories(listed, [], "ana", 10)) == ["ana/z", "ana/a"]


def test_select_repositories_pinned_come_first_in_their_own_order():
    # CA-F1-02-10, spec 003 §7.1
    pinned = [repo("z", days=50), repo("m", days=40), repo("a", days=60)]
    listed = [repo("new", days=0)]
    assert names(select_repositories(listed, pinned, "ana", 10)) == [
        "ana/z",
        "ana/m",
        "ana/a",
        "ana/new",
    ]


def test_select_repositories_pinned_precede_more_recent_listed():
    # spec 003 §7.1
    result = select_repositories(
        [repo("fresh", days=0)], [repo("old", days=900)], "ana", 10
    )
    assert names(result) == ["ana/old", "ana/fresh"]


def test_select_repositories_invalid_pinned_do_not_break_pinned_order():
    # spec 003 §7.1
    pinned = [repo("b"), repo("x", fork=True), repo("a"), repo("y", owner="o")]
    assert names(select_repositories([], pinned, "ana", 10)) == ["ana/b", "ana/a"]


# --- Deduplication: spec 003 §7.1 (identity is full_name, case-insensitive) ---


def test_select_repositories_repo_pinned_and_listed_appears_once_in_pinned_slot():
    # spec 003 §7.1 ("sin repetir")
    listed = [repo("a", days=1), repo("b", days=2), repo("c", days=3)]
    pinned = [repo("c", days=3)]
    assert names(select_repositories(listed, pinned, "ana", 10)) == [
        "ana/c",
        "ana/a",
        "ana/b",
    ]


def test_select_repositories_dedup_ignores_case_of_full_name():
    # spec 003 §7.1: GitHub names are case-insensitive
    listed = [repo("a", days=1, full_name="Ana/Repo-A"), repo("b", days=2)]
    pinned = [repo("a", days=1, full_name="ana/repo-a")]
    result = select_repositories(listed, pinned, "ana", 10)
    assert len(result) == 2
    assert result[0].full_name == "ana/repo-a"
    assert result[1].full_name == "ana/b"


def test_select_repositories_repeated_pinned_appears_once():
    # spec 003 §7.1
    pinned = [repo("a"), repo("b"), repo("a")]
    assert names(select_repositories([], pinned, "ana", 10)) == ["ana/a", "ana/b"]


def test_select_repositories_repeated_listed_appears_once():
    # spec 003 §7.1
    result = select_repositories([repo("a"), repo("a")], [], "ana", 10)
    assert names(result) == ["ana/a"]


def test_select_repositories_invalid_pinned_copy_does_not_hide_valid_listed():
    # spec 003 §7.1: an invalid pinned copy is discarded and must not "use up"
    # the name of the valid listed repo with the same full_name.
    pinned = [repo("a", archived=True)]
    listed = [repo("a")]
    result = select_repositories(listed, pinned, "ana", 10)
    assert names(result) == ["ana/a"]
    assert result[0] is listed[0]


# --- Maximum: spec 003 §7.1 ---


def test_select_repositories_caps_listed_at_maximum_keeping_most_recent():
    # CA-F1-01-03, spec 003 §7.1
    listed = [repo(f"r{i:02d}", days=i) for i in range(15)]
    result = select_repositories(listed, [], "ana", 10)
    assert names(result) == [f"ana/r{i:02d}" for i in range(10)]


def test_select_repositories_pinned_fill_first_then_listed_up_to_maximum():
    # CA-F1-02-10, spec 003 §7.1
    pinned = [repo(f"p{i}", days=100 + i) for i in range(6)]
    listed = [repo(f"l{i}", days=i) for i in range(20)]
    result = names(select_repositories(listed, pinned, "ana", 10))
    assert result == [f"ana/p{i}" for i in range(6)] + [f"ana/l{i}" for i in range(4)]


def test_select_repositories_six_valid_pinned_with_maximum_below_six_keeps_first_pinned():
    # spec 003 §7.1: the cap also applies to pinned; no listed repo fits
    pinned = [repo(f"p{i}", days=100 + i) for i in range(6)]
    listed = [repo("fresh", days=0)]
    result = names(select_repositories(listed, pinned, "ana", 4))
    assert result == ["ana/p0", "ana/p1", "ana/p2", "ana/p3"]


def test_select_repositories_maximum_one_with_only_invalid_pinned_falls_back_to_listed():
    # spec 003 §7.1
    result = select_repositories([repo("a")], [repo("p", fork=True)], "ana", 1)
    assert names(result) == ["ana/a"]


def test_select_repositories_fewer_valid_than_maximum_returns_those_there_are():
    # CA-F1-01-03, spec 003 §7.1
    listed = [
        repo("a"),
        repo("b", fork=True),
        repo("c", archived=True),
        repo("d", owner="o"),
    ]
    assert names(select_repositories(listed, [], "ana", 10)) == ["ana/a"]


def test_select_repositories_exactly_maximum_valid_returns_all():
    # spec 003 §7.1
    listed = [repo(f"r{i}", days=i) for i in range(3)]
    result = select_repositories(listed, [], "ana", 3)
    assert names(result) == ["ana/r0", "ana/r1", "ana/r2"]


# --- Empty inputs ---


def test_select_repositories_empty_listed_and_pinned_returns_empty_list():
    # CA-F1-01-03 (no analyzable repos), spec 003 §7.1
    assert select_repositories([], [], "ana", 10) == []


def test_select_repositories_empty_listed_returns_valid_pinned():
    # spec 003 §7.1
    assert names(select_repositories([], [repo("a"), repo("b")], "ana", 10)) == [
        "ana/a",
        "ana/b",
    ]


def test_select_repositories_all_invalid_returns_empty_list():
    # CA-F1-01-03: all forks/archived/foreign -> nothing to analyze
    listed = [repo("a", fork=True), repo("b", archived=True), repo("c", owner="o")]
    assert select_repositories(listed, listed, "ana", 10) == []


# --- Purity and determinism: spec 003 §7.5, RNF-BE-20 ---


def test_select_repositories_returns_a_list_and_keeps_the_same_objects():
    # spec 003 §7.5
    r = repo("a")
    result = select_repositories([r], [], "ana", 10)
    assert isinstance(result, list)
    assert result[0] is r


def test_select_repositories_accepts_tuples():
    # Sequence inputs, not only list
    result = select_repositories((repo("a"),), (repo("b"),), "ana", 10)
    assert names(result) == ["ana/b", "ana/a"]


def test_select_repositories_does_not_mutate_inputs():
    # spec 003 §7.5
    listed = [repo("b", days=2), repo("a", days=1), repo("f", fork=True)]
    pinned = [repo("p", fork=True), repo("q")]
    listed_before, pinned_before = list(listed), list(pinned)
    select_repositories(listed, pinned, "ana", 10)
    assert listed == listed_before
    assert pinned == pinned_before


def test_select_repositories_same_input_in_other_listed_order_gives_same_output():
    # RNF-BE-20, spec 003 §7.5
    listed = [
        repo("d", days=3),
        repo("a", days=5),
        repo("c", days=5),
        repo("b", days=5),
        repo("e", days=1),
        repo("x", days=2, fork=True),
    ]
    pinned = [repo("p2", days=90), repo("p1", days=80)]
    expected = select_repositories(listed, pinned, "ana", 6)
    for variant in (
        list(reversed(listed)),
        listed[2:] + listed[:2],
        sorted(listed, key=lambda r: r.url),
    ):
        assert select_repositories(variant, pinned, "ana", 6) == expected


# --- select_files_to_read: spec 003 §7.2 ---

MAX_FILE_BYTES = 100 * 1024  # spec 003 §7.2 says "100 KB"; read as 100 * 1024.


def blob(path, size=10):
    return TreeEntry(path=path, is_file=True, size_bytes=size)


def folder(path):
    return TreeEntry(path=path, is_file=False, size_bytes=None)


@pytest.mark.parametrize(
    "path",
    [
        "requirements.txt",
        "pyproject.toml",
        "package.json",
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
        "backend/requirements.txt",
        "backend/pyproject.toml",
        "web/package.json",
        "infra/docker-compose.yml",
        "infra/docker-compose.yaml",
        "infra/compose.yml",
        "infra/compose.yaml",
    ],
)
def test_select_files_to_read_accepts_known_names_in_root_and_first_level(path):
    # spec 003 §7.2 (closed list, root or first-level folder)
    assert select_files_to_read([blob(path)]) == [path]


@pytest.mark.parametrize(
    "path",
    [
        "README.md",
        "setup.py",
        "Pipfile",
        "requirements-dev.txt",
        "package-lock.json",
        "my-package.json",
        "pyproject.toml.bak",
        "Dockerfile",
        "docker-compose.override.yml",
        "compose.json",
        "backend/setup.cfg",
    ],
)
def test_select_files_to_read_ignores_other_names(path):
    # spec 003 §7.2 (closed list)
    assert select_files_to_read([blob(path)]) == []


@pytest.mark.parametrize(
    "path",
    [
        "a/b/package.json",
        "a/b/pyproject.toml",
        "a/b/c/requirements.txt",
        "backend/app/compose.yaml",
        ".github/workflows/docker-compose.yml",
    ],
)
def test_select_files_to_read_ignores_files_beyond_first_level(path):
    # CA-F1-02-05, spec 003 §7.2
    assert select_files_to_read([blob(path)]) == []


def test_select_files_to_read_ignores_folders_with_a_matching_name():
    # spec 003 §7.2 (only files)
    tree = [
        folder("package.json"),
        folder("backend/pyproject.toml"),
        folder("compose.yml"),
    ]
    assert select_files_to_read(tree) == []


def test_select_files_to_read_ignores_matching_name_that_is_a_folder_but_keeps_files():
    # spec 003 §7.2
    tree = [folder("backend"), folder("backend/package.json"), blob("package.json")]
    assert select_files_to_read(tree) == ["package.json"]


def test_select_files_to_read_keeps_file_of_exactly_100_kb():
    # CA-F1-02-07, spec 003 §7.2 (100 KB = 102400 bytes; only "more than" is dropped)
    assert select_files_to_read([blob("package.json", MAX_FILE_BYTES)]) == [
        "package.json"
    ]


def test_select_files_to_read_drops_file_one_byte_over_100_kb():
    # CA-F1-02-07, spec 003 §7.2
    assert select_files_to_read([blob("package.json", MAX_FILE_BYTES + 1)]) == []


def test_select_files_to_read_drops_much_larger_file():
    # CA-F1-02-07
    assert select_files_to_read([blob("package.json", 50 * 1024 * 1024)]) == []


def test_select_files_to_read_keeps_empty_file_of_size_zero():
    # spec 003 §7.2 (0 is a known size, not "no size"; falsy-value check)
    assert select_files_to_read([blob("package.json", 0)]) == ["package.json"]


def test_select_files_to_read_drops_file_without_size():
    # tasks T-BE-01.03 (size_bytes None is discarded)
    assert select_files_to_read([blob("package.json", None)]) == []


def test_select_files_to_read_oversized_files_do_not_use_up_the_five_slots():
    # CA-F1-02-06, CA-F1-02-07: the cap applies to files that survive the filters
    tree = [
        blob("package.json", MAX_FILE_BYTES + 1),
        blob("pyproject.toml", None),
        blob("requirements.txt"),
        blob("a/package.json"),
        blob("b/package.json"),
        blob("c/package.json"),
        blob("d/package.json"),
    ]
    assert select_files_to_read(tree) == [
        "requirements.txt",
        "a/package.json",
        "b/package.json",
        "c/package.json",
        "d/package.json",
    ]


def test_select_files_to_read_returns_at_most_five_root_first_then_alphabetical():
    # CA-F1-02-06, spec 003 §7.2
    tree = [
        blob("a/package.json"),
        blob("b/package.json"),
        blob("compose.yml"),
        blob("c/package.json"),
        blob("package.json"),
        blob("d/package.json"),
        blob("requirements.txt"),
    ]
    assert select_files_to_read(tree) == [
        "compose.yml",
        "package.json",
        "requirements.txt",
        "a/package.json",
        "b/package.json",
    ]


def test_select_files_to_read_root_files_beat_alphabetically_earlier_folder_files():
    # CA-F1-02-06 ("a/package.json" < "pyproject.toml" alphabetically, but root goes first)
    tree = [blob("a/package.json"), blob("pyproject.toml")]
    assert select_files_to_read(tree) == ["pyproject.toml", "a/package.json"]


def test_select_files_to_read_more_than_five_root_files_keeps_first_five_alphabetically():
    # CA-F1-02-06
    tree = [
        blob("requirements.txt"),
        blob("pyproject.toml"),
        blob("package.json"),
        blob("docker-compose.yml"),
        blob("docker-compose.yaml"),
        blob("compose.yml"),
        blob("compose.yaml"),
        blob("backend/package.json"),
    ]
    assert select_files_to_read(tree) == [
        "compose.yaml",
        "compose.yml",
        "docker-compose.yaml",
        "docker-compose.yml",
        "package.json",
    ]


def test_select_files_to_read_exactly_five_candidates_are_all_returned():
    # CA-F1-02-06 (boundary: 5 is allowed)
    tree = [blob(f"{d}/package.json") for d in "edcba"]
    assert select_files_to_read(tree) == [f"{d}/package.json" for d in "abcde"]


def test_select_files_to_read_orders_root_files_alphabetically():
    # spec 003 §7.2
    tree = [blob("requirements.txt"), blob("package.json"), blob("compose.yaml")]
    assert select_files_to_read(tree) == [
        "compose.yaml",
        "package.json",
        "requirements.txt",
    ]


def test_select_files_to_read_orders_folder_files_alphabetically_by_full_path():
    # spec 003 §7.2
    tree = [
        blob("web/package.json"),
        blob("backend/requirements.txt"),
        blob("backend/package.json"),
    ]
    assert select_files_to_read(tree) == [
        "backend/package.json",
        "backend/requirements.txt",
        "web/package.json",
    ]


def test_select_files_to_read_empty_tree_gives_empty_list():
    # spec 003 §7.2
    assert select_files_to_read([]) == []


def test_select_files_to_read_same_tree_in_other_order_gives_same_output():
    # RNF-BE-20, spec 003 §7.5
    tree = [
        blob("web/package.json"),
        blob("package.json"),
        blob("backend/pyproject.toml"),
        blob("backend/requirements.txt"),
        blob("compose.yml"),
        blob("a/compose.yaml"),
        blob("README.md"),
        folder("backend"),
        blob("x/y/package.json"),
        blob("big/package.json", MAX_FILE_BYTES + 1),
    ]
    expected = select_files_to_read(tree)
    assert len(expected) == 5
    for variant in (
        list(reversed(tree)),
        tree[3:] + tree[:3],
        sorted(tree, key=lambda e: e.path),
    ):
        assert select_files_to_read(variant) == expected


def test_select_files_to_read_does_not_mutate_the_tree():
    # spec 003 §7.5
    tree = [blob("b/package.json"), blob("package.json"), folder("a")]
    before = list(tree)
    select_files_to_read(tree)
    assert tree == before


@pytest.mark.parametrize(
    "path", ["Package.json", "REQUIREMENTS.TXT", "backend/PyProject.toml"]
)
def test_select_files_to_read_ignores_case_of_the_file_name(path):
    # spec 003 §7.3 (decision: case-insensitive)
    assert select_files_to_read([blob(path)]) == [path]


def test_select_files_to_read_orders_root_files_ignoring_case():
    # spec 003 §7.3 (decision: case-insensitive)
    tree = [blob("Package.json"), blob("compose.yml")]
    assert select_files_to_read(tree) == ["compose.yml", "Package.json"]


def test_select_files_to_read_orders_folder_files_ignoring_case():
    # spec 003 §7.3 (decision: case-insensitive)
    tree = [blob("Web/package.json"), blob("backend/package.json")]
    assert select_files_to_read(tree) == ["backend/package.json", "Web/package.json"]
