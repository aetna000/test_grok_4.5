#!/usr/bin/env python3
"""Simple local web server for SlideMind Arena (stdlib only)."""

from __future__ import annotations

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from slidemind.engine import (  # noqa: E402
    Move,
    apply_moves,
    load_puzzle,
    load_puzzles,
    parse_moves,
    puzzle_from_dict,
    simulate_move,
)
from slidemind.prompt import format_prompt  # noqa: E402
from slidemind.scorer import score_submission  # noqa: E402
from slidemind.solver import solve_optimal  # noqa: E402

WEB_DIR = ROOT / "web"
PUZZLES_DIR = ROOT / "puzzles"
HOST = "127.0.0.1"
PORT = 8765


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: object) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(body)


def read_json(handler: BaseHTTPRequestHandler) -> object:
    length = int(handler.headers.get("Content-Length", "0"))
    raw = handler.rfile.read(length) if length else b"{}"
    return json.loads(raw.decode("utf-8"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            return json_response(self, 200, {"ok": True, "name": "SlideMind Arena"})

        if path == "/api/puzzles":
            puzzles = load_puzzles(PUZZLES_DIR)
            return json_response(
                self,
                200,
                [
                    {
                        "id": p.id,
                        "width": p.width,
                        "height": p.height,
                        "robots": len(p.robots),
                        "optimalMoves": p.optimal_moves,
                        "difficulty": p.difficulty,
                    }
                    for p in puzzles
                ],
            )

        if path.startswith("/api/puzzles/"):
            pid = path[len("/api/puzzles/") :]
            # Prevent path traversal
            matches = list(PUZZLES_DIR.rglob(f"{pid}.json"))
            if not matches:
                return json_response(self, 404, {"error": "puzzle not found"})
            puzzle = load_puzzle(matches[0])
            qs = parse_qs(parsed.query)
            include_optimal = qs.get("includeOptimal", ["0"])[0] == "1"
            data = puzzle.to_dict()
            if not include_optimal:
                data.pop("optimalMoves", None)
            return json_response(self, 200, data)

        if path.startswith("/api/prompt/"):
            pid = path[len("/api/prompt/") :]
            matches = list(PUZZLES_DIR.rglob(f"{pid}.json"))
            if not matches:
                return json_response(self, 404, {"error": "puzzle not found"})
            puzzle = load_puzzle(matches[0])
            return json_response(self, 200, {"prompt": format_prompt(puzzle)})

        # Static files
        rel = path.lstrip("/") or "index.html"
        if ".." in rel:
            self.send_error(400)
            return
        file_path = WEB_DIR / rel
        if not file_path.is_file():
            # SPA-style fallback
            file_path = WEB_DIR / "index.html"
        if not file_path.is_file():
            self.send_error(404)
            return
        content = file_path.read_bytes()
        ctype = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = read_json(self)
        except json.JSONDecodeError:
            return json_response(self, 400, {"error": "invalid JSON body"})

        if path == "/api/validate":
            return self._validate(body)
        if path == "/api/solve":
            return self._solve(body)
        if path == "/api/step":
            return self._step(body)
        if path == "/api/score":
            return self._score(body)

        json_response(self, 404, {"error": "not found"})

    def _load_from_body(self, body: dict):
        if "puzzle" in body:
            return puzzle_from_dict(body["puzzle"])
        if "puzzleId" in body:
            matches = list(PUZZLES_DIR.rglob(f"{body['puzzleId']}.json"))
            if not matches:
                raise FileNotFoundError(body["puzzleId"])
            return load_puzzle(matches[0])
        raise ValueError("provide puzzle or puzzleId")

    def _validate(self, body: dict) -> None:
        try:
            puzzle = self._load_from_body(body)
        except FileNotFoundError:
            return json_response(self, 404, {"error": "puzzle not found"})
        except Exception as exc:
            return json_response(self, 400, {"error": str(exc)})

        moves_raw = body.get("moves")
        moves, ok, err = parse_moves(moves_raw)
        if not ok:
            return json_response(
                self,
                200,
                {
                    "schemaValid": False,
                    "movesValid": False,
                    "solved": False,
                    "invalidReason": err,
                },
            )
        sim = apply_moves(puzzle, moves)
        return json_response(
            self,
            200,
            {
                "schemaValid": True,
                "movesValid": sim["movesValid"],
                "solved": sim["solved"],
                "movesToSolve": sim["movesToSolve"],
                "submittedMoves": sim["submittedMoves"],
                "invalidReason": sim["invalidReason"],
                "finalPositions": {
                    r: {"x": p[0], "y": p[1]} for r, p in sim["positions"].items()
                },
                "trace": sim["trace"],
            },
        )

    def _solve(self, body: dict) -> None:
        try:
            puzzle = self._load_from_body(body)
        except FileNotFoundError:
            return json_response(self, 404, {"error": "puzzle not found"})
        except Exception as exc:
            return json_response(self, 400, {"error": str(exc)})

        max_depth = body.get("maxDepth")
        result = solve_optimal(puzzle, max_depth=max_depth)
        return json_response(self, 200, result)

    def _step(self, body: dict) -> None:
        try:
            puzzle = self._load_from_body(body)
        except FileNotFoundError:
            return json_response(self, 404, {"error": "puzzle not found"})
        except Exception as exc:
            return json_response(self, 400, {"error": str(exc)})

        positions = body.get("positions")
        if not positions:
            pos_map = puzzle.robot_positions()
        else:
            pos_map = {r: (p["x"], p["y"]) for r, p in positions.items()}

        try:
            move = Move.from_dict(body.get("move", {}))
            new_pos = simulate_move(puzzle, pos_map, move)
        except Exception as exc:
            return json_response(self, 200, {"ok": False, "error": str(exc)})

        return json_response(
            self,
            200,
            {
                "ok": True,
                "positions": {r: {"x": p[0], "y": p[1]} for r, p in new_pos.items()},
                "solved": puzzle.is_solved(new_pos),
            },
        )

    def _score(self, body: dict) -> None:
        try:
            puzzle = self._load_from_body(body)
        except FileNotFoundError:
            return json_response(self, 404, {"error": "puzzle not found"})
        except Exception as exc:
            return json_response(self, 400, {"error": str(exc)})

        raw = body.get("rawOutput", "")
        if not raw and "moves" in body:
            raw = json.dumps(body["moves"])
        result = score_submission(
            puzzle,
            raw,
            time_to_answer_ms=body.get("timeToAnswerMs"),
            retry_count=int(body.get("retryCount") or 0),
        )
        # Drop huge trace unless requested
        if not body.get("includeTrace"):
            result = {k: v for k, v in result.items() if k != "trace"}
        return json_response(self, 200, result)


def main() -> int:
    if not WEB_DIR.is_dir():
        print(f"Missing web directory: {WEB_DIR}", file=sys.stderr)
        return 1
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"SlideMind Arena running at http://{HOST}:{PORT}")
    print(f"Puzzles: {PUZZLES_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
