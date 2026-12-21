# Pilgrim Pulse architecture

Pilgrim Pulse connects two kinds of evidence for the hair fall and hair growth category. Public discussions show what people ask. A separate set of fixed buyer questions measures how often AI answers name Pilgrim and five competitors. The team can inspect the underlying records before deciding which communication gaps deserve attention.

**For a demonstration**, start with the [GEO lifecycle](diagrams/geo-lifecycle.md), open a gap in AI visibility, inspect the supporting answers and posts, then review a draft. Finish with the [baseline](../output/GEO_IMPACT_REPORT.md). No publication or organic lift is established.

![Evidence review and proposed validation cycle](diagrams/geo-lifecycle.svg)

## Diagram guide

Each page contains GitHub-compatible Mermaid source and interpretation notes. The SVG links open standalone diagrams for slides or zooming.

| Question | Mermaid and notes | Presentation |
|---|---|---|
| Which decisions still need people? | [GEO lifecycle](diagrams/geo-lifecycle.md) | [SVG](diagrams/geo-lifecycle.svg) |
| What runs where? | [System architecture](diagrams/system.md) | [SVG](diagrams/system.svg) |
| Who can use it? | [Use cases](diagrams/use-cases.md) | [SVG](diagrams/use-cases.svg) |
| What happens each week? | [Workflow](diagrams/workflow.md) | [SVG](diagrams/workflow.svg) |
| What crosses the system boundary? | [Level 0 data flow](diagrams/context.md) | [SVG](diagrams/context.svg) |
| How does evidence reach a view? | [Level 1 data flow](diagrams/data-flow.md) | [SVG](diagrams/data-flow.svg) |
| When does the API return? | [Execution sequence](diagrams/sequence.md) | [SVG](diagrams/sequence.svg) |
| What persists between runs? | [Entity relationships](diagrams/storage.md) | [SVG](diagrams/storage.svg) |
| What would run on Render? | [Deployment](diagrams/deployment.md) | [SVG](diagrams/deployment.svg) |

## Implementation status

This snapshot uses the repository and the [21 December 2026 build log](../BUILD_LOG.md). Verification below refers to recorded runs. No new benchmark or deployment was initiated for this documentation.

| Status | Evidence and limits |
|---|---|
| Verified in recorded runs | Stack Exchange collection, Supabase PostgreSQL through the pooler, Gemini and Groq answers, Groq web search and API reads. The second Supabase run found 65 duplicates and no new posts. |
| Implemented | React dashboard, FastAPI reads and guarded background trigger, Python CLI, source-linked drafts, editorial loader, trust rules, strategy reporting and exports. |
| Configured | [Weekly Actions workflow](../.github/workflows/weekly.yml) with Monday scheduling and manual dispatch. A successful scheduled production cycle is unverified. The [CI workflow](../.github/workflows/ci.yml) is separate. |
| Disabled | YouTube client exists. A working key did not establish permitted ingestion and the log records no collected comments. Gemini Google Search grounding is off following rate limits. |
| Outside the pipeline | Reddit Devvit was initialized separately. Reddit ingestion is unauthorized and has no provider implementation. Leave it disabled. Manual web research and the supplied-context experiment do not enter the benchmark. |
| Planned | Render remote Docker deployment, real-world publication and subsequent impact validation. A Blueprint and a Dockerfile alone do not establish service availability. |

The recorded Stack Exchange sample is global, dates from 2011–2023 and has no Pilgrim-specific posts. Treat trust matches as category signals. They cannot establish current Indian buyer sentiment or verified complaints against the brand.

## Runtime boundaries

The [React entry point](../frontend/src/main.tsx) mounts the [hash-based shell](../frontend/src/views/App.tsx). Views use a [typed fetch helper](../frontend/src/lib/api.ts) with cancellation, a 60-second timeout and explicit retry. Vite proxies local API calls. The production [FastAPI factory](../backend/app/api/__init__.py) mounts the built dashboard at the root when present. There is no push channel. A new request reads current results.

