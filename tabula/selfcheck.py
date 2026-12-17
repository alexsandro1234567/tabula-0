"""Fast integrity checks for the reference benchmark."""
from __future__ import annotations

from typing import Any, Dict, List

from .agents import (
    MapAwareForagingAgent,
    PerfectT1Agent,
    PerfectT2Agent,
    PerfectT5Agent,
    RandomAgent,
)
from .harness import evaluate, run_episode
from .submission import build_submission, validate_submission
from .tasks import CSPFamily, ForagingFamily, MealyFamily, MemoryFamily
from .tasks.foraging import T3_SUCCESS_SCORE
from .types import Report


def run_selfcheck(seed: int = 0) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def add(name: str, ok: bool, detail: Any = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # Determinism and solvability for each reference family.
    t1 = MealyFamily(master_seed=seed).generate(4, 0)
    t1_again = MealyFamily(master_seed=seed).generate(4, 0)
    add("T1 deterministic generation", t1.hidden.to_dict() == t1_again.hidden.to_dict())
    r1 = run_episode(PerfectT1Agent(t1.hidden), t1)
    add("T1 oracle solves", r1.success and r1.score == 1.0, r1.score)

    t2 = CSPFamily(master_seed=seed).generate(8, 0)
    t2_again = CSPFamily(master_seed=seed).generate(8, 0)
    add("T2 deterministic generation", t2.constraints == t2_again.constraints)
    r2 = run_episode(PerfectT2Agent(t2.planted), t2)
    add("T2 oracle solves", r2.success and r2.score == 1.0, r2.score)

    t3 = ForagingFamily(master_seed=seed + 7).generate(10, 0)
    t3_again = ForagingFamily(master_seed=seed + 7).generate(10, 0)
    add(
        "T3 deterministic generation",
        t3.grid == t3_again.grid
        and t3.effect_of_code == t3_again.effect_of_code
        and t3.sentry_paths == t3_again.sentry_paths,
    )
    r3 = run_episode(
        MapAwareForagingAgent(
            [row[:] for row in t3.grid],
            t3.start_energy,
            sentry_paths=t3.sentry_paths,
        ),
        t3,
    )
    add(
        "T3 reference clears the open agency sandbox",
        r3.success
        and r3.score >= T3_SUCCESS_SCORE
        and r3.details.get("collected_vaults") == t3.vault_target,
        r3.score,
    )

    t5 = MemoryFamily(master_seed=seed).generate(4, 0)
    t5_again = MemoryFamily(master_seed=seed).generate(4, 0)
    add("T5 deterministic generation", t5.sequence == t5_again.sequence and t5.truth() == t5_again.truth())
    r5 = run_episode(PerfectT5Agent(t5), t5)
    add("T5 oracle solves", r5.success and r5.score == 1.0, r5.score)

    # Random baseline must be far from saturation on the quick fixed grid.
    families = [
        MealyFamily(master_seed=seed),
        CSPFamily(master_seed=seed),
        ForagingFamily(master_seed=seed),
        MemoryFamily(master_seed=seed),
    ]
    report = evaluate(RandomAgent(seed=seed), families, levels=[4], seeds_per_level=1, meta=True)
    add("Random baseline is not saturated", all(not r.success for r in report.results), report.summary()["n"])
    add("Meta aggregate has self_model_score", "self_model_score" in (report.meta or {}), (report.meta or {}).get("self_model_score"))

    # Submission round-trip and tamper detection.
    oracle_report = Report(results=[r1, r2, r3, r5])
    payload = build_submission(oracle_report, agent_name="selfcheck-oracle", include_artifacts=True)
    verdict = validate_submission(payload)
    add("Submission validates", verdict["valid"], verdict["errors"])
    tampered = dict(payload)
    tampered["results"] = [dict(row) for row in payload["results"]]
    tampered["results"][0]["score"] = 0.123
    tampered_verdict = validate_submission(tampered)
    add("Tampered submission is rejected", not tampered_verdict["valid"], tampered_verdict["errors"][:2])

    return {"ok": all(check["ok"] for check in checks), "checks": checks}
