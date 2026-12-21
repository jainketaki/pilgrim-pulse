# Project status: Pilgrim Pulse

**Audited:** 21 December 2026, on commit `0d4ec34`, the last commit that changed the application.
**Method:** each claim was checked against the brief, the code, the live Supabase database, recorded test runs or GitHub. No pipeline run was started for this audit.

## 1. Executive summary

**The assignment.** Shoppers now ask AI assistants what to buy. Pilgrim's brand team needs to know what people ask about hair fall and hair growth, what content to create, and how often AI answers name Pilgrim compared with five competitors. The brief asks for an ongoing weekly system, not a one-off report.

**What was built.** Pilgrim Pulse collects public questions, groups and ranks them, asks AI models 20 fixed buyer questions, counts brand mentions, drafts content with source links, and shows the results in a dashboard. A weekly job is configured.

**Where it goes further.** A basic tracker says "you were not mentioned". Pilgrim Pulse also checks what rivals are praised for, what AI gets wrong about Pilgrim, what Pilgrim's own pages say, and which team could act on it.

**Status.** The system works locally against the live database, and CI passes. **It is not deployed, and the weekly schedule has never run.** These are the two main gaps.

## 2. Assignment compliance

| Requirement | Implementation | File or module | Evidence | Status | Remaining work |
|---|---|---|---|---|---|
| Recurring questions, grouped and ranked by frequency and recency | Text clustering, with a score that fades with age | `services/grouping.py`, `003_ranking.sql` | 65 posts in 36 groups | Completed and verified | None |
| Links to source discussions | Stored URL for every post | `services/signals.py`, `questions.csv` | Links in the CSV and dashboard | Completed and verified | None |
| Questions that are real, distinct and worth acting on | Real post titles, relevance filters | `services/text.py` | Real questions, but 23 of 36 groups hold one post, and some are off-brand, such as shaving or helmets | Partially completed | Recent Indian sources, brand manager review |
| Reddit and other forums | Stack Exchange is used. The pipeline can accept a Reddit provider | `providers/` | 65 Stack Exchange posts, no Reddit posts | Blocked | Reddit authorization |
| Which questions deserve content | Priority from visibility gap (70%) and related posts (30%) | `services/strategy.py` | Ranked list in the dashboard and `strategic_recommendations.md` | Completed and verified | None |
| Three best drafts | Edited and sourced Markdown | `backend/editorial/`, `output/content/` | Three files, checked in the dashboard | Completed and verified | See the next row |
| Drafts a brand team would publish | Wording filter, references, review notes | `services/drafts.py` | Waiting for review. The origin draft answers a question no collected post asked | Partially completed | Brand, medical and legal review |
| No medical claims | Automatic filter on every draft | `services/drafts.py` | Filter tests pass, and it blocked one of our own edits | Completed and verified | Human review still needed |
| Share of voice against five competitors, fixed questions | 20 versioned questions, six brands | `services/visibility.py`, `services/brands.py` | 91 valid answers | Completed and verified | None |
| Share of voice over time | Every run is kept | `pipeline_runs`, `ai_answers` | Two runs, 11 minutes apart | Partially completed | More weekly runs |
| Which sources AI models cite | Pages returned by the web search model | `providers/ai.py` | Sources for 13 answers. The other two models give none | Partially completed | Search for all questions and models |
| Stable measurement | Fixed questions, temperature 0, failures left out | `services/visibility.py` | Same result for all brands: Gemini 83%, gpt-oss-120b 93%, web search 77% | Partially completed | Repeat over several weeks |
| `questions.csv` | Top 30 groups, required columns | `services/exports.py` | 30 rows | Completed and verified | None |
| `share_of_voice.csv` | One row per run, model and brand | `services/exports.py` | 36 rows | Completed and verified | None |
| Runs on a schedule by itself | GitHub Actions, Mondays 09:00 IST | `.github/workflows/weekly.yml` | Active on GitHub, but no run exists | Implemented but unverified | Add three secrets, run once |
| Second run adds data without duplicates | Unique source and ID, unique URL | `001_foundation.sql` | Run 2 added 43 valid AI answers and no repeated posts (65 duplicates). The source had no new posts to add | Completed and verified | None |
| Live dashboard | React app served by FastAPI | `Dockerfile`, `render.yaml` | Works locally. Not deployed | Pending | Deploy on Render |
| Official or permitted access only | Official APIs. YouTube and Reddit are off | `config.py`, `BUILD_LOG.md` | Run records show both as disabled | Completed and verified | None |

## 3. Technical achievements

