"""LLM settings and the OpenAI-compatible client (spec 005 D-01, plan P-16, P-17).

Any provider that speaks the OpenAI chat API works (DeepSeek, NVIDIA...), so
switching is a matter of three variables, read on every use:
- ``LLM_API_KEY``: empty means no LLM (the draft uses the template only).
- ``LLM_MODEL`` and ``LLM_BASE_URL`` (https): required when there is a key.
"""

import json
import os
from dataclasses import asdict, dataclass, field

import httpx

from app.core.ports import FeedbackPromptInput, LLMProviderError
from app.integrations import code_hosts

LLM_REQUEST_TIMEOUT_SECONDS = 15
# Low: the prose should be stable, not creative.
TEMPERATURE = 0.3
MAX_TOKENS = 1200

# An instruction to the model, not interface text, so it stays in English.
SYSTEM_PROMPT = """\
You write short, neutral and respectful feedback for a job candidate whose
application was rejected. The system builds the lists of the feedback itself;
you only write four short texts that go around them.
You receive a JSON object with the job, its requirements and the evidence status
of each one, the rejection reasons and "generated_without_analysis".
Reply with ONLY a JSON object (no markdown, no code fences) with exactly these
four string keys:
- "thanks": one or two sentences thanking the candidate for applying.
- "strengths_intro": one sentence that introduces the list of requirements
  demonstrated by the candidate's code. Do not list them.
- "gaps_intro": one sentence that introduces the list of requirements not
  demonstrated by the available evidence. Do not list them.
- "learning_path_intro": one sentence that introduces a list of learning
  resources. Do not list them.
Rules:
- Write in the language given by the "language" field ("es" or "en").
- Do not name any technology, tool or skill.
- Do not include URLs, links or email addresses.
- Do not restate or explain the rejection reasons: the system adds them.
- Do not invent facts about the candidate.
- Never say or imply that the candidate lacks, does not know or does not have a
  skill: talk only about the evidence that was or was not found.
- If "generated_without_analysis" is true, the code could not be analysed: do
  not say anything about the candidate's code.
"""


@dataclass(frozen=True)
class LLMSettings:
    api_key: str = field(repr=False)
    model: str
    base_url: str


def get_llm_settings() -> LLMSettings | None:
    """Settings from the environment, ``None`` when there is no key.

    Error messages name the variable, never its value (the key is a secret).
    """
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.environ.get("LLM_MODEL", "").strip()
    if not model:
        raise RuntimeError("LLM_MODEL is required when LLM_API_KEY is set")
    base_url = os.environ.get("LLM_BASE_URL", "").strip().rstrip("/")
    if not base_url.startswith("https://"):
        raise RuntimeError("LLM_BASE_URL must be an https URL")
    return LLMSettings(api_key=api_key, model=model, base_url=base_url)


def validate_llm_settings() -> None:
    """Fail at startup on an invalid configuration."""
    get_llm_settings()


class OpenAICompatibleProvider:
    """Real ``LLMProvider`` over ``POST {base_url}/chat/completions``."""

    def __init__(
        self, settings: LLMSettings, client: httpx.AsyncClient | None = None
    ) -> None:
        self._settings = settings
        # Resolved at call time so building the provider creates nothing.
        self._client = client

    async def write_feedback_prose(self, prompt_input: FeedbackPromptInput) -> str:
        client = (
            self._client if self._client is not None else code_hosts.get_http_client()
        )
        body = {
            "model": self._settings.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                # Only the whitelisted input (RNF-BE-08).
                {
                    "role": "user",
                    "content": json.dumps(
                        asdict(prompt_input), default=str, ensure_ascii=False
                    ),
                },
            ],
            "response_format": {"type": "json_object"},
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
            "stream": False,
        }
        try:
            response = await client.post(
                f"{self._settings.base_url}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {self._settings.api_key}"},
                timeout=LLM_REQUEST_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError:
            raise LLMProviderError("llm_http_error") from None
        if not response.is_success:
            # ``from None`` keeps the chain empty, like the other branches.
            raise LLMProviderError("llm_http_error") from None
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise LLMProviderError("llm_invalid_response") from None
        if not isinstance(content, str):
            raise LLMProviderError("llm_invalid_response") from None
        return content
