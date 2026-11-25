"""LLM port, fake, settings and OpenAI-compatible client (phase 2 of spec 005).

T-BE-02.01 (port and ``FakeLLMProvider``), T-BE-02.02 (``LLM_*`` variables and
injection), T-BE-02.03 (HTTP client). Spec 005: D-01 (v0.3), RF-F6-02.14/.15,
RF-F6-T.2/T.3, CA-F6-02-08, CA-F6-T-02, RNF-BE-08, RNF-BE-29; plan P-13..P-17, P-28.
No database and no network: ``httpx.MockTransport``.
"""

import asyncio
import json
import logging
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import get_args

import httpx
import pytest

from app import main
from app.api import dependencies
from app.core.ports import FeedbackPromptInput, LLMProviderError, PromptRequirement
from app.integrations import llm
from tests.fakes import FakeLLMProvider

LLM_REQUEST_TIMEOUT_SECONDS = llm.LLM_REQUEST_TIMEOUT_SECONDS
SYSTEM_PROMPT = llm.SYSTEM_PROMPT
LLMSettings = llm.LLMSettings
OpenAICompatibleProvider = llm.OpenAICompatibleProvider

KEYS = ("thanks", "strengths_intro", "gaps_intro", "learning_path_intro")
API_KEY = "sk-test-KEY-0123456789"
BODY_SENTINEL = "PROVIDER_BODY_SENTINEL_zzz"


def make_input() -> FeedbackPromptInput:
    return FeedbackPromptInput(
        language="es",
        job_title="Backend Developer",
        seniority_level="mid",
        requirements=(
            PromptRequirement("Python", "required", "met", 3, date(2026, 5, 1)),
            PromptRequirement("Docker", "desirable", "not_met", 0, None),
        ),
        rejection_reasons=("missing_required_skill",),
        generated_without_analysis=False,
    )


def settings(base_url: str = "https://llm.example.com/v1") -> LLMSettings:
    return LLMSettings(api_key=API_KEY, model="test-model", base_url=base_url)


def provider_with(handler, base_url: str = "https://llm.example.com/v1"):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OpenAICompatibleProvider(settings(base_url), client=client)


def ok_handler(content="{}"):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"choices": [{"message": {"content": content}}]}
        )

    return handler


# --------------------------------------------------------------- T-BE-02.01


def test_t_be_02_01_llm_provider_error_exposes_code_and_message_without_body():
    err = LLMProviderError("llm_http_error")
    assert err.code == "llm_http_error"
    assert str(err) == "LLM call failed: code=llm_http_error"


async def test_t_be_02_01_fake_ok_returns_json_with_the_four_keys_and_records_call():
    fake = FakeLLMProvider()
    prompt = make_input()
    text = await fake.write_feedback_prose(prompt)
    data = json.loads(text)
    assert set(data) == set(KEYS)
    assert all(isinstance(v, str) and v for v in data.values())
    assert fake.calls == [prompt]


async def test_t_be_02_01_fake_ok_returns_the_given_response():
    fake = FakeLLMProvider(response="custom text")
    assert await fake.write_feedback_prose(make_input()) == "custom text"


async def test_t_be_02_01_fake_error_raises_llm_http_error():
    fake = FakeLLMProvider("error")
    with pytest.raises(LLMProviderError) as exc:
        await fake.write_feedback_prose(make_input())
    assert exc.value.code == "llm_http_error"
    assert len(fake.calls) == 1


async def test_t_be_02_01_fake_crash_raises_runtime_error_with_the_prompt_json():
    fake = FakeLLMProvider("crash")
    prompt = make_input()
    with pytest.raises(RuntimeError) as exc:
        await fake.write_feedback_prose(prompt)
    assert not isinstance(exc.value, LLMProviderError)
    assert "Backend Developer" in str(exc.value)


