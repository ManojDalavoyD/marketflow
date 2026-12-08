from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.approvals import router as approvals_router
from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.lineage import router as lineage_router
from app.api.routes.operations import router as operations_router
from app.api.routes.partners import router as partners_router
from app.api.routes.reference import router as reference_router
from app.api.routes.rules import router as rules_router
from app.api.routes.runs import router as runs_router
from app.api.routes.suppression import router as suppression_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="MarketFlow Enterprise Direct-Mail Data Processing Platform",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(audit_router)
app.include_router(approvals_router)
app.include_router(partners_router)
app.include_router(rules_router)
app.include_router(reference_router)
app.include_router(suppression_router)
app.include_router(runs_router)
app.include_router(lineage_router)
app.include_router(operations_router)


@app.get("/health", tags=["operations"])
def health_check() -> dict[str, str]:
    """Basic liveness and environment check."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }
