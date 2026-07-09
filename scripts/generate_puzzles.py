#!/usr/bin/env python3
"""Generate sample SlideMind puzzles with verified optimalMoves."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from slidemind.engine import Puzzle, save_puzzle  # noqa: E402
from slidemind.solver import solve_optimal  # noqa: E402


def wall(x: int, y: int, d: str) -> dict:
    return {"x": x, "y": y, "dir": d}


def make_puzzle(
    pid: str,
    width: int,
    height: int,
    walls: list,
    robots: dict,
    target: dict,
    difficulty: str,
) -> Puzzle | None:
    p = Puzzle(
        id=pid,
        width=width,
        height=height,
        walls=walls,
        robots=robots,
        target=target,
        difficulty=difficulty,
    )
    result = solve_optimal(p, max_depth=20)
    if not result["solvable"]:
        return None
    p.optimal_moves = result["optimalMoves"]
    return p


def handcrafted() -> list[Puzzle]:
    """Curated puzzles with known structure."""
    items = []

    # Easy: open board, target robot slides to corner-ish target with helper
    items.append(
        make_puzzle(
            "easy-001",
            6,
            6,
            walls=[wall(2, 0, "E"), wall(2, 1, "E"), wall(0, 3, "S"), wall(1, 3, "S")],
            robots={"R": {"x": 0, "y": 0}, "B": {"x": 5, "y": 0}, "G": {"x": 0, "y": 5}},
            target={"robot": "R", "x": 5, "y": 5},
            difficulty="easy",
        )
    )

    # Easy: short corridor
    items.append(
        make_puzzle(
            "easy-002",
            6,
            6,
            walls=[
                wall(1, 1, "E"),
                wall(1, 2, "E"),
                wall(3, 2, "S"),
                wall(4, 2, "S"),
            ],
            robots={"R": {"x": 0, "y": 2}, "B": {"x": 5, "y": 2}, "G": {"x": 3, "y": 5}},
            target={"robot": "R", "x": 5, "y": 5},
            difficulty="easy",
        )
    )

    # Easy: use other robot as stop
    items.append(
        make_puzzle(
            "easy-003",
            6,
            6,
            walls=[],
            robots={"R": {"x": 0, "y": 0}, "B": {"x": 2, "y": 3}, "G": {"x": 5, "y": 5}},
            target={"robot": "R", "x": 3, "y": 3},
            difficulty="easy",
        )
    )

    # Medium
    items.append(
        make_puzzle(
            "medium-001",
            8,
            8,
            walls=[
                wall(3, 0, "S"),
                wall(3, 1, "S"),
                wall(3, 2, "E"),
                wall(4, 2, "E"),
                wall(1, 4, "E"),
                wall(1, 5, "E"),
                wall(5, 5, "S"),
                wall(6, 5, "S"),
                wall(2, 6, "E"),
            ],
            robots={
                "R": {"x": 0, "y": 0},
                "B": {"x": 7, "y": 0},
                "G": {"x": 0, "y": 7},
                "Y": {"x": 7, "y": 7},
            },
            target={"robot": "R", "x": 4, "y": 4},
            difficulty="medium",
        )
    )

    items.append(
        make_puzzle(
            "medium-002",
            8,
            8,
            walls=[
                wall(2, 2, "E"),
                wall(2, 3, "E"),
                wall(5, 2, "W"),
                wall(5, 3, "W"),
                wall(3, 4, "S"),
                wall(4, 4, "S"),
                wall(0, 5, "E"),
                wall(6, 1, "S"),
            ],
            robots={
                "R": {"x": 1, "y": 1},
                "B": {"x": 6, "y": 1},
                "G": {"x": 1, "y": 6},
                "Y": {"x": 6, "y": 6},
            },
            target={"robot": "B", "x": 3, "y": 3},
            difficulty="medium",
        )
    )

    # Hard-ish small
    items.append(
        make_puzzle(
            "hard-001",
            10,
            10,
            walls=[
                wall(4, 0, "S"),
                wall(5, 0, "S"),
                wall(2, 2, "E"),
                wall(2, 3, "E"),
                wall(2, 4, "E"),
                wall(7, 2, "W"),
                wall(7, 3, "W"),
                wall(7, 4, "W"),
                wall(4, 5, "E"),
                wall(5, 5, "S"),
                wall(1, 7, "E"),
                wall(1, 8, "E"),
                wall(8, 7, "W"),
                wall(3, 9, "N"),
                wall(6, 9, "N"),
            ],
            robots={
                "R": {"x": 0, "y": 0},
                "B": {"x": 9, "y": 0},
                "G": {"x": 0, "y": 9},
                "Y": {"x": 9, "y": 9},
            },
            target={"robot": "R", "x": 5, "y": 5},
            difficulty="hard",
        )
    )

    items.append(
        make_puzzle(
            "hard-002",
            10,
            10,
            walls=[
                wall(3, 1, "E"),
                wall(3, 2, "E"),
                wall(3, 3, "S"),
                wall(6, 1, "W"),
                wall(6, 2, "W"),
                wall(6, 3, "S"),
                wall(1, 5, "E"),
                wall(2, 5, "E"),
                wall(7, 5, "W"),
                wall(8, 5, "W"),
                wall(4, 7, "N"),
                wall(5, 7, "N"),
                wall(0, 4, "S"),
                wall(9, 4, "S"),
            ],
            robots={
                "R": {"x": 0, "y": 1},
                "B": {"x": 9, "y": 1},
                "G": {"x": 0, "y": 8},
                "Y": {"x": 9, "y": 8},
                "P": {"x": 4, "y": 4},
            },
            target={"robot": "R", "x": 5, "y": 5},
            difficulty="hard",
        )
    )

    # Expert (deeper; may still be moderate on open boards)
    items.append(
        make_puzzle(
            "expert-001",
            12,
            12,
            walls=[
                wall(5, 0, "S"),
                wall(6, 0, "S"),
                wall(2, 2, "E"),
                wall(2, 3, "E"),
                wall(2, 4, "E"),
                wall(9, 2, "W"),
                wall(9, 3, "W"),
                wall(9, 4, "W"),
                wall(4, 5, "E"),
                wall(5, 5, "E"),
                wall(6, 6, "S"),
                wall(7, 6, "S"),
                wall(1, 8, "E"),
                wall(1, 9, "E"),
                wall(10, 8, "W"),
                wall(10, 9, "W"),
                wall(3, 10, "N"),
                wall(8, 10, "N"),
                wall(5, 11, "N"),
                wall(6, 11, "N"),
            ],
            robots={
                "R": {"x": 0, "y": 0},
                "B": {"x": 11, "y": 0},
                "G": {"x": 0, "y": 11},
                "Y": {"x": 11, "y": 11},
                "P": {"x": 5, "y": 3},
            },
            target={"robot": "R", "x": 6, "y": 6},
            difficulty="expert",
        )
    )

    return [p for p in items if p is not None]


def random_walls(width: int, height: int, count: int, rng: random.Random) -> list:
    walls = []
    dirs = ["N", "S", "E", "W"]
    for _ in range(count):
        x = rng.randrange(width)
        y = rng.randrange(height)
        d = rng.choice(dirs)
        walls.append(wall(x, y, d))
    return walls


def random_robots(width: int, height: int, ids: list[str], rng: random.Random) -> dict:
    occupied = set()
    robots = {}
    for rid in ids:
        while True:
            pos = (rng.randrange(width), rng.randrange(height))
            if pos not in occupied:
                occupied.add(pos)
                robots[rid] = {"x": pos[0], "y": pos[1]}
                break
    return robots


def generate_level(
    difficulty: str,
    count: int,
    width: int,
    height: int,
    robot_ids: list[str],
    depth_min: int,
    depth_max: int,
    wall_count: int,
    seed: int,
) -> list[Puzzle]:
    rng = random.Random(seed)
    found: list[Puzzle] = []
    attempts = 0
    max_attempts = count * 200

    while len(found) < count and attempts < max_attempts:
        attempts += 1
        robots = random_robots(width, height, robot_ids, rng)
        target_robot = robot_ids[0]
        # Target cell not occupied by target robot start
        while True:
            tx, ty = rng.randrange(width), rng.randrange(height)
            if (tx, ty) != (robots[target_robot]["x"], robots[target_robot]["y"]):
                break
        # Allow target under another robot? Spec: one cell one robot; target is a cell.
        # Target can be empty or currently occupied by non-target (then target robot must
        # push... no, robots block each other, so target cell should preferably be free
        # or reachable after other robots leave.
        walls = random_walls(width, height, wall_count, rng)
        pid = f"{difficulty}-{len(found)+1:03d}"
        try:
            p = Puzzle(
                id=pid,
                width=width,
                height=height,
                walls=walls,
                robots=robots,
                target={"robot": target_robot, "x": tx, "y": ty},
                difficulty=difficulty,
            )
        except Exception:
            continue
        result = solve_optimal(p, max_depth=depth_max + 1)
        if not result["solvable"]:
            continue
        depth = result["optimalMoves"]
        if depth_min <= depth <= depth_max:
            p.optimal_moves = depth
            # Avoid duplicate starts
            key = (p.state_key(p.robot_positions()), tx, ty, frozenset(
                (w["x"], w["y"], w["dir"]) for w in walls
            ))
            if any(
                (q.state_key(q.robot_positions()), q.target["x"], q.target["y"])
                == (key[0], tx, ty)
                for q in found
            ):
                continue
            found.append(p)
            print(f"  {pid}: optimalMoves={depth} (attempt {attempts})", flush=True)

    return found


def main() -> int:
    out = ROOT / "puzzles"
    # Clear old generated? Keep structure
    for sub in ("easy", "medium", "hard", "expert"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    print("Writing handcrafted puzzles...")
    crafted = handcrafted()
    for p in crafted:
        path = out / (p.difficulty or "misc") / f"{p.id}.json"
        save_puzzle(p, path)
        print(f"  {path.relative_to(ROOT)} optimalMoves={p.optimal_moves}")

    # Extra samples to flesh out the set (not full 100; enough for demos/tests)
    configs = [
        ("easy", 5, 6, 6, ["R", "B", "G"], 2, 4, 6, 42),
        ("medium", 5, 8, 8, ["R", "B", "G", "Y"], 5, 8, 12, 43),
        ("hard", 4, 10, 10, ["R", "B", "G", "Y"], 9, 14, 18, 44),
        ("expert", 3, 12, 12, ["R", "B", "G", "Y", "P"], 15, 20, 24, 45),
    ]

    for difficulty, count, w, h, ids, dmin, dmax, walls, seed in configs:
        print(f"Generating {difficulty} (target {count}, depth {dmin}-{dmax})...")
        # Skip ids already used by handcrafted
        existing = {p.id for p in crafted if p.difficulty == difficulty}
        puzzles = generate_level(difficulty, count, w, h, ids, dmin, dmax, walls, seed)
        start_n = len(existing) + 1
        for i, p in enumerate(puzzles):
            # renumber after handcrafted
            new_id = f"{difficulty}-{start_n + i:03d}"
            # avoid collision with handcrafted names like easy-001
            while (out / difficulty / f"{new_id}.json").exists():
                start_n += 1
                new_id = f"{difficulty}-{start_n + i:03d}"
            p.id = new_id
            path = out / difficulty / f"{p.id}.json"
            if path.exists():
                continue
            save_puzzle(p, path)
            print(f"  saved {path.relative_to(ROOT)} optimalMoves={p.optimal_moves}")

    total = len(list(out.rglob("*.json")))
    print(f"Done. Total puzzle files: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
