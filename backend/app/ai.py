"""Thin clients for the two AI services. Both return the answer and the sources it cited."""
from dataclasses import dataclass, field

from .config import Settings
from .http import ExternalError, request_json


@dataclass
class Answer:
    text: str
    urls: list[str] = field(default_factory=list)
    domains: list[str] = field(default_factory=list)


def ask_gemini(settings: Settings, prompt: str, search: bool = True) -> Answer:
    body: dict = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0}}
    if search:
        body["tools"] = [{"google_search": {}}]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    data = request_json("POST", url, service="Gemini", timeout=60, json=body,
                        headers={"x-goog-api-key": settings.gemini_api_key})
    candidate = (data.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in candidate.get("content", {}).get("parts", [])).strip()
    if not text:
        raise ExternalError("Gemini: empty answer")
    chunks = [c["web"] for c in candidate.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in c]
    # Google returns redirect links; the title carries the publisher's domain.
    return Answer(text, [c["uri"] for c in chunks if c.get("uri")],
                  sorted({c["title"].lower().removeprefix("www.") for c in chunks if c.get("title")}))


def ask_groq(settings: Settings, prompt: str) -> Answer:
    data = request_json("POST", "https://api.groq.com/openai/v1/chat/completions", service="Groq", timeout=60,
                        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                        json={"model": settings.groq_model, "temperature": 0, "seed": 7,
                              "messages": [{"role": "user", "content": prompt}]})
    text = ((data.get("choices") or [{}])[0].get("message", {}).get("content") or "").strip()
    if not text:
        raise ExternalError("Groq: empty answer")
    return Answer(text)  # This model answers from memory, so it has no citations.


def configured_models(settings: Settings) -> dict:
    """Model name -> function that answers a prompt."""
    models = {}
    if settings.gemini_api_key:
        models[settings.gemini_model] = lambda prompt: ask_gemini(settings, prompt)
    if settings.groq_api_key:
        models[settings.groq_model] = lambda prompt: ask_groq(settings, prompt)
    return models
