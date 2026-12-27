#!/usr/bin/env bash
# Start Switchboard Design Studio (API + built React app) on http://127.0.0.1:8000
# Optional: PORT=8010 ./run.sh   |   ./run.sh --mcp   (stdio MCP server)
set -euo pipefail
cd "$(dirname "$0")"

if [ "${1:-}" = "--mcp" ]; then
  export PYTHONPATH="$PWD/backend${PYTHONPATH:+:$PYTHONPATH}"
  exec .venv/bin/python -m app.mcp_server
fi

if [ ! -x .venv/bin/python ]; then
  echo "Creating Python virtual environment…"
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements-dev.txt
fi

if [ ! -f web/dist/index.html ]; then
  echo "Building frontend…"
  (cd web && npm install --no-audit --no-fund && npm run build)
fi

echo "Switchboard Design Studio → http://127.0.0.1:${PORT:-8000}"
exec .venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port "${PORT:-8000}"
