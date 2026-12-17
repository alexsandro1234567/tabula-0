"""Shared data types for TABULA-0."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class InstanceResult:
    """Outcome of one episode."""

    task_id: str
    tier: str
    family: str
    level: int
    score: float
    success: bool
    confidence: Optional[float] = None
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "tier": self.tier,
            "family": self.family,
            "level": self.level,
            "score": self.score,
            "success": self.success,
            "confidence": self.confidence,
            "details": self.details,
            "error": self.error,
        }


@dataclass
class Report:
    """Aggregated evaluation report."""

    results: List[InstanceResult] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)

    def by_tier(self) -> Dict[str, List[InstanceResult]]:
        out: Dict[str, List[InstanceResult]] = {}
        for r in self.results:
            out.setdefault(r.tier, []).append(r)
        return out

    def tier_score(self, tier: str) -> float:
        rows = [r for r in self.results if r.tier == tier]
        return sum(r.score for r in rows) / len(rows) if rows else 0.0

    def tier_success(self, tier: str) -> float:
        rows = [r for r in self.results if r.tier == tier]
        return sum(1.0 for r in rows if r.success) / len(rows) if rows else 0.0

    def frontier(self, tier: str, min_success: float = 0.5) -> int:
        """Highest level whose success rate is at least min_success."""
        levels = sorted({r.level for r in self.results if r.tier == tier})
        best = 0
        for level in levels:
            rows = [r for r in self.results if r.tier == tier and r.level == level]
            if rows and sum(1.0 for r in rows if r.success) / len(rows) >= min_success:
                best = level
        return best

    def summary(self) -> Dict[str, Any]:
        tiers = sorted(self.by_tier())
        return {
            "n": len(self.results),
            "tiers": {
                t: {
                    "score": round(self.tier_score(t), 4),
                    "success": round(self.tier_success(t), 4),
                    "frontier": self.frontier(t),
                    "n": len([r for r in self.results if r.tier == t]),
                }
                for t in tiers
            },
            "meta": self.meta,
        }
