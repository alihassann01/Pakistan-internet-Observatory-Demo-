"""
SQLAlchemy ORM models for PIO measurement records.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean, DateTime, Float, Integer, String, Text, JSON,
    create_engine
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session


class Base(DeclarativeBase):
    pass


class MeasurementRecord(Base):
    """One probe measurement, from any source."""
    __tablename__ = "measurements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    source: Mapped[str] = mapped_column(String(32), index=True)       # packet_tracer|local_probe|ioda|quick_test
    scenario: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    region: Mapped[str] = mapped_column(String(64), index=True)        # Karachi|Lahore|Islamabad
    province: Mapped[str] = mapped_column(String(64), index=True)
    isp: Mapped[str] = mapped_column(String(16), index=True)           # ISP-A|ISP-B
    asn: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    test_type: Mapped[str] = mapped_column(String(16))                 # ping|dns|http|traceroute
    target: Mapped[str] = mapped_column(String(255))
    target_scope: Mapped[str] = mapped_column(String(16), index=True)  # domestic|foreign|observatory
    result: Mapped[str] = mapped_column(String(8))                     # ok|fail
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    loss_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dns_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hops: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    samples: Mapped[int] = mapped_column(Integer, default=1)
    quality_flags: Mapped[Optional[List]] = mapped_column(JSON, nullable=True)
    # ground_truth is for evaluation ONLY; the status engine must never read this column
    ground_truth: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


def get_engine(database_url: str):
    return create_engine(database_url, connect_args={"check_same_thread": False})


def init_db(engine):
    Base.metadata.create_all(engine)
