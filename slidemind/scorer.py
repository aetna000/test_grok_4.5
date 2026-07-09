"""Scoring and evaluation metrics for SlideMind Arena."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .engine import Puzzle, apply_moves, extract_json_payload, parse_moves


def compute_score(
    *,
    parseable: bool,
    schema_valid: bool,
    moves_valid: bool,
    solved: bool,
    moves_to_solve: Optional[int],
    optimal_moves: Optional[int],
    had_extra_prose: bool = False,
    retry_count: int = 0,
    apply_optional_penalties: bool = True,
) -> int:
    """
    100-point scale per puzzle (spec Suggested Scoring).

    0   invalid JSON or invalid schema
    10  valid schema but illegal moves
    40  legal moves but unsolved
    70  solved with any valid move sequence
    85  solved within 2x optimal length
    100 solved optimally

    Optional penalties (when enabled):
    - 5 for extra prose around JSON
    - 2 per retry
    - 1 per move beyond optimal (capped at 15)
    """
    if not parseable or not schema_valid:
        return 0
    if not moves_valid:
        base = 10
    elif not solved:
        base = 40
    elif optimal_moves is not None and moves_to_solve is not None:
        if moves_to_solve == optimal_moves:
            base = 100
        elif moves_to_solve <= 2 * optimal_moves:
            base = 85
        else:
            base = 70
    else:
        # Solved but optimal length unknown
        base = 70

    if not apply_optional_penalties:
        return base

    score = base
    if (
        solved
        and optimal_moves is not None
        and moves_to_solve is not None
        and moves_to_solve > optimal_moves
    ):
        score -= min(15, moves_to_solve - optimal_moves)
    if had_extra_prose:
        score -= 5
    if retry_count > 0:
        score -= 2 * retry_count
    return max(0, score)


def score_submission(
    puzzle: Puzzle,
    raw_output: str,
    *,
    time_to_answer_ms: Optional[int] = None,
    retry_count: int = 0,
    apply_optional_penalties: bool = True,
) -> Dict[str, Any]:
    """
    Score a raw model (or human) submission against a puzzle.
    Returns a full result record per the spec.
    """
    parsed, parseable, had_extra_prose = extract_json_payload(raw_output)

    result: Dict[str, Any] = {
        "puzzleId": puzzle.id,
        "parseable": parseable,
        "schemaValid": False,
        "movesValid": False,
        "solved": False,
        "submittedMoves": 0,
        "movesToSolve": None,
        "optimalMoves": puzzle.optimal_moves,
        "optimalityGap": None,
        "isOptimal": False,
        "timeToAnswerMs": time_to_answer_ms,
        "retryCount": retry_count,
        "score": 0,
        "hadExtraProse": had_extra_prose,
        "invalidReason": None,
        "trace": [],
        "parsedMoves": None,
    }

    if not parseable:
        result["invalidReason"] = "output is not valid JSON"
        result["score"] = 0
        return result

    moves, schema_valid, schema_error = parse_moves(parsed)
    result["schemaValid"] = schema_valid
    if not schema_valid:
        result["invalidReason"] = schema_error
        result["score"] = 0
        return result

    result["parsedMoves"] = [m.to_dict() for m in moves]
    result["submittedMoves"] = len(moves)

    sim = apply_moves(puzzle, moves, stop_on_solve=True)
    result["movesValid"] = sim["movesValid"]
    result["solved"] = sim["solved"]
    result["movesToSolve"] = sim["movesToSolve"]
    result["trace"] = sim["trace"]
    result["invalidReason"] = sim["invalidReason"]

    if sim["solved"] and sim["movesToSolve"] is not None and puzzle.optimal_moves is not None:
        result["optimalityGap"] = sim["movesToSolve"] - puzzle.optimal_moves
        result["isOptimal"] = sim["movesToSolve"] == puzzle.optimal_moves

    result["score"] = compute_score(
        parseable=True,
        schema_valid=True,
        moves_valid=sim["movesValid"],
        solved=sim["solved"],
        moves_to_solve=sim["movesToSolve"],
        optimal_moves=puzzle.optimal_moves,
        had_extra_prose=had_extra_prose,
        retry_count=retry_count,
        apply_optional_penalties=apply_optional_penalties,
    )
    return result


def results_to_csv(results: List[Dict[str, Any]]) -> str:
    headers = [
        "puzzleId",
        "parseable",
        "schemaValid",
        "movesValid",
        "solved",
        "submittedMoves",
        "movesToSolve",
        "optimalMoves",
        "optimalityGap",
        "isOptimal",
        "timeToAnswerMs",
        "retryCount",
        "score",
    ]
    lines = [",".join(headers)]
    for r in results:
        row = []
        for h in headers:
            val = r.get(h)
            if val is None:
                row.append("")
            else:
                row.append(str(val))
        lines.append(",".join(row))
    return "\n".join(lines) + "\n"


def summarize_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not results:
        return {
            "puzzleCount": 0,
            "meanScore": 0.0,
            "solvedCount": 0,
            "optimalCount": 0,
            "parseableCount": 0,
        }
    n = len(results)
    return {
        "puzzleCount": n,
        "meanScore": round(sum(r["score"] for r in results) / n, 2),
        "solvedCount": sum(1 for r in results if r.get("solved")),
        "optimalCount": sum(1 for r in results if r.get("isOptimal")),
        "parseableCount": sum(1 for r in results if r.get("parseable")),
        "movesValidCount": sum(1 for r in results if r.get("movesValid")),
    }
