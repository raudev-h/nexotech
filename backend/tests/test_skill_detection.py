"""Pure skill-detection logic (plan 003 P-02, spec 003 §7). No network, no database."""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.ports import RepositoryInfo
from app.services.skill_detection import select_repositories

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
