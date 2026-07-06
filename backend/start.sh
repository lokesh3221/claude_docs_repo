#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

VENV=".venv"

if [ ! -d "$VENV" ]; then
  echo "Creating virtual environment..."
  python3 -m venv "$VENV"
fi

source "$VENV/bin/activate"

echo "Installing dependencies..."
pip install -r requirements.txt -q

echo ""
echo "Starting backend on http://localhost:8080 ..."
echo "(Ctrl+C to stop)"
echo ""

AWS_REGION="${AWS_REGION:-ap-south-1}" python app.py
