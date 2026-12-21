"""REST routes. Every route only reads, except POST /api/pipeline/run. See docs/API_CONTRACT.md."""
import logging
import secrets
from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, Response

from .. import pipeline, schemas
from ..config import Settings
from ..database import UNAVAILABLE, Database
from ..database.migrate import available
from ..services import exports, runs, strategy, trust, visibility

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


Db = Annotated[Database, Depends(get_db)]
Config = Annotated[Settings, Depends(get_app_settings)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


def page(db: Database, sql: str, params: dict, limit: int, offset: int) -> dict:
    """`sql` is always a constant from this file; user input only travels through `params`."""
    params = {**params, "limit": limit, "offset": offset}
    total = db.query(f"SELECT count(*) AS n FROM ({sql}) q", params)[0]["n"]
    return {"items": db.query(f"{sql} LIMIT %(limit)s OFFSET %(offset)s", params), "total": total}


@router.get("/health", response_model=schemas.Health, responses={503: {"model": schemas.Health}})
def health(db: Db, response: Response):
    """Asks the real database, so 'ok' means the app can actually serve data."""
    try:
        exists = db.query("SELECT to_regclass('public.schema_migrations') IS NOT NULL AS yes")[0]["yes"]
        done = {r["name"] for r in db.query("SELECT name FROM schema_migrations")} if exists else set()
        state = "ok" if set(available()) <= done else "not_migrated"
    except UNAVAILABLE:
        state = "unreachable"
    if state != "ok":
        response.status_code = 503
    return {"status": "ok" if state == "ok" else "unavailable", "database": state, "checked_at": datetime.now(timezone.utc)}


@router.get("/overview", response_model=schemas.Overview)
def overview(db: Db):
    counts = db.query("""SELECT (SELECT count(*) FROM signals) AS signal_count,
                           (SELECT count(*) FROM question_group_stats) AS question_group_count,
                           (SELECT count(*) FROM content_drafts) AS content_draft_count""")[0]
    latest = db.query("SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 1")
    # Rows are oldest first, so the last one per model wins.
    newest = {r["model"]: r for r in visibility.share_of_voice(db) if r["brand"] == "Pilgrim"}
    return {**counts, "latest_run": latest[0] if latest else None, "pilgrim_visibility": list(newest.values())}


QUESTION = """SELECT q.*,
  ARRAY(SELECT s.canonical_url FROM signals s JOIN group_signals gs ON gs.signal_id = s.id
        WHERE gs.group_id = q.group_id ORDER BY s.published_at DESC LIMIT 5) AS example_urls
  FROM question_group_stats q"""


@router.get("/questions", response_model=schemas.Page[schemas.Question])
def questions(db: Db, category: schemas.Category | None = None, intent: schemas.Intent | None = None,
              source: schemas.Source | None = None, sort: Literal["rank", "mentions", "latest"] = "rank",
              limit: Limit = 30, offset: Offset = 0):
    order = {"rank": "q.rank", "mentions": "q.mentions DESC, q.rank", "latest": "q.latest_at DESC, q.rank"}[sort]
    return page(db, f"""{QUESTION} WHERE (%(category)s::text IS NULL OR q.category = %(category)s)
                  AND (%(intent)s::text IS NULL OR q.intent = %(intent)s)
                  AND (%(source)s::text IS NULL OR EXISTS (SELECT 1 FROM group_signals gs JOIN signals s ON s.id = gs.signal_id
                       WHERE gs.group_id = q.group_id AND s.source = %(source)s)) ORDER BY {order}""",
                {"category": category, "intent": intent, "source": source}, limit, offset)


@router.get("/questions/{group_id}", response_model=schemas.QuestionDetail)
def question(db: Db, group_id: UUID):
    rows = db.query(f"{QUESTION} WHERE q.group_id = %s", (group_id,))
    if not rows:
        raise HTTPException(404, "Question group not found")
    signals = db.query("""SELECT s.* FROM signals s JOIN group_signals gs ON gs.signal_id = s.id
                          WHERE gs.group_id = %s ORDER BY s.published_at DESC""", (group_id,))
    return {**rows[0], "signals": signals}


@router.get("/visibility", response_model=schemas.Visibility)
def get_visibility(db: Db, model: str | None = None, benchmark_version: Annotated[int | None, Query(ge=1, le=10_000)] = None):
    return {"share_of_voice": visibility.share_of_voice(db, model, benchmark_version),
            "cited_sources": visibility.cited_sources(db), "benchmark": visibility.benchmark(db)}


@router.get("/visibility/answers", response_model=schemas.Page[schemas.AiAnswer])
def answers(db: Db, run_id: UUID | None = None, model: str | None = None, brand: str | None = None,
            limit: Limit = 30, offset: Offset = 0):
    """`brand` keeps only answers that mention it."""
    return page(db, """SELECT a.*, q.question_text, coalesce((SELECT jsonb_agg(jsonb_build_object('brand', m.brand,
                    'mentioned', m.mentioned, 'recommended', m.recommended, 'context', m.context) ORDER BY m.brand)
                    FROM brand_mentions m WHERE m.answer_id = a.answer_id), '[]') AS brand_mentions
                  FROM ai_answers a JOIN benchmark_questions q USING (question_id)
                  WHERE (%(run_id)s::uuid IS NULL OR a.run_id = %(run_id)s) AND (%(model)s::text IS NULL OR a.model = %(model)s)
                    AND (%(brand)s::text IS NULL OR EXISTS (SELECT 1 FROM brand_mentions m
                         WHERE m.answer_id = a.answer_id AND m.brand = %(brand)s AND m.mentioned))
                  ORDER BY a.asked_at DESC, a.answer_id""", {"run_id": run_id, "model": model, "brand": brand}, limit, offset)


@router.get("/trust-insights", response_model=schemas.TrustInsights)
def trust_insights(db: Db):
    return trust.latest(db)


@router.get("/strategy", response_model=schemas.Strategy)
def get_strategy(db: Db):
    return strategy.report(db)


@router.get("/content", response_model=schemas.Page[schemas.ContentDraft])
def content(db: Db, limit: Limit = 30, offset: Offset = 0):
    return page(db, "SELECT * FROM content_drafts ORDER BY origin DESC, created_at DESC, draft_id", {}, limit, offset)


@router.get("/runs", response_model=schemas.Page[schemas.Run])
def list_runs(db: Db, limit: Limit = 30, offset: Offset = 0):
    return page(db, "SELECT * FROM pipeline_runs ORDER BY started_at DESC", {}, limit, offset)


def csv_file(text: str, name: str) -> Response:
    return Response(text, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/exports/questions", response_class=Response)
def export_questions(db: Db):
    return csv_file(exports.questions_csv(db), "questions.csv")


@router.get("/exports/share-of-voice", response_class=Response)
def export_share_of_voice(db: Db):
    return csv_file(exports.share_of_voice_csv(db), "share_of_voice.csv")


def require_secret(settings: Config, authorization: Annotated[str, Header()] = "") -> None:
    token = settings.pipeline_secret.get_secret_value()
    if not token:
        raise HTTPException(503, "Manual runs are not configured")
    if not secrets.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "A valid pipeline secret is required", {"WWW-Authenticate": "Bearer"})


def _run_in_background(db: Database, settings: Settings, run_id) -> None:
    try:
        pipeline.execute(db, settings, run_id)
    except Exception:
        pass  # execute() has already logged the crash and saved the run as failed


@router.post("/pipeline/run", status_code=202, response_model=schemas.Run, dependencies=[Depends(require_secret)])
def start_run(db: Db, settings: Config, background: BackgroundTasks):
    try:
        run = runs.start(db, settings, "manual", cooldown=True)
    except runs.RunActive as exc:
        raise HTTPException(409, str(exc)) from None
    except runs.CoolingDown as exc:
        raise HTTPException(429, str(exc), {"Retry-After": str(exc.seconds)}) from None
    background.add_task(_run_in_background, db, settings, run["run_id"])
    return run