| Dashboard view | GET paths relative to `/api` | What the user can verify |
|---|---|---|
| Overview | `/overview`, `/runs` | Counts, source outcomes, run errors and newest available share per model. A model's last valid measurement may predate the latest run. |
| Questions | `/questions`, `/questions/{group_id}` | Sort, filter and open a group to trace its members. Source filtering selects groups containing that source. |
| AI visibility | `/visibility`, `/visibility/answers`, `/strategy` | Model-specific brand counts, trends, answer text, search sources and gaps. |
| Content Studio | `/content` | Review status, origin, source links and Markdown. Copy and individual Markdown downloads happen in the browser. |
| Trust and actions | `/trust-insights`, `/strategy` | Theme evidence, zero-evidence categories and dated recommendations with live counts. |

The [router](../backend/app/api/routes.py) also exposes `GET /api/exports/questions`, `GET /api/exports/share-of-voice` and `GET /api/health`. Health checks connectivity and applied migrations. The legacy `/api/v1/health` alias supports the proposed Render check. See the [API contract](API_CONTRACT.md) for parameters and response shapes.

### Starting and observing a run

| Entry | Authorization and execution | Result |
|---|---|---|
| Actions | Cron `30 3 * * 1` (Monday 03:30 UTC, 09:00 IST) or authorized workflow dispatch. The runner invokes the CLI directly. | Exports to `output/` and attempts to commit and push changes if present. A concurrency group serializes workflow runs. Job timeout is 30 minutes. |
| Local CLI | A process with database credentials invokes [app.pipeline](../backend/app/pipeline/__main__.py). It applies migrations and reserves a run. | Synchronous execution. Files are written only with `--output`. |
| HTTP | `POST /api/pipeline/run` checks the bearer secret, reserves a manual run and returns 202. FastAPI BackgroundTasks executes in the web process. | Inspect `/api/runs` for completion. This path writes database results without repository files. |

Read endpoints have no application-level user roles. Keep `PIPELINE_SECRET`, `DATABASE_URL` and provider credentials out of browser code. The POST returns 503 if unconfigured, 401 for invalid authorization, 409 for an active run or 429 with Retry-After during the manual cooldown. The default 30-minute cooldown applies to HTTP starts and considers previous manual runs. CLI starts do not request this check.

[Run admission](../backend/app/services/runs.py) uses a partial unique index across processes. A later start can mark a stale running row failed after the configured time limit plus 15 minutes. The default 20-minute budget is checked before benchmark work and draft generation. It does not forcibly cancel in-flight requests. Run-level history is updated in a finally block. Individual stage transactions can survive a later failure.

## Evidence and measurement

### From a public question to a group

1. The [Stack Exchange provider](../backend/app/providers/stackexchange.py) queries six sites through the official API with one worker per site. It cleans HTML, tests title relevance and retains canonical links, bounded text, timestamps and provenance without author fields.
2. Collection collapses repeated external IDs within each source batch. [Signal storage](../backend/app/services/signals.py) refreshes a known source and ID or inserts a new row. A separate unique URL constraint prevents duplicate URLs. The text hash is indexed but non-unique. Two different posts can have identical wording.
3. After pruning off-topic records, [grouping](../backend/app/services/grouping.py) uses normalized TF-IDF unigrams and bigrams, average-linkage cosine clustering and a RapidFuzz token-sort threshold of 94 for near-duplicates. A representative member supplies the title. Membership is rebuilt transactionally and the strongest unused prior overlap preserves a group ID where possible.
4. The [ranking view](../backend/app/migrations/003_ranking.sql) gives a new post weight 1. The variable 80% halves every 180 days and 20% remains. Rank uses the rounded score, mentions, public views and then question text. Draft eligibility requires rank 15 or better, at least two posts and passage through topic exclusions.

### Trust, visibility and strategy use different evidence

[Trust matching](../backend/app/services/trust.py) runs **before** the benchmark. It checks ingredient transparency, brand-origin confusion, advertising credibility, affordability, inclusive haircare and product dissatisfaction. Only matched themes get rows. The API reads the newest run containing insights, resolves still-present signal IDs, returns up to five examples and lists absent themes separately. Confidence thresholds are under 3, 3–9 and at least 10 matches. Severity is an editorial assessment.

