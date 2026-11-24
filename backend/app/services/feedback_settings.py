"""Tunable settings of the feedback (spec 005), read from the environment.

Same contract as ``analysis_settings``: read on every call, empty or missing
means the default, an invalid value raises ``RuntimeError``.
"""

from app.core.env import read_int

DEFAULT_FEEDBACK_OVERDUE_DAYS = 3


def get_feedback_overdue_days() -> int:
    """Days after a rejection before an unpublished feedback is flagged as
    overdue (spec 005 RF-F6-05.2)."""
    return read_int("FEEDBACK_OVERDUE_DAYS", DEFAULT_FEEDBACK_OVERDUE_DAYS, 1)


def validate_feedback_settings() -> None:
    """Read every setting once so an invalid value fails at startup (plan P-28).
    The getters still read the environment on each use."""
    get_feedback_overdue_days()
