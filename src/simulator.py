from src.dag_manager import DAGManager
from src.topology import MAX_LOGICAL_QUBITS, NetworkTopology
from src.scheduler import LATENCY_1Q, LATENCY_2Q_LOCAL, LATENCY_TELEDATA_BASE


class BaselineScheduler:
    """
    Network-Blind SABRE Baseline (Module 5).
    Assumes all qubits are in a monolithic graph and handles inter-core 
    dependencies randomly without BFS lookahead or capacity bounds.
    """
    def __init__(self, dag_manager: DAGManager, num_logical_qubits: int, topology: NetworkTopology = None):
        if num_logical_qubits < 0:
            raise ValueError(f"Number of logical qubits must be non-negative, got {num_logical_qubits}.")
        if num_logical_qubits > MAX_LOGICAL_QUBITS:
            raise MemoryError(
                f"Circuit requires {num_logical_qubits} qubits, but hardware only supports {MAX_LOGICAL_QUBITS} qubits."
            )

        self.dag = dag_manager
        self.topology = topology or NetworkTopology(num_logical_qubits)
        num_qpus = len(self.topology.qpus)
        # Arbitrary mapping evenly distributed across the 4-QPU hardware
        self.mapping = {q: q % num_qpus for q in range(num_logical_qubits)}
        self.latency = 0
        self.epr_consumed = 0
        
    def run(self) -> tuple:
        """Executes the circuit, returning (Total Latency Makespan, Total EPR Pairs Consumed)."""
        while not self.dag.is_complete():
            front_layer = self.dag.get_front_layer()
            
            for node_id in front_layer:
                qubits = self.dag.graph.nodes[node_id]['qubits']
                gate_name = self.dag.graph.nodes[node_id]['name']
                
                if gate_name == 'barrier':
                    self.dag.execute_front_layer_node(node_id)
                    continue
                
                if len(qubits) == 1:
                    self.latency += LATENCY_1Q
                elif len(qubits) == 2:
                    q1, q2 = qubits
                    qpu1, qpu2 = self.mapping[q1], self.mapping[q2]
                    
                    if qpu1 == qpu2:
                        self.latency += LATENCY_2Q_LOCAL
                    else:
                        # Baseline router executes TeleData without lookahead or capacity bounds
                        self.mapping[q1] = qpu2
                        hop_latency = self.topology.get_macro_path_latency(qpu1, qpu2)
                        self.latency += LATENCY_TELEDATA_BASE + hop_latency
                        self.epr_consumed += 1
                        self.latency += LATENCY_2Q_LOCAL
                else:
                    raise ValueError(f"Unsupported {len(qubits)}-qubit gate '{gate_name}'. Decompose to 1Q/2Q gates first.")
                        
                self.dag.execute_front_layer_node(node_id)
                
        return self.latency, self.epr_consumed
