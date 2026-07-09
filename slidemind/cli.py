"""Command-line interface for SlideMind Arena."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import load_puzzle, load_puzzles, puzzle_from_dict
from .harness import check_puzzle_set, evaluate_raw, export_results
from .prompt import format_prompt
from .solver import solve_optimal
from .scorer import score_submission


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def cmd_solve(args: argparse.Namespace) -> int:
    puzzle = load_puzzle(args.puzzle)
    result = solve_optimal(puzzle, max_depth=args.max_depth)
    print(json.dumps(result, indent=2))
    return 0 if result.get("solvable") else 1


def cmd_validate(args: argparse.Namespace) -> int:
    puzzle = load_puzzle(args.puzzle)
    raw = Path(args.answer).read_text(encoding="utf-8") if args.answer else sys.stdin.read()
    result = score_submission(puzzle, raw, apply_optional_penalties=not args.no_penalties)
    # Compact view for CLI
    compact = {k: result[k] for k in result if k != "trace"}
    if args.trace:
        compact["trace"] = result["trace"]
    print(json.dumps(compact, indent=2))
    return 0 if result.get("solved") else 1


def cmd_prompt(args: argparse.Namespace) -> int:
    puzzle = load_puzzle(args.puzzle)
    print(format_prompt(puzzle))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    reports = check_puzzle_set(args.puzzles)
    failed = [r for r in reports if not r["ok"]]
    print(json.dumps({"checked": len(reports), "failed": len(failed), "reports": reports}, indent=2))
    return 1 if failed else 0


def cmd_list(args: argparse.Namespace) -> int:
    puzzles = load_puzzles(args.puzzles)
    rows = [
        {
            "id": p.id,
            "size": f"{p.width}x{p.height}",
            "robots": len(p.robots),
            "optimalMoves": p.optimal_moves,
            "difficulty": p.difficulty,
        }
        for p in puzzles
    ]
    print(json.dumps(rows, indent=2))
    return 0


def cmd_score_batch(args: argparse.Namespace) -> int:
    """Score a JSON file mapping puzzleId -> raw answer string (or path to answers dir)."""
    puzzles = load_puzzles(args.puzzles)
    answers_path = Path(args.answers)
    answers: dict = {}
    if answers_path.is_file():
        answers = json.loads(answers_path.read_text(encoding="utf-8"))
    elif answers_path.is_dir():
        for f in answers_path.glob("*.json"):
            answers[f.stem] = f.read_text(encoding="utf-8")
        for f in answers_path.glob("*.txt"):
            answers[f.stem] = f.read_text(encoding="utf-8")
    else:
        print(f"answers path not found: {answers_path}", file=sys.stderr)
        return 1

    results = []
    for p in puzzles:
        raw = answers.get(p.id, "")
        results.append(evaluate_raw(p, raw))

    payload = export_results(results, out_json=args.out_json, out_csv=args.out_csv)
    print(json.dumps(payload["summary"], indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="slidemind",
        description="SlideMind Arena benchmark tools",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_solve = sub.add_parser("solve", help="Run optimal BFS solver on a puzzle")
    p_solve.add_argument("puzzle", type=Path, help="Path to puzzle JSON")
    p_solve.add_argument("--max-depth", type=int, default=None)
    p_solve.set_defaults(func=cmd_solve)

    p_val = sub.add_parser("validate", help="Validate and score a move sequence")
    p_val.add_argument("puzzle", type=Path, help="Path to puzzle JSON")
    p_val.add_argument(
        "answer",
        type=Path,
        nargs="?",
        default=None,
        help="Path to answer JSON (default: stdin)",
    )
    p_val.add_argument("--trace", action="store_true", help="Include move trace")
    p_val.add_argument("--no-penalties", action="store_true")
    p_val.set_defaults(func=cmd_validate)

    p_prompt = sub.add_parser("prompt", help="Print the benchmark prompt for a puzzle")
    p_prompt.add_argument("puzzle", type=Path)
    p_prompt.set_defaults(func=cmd_prompt)

    p_check = sub.add_parser("check", help="Verify puzzle set optimalMoves via BFS")
    p_check.add_argument(
        "puzzles",
        type=Path,
        nargs="?",
        default=_repo_root() / "puzzles",
    )
    p_check.set_defaults(func=cmd_check)

    p_list = sub.add_parser("list", help="List puzzles in a directory")
    p_list.add_argument(
        "puzzles",
        type=Path,
        nargs="?",
        default=_repo_root() / "puzzles",
    )
    p_list.set_defaults(func=cmd_list)

    p_batch = sub.add_parser("score-batch", help="Score many answers against a puzzle set")
    p_batch.add_argument(
        "--puzzles",
        type=Path,
        default=_repo_root() / "puzzles",
    )
    p_batch.add_argument(
        "--answers",
        type=Path,
        required=True,
        help="JSON map of id->raw text, or directory of answer files",
    )
    p_batch.add_argument("--out-json", type=Path, default=None)
    p_batch.add_argument("--out-csv", type=Path, default=None)
    p_batch.set_defaults(func=cmd_score_batch)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
