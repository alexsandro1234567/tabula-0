"""Local demo for TABULA-0.

Run from the repository root:
    python examples/demo.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tabula import (  # noqa: E402
    CSPFamily,
    ForagingFamily,
    MapAwareForagingAgent,
    MealyFamily,
    MemoryFamily,
    PerfectT1Agent,
    PerfectT2Agent,
    PerfectT5Agent,
    RandomAgent,
    evaluate,
    print_report,
    run_episode,
)
from tabula.scoring import summarize  # noqa: E402


def show_sanity(seed: int = 7, level: int = 8) -> None:
    """Show that generated instances are solvable (test-only oracles)."""
    print("== solvability sanity (test-only oracles) ==")
    t1 = MealyFamily(master_seed=seed).generate(level, 0)
    r1 = run_episode(PerfectT1Agent(t1.hidden), t1)
    print(f"T1 level={level}: oracle score={r1.score:.3f} success={r1.success}")

    t2 = CSPFamily(master_seed=seed).generate(level, 0)
    r2 = run_episode(PerfectT2Agent(t2.planted), t2)
    print(f"T2 level={level}: oracle score={r2.score:.3f} success={r2.success}")

    t3 = ForagingFamily(master_seed=seed).generate(level, 0)
    grid_copy = [row[:] for row in t3.grid]
    r3 = run_episode(
        MapAwareForagingAgent(grid_copy, t3.start_energy, sentry_paths=t3.sentry_paths),
        t3,
    )
    print(f"T3 level={t3.level}: map-aware score={r3.score:.3f} success={r3.success}")

    t5 = MemoryFamily(master_seed=seed).generate(level, 0)
    r5 = run_episode(PerfectT5Agent(t5), t5)
    print(f"T5 level={level}: oracle score={r5.score:.3f} success={r5.success}")


def main() -> None:
    show_sanity()
    print()
    print("== random baseline on the reference ladder ==")
    families = [
        MealyFamily(master_seed=0),
        CSPFamily(master_seed=0),
        ForagingFamily(master_seed=0),
        MemoryFamily(master_seed=0),
    ]
    report = evaluate(
        RandomAgent(seed=0),
        families,
        levels=[4, 8, 16],
        seeds_per_level=1,
        meta=True,
    )
    print_report(report)
    print()
    print("overall:", summarize(report)["overall"])


if __name__ == "__main__":
    main()