| Area | Actual result |
|---|---|
| Dashboard | 5 pages: Overview, Questions, AI visibility, Content Studio, Trust and actions. Filters, evidence links, charts, CSV and Markdown downloads, desktop and mobile layouts |
| Backend | Packages for API, database, providers, services and pipeline, plus an editorial loader |
| API | 12 read endpoints and 1 protected endpoint that starts a run, plus an older health address used by Render |
| Database | 9 data tables, 1 migration table and 1 ranking view on Supabase PostgreSQL. 4 migrations applied |
| Relationships | Posts belong to groups. Runs hold answers, insights and drafts. Answers hold brand mentions |
| Working integrations | Supabase, Stack Exchange, Gemini, Groq, Groq web search |
| AI models | Gemini 3.5 Flash-Lite, gpt-oss-120b, gpt-oss-20b with web search |
| Benchmark | 6 brands, 20 questions, version 1 |
| AI calls | 96 benchmark questions asked: 91 valid, 5 failed (2 Gemini, 3 web search) |
| Brand records | 546, which is 91 answers × 6 brands |
| Posts | 65, all unique, from Stack Exchange |
| Drafts stored | 9: 3 edited and 6 AI drafts, of which 1 is rejected and 1 needs changes |
| Tests | 81 passed locally: 55 unit and 26 on a real PostgreSQL server. Lint and build pass |
| CI | The first run failed because of a test address bug on Linux. The next three passed, including `0d4ec34` |
| Documentation | Architecture guide, 9 Mermaid diagrams, API contract, module guide, build log |

**Pipeline runs on Supabase**

| | Run 1 | Run 2 |
|---|---|---|
| Started, IST | 21 Dec, 10:08 pm | 21 Dec, 10:19 pm |
| Started by | Hand | Hand |
| Status | Succeeded | Partial |
| Posts | 65 new | 0 new, 65 duplicates |
| Valid answers | 48 of 48 | 43 of 48 |

**Security**
- Secrets come from environment variables. A scan of all tracked files found none, and `.env` is not tracked.
- Starting a run needs a secret of at least 16 characters. Only one run can be active, and manual runs have a cooldown.
- Row level security is on for the data tables with no public access rules.
- No author names or customer records are stored. Collected text is treated as untrusted.
- Read endpoints need no login, so anyone with the address can view the dashboard.

**Deliverables in `output/`:** `questions.csv`, `share_of_voice.csv`, three drafts in `content/`, `strategic_recommendations.md`, `GEO_IMPACT_REPORT.md`, `PUBLIC_WEB_RESEARCH.md` and `experiments/geo_simulation.json`.

## 4. Business achievements

### Observed

**Visibility, both runs**

| Model | Pilgrim | Most named brand |
|---|---|---|
| Gemini 3.5 Flash-Lite | 12 of 38 (32%) | Minimalist, 26 of 38 (68%) |
| gpt-oss-120b | 0 of 40 | Mamaearth, 35 of 40 (88%) |
| gpt-oss-20b + web search, first 8 questions | 2 of 13 (15%) | Mamaearth, 5 of 13 (38%) |

- **Stronger questions:** men's products and non-minoxidil serums (2 of 4 each), Redensyl serums (2 of 6).
- **Weaker questions:** four shampoo questions (0 of 20), routines (0 of 4), hair oil for growth (0 of 4), transparent brands (0 of 5).
- **Unsupported AI claims:** about 8 of 14 answers naming Pilgrim had at least one. Examples are Korean ginseng (5), a scent (3) and "FDA-approved" (2).
- **Conflicting product information:** less hair fall in 14 days on the product page, 12 to 16 weeks on the blog. The 100 ml pack has two prices.
- **Missing product information:** user percentages without a number of people that we could find. We found no link to the grievance page in the serum page.
- **Consumer trust:** 13 of 65 general haircare posts doubt product claims. None is about Pilgrim.

### Hypotheses

- Shoppers may be unsure whether Pilgrim is Korean or Indian. No collected post says so.
- Customers may be dissatisfied with results or support. Web search showed only a few single, unverified reports.
- Conflicting pages may be one reason AI models describe Pilgrim poorly. This has not been tested.

### Proposed

- **Recommendations:** nine, each with evidence, a team and a measure. None has been carried out.
- **Drafts:** a hair fall guide, a serum buying guide, and an origin and transparency FAQ.
- **Impact report:** baseline, run comparison and suggested 30, 60 and 90-day targets.
- **Public web research:** 12 findings with sources and confidence levels, kept apart from collected data.

**Controlled experiment:** when given our text, one model named Pilgrim in 4 of 4 answers instead of 0 of 4. This is expected, because we supplied the text. It is not a visibility gain. The model still invented prices and study lengths, so exact wording on published pages matters.

## 5. What makes this project different

| Step | What the system adds | Example |
|---|---|---|
| Consumer questions | Real posts with links | People doubt hair loss claims |
| AI visibility gaps | Pilgrim against the top rival, per question | Transparent brands: Pilgrim 0 of 5, Plum 4 of 5 |
| Evidence | Checks AI answers against official pages | Pilgrim already prints its ingredient percentages |
| Consumer trust | Six themes, including those with no evidence | Origin confusion shows 0 posts |
| Business improvements | An action with a team and a measure | Correct the blog that credits only a rival for transparency |
| Content strategy | Drafts for the largest useful gaps | Serum guide with a realistic timeline |
| Future measurement | Same questions each week | Compare four-week totals after publishing |

Gaps are treated as reasons to investigate, not as proof of a cause.

## 6. Before and after development

