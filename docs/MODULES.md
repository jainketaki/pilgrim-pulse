# How each part works, in plain language

**The flow:** collect posts → group similar questions → ask AI models fixed questions → count brand
mentions → write drafts → export files. The pipeline runs these steps in order every Monday.

| Module (in `backend/app/`) | What it does | Why it is built this way |
|---|---|---|
| `providers/` | Talks to outside services: Stack Exchange, Gemini, Groq. A YouTube client exists but is off. | Each service is one small file, so replacing one does not affect the rest. Reddit is off until access is granted. YouTube is off because its rules forbid counting comments across channels. |
| `providers/http.py` | Makes every outside request, with a time limit and up to 3 tries. | One careful implementation instead of many. Error messages leave out the address because it may contain a key. |
| `services/text.py` | Decides whether a post is about scalp hair, and picks out the question. | Rules are easy to read and test. They can miss unusual wording. |
| `services/signals.py` | Saves posts, skips duplicates, deletes expired YouTube comments. | A whole batch is saved or none of it is. Author names are never collected. |
| `services/grouping.py` | Turns each question into weighted words (TF-IDF) and joins questions whose words are close. | The same input always gives the same groups, at no cost. A short list treats words for one idea (biotin, vitamins, protein) as the same word. It does not understand meaning, so some groups are imperfect. |
| `services/brands.py` | Finds the six brands in an answer and whether each is recommended. | "Plum" and "Pilgrim" are ordinary words, so each brand has explicit rules and tests. "Recommended" is a simple keyword rule and can be wrong. |
| `services/visibility.py` | Asks two AI models the same 20 questions, and a third model with web search the first 8. Records full answers. | Web search uses most of the free daily allowance, hence 8. A fixed, versioned list makes weeks comparable. No question names a brand, so they do not steer the answer. |
| `services/trust.py` | Counts posts that match six possible trust concerns. | Concerns without evidence are reported as such. Severity is our judgement; confidence depends on the number of posts. |
| `services/drafts.py` | Asks an AI to write content for top questions. | Source links are added by code, so the AI cannot invent them. Risky medical wording is sent back once for a rewrite; if it is still there, the draft is flagged and not exported. |
| `services/strategy.py`, `strategy.json` | Joins our written analysis with live counts, and ranks buyer questions for content. | The reasoning is ours and has a review date. The numbers come from the database, so they stay current. |
| `editorial.py`, `backend/editorial/` | Loads the edited drafts into the database. | It refuses a draft that cites a post we never collected. |
| `backend/experiments/geo_simulation.py` | Asks four benchmark questions with and without our draft text, by hand only. | It shows how a model uses our content once it has it. It says nothing about real visibility, so it never writes to the database or `share_of_voice.csv`. |
| `services/runs.py` | Allows one run at a time and limits manual runs. | The database enforces this, so it holds even if two servers start a run together. |
| `pipeline/` | Runs the steps in order and records the result. | If one service fails, the rest continues and the run is marked "partial". A time limit stops long runs. |
| `api/` | Gives the dashboard its data. | Everything is read-only except starting a run, which needs a secret. |
| `database/`, `migrations/` | Connects to PostgreSQL and creates the tables from numbered SQL files. | Every database gets the same structure, and each file runs once. |
| `frontend/` (project root) | The dashboard. | Every view handles loading, errors and missing data. |

## Likely interview questions

**How do you avoid duplicates?** Every post has a source and an ID, and the database allows each pair once.
A second run updates known posts and adds only new ones.

**How is a question ranked?** Each post counts 1 when new. 80% of that halves every 180 days and 20% never
fades, so both frequency and recency matter. Ties go to the group whose posts were viewed most.

**How is share of voice calculated?** Answers naming the brand ÷ valid answers. Failed calls are left out,
because a failure does not mean the brand was absent.

**Is the measurement stable?** Questions are fixed and temperature is 0, which reduces variation. AI models
and web results still change, so small week-to-week moves should not be treated as real change.

**Why do groups keep the same ID?** Groups are rebuilt every run, and a new group takes the ID of the old
group it shares the most posts with.

**Why is there no YouTube or Reddit data?** YouTube's developer policies say not to aggregate data across channels
(III.E.2.a) or create new metrics from it (III.E.4.h), and counting and ranking comments does both. Reddit needs
approved access. The cost is that our posts are older and not specific to India.

**How would you add Reddit?** Write `providers/reddit.py` with a `fetch()` that returns `RawSignal` items, and name it
in `collectors()` in `pipeline/__init__.py`. Storage, grouping and the dashboard already accept it.

**What happens if the database is down?** The API answers with error 503. It never shows sample data.

**Could someone read the tables through Supabase directly?** Supabase offers a public web API for tables. Row
level security is on with no access rules, so that API returns nothing. Only this backend can read them.
