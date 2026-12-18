"""
Database session management. The engine URL comes from the environment variable
DATABASE_URL (default: SQLite file in the project root).
"""
from __future__ import annotations

import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from ingestion.models import Base

_DEFAULT_DB = "sqlite:///./pio.db"


@lru_cache(maxsize=1)
def _get_engine():
    url = os.environ.get("DATABASE_URL", _DEFAULT_DB)
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(url, connect_args=connect_args)
    Base.metadata.create_all(engine)
    return engine


def get_engine():
    return _get_engine()


SessionLocal = sessionmaker(autocommit=False, autoflush=False)


def get_db() -> Session:
    engine = get_engine()
    SessionLocal.configure(bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
