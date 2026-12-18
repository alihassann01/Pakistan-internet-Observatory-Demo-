"""
Pydantic schemas for ingest validation and API responses.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


SourceType = Literal["packet_tracer", "local_probe", "ioda", "quick_test"]
RegionType = Literal["Karachi", "Lahore", "Islamabad"]
ISPType = Literal["ISP-A", "ISP-B"]
TestType = Literal["ping", "dns", "http", "traceroute"]
TargetScope = Literal["domestic", "foreign", "observatory"]
ResultType = Literal["ok", "fail"]


class MeasurementIn(BaseModel):
    run_id: str = Field(..., max_length=64)
    timestamp: datetime
    source: SourceType
    scenario: Optional[str] = None
    region: RegionType
    province: str
    isp: ISPType
    asn: Optional[int] = None
    test_type: TestType
    target: str = Field(..., max_length=255)
    target_scope: TargetScope
    result: ResultType
    latency_ms: Optional[float] = None
    loss_pct: Optional[float] = None
    dns_ms: Optional[float] = None
    http_status: Optional[int] = None
    hops: Optional[int] = None
    samples: int = Field(default=1, ge=1)
    quality_flags: List[str] = Field(default_factory=list)
    # ground_truth is accepted in input but NEVER used by the status engine
    ground_truth: Optional[str] = None

    @field_validator("province")
    @classmethod
    def province_matches_region(cls, v: str, info) -> str:
        mapping = {
            "Karachi": "Sindh",
            "Lahore": "Punjab",
            "Islamabad": "Islamabad Capital Territory",
        }
        region = info.data.get("region")
        if region and mapping.get(region) != v:
            # Auto-correct silently and add quality flag downstream
            return mapping.get(region, v)
        return v


class MeasurementBatch(BaseModel):
    records: List[MeasurementIn]


class IngestResponse(BaseModel):
    inserted: int
    skipped: int
    errors: List[str] = Field(default_factory=list)
