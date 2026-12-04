<div align="center">

# DQC Compiler

**Topology-Aware Routing & Scheduling for Distributed Quantum Computing**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19%20%2B%20Vite-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![Qiskit](https://img.shields.io/badge/Qiskit-2.5-6929C4?style=flat-square&logo=qiskit&logoColor=white)](https://www.ibm.com/quantum/qiskit)
[![Tests](https://img.shields.io/badge/pytest-15%20passed-10B981?style=flat-square&logo=pytest&logoColor=white)](tests/test_compiler.py)

*A graph-theoretic compiler that maps OpenQASM circuits onto modular multi-QPU hardware (`4 × 16` physical qubits), minimizing entanglement (EPR) consumption, circuit makespan latency, and inter-core deadlocks.*

</div>

---

## Architecture Overview

![DQC Compiler Architecture](docs/images/architecture.png)

| Layer | Module | Responsibility |
| :--- | :--- | :--- |
| **Circuit Ingestion** | [`src/circuit_parser.py`](src/circuit_parser.py) | Parses OpenQASM 2.0/3.0, decomposes 3+ qubit gates, and tags DAG nodes with BFS depths |
| **Frontier & Lookahead** | [`src/dag_manager.py`](src/dag_manager.py) | Extracts Front Layer $F$ (`in_degree == 0`) in $O(\|V\|)$ and Extended Lookahead $E$ (`depth ≤ 5`) |
| **Distributed Topology** | [`src/topology.py`](src/topology.py) | Models 4 QPUs in a ring (`5 ns`/hop) with `4 × 4` intra-chip data/comm qubit slots |
| **Lookahead Scheduler** | [`src/scheduler.py`](src/scheduler.py) | Minimizes $H(c)$ across future dependencies with active deadlock relief at $\ge 85\%$ density |
| **Baseline Simulator** | [`src/simulator.py`](src/simulator.py) | Network-blind baseline router for apples-to-apples latency and EPR benchmarking |
| **API & Web Workbench** | [`app.py`](app.py), [`web/`](web/) | FastAPI service (`/api/compile`, `/api/health`) paired with a React + Vite interactive IDE |

---

## Benchmark Performance (16-Qubit QFT)

On the **16-qubit Quantum Fourier Transform** benchmark across the 4-QPU ring topology:

| Metric | Network-Blind Baseline | Topology-Aware Scheduler | Improvement |
| :--- | :---: | :---: | :---: |
| **Total Latency Makespan** | `7,896 ns` | `2,246 ns` | **71.6% faster** |
| **EPR Pairs Consumed** | `120 pairs` | `17 pairs` | **85.8% fewer** |

<div align="center">

![QFT-16 Benchmark Results](docs/images/benchmark.png)

</div>

---

## Multi-QPU Routing Trace

The compiler tracks QPU saturation cycle-by-cycle and visualizes `TeleData` qubit migrations across the 4-QPU ring—both in the **60fps interactive SVG Topology Player** inside the web workbench and via exported Matplotlib animations:

<div align="center">

![Multi-QPU Execution Trace](docs/images/execution_trace.gif)

</div>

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
├── docs/images/            # Architecture diagram, benchmark plot, and trace GIF
├── src/                    # Core compiler engine modules
├── tests/test_compiler.py  # Automated pytest suite (15 unit & API integration tests)
└── web/                    # React + Vite IDE workbench & interactive SVG Topology Player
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

### 3. Launch Full-Stack Web Workbench
```bash
./run_web.sh
```
- **Web Workbench:** `http://localhost:5173` (press `⌘ + Enter` / `Ctrl + Enter` in the editor to compile)
- **FastAPI Docs:** `http://localhost:8000/docs`

---

## CLI Usage

```bash
# Run default 16-qubit QFT benchmark comparison
./run_compiler.sh --benchmark

# Route a custom OpenQASM file with cycle-by-cycle trace and GIF export
./run_compiler.sh --file test_qaoa.qasm --benchmark --verbose --animate
```

| Flag | Description |
| :--- | :--- |
| `--file <path>` | Path to a custom `.qasm` file (defaults to 16-qubit QFT if omitted) |
| `--benchmark` | Compare Topology-Aware Scheduler against the Network-Blind Baseline |
| `--verbose` | Print cycle-by-cycle routing and deadlock-avoidance logs |
| `--animate` | Render `execution_trace.gif` |

---

## Verification

```bash
# Backend unit & API integration tests (15 tests)
./venv/bin/python -m pytest tests/test_compiler.py -v

# Frontend linter & production build
cd web && npm run lint && npm run build
```