async def test_t_be_02_01_fake_wait_blocks_until_released_then_behaves_like_ok():
    fake = FakeLLMProvider("wait")
    task = asyncio.create_task(fake.write_feedback_prose(make_input()))
    await asyncio.wait_for(fake.started.wait(), timeout=2)
    await asyncio.sleep(0.01)
    assert not task.done()
    fake.release.set()
    text = await asyncio.wait_for(task, timeout=2)
    assert set(json.loads(text)) == set(KEYS)


async def test_t_be_02_01_fake_invalid_json_is_not_json():
    text = await FakeLLMProvider("invalid_json").write_feedback_prose(make_input())
    with pytest.raises(ValueError):
        json.loads(text)


async def test_t_be_02_01_fake_url_mode_has_a_url_in_a_part():
    data = json.loads(await FakeLLMProvider("url").write_feedback_prose(make_input()))
    assert any("https://" in v for v in data.values())


async def test_t_be_02_01_fake_foreign_skill_mode_names_django():
    data = json.loads(
        await FakeLLMProvider("foreign_skill").write_feedback_prose(make_input())
    )
    assert any("Django" in v for v in data.values())


# --------------------------------------------------------------- T-BE-02.02


@pytest.fixture
def clean_llm_env(monkeypatch):
    for name in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_t_be_02_02_without_key_settings_are_none(clean_llm_env):
    assert llm.get_llm_settings() is None


@pytest.mark.parametrize("key", ["", "   ", "\t\n"])
def test_t_be_02_02_empty_or_blank_key_means_none_and_ignores_other_vars(
    clean_llm_env, key
):
    # Falsy / whitespace-only key; the other vars are not validated.
    clean_llm_env.setenv("LLM_API_KEY", key)
    clean_llm_env.setenv("LLM_BASE_URL", "http://insecure")
    assert llm.get_llm_settings() is None


def test_t_be_02_02_valid_settings(clean_llm_env):
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    clean_llm_env.setenv("LLM_MODEL", "m")
    clean_llm_env.setenv("LLM_BASE_URL", "https://api.example.com/v1")
    assert llm.get_llm_settings() == LLMSettings(
        api_key=API_KEY, model="m", base_url="https://api.example.com/v1"
    )


def test_t_be_02_02_trailing_slash_of_base_url_is_stripped(clean_llm_env):
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    clean_llm_env.setenv("LLM_MODEL", "m")
    clean_llm_env.setenv("LLM_BASE_URL", "https://api.example.com/v1/")
    assert llm.get_llm_settings().base_url == "https://api.example.com/v1"


@pytest.mark.parametrize("model", [None, "", "  "])
def test_t_be_02_02_key_without_model_raises_and_never_leaks_the_key(
    clean_llm_env, model
):
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    clean_llm_env.setenv("LLM_BASE_URL", "https://api.example.com/v1")
    if model is not None:
        clean_llm_env.setenv("LLM_MODEL", model)
    with pytest.raises(RuntimeError, match="LLM_MODEL") as exc:
        llm.get_llm_settings()
    assert API_KEY not in str(exc.value)


@pytest.mark.parametrize(
    "base_url", [None, "", "  ", "http://api.example.com", "api.example.com/v1"]
)
def test_t_be_02_02_key_with_bad_base_url_raises_and_never_leaks_the_key(
    clean_llm_env, base_url
):
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    clean_llm_env.setenv("LLM_MODEL", "m")
    if base_url is not None:
        clean_llm_env.setenv("LLM_BASE_URL", base_url)
    with pytest.raises(RuntimeError, match="LLM_BASE_URL") as exc:
        llm.get_llm_settings()
    assert API_KEY not in str(exc.value)


def test_t_be_02_02_reads_the_environment_on_every_call(clean_llm_env):
    assert llm.get_llm_settings() is None
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    clean_llm_env.setenv("LLM_MODEL", "m")
    clean_llm_env.setenv("LLM_BASE_URL", "https://a.example.com")
    assert llm.get_llm_settings() is not None
    clean_llm_env.setenv("LLM_MODEL", "other")
    assert llm.get_llm_settings().model == "other"


def test_t_be_02_02_validate_llm_settings_raises_on_invalid(clean_llm_env):
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    with pytest.raises(RuntimeError, match="LLM_MODEL"):
        llm.validate_llm_settings()


