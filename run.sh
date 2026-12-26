#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
for port in 8000 8501 3000; do
  if lsof -ti "tcp:$port" -sTCP:LISTEN >/dev/null 2>&1; then echo "Port $port is busy. Stop the old server (Ctrl+C) and retry."; exit 1; fi
done
python -m pip install -q -r requirements.txt
if [ -f supportiq.db ]; then cp supportiq.db "supportiq.backup-$(date +%H%M%S).db"; fi
alembic upgrade head
python scripts/demo_user.py
python scripts/seed_demo.py
trap 'kill $(jobs -p) 2>/dev/null' EXIT
uvicorn app.main:app --app-dir backend &
streamlit run frontend/streamlit_app.py --server.headless true --server.address 127.0.0.1 &
if command -v npm >/dev/null; then
  (cd web && { [ -d node_modules ] || npm ci --no-fund; } && exec npm run dev) &
fi
sleep 5
printf '\nAPI docs   http://127.0.0.1:8000/docs\nStreamlit  http://localhost:8501\nWeb app    http://localhost:3000\nPress Ctrl+C to stop all.\n\n'
wait
