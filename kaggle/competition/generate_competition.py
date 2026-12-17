"""Generate the static TABULA-0 Kaggle Community Competition CSVs.

The competition is a fixed, public prediction edition of the T1
Mealy-machine induction task.  A secret seed is required on the command line
and is never stored in the repository or written into the generated files.

Run from the repository root:

    python kaggle/competition/generate_competition.py --seed "<secret>" --out <dir>

Generated files (keep solution.csv private, for Kaggle scoring only):

    train.csv               labeled training queries
    test.csv                feature-only test rows
    sample_submission.csv   id,target placeholder (zero strings)
    solution.csv            id,target,Usage (Public/Private)

Only the Python standard library and the ``tabula`` package are used.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import sys
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tabula.rng import rng_for  # noqa: E402
from tabula.tasks.mealy import MealyMachine, generate_machine  # noqa: E402

TAG = "tabula-0-competition-public-v1"
N_INPUTS = 2
N_OUTPUTS = 2

TRAIN_STATES = (3, 4, 5, 6)
TRAIN_MACHINES_PER_STATE = 5  # 20 machines, 120 rows
TEST_STATES = (3, 4, 5, 6, 7, 8)
TEST_MACHINES_PER_STATE = 8  # 48 machines, 288 rows
QUERIES_PER_MACHINE = 6

TRAIN_FIELDS = (
    "id",
    "machine_id",
    "n_states",
    "n_inputs",
    "n_outputs",
    "observed_traces",
    "query",
    "target",
)
TEST_FIELDS = (
    "id",
    "machine_id",
    "n_states",
    "n_inputs",
    "n_outputs",
    "observed_traces",
    "query",
)
SUBMISSION_FIELDS = ("id", "target")
SOLUTION_FIELDS = ("id", "target", "Usage")


def _bits(seq: Sequence[int]) -> str:
    return "".join(str(int(x)) for x in seq)


def _output_for(machine: MealyMachine, text: str) -> str:
    state = machine.initial
    out: List[str] = []
    for ch in text:
        state, symbol = machine.step(state, ord(ch) - 48)
        out.append(str(symbol))
    return "".join(out)


def _state_cover(machine: MealyMachine) -> List[str]:
    """Shortest access sequence for every state, starting with the initial state."""
    access: Dict[int, str] = {machine.initial: ""}
    order: List[int] = [machine.initial]
    queue = deque([machine.initial])
    while queue:
        state = queue.popleft()
        for symbol in range(machine.n_inputs):
            nxt = machine.transitions[state][symbol]
            if nxt not in access:
                access[nxt] = access[state] + str(symbol)
                order.append(nxt)
                queue.append(nxt)
    if len(access) != machine.n_states:
        raise RuntimeError("machine is not reachable")
    return [access[state] for state in order]


def _distinguishing_sequence(machine: MealyMachine, a: int, b: int) -> str:
    """Shortest input string whose output sequences from states a and b differ."""
    start = (a, b)
    parent: Dict[Tuple[int, int], Any] = {start: None}
    queue = deque([start])
    while queue:
        u, v = queue.popleft()
        for symbol in range(machine.n_inputs):
            if machine.outputs[u][symbol] != machine.outputs[v][symbol]:
                path = [symbol]
                cur = (u, v)
                while parent[cur] is not None:
                    prev, used = parent[cur]
                    path.append(used)
                    cur = prev
                path.reverse()
                return "".join(str(x) for x in path)
            nxt = (machine.transitions[u][symbol], machine.transitions[v][symbol])
            if nxt not in parent:
                parent[nxt] = ((u, v), symbol)
                queue.append(nxt)
    raise RuntimeError("machine is not minimal: states are not distinguishable")


def _distinguishes(machine: MealyMachine, a: int, b: int, word: str) -> bool:
    u, v = a, b
    for ch in word:
        symbol = ord(ch) - 48
        if machine.outputs[u][symbol] != machine.outputs[v][symbol]:
            return True
        u = machine.transitions[u][symbol]
        v = machine.transitions[v][symbol]
    return False


def _characterization_set(machine: MealyMachine) -> List[str]:
    """Greedy cover of state pairs by shortest pairwise distinguishing sequences."""
    pairs = list(itertools.combinations(range(machine.n_states), 2))
    candidates = sorted(
        {_distinguishing_sequence(machine, a, b) for a, b in pairs},
        key=lambda w: (len(w), w),
    )
    coverage = {
        word: {pair for pair in pairs if _distinguishes(machine, pair[0], pair[1], word)}
        for word in candidates
    }
    remaining = set(pairs)
    chosen: List[str] = []
    while remaining:
        best = min(
            candidates,
            key=lambda word: (-len(coverage[word] & remaining), len(word), word),
        )
        gain = coverage[best] & remaining
        if not gain:
            raise RuntimeError("could not cover all state pairs")
        chosen.append(best)
        remaining -= gain
    return sorted(chosen, key=lambda w: (len(w), w))


def _observed_traces(machine: MealyMachine) -> List[Tuple[str, str]]:
    """Full W-method suite plus one-step transition traces, deduplicated and sorted.

    For a state cover P and characterization set W, the trace inputs are
    ``{p+w, p+x, p+x+w : p in P, x in {0,1}, w in W}`` (empty input omitted).
    """
    cover = _state_cover(machine)
    characterization = _characterization_set(machine)
    inputs = set()
    for prefix in cover:
        for word in characterization:
            inputs.add(prefix + word)
        for symbol in range(machine.n_inputs):
            step = prefix + str(symbol)
            inputs.add(step)
            for word in characterization:
                inputs.add(step + word)
    inputs.discard("")
    ordered = sorted(inputs, key=lambda s: (len(s), s))
    return [(text, _output_for(machine, text)) for text in ordered]


def _query_length(n_states: int) -> int:
    return max(8, 2 * n_states)


def _generate_queries(
    rng: Any,
    traces: Sequence[Tuple[str, str]],
    n_states: int,
    count: int,
) -> List[str]:
    length = _query_length(n_states)
    prefixes = set()
    for text, _ in traces:
        for index in range(1, len(text) + 1):
            prefixes.add(text[:index])
    queries: List[str] = []
    seen = set()
    while len(queries) < count:
        query = "".join(str(rng.randrange(2)) for _ in range(length))
        if query in seen or query in prefixes:
            continue
        seen.add(query)
        queries.append(query)
    return queries


def _traces_json(traces: Sequence[Tuple[str, str]]) -> str:
    return json.dumps([[text, out] for text, out in traces], separators=(",", ":"))


def _build_machines(
    seed: str,
    split: str,
    states: Sequence[int],
    per_state: int,
) -> List[Dict[str, Any]]:
    machines: List[Dict[str, Any]] = []
    for n_states in states:
        usage_ids = list(range(per_state))
        if split == "test":
            split_rng = rng_for(seed, TAG, "usage", n_states)
            split_rng.shuffle(usage_ids)
            public_ids = set(usage_ids[: per_state // 2])
        else:
            public_ids = set()
        for index in range(per_state):
            machine_rng = rng_for(seed, TAG, "machine", split, n_states, index)
            machine = generate_machine(machine_rng, n_states, N_INPUTS, N_OUTPUTS)
            traces = _observed_traces(machine)
            query_rng = rng_for(seed, TAG, "queries", split, n_states, index)
            queries = _generate_queries(query_rng, traces, n_states, QUERIES_PER_MACHINE)
            machines.append(
                {
                    "n_states": n_states,
                    "n_inputs": N_INPUTS,
                    "n_outputs": N_OUTPUTS,
                    "traces": traces,
                    "traces_json": _traces_json(traces),
                    "queries": queries,
                    "targets": [_output_for(machine, query) for query in queries],
                    "usage": "Public" if index in public_ids else "Private",
                }
            )
    order_rng = rng_for(seed, TAG, "machine_order", split)
    order_rng.shuffle(machines)
    for position, machine in enumerate(machines, start=1):
        machine["machine_id"] = f"{split}_m{position:02d}"
    return machines


def _write_csv(path: Path, fields: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(fields),
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def generate_competition(seed: str, out_dir: str | Path) -> Dict[str, Any]:
    """Write train.csv, test.csv, sample_submission.csv and solution.csv to out_dir."""
    if not str(seed):
        raise ValueError("a non-empty secret seed is required")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    train_machines = _build_machines(
        seed, "train", TRAIN_STATES, TRAIN_MACHINES_PER_STATE
    )
    test_machines = _build_machines(seed, "test", TEST_STATES, TEST_MACHINES_PER_STATE)

    train_rows: List[Dict[str, Any]] = []
    for machine in train_machines:
        for query, target in zip(machine["queries"], machine["targets"]):
            train_rows.append(
                {
                    "machine_id": machine["machine_id"],
                    "n_states": machine["n_states"],
                    "n_inputs": machine["n_inputs"],
                    "n_outputs": machine["n_outputs"],
                    "observed_traces": machine["traces_json"],
                    "query": query,
                    "target": target,
                }
            )
    rng_for(seed, TAG, "row_order", "train").shuffle(train_rows)
    for position, row in enumerate(train_rows, start=1):
        row["id"] = f"train_{position:04d}"

    test_rows: List[Dict[str, Any]] = []
    solution_rows: List[Dict[str, Any]] = []
    sample_rows: List[Dict[str, Any]] = []
    for machine in test_machines:
        for query, target in zip(machine["queries"], machine["targets"]):
            test_rows.append(
                {
                    "machine_id": machine["machine_id"],
                    "n_states": machine["n_states"],
                    "n_inputs": machine["n_inputs"],
                    "n_outputs": machine["n_outputs"],
                    "observed_traces": machine["traces_json"],
                    "query": query,
                    "_target": target,
                    "_usage": machine["usage"],
                }
            )
    rng_for(seed, TAG, "row_order", "test").shuffle(test_rows)
    for position, row in enumerate(test_rows, start=1):
        row["id"] = f"test_{position:04d}"
        solution_rows.append(
            {"id": row["id"], "target": row["_target"], "Usage": row["_usage"]}
        )
        sample_rows.append({"id": row["id"], "target": "0" * len(row["query"])})

    _write_csv(out / "train.csv", TRAIN_FIELDS, train_rows)
    _write_csv(out / "test.csv", TEST_FIELDS, test_rows)
    _write_csv(out / "sample_submission.csv", SUBMISSION_FIELDS, sample_rows)
    _write_csv(out / "solution.csv", SOLUTION_FIELDS, solution_rows)

    public_rows = sum(1 for row in solution_rows if row["Usage"] == "Public")
    private_rows = sum(1 for row in solution_rows if row["Usage"] == "Private")
    return {
        "train_machines": len(train_machines),
        "train_rows": len(train_rows),
        "test_machines": len(test_machines),
        "test_rows": len(test_rows),
        "public_rows": public_rows,
        "private_rows": private_rows,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate static TABULA-0 Kaggle competition CSV assets."
    )
    parser.add_argument(
        "--seed",
        required=True,
        help="Secret seed for this public edition (required; never stored in the repo).",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Output directory for the four generated CSV files.",
    )
    args = parser.parse_args(argv)
    summary = generate_competition(args.seed, args.out)
    print(f"Generated TABULA-0 competition assets in {args.out}")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
