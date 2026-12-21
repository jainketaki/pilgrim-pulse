# How each part works, in plain language

**The flow:** collect posts → group similar questions → ask AI models fixed questions → count brand
mentions → write drafts → export files. `pipeline.py` runs these steps in order every Monday.

| Module | What it does | Why it is built this way |
|---|---|---|
| `sources/` | Reads public posts from official APIs. | Each source is one small file. Author names are never collected. Reddit is off because we have no permission. |
| `http.py` | Makes every outside request, with a time limit and up to 3 tries. | One careful implementation instead of many. Error messages leave out the URL because it may contain a key. |
| `text.py` | Decides whether a post is about scalp hair, and picks out the question. | Rules are easy to read and test. They can miss unusual wording. |
| `grouping.py` | Turns each question into weighted words (TF-IDF) and joins questions whose words are close. | The same input always gives the same groups, at no cost. It compares words, not meaning, so different wording for one idea can stay separate. |
| `brands.py` | Finds the six brands in an answer. | "Plum" and "Pilgrim" are ordinary words, so each brand has explicit rules and tests. |
| `visibility.py` | Asks each AI the same 20 questions and records full answers. | A fixed, versioned list makes weeks comparable. None of the questions names a brand, so they do not steer the answer. |
| `drafts.py` | Asks an AI to write content for top questions. | Source links are added by code, so the AI cannot invent them. Risky medical wording is flagged and not exported. |
| `pipeline.py` | Runs everything and records the result. | If one service fails, the rest continues and the run is marked "partial". |
| `main.py` | Gives the dashboard its data (REST API). | Starting a run needs a secret token. |
| `frontend/` | The dashboard. | Every view handles loading, errors and missing data. |

## Likely interview questions

**How do you avoid duplicates?** Every post has a source and an ID, and the database allows each pair once.
A second run updates known posts and adds only new ones.

**How is a question ranked?** Each post counts 1 when new. 80% of that halves every 180 days and 20% never
fades, so both frequency and recency matter.

**How is share of voice calculated?** Answers naming the brand ÷ valid answers. Failed calls are left out,
because a failure does not mean the brand was absent.

**Is the measurement stable?** Questions are fixed and temperature is 0, which reduces variation. AI models
and web results still change, so small week-to-week moves should not be treated as real change.

**Why do groups keep the same ID?** Groups are rebuilt every run, and a new group takes the ID of the old
group it shares the most posts with.
