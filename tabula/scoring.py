"""Scoring, uncertainty and gate helpers."""
from __future__ import annotations

import random
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .types import Report

DEFAULT_WEIGHTS = {"T1": 0.25, "T2": 0.30, "T3": 0.20, "T5": 0.15, "T4": 0.10}


def bootstrap_ci(values: Sequence[float], n_boot: int = 1000, alpha: float = 0.05, seed: int = 0):
    if not values:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(values)
    means: List[float] = []
    for _ in range(n_boot):
        sample = sum(values[rng.randrange(n)] for _ in range(n)) / n
        means.append(sample)
    means.sort()
    lo = means[int((alpha / 2) * n_boot)]
    hi = means[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return (round(lo, 4), round(hi, 4))


def overall_score(report: Report, weights: Optional[Dict[str, float]] = None) -> float:
    weights = weights or DEFAULT_WEIGHTS
    meta = report.meta or {}
    components = {
        "T1": report.tier_score("T1"),
        "T2": report.tier_score("T2"),
        "T3": report.tier_score("T3"),
        "T5": report.tier_score("T5"),
        "T4": float(meta.get("self_model_score", 0.0)),
    }
    return round(sum(weights.get(tier, 0.0) * components[tier] for tier in components), 4)


def gate_status(report: Report, requirements: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate a gate against externally calibrated requirements.

    Requirements are intentionally not hard-coded in the code: the benchmark
    committee sets them after human calibration and reference-agent runs.
    Example:
        {"frontiers": {"T1": 16, "T2": 40},
         "tier_scores": {"T1": 0.8, "T2": 0.8},
         "self_model": 0.6}
    """
    checks: List[Dict[str, Any]] = []
    for tier, required in (requirements.get("frontiers") or {}).items():
        got = report.frontier(tier)
        checks.append({"check": f"frontier:{tier}", "required": required, "got": got, "ok": got >= required})
    for tier, required in (requirements.get("tier_scores") or {}).items():
        got = round(report.tier_score(tier), 4)
        checks.append({"check": f"score:{tier}", "required": required, "got": got, "ok": got >= required})
    if "self_model" in requirements:
        got = float((report.meta or {}).get("self_model_score", 0.0))
        required = requirements["self_model"]
        checks.append({"check": "self_model", "required": required, "got": got, "ok": got >= required})
    return {"passed": bool(checks) and all(c["ok"] for c in checks), "checks": checks}


def summarize(report: Report) -> Dict[str, Any]:
    summary = report.summary()
    summary["overall"] = overall_score(report)
    return summary
