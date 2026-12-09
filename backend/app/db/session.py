from collections.abc import Generator

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)

acxiom_engine = (
    create_engine(settings.acxiom_database_url, pool_pre_ping=True, future=True)
    if settings.acxiom_database_url
    else engine
)

AcxiomSessionLocal = sessionmaker(
    autocommit=False, autoflush=False, bind=acxiom_engine, class_=Session
)


def get_db() -> Generator[Session, None, None]:
    """Yield a Company/LBG database session and ensure closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_acxiom_db(db: Session = Depends(get_db)) -> Generator[Session, None, None]:
    """Yield an Acxiom Vendor RDS session (or reuse main/test session when unconfigured)."""
    if not settings.acxiom_database_url:
        yield db
        return
    acxiom_db = AcxiomSessionLocal()
    try:
        yield acxiom_db
    finally:
        acxiom_db.close()


def open_acxiom_session(fallback_db: Session) -> tuple[Session, bool]:
    """Return (session, should_close) for Acxiom Vendor RDS queries in services."""
    if not settings.acxiom_database_url:
        return fallback_db, False
    return AcxiomSessionLocal(), True
