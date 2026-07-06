#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d node_modules ]; then
  echo "Installing npm dependencies..."
  npm install
fi

echo "Starting frontend on http://localhost:5173 ..."
echo "(Proxying /api → http://localhost:8080)"
echo "(Ctrl+C to stop)"
echo ""

npm run dev
