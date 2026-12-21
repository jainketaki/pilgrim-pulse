# Pilgrim Pulse

Every week, this system finds what people ask about hair fall and hair growth, checks how often AI assistants
name Pilgrim and five competitors, and drafts content for the top questions.

- [Project status and limitations](docs/PROJECT_STATUS.md)
- [How each part works](docs/MODULES.md)
- [API contract](docs/API_CONTRACT.md)
- [Build log and limitations](BUILD_LOG.md)

## Architecture

Pilgrim Pulse helps the brand team investigate a practical question. When AI answers mention a competitor more often, what evidence should the team check before changing a haircare page?

The React and TypeScript dashboard uses Vite, Tailwind and Recharts. FastAPI serves the built dashboard and reads Supabase PostgreSQL through psycopg. The Python pipeline groups public questions with scikit-learn and RapidFuzz. It measures Gemini and Groq against a separate versioned benchmark.

![System architecture showing the dashboard, API, CLI, providers and database](docs/diagrams/system.svg)

## Weekly workflow

GitHub Actions is configured for Monday at 09:00 IST and manual dispatch. It runs the CLI directly and exports CSV and Markdown. A separate bearer-protected API trigger runs in the background and updates the database. Reload a dashboard view to see the latest available results.

![Weekly pipeline from run admission to evidence, measurement and exports](docs/diagrams/workflow.svg)

Stack Exchange is the only verified source of collected posts. The recorded sample is historical and global. YouTube is off and Reddit ingestion is unauthorized and unimplemented. Failed answers are excluded from mention rates. Compare matched questions within one model, search mode and benchmark version. Drafts require review. Publication and organic visibility lift remain unverified.

For local setup, use the instructions below. The planned Render Blueprint builds the Docker image remotely. Configure database and AI secrets separately in Render and GitHub Actions. The browser never needs the pipeline secret.

- [Architecture guide](docs/ARCHITECTURE.md) and [GEO decision cycle](docs/diagrams/geo-lifecycle.md)
- [System components](docs/diagrams/system.md), [use cases](docs/diagrams/use-cases.md) and [weekly workflow](docs/diagrams/workflow.md)
- [Level 0 data flow](docs/diagrams/context.md), [Level 1 data flow](docs/diagrams/data-flow.md) and [execution sequence](docs/diagrams/sequence.md)
- [Database relationships](docs/diagrams/storage.md) and [planned deployment](docs/diagrams/deployment.md)

## Run it locally

Needs Python 3.11+ and Node 22+. Copy `.env.example` to `.env` first.

```sh
cd backend
python -m venv .venv
.venv/Scripts/activate            # macOS or Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python dev_db.py                  # local PostgreSQL; put the printed DATABASE_URL in .env
```

In a second terminal, from `backend` with the environment active:

```sh
python -m app.pipeline --output ../output
uvicorn app.main:app --port 8000
```

In a third terminal:

```sh
cd frontend
npm install
npm run dev
```

Tests: `python -m pytest` in `backend`; `npm run lint` and `npm run build` in `frontend`.

## Deploy

1. Create a Supabase project and copy its connection pooler URL.
2. Add `DATABASE_URL`, `GEMINI_API_KEY` and `GROQ_API_KEY` as GitHub Actions secrets.
3. On Render, create a Blueprint from this repository and enter the same values. Render creates `PIPELINE_SECRET` by itself.
4. In GitHub Actions, run **Weekly pipeline** once. After that it runs every Monday at 09:00 IST.

## Outputs

Each weekly run rewrites these files:

| File | Contents |
|---|---|
| `output/questions.csv` | Top 30 question groups with source links |
| `output/share_of_voice.csv` | Brand mentions per run, model and brand |
| `output/content/` | Three content drafts |
| `output/strategic_recommendations.md` | Action matrix and content priorities |

`output/GEO_IMPACT_REPORT.md` is a dated baseline report and is not rewritten. `output/experiments/` holds a small
simulation that is separate from the benchmark. `output/PUBLIC_WEB_RESEARCH.md` is supplementary research done by hand; it is
not collected data and is not rewritten.

To change an edited draft, edit it in `backend/editorial`, then run `python -m app.editorial` in `backend`.

## Data limits

Consumer posts come from Stack Exchange. Reddit needs approved access, and YouTube's rules do not allow counting
comments across channels. See the [build log](BUILD_LOG.md).
