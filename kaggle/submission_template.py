"""Kaggle submission template for TABULA-0.

In the hosted evaluation only the ``SubmittedAgent`` class is executed, on
the host side, against freshly generated hidden instances.  Do not read the
test seed or hidden instances from disk; in the official runner they are not
present in the submission sandbox.

For a local smoke test:
    python kaggle/submission_template.py --levels 4,8 --families T1,T2,T3,T5
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tabula import (  # noqa: E402
    CSPFamily,
    ForagingFamily,
    MealyFamily,
    MemoryFamily,
    RandomAgent,
    build_submission,
    evaluate,
    validate_submission,
)
from tabula.submission import write_submission  # noqa: E402


class SubmittedAgent(RandomAgent):
    """Replace this with your agent.

    Required methods (see docs/PROTOCOL.md):
      reset(spec) -> None
      act(observation) -> action dict
      meta(question) -> answer dict
    """

    # TODO: implement induction (T1), construction (T2), agency (T3),
    # stream memory (T5) and calibrated self-monitoring (T4).


def run_local(seed: int, levels, families, seeds_per_level: int = 1) -> Dict[str, Any]:
    names = {
        "T1": MealyFamily(master_seed=seed),
        "T2": CSPFamily(master_seed=seed),
        "T3": ForagingFamily(master_seed=seed),
        "T5": MemoryFamily(master_seed=seed),
    }
    family_list = [names[name] for name in families]
    report = evaluate(
        SubmittedAgent(seed=seed),
        family_list,
        levels=levels,
        seeds_per_level=seeds_per_level,
        meta=True,
    )
    return build_submission(
        report,
        agent_name="submitted-agent",
        metadata={"families": families, "levels": levels, "seed": seed},
        include_artifacts=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--levels", default="4,8")
    parser.add_argument("--families", default="T1,T2,T3,T5")
    parser.add_argument("--seeds-per-level", type=int, default=1)
    parser.add_argument("--out", default="submission.json")
    args = parser.parse_args()
    families = [x.strip() for x in args.families.split(",") if x.strip()]
    payload = run_local(
        args.seed,
        [int(x) for x in args.levels.split(",")],
        families,
        args.seeds_per_level,
    )
    verdict = validate_submission(payload)
    if not verdict["valid"]:
        print(json.dumps(verdict, indent=2))
        sys.exit(1)
    write_submission(args.out, payload)
    print(json.dumps(payload["summary"], indent=2))
    print(f"wrote {args.out} (valid submission)")


if __name__ == "__main__":
    main()
