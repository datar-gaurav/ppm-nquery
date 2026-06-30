#!/usr/bin/env bash
# Stop services started by run.sh.
set -uo pipefail
cd "$(dirname "$0")"

for svc in demo_apis orchestrator; do
  pidfile=".run/$svc.pid"
  if [[ -f "$pidfile" ]]; then
    pid="$(cat "$pidfile")"
    if kill "$pid" 2>/dev/null; then
      echo "Stopped $svc (pid $pid)"
    fi
    rm -f "$pidfile"
  fi
done