| Area | At the start | Now |
|---|---|---|
| Supplied material | A brief, no dataset | Working system and documents |
| First version | Stack Exchange collection, no AI keys, local database | Three AI models measured, Supabase |
| Dashboard | Basic views on an older API | Five pages on the current API, with a new design |
| Tests | 67 in the first backend phase | 81 |
| AI answers measured | 0 | 91 valid |
| Brand mentions recorded | 0 | 546 |
| Drafts | None | 3 edited and sourced |
| Business analysis | None | 9 recommendations and 12 web research findings |

Early local tests collected 80, then 76 posts. The count is now 65 because the relevance filter became stricter.

**Pilgrim's real AI visibility has not changed because of this project.** Nothing has been published.

## 7. Current limitations

| Limitation | Effect |
|---|---|
| Posts date from 2011 to 2023 and are worldwide | They do not show what Indian shoppers ask today |
| No collected post is about Pilgrim | We cannot say what Pilgrim's customers complain about |
| Reddit access is not authorized | The main source named in the brief is missing |
| YouTube is off, with no comments collected | Its rules do not allow counting comments across channels |
| Free AI plans | Daily and per-minute limits, and slow runs of 10 to 13 minutes |
| 5 failed AI calls in run 2 | Fewer answers to compare. They are left out, not counted as "not mentioned" |
| Unequal coverage | The web search model gets 8 questions, the others 20. Do not compare their rates directly |
| Two models answer from memory | They show what a model learned earlier, not live search results |
| ChatGPT, Perplexity and Google AI Overviews are not measured | The brief names them as places shoppers ask |
| Two runs on one evening | Too little history for a trend |
| Simulation: one model, four questions, one try each | Shows how text is used, not whether AI would find it |
| AI can invent facts | Answers and drafts need checking by a person |
| Drafts are not approved | Brand, medical and legal review are needed before publishing |
| Docker build, Render and the weekly workflow are untested | Problems may appear on first use |

## 8. Roadmap

| Priority | Improvement | Business value | Technical requirement |
|---|---|---|---|
| **P0: before submission** | Deploy the dashboard | The brief requires a live dashboard | Render Blueprint and three pasted values |
| **P0** | Prove the scheduled job works | The brief tests this directly | Three GitHub secrets and one manual run |
| **P0** | Add the live address to the README | Reviewers can open it | One line after deployment |
| **P1: next 7 days** | Confirm the first Monday run | Shows the system works by itself | Check Actions on 28 December |
| **P1** | Correct conflicting timelines and prices | Removes a clear trust problem | Pilgrim's product and web teams |
| **P1** | Review the three drafts | Makes them publishable | Brand, dermatologist and legal reviewers |
| **P2: next 30 days** | Add an authorized source of recent Indian posts | Makes findings relevant to today's buyers | Reddit approval or another permitted source, and one provider file |
| **P2** | Ask all 20 questions with web search | Fairer comparison and more sources | A larger AI allowance |
| **P2** | Publish approved content and log the dates | Starts a real before and after comparison | Pilgrim's website team |
| **P3: next 60 to 90 days** | Measure ChatGPT, Perplexity and AI Overviews | Covers the assistants shoppers use | Permitted access and a budget |
| **P3** | Check product facts in AI answers automatically | Finds wrong claims sooner | An approved fact sheet per product |
| **P3** | Survey customers on origin, trust and support | Tests the hypotheses | Consent and a short survey |

## 9. Deployment checklist

| Item | State | Evidence |
|---|---|---|
| GitHub repository | Ready | [jainketaki/pilgrim-pulse](https://github.com/jainketaki/pilgrim-pulse), `main` pushed |
| Latest application commit | Ready | `0d4ec34`. This document is a later, documentation-only commit |
| Working tree | One leftover file | `docs/README_ARCHITECTURE_SECTION.md`, a handoff note already merged into the README |
| Frontend build | Passed | Local and CI |
| Backend tests | Passed | 81 locally, and CI |
| CI | Passed | On `0d4ec34` |
| Environment variables | Defined, not yet entered | Render: `DATABASE_URL`, `GEMINI_API_KEY`, `GROQ_API_KEY`. Render creates `PIPELINE_SECRET` |
| Docker configuration | Unverified | Reviewed, never built |
| Render Blueprint | Unverified | Its health address works locally |
| Supabase | Connected | Read during this audit, all 4 migrations applied |
| Weekly workflow | Unverified | Active on GitHub, no runs. We cannot see whether its secrets are set |
| Required output files | Ready | 30 question rows, 36 share of voice rows, 3 drafts |
| README and BUILD_LOG | Ready | Updated today |
| Architecture diagrams | Ready | 9 diagrams with SVG copies |
| Live URL | Pending | Not deployed |

## 10. Submission readiness

**Complete:** collection, grouping, benchmark, history, duplicate handling, dashboard, drafts, required files, tests and documentation.

**Unverified:** Docker build, Render hosting and the weekly job.

**Blocking submission:** the live dashboard, and at least one successful run of the weekly workflow.

**Safe to defer:** Reddit, more AI assistants, full web search coverage, draft approval and publishing.

**Video:** ready to record using the local dashboard. If the video should show the live site, deploy first and open each page once. Run the weekly workflow after recording, because it will change the numbers on screen.
