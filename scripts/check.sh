#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -x "$ROOT_DIR/backend/.venv/bin/ruff" && -x "$ROOT_DIR/backend/.venv/bin/pytest" ]]; then
  RUFF="$ROOT_DIR/backend/.venv/bin/ruff"
  PYTEST="$ROOT_DIR/backend/.venv/bin/pytest"
elif command -v uv >/dev/null 2>&1; then
  RUFF="uv run --project backend ruff"
  PYTEST="uv run --project backend pytest"
else
  RUFF="ruff"
  PYTEST="pytest"
fi

echo "==> Running ruff check backend"
$RUFF check backend

echo "==> Running ruff check pipelines"
$RUFF check pipelines

echo "==> Running pytest backend/tests"
PYTHONPATH="$ROOT_DIR/backend${PYTHONPATH:+:$PYTHONPATH}" $PYTEST backend/tests
