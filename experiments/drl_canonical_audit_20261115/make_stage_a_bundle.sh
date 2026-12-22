#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || "$1" != /* ]]; then
  echo "usage: $0 ABSOLUTE_NEW_TGZ_PATH" >&2
  exit 2
fi
archive="$1"
if [[ -e "$archive" || -e "$archive.sha256" ]]; then
  echo "refusing to overwrite existing bundle or checksum" >&2
  exit 2
fi

project_root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$project_root"
python experiments/drl_canonical_audit_20261115/verify_sources.py

tar \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='*.pt' \
  --exclude='*.pth' \
  --exclude='*.log' \
  --exclude='.DS_Store' \
  -czf "$archive" \
  experiments/drl_canonical_audit_20261115 \
  experiments/evaluation_alignment_20261103/snapshot \
  experiments/dispatch_clock_fix_20261106 \
  experiments/hard4_speed_20261106 \
  experiments/hard4_lns_20261106

python - "$archive" <<'PY'
from hashlib import sha256
from pathlib import Path
import sys

path = Path(sys.argv[1])
digest = sha256(path.read_bytes()).hexdigest()
Path(str(path) + ".sha256").write_text(f"{digest}  {path.name}\n", encoding="utf-8")
print(f"BUNDLE {path} bytes={path.stat().st_size} sha256={digest}")
PY
