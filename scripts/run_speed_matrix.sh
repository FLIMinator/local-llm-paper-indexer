#!/usr/bin/env bash

set -euo pipefail

FOLDER="${1:-data/biorxiv}"
OUT_DIR="${2:-data/benchmarks/speed_matrix}"
BASE_URL="${BASE_URL:-http://localhost:11434}"

python scripts/compare_speed_matrix.py "$FOLDER" \
  --out "$OUT_DIR" \
  --base-url "$BASE_URL" \
  --models llama3.1:latest mistral:latest \
  --word-limits 500 1000