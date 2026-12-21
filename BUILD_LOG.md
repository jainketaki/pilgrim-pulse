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

## 2026-12-21: live runs on Supabase

**Checked first**
| Item | Result | Decision |
|---|---|---|
| Supabase | PostgreSQL 17.12, reached through the pooler | All four migrations applied |
| `gemini-2.5-flash-lite` | 404, closed to new users | Replaced by `gemini-3.5-flash-lite` |
| Gemini with Google search | 429 on all five models tried | Off (`GEMINI_SEARCH=false`). Gemini answers from memory |
| Groq `openai/gpt-oss-120b` | Works. 100 requests a day, 8,000 tokens a minute | Used without web search |
| Groq `openai/gpt-oss-20b` with `browser_search` | Works and returns page addresses. About 9,000 tokens a question | Used for the first 8 questions only |
| YouTube key | Works | No comments collected, see below |

**Why YouTube is off.** YouTube's developer policies say not to aggregate API data across channels (III.E.2.a) or use it
to create new data or metrics (III.E.4.h). Counting, grouping and ranking comments does both.
**Lemmy** was tested and left out: its robots.txt disallows search, results were mostly news and jokes, and some
communities copy Reddit posts, which would go around our Reddit rule.

**Results**
| | Run 1 (10:08 pm IST) | Run 2 (10:19 pm IST) |
|---|---|---|
| Status | Succeeded | Partial |
| Posts | 65 new | 0 new, 65 duplicates |
| Valid AI answers | 48 of 48 | 43 of 48 |
| Pilgrim, Gemini | 7 of 20 | 5 of 18 |
| Pilgrim, gpt-oss-120b | 0 of 20 | 0 of 20 |
| Pilgrim, gpt-oss-20b with web search | 1 of 8 | 1 of 5 |

The five failures in run 2 were two Gemini 503s and three Groq 429s. They are left out of the totals.
On questions answered in both runs, Pilgrim's totals did not change for any model.
**Cost:** nothing paid. Only free plans were used.

**Decisions**
- Ranking ties go to the most viewed posts. Content is not recommended for drugs, surgery or medical conditions.
- The next topic to write about is chosen by visibility gap (70%) and related consumer posts (30%), not mentions alone.
- The three exported drafts were rewritten and fact-checked in `backend/editorial`. A loader refuses any source
  discussion that is not a stored post. They are stored beside the AI drafts, which are kept.
- The written analysis is in `backend/app/strategy.json` with a review date. Its counts are read live.
- Two runs on one day give two sets of rows in `share_of_voice.csv`, because the assignment fixes its columns. The
  database and API keep them apart by `run_id` and time.
- `ADMIN_TOKEN` is now `PIPELINE_SECRET`.

**Bugs found and fixed**
- `DATABASE_URL` had been pasted with a Markdown link inside it.
- One AI draft said hair grows 0.5 cm a month (it is about 1 cm). It was rejected, and drafts may no longer state such figures.
- Trust rules matched "add other ingredients like honey" as a transparency concern and missed "is it really needed?".
- Tables in drafts showed as plain text, and the trend chart hid the first run's time.

**Verified:** 80 backend tests, lint, build, all API routes against Supabase, and screenshots of four dashboard views.

**Limitations**
- Consumer posts come from Stack Exchange only. They date from 2011 to 2023, are global, and none is about Pilgrim.
  Recent Indian posts need Reddit or another authorized source.
- The answers of two models come from memory and are not live search rankings.
- Drafts need a brand, medical and legal review.
- The Docker image and GitHub workflows have not been run. Docker is not installed on this machine.

## 2026-12-21: impact report, simulation and web research

**Decisions**
- `output/GEO_IMPACT_REPORT.md` labels every number as measured, variation, simulation or target. It claims no improvement,
  because nothing has been published.
- The simulation is kept out of the database and the CSV. Pilgrim went from 0 to 4 of 4 answers when we supplied text about it,
  which is expected. The model also invented prices and study lengths, which is the useful result.
- `output/PUBLIC_WEB_RESEARCH.md` was researched by hand. Only pages allowed by robots.txt were opened. Shop reviews and one
  complaint were seen only in search summaries, are marked low confidence, and are not used in the drafts.
- No Reddit page was opened or stored. Reddit's external data access is still not authorized.
- Findings from official pages appear in the dashboard as existing "Brand website" evidence, so the API and database are unchanged.

**Main finding:** Pilgrim's product page advertises less hair fall in 14 days, while its blog says 12 to 16 weeks, with more shedding
often seen at first.

**Bugs found and fixed**
- Backend tests failed on GitHub's Linux machine: the test database address ends with a socket path there, and replacing the
  database name broke it. CI passes since commit 26b4a64.
- The medical wording filter rejected a draft for the word "guarantee" in a refund sentence and a link. The draft was reworded and
  the filter was left as it is.

**Verified:** 81 backend tests. `questions.csv` and `share_of_voice.csv` were identical before and after the export.

## 2026-12-21: new dashboard design and architecture docs

- The dashboard has a new look, made separately with Pilgrim's logo and colours. API calls and data are unchanged. The overview now
  shows the latest run's status and finish time, which it already loaded.
- Architecture guide and nine diagrams are in `docs/`. Table names and keys were compared with the migrations.
- **Bug fixed:** narrow table columns in drafts split words in the middle.
- **Verified:** all five pages with Supabase data at desktop and mobile width, with no console errors or sideways scrolling, and
  downloads of the three edited drafts.
