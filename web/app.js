/* SlideMind Arena local UI — talks to the stdlib Python server. */

const state = {
  list: [],
  puzzle: null,
  positions: {},
  selectedRobot: null,
  history: [],
};

const $ = (sel) => document.querySelector(sel);

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

function robotColorClass(id) {
  return id;
}

function wallSet(puzzle) {
  // Normalize both directions client-side for rendering
  const set = new Set();
  const opp = { N: "S", S: "N", E: "W", W: "E" };
  const delta = { N: [0, -1], S: [0, 1], E: [1, 0], W: [-1, 0] };
  for (const w of puzzle.walls || []) {
    set.add(`${w.x},${w.y},${w.dir}`);
    const [dx, dy] = delta[w.dir];
    const nx = w.x + dx;
    const ny = w.y + dy;
    if (nx >= 0 && ny >= 0 && nx < puzzle.width && ny < puzzle.height) {
      set.add(`${nx},${ny},${opp[w.dir]}`);
    }
  }
  return set;
}

function renderBoard() {
  const board = $("#board");
  const p = state.puzzle;
  if (!p) {
    board.innerHTML = "";
    return;
  }

  const walls = wallSet(p);
  const cellSize = Math.max(28, Math.min(52, Math.floor(520 / Math.max(p.width, p.height))));
  board.style.setProperty("--cell-size", `${cellSize}px`);
  board.style.gridTemplateColumns = `repeat(${p.width}, var(--cell-size))`;

  const posByCell = {};
  for (const [rid, pos] of Object.entries(state.positions)) {
    posByCell[`${pos.x},${pos.y}`] = rid;
  }

  board.innerHTML = "";
  for (let y = 0; y < p.height; y++) {
    for (let x = 0; x < p.width; x++) {
      const cell = document.createElement("div");
      cell.className = "cell" + ((x + y) % 2 ? " alt" : "");
      if (p.target.x === x && p.target.y === y) cell.classList.add("target");

      for (const d of ["N", "S", "E", "W"]) {
        if (walls.has(`${x},${y},${d}`)) {
          const bar = document.createElement("div");
          bar.className = `wall-${d.toLowerCase()}`;
          cell.appendChild(bar);
        }
      }

      const rid = posByCell[`${x},${y}`];
      if (rid) {
        const el = document.createElement("div");
        el.className = `robot ${robotColorClass(rid)}` + (state.selectedRobot === rid ? " selected" : "");
        el.textContent = rid;
        el.title = rid;
        el.addEventListener("click", () => {
          state.selectedRobot = rid;
          renderBoard();
          renderRobotPicker();
        });
        cell.appendChild(el);
      }
      board.appendChild(cell);
    }
  }

  $("#meta-id").textContent = p.id;
  $("#meta-target").textContent = `Target: ${p.target.robot} → (${p.target.x},${p.target.y})`;
  $("#meta-moves").textContent = `Moves: ${state.history.length}`;
}

function renderRobotPicker() {
  const box = $("#robot-picker");
  box.innerHTML = "";
  if (!state.puzzle) return;
  for (const rid of Object.keys(state.puzzle.robots).sort()) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = rid;
    btn.className = state.selectedRobot === rid ? "" : "secondary";
    btn.addEventListener("click", () => {
      state.selectedRobot = rid;
      renderBoard();
      renderRobotPicker();
    });
    box.appendChild(btn);
  }
}

function renderHistory() {
  const ol = $("#history");
  ol.innerHTML = "";
  for (const m of state.history) {
    const li = document.createElement("li");
    li.textContent = `${m.robot} ${m.dir}`;
    ol.appendChild(li);
  }
  $("#answer").value = JSON.stringify(state.history, null, 2);
}

function showResult(obj, isError = false) {
  const el = $("#result");
  el.classList.toggle("error", isError);
  el.textContent = typeof obj === "string" ? obj : JSON.stringify(obj, null, 2);
}

async function loadList() {
  state.list = await api("/api/puzzles");
  renderList();
}

function renderList() {
  const filter = $("#filter-difficulty").value;
  const ul = $("#puzzle-list");
  ul.innerHTML = "";
  for (const item of state.list) {
    if (filter && item.difficulty !== filter) continue;
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = state.puzzle && state.puzzle.id === item.id ? "active" : "";
    btn.innerHTML = `${item.id}<span class="sub">${item.width}×${item.height} · ${item.robots} robots · opt ${item.optimalMoves ?? "?"}${item.difficulty ? " · " + item.difficulty : ""}</span>`;
    btn.addEventListener("click", () => selectPuzzle(item.id));
    li.appendChild(btn);
    ul.appendChild(li);
  }
}

