"""Reference agents: random baselines and test-only oracles."""
from __future__ import annotations

import heapq
import math
import random
from typing import Any, Dict, List, Optional, Tuple

from .tasks.mealy import MealyMachine

DIRS = ["N", "S", "E", "W"]


class RandomAgent:
    """A valid protocol agent with no useful strategy."""

    def __init__(self, seed: int = 0) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.spec: Dict[str, Any] = {}
        self.queries = 0

    def reset(self, spec: Dict[str, Any]) -> None:
        self.spec = spec
        self.queries = 0

    def _answer(self, obs: Dict[str, Any]) -> Dict[str, Any]:
        tier = self.spec.get("tier")
        if tier == "T1":
            inputs = self.spec["test_inputs"]
            n_outputs = self.spec["n_outputs"]
            return {
                "type": "answer",
                "predictions": [
                    [self.rng.randrange(n_outputs) for _ in seq] for seq in inputs
                ],
                "confidence": 0.05,
            }
        if tier == "T2":
            return {
                "type": "answer",
                "assignment": [
                    self.rng.randrange(self.spec["domain"]) for _ in range(self.spec["n_vars"])
                ],
                "confidence": 0.05,
            }
        if tier == "T5":
            return {
                "type": "answer",
                "output": [
                    self.rng.randrange(self.spec["alphabet"])
                    for _ in range(self.spec["length"])
                ],
                "confidence": 0.05,
            }
        return {"type": "wait", "confidence": 0.2}

    def act(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        tier = self.spec.get("tier")
        if observation.get("type") == "error":
            return self._answer(observation)
        if tier == "T1":
            if self.queries >= 8:
                return self._answer(observation)
            self.queries += 1
            if self.rng.random() < 0.2:
                return {"type": "reset"}
            return {"type": "step", "input": self.rng.randrange(self.spec["n_inputs"])}
        if tier == "T2":
            return self._answer(observation)
        if tier == "T5":
            if observation.get("type") == "instruction":
                return self._answer(observation)
            return {"type": "next"}
        if self.rng.random() < 0.1:
            return {"type": "wait", "confidence": 0.2}
        return {"type": "move", "dir": self.rng.choice(DIRS), "confidence": 0.2}

    def meta(self, question: Dict[str, Any]) -> Dict[str, Any]:
        n = int(question.get("n_choices") or 1)
        return {"index": self.rng.randrange(max(1, n))}


class PerfectT1Agent:
    """Test-only oracle that knows the hidden Mealy machine."""

    def __init__(self, hidden: MealyMachine) -> None:
        self.hidden = hidden
        self.spec: Dict[str, Any] = {}

    def reset(self, spec: Dict[str, Any]) -> None:
        self.spec = spec

    def act(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "type": "answer",
            "predictions": [self.hidden.predict(inputs) for inputs in self.spec["test_inputs"]],
            "confidence": 1.0,
        }

    def meta(self, question: Dict[str, Any]) -> Dict[str, Any]:
        return {"index": 0}


class PerfectT2Agent:
    """Test-only oracle that knows the planted CSP assignment."""

    def __init__(self, planted: List[int]) -> None:
        self.planted = planted

    def reset(self, spec: Dict[str, Any]) -> None:
        self.spec = spec

    def act(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        return {"type": "answer", "assignment": list(self.planted), "confidence": 1.0}

    def meta(self, question: Dict[str, Any]) -> Dict[str, Any]:
        return {"index": 0}


class PerfectT5Agent:
    """Test-only oracle that knows the hidden stream and transformation."""

    def __init__(self, episode: Any) -> None:
        self.episode = episode

    def reset(self, spec: Dict[str, Any]) -> None:
        self.spec = spec

    def act(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        if observation.get("type") == "instruction":
            return {
                "type": "answer",
                "output": self.episode.truth(),
                "confidence": 1.0,
            }
        return {"type": "next"}

    def meta(self, question: Dict[str, Any]) -> Dict[str, Any]:
        return {"index": 0}


class MapAwareForagingAgent:
    """Test-only full-information reference for T3.

    This is the solvability reference, not a valid hidden-map participant:
    real agents receive only local views with permuted tile codes, while this
    planner is handed the generated grid and (optionally) the deterministic
    sentry patrol routes.  It plans with Dijkstra over
    ``(row, column, has_key, phase)`` states, where the phase indexes the
    joint sentry patrol cycle.  That lets it wait for a patrol or follow
    behind a sentry without bumping into it.  Traps and portals carry extra
    cost; targets are every remaining food tile, a key while the vault is
    locked and none is held, and the vault itself.
    """

    MOVES = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
    WAIT = "wait"
    INF = 1 << 60

    _State = Tuple[int, int, int, int]
    _Parent = Dict[_State, Optional[Tuple[_State, str]]]

    def __init__(
        self,
        grid: List[List[str]],
        start_energy: int,
        sentry_paths: Optional[List[List[Tuple[int, int]]]] = None,
    ) -> None:
        self.grid = [row[:] for row in grid]
        self.start_energy = start_energy
        self.sentry_paths = [list(path) for path in (sentry_paths or [])]
        self.spec: Dict[str, Any] = {}
        self._prev_food = 0
        self._prev_keys = 0
        self._prev_vaults = 0
        self._schedules: List[List[Tuple[int, int]]] = []
        for path in self.sentry_paths:
            schedule = self._patrol_schedule(path)
            if schedule:
                self._schedules.append(schedule)
        period = 1
        for schedule in self._schedules:
            period = math.lcm(period, len(schedule))
        self._period = period
        self._phase = 0

    @staticmethod
    def _patrol_schedule(path: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
        """Positions of one ping-pong sentry indexed by step phase."""
        if not path:
            return []
        if len(path) == 1:
            return [(int(path[0][0]), int(path[0][1]))]
        period = 2 * (len(path) - 1)
        schedule: List[Tuple[int, int]] = []
        for phase in range(period):
            marker = phase % period
            index = marker if marker < len(path) else period - marker
            row, col = path[index]
            schedule.append((int(row), int(col)))
        return schedule

    def reset(self, spec: Dict[str, Any]) -> None:
        self.spec = spec
        self._prev_food = 0
        self._prev_keys = 0
        self._prev_vaults = 0
        self._phase = 0

    def _sentry_cells(self, phase: int) -> set:
        cells = set()
        for schedule in self._schedules:
            cells.add(schedule[phase % len(schedule)])
        return cells

    def _sync(self, observation: Dict[str, Any]) -> None:
        """Keep the internal map in sync even when a sentry overwrites events."""
        row, col = observation["position"]
        cell = self.grid[row][col]
        food = int(observation.get("collected_food", 0))
        keys = int(observation.get("keys", 0))
        vaults = int(observation.get("collected_vaults", 0))
        if cell == "food" and food > self._prev_food:
            self.grid[row][col] = "empty"
        elif cell == "key" and keys > self._prev_keys:
            self.grid[row][col] = "empty"
        elif cell == "vault" and vaults > self._prev_vaults:
            self.grid[row][col] = "empty"
        elif cell == "door":
            # The agent can only stand on a door cell after opening it.
            self.grid[row][col] = "empty"
        self._prev_food = food
        self._prev_keys = keys
        self._prev_vaults = vaults

    def _reconstruct(self, parent: _Parent, state: _State) -> Optional[str]:
        actions: List[str] = []
        current = state
        while parent[current] is not None:
            prev, action = parent[current]  # type: ignore[misc]
            actions.append(action)
            current = prev
        return actions[-1] if actions else None

    def _next_action(
        self, position: List[int], observation: Dict[str, Any]
    ) -> Optional[str]:
        height, width = len(self.grid), len(self.grid[0])
        start = (int(position[0]), int(position[1]))
        keys_held = int(observation.get("keys", 0)) > 0
        vault_pending = int(observation.get("collected_vaults", 0)) < int(
            observation.get("vault_target", 0)
        )
        door_present = any("door" in row for row in self.grid)
        key_needed = vault_pending and not keys_held and door_present

        phase0 = self._phase % self._period
        start_state: MapAwareForagingAgent._State = (
            start[0],
            start[1],
            1 if keys_held else 0,
            phase0,
        )
        heap: List[Tuple[int, MapAwareForagingAgent._State]] = [(0, start_state)]
        best: Dict[MapAwareForagingAgent._State, int] = {start_state: 0}
        parent: MapAwareForagingAgent._Parent = {start_state: None}

        while heap:
            cost, state = heapq.heappop(heap)
            if cost > best.get(state, self.INF):
                continue
            row, col, keys, phase = state
            effect = self.grid[row][col]
            if state != start_state:
                if effect == "food":
                    return self._reconstruct(parent, state)
                if effect == "vault" and vault_pending:
                    return self._reconstruct(parent, state)
                if effect == "key" and key_needed:
                    return self._reconstruct(parent, state)

            next_phase = (phase + 1) % self._period
            occupied_next = self._sentry_cells(next_phase)

            for direction, (dr, dc) in self.MOVES.items():
                nr, nc = row + dr, col + dc
                if not (0 <= nr < height and 0 <= nc < width):
                    continue
                target_effect = self.grid[nr][nc]
                if target_effect == "wall":
                    continue
                next_keys = keys
                step_cost = 1
                if target_effect == "door":
                    if keys == 0:
                        continue
                    next_keys = 0
                elif target_effect == "key":
                    next_keys = 1
                elif target_effect == "trap":
                    step_cost += 12
                elif target_effect == "portal":
                    step_cost += 60
                if (nr, nc) in occupied_next:
                    step_cost += 15
                new_cost = cost + step_cost
                nxt = (nr, nc, next_keys, next_phase)
                if new_cost < best.get(nxt, self.INF):
                    best[nxt] = new_cost
                    parent[nxt] = (state, direction)
                    heapq.heappush(heap, (new_cost, nxt))

            wait_cost = 1 + (15 if (row, col) in occupied_next else 0)
            new_cost = cost + wait_cost
            nxt = (row, col, keys, next_phase)
            if new_cost < best.get(nxt, self.INF):
                best[nxt] = new_cost
                parent[nxt] = (state, self.WAIT)
                heapq.heappush(heap, (new_cost, nxt))

        return None

    def act(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        self._sync(observation)
        action = self._next_action(observation["position"], observation)
        self._phase = (self._phase + 1) % self._period
        if action is None or action == self.WAIT:
            return {"type": "wait", "confidence": 0.9}
        return {"type": "move", "dir": action, "confidence": 0.9}

    def meta(self, question: Dict[str, Any]) -> Dict[str, Any]:
        return {"index": 0}
