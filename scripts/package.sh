#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="$(basename "$ROOT")"
PARENT="$(dirname "$ROOT")"
OUT_DIR="${1:-$HOME}"
ZIP="$OUT_DIR/RCA_BOT_CDK_V8.zip"
TAR="$OUT_DIR/RCA_BOT_CDK_V8.tar.gz"
SHA="$OUT_DIR/RCA_BOT_CDK_V8.sha256"

cd "$PARENT"

python3 << PY
import zipfile
from pathlib import Path

root = Path("$NAME")
out = Path("$ZIP")
exclude_dirs = {"cdk.out", ".venv", "node_modules", "__pycache__", ".git", ".cursor", ".pytest_cache", "dist", ".vite"}
exclude_files = {"frontend_logs.log"}

def skip(rel: Path) -> bool:
    if set(rel.parts) & exclude_dirs:
        return True
    if rel.name.endswith(".pyc"):
        return True
    if rel.name in exclude_files:
        return True
    return False

with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for path in sorted(root.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(root.parent)
        if skip(rel.relative_to(root.name)):
            continue
        zf.write(path, rel.as_posix())
print(f"zip: {out} ({out.stat().st_size} bytes)")
PY

tar czf "$TAR" \
  --exclude="${NAME}/cdk.out" \
  --exclude="${NAME}/.venv" \
  --exclude="${NAME}/backend/.venv" \
  --exclude="${NAME}/frontend/node_modules" \
  --exclude="${NAME}/frontend/dist" \
  --exclude="${NAME}/frontend/.vite" \
  --exclude='*__pycache__*' \
  --exclude='*.pyc' \
  --exclude="${NAME}/.cursor" \
  --exclude="${NAME}/.git" \
  --exclude="${NAME}/frontend/frontend_logs.log" \
  "$NAME"

sha256sum "$ZIP" "$TAR" > "$SHA"
echo "tar: $TAR ($(du -h "$TAR" | cut -f1))"
echo "checksums: $SHA"
unzip -t "$ZIP" | tail -1
