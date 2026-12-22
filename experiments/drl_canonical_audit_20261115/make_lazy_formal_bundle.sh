#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 1 || "$1" != /* ]]; then
  echo "usage: $0 ABSOLUTE_NEW_TGZ_PATH" >&2
  exit 2
fi
archive="$1"
[[ ! -e "$archive" && ! -e "$archive.sha256" ]] || { echo "refusing overwrite" >&2; exit 2; }
project_root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$project_root"
python experiments/drl_canonical_audit_20261115/verify_lazy_sources.py
python experiments/drl_canonical_audit_20261115/verify_lazy_formal_sources.py
tar \
  --exclude='experiments/drl_canonical_audit_20261115/remote_evidence' \
  --exclude='__pycache__' --exclude='*.pyc' --exclude='*.pt' --exclude='*.pth' \
  --exclude='*.log' --exclude='*.tgz' --exclude='.DS_Store' \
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
p=Path(sys.argv[1]); digest=sha256(p.read_bytes()).hexdigest()
Path(str(p)+'.sha256').write_text(f'{digest}  {p.name}\n')
print(f'FORMAL BUNDLE {p} bytes={p.stat().st_size} sha256={digest}')
PY
