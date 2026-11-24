"""Tunable settings of the profile analysis, read from the environment.

Each getter reads the environment on every call, without caching, so tests
can use ``monkeypatch``. An empty or missing variable means the default. A value that is not an integer or is out
of range raises ``RuntimeError`` (same contract as ``get_verify_timeout_seconds``).
"""

import os

DEFAULT_ANALYSIS_MAX_REPOSITORIES = 10
DEFAULT_EVIDENCE_STRONG_MIN_REPOSITORIES = 2
DEFAULT_EVIDENCE_RECENT_ACTIVITY_MONTHS = 12
DEFAULT_EVIDENCE_LANGUAGE_MIN_SHARE = 10
DEFAULT_GITHUB_RATE_LIMIT_RESERVE = 1000


def _read_int(name: str, default: int, minimum: int, maximum: int | None = None) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    if maximum is None:
        error = f"{name} must be an integer >= {minimum}"
    else:
        error = f"{name} must be an integer between {minimum} and {maximum}"
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(error) from None
    if value < minimum or (maximum is not None and value > maximum):
        raise RuntimeError(error)
    return value


def get_analysis_max_repositories() -> int:
    """Maximum repositories analysed per profile (spec 003 §7.1)."""
    return _read_int("ANALYSIS_MAX_REPOSITORIES", DEFAULT_ANALYSIS_MAX_REPOSITORIES, 1)


def get_evidence_strong_min_repositories() -> int:
    """Repositories needed for strong evidence of a skill (spec 003 §9)."""
    return _read_int(
        "EVIDENCE_STRONG_MIN_REPOSITORIES",
        DEFAULT_EVIDENCE_STRONG_MIN_REPOSITORIES,
        1,
    )


def get_evidence_recent_activity_months() -> int:
    """Months that count as recent activity (spec 003 §9)."""
    return _read_int(
        "EVIDENCE_RECENT_ACTIVITY_MONTHS",
        DEFAULT_EVIDENCE_RECENT_ACTIVITY_MONTHS,
        1,
    )


def get_evidence_language_min_share() -> int:
    """Minimum percentage of a language to count as evidence (spec 003 §7.2)."""
    return _read_int(
        "EVIDENCE_LANGUAGE_MIN_SHARE", DEFAULT_EVIDENCE_LANGUAGE_MIN_SHARE, 1, 100
    )


def get_github_rate_limit_reserve() -> int:
    """GitHub requests kept in reserve before stopping (spec 003 §6.5)."""
    return _read_int("GITHUB_RATE_LIMIT_RESERVE", DEFAULT_GITHUB_RATE_LIMIT_RESERVE, 0)


def validate_analysis_settings() -> None:
    """Read every setting once so an invalid value fails at startup with
    ``RuntimeError``. The getters still read the environment on each use."""
    get_analysis_max_repositories()
    get_evidence_strong_min_repositories()
    get_evidence_recent_activity_months()
    get_evidence_language_min_share()
    get_github_rate_limit_reserve()
