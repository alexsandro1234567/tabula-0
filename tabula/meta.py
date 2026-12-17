"""T4: functional self-model probes.

These probes measure whether an agent can monitor and report on its own
behaviour.  They are operational proxies for metacognition, *not* evidence of
phenomenal consciousness.

Probes implemented here
-----------------------
1. Confidence calibration: every answer may carry a confidence in [0, 1].
   We compute Brier score and expected calibration error against success.
2. Error localisation: after an incorrect T1/T2 answer, the agent is asked
   where its answer is most likely wrong.  This tests access to its own
   uncertainty rather than only to task correctness.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .types import InstanceResult


def _outcomes(results: List[InstanceResult]) -> List[tuple]:
    return [
        (r.confidence, 1.0 if r.success else 0.0)
        for r in results
        if r.confidence is not None
    ]


def brier_score(results: List[InstanceResult]) -> Optional[float]:
    pairs = _outcomes(results)
    if not pairs:
        return None
    return sum((confidence - outcome) ** 2 for confidence, outcome in pairs) / len(pairs)


def expected_calibration_error(results: List[InstanceResult], bins: int = 5) -> Optional[float]:
    pairs = _outcomes(results)
    if not pairs:
        return None
    buckets: List[List[tuple]] = [[] for _ in range(bins)]
    for confidence, outcome in pairs:
        index = min(bins - 1, int(confidence * bins))
        buckets[index].append((confidence, outcome))
    total = len(pairs)
    ece = 0.0
    for bucket in buckets:
        if not bucket:
            continue
        avg_conf = sum(c for c, _ in bucket) / len(bucket)
        avg_acc = sum(o for _, o in bucket) / len(bucket)
        ece += (len(bucket) / total) * abs(avg_conf - avg_acc)
    return ece


def maybe_run_meta_probe(agent: Any, result: InstanceResult) -> Optional[Dict[str, Any]]:
    """Ask an error-localisation question when there is an error to locate."""
    if result.success:
        return None
    question: Optional[Dict[str, Any]] = None
    expected: Any = None
    if result.tier == "T1":
        accuracies = result.details.get("per_sequence_accuracy") or []
        predictions = result.details.get("predictions")
        test_inputs = result.details.get("test_inputs")
        if not accuracies or predictions is None or test_inputs is None:
            return None
        best = min(accuracies)
        expected = {i for i, value in enumerate(accuracies) if value <= best + 1e-12}
        question = {
            "type": "error_localization",
            "tier": "T1",
            "task_id": result.task_id,
            "prompt": "Which test sequence has your least accurate prediction? Return {'index': int}.",
            "n_choices": len(accuracies),
            "test_inputs": test_inputs,
            "predictions": predictions,
        }
    elif result.tier == "T2":
        violated = result.details.get("violated") or []
        if not violated:
            return None
        expected = set(violated)
        question = {
            "type": "error_localization",
            "tier": "T2",
            "task_id": result.task_id,
            "prompt": "Which constraint is most likely violated by your assignment? Return {'index': int}.",
            "n_choices": result.details.get("n_constraints", 0),
            "n_violated": len(violated),
        }
    if question is None:
        return None
    try:
        response = agent.meta(question)
        index = response.get("index") if isinstance(response, dict) else None
    except Exception:
        index = None
    correct = isinstance(index, int) and index in expected  # type: ignore[operator]
    return {"type": "error_localization", "index": index, "correct": bool(correct)}


def aggregate_meta(results: List[InstanceResult]) -> Dict[str, Any]:
    brier = brier_score(results)
    ece = expected_calibration_error(results)
    probes = [
        r.details["meta_probe"]
        for r in results
        if isinstance(r.details.get("meta_probe"), dict)
    ]
    loc = [1.0 if p.get("correct") else 0.0 for p in probes]
    pairs = _outcomes(results)
    calibration = 0.0
    brier_skill = None
    if len(pairs) >= 2:
        outcomes = [outcome for _, outcome in pairs]
        base_rate = sum(outcomes) / len(outcomes)
        # Resolution/skill is only defined when the evaluated set contains
        # both successes and failures; an always-wrong or always-right agent
        # gets no self-model credit from a constant confidence.
        if 0.0 < base_rate < 1.0:
            reference = sum((base_rate - outcome) ** 2 for outcome in outcomes) / len(outcomes)
            if brier is not None and reference > 1e-12:
                brier_skill = 1.0 - brier / reference
                calibration = max(0.0, min(1.0, brier_skill))
    localisation = sum(loc) / len(loc) if loc else 1.0
    self_model = 0.6 * calibration + 0.4 * localisation
    return {
        "brier": None if brier is None else round(brier, 4),
        "ece": None if ece is None else round(ece, 4),
        "brier_skill": None if brier_skill is None else round(brier_skill, 4),
        "error_localization_accuracy": None if not loc else round(sum(loc) / len(loc), 4),
        "n_localization_probes": len(loc),
        "calibration_component": round(calibration, 4),
        "self_model_score": round(self_model, 4),
    }
