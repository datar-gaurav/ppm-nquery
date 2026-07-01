#!/usr/bin/env bash
# Start both services locally (demo APIs on :8001, orchestrator + UI on :8000).
set -euo pipefail
cd "$(dirname "$0")"

mkdir -p .run

if [ -x .venv/bin/uvicorn ]; then
  UVICORN=.venv/bin/uvicorn
else
  UVICORN=uvicorn
fi

echo "Starting demo APIs on :8001 ..."
"$UVICORN" demo_apis.main:app --port 8001 --host 0.0.0.0 > .run/demo_apis.log 2>&1 &
echo $! > .run/demo_apis.pid

echo "Starting orchestrator + UI on :8000 ..."
"$UVICORN" orchestrator.main:app --port 8000 --host 0.0.0.0 > .run/orchestrator.log 2>&1 &
echo $! > .run/orchestrator.pid

sleep 1
echo
echo "  Chat UI:        http://localhost:8000/"
echo "  Demo API docs:  http://localhost:8001/docs"
echo
echo "Logs in ./.run/*.log   ·   stop with ./stop.sh"
