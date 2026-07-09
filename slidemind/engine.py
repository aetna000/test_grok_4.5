"""Deterministic sliding-robot puzzle engine."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

DIRECTIONS = ("N", "S", "E", "W")
DIR_DELTA = {
    "N": (0, -1),
    "S": (0, 1),
    "E": (1, 0),
    "W": (-1, 0),
}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}

Position = Tuple[int, int]
WallKey = Tuple[int, int, str]  # cell x, y, direction of barrier


class ValidationError(Exception):
    """Raised when a move or puzzle is invalid."""

    def __init__(self, reason: str, move_index: Optional[int] = None):
        self.reason = reason
        self.move_index = move_index
        super().__init__(reason)


@dataclass(frozen=True)
class Move:
    robot: str
    dir: str

    def to_dict(self) -> Dict[str, str]:
        return {"robot": self.robot, "dir": self.dir}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Move":
        if not isinstance(data, Mapping):
            raise ValidationError("Move must be an object")
        if "robot" not in data or "dir" not in data:
            raise ValidationError("Move must have 'robot' and 'dir'")
        robot = data["robot"]
        direction = data["dir"]
        if not isinstance(robot, str) or not robot:
            raise ValidationError("Move 'robot' must be a non-empty string")
        if direction not in DIRECTIONS:
            raise ValidationError(f"Invalid direction '{direction}' (use N,S,E,W)")
        return cls(robot=robot, dir=direction)


@dataclass
class Puzzle:
    id: str
    width: int
    height: int
    walls: List[Dict[str, Any]]
    robots: Dict[str, Dict[str, int]]
    target: Dict[str, Any]
    optimal_moves: Optional[int] = None
    difficulty: Optional[str] = None
    # Normalized undirected wall set: (min_x, min_y, max_x, max_y) as edges
    wall_set: Set[WallKey] = field(default_factory=set, repr=False)

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1:
            raise ValidationError("width and height must be positive")
        if not self.robots:
            raise ValidationError("puzzle must have at least one robot")
        target_robot = self.target.get("robot")
        if target_robot not in self.robots:
            raise ValidationError(f"target robot '{target_robot}' not in robots")
        tx, ty = self.target.get("x"), self.target.get("y")
        if not isinstance(tx, int) or not isinstance(ty, int):
            raise ValidationError("target x/y must be integers")
        if not (0 <= tx < self.width and 0 <= ty < self.height):
            raise ValidationError("target cell out of bounds")
        for rid, pos in self.robots.items():
            x, y = pos["x"], pos["y"]
            if not (0 <= x < self.width and 0 <= y < self.height):
                raise ValidationError(f"robot {rid} out of bounds")
        positions = [(p["x"], p["y"]) for p in self.robots.values()]
        if len(positions) != len(set(positions)):
            raise ValidationError("robots may not share a cell")
        if not self.wall_set:
            self.wall_set = normalize_walls(self.walls, self.width, self.height)

    def robot_positions(self) -> Dict[str, Position]:
        return {rid: (pos["x"], pos["y"]) for rid, pos in self.robots.items()}

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "id": self.id,
            "width": self.width,
            "height": self.height,
            "walls": self.walls,
            "robots": self.robots,
            "target": self.target,
        }
        if self.optimal_moves is not None:
            data["optimalMoves"] = self.optimal_moves
        if self.difficulty is not None:
            data["difficulty"] = self.difficulty
        return data

    def state_key(self, positions: Mapping[str, Position]) -> str:
        parts = [f"{rid}:{positions[rid][0]},{positions[rid][1]}" for rid in sorted(positions)]
        return "|".join(parts)

    def is_solved(self, positions: Mapping[str, Position]) -> bool:
        rid = self.target["robot"]
        return positions[rid] == (self.target["x"], self.target["y"])


def normalize_walls(
    walls: Sequence[Mapping[str, Any]],
    width: int,
    height: int,
) -> Set[WallKey]:
    """Normalize directional walls into a set of one-way barriers (both sides stored)."""
    wall_set: Set[WallKey] = set()
    for w in walls:
        x, y, d = w["x"], w["y"], w["dir"]
        if d not in DIRECTIONS:
            raise ValidationError(f"invalid wall direction '{d}'")
        if not (0 <= x < width and 0 <= y < height):
            continue
        wall_set.add((x, y, d))
        dx, dy = DIR_DELTA[d]
        nx, ny = x + dx, y + dy
        if 0 <= nx < width and 0 <= ny < height:
            wall_set.add((nx, ny, OPPOSITE[d]))
    return wall_set


def _blocked(
    wall_set: Set[WallKey],
    x: int,
    y: int,
    direction: str,
    width: int,
    height: int,
    occupied: Set[Position],
) -> bool:
    dx, dy = DIR_DELTA[direction]
    nx, ny = x + dx, y + dy
    if not (0 <= nx < width and 0 <= ny < height):
        return True
    if (x, y, direction) in wall_set:
        return True
    if (nx, ny) in occupied:
        return True
    return False


def simulate_move(
    puzzle: Puzzle,
    positions: Mapping[str, Position],
    move: Move,
) -> Dict[str, Position]:
    """
    Slide a robot until blocked. Raises ValidationError if the robot cannot move
    at least one cell or the move is otherwise illegal.
    """
    if move.robot not in positions:
        raise ValidationError(f"unknown robot '{move.robot}'")
    if move.dir not in DIRECTIONS:
        raise ValidationError(f"invalid direction '{move.dir}'")

    x, y = positions[move.robot]
    occupied = {pos for rid, pos in positions.items() if rid != move.robot}
    dx, dy = DIR_DELTA[move.dir]
    steps = 0
    cx, cy = x, y

    while not _blocked(puzzle.wall_set, cx, cy, move.dir, puzzle.width, puzzle.height, occupied):
        cx += dx
        cy += dy
        steps += 1

    if steps == 0:
        raise ValidationError(
            f"robot {move.robot} cannot move {move.dir} from ({x},{y})"
        )

    new_positions = dict(positions)
    new_positions[move.robot] = (cx, cy)
    return new_positions


def apply_moves(
    puzzle: Puzzle,
    moves: Sequence[Move],
    stop_on_solve: bool = True,
) -> Dict[str, Any]:
    """
    Apply a sequence of moves. Returns a validation trace dict.

    Moves after the target is reached are not simulated for legality of success
    detection, but they are counted as excess submitted moves.
    """
    positions = puzzle.robot_positions()
    trace: List[Dict[str, Any]] = []
    moves_to_solve: Optional[int] = None
    moves_valid = True
    invalid_reason: Optional[str] = None
    solved = puzzle.is_solved(positions)

    for i, move in enumerate(moves):
        if solved and stop_on_solve:
            # Excess moves after success: counted but not required to be legal
            trace.append(
                {
                    "index": i,
                    "move": move.to_dict(),
                    "status": "ignored_after_solve",
                    "positions": {r: {"x": p[0], "y": p[1]} for r, p in positions.items()},
                }
            )
            continue

        try:
            positions = simulate_move(puzzle, positions, move)
            entry = {
                "index": i,
                "move": move.to_dict(),
                "status": "ok",
                "positions": {r: {"x": p[0], "y": p[1]} for r, p in positions.items()},
            }
            if puzzle.is_solved(positions):
                solved = True
                moves_to_solve = i + 1
                entry["solved"] = True
            trace.append(entry)
        except ValidationError as exc:
            moves_valid = False
            invalid_reason = f"move {i}: {exc.reason}"
            trace.append(
                {
                    "index": i,
                    "move": move.to_dict(),
                    "status": "invalid",
                    "reason": exc.reason,
                    "positions": {r: {"x": p[0], "y": p[1]} for r, p in positions.items()},
                }
            )
            break

    return {
        "positions": positions,
        "trace": trace,
        "movesValid": moves_valid,
        "solved": solved,
        "movesToSolve": moves_to_solve,
        "invalidReason": invalid_reason,
        "submittedMoves": len(moves),
    }


def parse_moves(raw: Any) -> Tuple[List[Move], bool, Optional[str]]:
    """
    Parse move list from already-decoded JSON.
    Returns (moves, schema_valid, error_reason).
    """
    if not isinstance(raw, list):
        return [], False, "output must be a JSON array of moves"
    moves: List[Move] = []
    for i, item in enumerate(raw):
        try:
            moves.append(Move.from_dict(item))
        except ValidationError as exc:
            return [], False, f"move {i}: {exc.reason}"
    return moves, True, None


def extract_json_payload(text: str) -> Tuple[Optional[Any], bool, bool]:
    """
    Try to parse JSON from model output.
    Returns (parsed, parseable, had_extra_prose).
    """
    text = text.strip()
    if not text:
        return None, False, False

    # Direct parse
    try:
        return json.loads(text), True, False
    except json.JSONDecodeError:
        pass

    # Find first JSON array
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1 and end > start:
        snippet = text[start : end + 1]
        try:
            parsed = json.loads(snippet)
            had_prose = start > 0 or end < len(text) - 1
            return parsed, True, had_prose
        except json.JSONDecodeError:
            pass

    return None, False, False


def puzzle_from_dict(data: Mapping[str, Any]) -> Puzzle:
    return Puzzle(
        id=str(data["id"]),
        width=int(data["width"]),
        height=int(data["height"]),
        walls=list(data.get("walls", [])),
        robots=dict(data["robots"]),
        target=dict(data["target"]),
        optimal_moves=data.get("optimalMoves"),
        difficulty=data.get("difficulty"),
    )


def load_puzzle(path: str | Path) -> Puzzle:
    path = Path(path)
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return puzzle_from_dict(data)


def load_puzzles(directory: str | Path) -> List[Puzzle]:
    directory = Path(directory)
    puzzles: List[Puzzle] = []
    for path in sorted(directory.rglob("*.json")):
        puzzles.append(load_puzzle(path))
    return puzzles


def save_puzzle(puzzle: Puzzle, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(puzzle.to_dict(), f, indent=2)
        f.write("\n")
