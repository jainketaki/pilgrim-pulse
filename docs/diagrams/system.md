# System architecture

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](system.svg)

Two processes share the same Python modules and PostgreSQL database. The browser reads through FastAPI. Scheduled work runs independently of the web service.

```mermaid
flowchart TB
  U["Marketing and research users"] --> UI["React dashboard"]
  UI -->|GET /api| API["FastAPI router"]
  Admin["Operator"] -->|Bearer POST /api/pipeline/run| API
  GH["GitHub Actions schedule or dispatch"] --> CLI["Python CLI"]
  Admin -->|Local access| CLI
  subgraph app["Python backend"]
    API -->|Background task| Job["Pipeline orchestrator"]
    CLI --> Job
    Job --> In["Signal collection"]
    Job --> Group["Grouping, rank and trust"]
    Job --> Bench["AI visibility and mentions"]
    Job --> Draft["Content drafts"]
    API -->|Read| Query["Visibility and strategy reports"]
    CLI -->|Output requested| Exp["CSV and Markdown exports"]
    Exp --> Query
    Keys["Runtime secrets"] -.-> Job
  end
  In -->|Public API| SE["Stack Exchange"]
  Bench --> AI["Gemini and Groq incl. Groq web search"]
  Draft -->|Writer| AI
  In --> DB[("Supabase PostgreSQL")]
  Group <--> DB
  Bench <--> DB
  Draft <--> DB
  Query <--> DB
  Exp --> Files["output/"]
  classDef core fill:#00545c,stroke:#00545c,color:#ffffff
  class Job,API,UI core
  classDef store fill:#d9efee,stroke:#00838b,color:#123b40
  class DB,Files store
  classDef external fill:#f3f6f6,stroke:#758888,color:#182d32
  class U,Admin,GH,SE,AI external
```

The [router](../../backend/app/api/routes.py) also reads counts, runs, signals, trust and content directly or through services. The GET endpoints require no application login. Only the POST trigger uses a bearer secret. Database and model credentials stay on the server or runner.

Stack Exchange is the only verified ingestion path. YouTube collection and Gemini grounding are off. Reddit has no collector. See [deployment](deployment.md) for the proposed Render boundary.
