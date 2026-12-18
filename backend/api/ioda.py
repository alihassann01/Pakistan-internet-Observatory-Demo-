"""Fetch Pakistan's IODA time series and retain the last successful snapshot."""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import Any

import httpx

CACHE_PATH = Path(__file__).parent.parent / "data" / "cache" / "ioda_pk.json"
SIGNALS_URL = "https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/PK"
CACHE_TTL_SECONDS = 900
RETRY_AFTER_SECONDS = 60

log = logging.getLogger(__name__)
_cache: dict[str, Any] = {}
_last_fetched = 0.0
_lock = Lock()


def _load_fallback() -> dict[str, Any]:
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("signals"), list):
            meta = data.get("_meta", {})
            if meta.get("source") in {"ioda_live", "ioda_cached_snapshot"} and data["signals"]:
                is_reference = meta.get("endpoint") == "reference_data"
                data["_meta"] = {
                    **meta,
                    "source": "ioda_reference_snapshot" if is_reference else "ioda_cached_snapshot",
                    "warning": (
                        "Live data is unavailable. Showing the project's bundled reference data."
                        if is_reference else "Live data is unavailable. Showing the last fetched snapshot."
                    ),
                }
                return data
    except (OSError, ValueError):
        pass
    return {
        "_meta": {"source": "ioda_unavailable", "warning": "No live or cached signals are available."},
        "signals": [],
    }


def _save_snapshot(result: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=CACHE_PATH.parent, delete=False,
        ) as snapshot:
            temporary_path = Path(snapshot.name)
            json.dump(result, snapshot)
        temporary_path.replace(CACHE_PATH)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def fetch_ioda(hours_back: int = 24) -> dict[str, Any]:
    until = int(time.time())
    start = until - hours_back * 3600
    try:
        response = httpx.get(
            SIGNALS_URL,
            params={"from": start, "until": until},
            timeout=10.0,
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        raw = response.json()
        if not isinstance(raw, dict) or raw.get("error") or not isinstance(raw.get("data"), list):
            raise ValueError("Unexpected IODA response")

        signals = []
        for group in raw["data"]:
            for entry in group if isinstance(group, list) else [group]:
                if not isinstance(entry, dict) or not isinstance(entry.get("values"), list):
                    raise ValueError("Unexpected IODA signal series")
                signals.append({
                    "entity_type": entry.get("entityType", "country"),
                    "entity_code": entry.get("entityCode", "PK"),
                    "entity_name": entry.get("entityName", "Pakistan"),
                    "datasource": entry.get("datasource", "unknown"),
                    "subtype": entry.get("subtype"),
                    "from": entry.get("from", start),
                    "until": entry.get("until", until),
                    "step": entry.get("step"),
                    "values": entry["values"],
                })
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("IODA request failed: %s", exc)
        return _load_fallback()

    result = {
        "_meta": {
            "source": "ioda_live",
            "endpoint": "signals_raw",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        },
        "signals": signals,
    }
    if signals:
        try:
            _save_snapshot(result)
        except OSError as exc:
            log.warning("Could not save the IODA snapshot: %s", exc)
    return result


def get_cached_ioda(refresh: bool = False) -> dict[str, Any]:
    """Refresh periodically or when the dashboard explicitly requests an update."""
    global _cache, _last_fetched
    with _lock:
        ttl = CACHE_TTL_SECONDS if _cache.get("_meta", {}).get("source") == "ioda_live" else RETRY_AFTER_SECONDS
        if refresh or not _cache or time.monotonic() - _last_fetched >= ttl:
            _cache = fetch_ioda()
            _last_fetched = time.monotonic()
        return _cache
