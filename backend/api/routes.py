"""
FastAPI route definitions for PIO.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ingestion.db import get_db
from ingestion.ingest import ingest_records
from ingestion.models import MeasurementRecord
from ingestion.schema import MeasurementBatch, MeasurementIn, IngestResponse, RegionType
from engine.status import (
    Record, ThresholdConfig, compute_region_status, RegionStatus
)

router = APIRouter()

_THRESHOLDS_PATH = os.path.join(os.path.dirname(__file__), "..", "thresholds.yaml")


def get_cfg() -> ThresholdConfig:
    # Re-read on every call so --reload picks up threshold changes instantly
    return ThresholdConfig.from_yaml(_THRESHOLDS_PATH)


SCENARIOS = [
    "baseline",
    "peering_comparison",
    "single_upstream_link_down",
    "both_upstream_links_down",
    "dns_failure",
    "regional_degradation",
    "no_data",
]

EXPECTED_STATUS = {
    # (scenario, region, isp) -> (overall, notes)
    ("baseline",                   None,          None):      ("operational",       "All regions, all ISPs"),
    ("peering_comparison",         None,          None):      ("operational",       "All regions, all ISPs"),
    ("single_upstream_link_down",  None,          "ISP-A"):   ("operational",       "After BGP reconvergence"),
    ("single_upstream_link_down",  None,          "ISP-B"):   ("operational",       "Unaffected"),
    ("both_upstream_links_down",   None,          None):      ("degraded",          "Domestic OK, foreign disrupted"),
    ("dns_failure",                None,          None):      ("degraded",          "DNS failing, IP reachability OK"),
    ("regional_degradation",       "Lahore",      "ISP-A"):   ("degraded",          "High latency + loss"),
    ("regional_degradation",       "Karachi",     None):      ("operational",       "Unaffected"),
    ("regional_degradation",       "Islamabad",   None):      ("operational",       "Unaffected"),
    ("no_data",                    "Islamabad",   "ISP-A"):   ("insufficient_data", "Probe stopped"),
    ("no_data",                    "Karachi",     None):      ("operational",       "Unaffected"),
    ("no_data",                    "Lahore",      None):      ("operational",       "Unaffected"),
}


def _scenario_reference(db: Session, scenario: Optional[str]) -> datetime:
    if scenario:
        latest = db.scalar(select(func.max(MeasurementRecord.timestamp)).where(
            MeasurementRecord.scenario == scenario,
        ))
        if latest is not None:
            return latest
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _orm_to_record(row: MeasurementRecord) -> Record:
    ts = row.timestamp
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return Record(
        timestamp=ts,
        test_type=row.test_type,
        target_scope=row.target_scope,
        result=row.result,
        latency_ms=row.latency_ms,
        loss_pct=row.loss_pct,
        dns_ms=row.dns_ms,
        http_status=row.http_status,
        samples=row.samples,
        source=row.source,
    )


def _region_status_to_dict(rs: RegionStatus) -> Dict[str, Any]:
    def scope_dict(ss):
        if ss is None:
            return None
        return {"scope": ss.scope, "status": ss.status, "evidence": ss.evidence}

    return {
        "region": rs.region,
        "isp": rs.isp,
        "overall_status": rs.overall_status,
        "domestic_status": scope_dict(rs.domestic_status),
        "foreign_status": scope_dict(rs.foreign_status),
        "coverage": {
            "sample_count": rs.coverage.sample_count,
            "probe_count": rs.coverage.probe_count,
            "freshness_seconds": rs.coverage.freshness_seconds,
        },
        "confidence": rs.confidence,
        "last_updated": rs.last_updated.replace(tzinfo=timezone.utc).isoformat() if rs.last_updated else None,
        "mean_latency_ms": rs.mean_latency_ms,
        "mean_loss_pct": rs.mean_loss_pct,
        "dns_success_rate": rs.dns_success_rate,
        "evidence": rs.evidence,
    }


# ---------------------------------------------------------------------------
# POST /ingest
# ---------------------------------------------------------------------------

@router.post("/ingest", response_model=IngestResponse)
def ingest(batch: MeasurementBatch, db: Session = Depends(get_db)):
    """Accept a batch of measurement records."""
    if os.environ.get("PIO_HOSTED_DEMO") == "1":
        raise HTTPException(status_code=403, detail="Bulk ingestion is disabled on the public demo.")
    return ingest_records(batch.records, db)


# ---------------------------------------------------------------------------
# GET /status
# ---------------------------------------------------------------------------

@router.get("/scenario-timeline")
def get_scenario_timeline(scenario: str, db: Session = Depends(get_db)):
    """Return one playback frame per recorded second, using the latest sample in each."""
    timestamps = db.scalars(
        select(MeasurementRecord.timestamp)
        .where(MeasurementRecord.scenario == scenario)
        .distinct()
        .order_by(MeasurementRecord.timestamp)
    )
    frames = {ts.replace(microsecond=0): ts for ts in timestamps}
    return {"timestamps": [
        ts.replace(tzinfo=timezone.utc).isoformat() for ts in frames.values()
    ]}


@router.get("/status")
def get_status(
    scenario: Optional[str] = Query(None),
    region: Optional[str] = Query(None),
    isp: Optional[str] = Query(None),
    since_minutes: int = Query(120),
    at: Optional[datetime] = Query(None),
    test_type: Optional[Literal["ping", "dns", "http", "traceroute"]] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Return current status per (region, ISP).
    Uses records from the last `since_minutes` minutes (default 120).
    A named scenario is evaluated at its latest recorded measurement.
    """
    cfg = get_cfg()
    # Seed/demo scenario records may be hours old; extend window for them
    effective_minutes = since_minutes if not scenario else max(since_minutes, 60 * 24 * 7)
    if at is not None and not scenario:
        raise HTTPException(status_code=422, detail="Playback requires a named scenario")
    reference = _scenario_reference(db, scenario)
    if at is not None:
        reference = at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at
    cutoff = reference - timedelta(minutes=effective_minutes)

    q = select(MeasurementRecord).where(MeasurementRecord.timestamp.between(cutoff, reference))
    if scenario:
        q = q.where(MeasurementRecord.scenario == scenario)
    if test_type:
        q = q.where(MeasurementRecord.test_type == test_type)
    if region:
        q = q.where(MeasurementRecord.region == region)
    if isp:
        q = q.where(MeasurementRecord.isp == isp)

    rows = db.execute(q).scalars().all()

    # Group by (region, isp)
    groups: Dict[tuple, List[Record]] = {}
    for row in rows:
        key = (row.region, row.isp)
        groups.setdefault(key, []).append(_orm_to_record(row))

    results = []
    for (reg, isp_name), records in sorted(groups.items()):
        rs = compute_region_status(reg, isp_name, records, cfg, reference_time=reference)
        results.append(_region_status_to_dict(rs))

    return {"status": results, "as_of": reference.replace(tzinfo=timezone.utc).isoformat()}


