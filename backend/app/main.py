from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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


@app.get("/health", tags=["operations"])
def health_check() -> dict[str, str]:
    """Basic liveness and environment check."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }
