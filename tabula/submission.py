"""Result submission format and validation.

TABULA-0 can be used in two modes:

* hosted evaluation: the host runs the agent and builds the report;
* result submission: a JSON file with the agent's results is sent to the
  leaderboard and validated before it is accepted.

This module builds, writes, loads and validates that JSON.  It never reads
hidden instance data; ``include_artifacts`` only exports the agent's own
answers (predictions, assignment, output) from the result details.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .scoring import summarize
from .tasks.foraging import T3_SUCCESS_SCORE
from .types import Report

SCHEMA_VERSION = "tabula0-submission-1"
BENCHMARK_NAME = "TABULA-0"
KNOWN_TIERS = {"T1", "T2", "T3", "T5"}
FORBIDDEN_KEYS = {"planted", "hidden", "truth", "sequence", "machine"}


def _artifact_for(result: Any) -> Optional[Any]:
    if result.tier == "T1":
        return result.details.get("predictions")
    if result.tier == "T2":
        return result.details.get("assignment")
    if result.tier == "T5":
        return result.details.get("output")
    return None


def build_submission(
    report: Report,
    agent_name: str = "unknown",
    metadata: Optional[Dict[str, Any]] = None,
    include_artifacts: bool = False,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for result in report.results:
        row: Dict[str, Any] = {
            "task_id": result.task_id,
            "tier": result.tier,
            "family": result.family,
            "level": result.level,
            "score": round(float(result.score), 6),
            "success": bool(result.success),
            "confidence": None if result.confidence is None else round(float(result.confidence), 6),
            "error": result.error,
        }
        if include_artifacts:
            artifact = _artifact_for(result)
            if artifact is not None:
                row["artifact"] = artifact
        rows.append(row)
    return {
        "schema_version": SCHEMA_VERSION,
        "benchmark": BENCHMARK_NAME,
        "agent": {"name": agent_name, "metadata": metadata or {}},
        "summary": summarize(report),
        "results": rows,
    }


def _walk_keys(value: Any) -> List[str]:
    found: List[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                found.append(key)
            found.extend(_walk_keys(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_walk_keys(child))
    return found


def validate_submission(payload: Any) -> Dict[str, Any]:
    """Validate a submission object and return a machine-readable report."""
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(payload, dict):
        return {"valid": False, "errors": ["submission must be a JSON object"], "warnings": [], "stats": {}}

    if payload.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    if payload.get("benchmark") != BENCHMARK_NAME:
        errors.append(f"benchmark must be {BENCHMARK_NAME!r}")
    agent = payload.get("agent")
    if not isinstance(agent, dict) or not isinstance(agent.get("name"), str) or not agent.get("name"):
        errors.append("agent.name must be a non-empty string")

    leaked = sorted(set(_walk_keys(payload)))
    if leaked:
        errors.append(f"submission contains forbidden hidden keys: {leaked}")

    results = payload.get("results")
    if not isinstance(results, list) or not results:
        errors.append("results must be a non-empty list")
        return {"valid": False, "errors": errors, "warnings": warnings, "stats": {}}

    seen: set[str] = set()
    for index, row in enumerate(results):
        prefix = f"results[{index}]"
        if not isinstance(row, dict):
            errors.append(f"{prefix} must be an object")
            continue
        task_id = row.get("task_id")
        if not isinstance(task_id, str) or not task_id:
            errors.append(f"{prefix}.task_id must be a non-empty string")
        elif task_id in seen:
            errors.append(f"duplicate task_id: {task_id}")
        else:
            seen.add(task_id)
        tier = row.get("tier")
        if tier not in KNOWN_TIERS:
            errors.append(f"{prefix}.tier must be one of {sorted(KNOWN_TIERS)}")
        if not isinstance(row.get("family"), str) or not row.get("family"):
            errors.append(f"{prefix}.family must be a non-empty string")
        level = row.get("level")
        if not isinstance(level, int) or level < 0:
            errors.append(f"{prefix}.level must be a non-negative integer")
        score = row.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0.0 <= float(score) <= 1.0:
            errors.append(f"{prefix}.score must be in [0, 1]")
            score = None
        success = row.get("success")
        if not isinstance(success, bool):
            errors.append(f"{prefix}.success must be boolean")
        if score is not None and isinstance(success, bool):
            threshold = T3_SUCCESS_SCORE if tier == "T3" else 1.0
            expected_success = float(score) >= threshold - 1e-9
            if success != expected_success:
                errors.append(
                    f"{prefix}.success={success} inconsistent with score={score} for {tier}"
                )
        confidence = row.get("confidence")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0.0 <= float(confidence) <= 1.0:
                errors.append(f"{prefix}.confidence must be null or in [0, 1]")
        if row.get("error") is not None and not isinstance(row.get("error"), str):
            errors.append(f"{prefix}.error must be null or a string")

    # Recompute the summary from the result rows; a leaderboard must never trust
    # a submitted summary that disagrees with the submitted rows.
    if not errors:
        tiers = sorted({row["tier"] for row in results})
        recomputed: Dict[str, Any] = {}
        for tier in tiers:
            rows = [row for row in results if row["tier"] == tier]
            levels = sorted({row["level"] for row in rows})
            frontier = 0
            for level in levels:
                level_rows = [row for row in rows if row["level"] == level]
                if sum(1.0 for row in level_rows if row["success"]) / len(level_rows) >= 0.5:
                    frontier = level
            recomputed[tier] = {
                "score": round(sum(float(row["score"]) for row in rows) / len(rows), 4),
                "success": round(sum(1.0 for row in rows if row["success"]) / len(rows), 4),
                "frontier": frontier,
                "n": len(rows),
            }
        summary = payload.get("summary")
        if not isinstance(summary, dict):
            errors.append("summary must be an object")
        else:
            if summary.get("n") != len(results):
                errors.append("summary.n does not match len(results)")
            submitted_tiers = summary.get("tiers")
            if submitted_tiers != recomputed:
                errors.append("summary.tiers does not match recomputed tier statistics")
            overall = summary.get("overall")
            if overall is not None and (
                isinstance(overall, bool) or not isinstance(overall, (int, float)) or not 0.0 <= float(overall) <= 1.0
            ):
                errors.append("summary.overall must be in [0, 1]")

    stats = {
        "n_results": len(results),
        "tiers": sorted({row.get("tier") for row in results if isinstance(row, dict)}),
    }
    return {"valid": not errors, "errors": errors, "warnings": warnings, "stats": stats}


def write_submission(path: str | Path, payload: Dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_submission(path: str | Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_submission_file(path: str | Path) -> Dict[str, Any]:
    return validate_submission(load_submission(path))
