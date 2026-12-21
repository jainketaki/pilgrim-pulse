# Data flow · Level 0

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](context.svg)

The system boundary includes the dashboard, API, Python job and database. Arrows name information exchanged across it.

```mermaid
flowchart LR
  Ops["Operator or GitHub Actions"] -->|Run request| P(("Pilgrim Pulse"))
  SE["Stack Exchange"] -->|Public questions and provenance| P
  P -->|Topic queries| SE
  Editors["Analyst and editor"] -->|Reviewed analysis and drafts| P
  P -->|Buyer questions and writing prompts| AI["Gemini and Groq"]
  AI -->|Answers, optional sources and errors| P
  Users["Marketing and research teams"] -->|Filters and selections| P
  P -->|Counts, evidence and downloads| Users
  P -->|CLI deliverables| Repo["Repository output folder"]
  Web["Supplementary public pages"] -.->|Manual reading| Editors
  classDef core fill:#00545c,stroke:#00545c,color:#ffffff
  class P core
  classDef store fill:#d9efee,stroke:#00838b,color:#123b40
  class Repo store
  classDef external fill:#f3f6f6,stroke:#758888,color:#182d32
  class Ops,SE,AI,Users,Editors external
  classDef future fill:#fcf5e7,stroke:#97723b,color:#67491d,stroke-dasharray:5 3
  class Web future
```

Only the Stack Exchange path contributes collected posts. Groq search pages belong to individual answers. Hand-reviewed public pages can inform editorial work without being counted as posts. No customer database feeds this system.
