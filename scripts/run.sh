#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

python3 -m pip install -r requirements.txt
if [[ ! -d web/node_modules ]]; then
  (cd web && npm install)
fi
(cd web && npm run build)

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8787}"
echo "Terms Court -> http://${HOST}:${PORT}"
exec python3 -c "from terms_court.server import serve; serve('${HOST}', ${PORT})"
