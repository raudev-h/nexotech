"""``FEEDBACK_OVERDUE_DAYS`` (T-BE-00.03): spec 005 RF-F6-05.2, CA-F6-05-02;
plan P-28, §9.

Same contract as ``analysis_settings``: read on every call, empty or missing
means the default, anything that is not an integer >= 1 is a ``RuntimeError``.
The ``lifespan`` also validates it, so a bad value aborts startup.
"""

import pytest

from app import main
from app.services import feedback_settings


def test_ca_f6_05_02_defaults_to_3_when_unset(monkeypatch):
    """CA-F6-05-02: without the variable, N is 3."""
    monkeypatch.delenv("FEEDBACK_OVERDUE_DAYS", raising=False)
    assert feedback_settings.get_feedback_overdue_days() == 3


def test_ca_f6_05_02_defaults_to_3_when_empty(monkeypatch):
    """CA-F6-05-02: ``.env.example`` leaves it empty."""
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "")
    assert feedback_settings.get_feedback_overdue_days() == 3


@pytest.mark.parametrize("raw,expected", [("1", 1), ("7", 7), ("30", 30)])
def test_ca_f6_05_02_reads_a_valid_integer(monkeypatch, raw, expected):
    """CA-F6-05-02: any integer >= 1 is accepted."""
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", raw)
    assert feedback_settings.get_feedback_overdue_days() == expected


@pytest.mark.parametrize("raw", ["0", "-1", "abc", "1.5"])
def test_ca_f6_05_02_invalid_value_raises_runtime_error(monkeypatch, raw):
    """CA-F6-05-02: ``0``, ``-1``, ``abc`` (and a non-integer) fail at first use."""
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", raw)
    with pytest.raises(RuntimeError, match="FEEDBACK_OVERDUE_DAYS"):
        feedback_settings.get_feedback_overdue_days()


def test_ca_f6_05_02_reads_the_environment_on_every_call(monkeypatch):
    """Not cached: tests and a redeploy see the new value."""
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "2")
    assert feedback_settings.get_feedback_overdue_days() == 2
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "5")
    assert feedback_settings.get_feedback_overdue_days() == 5


def test_validate_feedback_settings_raises_on_invalid(monkeypatch):
    """Plan P-28: the startup check reads the variable once."""
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "0")
    with pytest.raises(RuntimeError, match="FEEDBACK_OVERDUE_DAYS"):
        feedback_settings.validate_feedback_settings()


def test_validate_feedback_settings_passes_with_default(monkeypatch):
    monkeypatch.delenv("FEEDBACK_OVERDUE_DAYS", raising=False)
    feedback_settings.validate_feedback_settings()


async def test_lifespan_aborts_startup_with_an_invalid_value(monkeypatch):
    """Plan P-28: a bad value fails the deploy smoke, not the first panel request."""
    monkeypatch.setenv("FEEDBACK_OVERDUE_DAYS", "abc")
    with pytest.raises(RuntimeError, match="FEEDBACK_OVERDUE_DAYS"):
        async with main.lifespan(main.app):
            pass  # pragma: no cover - startup must fail first
