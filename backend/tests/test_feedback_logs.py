"""The feedback logs carry no text, prose, note, prompt or provider message
(T-BE-05.03).

Spec 005 RF-F6-T.3, CA-F6-T-03, §12; plan §8. ``debug_logging`` goes first in each
signature so the engines of the committed fixtures are created with the log
levels already lifted (SQL statements are logged; their parameters are hidden by
the production engine settings). The LLM is a ``FakeLLMProvider`` in ``crash``
mode: it raises a ``RuntimeError`` whose message is the whole prompt as JSON.
"""

import json
import logging
import re
from dataclasses import asdict

import pytest
from sqlalchemy import select

from app.api.dependencies import get_llm_provider
from app.main import app
from app.models import Application
from app.models.enums import ApplicationStage
from tests.fakes import FakeLLMProvider
from tests.helpers import (
    FEEDBACK_NOTE,
    add_application,
    feedback_state,
    logged,
    seed_published_opening,
    seed_rejected_application,
)

BASE = "/v1/recruiter/applications"
CANDIDATE = ("lucía gómez", "lucia@example.com", "zq-lucia-dev")
ALLOWED_PREFIX = "feedback draft for application "


@pytest.fixture
def crashing_provider():
    fake = FakeLLMProvider("crash")
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)


def prompt_strings(fake: FakeLLMProvider) -> list[str]:
    """Every string of the prompt the LLM received (as text), plus the whole
    message the crash carries."""
    assert len(fake.calls) == 1  # the provider was really reached
    prompt = asdict(fake.calls[0])
    found = [json.dumps(prompt, default=str)]
    assert prompt["job_title"]  # free text that must be among the secrets

    def walk(value):
        if isinstance(value, str):
            # Enum-like tokens (seniority, reasons) are schema vocabulary that
            # SQLAlchemy's own DEBUG records mention: only free text counts.
            if len(value) >= 8 and not re.fullmatch(r"[a-z_]+", value):
                found.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(prompt)
    return found


def text_fragments(text: str) -> list[str]:
    """The draft text and each of its longer lines."""
    return [
        text,
        *(line.strip() for line in text.splitlines() if len(line.strip()) >= 12),
    ]


def assert_clean(caplog, fake, draft_text: str, application_id: str):
    output = logged(caplog)
    assert any(r.levelno == logging.DEBUG for r in caplog.records)  # DEBUG ran
    assert any(r.name.startswith("sqlalchemy") for r in caplog.records)
    leaks = [
        *prompt_strings(fake),
        *text_fragments(draft_text),
        FEEDBACK_NOTE,
        *CANDIDATE,
    ]
    for secret in leaks:
        assert secret.lower() not in output, f"{secret[:40]!r} reached the logs"
    assert "traceback" not in output
    assert all(r.exc_info is None and r.exc_text is None for r in caplog.records)
    # what is allowed is there: id, source, reason, code
    allowed = [
        r.getMessage()
        for r in caplog.records
        if r.getMessage().startswith(ALLOWED_PREFIX)
    ]
    assert len(allowed) == 1, allowed
    message = allowed[0]
    assert application_id in message
    assert "source=template" in message
    assert "reason=" in message and "code=" in message


async def test_a_reject_whose_llm_crashes_with_the_prompt_logs_only_the_allowed_fields(
    debug_logging,
    caplog,
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    crashing_provider,
):
    # spec 005 CA-F6-T-03, RF-F6-T.3 (el descarte genera el borrador)
    async with committed_session_factory() as session:
        opening, _ = await seed_published_opening(session)
        row = await add_application(
            session,
            opening.id,
            github_username="zq-lucia-dev",
            declared_skill_ids=[],
        )
        await session.commit()
        application_id = str(row.id)
    caplog.clear()

    response = await committed_client.post(
        f"{BASE}/{application_id}/reject",
        json={
            "reasons": ["missing_required_skills"],
            "internal_note": FEEDBACK_NOTE,
        },
        headers=committed_auth_headers,
    )

    assert response.status_code == 200, response.text
    async with committed_session_factory() as session:
        stored = await session.scalar(
            select(Application).where(Application.id == row.id)
        )
        assert stored.stage == ApplicationStage.REJECTED
        draft = stored.feedback_text
    assert draft  # the template draft was written, and still not logged
    assert_clean(caplog, crashing_provider, draft, application_id)


@pytest.mark.parametrize("discard_edits", [False, True])
async def test_a_generate_whose_llm_crashes_with_the_prompt_logs_only_the_allowed_fields(
    debug_logging,
    caplog,
    committed_client,
    committed_auth_headers,
    committed_session_factory,
    crashing_provider,
    discard_edits,
):
    # spec 005 CA-F6-T-03, RF-F6-T.3 (generar o regenerar)
    application_id = await seed_rejected_application(
        committed_session_factory,
        feedback_text="TEXTO_PREVIO_SECRETO del reclutador",
        feedback_edited=discard_edits,
    )
    caplog.clear()

    response = await committed_client.post(
        f"{BASE}/{application_id}/feedback/generate",
        json={"discard_edits": discard_edits},
        headers=committed_auth_headers,
    )

    assert response.status_code == 200, response.text
    draft = (await feedback_state(committed_session_factory, application_id))[
        "feedback_text"
    ]
    assert draft and "TEXTO_PREVIO_SECRETO" not in draft
    assert_clean(caplog, crashing_provider, draft, application_id)
    assert "texto_previo_secreto" not in logged(caplog)


async def test_a_publish_and_a_save_log_no_text_even_when_the_text_is_a_prompt(
    debug_logging,
    caplog,
    committed_client,
    committed_auth_headers,
    committed_session_factory,
):
    # RF-F6-T.3: the recruiter's own text is never logged, whatever it holds
    application_id = await seed_rejected_application(
        committed_session_factory, feedback_text="borrador"
    )
    sent = "  PROMPT_Y_TEXTO_ENVIADO\ncon saltos y \ttabs  "
    caplog.clear()

    saved = await committed_client.put(
        f"{BASE}/{application_id}/feedback",
        json={"text": sent},
        headers=committed_auth_headers,
    )
    published = await committed_client.post(
        f"{BASE}/{application_id}/feedback/publish",
        json={"text": sent + "!"},
        headers=committed_auth_headers,
    )

    assert saved.status_code == 200 and published.status_code == 200
    output = logged(caplog)
    assert "prompt_y_texto_enviado" not in output
    assert FEEDBACK_NOTE.lower() not in output
