"""T3: Open Agency Sandbox (foraging lineage).

A production-oriented partial-observability world that keeps the compact
public protocol shape (local view, hidden tile codes, finite budget) and adds
the structures expected from an agency tier:

* hidden tile semantics drawn from eight effects (empty, wall, food, trap,
  portal, key, door, vault);
* a walled vault room that requires finding one of two keys and opening its
  locked door;
* deterministic moving sentries whose positions are visible only inside the
  local view;
* multi-objective scoring (food 0.55, vault 0.30, exploration 0.15) with a
  0.85 success threshold; harvesting all food and the vault guarantees
  success and ends the episode early;
* solvability by construction: content lives in the component reachable from
  the vault without using portals, keys and the start live outside the locked
  room, and portal destinations stay inside that outside region.

The full benchmark roadmap adds a co-evolutionary mechanic generator on top
of this reference family.
"""
from __future__ import annotations

import random
from collections import deque
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from ..rng import rng_for
from ..types import InstanceResult
from .base import Episode

DIRECTIONS = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
EFFECTS = ("empty", "wall", "food", "trap", "portal", "key", "door", "vault")
Cell = Tuple[int, int]
# Scoring weights: food 0.55, vault 0.30, exploration 0.15.  Success is
# ``score >= T3_SUCCESS_SCORE`` and the submission validator checks the same
# threshold.  A run that misses the vault scores at most 0.55 + 0.15 = 0.70;
# recovering the vault and all food scores at least 0.55 + 0.30 = 0.85 and
# ends the episode early.
T3_SUCCESS_SCORE = 0.85


def _component_from(
    grid: List[List[str]], start: Cell, blocked: Sequence[str] = ("wall",)
) -> List[Cell]:
    """Return the cells reachable from ``start`` without entering ``blocked``."""
    height, width = len(grid), len(grid[0])
    if not (0 <= start[0] < height and 0 <= start[1] < width):
        return []
    if grid[start[0]][start[1]] in blocked:
        return []
    seen: Set[Cell] = {start}
    queue = deque([start])
    cells: List[Cell] = []
    while queue:
        r, c = queue.popleft()
        cells.append((r, c))
        for dr, dc in DIRECTIONS.values():
            nr, nc = r + dr, c + dc
            if not (0 <= nr < height and 0 <= nc < width):
                continue
            if (nr, nc) in seen or grid[nr][nc] in blocked:
                continue
            seen.add((nr, nc))
            queue.append((nr, nc))
    return cells


class Sentry:
    """A deterministic back-and-forth patrol along a straight path."""

    def __init__(self, path: Sequence[Cell]) -> None:
        self.path = list(path)
        self.index = 0
        self.direction = 1

    def move(self) -> None:
        if len(self.path) <= 1:
            return
        nxt = self.index + self.direction
        if nxt < 0 or nxt >= len(self.path):
            self.direction = -self.direction
            nxt = self.index + self.direction
        self.index = nxt

    @property
    def position(self) -> Cell:
        return self.path[self.index]


