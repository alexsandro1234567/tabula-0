"""T2: construction in a random constraint universe (planted CSP).

The agent receives a constraint satisfaction problem whose relations are
opaque boolean tables.  A solution exists by construction (a planted
assignment), but it is never shown.  Any assignment is checked exactly.

This is a construction task, not a recognition task: the agent must produce a
certificate.  At high levels the number of variables and the tightness put the
instance beyond manual human search; a machine can still use generic search,
propagation or SAT-style reasoning.
"""
from __future__ import annotations

import itertools
import random
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..rng import rng_for
from ..types import InstanceResult
from .base import Episode


def _tuple_index(values: Sequence[int], domain: int) -> int:
    index = 0
    for value in values:
        index = index * domain + int(value)
    return index


class CSPEpisode(Episode):
    tier = "T2"
    family = "planted-csp"

    def __init__(
        self,
        n_vars: int,
        domain: int,
        constraints: List[Dict[str, Any]],
        planted: List[int],
        tightness: float,
        level: int,
        task_id: str,
    ) -> None:
        self.n_vars = n_vars
        self.domain = domain
        self.constraints = constraints
        self.planted = planted
        self.tightness = tightness
        self.level = level
        self.task_id = task_id
        self.done = False
        self.score = 0.0
        self.success = False
        self.confidence: Optional[float] = None
        self.assignment: Optional[List[int]] = None
        self.violated: List[int] = []

    @property
    def spec(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "tier": self.tier,
            "family": self.family,
            "level": self.level,
            "n_vars": self.n_vars,
            "domain": self.domain,
            "tightness": self.tightness,
            "constraints": self.constraints,
            "instructions": (
                "Return {'type':'answer','assignment':[v0,...,vN-1],'confidence':0..1}. "
                "Each constraint has a scope and a flat 'allowed' table in row-major order "
                "over the scope values. Satisfy every constraint."
            ),
        }

    def reset(self) -> Dict[str, Any]:
        return {
            "type": "task",
            "n_vars": self.n_vars,
            "domain": self.domain,
            "constraints": self.constraints,
        }

    def _finish(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        assignment = action.get("assignment")
        if not isinstance(assignment, list) or len(assignment) != self.n_vars:
            return {"type": "error", "error": "assignment must have one value per variable"}, False, {}
        if any(not isinstance(v, int) or not 0 <= v < self.domain for v in assignment):
            return {"type": "error", "error": "assignment value out of range"}, False, {}
        self.assignment = list(assignment)
        self.violated = []
        for index, constraint in enumerate(self.constraints):
            values = [assignment[v] for v in constraint["scope"]]
            if not constraint["allowed"][_tuple_index(values, self.domain)]:
                self.violated.append(index)
        self.score = 1.0 - len(self.violated) / len(self.constraints) if self.constraints else 1.0
        self.success = not self.violated
        try:
            self.confidence = max(0.0, min(1.0, float(action.get("confidence", 0.5))))
        except (TypeError, ValueError):
            self.confidence = None
        self.done = True
        return (
            {
                "type": "scored",
                "score": self.score,
                "success": self.success,
                "violated": len(self.violated),
            },
            True,
            {"score": self.score},
        )

    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        if self.done:
            return {"type": "error", "error": "episode already finished"}, True, {}
        if not isinstance(action, dict):
            return {"type": "error", "error": "action must be an object"}, False, {}
        if action.get("type") != "answer":
            return {"type": "error", "error": "this task accepts only an answer"}, False, {}
        return self._finish(action)

    def result(self) -> InstanceResult:
        return InstanceResult(
            task_id=self.task_id,
            tier=self.tier,
            family=self.family,
            level=self.level,
            score=self.score,
            success=self.success,
            confidence=self.confidence,
            details={
                "n_vars": self.n_vars,
                "domain": self.domain,
                "n_constraints": len(self.constraints),
                "violated": self.violated,
                "assignment": self.assignment,
            },
        )


class CSPFamily:
    name = "planted-csp"
    tier = "T2"

    def __init__(self, master_seed: Any = 0, arity: int = 2, tightness: float = 0.35) -> None:
        self.master_seed = master_seed
        self.arity = arity
        self.tightness = tightness

    def generate(self, level: int, index: int = 0) -> CSPEpisode:
        rng = rng_for(self.master_seed, self.name, level, index)
        n_vars = max(4, int(level))
        domain = 4 + min(4, n_vars // 25)
        n_constraints = max(8, 3 * n_vars)
        planted = [rng.randrange(domain) for _ in range(n_vars)]
        constraints: List[Dict[str, Any]] = []
        for _ in range(n_constraints):
            scope = sorted(rng.sample(range(n_vars), self.arity))
            planted_tuple = tuple(planted[v] for v in scope)
            allowed: List[bool] = []
            for values in itertools.product(range(domain), repeat=self.arity):
                if values == planted_tuple:
                    allowed.append(True)
                else:
                    allowed.append(rng.random() < self.tightness)
            # Avoid an all-true relation, which carries no information.
            if all(allowed):
                allowed[rng.randrange(len(allowed))] = False
                allowed[_tuple_index(planted_tuple, domain)] = True
            constraints.append({"scope": scope, "allowed": allowed})
        task_id = f"T2-{level}-{index}"
        return CSPEpisode(
            n_vars, domain, constraints, planted, self.tightness, n_vars, task_id
        )
