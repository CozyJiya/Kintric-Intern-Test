"""Pluggable language-model providers.

Each provider has one job: send (system prompt, question) and return the
model's JSON reply as text. All checking happens in answer.py, so swapping
providers can't weaken the safety rules.

Pick a provider by setting ONE key in .env (see .env.example). The SDK for a
provider is imported only when that provider is used, so offline mode needs
no installs at all.
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

DEFAULT_MODELS = {
    "anthropic": "claude-opus-5-5",
    "gemini": "gemini-3.5-flash",
    "openai": "gpt-4.1-mini",
}

JSON_REMINDER = (
    '\n\nReply with only a JSON object: {"status": "answered" | "partial" | "not_covered", '
    '"answer": string, "sections": [integers]}.'
)


def load_env(path: Path = ENV_PATH) -> None:
    """Minimal .env reader (KEY=VALUE lines) so we don't need python-dotenv.
    Real environment variables win over the file."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key, value)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, model: str):
        import anthropic  # pip install anthropic

        self.model = model
        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY

    def complete(self, system: str, question: str, schema: dict) -> str:
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=2000,
            system=system,
            messages=[{"role": "user", "content": question}],
            # Simple lookup task: low effort keeps it fast and cheap. The JSON
            # schema guarantees the reply parses.
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
            # If a safety classifier ever declines, retry on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("model declined the request")
        return next(b.text for b in response.content if b.type == "text")


class GeminiProvider:
    name = "gemini"

    def __init__(self, model: str):
        from google import genai  # pip install google-genai

        self.model = model
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def complete(self, system: str, question: str, schema: dict) -> str:
        from google.genai import types

        response = self.client.models.generate_content(
            model=self.model,
            contents=question,
            config=types.GenerateContentConfig(
                system_instruction=system + JSON_REMINDER,
                temperature=0,
                response_mime_type="application/json",
                response_json_schema=schema,
            ),
        )
        return response.text


class OpenAICompatibleProvider:
    """OpenAI, or anything speaking its API (Groq, OpenRouter, Ollama...)."""

    name = "openai"

    def __init__(self, model: str):
        from openai import OpenAI  # pip install openai

        self.model = model
        self.client = OpenAI(
            api_key=os.environ["OPENAI_API_KEY"],
            base_url=os.environ.get("OPENAI_BASE_URL") or None,
        )

    def complete(self, system: str, question: str, schema: dict) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system + JSON_REMINDER},
                {"role": "user", "content": question},
            ],
            # json_object (not json_schema) because most compatible servers support it.
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content or ""


PROVIDERS = {
    "anthropic": (AnthropicProvider, "ANTHROPIC_API_KEY"),
    "gemini": (GeminiProvider, "GEMINI_API_KEY"),
    "openai": (OpenAICompatibleProvider, "OPENAI_API_KEY"),
}


def provider_from_env():
    """Return a provider, or None for offline mode.

    LLM_PROVIDER picks one explicitly; otherwise the first key found wins.
    """
    load_env()
    choice = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if choice == "offline":
        return None
    if not choice:
        choice = next((name for name, (_, key) in PROVIDERS.items() if os.environ.get(key)), "")
        if not choice:
            return None
    if choice not in PROVIDERS:
        raise SystemExit(f"Unknown LLM_PROVIDER {choice!r}; use one of {', '.join(PROVIDERS)} or offline")
    cls, key = PROVIDERS[choice]
    if not os.environ.get(key):
        raise SystemExit(f"LLM_PROVIDER={choice} but {key} is not set (add it to .env)")
    model = os.environ.get("LLM_MODEL") or DEFAULT_MODELS[choice]
    try:
        return cls(model)
    except ImportError as exc:
        package = {"anthropic": "anthropic", "gemini": "google-genai", "openai": "openai"}[choice]
        raise SystemExit(f"{choice} needs its SDK: pip install {package}") from exc


def describe(provider) -> str:
    return f"{provider.name} / {provider.model}" if provider else "offline (no model, quotes the guide)"

