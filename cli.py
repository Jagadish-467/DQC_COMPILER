import argparse
import sys
from src.circuit_parser import generate_benchmark_circuit, ingest_qasm, circuit_to_networkx
from src.dag_manager import DAGManager
from src.topology import NetworkTopology
from src.scheduler import LookaheadGreedyScheduler
from src.simulator import BaselineScheduler
from src.animator import animate_execution

def main():
    parser = argparse.ArgumentParser(description="Topology-Aware Distributed Quantum Compiler")
    parser.add_argument('--file', type=str, help='Path to custom .qasm file to route.')
    parser.add_argument('--benchmark', action='store_true', help='Run QFT-16 baseline comparison.')
    parser.add_argument('--verbose', action='store_true', help='Print cycle-by-cycle routing trace.')
    parser.add_argument('--animate', action='store_true', help='Generate execution_trace.gif animation.')
    
    args = parser.parse_args()
    
    if args.file:
        print(f"[*] Ingesting custom circuit from {args.file}...")
        try:
            circuit = ingest_qasm(args.file)
        except Exception as e:
            print(f"[!] Failed to parse QASM: {e}")
            sys.exit(1)
    else:
        print("[*] Generating default 16-qubit QFT benchmark circuit...")
        circuit = generate_benchmark_circuit(16)
        
    print("[*] Parsing into logical DAG with BFS enrichment...")
    nx_graph = circuit_to_networkx(circuit)
    num_qubits = circuit.num_qubits
    
    if args.benchmark:
        print("\n--- Executing Network-Blind Baseline Router ---")
        baseline_dag = DAGManager(nx_graph)
        baseline_scheduler = BaselineScheduler(baseline_dag, num_qubits)
        base_latency, base_epr = baseline_scheduler.run()
        print(f"   -> Baseline Latency Makespan: {base_latency} ns")
        print(f"   -> Baseline EPR Consumed: {base_epr} pairs")
        
    print("\n--- Executing Topology-Aware Lookahead Greedy Scheduler ---")
    smart_dag = DAGManager(nx_graph)
    topology = NetworkTopology()
    smart_scheduler = LookaheadGreedyScheduler(smart_dag, topology, num_qubits)
    
    smart_latency, smart_epr = smart_scheduler.run(verbose=args.verbose)
    print(f"   -> Topology-Aware Latency Makespan: {smart_latency} ns")
    print(f"   -> Topology-Aware EPR Consumed: {smart_epr} pairs")
    
    if args.benchmark:
        latency_reduction = ((base_latency - smart_latency) / base_latency) * 100 if base_latency > 0 else 0.0
        epr_reduction = ((base_epr - smart_epr) / base_epr) * 100 if base_epr > 0 else 0.0
        print(f"\n[+] Optimization Results:")
        print(f"    Latency Reduced by: {latency_reduction:.1f}%")
        print(f"    EPR Consumption Reduced by: {epr_reduction:.1f}%")
        
    if args.animate:
        animate_execution(smart_scheduler.history, 'execution_trace.gif')

if __name__ == "__main__":
    main()