def test_t_be_02_02_validate_llm_settings_passes_without_key(clean_llm_env):
    assert llm.validate_llm_settings() is None


async def test_t_be_02_02_lifespan_aborts_startup_with_invalid_llm_config(
    clean_llm_env,
):
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    clean_llm_env.setenv("LLM_MODEL", "m")
    clean_llm_env.setenv("LLM_BASE_URL", "http://insecure.example.com")
    with pytest.raises(RuntimeError, match="LLM_BASE_URL"):
        async with main.lifespan(main.app):
            pass  # pragma: no cover - startup must fail first


def test_t_be_02_02_get_llm_provider_is_none_without_key(clean_llm_env):
    assert dependencies.get_llm_provider() is None


def test_t_be_02_02_get_llm_provider_returns_the_openai_compatible_provider(
    clean_llm_env,
):
    clean_llm_env.setenv("LLM_API_KEY", API_KEY)
    clean_llm_env.setenv("LLM_MODEL", "m")
    clean_llm_env.setenv("LLM_BASE_URL", "https://a.example.com")
    assert isinstance(dependencies.get_llm_provider(), OpenAICompatibleProvider)


def test_t_be_02_02_llm_provider_dep_wraps_get_llm_provider():
    _, marker = get_args(dependencies.LLMProviderDep)
    assert marker.dependency is dependencies.get_llm_provider


def test_t_be_02_02_env_example_documents_the_three_variables():
    text = (Path(__file__).resolve().parents[2] / ".env.example").read_text()
    for name in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"):
        assert name in text
    assert API_KEY not in text
    for line in text.splitlines():
        if line.startswith("LLM_API_KEY="):
            assert line.strip() == "LLM_API_KEY="


def test_t_be_02_02_constants():
    assert LLM_REQUEST_TIMEOUT_SECONDS == 15
    assert isinstance(SYSTEM_PROMPT, str)
    assert "JSON" in SYSTEM_PROMPT
    for key in KEYS:
        assert key in SYSTEM_PROMPT
    # plan P-07, P-16: no technology at all; RF-F6-02.6; RF-F6-02.13; RF-F6-02.19
    for phrase in (
        "Do not name any technology",
        "URLs",
        "lacks",
        "rejection reasons",
        "generated_without_analysis",
        "no code fences",
    ):
        assert phrase in SYSTEM_PROMPT


# --------------------------------------------------------------- T-BE-02.03


async def test_t_be_02_03_request_shape():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return ok_handler()(request)

    prompt = make_input()
    await provider_with(handler).write_feedback_prose(prompt)

    (request,) = seen
    assert request.method == "POST"
    assert str(request.url) == "https://llm.example.com/v1/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    body = json.loads(request.content)
    assert body["model"] == "test-model"
    assert body["stream"] is False
    assert body["response_format"] == {"type": "json_object"}
    assert isinstance(body["temperature"], float) and body["temperature"] <= 0.5
    assert isinstance(body["max_tokens"], int) and body["max_tokens"] > 0
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert body["messages"][0]["content"] == SYSTEM_PROMPT
    # CA-F6-T-02 / RNF-BE-08: the user message is exactly the whitelisted input.
    assert body["messages"][1]["content"] == json.dumps(
        asdict(prompt), default=str, ensure_ascii=False
    )
    assert set(body) == {
        "model",
        "messages",
        "response_format",
        "temperature",
        "max_tokens",
        "stream",
    }


async def test_t_be_02_03_request_carries_nothing_but_prompt_and_input_json():
    # CA-F6-T-02: the serialised request body holds no other candidate data.
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return ok_handler()(request)

    prompt = make_input()
    await provider_with(handler).write_feedback_prose(prompt)
    body = json.loads(seen[0].content)
    texts = [m["content"] for m in body["messages"]]
    assert texts == [
        SYSTEM_PROMPT,
        json.dumps(asdict(prompt), default=str, ensure_ascii=False),
    ]
    assert API_KEY not in seen[0].content.decode()


