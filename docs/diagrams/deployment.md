# Deployment boundaries

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](deployment.svg)

Render is planned. The repository defines a remote build and a separate scheduled worker. A successful Supabase connection does not establish a live Render service.

```mermaid
flowchart TB
  Repo["GitHub repository"]
  Repo -->|Configured CI| CI["Pytest, frontend lint and build"]
  Repo -->|Monday or dispatch| Act["GitHub Actions runner"]
  Sec["Actions secrets"] -->|Database and AI credentials| Act
  Act --> CLI["Python pipeline CLI"]
  CLI -->|Commit changed output files| Repo
  Repo -.->|Planned Blueprint| Build
  subgraph render["Render  |  planned"]
    Build["Node 22 builds React"] -->|Copy dist| Image["Python 3.12 image"]
    Image --> App["Uvicorn serves FastAPI and React"]
    Env["Render environment"] -->|Runtime secrets| App
  end
  User["Browser"] -.->|Same origin| App
  App -.->|Reads and manual runs| DB[("Supabase PostgreSQL")]
  App -.->|Manual runs| Providers["Stack Exchange, Gemini and Groq"]
  CLI -->|Direct connection| DB
  CLI -->|Public and AI requests| Providers
  classDef core fill:#00545c,stroke:#00545c,color:#ffffff
  class Repo,CLI core
  classDef store fill:#d9efee,stroke:#00838b,color:#123b40
  class DB,Act store
  classDef external fill:#f3f6f6,stroke:#758888,color:#182d32
  class CI,Sec,Providers,User external
  classDef future fill:#fcf5e7,stroke:#97723b,color:#67491d,stroke-dasharray:5 3
  class Build,Image,App,Env future
```

The [Dockerfile](../../Dockerfile) copies the built dashboard and backend app into one non-root runtime. The [Blueprint](../../render.yaml) uses the retained health alias /api/v1/health. The normal health endpoint is /api/health.

The [weekly workflow](../../.github/workflows/weekly.yml) supplies database and model credentials from Actions secrets. The proposed Render service needs its own settings and a generated pipeline secret. The runner never needs the API trigger secret. The repository connection, remote Docker build and browser-based workflow dispatch require neither local Docker nor GitHub CLI.
