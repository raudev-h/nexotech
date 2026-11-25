"""Simultaneous feedback requests (T-BE-05.01).

Spec 005 RF-F6-02.23, RF-F6-04.6, CA-F6-02-18, CA-F6-04-06 (simultaneas), §9 table
rows "Regeneración en curso mientras otra pestaña publica" and "Doble clic en
publicar"; plan P-18, P-22, §10. Real commits and one connection per request
(``committed_client``); only the LLM is a double.
"""

import asyncio
from datetime import UTC, datetime

import pytest

from app.api.dependencies import get_llm_provider
from app.main import app
from tests.fakes import FakeLLMProvider
from tests.helpers import (
    feedback_state,
    race,
    seed_rejected_application,
)

BASE = "/v1/recruiter/applications"
OLD_TEXT = "Texto anterior del borrador"
DRAFT = {
    "feedback_text": OLD_TEXT,
    "feedback_edited": False,
    "feedback_source": "template",
    "feedback_fallback_reason": "llm_timeout",
    "feedback_generated_at": datetime(2020, 1, 2, 3, 4, 5, tzinfo=UTC),
}
WAIT = 10  # a failure becomes an error, never a hang
ITERATIONS = 6


@pytest.fixture
def waiting_provider():
    fake = FakeLLMProvider("wait")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        yield fake
    finally:
        fake.release.set()  # never leave a request blocked
        app.dependency_overrides.pop(get_llm_provider, None)


def generate(client, headers, application_id, discard_edits=False):
    return client.post(
        f"{BASE}/{application_id}/feedback/generate",
        json={"discard_edits": discard_edits},
        headers=headers,
    )


def publish(client, headers, application_id, text):
    return client.post(
        f"{BASE}/{application_id}/feedback/publish",
        json={"text": text},
        headers=headers,
    )


# --- regeneration while another request publishes ----------------------------------


@pytest.mark.parametrize("discard_edits", [False, True])
async def test_a_regeneration_waiting_for_the_llm_loses_to_a_publication(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    waiting_provider,
    discard_edits,
):
    # spec 005 CA-F6-02-18, RF-F6-02.23 · plan P-18
    headers = committed_auth_headers
    row_id = await seed_rejected_application(committed_session_factory, **DRAFT)
    regeneration = asyncio.create_task(
        generate(committed_client, headers, row_id, discard_edits)
    )
    await asyncio.wait_for(waiting_provider.started.wait(), WAIT)

    published = await publish(committed_client, headers, row_id, "Texto publicado")
    assert published.status_code == 200, published.text
    waiting_provider.release.set()
    response = await asyncio.wait_for(regeneration, WAIT)

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "feedback_already_published"
    state = await feedback_state(committed_session_factory, row_id)
    assert state["feedback_text"] == "Texto publicado"
    assert state["feedback_edited"] is True
    assert state["feedback_published_at"] == datetime.fromisoformat(
        published.json()["feedback"]["published_at"]
    )
    # the discarded draft left no trace of its own
    assert state["feedback_source"] == DRAFT["feedback_source"]
    assert state["feedback_fallback_reason"] == DRAFT["feedback_fallback_reason"]
    assert state["feedback_generated_at"] == DRAFT["feedback_generated_at"]


async def test_a_regeneration_waiting_for_the_llm_loses_to_a_saved_edit(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    waiting_provider,
):
    # plan P-18 step 4: the edited flag is checked again under the lock
    headers = committed_auth_headers
    row_id = await seed_rejected_application(committed_session_factory, **DRAFT)
    regeneration = asyncio.create_task(generate(committed_client, headers, row_id))
    await asyncio.wait_for(waiting_provider.started.wait(), WAIT)

    saved = await committed_client.put(
        f"{BASE}/{row_id}/feedback", json={"text": "Mi edición"}, headers=headers
    )
    assert saved.status_code == 200, saved.text
    waiting_provider.release.set()
    response = await asyncio.wait_for(regeneration, WAIT)

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "feedback_has_edits"
    state = await feedback_state(committed_session_factory, row_id)
    assert state["feedback_text"] == "Mi edición"
    assert state["feedback_published_at"] is None


