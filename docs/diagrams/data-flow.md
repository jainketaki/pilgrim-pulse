# Data flow · Level 1

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](data-flow.svg)

Follow the records from public questions and fixed prompts to the views a reviewer can inspect. The three stores below are logical groups in one PostgreSQL database.

```mermaid
flowchart TB
  SE["Stack Exchange API"] -->|Titles, bodies and URLs| A("1. Clean and deduplicate")
  A -->|Upsert| D1[("Signals and groups")]
  D1 -->|Questions| B("2. Cluster and rank")
  B -->|Membership| D1
  D1 -->|Grouped text| T("3. Match trust themes")
  T -->|Evidence IDs| D3[("Insights and drafts")]
  Fixed["Versioned buyer questions"] --> V("4. Measure visibility")
  V <-->|Prompts and answers| AI["Gemini and Groq"]
  V -->|Answers, sources and mentions| D2[("Runs and benchmark records")]
  D1 -->|Eligible groups and URLs| C("5. Draft and check wording")
  C <-->|Writing requests and text| AI
  C -->|Markdown and review state| D3
  D1 --> R("6. Read and compare")
  D2 --> R
  D3 --> R
  Human["Manual web review"] -.->|Analyst input| Written["strategy.json"]
  Written --> R
  R -->|FastAPI JSON and CSV| UI["React dashboard"]
  R -->|CLI files| Out["CSVs, recommendations and drafts"]
  classDef core fill:#00545c,stroke:#00545c,color:#ffffff
  class R,UI core
  classDef store fill:#d9efee,stroke:#00838b,color:#123b40
  class D1,D2,D3 store
  classDef external fill:#f3f6f6,stroke:#758888,color:#182d32
  class AI,SE,Human,Written,Fixed external
```

The benchmark seed is stored in PostgreSQL. Consumer clusters do not rewrite it. The orchestrator also writes run status, counters and errors. Numbering identifies processes, while the [workflow](workflow.md) gives execution order.

The separate editorial loader validates discussion links against stored signals. The [manual research note](../../output/PUBLIC_WEB_RESEARCH.md) and the simulation are outside the ingestion flow.
