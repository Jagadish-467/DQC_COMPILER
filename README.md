# DQC Compiler — Topology-Aware Routing for Distributed Quantum Computing

A graph-theoretic, topology-aware compilation and scheduling framework for **Distributed Quantum Computing (DQC)**. It maps OpenQASM quantum circuits onto a modular multi-QPU architecture (`4 × 16` physical qubits, max `64` logical qubits), minimizing **entanglement (EPR) pair consumption**, **circuit latency makespan**, and **inter-core routing deadlocks**.

---

## Key Features

- **OpenQASM 2.0 / 3.0 Ingestion & DAG Synthesis (`src/circuit_parser.py`):**
  - Parses custom `.qasm` files or raw strings (auto-converting `stdgates.inc` to `qelib1.inc`), decomposes 3+ qubit gates into 1Q/2Q basis operations, and builds a NetworkX `DiGraph` enriched with BFS topological generation depths.
- **Dynamic Frontier & Lookahead Manager (`src/dag_manager.py`):**
  - Extracts the active Front Layer $F$ (`in_degree == 0`) in $O(|V|)$ time and computes an Extended Lookahead Layer $E$ via bounded BFS (`depth_limit = 5`).
- **Modular Distributed Hardware Topology (`src/topology.py`):**
  - Models **4 discrete QPUs** connected in a bidirectional **ring macro-network** (`5 ns` latency penalty per hop).
  - Each QPU models a **`4 × 4` physical grid** (`16` qubits max) partitioned into `4` inner data qubits and `12` outer communication ports, with real-time slot and saturation density tracking.
- **Lookahead Greedy Scheduler & Active Deadlock Avoidance (`src/scheduler.py`):**
  - Evaluates a multi-objective heuristic cost function $H(c)$ combining BFS-decayed future dependency distances, core affinity rewards, and a `+10,000` capacity penalty at $\ge 85\%$ QPU saturation.
  - Automatically triggers `run_congestion_relief()` to evacuate idle qubits to the emptiest QPU when cores saturate, preventing deadlocks.
- **Network-Blind Baseline Comparison (`src/simulator.py`):**
  - Benchmarks against a monolithic, network-blind baseline router on the same 4-QPU hardware.
  - On the **16-qubit QFT** benchmark, the Topology-Aware Scheduler achieves **71.6% latency reduction** (`7896 ns` $\rightarrow$ `2246 ns`) and **85.8% EPR reduction** (`120` $\rightarrow$ `17` pairs).
- **FastAPI Backend & Interactive Web Workbench (`app.py`, `web/`):**
  - Exposes `GET /api/health` and `POST /api/compile` returning metrics, cycle-by-cycle routing history, filtered execution logs, and optional Matplotlib GIF animations (`src/animator.py`).
  - React + Vite IDE workbench with a line-numbered OpenQASM editor, preset circuits, `.qasm` file upload, live 60fps SVG topology cycle player, side-by-side benchmark bars, and syntax-highlighted execution logs.

---

## Project Structure

```text
dqc_compiler/
├── app.py                  # FastAPI REST backend (/api/health, /api/compile)
├── cli.py                  # Command-line interface (--file, --benchmark, --verbose, --animate)
├── main.py                 # Standalone QFT-16 benchmark & plot generator
├── requirements.txt        # Python dependencies
├── run_compiler.sh         # CLI wrapper script
├── run_web.sh              # Full-stack launcher (FastAPI + Vite)
├── test_qft.qasm           # Reference 4-qubit QFT OpenQASM circuit
├── test_qaoa.qasm          # Reference 16-qubit QAOA OpenQASM circuit
├── src/
│   ├── circuit_parser.py   # OpenQASM ingestion, gate decomposition, BFS DAG enrichment
│   ├── dag_manager.py      # Front Layer & Extended Lookahead extraction
│   ├── topology.py         # 4x4 QPU micro-grid & 4-QPU ring macro-network
│   ├── scheduler.py        # Topology-Aware Lookahead Greedy Scheduler & Deadlock Relief
│   ├── simulator.py        # Network-Blind Baseline Router
│   └── animator.py         # Headless Matplotlib execution_trace.gif renderer
├── tests/
│   └── test_compiler.py    # Automated pytest suite (15 unit & API integration tests)
└── web/                    # React + Vite frontend workbench
    ├── vite.config.js      # Vite dev proxy for /api -> localhost:8000
    └── src/
        ├── App.jsx         # Split-pane IDE workbench & telemetry tabs
        ├── index.css       # Slate-obsidian theme styles
        └── components/
            └── TopologyPlayer.jsx  # Interactive SVG 4-QPU ring & cycle scrubber
```

---

## Getting Started

### 1. Backend Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Frontend Setup

```bash
cd web
npm install
cd ..
```

### 3. Run the Full-Stack Web Application

```bash
./run_web.sh
```

- **Frontend Workbench:** `http://localhost:5173`
- **FastAPI Backend:** `http://localhost:8000` (API docs at `http://localhost:8000/docs`)

Press `⌘ + Enter` (macOS) or `Ctrl + Enter` inside the OpenQASM editor to compile immediately.

---

## CLI Usage

```bash
# Run default 16-qubit QFT benchmark comparison
./run_compiler.sh --benchmark

# Route a custom OpenQASM file with cycle-by-cycle trace and GIF export
./run_compiler.sh --file test_qaoa.qasm --benchmark --verbose --animate
```

Available flags:
- `--file <path>`: Path to a custom `.qasm` file (defaults to 16-qubit QFT if omitted).
- `--benchmark`: Compare Topology-Aware Scheduler against the Network-Blind Baseline.
- `--verbose`: Print cycle-by-cycle routing and deadlock-avoidance logs.
- `--animate`: Render `execution_trace.gif`.

---

## Testing & Verification

### Backend Tests (`pytest`)
```bash
./venv/bin/python -m pytest tests/test_compiler.py -v
```

### Frontend Lint & Production Build
```bash
cd web
npm run lint
npm run build
```