# ---------------------------------------------------------------------------
# GET /regions
# ---------------------------------------------------------------------------

@router.get("/regions")
def get_regions(db: Session = Depends(get_db)):
    """List all regions and provinces with their latest data freshness."""
    rows = db.execute(
        select(
            MeasurementRecord.region,
            MeasurementRecord.province,
            func.max(MeasurementRecord.timestamp).label("latest"),
            func.count().label("count"),
        ).group_by(MeasurementRecord.region, MeasurementRecord.province)
    ).all()

    return {
        "regions": [
            {
                "region": r.region,
                "province": r.province,
                "latest_measurement": r.latest.isoformat() if r.latest else None,
                "record_count": r.count,
            }
            for r in rows
        ]
    }


# ---------------------------------------------------------------------------
# GET /history
# ---------------------------------------------------------------------------

@router.get("/history")
def get_history(
    region: str = Query(...),
    isp: str = Query(...),
    metric: str = Query("latency_ms"),
    scenario: Optional[str] = Query(None),
    hours: int = Query(24),
    at: Optional[datetime] = Query(None),
    db: Session = Depends(get_db),
):
    """Return time-series data for a region/ISP pair."""
    reference = _scenario_reference(db, scenario)
    if scenario and at is not None:
        reference = at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at
    cutoff = reference - timedelta(hours=hours)
    q = (
        select(MeasurementRecord)
        .where(
            MeasurementRecord.region == region,
            MeasurementRecord.isp == isp,
            MeasurementRecord.timestamp.between(cutoff, reference),
        )
        .order_by(MeasurementRecord.timestamp)
    )
    if scenario:
        q = q.where(MeasurementRecord.scenario == scenario)

    rows = db.execute(q).scalars().all()

    points = []
    for row in rows:
        val = getattr(row, metric, None)
        if val is not None:
            points.append({
                "timestamp": row.timestamp.replace(tzinfo=timezone.utc).isoformat(),
                "value": val,
                "test_type": row.test_type,
                "result": row.result,
                "source": row.source,
                "scenario": row.scenario,
            })

    return {
        "region": region,
        "isp": isp,
        "metric": metric,
        "points": points,
    }