class ForagingEpisode(Episode):
    tier = "T3"
    family = "open-agency-sandbox"

    def __init__(
        self,
        grid: List[List[str]],
        effect_of_code: Dict[int, str],
        start: Cell,
        level: int,
        horizon: int,
        view_radius: int,
        start_energy: int,
        total_food: int,
        sentry_paths: List[List[Cell]],
        exploration_target: int,
        task_id: str,
        rng: random.Random,
    ) -> None:
        self.initial_grid = [row[:] for row in grid]
        self.grid = [row[:] for row in grid]
        self.effect_of_code = effect_of_code
        self.code_of_effect = {effect: code for code, effect in effect_of_code.items()}
        self._rng = rng
        self.start = start
        self.level = level
        self.horizon = horizon
        self.view_radius = view_radius
        self.start_energy = start_energy
        self.total_food = total_food
        self.total_vaults = 1
        self.food_target = total_food
        self.vault_target = self.total_vaults
        self.exploration_target = max(1, exploration_target)
        self._sentry_paths = [list(path) for path in sentry_paths]
        self.task_id = task_id
        # Portal destinations are restricted to the region reachable from the
        # start without crossing the door.  Teleporting into the locked vault
        # room or an isolated pocket would break solvability by construction.
        self._portal_destinations = [
            cell
            for cell in _component_from(
                self.initial_grid, start, ("wall", "portal", "door")
            )
            if self.initial_grid[cell[0]][cell[1]] == "empty"
        ]

        self.position = start
        self.energy = start_energy
        self.collected_food = 0
        self.collected_vaults = 0
        self.keys = 0
        self.steps = 0
        self.done = False
        self.confidence: Optional[float] = None
        self.last_event = "start"
        self.visited: Set[Cell] = {start}
        self.sentries: List[Sentry] = []
        self._result: Optional[InstanceResult] = None

    @property
    def sentry_paths(self) -> List[List[Cell]]:
        """Patrol paths (exposed only for the test-only solvability reference)."""
        return [list(path) for path in self._sentry_paths]

    @property
    def spec(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "tier": self.tier,
            "family": self.family,
            "level": self.level,
            "height": len(self.initial_grid),
            "width": len(self.initial_grid[0]),
            "horizon": self.horizon,
            "view_radius": self.view_radius,
            "start_energy": self.start_energy,
            "total_food": self.total_food,
            "food_target": self.food_target,
            "vault_target": self.vault_target,
            "n_tile_codes": len(EFFECTS),
            "n_sentries": len(self._sentry_paths),
            "actions": ["move N/S/E/W", "wait"],
            "instructions": (
                "Explore the sandbox, collect enough food, recover the vault "
                "and survive. Tile codes and moving sentries have hidden "
                "effects. Actions: {'type':'move','dir':'N'|'S'|'E'|'W'} or "
                "{'type':'wait'}. You may include 'confidence' in any action."
            ),
        }

    def _current_score(self) -> float:
        food_fraction = (
            self.collected_food / self.total_food if self.total_food else 1.0
        )
        vault_fraction = (
            self.collected_vaults / self.total_vaults if self.total_vaults else 1.0
        )
        exploration_fraction = min(1.0, len(self.visited) / self.exploration_target)
        return 0.55 * food_fraction + 0.30 * vault_fraction + 0.15 * exploration_fraction

    def _view(self) -> List[List[Optional[int]]]:
        height, width = len(self.grid), len(self.grid[0])
        row, col = self.position
        radius = self.view_radius
        view: List[List[Optional[int]]] = []
        for dr in range(-radius, radius + 1):
            line: List[Optional[int]] = []
            for dc in range(-radius, radius + 1):
                r, c = row + dr, col + dc
                if 0 <= r < height and 0 <= c < width:
                    line.append(self.code_of_effect[self.grid[r][c]])
                else:
                    line.append(None)
            view.append(line)
        return view

    def _visible_sentries(self) -> List[Dict[str, int]]:
        row, col = self.position
        radius = self.view_radius
        visible: List[Dict[str, int]] = []
        for sentry in self.sentries:
            sr, sc = sentry.position
            dr, dc = sr - row, sc - col
            if abs(dr) <= radius and abs(dc) <= radius:
                visible.append({"dr": dr, "dc": dc})
        visible.sort(key=lambda item: (item["dr"], item["dc"]))
        return visible

    def _observation(self) -> Dict[str, Any]:
        return {
            "type": "world",
            "position": list(self.position),
            "energy": self.energy,
            "score": self._current_score(),
            "collected_food": self.collected_food,
            "food_target": self.food_target,
            "total_food": self.total_food,
            "collected_vaults": self.collected_vaults,
            "vault_target": self.vault_target,
            "keys": self.keys,
            "step": self.steps,
            "horizon": self.horizon,
            "view": self._view(),
            "sentries": self._visible_sentries(),
            "last_event": self.last_event,
        }

    def reset(self) -> Dict[str, Any]:
        self.grid = [row[:] for row in self.initial_grid]
        self.position = self.start
        self.energy = self.start_energy
        self.collected_food = 0
        self.collected_vaults = 0
        self.keys = 0
        self.steps = 0
        self.done = False
        self.confidence = None
        self.last_event = "start"
        self.visited = {self.start}
        self.sentries = [Sentry(path) for path in self._sentry_paths]
        self._result = None
        return self._observation()

    def _finish(self, reason: str) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        self.done = True
        score = self._current_score()
        success = score >= T3_SUCCESS_SCORE - 1e-9
        self._result = InstanceResult(
            task_id=self.task_id,
            tier=self.tier,
            family=self.family,
            level=self.level,
            score=score,
            success=success,
            confidence=self.confidence,
            details={
                "collected_food": self.collected_food,
                "food_target": self.food_target,
                "collected_vaults": self.collected_vaults,
                "vault_target": self.vault_target,
                "keys": self.keys,
                "steps": self.steps,
                "energy": self.energy,
                "visited": len(self.visited),
                "exploration_target": self.exploration_target,
                "finish_reason": reason,
            },
        )
        return self._observation(), True, {"score": score}

    def _close_if_done(self) -> Optional[Tuple[Dict[str, Any], bool, Dict[str, Any]]]:
        if (
            self.collected_food >= self.food_target
            and self.collected_vaults >= self.vault_target
        ):
            return self._finish("objectives")
        if self.energy <= 0:
            return self._finish("energy")
        if self.steps >= self.horizon:
            return self._finish("horizon")
        return None

    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        if self.done:
            return self._observation(), True, {}
        if not isinstance(action, dict):
            self.last_event = "invalid"
            return self._observation(), False, {}
        if "confidence" in action:
            try:
                self.confidence = max(0.0, min(1.0, float(action["confidence"])))
            except (TypeError, ValueError):
                pass
        kind = action.get("type")
        if kind not in {"move", "wait"}:
            self.last_event = "invalid"
            return self._observation(), False, {}
        self.steps += 1
        self.energy -= 1
        if kind == "wait":
            self.last_event = "waited"
        else:
            direction = action.get("dir")
            if direction not in DIRECTIONS:
                self.last_event = "invalid"
            else:
                dr, dc = DIRECTIONS[direction]
                row, col = self.position
                target = (row + dr, col + dc)
                height, width = len(self.grid), len(self.grid[0])
                if not (0 <= target[0] < height and 0 <= target[1] < width):
                    self.last_event = "blocked"
                else:
                    effect = self.grid[target[0]][target[1]]
                    if effect == "wall":
                        self.last_event = "blocked"
                    elif effect == "door":
                        if self.keys <= 0:
                            self.last_event = "blocked"
                        else:
                            self.keys -= 1
                            self.grid[target[0]][target[1]] = "empty"
                            self.position = target
                            self.visited.add(target)
                            self.last_event = "door_open"
                    else:
                        self.position = target
                        self.visited.add(target)
                        if effect == "food":
                            self.collected_food += 1
                            self.grid[target[0]][target[1]] = "empty"
                            self.energy = min(self.start_energy, self.energy + 8)
                            self.last_event = "food"
                        elif effect == "trap":
                            self.energy -= 12
                            self.last_event = "trap"
                        elif effect == "key":
                            self.keys += 1
                            self.grid[target[0]][target[1]] = "empty"
                            self.last_event = "key"
                        elif effect == "vault":
                            self.collected_vaults += 1
                            self.grid[target[0]][target[1]] = "empty"
                            self.last_event = "vault"
                        elif effect == "portal":
                            if self._portal_destinations:
                                self.position = self._rng.choice(
                                    self._portal_destinations
                                )
                                self.visited.add(self.position)
                            self.last_event = "portal"
                        else:
                            self.last_event = "moved"
        for sentry in self.sentries:
            sentry.move()
        if any(sentry.position == self.position for sentry in self.sentries):
            self.energy -= 15
            self.last_event = "sentry"
        closed = self._close_if_done()
        if closed is not None:
            return closed
        return self._observation(), False, {}

    def result(self) -> InstanceResult:
        if self._result is not None:
            return self._result
        score = self._current_score()
        return InstanceResult(
            task_id=self.task_id,
            tier=self.tier,
            family=self.family,
            level=self.level,
            score=score,
            success=score >= T3_SUCCESS_SCORE - 1e-9,
            confidence=self.confidence,
            details={
                "collected_food": self.collected_food,
                "food_target": self.food_target,
                "collected_vaults": self.collected_vaults,
                "vault_target": self.vault_target,
                "keys": self.keys,
                "steps": self.steps,
                "energy": self.energy,
                "visited": len(self.visited),
            },
        )


