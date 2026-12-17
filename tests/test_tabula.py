from __future__ import annotations

import csv
import importlib.util
import json
import tempfile
import unittest
from collections import Counter, deque
from pathlib import Path

from tabula import (
    CSPFamily,
    ForagingFamily,
    MapAwareForagingAgent,
    MealyFamily,
    MemoryFamily,
    PerfectT1Agent,
    PerfectT2Agent,
    PerfectT5Agent,
    RandomAgent,
    build_submission,
    evaluate,
    run_episode,
    run_selfcheck,
    validate_submission,
)
from tabula.meta import aggregate_meta
from tabula.scoring import bootstrap_ci, gate_status, overall_score
from tabula.tasks.mealy import check_equivalence, generate_machine, _is_minimal
from tabula.tasks.foraging import EFFECTS, T3_SUCCESS_SCORE
from tabula.rng import rng_for


def _reachable(grid, start, blocked):
    height, width = len(grid), len(grid[0])
    seen = {start}
    queue = deque([start])
    while queue:
        r, c = queue.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if (
                0 <= nr < height
                and 0 <= nc < width
                and (nr, nc) not in seen
                and grid[nr][nc] not in blocked
            ):
                seen.add((nr, nc))
                queue.append((nr, nc))
    return seen


class TestT1Mealy(unittest.TestCase):
    def test_deterministic_generation(self):
        a = MealyFamily(master_seed=42).generate(6, 3)
        b = MealyFamily(master_seed=42).generate(6, 3)
        self.assertEqual(a.hidden.to_dict(), b.hidden.to_dict())
        self.assertEqual(a.test_inputs, b.test_inputs)

    def test_machine_is_minimal(self):
        rng = rng_for(1, "test")
        machine = generate_machine(rng, 8, 3, 3)
        self.assertTrue(_is_minimal(machine))

    def test_equivalence_and_counterexample(self):
        episode = MealyFamily(master_seed=3).generate(5, 0)
        hidden = episode.hidden
        self.assertTrue(check_equivalence(hidden, hidden)[0])
        # mutate one output
        bad_transitions = [row[:] for row in hidden.transitions]
        bad_outputs = [row[:] for row in hidden.outputs]
        bad_outputs[0][0] = (bad_outputs[0][0] + 1) % hidden.n_outputs
        bad = type(hidden)(bad_transitions, bad_outputs, hidden.n_inputs, hidden.n_outputs)
        equivalent, counterexample = check_equivalence(hidden, bad)
        self.assertFalse(equivalent)
        self.assertIsNotNone(counterexample)
        self.assertNotEqual(hidden.predict(counterexample), bad.predict(counterexample))

    def test_oracle_scores_one(self):
        episode = MealyFamily(master_seed=5).generate(4, 0)
        result = run_episode(PerfectT1Agent(episode.hidden), episode)
        self.assertEqual(result.score, 1.0)
        self.assertTrue(result.success)


class TestT2CSP(unittest.TestCase):
    def test_planted_solution_satisfies_all(self):
        episode = CSPFamily(master_seed=9).generate(12, 0)
        result = run_episode(PerfectT2Agent(episode.planted), episode)
        self.assertEqual(result.score, 1.0)
        self.assertTrue(result.success)
        self.assertEqual(result.details["violated"], [])

    def test_random_agent_usually_fails(self):
        episode = CSPFamily(master_seed=9).generate(12, 0)
        result = run_episode(RandomAgent(seed=1), episode)
        self.assertLess(result.score, 1.0)

    def test_deterministic_generation(self):
        a = CSPFamily(master_seed=11).generate(8, 2)
        b = CSPFamily(master_seed=11).generate(8, 2)
        self.assertEqual(a.constraints, b.constraints)
        self.assertEqual(a.planted, b.planted)


