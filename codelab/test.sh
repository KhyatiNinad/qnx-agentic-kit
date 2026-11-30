#!/usr/bin/env bash
# End-to-end smoke test for qnx-agentic-kit codelab.
# QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KIT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${KIT_ROOT}"

run_qak() {
  if command -v qak >/dev/null 2>&1; then
    qak "$@"
  else
    python3 -m cli.qak "$@"
  fi
}

echo "=== 1/4: qak doctor --brief ==="
run_qak doctor --brief

echo "=== 2/4: qak install --client claude --dry-run ==="
run_qak install --client claude --dry-run

echo "=== 3/4: qak ledger ==="
run_qak ledger

echo "=== 4/4: bench.runner --dry-run ==="
python3 -m bench.runner --dry-run

echo "=== codelab/test.sh PASSED ==="