# ---------------------------------------------------------------------------
# GET /incidents
# ---------------------------------------------------------------------------

@router.get("/incidents")
def get_incidents(
    scenario: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Return a list of scenarios present in the database with summary stats."""
    q = select(
        MeasurementRecord.scenario,
        func.min(MeasurementRecord.timestamp).label("started"),
        func.max(MeasurementRecord.timestamp).label("ended"),
        func.count().label("record_count"),
    ).group_by(MeasurementRecord.scenario).order_by(func.min(MeasurementRecord.timestamp).desc())

    if scenario:
        q = q.where(MeasurementRecord.scenario == scenario)

    rows = db.execute(q).all()

    return {
        "incidents": [
            {
                "scenario": r.scenario,
                "started": r.started.isoformat() if r.started else None,
                "ended": r.ended.isoformat() if r.ended else None,
                "record_count": r.record_count,
            }
            for r in rows
        ]
    }


# ---------------------------------------------------------------------------
# GET /comparison
# ---------------------------------------------------------------------------

@router.get("/comparison")
def get_comparison(
    region_a: str = Query(...),
    isp_a: str = Query(...),
    region_b: str = Query(...),
    isp_b: str = Query(...),
    scenario: Optional[str] = Query(None),
    since_minutes: int = Query(10),
    db: Session = Depends(get_db),
):
    """Compare status of two (region, ISP) pairs side by side."""
    cfg = get_cfg()
    reference = _scenario_reference(db, scenario)
    window = max(since_minutes, 60 * 24 * 7) if scenario else since_minutes
    cutoff = reference - timedelta(minutes=window)

    def _fetch(reg: str, isp: str) -> Dict[str, Any]:
        q = select(MeasurementRecord).where(
            MeasurementRecord.region == reg,
            MeasurementRecord.isp == isp,
            MeasurementRecord.timestamp.between(cutoff, reference),
        )
        if scenario:
            q = q.where(MeasurementRecord.scenario == scenario)
        rows = db.execute(q).scalars().all()
        records = [_orm_to_record(r) for r in rows]
        rs = compute_region_status(reg, isp, records, cfg, reference_time=reference)
        return _region_status_to_dict(rs)

    return {
        "a": _fetch(region_a, isp_a),
        "b": _fetch(region_b, isp_b),
    }


# ---------------------------------------------------------------------------
# GET /scenarios
# ---------------------------------------------------------------------------

@router.get("/scenarios")
def list_scenarios():
    """Return the list of known scenarios and their expected outcomes."""
    return {"scenarios": SCENARIOS}


# ---------------------------------------------------------------------------
# GET /evaluation
# ---------------------------------------------------------------------------

@router.get("/evaluation")
def get_evaluation(
    scenario: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """
    For each scenario, compare ground_truth (from records) with the status
    the engine computed, and check against the expected status.
    """
    cfg = get_cfg()
    results = []

    scenarios_to_check = [scenario] if scenario else SCENARIOS

    for sc in scenarios_to_check:
        # Fetch all records for this scenario
        rows = db.execute(
            select(MeasurementRecord).where(MeasurementRecord.scenario == sc)
        ).scalars().all()

        if not rows:
            results.append({
                "scenario": sc,
                "status": "no_data",
                "rows": [],
            })
            continue

        # Group by (region, isp)
        groups: Dict[tuple, List] = {}
        ground_truths: Dict[tuple, str] = {}
        for row in rows:
            key = (row.region, row.isp)
            groups.setdefault(key, []).append(_orm_to_record(row))
            if row.ground_truth:
                ground_truths[key] = row.ground_truth

        reference = max(row.timestamp for row in rows)
        rows_out = []
        for (reg, isp_name), records in sorted(groups.items()):
            rs = compute_region_status(reg, isp_name, records, cfg, reference_time=reference)
            computed = rs.overall_status

            # Look up expected
            expected = None
            for key_pattern, (exp_status, _) in EXPECTED_STATUS.items():
                sc_match = key_pattern[0] == sc
                reg_match = key_pattern[1] is None or key_pattern[1] == reg
                isp_match = key_pattern[2] is None or key_pattern[2] == isp_name
                if sc_match and reg_match and isp_match:
                    expected = exp_status
                    break

            gt = ground_truths.get((reg, isp_name))
            passed = (expected is None or computed == expected)

            rows_out.append({
                "region": reg,
                "isp": isp_name,
                "ground_truth": gt,
                "computed_status": computed,
                "expected_status": expected,
                "pass": passed,
                "evidence": rs.evidence[:3],  # top 3 for display
            })

        all_pass = all(r["pass"] for r in rows_out if r["expected_status"] is not None)
        results.append({
            "scenario": sc,
            "overall_pass": all_pass,
            "rows": rows_out,
        })

    return {"evaluation": results}


# ---------------------------------------------------------------------------
# POST /quick-test
# ---------------------------------------------------------------------------

@router.get("/quick-test/probe", status_code=204)
def quick_test_probe():
    """Return a small same-origin response for the browser connectivity check."""
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


class QuickTestResult(BaseModel):
    latency_ms: Optional[float] = Field(default=None, ge=0, le=60_000)
    http_ok: bool = False
    coarse_area: RegionType
    isp_hint: Optional[Literal["ISP-A", "ISP-B", "Other"]] = None
    consent: bool


class QuickTestMeasurement(MeasurementIn):
    isp: Literal["ISP-A", "ISP-B", "Unknown"]


@router.post("/quick-test")
def submit_quick_test(
    result: QuickTestResult,
    db: Session = Depends(get_db),
):
    """Store one HTTP observation, with its response time when available."""
    if not result.consent:
        raise HTTPException(status_code=400, detail="Consent required to submit a test.")

    provinces = {"Karachi": "Sindh", "Lahore": "Punjab", "Islamabad": "Islamabad Capital Territory"}
    isp = result.isp_hint if result.isp_hint in {"ISP-A", "ISP-B"} else "Unknown"
    record = QuickTestMeasurement(
        run_id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc),
        source="quick_test",
        region=result.coarse_area,
        province=provinces[result.coarse_area],
        isp=isp,
        test_type="http",
        target="/api/quick-test/probe",
        target_scope="observatory",
        result="ok" if result.http_ok else "fail",
        latency_ms=result.latency_ms if result.http_ok else None,
        quality_flags=["voluntary_browser_test", "anonymized"],
    )
    response = ingest_records([record], db)
    if response.inserted != 1:
        raise HTTPException(status_code=500, detail="Could not store the test result.")
    return {"message": "Thank you. Your anonymised result has been recorded.", "inserted": response.inserted}


# ---------------------------------------------------------------------------
# GET /ioda
# ---------------------------------------------------------------------------

@router.get("/ioda")
def get_ioda_data(refresh: bool = False):
    """Return IODA signals, using the last available snapshot if the feed is unavailable."""
    from api.ioda import get_cached_ioda
    return get_cached_ioda(refresh=refresh)
