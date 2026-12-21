"""Builds the web application."""
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from .. import logs, schemas
from ..config import Settings
from ..database import UNAVAILABLE, Database
from ..database.migrate import migrate
from . import routes

log = logging.getLogger(__name__)
CODES = {401: "unauthorized", 404: "not_found", 405: "method_not_allowed", 409: "conflict", 422: "invalid_request",
         429: "too_many_requests", 500: "internal_error", 503: "unavailable"}


def error(status: int, message: str, headers=None) -> JSONResponse:
    return JSONResponse({"error": {"code": CODES.get(status, "error"), "message": message}}, status, headers)


def create_app(settings: Settings, db: Database | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logs.configure(settings.log_level)
        app.state.db = db or Database(settings.database_url.get_secret_value())
        try:
            migrate(app.state.db)
        except (psycopg.Error, *UNAVAILABLE) as exc:
            # Keep serving so /api/health can report it. Data routes answer 503, never sample data.
            log.error("database not ready at startup", extra={"error": type(exc).__name__})
        yield
        if db is None:
            app.state.db.close()

    app = FastAPI(title="Pilgrim Pulse", version="2.0", lifespan=lifespan,
                  responses={422: {"model": schemas.ErrorResponse}, 503: {"model": schemas.ErrorResponse}})
    app.state.settings = settings
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_methods=["GET", "POST"],
                       allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        started, status = time.perf_counter(), 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            log.info("request", extra={"method": request.method, "path": request.url.path, "status": status,
                                       "ms": round((time.perf_counter() - started) * 1000)})

    @app.exception_handler(HTTPException)
    async def on_http_error(_: Request, exc: HTTPException):
        return error(exc.status_code, str(exc.detail), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def on_invalid(_: Request, exc: RequestValidationError):
        return error(422, "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()))

    async def on_unavailable(_: Request, exc: Exception):
        log.error("database unavailable", extra={"error": type(exc).__name__})
        return error(503, "The database is unavailable")

    for kind in (*UNAVAILABLE, psycopg.errors.UndefinedTable):
        app.add_exception_handler(kind, on_unavailable)

    @app.exception_handler(Exception)
    async def on_crash(_: Request, exc: Exception):
        return error(500, "Something went wrong on the server")

    app.include_router(routes.router)
    # render.yaml still checks this older address.
    app.add_api_route("/api/v1/health", routes.health, include_in_schema=False, response_model=schemas.Health)

    # In production the built dashboard is served from the same address as the API.
    dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app