async function selectPuzzle(id) {
  const puzzle = await api(`/api/puzzles/${encodeURIComponent(id)}?includeOptimal=1`);
  state.puzzle = puzzle;
  state.positions = {};
  for (const [rid, pos] of Object.entries(puzzle.robots)) {
    state.positions[rid] = { x: pos.x, y: pos.y };
  }
  state.selectedRobot = puzzle.target.robot;
  state.history = [];
  renderBoard();
  renderRobotPicker();
  renderHistory();
  renderList();
  showResult({ loaded: id, optimalMoves: puzzle.optimalMoves });
}

async function step(dir) {
  if (!state.puzzle || !state.selectedRobot) return;
  const move = { robot: state.selectedRobot, dir };
  try {
    const res = await api("/api/step", {
      method: "POST",
      body: JSON.stringify({
        puzzle: state.puzzle,
        positions: state.positions,
        move,
      }),
    });
    if (!res.ok) {
      showResult({ error: res.error }, true);
      return;
    }
    state.positions = res.positions;
    state.history.push(move);
    renderBoard();
    renderHistory();
    if (res.solved) {
      showResult({ solved: true, moves: state.history.length, optimalMoves: state.puzzle.optimalMoves });
    }
  } catch (err) {
    showResult(String(err.message || err), true);
  }
}

async function validateAndScore() {
  if (!state.puzzle) return;
  const raw = $("#answer").value;
  try {
    const res = await api("/api/score", {
      method: "POST",
      body: JSON.stringify({
        puzzleId: state.puzzle.id,
        rawOutput: raw,
        includeTrace: true,
      }),
    });
    showResult(res, !res.solved);
  } catch (err) {
    showResult(String(err.message || err), true);
  }
}

async function replay() {
  if (!state.puzzle) return;
  let moves;
  try {
    moves = JSON.parse($("#answer").value);
  } catch {
    showResult("Invalid JSON in answer box", true);
    return;
  }
  const res = await api("/api/validate", {
    method: "POST",
    body: JSON.stringify({ puzzleId: state.puzzle.id, moves }),
  });
  if (res.finalPositions) {
    state.positions = res.finalPositions;
    state.history = Array.isArray(moves) ? moves.slice() : [];
    renderBoard();
    renderHistory();
  }
  showResult(res, !res.solved);
}

async function showOptimal() {
  if (!state.puzzle) return;
  showResult("Solving…");
  try {
    const res = await api("/api/solve", {
      method: "POST",
      body: JSON.stringify({ puzzleId: state.puzzle.id }),
    });
    if (res.solution) {
      $("#answer").value = JSON.stringify(res.solution, null, 2);
      state.history = res.solution.slice();
      renderHistory();
    }
    showResult(res);
  } catch (err) {
    showResult(String(err.message || err), true);
  }
}

async function copyPrompt() {
  if (!state.puzzle) return;
  const res = await api(`/api/prompt/${encodeURIComponent(state.puzzle.id)}`);
  await navigator.clipboard.writeText(res.prompt);
  showResult("Benchmark prompt copied to clipboard.");
}

function resetBoard() {
  if (!state.puzzle) return;
  state.positions = {};
  for (const [rid, pos] of Object.entries(state.puzzle.robots)) {
    state.positions[rid] = { x: pos.x, y: pos.y };
  }
  state.history = [];
  renderBoard();
  renderHistory();
  showResult("Board reset.");
}

function bind() {
  $("#filter-difficulty").addEventListener("change", renderList);
  $("#btn-validate").addEventListener("click", validateAndScore);
  $("#btn-apply").addEventListener("click", replay);
  $("#btn-solve").addEventListener("click", showOptimal);
  $("#btn-prompt").addEventListener("click", copyPrompt);
  $("#btn-reset").addEventListener("click", resetBoard);
  document.querySelectorAll(".dir").forEach((btn) => {
    btn.addEventListener("click", () => step(btn.dataset.dir));
  });
  window.addEventListener("keydown", (e) => {
    const map = { ArrowUp: "N", ArrowDown: "S", ArrowLeft: "W", ArrowRight: "E" };
    if (map[e.key]) {
      e.preventDefault();
      step(map[e.key]);
    }
  });
}

bind();
loadList()
  .then(() => {
    if (state.list.length) return selectPuzzle(state.list[0].id);
  })
  .catch((err) => showResult(`Failed to load puzzles: ${err.message}`, true));
