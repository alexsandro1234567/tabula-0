"""Evaluation harness shared by local demos and Kaggle submissions."""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Type

from .meta import aggregate_meta, maybe_run_meta_probe
from .types import InstanceResult, Report


def action_limit(episode: Any) -> int:
    return int(getattr(episode, "query_budget", 0)) + int(getattr(episode, "horizon", 0)) + 20


def run_episode(agent: Any, episode: Any, max_calls: Optional[int] = None) -> InstanceResult:
    """Run one episode against an agent and always return an InstanceResult."""
    limit = action_limit(episode) if max_calls is None else max_calls
    obs: Dict[str, Any] = {}
    done = False
    calls = 0
    error: Optional[str] = None
    try:
        agent.reset(episode.spec)
        obs = episode.reset()
        while calls < limit and not done:
            action = agent.act(obs)
            calls += 1
            obs, done, _info = episode.step(action)
    except Exception as exc:  # a crashing agent scores zero, never crashes the harness
        error = f"{type(exc).__name__}: {exc}"
    if not done:
        try:
            episode.done = True
        except Exception:
            pass
    try:
        result = episode.result()
    except Exception as exc:
        result = InstanceResult(
            task_id=getattr(episode, "task_id", "?"),
            tier=getattr(episode, "tier", "?"),
            family=getattr(episode, "family", "?"),
            level=int(getattr(episode, "level", 0)),
            score=0.0,
            success=False,
        )
        error = error or f"{type(exc).__name__}: {exc}"
    result.details.setdefault("calls", calls)
    if error:
        result.error = error
        result.score = 0.0 if not done else result.score
    return result


def evaluate(
    agent: Any,
    families: Sequence[Any],
    levels: Iterable[int],
    seeds_per_level: int = 1,
    meta: bool = True,
) -> Report:
    """Evaluate one agent over families x levels x seeds.

    In the official benchmark families, levels and the master seed are
    sampled adaptively around the agent's frontier; this fixed-grid mode is
    the reproducible local/Kaggle-submission mode.
    """
    results: List[InstanceResult] = []
    for family in families:
        for level in levels:
            for index in range(seeds_per_level):
                episode = family.generate(int(level), index)
                result = run_episode(agent, episode)
                if meta:
                    probe = maybe_run_meta_probe(agent, result)
                    if probe is not None:
                        result.details["meta_probe"] = probe
                results.append(result)
    report = Report(results=results)
    if meta:
        report.meta = aggregate_meta(results)
    return report


def print_report(report: Report) -> None:
    summary = report.summary()
    for tier, stats in summary["tiers"].items():
        print(
            f"{tier}: score={stats['score']:.3f}  success={stats['success']:.3f}  "
            f"frontier={stats['frontier']}  n={stats['n']}"
        )
    meta = summary.get("meta") or {}
    if meta:
        print(
            "T4: self_model="
            f"{meta.get('self_model_score')}  brier={meta.get('brier')}  "
            f"ece={meta.get('ece')}  loc={meta.get('error_localization_accuracy')}"
        )
