# SlideMind Arena

## Repository purpose: Grok 4.5 project-generation test

This repository is an evaluation artifact from a test of **Grok 4.5** as a project generator. The goal was to see whether Grok could create a coherent, model-agnostic reasoning benchmark from scratch: specification, puzzle engine, optimal solver, scorer, CLI, local web UI, tests, and sample puzzle data.

Current judgment: Grok produced a promising first draft with a clean architecture and a working core engine, but the result should not be treated as a production-quality benchmark yet. The main weaknesses are puzzle-set quality, slow full verification on several generated boards, and a few scoring/validation edge cases.

See [review/grok-4.5-project-review.md](./review/grok-4.5-project-review.md) for the detailed assessment.

Model-agnostic reasoning benchmark based on a sliding-robot grid puzzle.

Any system that can read a puzzle prompt and return a JSON move list can be evaluated with the same deterministic validator, optimal BFS solver, and scoring rules. There are no model-specific APIs or vendor hooks.

See [SLIDEMIND_ARENA_SPEC.md](./SLIDEMIND_ARENA_SPEC.md) for the full specification.

## Features

- **Puzzle loading** from JSON files under `puzzles/`
- **Deterministic move simulation** (walls, board edges, robot collisions)
- **Optimal BFS solver** that computes and verifies `optimalMoves`
- **Scoring** (100-point scale) with optional prose/retry/gap penalties
- **Benchmark prompt template** (identical for every evaluated system)
- **Local web app** for interactive play, validation, and optimal solutions
- **CLI** for solve / validate / check / batch scoring

## Requirements

- Python 3.10+ (stdlib only; no third-party packages)

## Quick start

```bash
# From the repository root
python3 scripts/generate_puzzles.py   # create sample puzzles (if needed)
python3 scripts/verify.py             # run tests + verify puzzle set
python3 server.py                     # open http://127.0.0.1:8765
```

Note: at the time of this review, the full verification script can run for too long on some generated medium/hard puzzles. The focused engine, solver, and scorer unit tests pass quickly:

```bash
python3 -m unittest tests.test_engine tests.test_solver_scorer.TestSolver tests.test_solver_scorer.TestScorer
```

## CLI

```bash
# List puzzles
python3 -m slidemind list puzzles

# Print the model-agnostic benchmark prompt for a puzzle
python3 -m slidemind prompt puzzles/easy/easy-001.json

# Optimal BFS solution
python3 -m slidemind solve puzzles/easy/easy-001.json

# Validate / score an answer file (or pipe JSON on stdin)
python3 -m slidemind validate puzzles/easy/easy-001.json answer.json
echo '[{"robot":"R","dir":"E"}]' | python3 -m slidemind validate puzzles/easy/easy-001.json

# Verify published optimalMoves against the independent solver
python3 -m slidemind check puzzles

# Score a batch of answers (JSON map of puzzleId -> raw text, or a directory)
python3 -m slidemind score-batch --puzzles puzzles --answers answers.json \
  --out-json results.json --out-csv results.csv
```

## Puzzle format

```json
{
  "id": "puzzle-001",
  "width": 8,
  "height": 8,
  "walls": [{"x": 1, "y": 2, "dir": "E"}],
  "robots": {
    "R": {"x": 0, "y": 0},
    "B": {"x": 3, "y": 4}
  },
  "target": {"robot": "R", "x": 6, "y": 6},
  "optimalMoves": 4,
  "difficulty": "medium"
}
```

Coordinates are zero-based; `(0,0)` is top-left. Directions: `N` (up), `S` (down), `E` (right), `W` (left).

## Solver output format

Return **only** a JSON array:

```json
[
  {"robot": "B", "dir": "N"},
  {"robot": "R", "dir": "E"}
]
```

## Scoring (per puzzle)

| Points | Condition |
|-------:|-----------|
| 0 | Invalid JSON or schema |
| 10 | Valid schema, illegal moves |
| 40 | Legal moves, unsolved |
| 70 | Solved (any length) |
| 85 | Solved within 2× optimal |
| 100 | Solved optimally |

Optional penalties: −5 for prose around JSON, −2 per retry, −1 per move beyond optimal (cap 15).

The system score is the **mean** across puzzles.

## Layout

```
SLIDEMIND_ARENA_SPEC.md   # benchmark specification (source of truth)
review/                   # assessment of the Grok 4.5 generated project
slidemind/                # core library (engine, solver, scorer, harness, CLI)
puzzles/                  # sample puzzle JSON (easy/medium/hard/expert)
web/                      # local web UI
server.py                 # stdlib HTTP server + JSON API
scripts/generate_puzzles.py
scripts/verify.py
tests/
```

## Evaluating a model (model-agnostic harness)

1. For each puzzle, generate the prompt: `python3 -m slidemind prompt <puzzle.json>`
2. Send that prompt to any model / human / agent with the same rules and time limit
3. Capture the raw text response
4. Score with `validate` or `score-batch`
5. Export JSON/CSV results

The only evaluated artifact is the submitted move list.

## Web API (local)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/puzzles` | List puzzles |
| GET | `/api/puzzles/<id>` | Load puzzle JSON |
| GET | `/api/prompt/<id>` | Benchmark prompt text |
| POST | `/api/validate` | Simulate a move list |
| POST | `/api/solve` | Optimal BFS |
| POST | `/api/score` | Full score record |
| POST | `/api/step` | Single interactive move |

## License

Provided as a research / evaluation harness for this repository.
