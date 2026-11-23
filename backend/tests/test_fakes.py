"""T-BE-01.01: CodeHostVerifier port and its test double (spec 002-postulaciones §6.1)."""

import asyncio
import time

import pytest

from app.core.ports import AccountCheck, AccountCheckOutcome, CodeHostVerifier
from tests.fakes import FakeCodeHostVerifier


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
    result = await FakeCodeHostVerifier().verify("octocat")
    assert result == AccountCheck(
        AccountCheckOutcome.VALID, canonical_username="octocat"
    )


async def test_fake_returns_the_configured_result_per_username():
    # spec 002 §6.1, §10.3
    org = AccountCheck(AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION)
    renamed = AccountCheck(AccountCheckOutcome.VALID, canonical_username="Octo-Cat")
    verifier = FakeCodeHostVerifier(results={"acme": org, "octocat": renamed})

    assert await verifier.verify("acme") == org
    assert await verifier.verify("octocat") == renamed
    # An unconfigured username gets the default.
    assert (await verifier.verify("tanuki")).canonical_username == "tanuki"


async def test_fake_records_calls_in_order():
    # spec 002 §6.1 (CA-B-07-10: no call must be made)
    verifier = FakeCodeHostVerifier()
    assert verifier.calls == []

    await verifier.verify("a")
    await verifier.verify("b")
    await verifier.verify("a")

    assert verifier.calls == ["a", "b", "a"]


async def test_fake_delay_seconds_delays_the_response():
    # spec 002 §6.1 (CA-API-35)
    verifier = FakeCodeHostVerifier(delay_seconds=0.05)
    start = time.monotonic()
    await verifier.verify("slow")
    assert time.monotonic() - start >= 0.045


async def test_fake_without_delay_responds_immediately():
    # spec 002 §6.1
    verifier = FakeCodeHostVerifier()
    start = time.monotonic()
    await verifier.verify("fast")
    assert time.monotonic() - start < 0.05


async def test_fake_with_barrier_of_two_finishes_when_two_calls_are_concurrent():
    # spec 002 §6.1 (P-11 concurrency test)
    verifier = FakeCodeHostVerifier(barrier=asyncio.Barrier(2))
    results = await asyncio.wait_for(
        asyncio.gather(verifier.verify("a"), verifier.verify("b")),
        timeout=1,
    )
    assert [r.outcome for r in results] == [AccountCheckOutcome.VALID] * 2


async def test_fake_with_barrier_of_two_does_not_finish_with_a_single_call():
    # spec 002 §6.1 (P-11 concurrency test)
    verifier = FakeCodeHostVerifier(barrier=asyncio.Barrier(2))
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(verifier.verify("a"), timeout=0.1)
