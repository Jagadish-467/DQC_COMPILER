#!/bin/bash

echo "[*] Starting DQC Compiler Web Application..."

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "[!] Error: Virtual environment 'venv' not found."
    exit 1
fi

# 1. Start FastAPI Backend in background
echo "[*] Starting FastAPI Backend on port 8000..."
source venv/bin/activate
export PYTHONPATH=$(pwd)
uvicorn app:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

# 2. Start Vite Frontend
echo "[*] Starting Vite Frontend..."
cd web
npm run dev &
FRONTEND_PID=$!

# Handle shutdown gracefully
cleanup() {
    echo ""
    echo "[*] Shutting down servers..."
    kill $BACKEND_PID
    kill $FRONTEND_PID
    exit 0
}

trap cleanup SIGINT SIGTERM

echo "[*] Servers are running. Press Ctrl+C to stop."
wait
