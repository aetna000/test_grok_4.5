"""Benchmark harness: load puzzles, score submissions, export results."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .engine import Puzzle, load_puzzle, load_puzzles
from .prompt import format_prompt
from .scorer import results_to_csv, score_submission, summarize_results
from .solver import solve_optimal, verify_optimal_moves


def evaluate_raw(
    puzzle: Puzzle,
    raw_output: str,
    *,
    time_to_answer_ms: Optional[int] = None,
    retry_count: int = 0,
) -> Dict[str, Any]:
    return score_submission(
        puzzle,
        raw_output,
        time_to_answer_ms=time_to_answer_ms,
        retry_count=retry_count,
    )


def evaluate_file(
    puzzle_path: Union[str, Path],
    answer_path: Union[str, Path],
) -> Dict[str, Any]:
    puzzle = load_puzzle(puzzle_path)
    raw = Path(answer_path).read_text(encoding="utf-8")
    return evaluate_raw(puzzle, raw)


def evaluate_directory(
    puzzles_dir: Union[str, Path],
    answers: Dict[str, str],
) -> List[Dict[str, Any]]:
    """
    Score a map of puzzle_id -> raw answer string against all puzzles in a directory.
    Missing answers score 0 (unparseable empty).
    """
    puzzles = load_puzzles(puzzles_dir)
    results = []
    for puzzle in puzzles:
        raw = answers.get(puzzle.id, "")
        results.append(evaluate_raw(puzzle, raw))
    return results


def export_results(
    results: List[Dict[str, Any]],
    out_json: Optional[Union[str, Path]] = None,
    out_csv: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    summary = summarize_results(results)
    payload = {"summary": summary, "results": results}
    if out_json:
        path = Path(out_json)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Strip heavy traces for compact export if needed; keep full by default
        with path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.write("\n")
    if out_csv:
        path = Path(out_csv)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(results_to_csv(results), encoding="utf-8")
    return payload


def annotate_optimal_moves(puzzle: Puzzle) -> Puzzle:
    """Set optimal_moves from the independent BFS solver."""
    result = solve_optimal(puzzle)
    if not result["solvable"]:
        raise ValueError(f"puzzle {puzzle.id} is unsolvable")
    puzzle.optimal_moves = result["optimalMoves"]
    return puzzle


def check_puzzle_set(puzzles_dir: Union[str, Path]) -> List[Dict[str, Any]]:
    """Verify every puzzle loads and optimalMoves matches BFS."""
    reports = []
    for puzzle in load_puzzles(puzzles_dir):
        ok, computed, message = verify_optimal_moves(puzzle)
        reports.append(
            {
                "id": puzzle.id,
                "ok": ok,
                "publishedOptimal": puzzle.optimal_moves,
                "computedOptimal": computed,
                "message": message,
            }
        )
    return reports
