# Build log

## 2026-12-21: foundation
**Inspected:** the assignment ZIP contains only `brief.md`. No dataset was supplied.

**Source probe (real HTTP requests):**
| Source | Result | Decision |
|---|---|---|
| Stack Exchange API | 200, relevant hair questions, some off-topic | Use, with a relevance filter |
| YouTube Data API | 403 without a key | Use once a key is supplied |
| Lemmy search | 200, mostly unrelated | Excluded |
| Mastodon hashtag | 200, much promotion and spam | Excluded |
| Bluesky search | 403 / connection reset | Excluded |
| Reddit | Not requested | Disabled pending authorization |

**Decisions**
- API contract written before implementation.
- Failed AI calls are excluded from the denominator and shown separately.

**Bugs found by reading the first live results, and fixes**
- Animal posts passed the topic filter: excluded animal terms.
- Scores of old posts rounded to 0: 20% of a mention's weight no longer fades.
- The shared word "hair" merged unrelated questions: it is ignored when grouping.
- Posts stored before a filter fix stayed in the database: stored posts are now re-filtered every run.
- Screenshots showed list order disagreeing with the stated rank on ties: one shared tie-break now.
- "Supported" after 3 keyword matches overstated the evidence: the bar is now 10.

**Verified live:** two runs on Stack Exchange. Run 1 inserted 80 posts; run 2 inserted 0 and found 80 duplicates.

**Model choice (from provider docs):** Groq's Llama and Compound models are past their shutdown dates, so
`openai/gpt-oss-120b` is used without web search. Gemini 3.8 Flash has no free search grounding;
`gemini-2.5-flash-lite` reportedly does (to be confirmed with a key).

**Limitations**
- YouTube data may be kept for 30 days only, so comments are re-checked and removed when gone.
- Stack Exchange is global and often old, so it does not represent Indian shoppers by itself.
- No API keys or hosted database are configured yet, so no AI visibility has been measured.

## 2026-12-21: backend foundation (API v2)

**Inspected again:** still no dataset in the ZIP or repository, so no `data/` folder was created.

**Changed**
- Split the backend into config, database, providers, services, pipeline and API packages.
- Replaced the single schema file with numbered migrations covering the nine requested tables.
- Moved routes from `/api/v1` to `/api` with new field names (see `docs/API_CONTRACT.md`).

**Decisions**
- `content_hash` is indexed but not unique: two people using the same words are two mentions. Duplicates are
  blocked by unique `(source, external_id)` and `canonical_url`.
- Mentions, score and rank live in one database view, so the API and CSV cannot disagree.
- Insights store post IDs, not copied text, so deleted YouTube comments disappear from them too.
- Row level security is on for every table with no policies. The backend uses a direct connection, so the
  Supabase service-role key is not needed anywhere.
- One active run is enforced by a unique index. Runs have a time limit, and manual runs have a cooldown.
- The migrations use a new local database, `pilgrim_pulse`. The earlier local data was left untouched.

**Bugs found and fixed**
- Grouping would have crashed if every question contained only common words (found by review; now tested).
- Timings showed 0 ms on Windows: switched to a finer clock.

**Verified:** see the commit for this phase. 67 tests passed, 21 of them on real PostgreSQL 16. Run as separate
processes: migrations, two live pipeline runs (76 new posts, then 0 new and 76 duplicates), all GET routes,
401 and 429 on the trigger, and 503 followed by recovery when PostgreSQL was stopped and restarted.

**Limitations**
- Not yet tested on Supabase, because no `DATABASE_URL` has been supplied.
- Gemini, Groq and YouTube have not been called for real, because no keys have been supplied.
- The dashboard still calls `/api/v1` and will show errors until it is updated in the frontend phase.

## 2026-12-21: dashboard moved to API v2

This resolves the limitation above about the dashboard still calling `/api/v1`.

**Changed**
- All calls use the `/api` routes and new response shapes. `VITE_API_BASE_URL` sets a separate API address.
- Content Studio: Markdown preview, raw view, copy, download and evidence links.
- Clear messages for outages, failed providers, partial runs, active runs and missing AI data.

**Decisions**
- `react-markdown` shows drafts because it does not run raw HTML written by an AI model.
- Exports are fetched first, so a server error appears on the page instead of being saved as a file.

**Verified:** build and lint pass, and 68 browser checks passed in Microsoft Edge, including stopping and
restarting PostgreSQL. Charts and drafts were checked with made-up answers in a separate throwaway database,
because no real AI data exists yet. None of it is in this repository.

**Limitations**
- The browser checks were run from a temporary script and are not part of the repository or CI.
- The Docker image and the GitHub workflows have not been run yet.
