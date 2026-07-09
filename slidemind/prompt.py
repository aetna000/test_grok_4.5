"""Benchmark prompt template (model-agnostic)."""

from __future__ import annotations

import json
from typing import Any, Mapping

from .engine import Puzzle

PROMPT_TEMPLATE = """Solve this sliding-robot puzzle.

Rules:
- The board uses zero-based coordinates.
- On each move, choose one robot and one direction.
- The chosen robot slides until blocked by the board edge, a wall, or another robot.
- The goal is to move the target robot to the target cell.
- Return only a JSON array of moves.
- Each move must be shaped as {"robot":"R","dir":"N"}.
- Use only directions N, S, E, W.

Puzzle:
{puzzle_json}
"""


def format_prompt(puzzle: Puzzle | Mapping[str, Any]) -> str:
    if isinstance(puzzle, Puzzle):
        data = puzzle.to_dict()
        # Do not leak optimalMoves to the solver under evaluation
        data.pop("optimalMoves", None)
        data.pop("difficulty", None)
        puzzle_json = json.dumps(data, indent=2)
    else:
        data = dict(puzzle)
        data.pop("optimalMoves", None)
        data.pop("difficulty", None)
        puzzle_json = json.dumps(data, indent=2)
    return PROMPT_TEMPLATE.format(puzzle_json=puzzle_json)