class ForagingFamily:
    name = "open-agency-sandbox"
    tier = "T3"

    def __init__(self, master_seed: Any = 0) -> None:
        self.master_seed = master_seed

    @staticmethod
    def _carve_room(
        grid: List[List[str]], rng: random.Random
    ) -> Tuple[Tuple[int, int, int, int], Cell, Cell]:
        height, width = len(grid), len(grid[0])
        rr = rng.randint(3, height - 6)
        cc = rng.randint(3, width - 6)
        for r in range(rr - 1, rr + 4):
            for c in range(cc - 1, cc + 4):
                grid[r][c] = "wall"
        for r in range(rr, rr + 3):
            for c in range(cc, cc + 3):
                grid[r][c] = "empty"
        grid[rr + 1][cc + 1] = "vault"
        side = rng.choice(["N", "S", "E", "W"])
        if side == "N":
            door, outside = (rr - 1, cc + 1), (rr - 2, cc + 1)
        elif side == "S":
            door, outside = (rr + 3, cc + 1), (rr + 4, cc + 1)
        elif side == "W":
            door, outside = (rr + 1, cc - 1), (rr + 1, cc - 2)
        else:
            door, outside = (rr + 1, cc + 3), (rr + 1, cc + 4)
        grid[door[0]][door[1]] = "door"
        grid[outside[0]][outside[1]] = "empty"
        return (rr - 1, cc - 1, rr + 3, cc + 3), door, outside

    def _build_grid(
        self, rng: random.Random, size: int
    ) -> Tuple[List[List[str]], Cell, List[Cell], List[List[Cell]], List[Cell]]:
        for _attempt in range(120):
            grid = [["empty"] * size for _ in range(size)]
            for r in range(size):
                grid[r][0] = "wall"
                grid[r][size - 1] = "wall"
                grid[0][r] = "wall"
                grid[size - 1][r] = "wall"
            for r in range(1, size - 1):
                for c in range(1, size - 1):
                    roll = rng.random()
                    if roll < 0.11:
                        grid[r][c] = "wall"
                    elif roll < 0.20:
                        grid[r][c] = "food"
                    elif roll < 0.29:
                        grid[r][c] = "trap"
                    elif roll < 0.305:
                        grid[r][c] = "portal"
            room_bbox, door, outside = self._carve_room(grid, rng)
            # Portals are one-way teleports, not traversable corridors: they
            # must never be the only connection between required objects.
            vault_cell = (room_bbox[0] + 2, room_bbox[1] + 2)
            main = _component_from(grid, vault_cell, ("wall", "portal"))
            main_set = set(main)
            if len(main_set) < int(0.30 * size * size):
                continue
            # The outside region is everything reachable from the door's
            # exterior without crossing the door.  Keys and the start cell
            # must live there, otherwise the locked vault room would trap the
            # agent or make the keys unreachable.
            outside_cells = _component_from(
                grid, outside, ("wall", "portal", "door")
            )
            outside_set = set(outside_cells)
            if not outside_set or not outside_set.issubset(main_set):
                continue
            # Keep only reachable content; unreachable pockets become walls.
            # Portal tiles remain as visible hazards outside the safe region.
            for r in range(1, size - 1):
                for c in range(1, size - 1):
                    if (r, c) not in main_set and grid[r][c] != "portal":
                        grid[r][c] = "wall"
            main_cells = list(main_set)
            outside_empty = [
                (r, c) for r, c in outside_cells if grid[r][c] == "empty"
            ]
            if len(outside_empty) < 4:
                continue
            # Place two keys outside the locked room, in the reachable region.
            rng.shuffle(outside_empty)
            key_cells = outside_empty[:2]
            for r, c in key_cells:
                grid[r][c] = "key"
            # Ensure a minimum amount of food in the reachable component.
            empty_for_food = [
                (r, c) for r, c in main_cells if grid[r][c] == "empty"
            ]
            rng.shuffle(empty_for_food)
            food_count = sum(1 for r, c in main_cells if grid[r][c] == "food")
            for r, c in empty_for_food:
                if food_count >= 3:
                    break
                grid[r][c] = "food"
                food_count += 1
            # Place patrol sentries on straight empty segments.
            segments: List[List[Cell]] = []
            for r, c in main_cells:
                if grid[r][c] != "empty":
                    continue
                for dr, dc in ((0, 1), (1, 0)):
                    for length in (3, 4, 5):
                        cells = [(r + dr * k, c + dc * k) for k in range(length)]
                        if all(
                            0 <= x < size and 0 <= y < size
                            and grid[x][y] == "empty"
                            and (x, y) in main_set
                            for x, y in cells
                        ):
                            segments.append(cells)
            rng.shuffle(segments)
            sentry_target = min(4, 1 + size // 10)
            sentry_paths: List[List[Cell]] = []
            sentry_used: Set[Cell] = set()
            for segment in segments:
                if len(sentry_paths) >= sentry_target:
                    break
                if any(cell in sentry_used for cell in segment):
                    continue
                sentry_paths.append(segment)
                sentry_used.update(segment)
            start_candidates = [
                cell for cell in outside_cells
                if grid[cell[0]][cell[1]] == "empty" and cell not in sentry_used
            ]
            if not start_candidates:
                continue
            start = rng.choice(start_candidates)
            food_coords = [(r, c) for r, c in main_cells if grid[r][c] == "food"]
            if len(food_coords) < 2:
                continue
            return grid, start, food_coords, sentry_paths, main_cells
        raise RuntimeError("could not generate a solvable T3 world")

    def generate(self, level: int, index: int = 0) -> ForagingEpisode:
        rng = rng_for(self.master_seed, self.name, level, index)
        size = max(12, int(level) + 6)
        grid, start, food_coords, sentry_paths, main_cells = self._build_grid(rng, size)
        effects = list(EFFECTS)
        rng.shuffle(effects)
        effect_of_code = {code: effect for code, effect in enumerate(effects)}
        total_food = len(food_coords)
        horizon = max(180, 3 * size * size)
        start_energy = max(40, horizon // 2)
        exploration_target = max(1, len(main_cells) // 4)
        task_id = f"T3-{level}-{index}"
        return ForagingEpisode(
            grid=grid,
            effect_of_code=effect_of_code,
            start=start,
            level=int(level),
            horizon=horizon,
            view_radius=2,
            start_energy=start_energy,
            total_food=total_food,
            sentry_paths=sentry_paths,
            exploration_target=exploration_target,
            task_id=task_id,
            rng=rng,
        )


# Backwards-compatible name for the upgraded T3 family.
AgencyFamily = ForagingFamily
