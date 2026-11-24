"""T-BE-07.01: limiter of the ownership checks (spec 003 §8.2; plan P-10).

Pure logic, no HTTP and no database. CA-F1-06-06.
"""

from datetime import UTC, datetime, timedelta

from app.core import rate_limit
from app.core.exceptions import TooManyOwnershipChecksException
from app.core.rate_limit import LoginRateLimiter, login_rate_limiter

NOW = datetime(2031, 5, 1, 12, 0, tzinfo=UTC)
KEY = ("0b0d6b7e-0000-4000-8000-000000000001", "ownership")
TEN_MINUTES = timedelta(minutes=10)


def limiter() -> LoginRateLimiter:
    return rate_limit.get_ownership_rate_limiter()


def test_ownership_limiter_is_its_own_login_rate_limiter_instance():
    # plan P-10: a second instance, the login one is untouched
    assert isinstance(limiter(), LoginRateLimiter)
    assert limiter() is not login_rate_limiter
    assert limiter() is rate_limit.get_ownership_rate_limiter()  # same each time


def test_ownership_limiter_allows_5_checks_in_10_minutes_and_blocks_for_10():
    # spec 003 §8.2 / CA-F1-06-06: 5 in 10 min, 10-min block
    assert limiter().max_failures == 5
    assert limiter().window == TEN_MINUTES
    assert limiter().block_duration == TEN_MINUTES
    assert rate_limit.OWNERSHIP_BLOCK_DURATION == TEN_MINUTES


def test_the_sixth_check_is_refused_and_the_first_five_are_not():
    # spec 003 §8.2 · CA-F1-06-06
    results = [limiter().acquire_attempt(KEY, NOW) for _ in range(6)]
    assert results == [True, True, True, True, True, False]


def test_the_block_lasts_exactly_ten_minutes():
    for _ in range(5):
        limiter().acquire_attempt(KEY, NOW)
    assert limiter().is_blocked(KEY, NOW + TEN_MINUTES - timedelta(seconds=1))
    assert not limiter().is_blocked(KEY, NOW + TEN_MINUTES)
    assert limiter().acquire_attempt(KEY, NOW + TEN_MINUTES)


def test_checks_older_than_the_window_do_not_count():
    for minute in range(4):
        limiter().acquire_attempt(KEY, NOW + timedelta(minutes=minute))
    # the first four are 10+ minutes old for this one
    assert limiter().acquire_attempt(KEY, NOW + timedelta(minutes=14))
    assert not limiter().is_blocked(KEY, NOW + timedelta(minutes=14))


def test_keys_are_independent_between_applications_and_from_the_login_key():
    other = ("0b0d6b7e-0000-4000-8000-000000000002", "ownership")
    for _ in range(5):
        limiter().acquire_attempt(KEY, NOW)
    assert limiter().is_blocked(KEY, NOW)
    assert not limiter().is_blocked(other, NOW)
    assert not login_rate_limiter.is_blocked(KEY, NOW)


def test_the_message_of_the_exception_cites_the_block_constant():
    # T-BE-00.03 review: the "10 minutes" of the text comes from the constant
    minutes = int(rate_limit.OWNERSHIP_BLOCK_DURATION.total_seconds() // 60)
    exception = TooManyOwnershipChecksException()
    assert exception.status_code == 429
    assert exception.code == "too_many_ownership_checks"
    assert f"{minutes} minutes" in exception.message
