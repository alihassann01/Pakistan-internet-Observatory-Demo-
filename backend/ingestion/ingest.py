"""
Ingestion logic: validate and insert MeasurementRecord rows.
"""
from __future__ import annotations

from typing import List, Tuple

from sqlalchemy.orm import Session

from ingestion.models import MeasurementRecord
from ingestion.schema import MeasurementIn, IngestResponse

PROVINCE_MAP = {
    "Karachi": "Sindh",
    "Lahore": "Punjab",
    "Islamabad": "Islamabad Capital Territory",
}


def ingest_records(records: List[MeasurementIn], db: Session) -> IngestResponse:
    inserted = 0
    skipped = 0
    errors: List[str] = []

    for rec in records:
        try:
            # Auto-correct province
            correct_province = PROVINCE_MAP.get(rec.region, rec.province)
            flags = list(rec.quality_flags)
            if correct_province != rec.province:
                flags.append("province_autocorrected")

            # Normalize timestamp to naive UTC for SQLite compatibility
            ts = rec.timestamp
            if ts.tzinfo is not None:
                ts = ts.replace(tzinfo=None)

            row = MeasurementRecord(
                run_id=rec.run_id,
                timestamp=ts,
                source=rec.source,
                scenario=rec.scenario,
                region=rec.region,
                province=correct_province,
                isp=rec.isp,
                asn=rec.asn,
                test_type=rec.test_type,
                target=rec.target,
                target_scope=rec.target_scope,
                result=rec.result,
                latency_ms=rec.latency_ms,
                loss_pct=rec.loss_pct,
                dns_ms=rec.dns_ms,
                http_status=rec.http_status,
                hops=rec.hops,
                samples=rec.samples,
                quality_flags=flags,
                ground_truth=rec.ground_truth,
            )
            db.add(row)
            inserted += 1
        except Exception as e:
            errors.append(f"run_id={rec.run_id}: {e}")
            skipped += 1

    if inserted:
        db.commit()

    return IngestResponse(inserted=inserted, skipped=skipped, errors=errors)
