from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.auth import bootstrap_admin
from app.config import get_settings
from app.database import (
    SessionLocal,
    close_database,
    database_is_ready,
    initialize_database,
)
from app.log_config import get_logger
from app.maps.files import MapFiles
from app.rate_limit import limiter
from app.routers import (
    assets_router,
    auth_router,
    scenario_configs_router,
    scenarios_router,
    simulation_router,
)
from app.routers.simulation import cleanup_old_results
from app.services.scenario_documents import ScenarioNotFoundError
from app.services.scenario_run_planner import RevisionMismatchError
from app.storage import get_store, upload_assets

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    settings.eval_dir.mkdir(parents=True, exist_ok=True)
    settings.log_dir.mkdir(parents=True, exist_ok=True)

    initialize_database()
    with SessionLocal() as session:
        bootstrap_admin(session)

    try:
        cleanup_old_results()
    except Exception as e:
        log.warning("Cleanup failed: %s", e)
    try:
        upload_assets(get_store(), settings.base_dir / "assets")
        with SessionLocal() as session:
            MapFiles(get_store()).delete_unused(session)
    except Exception:
        log.exception("Could not sync maps and models with storage")

    yield

    close_database()


def create_app() -> FastAPI:
    settings = get_settings()
    settings.eval_dir.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title="Scenario Manager",
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        if request.url.path.startswith("/api/auth/"):
            return JSONResponse(
                status_code=422,
                content={"detail": "Invalid authentication request"},
            )

        # The rejected input is left out: it can be megabytes of OpenDRIVE or a
        # number JSON cannot hold (1e999), which would turn the 422 into a 500.
        errors = [
            {key: value for key, value in error.items() if key != "input"}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422, content={"detail": jsonable_encoder(errors)}
        )

    # Raised wherever a saved scenario revision is read.
    @app.exception_handler(ScenarioNotFoundError)
    async def scenario_not_found(request: Request, exc: ScenarioNotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(RevisionMismatchError)
    async def revision_mismatch(request: Request, exc: RevisionMismatchError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        # Config downloads name the file and report skipped generators here.
        expose_headers=["Content-Disposition", "X-Skipped-Generators"],
    )

    app.include_router(auth_router, prefix="/api")
    app.include_router(simulation_router, prefix="/api", tags=["simulation"])
    app.include_router(scenarios_router, prefix="/api", tags=["scenarios"])
    app.include_router(scenario_configs_router, prefix="/api")
    app.include_router(assets_router, prefix="/api")

    @app.get("/health")
    async def health():
        if not database_is_ready():
            raise HTTPException(status_code=503, detail="Database unavailable")
        return {"status": "ok", "db": "connected"}

    @app.get("/")
    async def root():
        return {"status": "ok"}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
