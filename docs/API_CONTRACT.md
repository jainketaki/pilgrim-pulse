# API contract v1

Base path `/api/v1`. JSON, snake_case, UTC ISO-8601 timestamps, UUID ids.
Lists return `{"items": [...], "total": n}` and accept `limit` (1-100, default 30) and `offset`.
Errors return `{"error": {"code": "not_found", "message": "..."}}` with 401, 404, 409, 422 or 503.
Unknown values are `null`; the API never substitutes placeholder data.

| Method | Path | Returns |
|---|---|---|
| GET | `/health` | `{status, database, last_successful_run_at}` |
| GET | `/overview` | latest run, signal and group counts, Pilgrim share, source statuses |
| GET | `/question-groups?theme=&source=&sort=score\|mentions\|latest` | `QuestionGroup` list |
| GET | `/question-groups/{id}` | `QuestionGroup` plus `signals: Signal[]` |
| GET | `/share-of-voice?model=&benchmark_version=` | `ShareOfVoiceRow` list |
| GET | `/benchmark/questions` | current version and its fixed questions |
| GET | `/ai-answers?run_id=&model=&brand=` | `AiAnswer` list |
| GET | `/citations?run_id=&model=` | `{domain, answers_citing, is_brand_site}` list |
| GET | `/content-drafts` | `ContentDraft` list |
| GET | `/trust-insights` | `TrustInsight` list |
| GET | `/runs` | `Run` list |
| POST | `/runs` | 202 `Run`; needs `Authorization: Bearer <ADMIN_TOKEN>`; 409 if one is active |
| GET | `/exports/questions.csv`, `/exports/share_of_voice.csv` | CSV |

## Types
```ts
type Source = "stackexchange" | "youtube" | "reddit";
type SourceStatus = { source: Source; status: "ok" | "failed" | "disabled" | "not_configured";
  fetched: number; inserted: number; duplicates: number; error: string | null };
type Run = { id: string; trigger: "schedule" | "manual"; status: "running" | "succeeded" | "partial" | "failed";
  started_at: string; finished_at: string | null; sources: SourceStatus[]; error: string | null };
type Signal = { id: string; source: Source; url: string; excerpt: string; posted_at: string; collected_at: string };
type QuestionGroup = { id: string; question: string; theme: string | null; mentions: number;
  latest_date: string; score: number; example_urls: string[]; content_recommended: boolean; recommendation_reason: string | null };
type ShareOfVoiceRow = { run_id: string; run_date: string; model: string; benchmark_version: string; brand: string;
  answers_mentioning: number; total_questions: number; failed_questions: number };
type AiAnswer = { id: string; run_id: string; model: string; question: string; answer: string | null;
  brands_mentioned: string[]; cited_urls: string[]; status: "ok" | "failed"; asked_at: string };
type ContentDraft = { id: string; group_id: string; format: "faq" | "blog_section" | "comparison"; title: string;
  markdown: string; source_urls: string[]; claims_check: "passed" | "needs_review"; created_at: string };
type TrustInsight = { theme: string; signal_count: number; evidence_status: "none" | "weak" | "supported";
  recommendation: string | null; signals: Signal[] };
```

## Definitions
- **mentions**: distinct source signals in a group.
- **score**: mentions weighted by recency; the formula lives in one backend function.
- **total_questions**: benchmark questions that got a valid answer in that run and model.
- **share of voice**: `answers_mentioning / total_questions`. Brands can overlap, so shares need not sum to 100%.
- **evidence_status**: `none` for 0 keyword matches, `weak` for 1-9, `supported` for 10 or more.
- **deduplication**: unique `(source, external_id)`; RapidFuzz keeps near-identical
  wording in one group. The same question from two people counts as two mentions.

## CSV columns (fixed by the assignment)
- `questions.csv`: `group_id,question,mentions,latest_date,example_urls`
- `share_of_voice.csv`: `run_date,model,brand,answers_mentioning,total_questions`
