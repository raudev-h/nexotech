"""T-BE-01.01: CodeHostVerifier port and its test double (spec 002-postulaciones §6.1)."""

import asyncio
import time

import pytest

from app.core.ports import AccountCheck, AccountCheckOutcome, CodeHostVerifier
from app.models.enums import CodeHostingProvider
from tests.fakes import FakeCodeHostVerifier

GITHUB = CodeHostingProvider.GITHUB
GITLAB = CodeHostingProvider.GITLAB


def test_account_check_outcome_has_exactly_the_four_values():
    # spec 002 §6.1, §10.3
    assert {o.value for o in AccountCheckOutcome} == {
        "valid",
        "user_not_found",
        "account_is_organization",
        "unavailable",
    }
    assert len(AccountCheckOutcome) == 4


def test_account_check_is_frozen_and_canonical_username_defaults_to_none():
    # spec 002 §6.1
    check = AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
    assert check.canonical_username is None
    with pytest.raises(AttributeError):
        check.outcome = AccountCheckOutcome.VALID  # type: ignore[misc]


def test_fake_satisfies_the_code_host_verifier_protocol():
    # spec 002 §6.1
    verifier: CodeHostVerifier = FakeCodeHostVerifier()
    assert verifier.timeout_seconds == 1.5
    assert FakeCodeHostVerifier(timeout_seconds=0.2).timeout_seconds == 0.2


async def test_fake_returns_valid_with_canonical_username_by_default():
    # spec 002 §6.1
    result = await FakeCodeHostVerifier().verify(GITHUB, "octocat")
    assert result == AccountCheck(
        AccountCheckOutcome.VALID, canonical_username="octocat"
    )


async def test_fake_returns_the_configured_result_per_provider_and_username():
    # spec 002 §6.1, §10.3
    org = AccountCheck(AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION)
    renamed = AccountCheck(AccountCheckOutcome.VALID, canonical_username="Octo-Cat")
    verifier = FakeCodeHostVerifier(
        results={(GITHUB, "acme"): org, (GITLAB, "octocat"): renamed}
    )

    assert await verifier.verify(GITHUB, "acme") == org
    assert await verifier.verify(GITLAB, "octocat") == renamed
    # Same username on the other provider is not configured: default applies.
    assert (await verifier.verify(GITHUB, "octocat")).canonical_username == "octocat"


async def test_fake_records_calls_in_order():
    # spec 002 §6.1 (CA-B-07-10: no call must be made)
    verifier = FakeCodeHostVerifier()
    assert verifier.calls == []

    await verifier.verify(GITHUB, "a")
    await verifier.verify(GITLAB, "b")
    await verifier.verify(GITHUB, "a")

    assert verifier.calls == [(GITHUB, "a"), (GITLAB, "b"), (GITHUB, "a")]


async def test_fake_delay_seconds_delays_the_response():
    # spec 002 §6.1 (CA-API-35)
    verifier = FakeCodeHostVerifier(delay_seconds=0.05)
    start = time.monotonic()
    await verifier.verify(GITHUB, "slow")
    assert time.monotonic() - start >= 0.045


async def test_fake_without_delay_responds_immediately():
    # spec 002 §6.1
    verifier = FakeCodeHostVerifier()
    start = time.monotonic()
    await verifier.verify(GITHUB, "fast")
    assert time.monotonic() - start < 0.05


async def test_fake_with_barrier_of_two_finishes_when_two_calls_are_concurrent():
    # spec 002 §6.1 (P-11 concurrency test)
    verifier = FakeCodeHostVerifier(barrier=asyncio.Barrier(2))
    results = await asyncio.wait_for(
        asyncio.gather(verifier.verify(GITHUB, "a"), verifier.verify(GITLAB, "b")),
        timeout=1,
    )
    assert [r.outcome for r in results] == [AccountCheckOutcome.VALID] * 2


async def test_fake_with_barrier_of_two_does_not_finish_with_a_single_call():
    # spec 002 §6.1 (P-11 concurrency test)
    verifier = FakeCodeHostVerifier(barrier=asyncio.Barrier(2))
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(verifier.verify(GITHUB, "a"), timeout=0.1)


async def test_fake_delays_only_the_configured_account():
    # spec 002 §6.5 (Q-01: one slow account, the other answers at once)
    verifier = FakeCodeHostVerifier(delays={(GITLAB, "slow"): 5})
    start = time.monotonic()
    result = await verifier.verify(GITHUB, "slow")
    assert result.outcome == AccountCheckOutcome.VALID
    assert time.monotonic() - start < 0.5
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(verifier.verify(GITLAB, "slow"), timeout=0.05)


async def test_fake_per_account_delay_takes_precedence_over_delay_seconds():
    # spec 002 §6.5
    verifier = FakeCodeHostVerifier(delay_seconds=5, delays={(GITHUB, "fast"): 0.01})
    result = await asyncio.wait_for(verifier.verify(GITHUB, "fast"), timeout=1)
    assert result.outcome == AccountCheckOutcome.VALID
