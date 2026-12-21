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

**Limitations**
- Stack Exchange is global and often old, so it does not represent Indian shoppers by itself.
- No API keys or hosted database are configured yet, so no AI visibility has been measured.
