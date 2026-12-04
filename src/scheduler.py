from src.dag_manager import DAGManager
from src.topology import MAX_LOGICAL_QUBITS, NetworkTopology

LATENCY_1Q = 1
LATENCY_2Q_LOCAL = 10
LATENCY_TELEDATA_BASE = 50


class LookaheadGreedyScheduler:
    """
    Topology-Aware Scheduler minimizing EPR consumption and latency.
    Implements Heuristic Scoring and Active Deadlock Avoidance.
    """
    def __init__(self, dag_manager: DAGManager, topology: NetworkTopology, num_logical_qubits: int):
        self.dag = dag_manager
        self.topology = topology
        
        # Validate that the circuit does not exceed physical hardware capacity.
        if num_logical_qubits < 0:
            raise ValueError(f"Number of logical qubits must be non-negative, got {num_logical_qubits}.")
        if num_logical_qubits > MAX_LOGICAL_QUBITS:
            raise MemoryError(
                f"Circuit requires {num_logical_qubits} qubits, but hardware only supports {MAX_LOGICAL_QUBITS} qubits."
            )
        
        # Initial deterministic mapping: distributed evenly across the available QPUs
        num_qpus = len(self.topology.qpus)
        self.mapping = {}
        for q in range(num_logical_qubits):
            qpu_id = q % num_qpus
            self.mapping[q] = qpu_id
            self.topology.qpus[qpu_id].allocate_qubit(q)
            
        self.latency = 0
        self.epr_consumed = 0
        self.history = []
        
    def score_move(self, logical_q: int, target_qpu: int, lookahead: dict) -> float:
        """
        Calculates the heuristic cost function H(c).
        Minimizes future distance while enforcing strict capacity penalties.
        """
        qpu = self.topology.qpus[target_qpu]
        # Capacity Penalty: Trigger deadlock avoidance if QPU is highly saturated (>85%)
        cap_penalty = 10000 if qpu.get_capacity_density() >= 0.85 else 0
        
        # Gravity / Affinity Term: Encourage clustering by slightly rewarding QPUs that already host many qubits
        affinity_reward = 0.1 * qpu.current_logical_qubits
        
        # Lookahead Benefit: BFS-depth decayed distance reduction
        lookahead_score = 0
        for future_node, depth in lookahead.items():
            future_qubits = self.dag.graph.nodes[future_node]['qubits']
            if len(future_qubits) == 2 and logical_q in future_qubits:
                other_q = [q for q in future_qubits if q != logical_q]
                if other_q:
                    other_qpu = self.mapping[other_q[0]]
                    # Distance in macro-graph (number of hops)
                    dist = len(self.topology.get_shortest_macro_path(target_qpu, other_qpu)) - 1
                    decay = 0.5 ** depth
                    # Lower score is better (reduces distance to future dependencies)
                    lookahead_score += decay * dist
                    
        return lookahead_score + cap_penalty - affinity_reward
        
    def run_congestion_relief(self, saturated_qpu_id: int, verbose: bool = False):
        """Proactively relocates an idle qubit from a saturated QPU to prevent deadlock."""
        qpu = self.topology.qpus[saturated_qpu_id]
        
        # Find any qubit on the saturated QPU and move it to the emptiest QPU
        for q, mapped_qpu in list(self.mapping.items()):
            if mapped_qpu == saturated_qpu_id:
                best_qpu_id = min(
                    self.topology.qpus.keys(), 
                    key=lambda x: self.topology.qpus[x].get_capacity_density()
                )
                if best_qpu_id != saturated_qpu_id:
                    best_qpu = self.topology.qpus[best_qpu_id]
                    if best_qpu.get_capacity_density() >= 1.0:
                        raise RuntimeError("Hardware capacity exhausted: All QPUs are full. Cannot relieve congestion.")
                        
                    self.mapping[q] = best_qpu_id
                    qpu.free_qubit(q)
                    best_qpu.allocate_qubit(q)
                    
                    if verbose:
                        print(f"      [!] DEADLOCK AVOIDED: QPU {saturated_qpu_id} saturated. Forced TeleData of idle Qubit {q} to QPU {best_qpu_id}.")
                        
                    # Penalize latency/EPR for the forced congestion relief teleport
                    hop_latency = self.topology.get_macro_path_latency(saturated_qpu_id, best_qpu_id)
                    self.latency += LATENCY_TELEDATA_BASE + hop_latency
                    self.epr_consumed += 1
                    return

    def run(self, verbose: bool = False) -> tuple:
        """Executes the circuit, returning (Total Latency Makespan, Total EPR Pairs Consumed)."""
        cycle = 0
        self.history = []
        while not self.dag.is_complete():
            front_layer = self.dag.get_front_layer()
            lookahead = self.dag.get_extended_lookahead(depth_limit=5)
            teleports_this_cycle = []
            
            if verbose and len(front_layer) > 0:
                print(f"\n[Cycle {cycle}] Front Layer Size: {len(front_layer)}")
                
            for node_id in front_layer:
                qubits = self.dag.graph.nodes[node_id]['qubits']
                gate_name = self.dag.graph.nodes[node_id]['name']
                
                if gate_name == 'barrier':
                    self.dag.execute_front_layer_node(node_id)
                    continue
                
                if len(qubits) == 1:
                    if verbose:
                        print(f"  -> [Local] Executing '{gate_name}' on Qubit {qubits[0]} (QPU {self.mapping[qubits[0]]})")
                    self.latency += LATENCY_1Q
                elif len(qubits) == 2:
                    q1, q2 = qubits
                    qpu1, qpu2 = self.mapping[q1], self.mapping[q2]
                    
                    if qpu1 == qpu2:
                        if verbose:
                            print(f"  -> [Local] Executing 2Q '{gate_name}' on Qubits {q1},{q2} (Both on QPU {qpu1})")
                        self.latency += LATENCY_2Q_LOCAL
                    else:
                        if verbose:
                            print(f"  -> [Network] Gate '{gate_name}' blocked: Q{q1} on QPU{qpu1} vs Q{q2} on QPU{qpu2}. Evaluating heuristics...")
                        # Qubits are on different cores -> Require TeleData
                        cost_move_q1 = self.score_move(q1, qpu2, lookahead) + self.score_move(q2, qpu2, lookahead)
                        cost_move_q2 = self.score_move(q1, qpu1, lookahead) + self.score_move(q2, qpu1, lookahead)
                        
                        # Active Deadlock Avoidance
                        if cost_move_q1 >= 10000 and cost_move_q2 >= 10000:
                            self.run_congestion_relief(qpu1 if cost_move_q1 > cost_move_q2 else qpu2, verbose=verbose)
                            # Re-evaluate post-relief
                            cost_move_q1 = self.score_move(q1, qpu2, lookahead) + self.score_move(q2, qpu2, lookahead)
                            cost_move_q2 = self.score_move(q1, qpu1, lookahead) + self.score_move(q2, qpu1, lookahead)
                            
                        # Execute TeleData on the option with the best (lowest) total heuristic cost
                        if cost_move_q1 < cost_move_q2:
                            src_qpu, dst_qpu, moved_q = qpu1, qpu2, q1
                            cost_chosen = cost_move_q1
                        else:
                            src_qpu, dst_qpu, moved_q = qpu2, qpu1, q2
                            cost_chosen = cost_move_q2

                        self.topology.qpus[src_qpu].free_qubit(moved_q)
                        self.topology.qpus[dst_qpu].allocate_qubit(moved_q)
                        self.mapping[moved_q] = dst_qpu
                        teleports_this_cycle.append((moved_q, src_qpu, dst_qpu))
                        if verbose:
                            print(f"      => Routing Qubit {moved_q} from QPU {src_qpu} -> QPU {dst_qpu} (Cost: {cost_chosen:.1f})")
                            
                        hop_latency = self.topology.get_macro_path_latency(src_qpu, dst_qpu)
                        self.latency += LATENCY_TELEDATA_BASE + hop_latency
                        self.epr_consumed += 1
                        self.latency += LATENCY_2Q_LOCAL
                else:
                    raise ValueError(f"Unsupported {len(qubits)}-qubit gate '{gate_name}'. Decompose to 1Q/2Q gates first.")
                        
                self.dag.execute_front_layer_node(node_id)
                
            self.history.append({
                'cycle': cycle,
                'capacities': {k: v.get_capacity_density() for k, v in self.topology.qpus.items()},
                'teleports': teleports_this_cycle
            })
            cycle += 1
                
        return self.latency, self.epr_consumed
