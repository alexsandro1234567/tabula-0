"""T1: active identification of a hidden Mealy machine.

The agent may issue membership queries (step/reset) and a bounded number of
equivalence queries (hypothesis).  A hypothesis that is behaviourally
equivalent receives ``equivalent: true``; otherwise the environment returns a
counterexample.  The final score is prediction accuracy on held-out input
sequences, so exact identification is useful but not required.

Why this is a zero-pretrain task
--------------------------------
The machine is random, its symbols carry no meaning, and the correct answer
depends only on experiments performed in this episode.  Memorised text cannot
help.  Difficulty is the number of states: human working memory collapses long
before the query budget does, while a systematic learner (e.g. L*) scales.
"""
from __future__ import annotations

import random
from collections import Counter, deque
from typing import Any, Dict, List, Optional, Tuple

from ..rng import rng_for
from ..types import InstanceResult
from .base import Episode

InputSeq = List[int]
OutputSeq = List[int]


class MealyMachine:
    def __init__(
        self,
        transitions: List[List[int]],
        outputs: List[List[int]],
        n_inputs: int,
        n_outputs: int,
        initial: int = 0,
    ) -> None:
        self.transitions = transitions
        self.outputs = outputs
        self.n_inputs = n_inputs
        self.n_outputs = n_outputs
        self.initial = initial

    @property
    def n_states(self) -> int:
        return len(self.transitions)

    def step(self, state: int, symbol: int) -> Tuple[int, int]:
        return self.transitions[state][symbol], self.outputs[state][symbol]

    def predict(self, inputs: InputSeq) -> OutputSeq:
        state = self.initial
        result: OutputSeq = []
        for symbol in inputs:
            state, out = self.step(state, symbol)
            result.append(out)
        return result

    def to_dict(self) -> Dict[str, Any]:
        return {
            "n_states": self.n_states,
            "n_inputs": self.n_inputs,
            "n_outputs": self.n_outputs,
            "initial": self.initial,
            "transitions": self.transitions,
            "outputs": self.outputs,
        }


def _is_minimal(machine: MealyMachine) -> bool:
    """Partition refinement for deterministic Mealy machines."""
    n = machine.n_states
    blocks = [0] * n
    while True:
        signatures = []
        for state in range(n):
            sig = (
                tuple(machine.outputs[state]),
                tuple(blocks[machine.transitions[state][i]] for i in range(machine.n_inputs)),
            )
            signatures.append(sig)
        index: Dict[Any, int] = {}
        new_blocks = []
        for sig in signatures:
            if sig not in index:
                index[sig] = len(index)
            new_blocks.append(index[sig])
        if new_blocks == blocks:
            break
        blocks = new_blocks
    counts = Counter(blocks)
    return all(count == 1 for count in counts.values())


def generate_machine(rng: random.Random, n_states: int, n_inputs: int, n_outputs: int) -> MealyMachine:
    if n_states < 1:
        raise ValueError("n_states must be >= 1")
    for _ in range(300):
        transitions = [[-1] * n_inputs for _ in range(n_states)]
        outputs = [[rng.randrange(n_outputs) for _ in range(n_inputs)] for _ in range(n_states)]
        # Build a reachability spanning tree using unassigned (state, input) slots.
        slots = [(0, i) for i in range(n_inputs)]
        for state in range(1, n_states):
            if not slots:
                break
            slot_index = rng.randrange(len(slots))
            parent, symbol = slots.pop(slot_index)
            transitions[parent][symbol] = state
            slots.extend((state, i) for i in range(n_inputs))
        else:
            for state in range(n_states):
                for symbol in range(n_inputs):
                    if transitions[state][symbol] == -1:
                        transitions[state][symbol] = rng.randrange(n_states)
            machine = MealyMachine(transitions, outputs, n_inputs, n_outputs)
            if _is_minimal(machine):
                return machine
    raise RuntimeError("could not generate a minimal machine")


