"""REST API. Shapes follow docs/API_CONTRACT.md."""
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import exports, pipeline, visibility
from .config import get_settings
from .db import DatabaseNotConfigured, init_schema, query
from .grouping import THEMES

CODES = {401: "unauthorized", 404: "not_found", 409: "conflict", 422: "invalid_request", 503: "unavailable"}
SUPPORTED_AT = 10  # keyword matches needed before a theme counts as more than weak evidence
RECOMMENDATIONS = {
    "ingredient transparency": "Publish a plain-language ingredient list with the purpose of each active.",
    "brand-origin confusion": "State clearly where the brand is based and where products are made.",
    "advertising credibility": "Label paid promotion and show what results are realistic.",
    "affordability": "Explain cost per use and offer smaller packs.",
    "inclusive haircare": "Create guidance for the specific hair types and life stages people mention.",
    "product dissatisfaction": "Set expectations early and give unhappy customers a visible way to get help.",
}


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": CODES.get(status, "error"), "message": message}}, status)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        init_schema()
    except (DatabaseNotConfigured, psycopg.Error, PoolTimeout):
        pass  # The API still starts, and /health reports the problem.
    yield


app = FastAPI(title="Pilgrim Pulse", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in get_settings().cors_origins.split(",")],
                   allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])


@app.exception_handler(StarletteHTTPException)
async def on_http_error(_: Request, exc: StarletteHTTPException):
    return error(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def on_invalid(_: Request, exc: RequestValidationError):
    return error(422, "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()))


async def on_database_error(_: Request, exc: Exception):
    return error(503, "The database is unavailable")


for kind in (DatabaseNotConfigured, psycopg.OperationalError, PoolTimeout):
    app.add_exception_handler(kind, on_database_error)

api = APIRouter(prefix="/api/v1")
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def page(sql: str, params: tuple, limit: int, offset: int) -> dict:
    """`sql` is always a constant from this file; user input only travels through `params`."""
    total = query(f"SELECT count(*) AS n FROM ({sql}) q", params)[0]["n"]
    return {"items": query(f"{sql} LIMIT %s OFFSET %s", (*params, limit, offset)), "total": total}


SIGNAL = "id, source, url, excerpt, posted_at, collected_at"
GROUP = """SELECT g.id, g.question, g.theme, g.mentions, g.latest_date, g.score, g.content_recommended,
  g.recommendation_reason,
  ARRAY(SELECT url FROM signals s WHERE s.group_id = g.id ORDER BY posted_at DESC LIMIT 5) AS example_urls
  FROM question_groups g"""


@api.get("/health")
def health():
    try:
        rows = query("SELECT max(finished_at) AS at FROM runs WHERE status IN ('succeeded','partial')")
        return {"status": "ok", "database": "ok", "last_successful_run_at": rows[0]["at"]}
    except (DatabaseNotConfigured, psycopg.Error, PoolTimeout):
        return {"status": "degraded", "database": "unavailable", "last_successful_run_at": None}


@api.get("/overview")
def overview():
    latest = query("SELECT * FROM runs ORDER BY started_at DESC LIMIT 1")
    counts = query("""SELECT (SELECT count(*) FROM signals) AS signal_count,
                      (SELECT count(*) FROM question_groups) AS group_count,
                      (SELECT count(*) FROM content_drafts) AS draft_count""")[0]
    rows = [r for r in visibility.share_of_voice() if r["brand"] == "Pilgrim" and r["total_questions"]]
    newest = {r["model"]: r for r in rows}  # rows are oldest first, so the last one wins
    return {"latest_run": latest[0] if latest else None, **counts, "pilgrim_share": list(newest.values()),
            "sources": latest[0]["sources"] if latest else []}


@api.get("/question-groups")
def question_groups(theme: str | None = None, source: Literal["stackexchange", "youtube", "reddit"] | None = None,
                    sort: Literal["score", "mentions", "latest"] = "score", limit: Limit = 30, offset: Offset = 0):
    order = {"score": "g.score", "mentions": "g.mentions", "latest": "g.latest_date"}[sort]
    return page(f"""{GROUP} WHERE (%s::text IS NULL OR g.theme = %s) AND (%s::text IS NULL OR EXISTS
                (SELECT 1 FROM signals s WHERE s.group_id = g.id AND s.source = %s)) ORDER BY {order} DESC, g.score DESC, g.mentions DESC, g.question COLLATE "C" """,
                (theme, theme, source, source), limit, offset)


@api.get("/question-groups/{group_id}")
def question_group(group_id: UUID):
    rows = query(f"{GROUP} WHERE g.id = %s", (group_id,))
    if not rows:
        raise HTTPException(404, "Question group not found")
    signals = query(f"SELECT {SIGNAL} FROM signals WHERE group_id = %s ORDER BY posted_at DESC", (group_id,))
    return {**rows[0], "signals": signals}


@api.get("/share-of-voice")
def share_of_voice(model: str | None = None, benchmark_version: str | None = None):
    rows = visibility.share_of_voice(model, benchmark_version)
    return {"items": rows, "total": len(rows)}


@api.get("/benchmark/questions")
def benchmark():
    return visibility.BENCHMARK


@api.get("/ai-answers")
def ai_answers(run_id: UUID | None = None, model: str | None = None, brand: str | None = None,
               limit: Limit = 30, offset: Offset = 0):
    return page("""SELECT id, run_id, model, question, answer, brands_mentioned, cited_urls, status, asked_at
                FROM ai_answers WHERE (%s::uuid IS NULL OR run_id = %s) AND (%s::text IS NULL OR model = %s)
                AND (%s::text IS NULL OR %s = ANY(brands_mentioned)) ORDER BY asked_at DESC, id""",
                (run_id, run_id, model, model, brand, brand), limit, offset)


@api.get("/citations")
def citations(run_id: UUID | None = None, model: str | None = None, limit: Limit = 30, offset: Offset = 0):
    result = page("""SELECT domain, count(DISTINCT a.id) AS answers_citing
                  FROM ai_answers a, unnest(a.cited_domains) AS domain
                  WHERE (%s::uuid IS NULL OR run_id = %s) AND (%s::text IS NULL OR model = %s)
                  GROUP BY domain ORDER BY answers_citing DESC, domain""", (run_id, run_id, model, model), limit, offset)
    for row in result["items"]:
        row["is_brand_site"] = bool(re.search(r"(?:^|\.)discoverpilgrim\.com$", row["domain"]))
    return result


@api.get("/content-drafts")
def content_drafts(limit: Limit = 30, offset: Offset = 0):
    return page("SELECT * FROM content_drafts ORDER BY created_at DESC, id", (), limit, offset)


@api.get("/trust-insights")
def trust_insights():
    rows = query(f"SELECT {SIGNAL}, question FROM signals ORDER BY posted_at DESC")
    items = []
    for theme, pattern in THEMES.items():
        found = [r for r in rows if re.search(pattern, f"{r['question']} {r['excerpt']}", re.I)]
        items.append({"theme": theme, "signal_count": len(found),
                      "evidence_status": "none" if not found else "weak" if len(found) < SUPPORTED_AT else "supported",
                      "recommendation": RECOMMENDATIONS[theme] if found else None,
                      "signals": [{k: v for k, v in r.items() if k != "question"} for r in found[:5]]})
    return {"items": items, "total": len(items)}


@api.get("/runs")
def runs(limit: Limit = 30, offset: Offset = 0):
    return page("SELECT * FROM runs ORDER BY started_at DESC", (), limit, offset)


def require_admin(authorization: Annotated[str, Header()] = "") -> None:
    token = get_settings().admin_token
    if not token:
        raise HTTPException(503, "Manual runs are not configured")
    if not secrets.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "A valid admin token is required")


@api.post("/runs", status_code=202, dependencies=[Depends(require_admin)])
def create_run(background: BackgroundTasks):
    try:
        run = pipeline.start_run("manual")
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "A run is already active") from None
    background.add_task(pipeline.execute, run["id"], get_settings())
    return run


@api.get("/exports/{name}")
def export(name: Literal["questions.csv", "share_of_voice.csv"]):
    text = exports.questions_csv() if name == "questions.csv" else exports.share_of_voice_csv()
    return Response(text, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


app.include_router(api)

# In production the built dashboard is served from the same address as the API.
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
