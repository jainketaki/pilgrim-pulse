"""Response shapes of the API. FastAPI checks every reply against these."""
from datetime import datetime, timezone
from typing import Annotated, Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import AfterValidator, BaseModel

Utc = Annotated[datetime, AfterValidator(lambda d: d.astimezone(timezone.utc))]
Source = Literal["stackexchange", "youtube", "reddit"]
Intent = Literal["product_choice", "effectiveness", "cause", "how_to", "safety", "other"]
Category = Literal["hair_fall", "hair_growth"]
Level = Literal["low", "medium", "high"]
T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unreachable", "not_migrated"]
    checked_at: Utc


class RunError(BaseModel):
    step: str
    message: str


class Run(BaseModel):
    run_id: UUID
    trigger: Literal["schedule", "manual"]
    status: Literal["running", "succeeded", "partial", "failed"]
    started_at: Utc
    finished_at: Utc | None
    counters: dict[str, Any]
    errors: list[RunError]


class Signal(BaseModel):
    id: UUID
    source: Source
    canonical_url: str
    question_text: str
    normalized_text: str
    published_at: Utc
    collected_at: Utc
    provenance: dict[str, Any]


class Question(BaseModel):
    group_id: UUID
    canonical_question: str
    intent: Intent
    category: Category
    created_at: Utc
    mentions: int
    latest_at: Utc
    score: float
    rank: int
    content_recommended: bool
    example_urls: list[str]


class QuestionDetail(Question):
    signals: list[Signal]


class ShareOfVoice(BaseModel):
    run_id: UUID
    run_at: Utc
    model: str
    benchmark_version: int
    brand: str
    answers_mentioning: int
    answers_recommending: int
    total_questions: int
    failed_questions: int


class CitedSource(BaseModel):
    source: str
    answers_citing: int


class BenchmarkQuestion(BaseModel):
    question_id: str
    question_text: str
    version: int


class Visibility(BaseModel):
    share_of_voice: list[ShareOfVoice]
    cited_sources: list[CitedSource]
    benchmark: list[BenchmarkQuestion]


class Citation(BaseModel):
    url: str
    title: str | None


class BrandMention(BaseModel):
    brand: str
    mentioned: bool
    recommended: bool
    context: str | None


class AiAnswer(BaseModel):
    answer_id: UUID
    run_id: UUID
    model: str
    question_id: str
    question_text: str
    raw_answer: str | None
    status: Literal["ok", "failed"]
    error: str | None
    latency_ms: int
    citations: list[Citation]
    brand_mentions: list[BrandMention]
    asked_at: Utc


class TrustInsight(BaseModel):
    insight_id: UUID
    run_id: UUID
    concern_category: str
    supporting_group_ids: list[UUID]
    evidence_count: int
    evidence: list[Signal]
    severity: Level
    confidence: Level
    suggested_action: str
    created_at: Utc


class TrustInsights(Page[TrustInsight]):
    no_evidence: list[str]


class QuestionVisibility(BaseModel):
    question_id: str
    question_text: str
    answers: int
    pilgrim_answers: int
    top_competitor: str | None
    top_competitor_answers: int
    related_posts: int
    content_priority: int


class StrategyEvidence(BaseModel):
    type: Literal["consumer_post", "brand_page", "ai_answer"]
    text: str
    url: str | None


class StrategyItem(BaseModel):
    id: str
    concern: str
    basis: Literal["observed", "hypothesis"]
    confidence: Level
    priority: Level
    team: str
    consumer_posts: int | None
    evidence: list[StrategyEvidence]
    questions: list[QuestionVisibility]
    explanation: str
    business_action: str
    content_action: str
    kpi: str


class Strategy(BaseModel):
    reviewed_on: str
    window_days: int
    items: list[StrategyItem]
    opportunities: list[QuestionVisibility]


class ContentDraft(BaseModel):
    draft_id: UUID
    question_group_id: UUID
    run_id: UUID
    format: Literal["faq", "blog_section", "comparison"]
    title: str
    markdown: str
    evidence_links: list[str]
    origin: Literal["ai", "edited"]
    review_status: Literal["pending_review", "needs_changes", "approved", "rejected"]
    created_at: Utc


class Overview(BaseModel):
    signal_count: int
    question_group_count: int
    content_draft_count: int
    latest_run: Run | None
    pilgrim_visibility: list[ShareOfVoice]
