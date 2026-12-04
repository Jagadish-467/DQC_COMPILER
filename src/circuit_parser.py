import networkx as nx
from qiskit import QuantumCircuit, transpile
from qiskit.converters import circuit_to_dag
from qiskit.circuit.library import QFT
from qiskit.dagcircuit.dagnode import DAGOpNode

from src.topology import MAX_LOGICAL_QUBITS

_BASIS_GATES = [
    'u', 'u1', 'u2', 'u3', 'cx', 'cz', 'cu1', 'cp', 'swap',
    'h', 'x', 'y', 'z', 's', 'sdg', 't', 'tdg', 'rx', 'ry', 'rz', 'id'
]


def _ensure_two_qubit_max(circuit: QuantumCircuit) -> QuantumCircuit:
    """Decomposes any 3+ qubit gates into 1Q and 2Q basis operations."""
    has_multi_qubit = any(len(inst.qubits) > 2 and inst.operation.name != 'barrier' for inst in circuit.data)
    if has_multi_qubit:
        return transpile(circuit, basis_gates=_BASIS_GATES, optimization_level=0)
    return circuit


def generate_benchmark_circuit(num_qubits: int = 16) -> QuantumCircuit:
    """Generates a standard Quantum Fourier Transform benchmark circuit."""
    if num_qubits < 0:
        raise ValueError(f"Benchmark qubit count must be non-negative, got {num_qubits}.")
    if num_qubits > MAX_LOGICAL_QUBITS:
        raise MemoryError(
            f"Benchmark requires {num_qubits} qubits, but the hardware only supports {MAX_LOGICAL_QUBITS} logical qubits."
        )
    # We call decompose() to break the high-level QFT block into fundamental gates
    return QFT(num_qubits).decompose()

def ingest_qasm(file_path: str) -> QuantumCircuit:
    """Ingests a standard OpenQASM file provided by the user."""
    circuit = QuantumCircuit.from_qasm_file(file_path)
    return _ensure_two_qubit_max(circuit)

def ingest_qasm_str(qasm_string: str) -> QuantumCircuit:
    """Ingests a standard OpenQASM from a string."""
    # Auto-correct OpenQASM 3.0 include to 2.0 include for Qiskit compatibility
    qasm_string = qasm_string.replace('include "stdgates.inc";', 'include "qelib1.inc";')
    circuit = QuantumCircuit.from_qasm_str(qasm_string)
    return _ensure_two_qubit_max(circuit)

def circuit_to_networkx(circuit: QuantumCircuit) -> nx.DiGraph:
    """
    Parses a Qiskit QuantumCircuit into a NetworkX DiGraph.
    Only operation nodes are extracted, filtering out structural I/O boundaries.
    """
    dag = circuit_to_dag(circuit)
    nx_graph = nx.DiGraph()
    
    # Extract only operation nodes (gates) to prevent lookahead overhead on dummy wires
    for node in dag.op_nodes():
        qubit_indices = [circuit.find_bit(q).index for q in node.qargs]
        
        nx_graph.add_node(
            node._node_id,
            name=node.name,
            qubits=qubit_indices
        )
        
    # Map directional dependencies
    for edge in dag.edges():
        u, v, wire = edge
        if isinstance(u, DAGOpNode) and isinstance(v, DAGOpNode):
            nx_graph.add_edge(u._node_id, v._node_id)
            
    # DAG Enrichment: BFS Depth Tagging
    # Calculates the topological layer depth for each node, which is strictly required 
    # by the Lookahead Greedy Scheduler to decay the heuristic score of distant future dependencies.
    try:
        for layer_idx, layer in enumerate(nx.topological_generations(nx_graph)):
            for node in layer:
                nx_graph.nodes[node]['bfs_depth'] = layer_idx
    except nx.NetworkXUnfeasible:
        # Failsafe if graph contains cycles, though Qiskit DAGs are strictly acyclic
        pass
            
    return nx_graph
