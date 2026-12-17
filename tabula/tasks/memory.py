"""T5: stream recall with a late instruction.

The environment reveals a random symbol stream one item at a time.  Only
after the last symbol does it reveal the transformation to apply (reverse,
symbol shift, or reverse-then-shift).  The agent must output the transformed
sequence.  This tests working memory, selective retention and composition
without any natural-language content or pretraining prior.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ..rng import rng_for
from ..types import InstanceResult
from .base import Episode


class MemoryEpisode(Episode):
    tier = "T5"
    family = "stream-recall"

    def __init__(
        self,
        sequence: List[int],
        alphabet: int,
        op: str,
        arg: int,
        level: int,
        task_id: str,
    ) -> None:
        self.sequence = sequence
        self.alphabet = alphabet
        self.op = op
        self.arg = arg
        self.level = level
        self.task_id = task_id
        self.index = 0
        self.phase = "stream"
        self.done = False
        self.score = 0.0
        self.success = False
        self.confidence: Optional[float] = None
        self.output: Optional[List[int]] = None
        self.horizon = len(sequence) + 4

    @property
    def spec(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "tier": self.tier,
            "family": self.family,
            "level": self.level,
            "length": len(self.sequence),
            "alphabet": self.alphabet,
            "instructions": (
                "Each {'type':'next'} action reveals one symbol. After the last "
                "symbol, one more 'next' reveals a transformation instruction. "
                "Then send {'type':'answer','output':[...],'confidence':0..1}."
            ),
        }

    def truth(self) -> List[int]:
        values = list(self.sequence)
        if self.op == "reverse":
            return list(reversed(values))
        if self.op == "shift":
            return [(value + self.arg) % self.alphabet for value in values]
        if self.op == "reverse_shift":
            return [
                (value + self.arg) % self.alphabet for value in reversed(values)
            ]
        raise ValueError(f"unknown op {self.op!r}")

    def reset(self) -> Dict[str, Any]:
        self.index = 0
        self.phase = "stream"
        self.done = False
        return {
            "type": "stream_start",
            "length": len(self.sequence),
            "alphabet": self.alphabet,
        }

    def _finish(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        output = action.get("output")
        length = len(self.sequence)
        if not isinstance(output, list) or len(output) != length:
            return {"type": "error", "error": "output must be a list of length equal to stream length"}, False, {}
        if any(not isinstance(v, int) or not 0 <= v < self.alphabet for v in output):
            return {"type": "error", "error": "output symbol out of range"}, False, {}
        self.output = list(output)
        truth = self.truth()
        self.score = sum(1 for a, b in zip(self.output, truth) if a == b) / length if length else 1.0
        self.success = self.score >= 1.0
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
        if self.phase == "stream":
            if kind != "next":
                return {"type": "error", "error": "expected {'type':'next'} while reading the stream"}, False, {}
            if self.index < len(self.sequence):
                index = self.index
                symbol = self.sequence[index]
                self.index += 1
                return {"type": "symbol", "index": index, "symbol": symbol}, False, {}
            self.phase = "answer"
            return (
                {
                    "type": "instruction",
                    "op": self.op,
                    "arg": self.arg,
                    "length": len(self.sequence),
                    "alphabet": self.alphabet,
                },
                False,
                {},
            )
        if kind != "answer":
            return {"type": "error", "error": "expected {'type':'answer','output':[...]}"}, False, {}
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
                "length": len(self.sequence),
                "alphabet": self.alphabet,
                "op": self.op,
                "arg": self.arg,
                "output": self.output,
            },
        )


class MemoryFamily:
    name = "stream-recall"
    tier = "T5"

    def __init__(self, master_seed: Any = 0, alphabet: int = 4) -> None:
        self.master_seed = master_seed
        self.alphabet = alphabet

    def generate(self, level: int, index: int = 0) -> MemoryEpisode:
        rng = rng_for(self.master_seed, self.name, level, index)
        length = max(4, int(level) * 2)
        sequence = [rng.randrange(self.alphabet) for _ in range(length)]
        op = rng.choice(["reverse", "shift", "reverse_shift"])
        arg = 0 if op == "reverse" else rng.randrange(1, self.alphabet)
        task_id = f"T5-{level}-{index}"
        return MemoryEpisode(sequence, self.alphabet, op, arg, length, task_id)
