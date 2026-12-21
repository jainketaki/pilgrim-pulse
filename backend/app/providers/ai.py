"""Thin clients for the AI services. Each returns the answer and any web sources the provider reports."""
from collections.abc import Callable
from dataclasses import dataclass, field

from ..config import Settings
from .http import ExternalError, request_json


@dataclass
class Answer:
    text: str
    citations: list[dict] = field(default_factory=list)  # [{url, title}]


@dataclass(frozen=True)
class Model:
    """A model to measure, with its own pace and question limit where the free allowance is small."""
    ask: Callable[[str], Answer]
    pause: float | None = None
    max_questions: int | None = None

    def __call__(self, prompt: str) -> Answer:
        return self.ask(prompt)


def ask_gemini(settings: Settings, prompt: str, search: bool = False) -> Answer:
    body: dict = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0}}
    if search:
        body["tools"] = [{"google_search": {}}]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    data = request_json("POST", url, service="Gemini", timeout=60, json=body,
                        headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value()})
    candidate = (data.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in candidate.get("content", {}).get("parts", [])).strip()
    if not text:
        raise ExternalError("Gemini: empty answer")
    chunks = [c["web"] for c in candidate.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in c]
    # Google returns redirect links; the title carries the publisher's domain.
    return Answer(text, [{"url": c["uri"], "title": c.get("title")} for c in chunks if c.get("uri")])


def ask_groq(settings: Settings, prompt: str) -> Answer:
    data = request_json("POST", "https://api.groq.com/openai/v1/chat/completions", service="Groq", timeout=60,
                        headers={"Authorization": f"Bearer {settings.groq_api_key.get_secret_value()}"},
                        json={"model": settings.groq_model, "temperature": 0, "seed": 7,
                              "messages": [{"role": "user", "content": prompt}]})
    text = ((data.get("choices") or [{}])[0].get("message", {}).get("content") or "").strip()
    if not text:
        raise ExternalError("Groq: empty answer")
    return Answer(text)  # This model answers from memory, so it has no citations.


def searched_pages(message: dict) -> list[dict]:
    """The pages Groq's search tool returned for this answer, without repeats."""
    pages = {}
    for tool in message.get("executed_tools") or []:
        for page in (tool.get("search_results") or {}).get("results") or []:
            if str(page.get("url", "")).startswith(("http://", "https://")):
                pages.setdefault(page["url"], {"url": page["url"], "title": page.get("title")})
    return list(pages.values())


def ask_groq_search(settings: Settings, prompt: str) -> Answer:
    data = request_json("POST", "https://api.groq.com/openai/v1/chat/completions", service="Groq search", timeout=90,
                        headers={"Authorization": f"Bearer {settings.groq_api_key.get_secret_value()}"},
                        json={"model": settings.groq_search_model, "temperature": 0, "seed": 7, "reasoning_effort": "low",
                              "tools": [{"type": "browser_search"}], "tool_choice": "required",
                              "messages": [{"role": "user", "content": prompt}]})
    message = (data.get("choices") or [{}])[0].get("message", {})
    text = (message.get("content") or "").strip()
    if not text:
        raise ExternalError("Groq search: empty answer")
    return Answer(text, searched_pages(message))


def configured_models(settings: Settings) -> dict:
    """Model name -> function that answers a prompt."""
    models = {}
    if settings.gemini_api_key.get_secret_value():
        models[settings.gemini_model] = lambda prompt: ask_gemini(settings, prompt, settings.gemini_search)
    if settings.groq_api_key.get_secret_value():
        models[settings.groq_model] = Model(lambda prompt: ask_groq(settings, prompt), settings.groq_seconds_between_calls)
        if settings.groq_search_model:
            models[f"{settings.groq_search_model} + web search"] = Model(
                lambda prompt: ask_groq_search(settings, prompt), settings.groq_search_seconds_between_calls,
                settings.groq_search_questions)
    return models
