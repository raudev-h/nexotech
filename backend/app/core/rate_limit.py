"""Failed-login limiter per (email, IP) (CA-B-01-07).

In memory and per process: with several instances the effective limit is
multiplied by the number of instances (plan §7.2, accepted for the MVP).

Every attempt counts as failed from the moment it starts and is forgotten
only when the password turns out to be right. Checking the block and
recording the attempt happen in one synchronous call, so concurrent requests
cannot all pass the check while the first ones are still hashing.
"""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

MAX_FAILED_ATTEMPTS = 5
FAILURE_WINDOW = timedelta(minutes=15)
BLOCK_DURATION = timedelta(minutes=15)
# Keys are pruned when the table grows past this size, so a flood of distinct
# emails cannot grow memory without bound.
PRUNE_THRESHOLD = 10_000

type LimiterKey = tuple[str, str]


@dataclass
class _Attempts:
    failures: deque[datetime] = field(default_factory=deque)
    blocked_until: datetime | None = None


class LoginRateLimiter:
    def __init__(
        self,
        *,
        max_failures: int = MAX_FAILED_ATTEMPTS,
        window: timedelta = FAILURE_WINDOW,
        block_duration: timedelta = BLOCK_DURATION,
    ) -> None:
        self.max_failures = max_failures
        self.window = window
        self.block_duration = block_duration
        self._attempts: dict[LimiterKey, _Attempts] = {}

    def is_blocked(self, key: LimiterKey, now: datetime) -> bool:
        attempts = self._attempts.get(key)
        return bool(
            attempts and attempts.blocked_until and now < attempts.blocked_until
        )

    def acquire_attempt(self, key: LimiterKey, now: datetime) -> bool:
        """Record an attempt unless the key is blocked. Never awaits.

        Returns ``False`` when the key is blocked (the caller answers 429).
        """
        if self.is_blocked(key, now):
            return False
        self._record_failure(key, now)
        return True

    def _record_failure(self, key: LimiterKey, now: datetime) -> None:
        attempts = self._attempts.setdefault(key, _Attempts())
        self._drop_old_failures(attempts, now)
        attempts.failures.append(now)
        if len(attempts.failures) >= self.max_failures:
            attempts.blocked_until = now + self.block_duration
        if len(self._attempts) > PRUNE_THRESHOLD:
            self._prune(now)

    def release_attempt(self, key: LimiterKey, now: datetime) -> None:
        """Give back an attempt that could not check the password (e.g. the
        database was down): it must not count towards the block."""
        attempts = self._attempts.get(key)
        if attempts is None or now not in attempts.failures:
            return
        attempts.failures.remove(now)
        if (
            len(attempts.failures) < self.max_failures
            and attempts.blocked_until == now + self.block_duration
        ):
            attempts.blocked_until = None

    def reset(self, key: LimiterKey) -> None:
        """Forget the attempts of a key after a successful login."""
        self._attempts.pop(key, None)

    def clear(self) -> None:
        self._attempts.clear()

    def _drop_old_failures(self, attempts: _Attempts, now: datetime) -> None:
        while attempts.failures and now - attempts.failures[0] >= self.window:
            attempts.failures.popleft()

    def _prune(self, now: datetime) -> None:
        for key, attempts in list(self._attempts.items()):
            self._drop_old_failures(attempts, now)
            blocked = (
                attempts.blocked_until is not None and now < attempts.blocked_until
            )
            if not attempts.failures and not blocked:
                del self._attempts[key]


login_rate_limiter = LoginRateLimiter()


# Ownership checks (spec 003 §8.2, plan P-10): 5 checks that call GitHub in
# 10 minutes per application, then a 10 minute block. A second instance, so the
# login limiter is untouched. Same per-process caveat as the login limiter.
OWNERSHIP_MAX_CHECKS = 5
OWNERSHIP_WINDOW = timedelta(minutes=10)
OWNERSHIP_BLOCK_DURATION = timedelta(minutes=10)

_ownership_rate_limiter = LoginRateLimiter(
    max_failures=OWNERSHIP_MAX_CHECKS,
    window=OWNERSHIP_WINDOW,
    block_duration=OWNERSHIP_BLOCK_DURATION,
)


def get_ownership_rate_limiter() -> LoginRateLimiter:
    return _ownership_rate_limiter
