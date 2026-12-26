#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
unset DATABASE_URL TEST_DATABASE_URL LLM_API_KEY EMBEDDINGS RATE_LIMIT
echo "== 1/4 Python packages"; python -m pip install -q -r requirements.txt faiss-cpu numpy
echo "== 2/4 Backend tests"; python -m pytest -q
echo "== 3/4 Evaluation"; python evaluations/run.py
echo "== 4/4 Web build"
if command -v npm >/dev/null; then (cd web && npm ci --no-fund && npm run build); else echo "SKIPPED: install Node.js to test the Next.js app"; fi
echo "DONE"
