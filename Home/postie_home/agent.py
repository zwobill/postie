"""A one-turn hosted text comparison with optional request inspection."""

import asyncio
import json
import os
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

# Set before the first framework import. This CLI has no background diagnostics.
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"] = "1"
os.environ["PYDANTIC_AI_NO_BANNER"] = "1"
os.environ.pop(
    "OPENAI_LOG", None
)  # A shell's SDK debug setting can expose request text.

import httpx2
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.profiles.openai import OpenAIModelProfile
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.usage import UsageLimits

INSTRUCTIONS = (
    "You are Postie, a household assistant. Answer briefly in plain text. "
    "You cannot see this room, access personal records or operate devices."
)
PROVIDERS = {
    "openai": ("https://api.openai.com/v1/", "OPENAI_API_KEY"),
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "GEMINI_API_KEY",
    ),
}
TOKENS = 512
BUDGET = 20.0


def printable(text: str) -> bool:
    return all(
        c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Cs"} for c in text
    )


@dataclass(frozen=True)
class Question:
    provider: str
    model: str
    text: str

    def __post_init__(self):
        if self.provider not in PROVIDERS or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", self.model
        ):
            raise ValueError("Choose a known provider and its plain chat model ID.")
        if not self.text.strip() or len(self.text) > 1000 or not printable(self.text):
            raise ValueError("Enter 1–1000 characters of plain text.")

    def payload(self):
        body = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": INSTRUCTIONS},
                {"role": "user", "content": self.text},
            ],
        }
        if self.provider == "openai":
            body.update(max_completion_tokens=TOKENS, store=False)
        else:
            body.update(max_tokens=TOKENS)
        return body


class TurnError(Exception):
    """Only fixed failure codes leave the adapter."""


async def _run(model, text, settings):
    agent = Agent(model, instructions=INSTRUCTIONS, retries=0, name="postie")
    result = await agent.run(
        text,
        model_settings=settings,
        usage_limits=UsageLimits(request_limit=1, tool_calls_limit=0),
    )
    answer = result.output.strip()
    if (
        result.response.finish_reason not in ("stop", None)
        or not answer
        or len(answer) > 1200
        or not printable(answer)
    ):
        raise TurnError("invalid")
    return answer


async def fixture():
    """Exercise the real framework without weights, credentials or an HTTP client."""
    return await _run(
        TestModel(custom_output_text="Let's try a paper airplane."),
        "What can I make with a sheet of paper?",
        {},
    )


async def ask(
    question: Question,
    confirm: Callable[[str], bool] | None = None,
    *,
    transport=None,
    budget=BUDGET,
) -> str:
    """Submit one question. Cancel this task to discard the turn."""
    base, variable = PROVIDERS[question.provider]
    url = base + "chat/completions"
    approved = question.payload()
    if confirm is not None:
        preview = f"{question.provider}  {url}\n" + json.dumps(
            approved, ensure_ascii=False, indent=2
        )
        if confirm(preview) is not True:
            raise TurnError("denied")
    key = os.environ.get(variable)
    if not key:
        raise TurnError("missing " + variable)
    sent = False

    async def guard(request):
        nonlocal sent
        # Fail closed if a future SDK adds context or changes endpoints.
        if (
            sent
            or str(request.url) != url
            or request.method != "POST"
            or json.loads(request.content) != approved
        ):
            raise TurnError("denied")
        sent = True
        for field in ("OpenAI-Organization", "OpenAI-Project", "Cookie"):
            request.headers.pop(field, None)

    is_openai = question.provider == "openai"
    settings = {"max_tokens": TOKENS, "max_retries": 0}
    if is_openai:
        settings["openai_store"] = False
    try:
        async with (
            asyncio.timeout(budget),
            httpx2.AsyncClient(
                trust_env=False,
                follow_redirects=False,
                transport=transport,
                event_hooks={"request": [guard]},
                timeout=budget,
            ) as http,
        ):
            sdk = AsyncOpenAI(
                api_key=key,
                base_url=base,
                max_retries=0,
                http_client=http,
                timeout=budget,
            )
            model = OpenAIChatModel(
                question.model,
                provider=OpenAIProvider(openai_client=sdk),
                profile=OpenAIModelProfile(
                    openai_system_prompt_role="system",
                    openai_chat_supports_max_completion_tokens=is_openai,
                ),
            )
            return await _run(model, question.text, settings)
    except TimeoutError:
        raise TurnError("timeout") from None
    except TurnError:
        raise
    except Exception:  # noqa: BLE001 - redact third-party error bodies at the adapter boundary
        # SDK exceptions can contain body text. Never print or store them.
        raise TurnError("unavailable") from None
