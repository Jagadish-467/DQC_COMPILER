import pytest
from fastapi.testclient import TestClient

from app import app
from src.circuit_parser import (
    generate_benchmark_circuit,
    ingest_qasm_str,
    circuit_to_networkx,
)
from src.dag_manager import DAGManager
from src.topology import MAX_LOGICAL_QUBITS, QPU_CAPACITY, QPU, NetworkTopology
from src.scheduler import LookaheadGreedyScheduler
from src.simulator import BaselineScheduler


client = TestClient(app)


class TestCircuitParser:
    def test_qft16_generation_and_bfs_enrichment(self):
        qc = generate_benchmark_circuit(16)
        assert qc.num_qubits == 16
        g = circuit_to_networkx(qc)
        assert g.number_of_nodes() > 0
        for _, data in g.nodes(data=True):
            assert "bfs_depth" in data
            assert len(data["qubits"]) <= 2

    def test_qasm3_include_autocorrection(self):
        qasm = """OPENQASM 2.0;
include "stdgates.inc";
qreg q[2];
h q[0];
cx q[0], q[1];
"""
        qc = ingest_qasm_str(qasm)
        assert qc.num_qubits == 2

    def test_three_qubit_gate_decomposed(self):
        qasm = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[3];
ccx q[0], q[1], q[2];
"""
        qc = ingest_qasm_str(qasm)
        g = circuit_to_networkx(qc)
        assert g.number_of_nodes() > 1
        for _, data in g.nodes(data=True):
            assert len(data["qubits"]) <= 2

    def test_qubit_bounds(self):
        with pytest.raises(ValueError):
            generate_benchmark_circuit(-1)
        with pytest.raises(MemoryError):
            generate_benchmark_circuit(MAX_LOGICAL_QUBITS + 1)


class TestTopology:
    def test_qpu_micro_grid_and_slots(self):
        qpu = QPU(0)
        assert len(qpu.data_qubits) == 4
        assert len(qpu.communication_ports) == 12
        qpu.allocate_qubit(0)
        assert 0 in qpu.allocated_slots
        assert qpu.allocated_slots[0] in qpu.data_qubits
        qpu.free_qubit(0)
        assert 0 not in qpu.allocated_slots

    def test_qpu_capacity_limit(self):
        qpu = QPU(0)
        for q in range(QPU_CAPACITY):
            qpu.allocate_qubit(q)
        assert qpu.get_capacity_density() == 1.0
        with pytest.raises(MemoryError):
            qpu.allocate_qubit(99)

    def test_macro_ring_hop_latency(self):
        topo = NetworkTopology(16)
        assert len(topo.qpus) == 4
        assert topo.get_macro_path_latency(0, 0) == 0
        assert topo.get_macro_path_latency(0, 1) == 5
        assert topo.get_macro_path_latency(0, 2) == 10


class TestDAGManager:
    def test_front_layer_and_execution_errors(self):
        qasm = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
h q[0];
cx q[0], q[1];
"""
        g = circuit_to_networkx(ingest_qasm_str(qasm))
        dag = DAGManager(g)
        front = dag.get_front_layer()
        assert len(front) == 1
        lookahead = dag.get_extended_lookahead(depth_limit=5)
        assert len(lookahead) == 1
        with pytest.raises(KeyError):
            dag.execute_front_layer_node(-999)
        dependent = list(lookahead.keys())[0]
        with pytest.raises(ValueError):
            dag.execute_front_layer_node(dependent)
        dag.execute_front_layer_node(front[0])
        dag.execute_front_layer_node(dependent)
        assert dag.is_complete()


class TestSchedulers:
    def test_qft16_optimization_beats_baseline(self):
        qc = generate_benchmark_circuit(16)
        g = circuit_to_networkx(qc)

        base_sched = BaselineScheduler(DAGManager(g), 16)
        base_lat, base_epr = base_sched.run()

        smart_sched = LookaheadGreedyScheduler(DAGManager(g), NetworkTopology(16), 16)
        smart_lat, smart_epr = smart_sched.run()

        assert smart_lat < base_lat
        assert smart_epr < base_epr
        lat_red = (base_lat - smart_lat) / base_lat * 100
        epr_red = (base_epr - smart_epr) / base_epr * 100
        assert lat_red >= 65.0
        assert epr_red >= 80.0

    def test_zero_qubit_and_single_qubit_circuits(self):
        empty_qc = ingest_qasm_str('OPENQASM 2.0;\ninclude "qelib1.inc";\n')
        g_empty = circuit_to_networkx(empty_qc)
        assert LookaheadGreedyScheduler(DAGManager(g_empty), NetworkTopology(0), 0).run() == (0, 0)

        local_qc = ingest_qasm_str('OPENQASM 2.0;\ninclude "qelib1.inc";\nqreg q[2];\nh q[0];\nh q[1];\n')
        g_local = circuit_to_networkx(local_qc)
        assert LookaheadGreedyScheduler(DAGManager(g_local), NetworkTopology(2), 2).run() == (2, 0)

    def test_barrier_is_zero_cost(self):
        qasm = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
h q[0];
barrier q;
h q[1];
"""
        g = circuit_to_networkx(ingest_qasm_str(qasm))
        lat, epr = LookaheadGreedyScheduler(DAGManager(g), NetworkTopology(2), 2).run()
        assert (lat, epr) == (2, 0)

    def test_congestion_relief_prevents_deadlock(self):
        # 56 qubits (14 per QPU = 87.5% saturation on all 4 QPUs -> triggers active relief)
        lines = ['OPENQASM 2.0;', 'include "qelib1.inc";', 'qreg q[56];', 'cx q[0], q[1];']
        g = circuit_to_networkx(ingest_qasm_str('\n'.join(lines)))
        sched = LookaheadGreedyScheduler(DAGManager(g), NetworkTopology(56), 56)
        lat, epr = sched.run()
        assert lat > 0
        assert epr >= 1


class TestFastAPI:
    def test_health_endpoint(self):
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

    def test_compile_custom_qasm_and_animation(self):
        qasm = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[4];
h q[0];
cx q[0], q[1];
cx q[1], q[2];
cx q[2], q[3];
"""
        res = client.post("/api/compile", json={
            "qasm": qasm,
            "benchmark": True,
            "verbose": True,
            "animate": True,
        })
        assert res.status_code == 200
        body = res.json()
        assert body["metrics"]["num_qubits"] == 4
        assert body["metrics"]["smart_latency"] > 0
        assert body["metrics"]["base_latency"] > 0
        assert isinstance(body["history"], list)
        assert len(body["history"]) == body["metrics"]["cycles"]
        assert body["animation"] is not None

    def test_compile_over_capacity_returns_400(self):
        res = client.post("/api/compile", json={
            "qasm": 'OPENQASM 2.0;\ninclude "qelib1.inc";\nqreg q[65];\nh q[0];\n',
            "benchmark": False,
            "verbose": False,
            "animate": False,
        })
        assert res.status_code == 400
        assert "64" in res.json()["detail"]
