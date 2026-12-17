"""Command line entry point.

Commands:
    python -m tabula.cli demo
    python -m tabula.cli remote --url http://127.0.0.1:8765
    python -m tabula.cli submit --out submission.json
    python -m tabula.cli validate --file submission.json
    python -m tabula.cli selfcheck
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import List

from .agents import RandomAgent
from .harness import evaluate, print_report
from .protocol import RemoteAgent
from .scoring import summarize
from .selfcheck import run_selfcheck
from .submission import build_submission, validate_submission_file, write_submission
from .tasks import CSPFamily, ForagingFamily, MealyFamily, MemoryFamily


def build_families(seed: int, names: List[str]) -> list:
    mapping = {
        "T1": MealyFamily(master_seed=seed),
        "T2": CSPFamily(master_seed=seed),
        "T3": ForagingFamily(master_seed=seed),
        "T5": MemoryFamily(master_seed=seed),
    }
    return [mapping[name] for name in names if name in mapping]


def _add_eval_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--levels", default="4,8,16")
    parser.add_argument("--families", default="T1,T2,T3,T5")
    parser.add_argument("--seeds-per-level", type=int, default=1)


def main() -> None:
    parser = argparse.ArgumentParser(prog="tabula")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="run the random baseline on the reference families")
    _add_eval_args(demo)
    demo.add_argument("--json", action="store_true")

    remote = sub.add_parser("remote", help="evaluate an HTTP agent endpoint")
    remote.add_argument("--url", required=True)
    _add_eval_args(remote)
    remote.add_argument("--json", action="store_true")

    submit = sub.add_parser("submit", help="evaluate and write a validated result submission")
    submit.add_argument("--url", help="HTTP endpoint; omit for the random baseline")
    _add_eval_args(submit)
    submit.add_argument("--out", default="submission.json")
    submit.add_argument("--agent-name", default="unknown")
    submit.add_argument("--include-artifacts", action="store_true")

    validate = sub.add_parser("validate", help="validate a result submission JSON file")
    validate.add_argument("--file", required=True)

    selfcheck = sub.add_parser("selfcheck", help="run fast determinism/solvability/submission checks")

    args = parser.parse_args()

    if args.command == "validate":
        verdict = validate_submission_file(args.file)
        print(json.dumps(verdict, indent=2))
        if not verdict["valid"]:
            sys.exit(1)
        return

    if args.command == "selfcheck":
        result = run_selfcheck()
        print(json.dumps(result, indent=2))
        if not result["ok"]:
            sys.exit(1)
        return

    levels = [int(x) for x in args.levels.split(",") if x.strip()]
    names = [x.strip() for x in args.families.split(",") if x.strip()]
    families = build_families(args.seed, names)
    if args.command == "remote" or (args.command == "submit" and args.url):
        agent = RemoteAgent(args.url)
    else:
        agent = RandomAgent(seed=args.seed)
    report = evaluate(agent, families, levels, seeds_per_level=args.seeds_per_level, meta=True)

    if args.command == "submit":
        payload = build_submission(
            report,
            agent_name=args.agent_name,
            metadata={"families": names, "levels": levels, "seed": args.seed},
            include_artifacts=args.include_artifacts,
        )
        from .submission import validate_submission

        verdict = validate_submission(payload)
        if not verdict["valid"]:
            print(json.dumps(verdict, indent=2))
            sys.exit(1)
        write_submission(args.out, payload)
        print(f"wrote {args.out}")
        print(json.dumps(payload["summary"], indent=2))
        return

    if getattr(args, "json", False):
        print(json.dumps(summarize(report), indent=2))
    else:
        print_report(report)


if __name__ == "__main__":
    main()
