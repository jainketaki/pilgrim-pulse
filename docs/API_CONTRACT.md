# API contract v2

Base path `/api`. JSON, snake_case, UTC timestamps ending in `Z`, UUID IDs. The full machine-readable
version is at `/openapi.json` (browsable at `/docs`), generated from `backend/app/schemas.py`.

- Lists return `{"items": [...], "total": n}` and accept `limit` (1-100, default 30) and `offset`.
- Errors return `{"error": {"code": "not_found", "message": "..."}}`.
- Missing data is an empty list or `null`. If the database is down, routes return 503 and never sample data.

| Method | Path | Query options | Returns |
|---|---|---|---|
| GET | `/api/health` | | `Health`; 503 if the database is unreachable or not migrated |
| GET | `/api/overview` | | `Overview` |
| GET | `/api/questions` | `category`, `intent`, `source`, `sort=rank\|mentions\|latest` | list of `Question` |
| GET | `/api/questions/{group_id}` | | `Question` plus `signals: Signal[]` |
| GET | `/api/visibility` | `model`, `benchmark_version` (filter `share_of_voice` only) | `Visibility` |
| GET | `/api/visibility/answers` | `run_id`, `model`, `brand` (answers naming it) | list of `AiAnswer` |
| GET | `/api/trust-insights` | | `{items: TrustInsight[], total, no_evidence: string[]}` |
| GET | `/api/strategy` | | `Strategy` |
| GET | `/api/content` | | list of `ContentDraft` |
| GET | `/api/runs` | | list of `Run` |
| GET | `/api/exports/questions` | | `questions.csv` |
| GET | `/api/exports/share-of-voice` | | `share_of_voice.csv` |
| POST | `/api/pipeline/run` | | 202 `Run` |

`POST /api/pipeline/run` is the only route that changes data. It needs `Authorization: Bearer <PIPELINE_SECRET>`.
It returns 401 for a wrong secret, 409 while another run is active, 429 with `Retry-After` during the cooldown
between manual runs, and 503 if no secret is configured. Never put this secret in frontend code.

## Types

```ts
type Source = "stackexchange" | "youtube" | "reddit";
type Level = "low" | "medium" | "high";
type Health = { status: "ok" | "unavailable"; database: "ok" | "unreachable" | "not_migrated"; checked_at: string };
type Overview = { signal_count: number; question_group_count: number; content_draft_count: number;
  latest_run: Run | null; pilgrim_visibility: ShareOfVoice[] };  // newest measurement per model
type Question = { group_id: string; canonical_question: string;
  intent: "product_choice" | "effectiveness" | "cause" | "how_to" | "safety" | "other";
  category: "hair_fall" | "hair_growth"; created_at: string; mentions: number; latest_at: string;
  score: number; rank: number; content_recommended: boolean; example_urls: string[] };
type Signal = { id: string; source: Source; canonical_url: string; question_text: string; normalized_text: string;
  published_at: string; collected_at: string; provenance: Record<string, unknown> };
type Visibility = { share_of_voice: ShareOfVoice[]; cited_sources: { source: string; answers_citing: number }[];
  benchmark: { question_id: string; question_text: string; version: number }[] };
type ShareOfVoice = { run_id: string; run_at: string; model: string; benchmark_version: number; brand: string;
  answers_mentioning: number; answers_recommending: number; total_questions: number; failed_questions: number };
type AiAnswer = { answer_id: string; run_id: string; model: string; question_id: string; question_text: string;
  raw_answer: string | null; status: "ok" | "failed"; error: string | null; latency_ms: number;
  citations: { url: string; title: string | null }[];
  brand_mentions: { brand: string; mentioned: boolean; recommended: boolean; context: string | null }[];
  asked_at: string };
type TrustInsight = { insight_id: string; run_id: string; concern_category: string; supporting_group_ids: string[];
  evidence_count: number; evidence: Signal[]; severity: Level; confidence: Level; suggested_action: string;
  created_at: string };  // evidence holds at most the 5 newest posts
type ContentDraft = { draft_id: string; question_group_id: string; run_id: string;
  format: "faq" | "blog_section" | "comparison"; title: string; markdown: string; evidence_links: string[];
  origin: "ai" | "edited";  // edited drafts come first
  review_status: "pending_review" | "needs_changes" | "approved" | "rejected"; created_at: string };
type QuestionVisibility = { question_id: string; question_text: string; answers: number; pilgrim_answers: number;
  top_competitor: string | null; top_competitor_answers: number; related_posts: number;
  content_priority: number };  // counts cover valid answers in the last window_days
type Strategy = { reviewed_on: string; window_days: number; opportunities: QuestionVisibility[];  // highest content_priority first
  items: { id: string; concern: string; basis: "observed" | "hypothesis"; confidence: Level; priority: Level; team: string;
    consumer_posts: number | null;  // null when no consumer theme applies
    evidence: { type: "consumer_post" | "brand_page" | "ai_answer"; text: string; url: string | null }[];
    questions: QuestionVisibility[]; explanation: string; business_action: string; content_action: string; kpi: string }[] };
type Run = { run_id: string; trigger: "schedule" | "manual"; status: "running" | "succeeded" | "partial" | "failed";
  started_at: string; finished_at: string | null; counters: RunCounters; errors: { step: string; message: string }[] };
type RunCounters = {  // empty while running; a crashed run may have only some keys
  sources?: { source: Source; status: "ok" | "failed" | "disabled" | "not_configured"; fetched: number;
    inserted: number; duplicates: number; error: string | null }[];
  question_groups?: number; trust_insights?: number; content_drafts?: number;
  ai_answers?: Record<string, { ok: number; failed: number; skipped: number }> };  // key: model name
```

## Definitions

- **mentions**: distinct posts in a group. **score**: each post counts 1 when new; 80% of that halves every 180
  days and 20% never fades. Both, and **rank**, are defined only in the `question_group_stats` database view.
- **rank**: score to two decimals, then mentions, then total public views of the posts.
- **content_recommended**: rank 15 or better, at least 2 posts, and not about a prescription drug, surgery or a
  medical condition. Defined in the same view.
- **citations**: pages the provider reports for an answer. For the Groq web search model these are the pages its
  search returned, which is not proof that each page shaped the answer. Models without web search have none.
- **cited_sources**: the 20 websites that appear in the most answers, by domain.
- **content_priority**: 0-100 for a benchmark question. 70% is the gap between the most named competitor and Pilgrim
  as a share of valid answers, 30% is related consumer posts (full marks at 5).
- **model**: the provider's model name, with ` + web search` when it searches the web.
- **total_questions**: benchmark questions with a valid answer in that run. The web search model is asked only the
  first 8 of the 20, so compare its share with its own earlier runs, not with other models. Failed calls are counted separately
  and never as "not mentioned". Share of voice is `answers_mentioning / total_questions`.
- **recommended**: a keyword rule. A sentence naming the brand has praise and no criticism.
- **severity**: our editorial judgement of a concern, not a measurement. **confidence**: `low` under 3 matching
  posts, `medium` 3-9, `high` 10 or more.

## CSV columns (fixed by the assignment)

- `questions.csv`: `group_id,question,mentions,latest_date,example_urls`
- `share_of_voice.csv`: `run_date,model,brand,answers_mentioning,total_questions`

## Changes from v1

All paths moved from `/api/v1` to `/api`, and most field names changed. The dashboard in `frontend/` uses
v2. Only `/api/v1/health` remains, because `render.yaml` checks it.
