import logging
import secrets
import time
import uuid
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from slowapi.middleware import SlowAPIMiddleware

from backend.config import get_settings
from backend.database import close_db
from backend.domains.atividade.routes import atividade_router
from backend.domains.badges.routes import badges_router
from backend.domains.boards.routes import boards_router
from backend.domains.companion.routes import companion_router, screenshots_router
from backend.domains.conexoes.routes import conexoes_router
from backend.domains.contratacao.routes import (
    candidaturas_router,
    contratacao_router,
    vagas_router,
)
from backend.domains.creditos.routes import creditos_router
from backend.domains.leads.routes import leads_router, public_leads_router
from backend.domains.loja.routes import loja_router
from backend.domains.ponto.routes import ponto_router
from backend.domains.presenca.routes import presenca_router
from backend.domains.social.routes import social_router
from backend.domains.usuarios.routes import auth_router, users_router
from backend.error import register_exception_handlers
from backend.infra.limiter import limiter
from backend.infra.metrics import http_request_duration, http_request_errors, http_requests

request_logger = logging.getLogger("backend.request")


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # Cleanup database connection pool
    await close_db()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="UniLaunch Platform Backend API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Attach Rate Limiter to app state
    app.state.limiter = limiter

    # Rate Limiter Middleware
    app.add_middleware(SlowAPIMiddleware)

    @app.middleware("http")
    async def request_tracing(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID")
        if not request_id or len(request_id) > 128:
            request_id = str(uuid.uuid4())

        started_at = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            route = request.scope.get("route")
            route_name = route.path if route is not None else "unmatched"
            labels = {"method": request.method, "route": route_name}
            http_requests.labels(**labels, status_code="500").inc()
            http_request_errors.labels(**labels, status_class="5xx").inc()
            http_request_duration.labels(**labels).observe(time.perf_counter() - started_at)
            raise

        elapsed_ms = (time.perf_counter() - started_at) * 1000
        route = request.scope.get("route")
        route_name = route.path if route is not None else "unmatched"
        labels = {"method": request.method, "route": route_name}
        http_requests.labels(**labels, status_code=str(response.status_code)).inc()
        if response.status_code >= 400:
            status_class = f"{response.status_code // 100}xx"
            http_request_errors.labels(**labels, status_class=status_class).inc()
        http_request_duration.labels(**labels).observe(elapsed_ms / 1000)
        response.headers["X-Request-ID"] = request_id
        request_logger.info(
            "request_completed request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.public_app_url, "http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register Exception Handlers
    register_exception_handlers(app)

    # Health Check
    @app.get("/health", tags=["health"])
    async def health():
        return {"status": "ok"}

    @app.get("/metrics", include_in_schema=False)
    async def metrics(authorization: str | None = Header(default=None)) -> Response:
        if settings.metrics_token:
            expected = f"Bearer {settings.metrics_token}"
            if authorization is None or not secrets.compare_digest(authorization, expected):
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    # Include Routers with /api/v1 prefix
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(users_router, prefix="/api/v1")
    app.include_router(conexoes_router, prefix="/api/v1")
    app.include_router(presenca_router, prefix="/api/v1")
    app.include_router(public_leads_router, prefix="/api/v1")
    app.include_router(leads_router, prefix="/api/v1")
    app.include_router(boards_router, prefix="/api/v1")
    app.include_router(contratacao_router, prefix="/api/v1")
    app.include_router(vagas_router, prefix="/api/v1")
    app.include_router(candidaturas_router, prefix="/api/v1")
    app.include_router(badges_router, prefix="/api/v1")
    app.include_router(creditos_router, prefix="/api/v1")
    app.include_router(loja_router, prefix="/api/v1")
    app.include_router(ponto_router, prefix="/api/v1")
    app.include_router(companion_router, prefix="/api/v1")
    app.include_router(screenshots_router, prefix="/api/v1")
    app.include_router(atividade_router, prefix="/api/v1")
    app.include_router(social_router, prefix="/api/v1")

    return app


app = create_app()


def start():
    settings = get_settings()
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )


if __name__ == "__main__":
    start()
