"""Optimal BFS solver for SlideMind puzzles."""

from __future__ import annotations

from collections import deque
from typing import Dict, List, Optional, Sequence, Tuple

from .engine import DIRECTIONS, Move, Position, Puzzle, ValidationError, simulate_move


def solve_optimal(
    puzzle: Puzzle,
    max_depth: Optional[int] = None,
) -> Dict:
    """
    Breadth-first search for a minimum-length solution.

    Returns:
        {
          "optimalMoves": int | None,
          "solution": list[Move dict] | None,
          "statesExplored": int,
          "solvable": bool,
        }
    """
    start = puzzle.robot_positions()
    if puzzle.is_solved(start):
        return {
            "optimalMoves": 0,
            "solution": [],
            "statesExplored": 1,
            "solvable": True,
        }

    robot_ids: Sequence[str] = tuple(sorted(start.keys()))
    start_key = puzzle.state_key(start)

    queue: deque[Tuple[Dict[str, Position], List[Move]]] = deque()
    queue.append((start, []))
    visited = {start_key}
    explored = 0

    while queue:
        positions, path = queue.popleft()
        explored += 1

        if max_depth is not None and len(path) >= max_depth:
            continue

        for rid in robot_ids:
            for direction in DIRECTIONS:
                move = Move(robot=rid, dir=direction)
                try:
                    next_pos = simulate_move(puzzle, positions, move)
                except ValidationError:
                    continue

                key = puzzle.state_key(next_pos)
                if key in visited:
                    continue
                visited.add(key)
                next_path = path + [move]

                if puzzle.is_solved(next_pos):
                    return {
                        "optimalMoves": len(next_path),
                        "solution": [m.to_dict() for m in next_path],
                        "statesExplored": explored + 1,
                        "solvable": True,
                    }

                queue.append((next_pos, next_path))

    return {
        "optimalMoves": None,
        "solution": None,
        "statesExplored": explored,
        "solvable": False,
    }


def verify_optimal_moves(puzzle: Puzzle) -> Tuple[bool, Optional[int], Optional[str]]:
    """
    Verify puzzle.optimal_moves against BFS.
    Returns (ok, computed_optimal, message).
    """
    # If a published depth exists, BFS only needs to search through that depth:
    # a shorter solution would be found first, an exact-depth solution confirms
    # the value, and no solution within that bound means the published value is
    # wrong. This keeps hard/expert verification practical.
    result = solve_optimal(puzzle, max_depth=puzzle.optimal_moves)
    computed = result["optimalMoves"]
    if not result["solvable"]:
        return False, None, "puzzle is unsolvable"
    if puzzle.optimal_moves is None:
        return True, computed, "no published optimalMoves; computed value available"
    if puzzle.optimal_moves != computed:
        return (
            False,
            computed,
            f"optimalMoves mismatch: published={puzzle.optimal_moves} computed={computed}",
        )
    return True, computed, "ok"
