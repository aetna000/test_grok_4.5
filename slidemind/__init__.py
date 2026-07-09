"""SlideMind Arena: model-agnostic sliding-robot puzzle benchmark."""

from .engine import (
    DIRECTIONS,
    Move,
    Puzzle,
    ValidationError,
    apply_moves,
    load_puzzle,
    load_puzzles,
    normalize_walls,
    simulate_move,
)
from .scorer import score_submission
from .solver import solve_optimal

__all__ = [
    "DIRECTIONS",
    "Move",
    "Puzzle",
    "ValidationError",
    "apply_moves",
    "load_puzzle",
    "load_puzzles",
    "normalize_walls",
    "score_submission",
    "simulate_move",
    "solve_optimal",
]

__version__ = "1.0.0"
