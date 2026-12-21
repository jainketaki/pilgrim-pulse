# Sequence of one run

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](sequence.svg)

The entry branch selects one initiator. The rest of the sequence follows one accepted run, including recoverable provider failures.

```mermaid
sequenceDiagram
  actor Op as Operator
  participant Job as Actions CLI
  participant API as FastAPI
  participant P as Pipeline
  participant DB as Supabase PostgreSQL
  participant SE as Stack Exchange
  participant S as Analysis and drafts
  participant AI as Gemini / Groq
  participant UI as React
  alt Scheduled or dispatched workflow
    Job->>DB: Migrate and reserve one running row
    Job->>P: Execute with output directory
  else Authorized manual API run
    Op->>API: POST /api/pipeline/run
    API->>API: Validate bearer secret
    API->>DB: Reserve run and check cooldown
    API-->>Op: 202 with run ID
    API->>P: Execute in background without files
  end
  P->>SE: Search sites with bounded retries
  alt Source returned posts
    SE-->>P: Public question records
    P->>P: Normalize, filter and collapse repeated IDs
    P->>S: Store normalized posts
    S->>DB: Upsert by source and ID
    DB-->>S: Inserted or refreshed
  else Source unavailable
    P->>P: Record collection error and continue
  end
  P->>S: Prune, regroup and match concerns
  S->>DB: Replace links and save supported insights
  P->>S: Measure active benchmark
  S->>DB: Read fixed questions in ID order
  loop Each question within model budget
    S->>AI: Paced request per model
    alt Valid answer
      AI-->>S: Answer and optional search pages
      S->>DB: Save answer and six brand rows atomically
    else Provider failure
      S->>DB: Save failed answer without mentions
    end
  end
  S-->>P: Model counters
  P->>S: Select eligible groups
  opt Eligible groups and writer within budget
    S->>AI: Request draft using stored discussions
    AI-->>S: Draft text
    S->>DB: Save checked draft and discussion URLs
  end
  S-->>P: Counts and recoverable problems
  P->>DB: Finish run as succeeded or partial
  opt CLI requested files
    P->>S: Build CSV and Markdown from stored data
    S->>DB: Read ranks, shares, strategy inputs and drafts
    S-->>Job: Files in output directory
  end
  UI->>API: GET overview, runs and visibility
  API->>DB: Read latest data and history
  DB-->>API: Stored rows and aggregates
  API-->>UI: JSON on next request
```

PostgreSQL here is the shared Supabase database. Services represent in-process Python calls. The CLI receives files through its working directory. The API trigger returns before work completes. Rejected requests never enter the collection sequence. See the [API contract](../API_CONTRACT.md) for rejection codes.
