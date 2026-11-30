#!/usr/bin/env sh
# Canonical hook dispatcher for qnx-agentic-kit (H1..H8).
# QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
POLICY_DIR="$SCRIPT_DIR/policy"

HOOK_ID=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --hook)
            HOOK_ID="${2:-}"
            shift 2 || true
            ;;
        --hook=*)
            HOOK_ID="${1#--hook=}"
            shift 1
            ;;
        *)
            if [ -z "$HOOK_ID" ]; then
                HOOK_ID="$1"
            fi
            shift 1
            ;;
    esac
done

case "$HOOK_ID" in
    H1_session_start|h1_session_start|h1|H1) SCRIPT="h1_session_start.py" ;;
    H2_post_edit|h2_post_edit|h2|H2)         SCRIPT="h2_post_edit.py" ;;
    H3_pre_shell|h3_pre_shell|h3|H3)         SCRIPT="h3_pre_shell.py" ;;
    H4_mcp_guard|h4_mcp_guard|h4|H4)         SCRIPT="h4_mcp_guard.py" ;;
    H5_stop_gate|h5_stop_gate|h5|H5)         SCRIPT="h5_stop_gate.py" ;;
    H6_rt_reminder|h6_rt_reminder|h6|H6)     SCRIPT="h6_rt_reminder.py" ;;
    H7_secret_guard|h7_secret_guard|h7|H7)   SCRIPT="h7_secret_guard.py" ;;
    H8_autonomy_guard|h8_autonomy_guard|h8|H8) SCRIPT="h8_autonomy_guard.py" ;;
    *)
        printf '{"decision":"allow","reason":"Unknown hook id: %s"}\n' "$HOOK_ID"
        exit 0
        ;;
esac

if command -v python3 >/dev/null 2>&1; then
    exec python3 "$POLICY_DIR/$SCRIPT" --hook "$HOOK_ID"
elif command -v python >/dev/null 2>&1; then
    exec python "$POLICY_DIR/$SCRIPT" --hook "$HOOK_ID"
else
    printf '{"decision":"warn","reason":"python3 not found; hook %s skipped"}\n' "$HOOK_ID"
    exit 0
fi