async def test_t_be_02_03_request_uses_the_llm_timeout():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return ok_handler()(request)

    await provider_with(handler).write_feedback_prose(make_input())
    timeout = seen[0].extensions["timeout"]
    assert timeout == {
        "connect": LLM_REQUEST_TIMEOUT_SECONDS,
        "read": LLM_REQUEST_TIMEOUT_SECONDS,
        "write": LLM_REQUEST_TIMEOUT_SECONDS,
        "pool": LLM_REQUEST_TIMEOUT_SECONDS,
    }


async def test_t_be_02_03_returns_the_message_content():
    text = await provider_with(ok_handler('{"thanks": "hi"}')).write_feedback_prose(
        make_input()
    )
    assert text == '{"thanks": "hi"}'


@pytest.mark.parametrize("status", [401, 429, 500, 503])
async def test_t_be_02_03_non_2xx_raises_llm_http_error_without_body(status):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text=f"{BODY_SENTINEL} {API_KEY}")

    with pytest.raises(LLMProviderError) as exc:
        await provider_with(handler).write_feedback_prose(make_input())
    assert exc.value.code == "llm_http_error"
    assert BODY_SENTINEL not in str(exc.value)
    assert API_KEY not in str(exc.value)
    assert exc.value.__cause__ is None
    assert exc.value.__suppress_context__ is True


async def test_t_be_02_03_network_error_raises_llm_http_error_from_none():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"boom {API_KEY}")

    with pytest.raises(LLMProviderError) as exc:
        await provider_with(handler).write_feedback_prose(make_input())
    assert exc.value.code == "llm_http_error"
    assert exc.value.__cause__ is None
    assert exc.value.__suppress_context__ is True
    assert API_KEY not in str(exc.value)


async def test_t_be_02_03_timeout_raises_llm_http_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    with pytest.raises(LLMProviderError) as exc:
        await provider_with(handler).write_feedback_prose(make_input())
    assert exc.value.code == "llm_http_error"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text=f"not json {BODY_SENTINEL}"),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": None}}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": 5}}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": ["x"]}}]}),
        httpx.Response(200, json=["not", "an", "object"]),
        httpx.Response(200, json={"choices": "nope"}),
    ],
)
async def test_t_be_02_03_malformed_2xx_raises_llm_invalid_response(response):
    def handler(request: httpx.Request) -> httpx.Response:
        return response

    with pytest.raises(LLMProviderError) as exc:
        await provider_with(handler).write_feedback_prose(make_input())
    assert exc.value.code == "llm_invalid_response"
    assert BODY_SENTINEL not in str(exc.value)
    assert exc.value.__cause__ is None
    assert exc.value.__suppress_context__ is True


async def test_t_be_02_03_non_utf8_2xx_body_raises_llm_invalid_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"\xff\xfe\x00bad")

    with pytest.raises(LLMProviderError) as exc:
        await provider_with(handler).write_feedback_prose(make_input())
    assert exc.value.code == "llm_invalid_response"


async def test_t_be_02_03_api_key_never_reaches_the_logs(caplog):
    caplog.set_level(logging.DEBUG)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text=BODY_SENTINEL)

    with pytest.raises(LLMProviderError):
        await provider_with(handler).write_feedback_prose(make_input())
    await provider_with(ok_handler()).write_feedback_prose(make_input())
    assert API_KEY not in caplog.text
    assert BODY_SENTINEL not in caplog.text


async def test_t_be_02_03_default_client_is_resolved_lazily_at_call_time(monkeypatch):
    # Production wiring: no client given -> code_hosts.get_http_client() at call.
    from app.integrations import code_hosts

    provider = OpenAICompatibleProvider(settings())  # must not resolve a client yet
    client = httpx.AsyncClient(transport=httpx.MockTransport(ok_handler('{"a": 1}')))
    monkeypatch.setattr(code_hosts, "get_http_client", lambda: client)
    assert await provider.write_feedback_prose(make_input()) == '{"a": 1}'