class TestT3Foraging(unittest.TestCase):
    def test_generation_deterministic_and_score_bounded(self):
        a = ForagingFamily(master_seed=4).generate(6, 0)
        b = ForagingFamily(master_seed=4).generate(6, 0)
        self.assertEqual(a.grid, b.grid)
        self.assertEqual(a.effect_of_code, b.effect_of_code)
        self.assertEqual(a.sentry_paths, b.sentry_paths)
        self.assertEqual(a.start, b.start)
        self.assertEqual(a.spec, b.spec)
        result = run_episode(RandomAgent(seed=2), a)
        self.assertGreaterEqual(result.score, 0.0)
        self.assertLessEqual(result.score, 1.0)

    def test_world_exposes_open_agency_mechanics(self):
        episode = ForagingFamily(master_seed=7).generate(8, 2)
        cells = [cell for row in episode.grid for cell in row]
        self.assertEqual(episode.family, "open-agency-sandbox")
        self.assertEqual(episode.spec["family"], "open-agency-sandbox")
        self.assertEqual(episode.spec["level"], 8)
        self.assertEqual(len(set(episode.effect_of_code.values())), len(EFFECTS))
        self.assertEqual(set(episode.effect_of_code.values()), set(EFFECTS))
        self.assertEqual(cells.count("key"), 2)
        self.assertEqual(cells.count("door"), 1)
        self.assertEqual(cells.count("vault"), 1)
        self.assertGreaterEqual(cells.count("food"), 3)
        self.assertEqual(episode.total_food, cells.count("food"))
        self.assertEqual(episode.vault_target, 1)
        self.assertGreaterEqual(episode.spec["n_sentries"], 1)
        self.assertEqual(episode.spec["n_sentries"], len(episode.sentry_paths))
        for path in episode.sentry_paths:
            self.assertGreaterEqual(len(path), 3)
            self.assertTrue(
                all(episode.initial_grid[r][c] == "empty" for r, c in path)
            )

    def test_generated_worlds_are_solvable_by_construction(self):
        for level in (4, 8, 12):
            for seed in range(4):
                episode = ForagingFamily(master_seed=seed).generate(level, seed)
                grid = episode.initial_grid
                start = episode.start
                required = [
                    (r, c)
                    for r, row in enumerate(grid)
                    for c, effect in enumerate(row)
                    if effect in {"food", "key", "door", "vault"}
                ]
                # Every required object is reachable without using a portal.
                reachable = _reachable(grid, start, {"wall", "portal"})
                for cell in required:
                    self.assertIn(cell, reachable, (level, seed, cell))
                # Keys and start are outside the locked room; vault is inside.
                outside = _reachable(grid, start, {"wall", "portal", "door"})
                self.assertIn(start, outside)
                for cell in required:
                    effect = grid[cell[0]][cell[1]]
                    if effect == "key":
                        self.assertIn(cell, outside, (level, seed, cell))
                    elif effect == "vault":
                        self.assertNotIn(cell, outside, (level, seed, cell))
                # Portal teleports never strand the agent inside the vault room.
                self.assertTrue(episode._portal_destinations)
                for cell in episode._portal_destinations:
                    self.assertIn(cell, outside, (level, seed, cell))
                    self.assertEqual(grid[cell[0]][cell[1]], "empty")

    def test_map_aware_reference_clears_sandbox(self):
        for level, seed in ((6, 0), (10, 7), (16, 3)):
            episode = ForagingFamily(master_seed=seed).generate(level, 0)
            result = run_episode(
                MapAwareForagingAgent(
                    [row[:] for row in episode.grid],
                    episode.start_energy,
                    sentry_paths=episode.sentry_paths,
                ),
                episode,
            )
            self.assertTrue(result.success, (level, seed, result.details))
            self.assertGreaterEqual(result.score, T3_SUCCESS_SCORE)
            self.assertEqual(result.details["collected_food"], episode.total_food)
            self.assertEqual(result.details["collected_vaults"], episode.vault_target)
            self.assertEqual(result.details["finish_reason"], "objectives")

    def test_random_agent_is_not_saturated(self):
        for level in (6, 10):
            episode = ForagingFamily(master_seed=4).generate(level, 0)
            result = run_episode(RandomAgent(seed=3), episode)
            self.assertFalse(result.success)
            self.assertLess(result.score, T3_SUCCESS_SCORE)

    def test_success_is_consistent_with_score_threshold(self):
        for level, seed in ((4, 0), (8, 3), (16, 2)):
            episode = ForagingFamily(master_seed=seed).generate(level, 0)
            result = run_episode(RandomAgent(seed=seed + 11), episode)
            self.assertEqual(result.success, result.score >= T3_SUCCESS_SCORE - 1e-9)
            if result.details["collected_vaults"] == 0:
                self.assertLessEqual(result.score, 0.70 + 1e-9)

    def test_map_aware_baseline_beats_or_matches_random(self):
        episode = ForagingFamily(master_seed=4).generate(8, 1)
        grid_copy = [row[:] for row in episode.grid]
        strategic = run_episode(
            MapAwareForagingAgent(
                grid_copy,
                episode.start_energy,
                sentry_paths=episode.sentry_paths,
            ),
            episode,
        )
        random_episode = ForagingFamily(master_seed=4).generate(8, 1)
        baseline = run_episode(RandomAgent(seed=3), random_episode)
        self.assertTrue(strategic.success)
        self.assertFalse(baseline.success)
        self.assertGreater(strategic.score, baseline.score)


class TestMetaAndScoring(unittest.TestCase):
    def test_meta_aggregation_on_random_agent(self):
        families = [MealyFamily(master_seed=0), CSPFamily(master_seed=0)]
        report = evaluate(RandomAgent(seed=0), families, levels=[4], seeds_per_level=1, meta=True)
        self.assertIsNotNone(report.meta["brier"])
        self.assertIn("self_model_score", report.meta)
        self.assertGreaterEqual(report.meta["self_model_score"], 0.0)
        self.assertLessEqual(report.meta["self_model_score"], 1.0)
        self.assertEqual(len(report.results), 2)

    def test_bootstrap_and_gate(self):
        lo, hi = bootstrap_ci([0.1, 0.5, 0.9], n_boot=200)
        self.assertLessEqual(lo, hi)
        families = [MealyFamily(master_seed=0), CSPFamily(master_seed=0), ForagingFamily(master_seed=0)]
        report = evaluate(RandomAgent(seed=0), families, levels=[4], seeds_per_level=1, meta=True)
        status = gate_status(
            report,
            {"frontiers": {"T1": 4}, "tier_scores": {"T1": 1.0}, "self_model": 0.99},
        )
        self.assertIn("passed", status)
        self.assertGreaterEqual(overall_score(report), 0.0)


class TestT5Memory(unittest.TestCase):
    def test_deterministic_generation(self):
        a = MemoryFamily(master_seed=21).generate(4, 0)
        b = MemoryFamily(master_seed=21).generate(4, 0)
        self.assertEqual(a.sequence, b.sequence)
        self.assertEqual(a.op, b.op)
        self.assertEqual(a.truth(), b.truth())

    def test_oracle_scores_one(self):
        episode = MemoryFamily(master_seed=21).generate(4, 0)
        result = run_episode(PerfectT5Agent(episode), episode)
        self.assertEqual(result.score, 1.0)
        self.assertTrue(result.success)

    def test_random_agent_fails(self):
        episode = MemoryFamily(master_seed=21).generate(4, 0)
        result = run_episode(RandomAgent(seed=4), episode)
        self.assertLess(result.score, 1.0)


class TestSubmissionAndSelfcheck(unittest.TestCase):
    def test_build_and_validate_submission(self):
        t1 = MealyFamily(master_seed=3).generate(4, 0)
        t2 = CSPFamily(master_seed=3).generate(8, 0)
        t5 = MemoryFamily(master_seed=3).generate(4, 0)
        results = [
            run_episode(PerfectT1Agent(t1.hidden), t1),
            run_episode(PerfectT2Agent(t2.planted), t2),
            run_episode(PerfectT5Agent(t5), t5),
        ]
        from tabula.types import Report

        payload = build_submission(Report(results=results), agent_name="test", include_artifacts=True)
        verdict = validate_submission(payload)
        self.assertTrue(verdict["valid"], verdict["errors"])
        payload["results"][0]["score"] = 0.1
        self.assertFalse(validate_submission(payload)["valid"])

    def test_t3_success_threshold_consistency(self):
        from tabula.types import InstanceResult, Report

        def payload(score: float, success: bool) -> dict:
            row = InstanceResult(
                task_id="T3-8-0",
                tier="T3",
                family="open-agency-sandbox",
                level=8,
                score=score,
                success=success,
                confidence=0.9,
            )
            return build_submission(Report(results=[row]), agent_name="threshold-test")

        self.assertTrue(validate_submission(payload(0.85, True))["valid"])
        self.assertTrue(validate_submission(payload(0.70, False))["valid"])
        self.assertFalse(validate_submission(payload(0.70, True))["valid"])
        self.assertFalse(validate_submission(payload(0.85, False))["valid"])

    def test_selfcheck_passes(self):
        result = run_selfcheck(seed=0)
        self.assertTrue(result["ok"], result["checks"])


