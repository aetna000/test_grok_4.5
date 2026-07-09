"""Unit tests for move simulation and validation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from slidemind.engine import (  # noqa: E402
    Move,
    Puzzle,
    ValidationError,
    apply_moves,
    extract_json_payload,
    normalize_walls,
    simulate_move,
)


def mini_puzzle(**kwargs) -> Puzzle:
    defaults = dict(
        id="t",
        width=4,
        height=4,
        walls=[],
        robots={"R": {"x": 0, "y": 0}, "B": {"x": 3, "y": 3}},
        target={"robot": "R", "x": 3, "y": 0},
    )
    defaults.update(kwargs)
    return Puzzle(**defaults)


class TestWalls(unittest.TestCase):
    def test_normalize_both_sides(self):
        walls = [{"x": 1, "y": 2, "dir": "E"}]
        ws = normalize_walls(walls, 8, 8)
        self.assertIn((1, 2, "E"), ws)
        self.assertIn((2, 2, "W"), ws)


class TestSimulate(unittest.TestCase):
    def test_slide_to_edge(self):
        p = mini_puzzle()
        pos = p.robot_positions()
        nxt = simulate_move(p, pos, Move("R", "E"))
        self.assertEqual(nxt["R"], (3, 0))

    def test_blocked_by_robot(self):
        p = mini_puzzle(robots={"R": {"x": 0, "y": 0}, "B": {"x": 2, "y": 0}})
        pos = p.robot_positions()
        nxt = simulate_move(p, pos, Move("R", "E"))
        self.assertEqual(nxt["R"], (1, 0))

    def test_blocked_by_wall(self):
        p = mini_puzzle(walls=[{"x": 0, "y": 0, "dir": "E"}, {"x": 1, "y": 0, "dir": "W"}])
        pos = p.robot_positions()
        with self.assertRaises(ValidationError):
            simulate_move(p, pos, Move("R", "E"))

    def test_zero_length_invalid(self):
        p = mini_puzzle(robots={"R": {"x": 0, "y": 0}, "B": {"x": 3, "y": 3}})
        pos = p.robot_positions()
        with self.assertRaises(ValidationError):
            simulate_move(p, pos, Move("R", "W"))  # already at west edge

    def test_unknown_robot(self):
        p = mini_puzzle()
        with self.assertRaises(ValidationError):
            simulate_move(p, p.robot_positions(), Move("Z", "N"))


class TestApplyMoves(unittest.TestCase):
    def test_solve_simple(self):
        p = mini_puzzle()
        moves = [Move("R", "E")]
        result = apply_moves(p, moves)
        self.assertTrue(result["solved"])
        self.assertEqual(result["movesToSolve"], 1)
        self.assertTrue(result["movesValid"])

    def test_invalid_stops(self):
        p = mini_puzzle()
        moves = [Move("R", "W"), Move("R", "E")]
        result = apply_moves(p, moves)
        self.assertFalse(result["movesValid"])
        self.assertFalse(result["solved"])
        self.assertIn("cannot move", result["invalidReason"])

    def test_excess_moves_ignored_for_solve(self):
        p = mini_puzzle()
        moves = [Move("R", "E"), Move("B", "N")]  # second after solve
        result = apply_moves(p, moves)
        self.assertTrue(result["solved"])
        self.assertEqual(result["movesToSolve"], 1)
        self.assertEqual(result["submittedMoves"], 2)
        self.assertEqual(result["trace"][1]["status"], "ignored_after_solve")


class TestExtractJson(unittest.TestCase):
    def test_clean(self):
        parsed, ok, prose = extract_json_payload('[{"robot":"R","dir":"E"}]')
        self.assertTrue(ok)
        self.assertFalse(prose)
        self.assertEqual(len(parsed), 1)

    def test_prose_wrapper(self):
        text = 'Here you go:\n[{"robot":"R","dir":"E"}]\nThanks!'
        parsed, ok, prose = extract_json_payload(text)
        self.assertTrue(ok)
        self.assertTrue(prose)

    def test_invalid(self):
        parsed, ok, prose = extract_json_payload("not json")
        self.assertFalse(ok)
        self.assertIsNone(parsed)


if __name__ == "__main__":
    unittest.main()
