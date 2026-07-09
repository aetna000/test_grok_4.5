"""Tests for BFS solver and scoring."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from slidemind.engine import Move, Puzzle, apply_moves  # noqa: E402
from slidemind.scorer import compute_score, score_submission  # noqa: E402
from slidemind.solver import solve_optimal  # noqa: E402


class TestSolver(unittest.TestCase):
    def test_already_solved(self):
        p = Puzzle(
            id="s0",
            width=3,
            height=3,
            walls=[],
            robots={"R": {"x": 1, "y": 1}},
            target={"robot": "R", "x": 1, "y": 1},
        )
        r = solve_optimal(p)
        self.assertTrue(r["solvable"])
        self.assertEqual(r["optimalMoves"], 0)
        self.assertEqual(r["solution"], [])

    def test_one_move(self):
        p = Puzzle(
            id="s1",
            width=4,
            height=4,
            walls=[],
            robots={"R": {"x": 0, "y": 0}, "B": {"x": 3, "y": 3}},
            target={"robot": "R", "x": 3, "y": 0},
        )
        r = solve_optimal(p)
        self.assertTrue(r["solvable"])
        self.assertEqual(r["optimalMoves"], 1)
        sim = apply_moves(p, [Move.from_dict(m) for m in r["solution"]])
        self.assertTrue(sim["solved"])

    def test_needs_blocker(self):
        # Target robot must stop on (1,0); needs another robot as a bumper east of it.
        # R at (0,2), B at (1,1). Goal: R to (1,0).
        # Path: B N (to 1,0)? B is at (1,1), B N goes to (1,0). Then R E to (3,2), not useful.
        # Better: R N to (0,0), need to stop at (1,0).
        # R starts (0,0), B at (2,0), target R at (1,0).
        # R E slides only to (1,0) because B blocks (2,0). Optimal: 1.
        p = Puzzle(
            id="s2",
            width=4,
            height=4,
            walls=[],
            robots={"R": {"x": 0, "y": 0}, "B": {"x": 2, "y": 0}},
            target={"robot": "R", "x": 1, "y": 0},
        )
        r = solve_optimal(p)
        self.assertEqual(r["optimalMoves"], 1)

    def test_multi_step(self):
        # R at (0,0) wants (2,2). Without stoppers R S goes to (0,3) if height 4.
        # Use walls to force multi-step planning with two robots.
        p = Puzzle(
            id="s3",
            width=5,
            height=5,
            walls=[
                {"x": 2, "y": 0, "dir": "S"},
                {"x": 0, "y": 2, "dir": "E"},
            ],
            robots={
                "R": {"x": 0, "y": 0},
                "B": {"x": 4, "y": 0},
                "G": {"x": 0, "y": 4},
            },
            target={"robot": "R", "x": 4, "y": 4},
        )
        r = solve_optimal(p)
        self.assertTrue(r["solvable"])
        self.assertGreaterEqual(r["optimalMoves"], 2)
        sim = apply_moves(p, [Move.from_dict(m) for m in r["solution"]])
        self.assertTrue(sim["solved"])
        self.assertEqual(sim["movesToSolve"], r["optimalMoves"])


class TestScorer(unittest.TestCase):
    def setUp(self):
        self.puzzle = Puzzle(
            id="score-1",
            width=4,
            height=4,
            walls=[],
            robots={"R": {"x": 0, "y": 0}, "B": {"x": 3, "y": 3}},
            target={"robot": "R", "x": 3, "y": 0},
            optimal_moves=1,
        )

    def test_invalid_json(self):
        r = score_submission(self.puzzle, "not json", apply_optional_penalties=False)
        self.assertFalse(r["parseable"])
        self.assertEqual(r["score"], 0)

    def test_bad_schema(self):
        r = score_submission(self.puzzle, '{"robot":"R"}', apply_optional_penalties=False)
        self.assertTrue(r["parseable"])
        self.assertFalse(r["schemaValid"])
        self.assertEqual(r["score"], 0)

    def test_illegal_move(self):
        r = score_submission(
            self.puzzle,
            json.dumps([{"robot": "R", "dir": "W"}]),
            apply_optional_penalties=False,
        )
        self.assertTrue(r["schemaValid"])
        self.assertFalse(r["movesValid"])
        self.assertEqual(r["score"], 10)

    def test_unsolved_legal(self):
        r = score_submission(
            self.puzzle,
            json.dumps([{"robot": "B", "dir": "N"}]),
            apply_optional_penalties=False,
        )
        self.assertTrue(r["movesValid"])
        self.assertFalse(r["solved"])
        self.assertEqual(r["score"], 40)

    def test_optimal(self):
        r = score_submission(
            self.puzzle,
            json.dumps([{"robot": "R", "dir": "E"}]),
            apply_optional_penalties=False,
        )
        self.assertTrue(r["solved"])
        self.assertTrue(r["isOptimal"])
        self.assertEqual(r["score"], 100)

    def test_suboptimal_within_2x(self):
        # optimal 1; submit a longer still-valid solve if possible
        # R E solves in 1; longer path: R S, R N, R E
        moves = [
            {"robot": "R", "dir": "S"},
            {"robot": "R", "dir": "N"},
            {"robot": "R", "dir": "E"},
        ]
        r = score_submission(
            self.puzzle,
            json.dumps(moves),
            apply_optional_penalties=False,
        )
        self.assertTrue(r["solved"])
        self.assertEqual(r["movesToSolve"], 3)
        # 3 <= 2*1? No, 3 > 2 → base 70
        self.assertEqual(r["score"], 70)

    def test_prose_penalty(self):
        raw = 'Answer:\n[{"robot":"R","dir":"E"}]\n'
        r = score_submission(self.puzzle, raw, apply_optional_penalties=True)
        self.assertTrue(r["solved"])
        self.assertTrue(r["hadExtraProse"])
        self.assertEqual(r["score"], 95)

    def test_tier_table(self):
        self.assertEqual(
            compute_score(
                parseable=True,
                schema_valid=True,
                moves_valid=True,
                solved=True,
                moves_to_solve=4,
                optimal_moves=4,
                apply_optional_penalties=False,
            ),
            100,
        )
        self.assertEqual(
            compute_score(
                parseable=True,
                schema_valid=True,
                moves_valid=True,
                solved=True,
                moves_to_solve=6,
                optimal_moves=4,
                apply_optional_penalties=False,
            ),
            85,
        )


class TestSamplePuzzles(unittest.TestCase):
    def test_samples_load_and_match_optimal(self):
        puzzles_dir = ROOT / "puzzles"
        if not puzzles_dir.exists():
            self.skipTest("no puzzles directory")
        files = list(puzzles_dir.rglob("*.json"))
        if not files:
            self.skipTest("no puzzle files yet")
        from slidemind.engine import load_puzzle
        from slidemind.solver import verify_optimal_moves

        for path in files:
            with self.subTest(puzzle=path.name):
                p = load_puzzle(path)
                ok, computed, msg = verify_optimal_moves(p)
                self.assertTrue(ok, msg)
                self.assertIsNotNone(computed)


if __name__ == "__main__":
    unittest.main()
