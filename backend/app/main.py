from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.approvals import router as approvals_router
from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.campaigns import router as campaigns_router
from app.api.routes.dbm import router as dbm_router
from app.api.routes.intake import router as intake_router
from app.api.routes.lineage import router as lineage_router
from app.api.routes.operations import router as operations_router
from app.api.routes.partners import router as partners_router
from app.api.routes.reference import router as reference_router
from app.api.routes.rules import router as rules_router
from app.api.routes.runs import router as runs_router
from app.api.routes.suppression import router as suppression_router
from app.api.routes.versions import router as versions_router
from app.api.routes.widgets import router as widgets_router
from app.core.config import get_settings
from app.db.init_db import init_db, seed_initial_data

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.app_env != "test":
        try:
            init_db()
            seed_initial_data()
        except Exception:
            # Tests or environments without DB ready at import time handle DB via fixtures
            pass
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="MarketFlow Enterprise Direct-Mail Data Processing Platform",
    lifespan=lifespan,
)

_cors_origins = (
    ["*"]
    if settings.cors_allowed_origins.strip() == "*"
    else [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(campaigns_router)
app.include_router(dbm_router)
app.include_router(audit_router)
app.include_router(approvals_router)
app.include_router(partners_router)
app.include_router(rules_router)
app.include_router(reference_router)
app.include_router(suppression_router)
app.include_router(versions_router)
app.include_router(runs_router)
app.include_router(lineage_router)
app.include_router(operations_router)
app.include_router(widgets_router)
app.include_router(intake_router)


@app.get("/health", tags=["operations"])
def health_check() -> dict[str, str]:
    """Basic liveness and environment check."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }
