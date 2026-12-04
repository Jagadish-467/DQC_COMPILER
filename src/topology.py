import math
import networkx as nx
from typing import Set, Tuple, List

MAX_LOGICAL_QUBITS = 64
QPU_CAPACITY = 16

class QPU:
    """
    Represents a single physical Quantum Processing Unit.
    Simulates a highly constrained spatial environment (e.g., 4x4 physical grid).
    """
    def __init__(self, qpu_id: int, max_capacity: int = QPU_CAPACITY):
        self.qpu_id = qpu_id
        self.max_capacity = max_capacity
        
        # Capacity Tracker (Task 9)
        self.current_logical_qubits = 0
        self.allocated_slots = {}  # logical_q -> (x, y) physical coordinate
        
        # Internal physical routing topology
        self.local_graph = nx.grid_2d_graph(4, 4)
        
        self.communication_ports: Set[Tuple[int, int]] = set()
        self.data_qubits: Set[Tuple[int, int]] = set()
        
        # Partition into Data Qubits (inner) and Communication Qubits (outer edge) (Task 7)
        for node in self.local_graph.nodes():
            x, y = node
            if x == 0 or x == 3 or y == 0 or y == 3:
                self.communication_ports.add(node)
                self.local_graph.nodes[node]['type'] = 'comm'
            else:
                self.data_qubits.add(node)
                self.local_graph.nodes[node]['type'] = 'data'
                
    def get_capacity_density(self) -> float:
        """Returns the saturation percentage of this QPU. Used for deadlock avoidance."""
        return self.current_logical_qubits / self.max_capacity
        
    def allocate_qubit(self, logical_q: int = None):
        if self.current_logical_qubits >= self.max_capacity:
            raise MemoryError(f"QPU {self.qpu_id} has exceeded physical capacity ({self.max_capacity})")
        self.current_logical_qubits += 1
        if logical_q is not None and logical_q not in self.allocated_slots:
            used = set(self.allocated_slots.values())
            # Prefer inner data qubits first, then outer communication ports
            candidates = sorted(self.data_qubits - used) or sorted(self.communication_ports - used)
            if candidates:
                self.allocated_slots[logical_q] = candidates[0]
        
    def free_qubit(self, logical_q: int = None):
        if self.current_logical_qubits > 0:
            self.current_logical_qubits -= 1
        if logical_q is not None:
            self.allocated_slots.pop(logical_q, None)


class NetworkTopology:
    """
    Models the macro-network connecting the distributed QPUs dynamically.
    """
    def __init__(self, num_logical_qubits: int = MAX_LOGICAL_QUBITS):
        if num_logical_qubits < 0:
            raise ValueError(f"Number of logical qubits must be non-negative, got {num_logical_qubits}.")
        if num_logical_qubits > MAX_LOGICAL_QUBITS:
            raise MemoryError(
                f"Circuit requires {num_logical_qubits} qubits, but the hardware only supports {MAX_LOGICAL_QUBITS} logical qubits."
            )

        # The benchmark topology is a fixed distributed 64-qubit machine, with
        # four 16-qubit QPUs. This enforces the hardware limit consistently for
        # all schedulers and leaves 0-qubit circuits valid.
        num_qpus = max(2, math.ceil(MAX_LOGICAL_QUBITS / QPU_CAPACITY))

        # Instantiate discrete QPUs
        self.qpus = {i: QPU(i) for i in range(num_qpus)}
        
        # Construct Macro-Graph
        self.macro_graph = nx.Graph()
        for i in range(num_qpus):
            self.macro_graph.add_node(i)
            
        # Build a robust interconnect (e.g. a ring network for dynamic sizes)
        for i in range(num_qpus):
            u = i
            v = (i + 1) % num_qpus
            if u != v and not self.macro_graph.has_edge(u, v):
                self.macro_graph.add_edge(u, v, latency_penalty=5)
            
    def get_shortest_macro_path(self, src_qpu: int, dst_qpu: int) -> List[int]:
        """
        Calculates the shortest topological path between cores considering latency weights.
        """
        return nx.shortest_path(self.macro_graph, source=src_qpu, target=dst_qpu, weight='latency_penalty')

    def get_macro_path_latency(self, src_qpu: int, dst_qpu: int) -> int:
        """
        Returns the total macro-network link latency penalty (ns) between two QPUs.
        """
        if src_qpu == dst_qpu:
            return 0
        return int(nx.shortest_path_length(self.macro_graph, source=src_qpu, target=dst_qpu, weight='latency_penalty'))
