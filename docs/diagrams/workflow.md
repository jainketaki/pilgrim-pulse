# Weekly pipeline workflow

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](workflow.svg)

The two trigger paths meet at the database run guard. Provider failures can leave usable results. The final run status is persisted before any file export.

```mermaid
flowchart LR
  subgraph intake["1   |   Start and collect"]
    direction TB
    Start["Monday, dispatch, CLI or bearer POST"] --> Guard{"No active run?"}
    Guard -->|No| Stop["Reject start"]
    Guard -->|Yes| Run["Reserve running row"]
    Run --> Fetch{"Source available?"}
    Fetch -->|No| Err["Record error and use stored posts"]
    Fetch -->|Yes| Clean["Clean, filter and collapse repeated IDs"]
    Clean --> Dup{"Known ID?"}
    Dup -->|Yes| Update["Refresh signal"]
    Dup -->|No| Insert["Insert signal"]
  end
  subgraph study["2   |   Analyze and benchmark"]
    direction TB
    Group["Prune, regroup and rank"] --> Trust{"Theme has evidence?"}
    Trust -->|Yes| Insight["Store insight and IDs"]
    Trust -->|No| Skip["Skip that theme"]
    Insight --> Fixed["Load fixed brand-neutral questions"]
    Skip --> Fixed
    Fixed --> Call{"Paced AI call with retries"}
    Call -->|Valid| Good["Save answer, citations and brand mentions"]
    Call -->|Failed| Bad["Record failed answer"]
    Call -->|Time limit| Time["Count skipped calls"]
    Good --> Join["Join model workers"]
    Bad --> Join
    Time --> Join
  end
  subgraph delivery["3   |   Draft and report"]
    direction TB
    Eligible{"Writer, time and eligible groups?"}
    Eligible -->|Yes| Write["Check and store sourced drafts or log writer error"]
    Write --> Finish["Save succeeded or partial with counters"]
    Eligible -->|No| Finish
    Finish -->|CLI with output| Files["Export CSV, strategy and drafts"]
    Finish -->|Next GET| UI["Read history, comparisons and strategy"]
  end
  intake --> study
  study --> delivery
  classDef core fill:#00545c,stroke:#00545c,color:#ffffff
  class Run,Group,Fixed,Finish core
  classDef store fill:#d9efee,stroke:#00838b,color:#123b40
  class Good,Insight,Files,UI store
  classDef warn fill:#fff2eb,stroke:#aa5531,color:#732f18
  class Err,Bad,Time,Stop warn
```

Branches for posts, themes and model questions repeat for each item. The API checks a manual cooldown and both entry paths enforce the single running row. Source and model calls allow up to three attempts. The default pauses are 7 seconds for Gemini, 20 for Groq and 75 for Groq search. Workers pause between questions and check a shared deadline. Missing model credentials produce a recorded visibility problem. A disabled source alone does not make the run partial.

An unexpected exception inside execution takes a separate exit. The finally block attempts to save a failed run and the exception propagates before exports. CSV and Markdown writing happens after finalization, so check the job log as well as the run status. A browser reload can display new results without a file export.
