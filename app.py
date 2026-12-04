from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import io
import contextlib
import base64
import os
import tempfile

from src.circuit_parser import generate_benchmark_circuit, ingest_qasm_str, circuit_to_networkx
from src.dag_manager import DAGManager
from src.topology import NetworkTopology
from src.scheduler import LookaheadGreedyScheduler
from src.simulator import BaselineScheduler
from src.animator import animate_execution

app = FastAPI(title="DQC Compiler API")

# Enable CORS for the Vite frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class CompileRequest(BaseModel):
    qasm: str = ""
    benchmark: bool = False
    verbose: bool = False
    animate: bool = False


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "DQC Compiler API"}


@app.post("/api/compile")
async def compile_circuit(request: CompileRequest):
    # Capture stdout
    stdout_capture = io.StringIO()
    with contextlib.redirect_stdout(stdout_capture):
        try:
            if request.qasm and request.qasm.strip():
                print("[*] Ingesting custom circuit...")
                circuit = ingest_qasm_str(request.qasm)
            else:
                print("[*] Generating default 16-qubit QFT benchmark circuit...")
                circuit = generate_benchmark_circuit(16)
                
            print("[*] Parsing into logical DAG with BFS enrichment...")
            nx_graph = circuit_to_networkx(circuit)
            num_qubits = circuit.num_qubits
            gate_count = nx_graph.number_of_nodes()
            
            base_latency, base_epr = 0, 0
            if request.benchmark:
                print("\n--- Executing Network-Blind Baseline Router ---")
                baseline_dag = DAGManager(nx_graph)
                baseline_scheduler = BaselineScheduler(baseline_dag, num_qubits)
                base_latency, base_epr = baseline_scheduler.run()
                print(f"   -> Baseline Latency Makespan: {base_latency} ns")
                print(f"   -> Baseline EPR Consumed: {base_epr} pairs")
                
            print("\n--- Executing Topology-Aware Lookahead Greedy Scheduler ---")
            smart_dag = DAGManager(nx_graph)
            topology = NetworkTopology(num_qubits)
            smart_scheduler = LookaheadGreedyScheduler(smart_dag, topology, num_qubits)
            
            smart_latency, smart_epr = smart_scheduler.run(verbose=request.verbose)
            print(f"   -> Topology-Aware Latency Makespan: {smart_latency} ns")
            print(f"   -> Topology-Aware EPR Consumed: {smart_epr} pairs")
            
            latency_reduction, epr_reduction = 0.0, 0.0
            if request.benchmark:
                latency_reduction = ((base_latency - smart_latency) / base_latency) * 100 if base_latency > 0 else 0.0
                epr_reduction = ((base_epr - smart_epr) / base_epr) * 100 if base_epr > 0 else 0.0
                print(f"\n[+] Optimization Results:")
                print(f"    Latency Reduced by: {latency_reduction:.1f}%")
                print(f"    EPR Consumption Reduced by: {epr_reduction:.1f}%")
                
            gif_base64 = None
            if request.animate:
                tmp_gif = tempfile.NamedTemporaryFile(suffix=".gif", delete=False)
                gif_path = tmp_gif.name
                tmp_gif.close()
                try:
                    animate_execution(smart_scheduler.history, gif_path)
                    if os.path.exists(gif_path):
                        with open(gif_path, 'rb') as f:
                            gif_base64 = base64.b64encode(f.read()).decode('utf-8')
                finally:
                    if os.path.exists(gif_path):
                        os.remove(gif_path)
                        
        except (ValueError, MemoryError) as e:
            print(f"[!] Validation Error: {str(e)}")
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            print(f"[!] Error: {str(e)}")
            raise HTTPException(status_code=500, detail=str(e))
            
    return {
        "logs": stdout_capture.getvalue(),
        "metrics": {
            "num_qubits": num_qubits,
            "gate_count": gate_count,
            "cycles": len(smart_scheduler.history),
            "base_latency": base_latency if request.benchmark else None,
            "base_epr": base_epr if request.benchmark else None,
            "smart_latency": smart_latency,
            "smart_epr": smart_epr,
            "latency_reduction": latency_reduction if request.benchmark else None,
            "epr_reduction": epr_reduction if request.benchmark else None,
        },
        "history": smart_scheduler.history,
        "animation": gif_base64
    }