async def test_a_regeneration_that_nobody_interrupts_still_writes_the_draft(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    waiting_provider,
):
    # the control of the two tests above: the wait itself is not the failure
    row_id = await seed_rejected_application(committed_session_factory, **DRAFT)
    regeneration = asyncio.create_task(
        generate(committed_client, committed_auth_headers, row_id)
    )
    await asyncio.wait_for(waiting_provider.started.wait(), WAIT)
    waiting_provider.release.set()
    response = await asyncio.wait_for(regeneration, WAIT)

    assert response.status_code == 200, response.text
    state = await feedback_state(committed_session_factory, row_id)
    assert state["feedback_text"] != OLD_TEXT
    assert state["feedback_generated_at"] > DRAFT["feedback_generated_at"]
    assert state["feedback_published_at"] is None


# --- the wait holds no connection --------------------------------------------------------


async def test_waiting_regenerations_do_not_exhaust_the_connection_pool(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    waiting_provider,
):
    # plan P-18 step 1: the read transaction is closed before the LLM call
    headers = committed_auth_headers
    pool = committed_session_factory.kw["bind"].pool
    capacity = pool.size() + pool._max_overflow
    row_id = await seed_rejected_application(committed_session_factory, **DRAFT)
    waiters = [
        asyncio.create_task(generate(committed_client, headers, row_id))
        for _ in range(capacity + 3)
    ]
    try:
        # every waiter is inside the LLM call: more requests than connections
        for _ in range(100):
            if len(waiting_provider.calls) == len(waiters):
                break
            await asyncio.sleep(0.1)
        assert len(waiting_provider.calls) == len(waiters)
        assert pool.checkedout() == 0

        read = await asyncio.wait_for(
            committed_client.get(f"{BASE}/{row_id}", headers=headers), WAIT
        )
        assert read.status_code == 200, read.text
    finally:
        waiting_provider.release.set()
        results = await asyncio.wait_for(asyncio.gather(*waiters), 30)
    # nothing is published or edited here, so every regeneration succeeds
    assert all(r.status_code == 200 for r in results), [r.text for r in results]


# --- two simultaneous publications -----------------------------------------------------------


@pytest.mark.parametrize("round_number", range(ITERATIONS))
async def test_two_simultaneous_publications_keep_only_the_first(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    round_number,
):
    # spec 005 CA-F6-04-06, §9 "Doble clic en publicar" · plan P-22
    headers = committed_auth_headers
    row_id = await seed_rejected_application(committed_session_factory, **DRAFT)
    texts = ["primero", "segundo"]

    responses = await race(
        *(publish(committed_client, headers, row_id, text) for text in texts)
    )

    assert sorted(r.status_code for r in responses) == [200, 409]
    winner = next(t for t, r in zip(texts, responses) if r.status_code == 200)
    loser = next(r for r in responses if r.status_code == 409)
    assert loser.json()["code"] == "feedback_already_published"
    state = await feedback_state(committed_session_factory, row_id)
    assert state["feedback_text"] == winner
    assert state["feedback_published_at"] == datetime.fromisoformat(
        next(r for r in responses if r.status_code == 200).json()["feedback"][
            "published_at"
        ]
    )


@pytest.mark.parametrize("same_text", [True, False])
async def test_a_publication_and_a_save_at_the_same_time_never_change_published_text(
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    same_text,
):
    # RF-F6-04.6: a save that arrives after the publication is a 409
    headers = committed_auth_headers
    row_id = await seed_rejected_application(committed_session_factory, **DRAFT)
    save = committed_client.put(
        f"{BASE}/{row_id}/feedback",
        json={"text": "publicado" if same_text else "guardado"},
        headers=headers,
    )

    saved, published = await race(
        save, publish(committed_client, headers, row_id, "publicado")
    )

    assert published.status_code == 200, published.text
    assert saved.status_code in (200, 409)
    if saved.status_code == 409:
        assert saved.json()["code"] == "feedback_already_published"
    state = await feedback_state(committed_session_factory, row_id)
    # whichever order the lock gave, the published text is the one that was sent
    assert state["feedback_text"] == "publicado"
    assert state["feedback_published_at"] is not None
