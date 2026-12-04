import sys
import matplotlib.pyplot as plt
from src.circuit_parser import generate_benchmark_circuit, circuit_to_networkx
from src.dag_manager import DAGManager
from src.topology import NetworkTopology
from src.scheduler import LookaheadGreedyScheduler
from src.simulator import BaselineScheduler

def main():
    print("--- DQC Compiler Execution Pipeline ---")
    
    num_qubits = 16
    print(f"1. Generating {num_qubits}-qubit Quantum Fourier Transform benchmark circuit...")
    circuit = generate_benchmark_circuit(num_qubits)
    
    print("2. Parsing into logical DAG with BFS enrichment...")
    nx_graph = circuit_to_networkx(circuit)
    
    print("\n3. Executing Network-Blind Baseline Router...")
    # Run Baseline
    baseline_dag = DAGManager(nx_graph)
    baseline_scheduler = BaselineScheduler(baseline_dag, num_qubits)
    base_latency, base_epr = baseline_scheduler.run()
    print(f"   -> Baseline Latency Makespan: {base_latency} ns")
    print(f"   -> Baseline EPR Consumed: {base_epr} pairs")
    
    print("\n4. Executing Topology-Aware Lookahead Greedy Scheduler...")
    # Run Topology-Aware
    smart_dag = DAGManager(nx_graph)
    topology = NetworkTopology(num_qubits)
    smart_scheduler = LookaheadGreedyScheduler(smart_dag, topology, num_qubits)
    smart_latency, smart_epr = smart_scheduler.run()
    
    print(f"   -> Topology-Aware Latency Makespan: {smart_latency} ns")
    print(f"   -> Topology-Aware EPR Consumed: {smart_epr} pairs")
    
    latency_reduction = ((base_latency - smart_latency) / base_latency) * 100
    epr_reduction = ((base_epr - smart_epr) / base_epr) * 100
    print(f"\n[+] Optimization Results:")
    print(f"    Latency Reduced by: {latency_reduction:.1f}%")
    print(f"    EPR Consumption Reduced by: {epr_reduction:.1f}%")
    
    print("\n5. Generating Performance Artifact (prototype_benchmark.png)...")
    labels = ['Baseline Router', 'Topology-Aware Router']
    latency_data = [base_latency, smart_latency]
    epr_data = [base_epr, smart_epr]
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 5))
    
    # Latency Chart
    ax1.bar(labels, latency_data, color=['red', 'green'])
    ax1.set_title('Total Latency Makespan (ns)')
    ax1.set_ylabel('Time (ns)')
    
    # EPR Chart
    ax2.bar(labels, epr_data, color=['orange', 'blue'])
    ax2.set_title('Total EPR Pairs Consumed')
    ax2.set_ylabel('EPR Pairs')
    
    plt.tight_layout()
    plt.savefig('prototype_benchmark.png')
    print("   -> Artifact saved successfully to prototype_benchmark.png")

if __name__ == "__main__":
    main()
