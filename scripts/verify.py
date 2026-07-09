#!/usr/bin/env python3
"""
Verification script for SlideMind Arena.

Runs unit tests, checks sample puzzles against the BFS solver,
and validates that optimal solutions score 100.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from slidemind.engine import load_puzzles  # noqa: E402
from slidemind.scorer import score_submission  # noqa: E402
from slidemind.solver import solve_optimal, verify_optimal_moves  # noqa: E402


def run_unit_tests() -> bool:
    print("=== Unit tests ===")
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return result.wasSuccessful()


def verify_puzzles() -> bool:
    print("\n=== Puzzle set verification ===")
    puzzles_dir = ROOT / "puzzles"
    if not puzzles_dir.exists() or not list(puzzles_dir.rglob("*.json")):
        print("ERROR: no puzzles found under puzzles/")
        return False

    puzzles = load_puzzles(puzzles_dir)
    print(f"Loaded {len(puzzles)} puzzles")
    ok_all = True
    for p in puzzles:
        ok, computed, message = verify_optimal_moves(p)
        status = "OK" if ok else "FAIL"
        print(f"  [{status}] {p.id}: published={p.optimal_moves} computed={computed} ({message})")
        if not ok:
            ok_all = False
        else:
            # Optimal solution from BFS must score 100 (no optional penalties path)
            sol = solve_optimal(p, max_depth=p.optimal_moves)
            raw = json.dumps(sol["solution"])
            scored = score_submission(p, raw, apply_optional_penalties=False)
            if not (scored["solved"] and scored["isOptimal"] and scored["score"] == 100):
                print(f"  FAIL score check for {p.id}: {scored}")
                ok_all = False
    return ok_all


def smoke_cli() -> bool:
    print("\n=== CLI smoke ===")
    puzzles = list((ROOT / "puzzles").rglob("*.json"))
    if not puzzles:
        print("skip CLI (no puzzles)")
        return False
    puzzle = puzzles[0]
    cmds = [
        [sys.executable, "-m", "slidemind", "list", str(ROOT / "puzzles")],
        [sys.executable, "-m", "slidemind", "solve", str(puzzle)],
        [sys.executable, "-m", "slidemind", "check", str(ROOT / "puzzles")],
    ]
    for cmd in cmds:
        print(" ", " ".join(cmd))
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stdout)
            print(proc.stderr)
            print("FAIL")
            return False
    print("CLI OK")
    return True


def main() -> int:
    tests_ok = run_unit_tests()
    puzzles_ok = verify_puzzles()
    cli_ok = smoke_cli()
    print("\n=== Summary ===")
    print(f"  unit tests: {'PASS' if tests_ok else 'FAIL'}")
    print(f"  puzzles:    {'PASS' if puzzles_ok else 'FAIL'}")
    print(f"  cli smoke:  {'PASS' if cli_ok else 'FAIL'}")
    return 0 if (tests_ok and puzzles_ok and cli_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