def _load_competition_generator():
    root = Path(__file__).resolve().parents[1]
    path = root / "kaggle" / "competition" / "generate_competition.py"
    spec = importlib.util.spec_from_file_location("tabula_competition_generator", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader)


class TestCompetitionGenerator(unittest.TestCase):
    def test_generator_outputs_and_split(self):
        generator = _load_competition_generator()
        with tempfile.TemporaryDirectory() as tmp:
            summary = generator.generate_competition("unit-test-seed-0", tmp)
            self.assertEqual(
                summary,
                {
                    "train_machines": 20,
                    "train_rows": 120,
                    "test_machines": 48,
                    "test_rows": 288,
                    "public_rows": 144,
                    "private_rows": 144,
                },
            )
            root = Path(tmp)
            train_rows = _read_csv(root / "train.csv")
            test_rows = _read_csv(root / "test.csv")
            sample_rows = _read_csv(root / "sample_submission.csv")
            solution_rows = _read_csv(root / "solution.csv")

            self.assertEqual(len(train_rows), 120)
            self.assertEqual(len(test_rows), 288)
            self.assertEqual(len(sample_rows), 288)
            self.assertEqual(len(solution_rows), 288)
            self.assertEqual(
                list(train_rows[0]),
                [
                    "id",
                    "machine_id",
                    "n_states",
                    "n_inputs",
                    "n_outputs",
                    "observed_traces",
                    "query",
                    "target",
                ],
            )
            self.assertNotIn("target", test_rows[0])
            self.assertEqual([r["id"] for r in sample_rows], [r["id"] for r in test_rows])
            self.assertEqual([r["id"] for r in solution_rows], [r["id"] for r in test_rows])
            self.assertEqual(Counter(r["Usage"] for r in solution_rows), {"Public": 144, "Private": 144})

            solution = {r["id"]: r for r in solution_rows}
            sample = {r["id"]: r for r in sample_rows}
            by_machine = {}
            for row in test_rows:
                by_machine.setdefault(row["machine_id"], []).append(row)
            self.assertEqual(len(by_machine), 48)
            for n_states in range(3, 9):
                self.assertEqual(
                    sum(1 for rows in by_machine.values() if int(rows[0]["n_states"]) == n_states),
                    8,
                )
            for rows in by_machine.values():
                self.assertEqual(len(rows), 6)
                n_states = int(rows[0]["n_states"])
                traces = json.loads(rows[0]["observed_traces"])
                self.assertTrue(traces)
                prefixes = set()
                keys = []
                for text, out in traces:
                    self.assertEqual(len(text), len(out))
                    self.assertTrue(text and set(text) <= {"0", "1"})
                    self.assertTrue(set(out) <= {"0", "1"})
                    keys.append((len(text), text))
                    for index in range(1, len(text) + 1):
                        prefixes.add(text[:index])
                self.assertEqual(keys, sorted(keys))
                usages = {solution[row["id"]]["Usage"] for row in rows}
                self.assertEqual(len(usages), 1)
                for row in rows:
                    query = row["query"]
                    self.assertEqual(len(query), max(8, 2 * n_states))
                    self.assertNotIn(query, prefixes)
                    self.assertTrue(set(query) <= {"0", "1"})
                    self.assertEqual(
                        sample[row["id"]]["target"], "0" * len(query)
                    )
            for row in train_rows:
                self.assertEqual(len(row["target"]), len(row["query"]))
                self.assertTrue(set(row["target"]) <= {"0", "1"})

    def test_generator_is_deterministic(self):
        generator = _load_competition_generator()
        names = ("train.csv", "test.csv", "sample_submission.csv", "solution.csv")
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            generator.generate_competition("unit-test-seed-0", first)
            generator.generate_competition("unit-test-seed-0", second)
            for name in names:
                self.assertEqual(
                    (Path(first) / name).read_bytes(),
                    (Path(second) / name).read_bytes(),
                )


if __name__ == "__main__":
    unittest.main()