The [versioned seed](../backend/app/migrations/002_benchmark_v1.sql) contains 20 brand-neutral questions. A wording change requires a new version. [Model workers](../backend/app/services/visibility.py) run concurrently and ask questions sequentially within each model. These are [configuration defaults](../backend/app/config.py), subject to supplied credentials.

| Model | Search mode | Questions | Pause between questions |
|---|---|---:|---:|
| Gemini 3.5 Flash Lite | Memory | 20 | 7 s |
| Groq gpt-oss-120b | Memory | 20 | 20 s |
| Groq gpt-oss-20b | Required browser search | First 8 | 75 s |

The [HTTP helper](../backend/app/providers/http.py) allows three attempts for transport errors and HTTP 429, 500, 502, 503 or 504. It backs off for one then two seconds or honors a numeric Retry-After up to 30 seconds. The default timeout is 30 seconds. [AI clients](../backend/app/providers/ai.py) use 60 seconds for regular calls and 90 for Groq search.

**Share of voice** equals valid answers naming a brand divided by valid answers for the same run, model and version. [Brand rules](../backend/app/services/brands.py) evaluate Pilgrim, Minimalist, Mamaearth, The Derma Co, Plum and WOW Skin Science independently. Multiple brands can appear in one answer. Recommendation uses praise and criticism keywords. Search pages indicate returned sources, without proving reliance on a particular page.

A failed call produces an error row without mentions. Deadline skips produce counters without answer rows. With no valid answers there is no measured share. The [build log](../BUILD_LOG.md) records 43 valid responses out of 48 attempts in the second Supabase run. For that run the web-search denominator was five. Compare the same model, search mode, version and matched questions over time. Two same-day runs cannot establish a weekly trend.

[Strategy reporting](../backend/app/services/strategy.py) joins [analyst-written recommendations](../backend/app/strategy.json) to live counts at read or export time. Per active question it pools valid answers from non-running runs in a 35-day window. Up to 70 points come from the positive gap between the leading competitor and Pilgrim divided by valid answers. Up to 30 come from related posts, capped at five. This opportunity score is distinct from the consumer group rank that drives the writer.

## Drafts and deliverables

The [writer](../backend/app/services/drafts.py) prefers Groq, selecting Gemini when only its key is available. It considers up to three eligible groups, preferring product and routine questions and skipping groups with an existing draft unless all need changes. It uses up to eight recent posts per group. Code appends the stored discussion URLs. A wording flag triggers one rewrite. Persistent flags produce `needs_changes`. Human brand, medical and legal review remains necessary.

The separate [editorial loader](../backend/app/editorial.py) validates every discussion link against grouped signals. The first link selects the group. Edited drafts can be updated in place alongside AI drafts. The [export service](../backend/app/services/exports.py) selects up to three pending-review or approved drafts, preferring edited ones. Old draft files are removed only when replacements exist.

| Deliverable | Interpretation |
|---|---|
| [Questions](../output/questions.csv) | Top 30 current groups with up to five example URLs each. |
| [Share of voice](../output/share_of_voice.csv) | Historical counts with UTC dates. Use the API for run IDs, exact times, versions and failures. |
| [Strategy](../output/strategic_recommendations.md) and [drafts](../output/content/) | CLI export snapshots. An exported draft may still await review. |
| [Public web research](../output/PUBLIC_WEB_RESEARCH.md) and [impact report](../output/GEO_IMPACT_REPORT.md) | Separately maintained evidence and baseline. The [simulation](../backend/experiments/geo_simulation.py) supplies content directly to a model and cannot demonstrate organic discovery. |

Recoverable collection, retention, model or writing problems produce a partial run. Unexpected exceptions mark execution failed when the database remains reachable. File writing follows finalization. Check the workflow result separately from the stored run status.

For setup see the [root README](../README.md). For schema constraints and hosting details see [storage](diagrams/storage.md) and [deployment](diagrams/deployment.md).
