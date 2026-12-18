"""
PIO Backend — FastAPI application entry point.
Run with:  uvicorn main:app --reload --port 8000
"""
from __future__ import annotations

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ingestion.db import get_engine
from ingestion.models import Base
from api.routes import router
from api.ioda import get_cached_ioda

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("pio")

app = FastAPI(
    title="Pakistan Internet Observatory API",
    version="0.1.0",
    description=(
        "PIO backend: ingest measurement records, compute regional status, "
        "serve the dashboard API. Source field is always visible. "
        "Data from the emulated network is labelled packet_tracer; "
        "live probe data is labelled local_probe; public data is labelled ioda; "
        "voluntary tests are labelled quick_test."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.on_event("startup")
async def startup():
    # Ensure tables exist
    engine = get_engine()
    Base.metadata.create_all(engine)

    # Seed the database if empty
    _seed_if_empty()

    # Kick off IODA background fetch (non-blocking)
    import threading
    threading.Thread(target=_background_ioda, daemon=True).start()

    log.info("PIO backend started.")


def _seed_if_empty():
    """Insert seed data for the 7 scenarios if the database has no rows."""
    from sqlalchemy.orm import Session
    from sqlalchemy import select, func
    from ingestion.models import MeasurementRecord
    from engine.seed_data import get_seed_records
    from ingestion.schema import MeasurementIn
    from ingestion.ingest import ingest_records

    engine = get_engine()
    with Session(engine) as db:
        count = db.execute(select(func.count()).select_from(MeasurementRecord)).scalar()
        if count and count > 0:
            log.info(f"Database has {count} records; skipping seed.")
            return

    log.info("Database empty — seeding 7 scenarios...")
    raw = get_seed_records()
    parsed = [MeasurementIn(**r) for r in raw]

    with Session(engine) as db:
        result = ingest_records(parsed, db)
        log.info(f"Seeded {result.inserted} records ({result.skipped} skipped).")


def _background_ioda():
    """Pre-warm IODA cache at startup."""
    try:
        get_cached_ioda()
        log.info("IODA cache warmed.")
    except Exception as e:
        log.warning(f"IODA pre-fetch failed (fallback cache will be used): {e}")


if os.environ.get("PIO_HOSTED_DEMO") != "1":
    @app.get("/")
    def root():
        return {
            "name": "Pakistan Internet Observatory",
            "version": "0.1.0",
            "docs": "/docs",
            "api": "/api",
        }