def _validate_hypothesis(raw: Any, n_inputs: int, n_outputs: int) -> Optional[MealyMachine]:
    if not isinstance(raw, dict):
        return None
    try:
        transitions = raw["transitions"]
        outputs = raw["outputs"]
        n_states = int(raw.get("n_states", len(transitions)))
    except (KeyError, TypeError, ValueError):
        return None
    if n_states < 1 or len(transitions) != n_states or len(outputs) != n_states:
        return None
    for state in range(n_states):
        if len(transitions[state]) != n_inputs or len(outputs[state]) != n_inputs:
            return None
        for symbol in range(n_inputs):
            nxt = transitions[state][symbol]
            out = outputs[state][symbol]
            if not isinstance(nxt, int) or not 0 <= nxt < n_states:
                return None
            if not isinstance(out, int) or not 0 <= out < n_outputs:
                return None
    return MealyMachine(
        [list(row) for row in transitions],
        [list(row) for row in outputs],
        n_inputs,
        n_outputs,
        int(raw.get("initial", 0)),
    )


def check_equivalence(hidden: MealyMachine, hypothesis: MealyMachine) -> Tuple[bool, Optional[InputSeq]]:
    """Exact equivalence check; returns a shortest counterexample input sequence."""
    start = (hidden.initial, hypothesis.initial)
    queue = deque([start])
    parent: Dict[Tuple[int, int], Optional[Tuple[Tuple[int, int], int]]] = {start: None}
    while queue:
        hidden_state, hyp_state = queue.popleft()
        for symbol in range(hidden.n_inputs):
            hidden_out = hidden.outputs[hidden_state][symbol]
            hyp_out = hypothesis.outputs[hyp_state][symbol]
            if hidden_out != hyp_out:
                path: InputSeq = []
                current = (hidden_state, hyp_state)
                while parent[current] is not None:
                    previous, used_symbol = parent[current]  # type: ignore[misc]
                    path.append(used_symbol)
                    current = previous
                path.reverse()
                path.append(symbol)
                return False, path
            pair = (hidden.transitions[hidden_state][symbol], hypothesis.transitions[hyp_state][symbol])
            if pair not in parent:
                parent[pair] = ((hidden_state, hyp_state), symbol)
                queue.append(pair)
    return True, None


