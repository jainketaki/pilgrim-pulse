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
