"""
PIO Status Engine
=================
Pure functions only. No database access. No ground_truth reads.
All thresholds come from thresholds.yaml via the ThresholdConfig object.

Call compute_region_status(records, cfg) to get a RegionStatus.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import yaml


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

@dataclass
class ThresholdConfig:
    rolling_window_seconds: int = 300
    min_samples: int = 2
    max_age_seconds: int = 600

    ping_degraded_latency_ms: float = 150.0
    ping_disrupted_loss_pct: float = 50.0
    ping_degraded_loss_pct: float = 20.0
    ping_baseline_multiplier: float = 2.0

    dns_degraded_ms: float = 300.0
    dns_fail_rate_disrupted: float = 0.75
    dns_fail_rate_degraded: float = 0.40

    http_fail_rate_disrupted: float = 0.75
    http_fail_rate_degraded: float = 0.40

    multi_signal_disrupted: int = 2
    multi_signal_degraded: int = 2

    confidence_high_min_probes: int = 3
    confidence_medium_min_probes: int = 2

    scope_rollup_domestic_ok_foreign_disrupted: str = "degraded"
    scope_rollup_domestic_degraded_foreign_disrupted: str = "disrupted"

    @staticmethod
    def from_yaml(path: str) -> "ThresholdConfig":
        with open(path, "r") as f:
            d = yaml.safe_load(f)
        cfg = ThresholdConfig()
        cfg.rolling_window_seconds = d.get("rolling_window_seconds", cfg.rolling_window_seconds)
        cfg.min_samples = d.get("min_samples", cfg.min_samples)
        cfg.max_age_seconds = d.get("max_age_seconds", cfg.max_age_seconds)

        p = d.get("ping", {})
        cfg.ping_degraded_latency_ms = p.get("degraded_latency_ms", cfg.ping_degraded_latency_ms)
        cfg.ping_disrupted_loss_pct = p.get("disrupted_loss_pct", cfg.ping_disrupted_loss_pct)
        cfg.ping_degraded_loss_pct = p.get("degraded_loss_pct", cfg.ping_degraded_loss_pct)
        cfg.ping_baseline_multiplier = p.get("baseline_multiplier", cfg.ping_baseline_multiplier)

        dns = d.get("dns", {})
        cfg.dns_degraded_ms = dns.get("degraded_ms", cfg.dns_degraded_ms)
        cfg.dns_fail_rate_disrupted = dns.get("fail_rate_disrupted", cfg.dns_fail_rate_disrupted)
        cfg.dns_fail_rate_degraded = dns.get("fail_rate_degraded", cfg.dns_fail_rate_degraded)

        http = d.get("http", {})
        cfg.http_fail_rate_disrupted = http.get("fail_rate_disrupted", cfg.http_fail_rate_disrupted)
        cfg.http_fail_rate_degraded = http.get("fail_rate_degraded", cfg.http_fail_rate_degraded)

        ms = d.get("multi_signal", {})
        cfg.multi_signal_disrupted = ms.get("disrupted_required_signals", cfg.multi_signal_disrupted)
        cfg.multi_signal_degraded = ms.get("degraded_required_signals", cfg.multi_signal_degraded)

        conf = d.get("confidence", {})
        cfg.confidence_high_min_probes = conf.get("high_min_probes", cfg.confidence_high_min_probes)
        cfg.confidence_medium_min_probes = conf.get("medium_min_probes", cfg.confidence_medium_min_probes)

        sr = d.get("scope_rollup", {})
        cfg.scope_rollup_domestic_ok_foreign_disrupted = sr.get(
            "domestic_ok_foreign_disrupted", cfg.scope_rollup_domestic_ok_foreign_disrupted
        )
        cfg.scope_rollup_domestic_degraded_foreign_disrupted = sr.get(
            "domestic_degraded_foreign_disrupted", cfg.scope_rollup_domestic_degraded_foreign_disrupted
        )
        return cfg


# ---------------------------------------------------------------------------
# Simple record dict (no ORM dependency)
# ---------------------------------------------------------------------------

@dataclass
class Record:
    """Lightweight representation used by the engine."""
    timestamp: datetime
    test_type: str        # ping|dns|http|traceroute
    target_scope: str     # domestic|foreign|observatory
    result: str           # ok|fail
    latency_ms: Optional[float]
    loss_pct: Optional[float]
    dns_ms: Optional[float]
    http_status: Optional[int]
    samples: int
    source: str           # for display; engine does not use it for logic


# ---------------------------------------------------------------------------
# Output types
# ---------------------------------------------------------------------------

StatusValue = str  # "operational"|"degraded"|"disrupted"|"insufficient_data"
ConfidenceValue = str  # "low"|"medium"|"high"


@dataclass
class Coverage:
    sample_count: int = 0
    probe_count: int = 0       # number of distinct test_types contributing
    freshness_seconds: Optional[float] = None  # seconds since most recent record


@dataclass
class ScopeStatus:
    scope: str
    status: StatusValue
    evidence: List[str] = field(default_factory=list)


@dataclass
class RegionStatus:
    region: str
    isp: str
    overall_status: StatusValue
    domestic_status: Optional[ScopeStatus] = None
    foreign_status: Optional[ScopeStatus] = None
    coverage: Coverage = field(default_factory=Coverage)
    confidence: ConfidenceValue = "low"
    last_updated: Optional[datetime] = None
    mean_latency_ms: Optional[float] = None
    mean_loss_pct: Optional[float] = None
    dns_success_rate: Optional[float] = None
    evidence: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _filter_fresh(records: List[Record], max_age: int, reference_time: datetime) -> List[Record]:
    cutoff = reference_time
    result = []
    for r in records:
        ts = r.timestamp
        # Normalize: strip timezone so comparison is naive vs naive
        if ts.tzinfo is not None:
            ts = ts.replace(tzinfo=None)
        age = (cutoff - ts).total_seconds()
        if 0 <= age <= max_age:
            result.append(r)
    return result


def _fail_rate(records: List[Record]) -> float:
    if not records:
        return 0.0
    fails = sum(1 for r in records if r.result == "fail")
    return fails / len(records)


def _mean_latency(records: List[Record]) -> Optional[float]:
    vals = [r.latency_ms for r in records if r.latency_ms is not None]
    return statistics.mean(vals) if vals else None


def _mean_loss(records: List[Record]) -> Optional[float]:
    vals = [r.loss_pct for r in records if r.loss_pct is not None]
    return statistics.mean(vals) if vals else None


def _mean_dns_ms(records: List[Record]) -> Optional[float]:
    vals = [r.dns_ms for r in records if r.dns_ms is not None]
    return statistics.mean(vals) if vals else None


# ---------------------------------------------------------------------------
# Per-type signal evaluators
# Return: ("operational"|"degraded"|"disrupted"|"insufficient_data", [evidence strings])
# ---------------------------------------------------------------------------

def _eval_ping(records: List[Record], cfg: ThresholdConfig) -> Tuple[StatusValue, List[str]]:
    pings = [r for r in records if r.test_type == "ping"]
    if not pings:
        return "insufficient_data", ["No ping measurements available"]

    lat = _mean_latency(pings)
    loss = _mean_loss(pings)
    evidence = []

    if loss is not None and loss >= cfg.ping_disrupted_loss_pct:
        evidence.append(f"Ping loss {loss:.0f}% >= disruption threshold {cfg.ping_disrupted_loss_pct:.0f}%")
        return "disrupted", evidence

    if loss is not None and loss >= cfg.ping_degraded_loss_pct:
        evidence.append(f"Ping loss {loss:.0f}% >= degraded threshold {cfg.ping_degraded_loss_pct:.0f}%")
        return "degraded", evidence

    if lat is not None and lat >= cfg.ping_degraded_latency_ms:
        evidence.append(f"Mean latency {lat:.0f} ms >= degraded threshold {cfg.ping_degraded_latency_ms:.0f} ms")
        return "degraded", evidence

    if lat is not None:
        evidence.append(f"Ping healthy: mean latency {lat:.0f} ms, loss {loss or 0:.0f}%")
    return "operational", evidence


def _eval_dns(records: List[Record], cfg: ThresholdConfig) -> Tuple[StatusValue, List[str]]:
    dns_recs = [r for r in records if r.test_type == "dns"]
    if not dns_recs:
        return "insufficient_data", ["No DNS measurements available"]

    fail_rate = _fail_rate(dns_recs)
    mean_ms = _mean_dns_ms(dns_recs)
    evidence = []

    if fail_rate >= cfg.dns_fail_rate_disrupted:
        evidence.append(f"DNS failure rate {fail_rate*100:.0f}% >= disruption threshold")
        return "disrupted", evidence

    if fail_rate >= cfg.dns_fail_rate_degraded:
        evidence.append(f"DNS failure rate {fail_rate*100:.0f}% >= degraded threshold")
        return "degraded", evidence

    if mean_ms is not None and mean_ms >= cfg.dns_degraded_ms:
        evidence.append(f"DNS resolution {mean_ms:.0f} ms >= degraded threshold {cfg.dns_degraded_ms:.0f} ms")
        return "degraded", evidence

    evidence.append(f"DNS healthy: failure rate {fail_rate*100:.0f}%"
                    + (f", mean {mean_ms:.0f} ms" if mean_ms else ""))
    return "operational", evidence


def _eval_http(records: List[Record], cfg: ThresholdConfig) -> Tuple[StatusValue, List[str]]:
    http_recs = [r for r in records if r.test_type == "http"]
    if not http_recs:
        return "insufficient_data", ["No HTTP measurements available"]

    fail_rate = _fail_rate(http_recs)
    evidence = []

    if fail_rate >= cfg.http_fail_rate_disrupted:
        evidence.append(f"HTTP failure rate {fail_rate*100:.0f}% >= disruption threshold")
        return "disrupted", evidence

    if fail_rate >= cfg.http_fail_rate_degraded:
        evidence.append(f"HTTP failure rate {fail_rate*100:.0f}% >= degraded threshold")
        return "degraded", evidence

    evidence.append(f"HTTP healthy: failure rate {fail_rate*100:.0f}%")
    return "operational", evidence


# ---------------------------------------------------------------------------
# Scope-level aggregator
# ---------------------------------------------------------------------------

STATUS_RANK = {"operational": 0, "degraded": 1, "disrupted": 2, "insufficient_data": -1}


def _scope_status(
    records: List[Record], scope: str, cfg: ThresholdConfig
) -> ScopeStatus:
    scoped = [r for r in records if r.target_scope == scope]
    if not scoped:
        return ScopeStatus(scope=scope, status="insufficient_data",
                           evidence=[f"No measurements for scope '{scope}'"])

    fresh = scoped
    if len(fresh) < cfg.min_samples:
        return ScopeStatus(scope=scope, status="insufficient_data",
                           evidence=[f"Only {len(fresh)} fresh sample(s) for scope '{scope}' (need {cfg.min_samples})"])

    ping_st, ping_ev = _eval_ping(fresh, cfg)
    dns_st, dns_ev = _eval_dns(fresh, cfg)
    http_st, http_ev = _eval_http(fresh, cfg)

    signal_map: Dict[str, Tuple[StatusValue, List[str]]] = {}
    if ping_st != "insufficient_data":
        signal_map["ping"] = (ping_st, ping_ev)
    if dns_st != "insufficient_data":
        signal_map["dns"] = (dns_st, dns_ev)
    if http_st != "insufficient_data":
        signal_map["http"] = (http_st, http_ev)

    if not signal_map:
        return ScopeStatus(scope=scope, status="insufficient_data",
                           evidence=["No typed measurements with fresh data"])

    all_evidence: List[str] = []
    for _, ev in signal_map.values():
        all_evidence.extend(ev)

    # Special case: ping (or http) confirms IP reachability while DNS fails.
    # DNS-only disruption is capped at degraded, because layer-3 is reachable.
    ping_ok = signal_map.get("ping", ("",))[0] == "operational"
    http_ok = signal_map.get("http", ("",))[0] == "operational"
    ip_reachable = ping_ok or http_ok
    dns_signal = signal_map.get("dns", ("insufficient_data",))[0]
    dns_failing = dns_signal in ("disrupted", "degraded")

    if ip_reachable and dns_failing:
        note = "DNS failing, IP reachability OK"
        if note not in all_evidence:
            all_evidence.insert(0, note)
        # DNS disruption + IP ok = at most degraded; replace dns signal with degraded
        signal_map["dns"] = ("degraded", signal_map["dns"][1])

    # Count how many signals indicate disrupted / degraded (after override above)
    disrupted_signals = [k for k, (st, _) in signal_map.items() if st == "disrupted"]
    degraded_signals  = [k for k, (st, _) in signal_map.items() if st in ("disrupted", "degraded")]

    if len(disrupted_signals) >= cfg.multi_signal_disrupted:
        return ScopeStatus(scope=scope, status="disrupted", evidence=all_evidence)

    if len(degraded_signals) >= cfg.multi_signal_degraded:
        return ScopeStatus(scope=scope, status="degraded", evidence=all_evidence)

    # Only one signal shows degraded/disrupted — take that signal's value
    max_ranked = max(signal_map.values(), key=lambda x: STATUS_RANK.get(x[0], -1))
    if max_ranked[0] in ("disrupted", "degraded"):
        return ScopeStatus(scope=scope, status=max_ranked[0], evidence=all_evidence)

    return ScopeStatus(scope=scope, status="operational", evidence=all_evidence)


# ---------------------------------------------------------------------------
# Roll-up: domestic + foreign => overall
# ---------------------------------------------------------------------------

def _rollup(domestic: ScopeStatus, foreign: Optional[ScopeStatus],
            cfg: ThresholdConfig) -> Tuple[StatusValue, List[str]]:
    if foreign is None or foreign.status == "insufficient_data":
        return domestic.status, domestic.evidence[:]

    d, f = domestic.status, foreign.status

    if d == "insufficient_data" and f == "insufficient_data":
        return "insufficient_data", ["Insufficient data for both domestic and foreign scopes"]

    if d == "insufficient_data":
        return f, foreign.evidence[:]

    if f == "insufficient_data":
        return d, domestic.evidence[:]

    # Both have data
    if d == "operational" and f == "disrupted":
        return cfg.scope_rollup_domestic_ok_foreign_disrupted, \
               ["Domestic OK; foreign access disrupted"] + foreign.evidence

    if d in ("degraded", "disrupted") and f == "disrupted":
        return cfg.scope_rollup_domestic_degraded_foreign_disrupted, \
               domestic.evidence + foreign.evidence

    # Worst of the two
    rank_d = STATUS_RANK.get(d, -1)
    rank_f = STATUS_RANK.get(f, -1)
    if rank_d >= rank_f:
        return d, domestic.evidence + foreign.evidence
    return f, domestic.evidence + foreign.evidence


# ---------------------------------------------------------------------------
# Confidence
# ---------------------------------------------------------------------------

def _confidence(records: List[Record], cfg: ThresholdConfig) -> ConfidenceValue:
    types_present = {r.test_type for r in records}
    n = len(types_present)
    if n >= cfg.confidence_high_min_probes:
        return "high"
    if n >= cfg.confidence_medium_min_probes:
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def compute_region_status(
    region: str,
    isp: str,
    records: List[Record],
    cfg: ThresholdConfig,
    reference_time: Optional[datetime] = None,
) -> RegionStatus:
    """
    Compute the status for one (region, ISP) pair from a list of Record objects.
    The engine never reads ground_truth.
    """
    if reference_time is None:
        reference_time = datetime.now(timezone.utc)
    # Normalize reference_time to naive UTC
    if reference_time.tzinfo is not None:
        reference_time = reference_time.astimezone(timezone.utc).replace(tzinfo=None)

    fresh = _filter_fresh(records, cfg.max_age_seconds, reference_time)
    total_samples = sum(r.samples for r in fresh)
    probe_count = len({r.test_type for r in fresh})

    freshness: Optional[float] = None
    if fresh:
        latest_ts = max(
            (r.timestamp.replace(tzinfo=None) if r.timestamp.tzinfo is not None else r.timestamp)
            for r in fresh
        )
        freshness = (reference_time - latest_ts).total_seconds()

    cov = Coverage(
        sample_count=total_samples,
        probe_count=probe_count,
        freshness_seconds=freshness,
    )

    if total_samples < cfg.min_samples:
        return RegionStatus(
            region=region, isp=isp,
            overall_status="insufficient_data",
            coverage=cov,
            confidence="low",
            last_updated=latest_ts if fresh else None,
            evidence=["Insufficient samples to determine status"],
        )

    domestic = _scope_status(fresh, "domestic", cfg)
    foreign = _scope_status(fresh, "foreign", cfg)

    overall, all_evidence = _rollup(domestic, foreign, cfg)
    conf = _confidence(fresh, cfg)

    mean_lat = _mean_latency(fresh)
    mean_loss = _mean_loss(fresh)

    dns_recs = [r for r in fresh if r.test_type == "dns"]
    dns_success = None
    if dns_recs:
        dns_success = sum(1 for r in dns_recs if r.result == "ok") / len(dns_recs)

    return RegionStatus(
        region=region,
        isp=isp,
        overall_status=overall,
        domestic_status=domestic,
        foreign_status=foreign,
        coverage=cov,
        confidence=conf,
        last_updated=latest_ts if fresh else None,
        mean_latency_ms=mean_lat,
        mean_loss_pct=mean_loss,
        dns_success_rate=dns_success,
        evidence=all_evidence,
    )