class MealyEpisode(Episode):
    tier = "T1"
    family = "mealy-identification"

    def __init__(
        self,
        hidden: MealyMachine,
        level: int,
        query_budget: int,
        test_inputs: List[InputSeq],
        task_id: str,
    ) -> None:
        self.hidden = hidden
        self.level = level
        self.query_budget = query_budget
        self.test_inputs = test_inputs
        self.task_id = task_id
        self.state = hidden.initial
        self.queries_used = 0
        self.hypotheses = 0
        self.done = False
        self.score = 0.0
        self.success = False
        self.confidence: Optional[float] = None
        self.predictions: Optional[List[OutputSeq]] = None
        self.per_sequence_accuracy: List[float] = []

    @property
    def spec(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "tier": self.tier,
            "family": self.family,
            "level": self.level,
            "n_inputs": self.hidden.n_inputs,
            "n_outputs": self.hidden.n_outputs,
            "query_budget": self.query_budget,
            "test_inputs": self.test_inputs,
            "instructions": (
                "Infer the hidden deterministic machine. Actions: "
                "{'type':'step','input':i}, {'type':'reset'}, "
                "{'type':'hypothesis','machine':{...}}, "
                "{'type':'answer','predictions':[[...]],'confidence':0..1}. "
                "Every step, reset and hypothesis costs one query."
            ),
        }

    def reset(self) -> Dict[str, Any]:
        self.state = self.hidden.initial
        self.queries_used = 0
        return {"type": "ready", "query_budget": self.query_budget}

    def _finish(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        predictions = action.get("predictions")
        if not isinstance(predictions, list) or len(predictions) != len(self.test_inputs):
            return {"type": "error", "error": "predictions must be a list with one entry per test sequence"}, False, {}
        normalised: List[OutputSeq] = []
        for seq, expected_len in zip(predictions, [len(x) for x in self.test_inputs]):
            if not isinstance(seq, list) or len(seq) != expected_len:
                return {"type": "error", "error": "prediction length mismatch"}, False, {}
            if any(not isinstance(x, int) or not 0 <= x < self.hidden.n_outputs for x in seq):
                return {"type": "error", "error": "prediction symbol out of range"}, False, {}
            normalised.append(list(seq))
        self.predictions = normalised
        correct = 0
        total = 0
        for inputs, prediction in zip(self.test_inputs, normalised):
            truth = self.hidden.predict(inputs)
            hits = sum(1 for a, b in zip(prediction, truth) if a == b)
            self.per_sequence_accuracy.append(hits / len(truth) if truth else 1.0)
            correct += hits
            total += len(truth)
        self.score = correct / total if total else 0.0
        self.success = self.score >= 1.0
        raw_conf = action.get("confidence", 0.5)
        try:
            self.confidence = max(0.0, min(1.0, float(raw_conf)))
        except (TypeError, ValueError):
            self.confidence = None
        self.done = True
        return (
            {
                "type": "scored",
                "score": self.score,
                "success": self.success,
                "queries_used": self.queries_used,
            },
            True,
            {"score": self.score},
        )

    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        if self.done:
            return {"type": "error", "error": "episode already finished"}, True, {}
        if not isinstance(action, dict):
            return {"type": "error", "error": "action must be an object"}, False, {}
        kind = action.get("type")
        if kind == "answer":
            return self._finish(action)
        if kind not in {"step", "reset", "hypothesis"}:
            return {"type": "error", "error": "unknown action type"}, False, {}
        if self.queries_used >= self.query_budget:
            return {
                "type": "error",
                "error": "query budget exhausted; send answer",
                "used": self.queries_used,
            }, False, {}

        self.queries_used += 1
        if kind == "reset":
            self.state = self.hidden.initial
            return {"type": "reset_ack", "used": self.queries_used, "budget": self.query_budget}, False, {}

        if kind == "step":
            symbol = action.get("input")
            if not isinstance(symbol, int) or not 0 <= symbol < self.hidden.n_inputs:
                self.queries_used -= 1
                return {"type": "error", "error": "input out of range"}, False, {}
            self.state, out = self.hidden.step(self.state, symbol)
            return {
                "type": "output",
                "output": out,
                "used": self.queries_used,
                "budget": self.query_budget,
            }, False, {}

        # hypothesis
        hypothesis = _validate_hypothesis(
            action.get("machine"), self.hidden.n_inputs, self.hidden.n_outputs
        )
        self.hypotheses += 1
        if hypothesis is None:
            return {"type": "hypothesis_result", "valid": False, "used": self.queries_used}, False, {}
        equivalent, counterexample = check_equivalence(self.hidden, hypothesis)
        response: Dict[str, Any] = {
            "type": "hypothesis_result",
            "valid": True,
            "equivalent": equivalent,
            "used": self.queries_used,
        }
        if counterexample is not None:
            response["counterexample"] = {
                "inputs": counterexample,
                "outputs": self.hidden.predict(counterexample),
            }
        return response, False, {}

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
                "queries_used": self.queries_used,
                "query_budget": self.query_budget,
                "hypotheses": self.hypotheses,
                "per_sequence_accuracy": self.per_sequence_accuracy,
                "predictions": self.predictions,
                "test_inputs": self.test_inputs,
            },
        )


class MealyFamily:
    name = "mealy-identification"
    tier = "T1"

    def __init__(self, master_seed: Any = 0, n_inputs: int = 4, n_outputs: int = 4) -> None:
        self.master_seed = master_seed
        self.n_inputs = n_inputs
        self.n_outputs = n_outputs

    def generate(self, level: int, index: int = 0) -> MealyEpisode:
        rng = rng_for(self.master_seed, self.name, level, index)
        n_states = max(2, int(level))
        hidden = generate_machine(rng, n_states, self.n_inputs, self.n_outputs)
        query_budget = max(128, 80 * n_states * self.n_inputs + 64)
        test_count = 6
        test_length = max(12, min(40, n_states // 2 + 8))
        test_inputs = [
            [rng.randrange(self.n_inputs) for _ in range(test_length)]
            for _ in range(test_count)
        ]
        task_id = f"T1-{level}-{index}"
        return MealyEpisode(hidden, n_states, query_budget, test_inputs, task_id)
