#!/bin/sh
# Container entry point: seed the SQLite file if it is not there yet, then
# serve the API and the built front end from one uvicorn process on $PORT.
set -eu

DB_FILE="${CPW_DB:-data/workbench.db}"

if [ ! -f "$DB_FILE" ]; then
  echo "[start] $DB_FILE not found - seeding it from data/demo/*.json"
  python3 seed.py
else
  echo "[start] $DB_FILE already present - keeping the existing data"
fi

echo "[start] serving on 0.0.0.0:${PORT:-8000}"
exec uvicorn app.serve:app --host 0.0.0.0 --port "${PORT:-8000}"
