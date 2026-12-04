#!/bin/bash
# Topology-Aware Distributed Quantum Compiler - CLI Wrapper

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "[!] Error: Virtual environment 'venv' not found."
    echo "Please run python -m venv venv and pip install -r requirements.txt"
    exit 1
fi

# Activate virtual environment
source venv/bin/activate

# Add the current directory to PYTHONPATH so src/ module can be found
export PYTHONPATH=$(pwd)

# Pass all bash arguments directly to the python CLI
python3 cli.py "$@"
