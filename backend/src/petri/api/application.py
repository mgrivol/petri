import sqlite3
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from petri import __version__
from petri.api.routes import router
from petri.config import Settings
from petri.errors import PetriError
from petri.storage.database import Database
from petri.storage.images import ImageStore
from petri.storage.repository import Repository

LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.repository = Repository(
            Database(settings.workspace / "petri.sqlite3")
        )
        app.state.images = ImageStore(settings.workspace, settings.cache)
        yield

    app = FastAPI(
        title="petri",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )

    @app.middleware("http")
    async def same_origin_only(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Keep other sites open in the same browser away from the local service."""
        origin = request.headers.get("origin")
        same_origin = (
            origin is None or origin == f"http://{request.headers.get('host')}"
        )
        if request.url.hostname not in LOOPBACK_HOSTS or not same_origin:
            return _problem(
                403, "foreign_origin", "Requests must come from petri itself."
            )
        return await call_next(request)

    @app.exception_handler(PetriError)
    async def explain(_: Request, error: PetriError) -> JSONResponse:
        return _problem(error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def explain_validation(
        _: Request, error: RequestValidationError
    ) -> JSONResponse:
        first = error.errors()[0]
        field = ".".join(str(part) for part in first["loc"][1:])
        return _problem(422, "invalid_request", f"{field}: {first['msg']}")

    @app.exception_handler(sqlite3.OperationalError)
    @app.exception_handler(OSError)
    async def storage_failed(_: Request, error: Exception) -> JSONResponse:
        return _problem(
            503, "storage_failed", f"The workspace could not be written: {error}"
        )

    app.include_router(router)
    if settings.static_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True))
    return app


def _problem(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message}, status_code=status)
