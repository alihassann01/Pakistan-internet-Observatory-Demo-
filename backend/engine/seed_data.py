"""
Seed data for the 7 PIO test scenarios.
All records are labelled source='packet_tracer' because they come from
the Cisco Packet Tracer lab. ground_truth records the injected failure;
the status engine never reads that field.

Call get_seed_records() to get List[dict] ready for /ingest.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

REGIONS = [
    {"region": "Karachi",   "province": "Sindh",                      "isp": "ISP-A", "asn": 65101},
    {"region": "Lahore",    "province": "Punjab",                     "isp": "ISP-A", "asn": 65101},
    {"region": "Islamabad", "province": "Islamabad Capital Territory", "isp": "ISP-A", "asn": 65101},
    {"region": "Karachi",   "province": "Sindh",                      "isp": "ISP-B", "asn": 65102},
    {"region": "Lahore",    "province": "Punjab",                     "isp": "ISP-B", "asn": 65102},
    {"region": "Islamabad", "province": "Islamabad Capital Territory", "isp": "ISP-B", "asn": 65102},
]


def _ts(offset_seconds: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(seconds=offset_seconds)).isoformat()


def _rec(scenario: str, region_info: dict, test_type: str, target_scope: str,
         result: str, latency_ms=None, loss_pct=None, dns_ms=None,
         http_status=None, hops=None, samples=5,
         quality_flags=None, ground_truth=None,
         offset_seconds: int = 0) -> dict:
    return {
        "run_id": str(uuid.uuid4()),
        "timestamp": _ts(offset_seconds),
        "source": "packet_tracer",
        "scenario": scenario,
        "region": region_info["region"],
        "province": region_info["province"],
        "isp": region_info["isp"],
        "asn": region_info["asn"],
        "test_type": test_type,
        "target": f"target.{'domestic' if target_scope=='domestic' else 'foreign'}.pk",
        "target_scope": target_scope,
        "result": result,
        "latency_ms": latency_ms,
        "loss_pct": loss_pct,
        "dns_ms": dns_ms,
        "http_status": http_status,
        "hops": hops,
        "samples": samples,
        "quality_flags": quality_flags or [],
        "ground_truth": ground_truth,
    }


def _healthy_region(scenario: str, ri: dict, offset: int = 0) -> List[dict]:
    """Generate a full set of healthy records for one region/ISP."""
    return [
        _rec(scenario, ri, "ping",  "domestic", "ok", latency_ms=12.0, loss_pct=0.0, offset_seconds=offset),
        _rec(scenario, ri, "ping",  "foreign",  "ok", latency_ms=35.0, loss_pct=0.0, offset_seconds=offset),
        _rec(scenario, ri, "dns",   "domestic", "ok", dns_ms=8.0,  offset_seconds=offset),
        _rec(scenario, ri, "dns",   "foreign",  "ok", dns_ms=22.0, offset_seconds=offset),
        _rec(scenario, ri, "http",  "domestic", "ok", http_status=200, offset_seconds=offset),
        _rec(scenario, ri, "http",  "foreign",  "ok", http_status=200, offset_seconds=offset),
    ]


def scenario_1_baseline() -> List[dict]:
    """Scenario 1: All regions operational."""
    records = []
    for ri in REGIONS:
        records.extend(_healthy_region("baseline", ri))
    return records


def scenario_2_peering_comparison() -> List[dict]:
    """
    Scenario 2: Show IXP vs non-IXP path with traceroute.
    With IXP: 5 hops, 18 ms. Without IXP (via transit): 9 hops, 42 ms.
    All still operational.
    """
    records = []
    for ri in REGIONS:
        records.extend(_healthy_region("peering_comparison", ri))
        # With IXP (ISP-A <-> ISP-B via IXP)
        records.append(_rec("peering_comparison", ri, "traceroute", "domestic", "ok",
                            latency_ms=18.0, hops=5,
                            quality_flags=["via_ixp"], ground_truth="ixp_active"))
        # Without IXP (simulated via transit)
        records.append(_rec("peering_comparison", ri, "traceroute", "domestic", "ok",
                            latency_ms=42.0, hops=9,
                            quality_flags=["via_transit"], ground_truth="ixp_bypassed"))
    return records


def scenario_3_single_upstream_link_down() -> List[dict]:
    """
    Scenario 3: ISP-A's first upstream link fails.
    During BGP convergence (~60s), foreign scope is disrupted for ISP-A.
    ISP-B continues to reach foreign targets. After convergence, ISP-A recovers.
    """
    records = []
    # ISP-B — fully healthy throughout
    for ri in [r for r in REGIONS if r["isp"] == "ISP-B"]:
        records.extend(_healthy_region("single_upstream_link_down", ri))

    # ISP-A — domestic OK throughout, foreign disrupted at t=-120s, recovers at t=-30s
    for ri in [r for r in REGIONS if r["isp"] == "ISP-A"]:
        # domestic always OK
        records.append(_rec("single_upstream_link_down", ri, "ping", "domestic", "ok",
                            latency_ms=12.0, loss_pct=0.0, ground_truth="single_upstream_link_down"))
        records.append(_rec("single_upstream_link_down", ri, "dns", "domestic", "ok",
                            dns_ms=8.0, ground_truth="single_upstream_link_down"))
        records.append(_rec("single_upstream_link_down", ri, "http", "domestic", "ok",
                            http_status=200, ground_truth="single_upstream_link_down"))
        # foreign: disrupted during BGP reconvergence (stale — outside max_age_seconds=86400)
        records.append(_rec("single_upstream_link_down", ri, "ping", "foreign", "fail",
                            loss_pct=100.0, ground_truth="single_upstream_link_down", offset_seconds=172800))
        records.append(_rec("single_upstream_link_down", ri, "ping", "foreign", "fail",
                            loss_pct=100.0, ground_truth="single_upstream_link_down", offset_seconds=172750))
        records.append(_rec("single_upstream_link_down", ri, "http", "foreign", "fail",
                            ground_truth="single_upstream_link_down", offset_seconds=172780))
        records.append(_rec("single_upstream_link_down", ri, "dns", "foreign", "fail",
                            ground_truth="single_upstream_link_down", offset_seconds=172760))
        # recovery: fresh records show everything OK again
        records.append(_rec("single_upstream_link_down", ri, "ping", "foreign", "ok",
                            latency_ms=38.0, loss_pct=0.0, ground_truth="bgp_reconverged", offset_seconds=20))
        records.append(_rec("single_upstream_link_down", ri, "http", "foreign", "ok",
                            http_status=200, ground_truth="bgp_reconverged", offset_seconds=15))
        records.append(_rec("single_upstream_link_down", ri, "dns", "foreign", "ok",
                            dns_ms=22.0, ground_truth="bgp_reconverged", offset_seconds=15))

    return records


def scenario_4_both_upstream_links_down() -> List[dict]:
    """
    Scenario 4: Both upstream links down. Domestic OK, foreign fails everywhere.
    Overall = degraded (domestic OK + foreign disrupted).
    """
    records = []
    for ri in REGIONS:
        # domestic always OK
        records.append(_rec("both_upstream_links_down", ri, "ping", "domestic", "ok",
                            latency_ms=11.0, loss_pct=0.0, ground_truth="both_upstream_links_down"))
        records.append(_rec("both_upstream_links_down", ri, "dns", "domestic", "ok",
                            dns_ms=7.0, ground_truth="both_upstream_links_down"))
        records.append(_rec("both_upstream_links_down", ri, "http", "domestic", "ok",
                            http_status=200, ground_truth="both_upstream_links_down"))
        # foreign disrupted
        records.append(_rec("both_upstream_links_down", ri, "ping", "foreign", "fail",
                            loss_pct=100.0, ground_truth="both_upstream_links_down"))
        records.append(_rec("both_upstream_links_down", ri, "http", "foreign", "fail",
                            ground_truth="both_upstream_links_down"))
        records.append(_rec("both_upstream_links_down", ri, "dns", "foreign", "fail",
                            ground_truth="both_upstream_links_down"))
    return records


def scenario_5_dns_failure() -> List[dict]:
    """
    Scenario 5: DNS resolver stopped. Ping by IP continues. Name resolution fails.
    Expected: degraded + evidence says 'DNS failing, IP reachability OK'.
    """
    records = []
    for ri in REGIONS:
        # ping by IP is fine
        records.append(_rec("dns_failure", ri, "ping", "domestic", "ok",
                            latency_ms=12.0, loss_pct=0.0, ground_truth="dns_failure"))
        records.append(_rec("dns_failure", ri, "ping", "foreign", "ok",
                            latency_ms=35.0, loss_pct=0.0, ground_truth="dns_failure"))
        records.append(_rec("dns_failure", ri, "http", "domestic", "ok",
                            http_status=200, quality_flags=["ip_direct"],
                            ground_truth="dns_failure"))
        # DNS completely failed
        records.append(_rec("dns_failure", ri, "dns", "domestic", "fail",
                            ground_truth="dns_failure"))
        records.append(_rec("dns_failure", ri, "dns", "domestic", "fail",
                            ground_truth="dns_failure", offset_seconds=30))
        records.append(_rec("dns_failure", ri, "dns", "foreign", "fail",
                            ground_truth="dns_failure"))
        records.append(_rec("dns_failure", ri, "dns", "foreign", "fail",
                            ground_truth="dns_failure", offset_seconds=30))
    return records


def scenario_6_regional_degradation() -> List[dict]:
    """
    Scenario 6: Added delay and packet loss in Lahore ISP-A only.
    Lahore ISP-A = degraded. All others = operational.
    Country must NOT be shown as disrupted.
    """
    records = []
    for ri in REGIONS:
        if ri["region"] == "Lahore" and ri["isp"] == "ISP-A":
            # Degraded: high latency and elevated loss
            records.append(_rec("regional_degradation", ri, "ping", "domestic", "ok",
                                latency_ms=220.0, loss_pct=25.0, ground_truth="regional_degradation"))
            records.append(_rec("regional_degradation", ri, "ping", "foreign", "ok",
                                latency_ms=280.0, loss_pct=30.0, ground_truth="regional_degradation"))
            records.append(_rec("regional_degradation", ri, "dns", "domestic", "ok",
                                dns_ms=350.0, ground_truth="regional_degradation"))
            records.append(_rec("regional_degradation", ri, "http", "domestic", "ok",
                                http_status=200, ground_truth="regional_degradation"))
        else:
            records.extend(_healthy_region("regional_degradation", ri))
    return records


def scenario_7_no_data() -> List[dict]:
    """
    Scenario 7: Probe in Islamabad ISP-A stopped. That area gets no fresh records.
    All others healthy. Islamabad ISP-A = insufficient_data.
    """
    records = []
    for ri in REGIONS:
        if ri["region"] == "Islamabad" and ri["isp"] == "ISP-A":
            # Records exist but are stale (older than max_age_seconds=86400 = 1 day)
            # Use a very large offset to make them stale regardless of threshold setting
            records.append(_rec("no_data", ri, "ping", "domestic", "ok",
                                latency_ms=12.0, loss_pct=0.0,
                                ground_truth="probe_stopped", offset_seconds=172800))  # 48h
        else:
            records.extend(_healthy_region("no_data", ri))
    return records


def get_seed_records() -> List[Dict[str, Any]]:
    """Return all seed records across all 7 scenarios."""
    all_records = []
    all_records.extend(scenario_1_baseline())
    all_records.extend(scenario_2_peering_comparison())
    all_records.extend(scenario_3_single_upstream_link_down())
    all_records.extend(scenario_4_both_upstream_links_down())
    all_records.extend(scenario_5_dns_failure())
    all_records.extend(scenario_6_regional_degradation())
    all_records.extend(scenario_7_no_data())
    return all_records
