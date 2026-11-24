"""T-BE-01.01: data types the GitHub reader returns (plan 003 P-02, spec 003 §7.1, §7.2)."""

import dataclasses
from datetime import UTC, datetime

import pytest

from app.core import ports

WHEN = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


def _repo(**changes):
    fields = {
        "full_name": "octocat/hello",
        "url": "https://github.com/octocat/hello",
        "default_branch": "main",
        "last_activity_at": WHEN,
        "is_fork": False,
        "is_archived": False,
        "owner": "octocat",
    }
    fields.update(changes)
    return ports.RepositoryInfo(**fields)


def test_repository_info_is_built_with_the_spec_fields():
    # plan P-02, spec 003 §7.1
    repo = _repo()
    assert repo.full_name == "octocat/hello"
    assert repo.url == "https://github.com/octocat/hello"
    assert repo.default_branch == "main"
    assert repo.last_activity_at == WHEN
    assert repo.is_fork is False
    assert repo.is_archived is False
    assert repo.owner == "octocat"


def test_repository_info_is_a_frozen_dataclass():
    # plan P-02: same style as AccountCheck
    assert dataclasses.is_dataclass(ports.RepositoryInfo)
    with pytest.raises(dataclasses.FrozenInstanceError):
        _repo().is_fork = True


def test_repository_info_compares_and_hashes_by_value():
    # plan P-02, spec 003 §7.5 (determinism)
    assert _repo() == _repo()
    assert hash(_repo()) == hash(_repo())
    assert len({_repo(), _repo()}) == 1


@pytest.mark.parametrize(
    ("field", "other"),
    [
        ("full_name", "octocat/other"),
        ("url", "https://github.com/octocat/other"),
        ("default_branch", "develop"),
        ("last_activity_at", datetime(2026, 11, 2, 12, 0, tzinfo=UTC)),
        ("is_fork", True),
        ("is_archived", True),
        ("owner", "someone-else"),
    ],
)
def test_repository_info_differs_when_any_field_differs(field, other):
    # spec 003 §7.1: falsy/flag values must count in the comparison
    assert _repo() != _repo(**{field: other})


def test_tree_entry_is_built_with_the_spec_fields():
    # plan P-02, spec 003 §7.2
    entry = ports.TreeEntry(path="src/app.py", is_file=True, size_bytes=120)
    assert entry.path == "src/app.py"
    assert entry.is_file is True
    assert entry.size_bytes == 120


def test_tree_entry_accepts_no_size_for_directories():
    # spec 003 §7.2: directories have no size
    entry = ports.TreeEntry(path="src", is_file=False, size_bytes=None)
    assert entry.size_bytes is None


def test_tree_entry_keeps_a_zero_size_distinct_from_no_size():
    # edge case: 0 is falsy but is a real size (empty file)
    empty = ports.TreeEntry(path="a", is_file=True, size_bytes=0)
    assert empty.size_bytes == 0
    assert empty != ports.TreeEntry(path="a", is_file=True, size_bytes=None)


def test_tree_entry_is_a_frozen_dataclass():
    # plan P-02
    assert dataclasses.is_dataclass(ports.TreeEntry)
    entry = ports.TreeEntry(path="a", is_file=True, size_bytes=1)
    with pytest.raises(dataclasses.FrozenInstanceError):
        entry.path = "b"


def test_tree_entry_compares_and_hashes_by_value():
    # plan P-02, spec 003 §7.5
    a = ports.TreeEntry(path="a", is_file=True, size_bytes=1)
    b = ports.TreeEntry(path="a", is_file=True, size_bytes=1)
    assert a == b
    assert hash(a) == hash(b)
    assert len({a, b}) == 1


def test_language_shares_exists_and_is_usable_as_a_percentage_mapping():
    # plan P-02: alias of dict[str, float], percentage per language
    assert ports.LanguageShares == dict[str, float]
