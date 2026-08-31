#!/bin/bash
# Runs inside the desktop session and waits for a runner-specific control file.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
CONTROL_ROOT=${SESSION_SCRIPTS_CONTROL_ROOT:-/tmp/session-scripts-cpu}
RUNNER_ID=${SESSION_SCRIPTS_RUNNER_ID:-$$}
RUNNER_TIMEOUT_SEC=${SESSION_SCRIPTS_RUNNER_TIMEOUT_SEC:-600}
READY_DIR="$CONTROL_ROOT/ready"
COMMAND_DIR="$CONTROL_ROOT/commands"
READY_FILE="$READY_DIR/$RUNNER_ID.env"
COMMAND_FILE="$COMMAND_DIR/$RUNNER_ID.env"
ARMED_FILE="$COMMAND_DIR/next.env"

mkdir -p "$READY_DIR" "$COMMAND_DIR"
umask 077
printf 'runner_id=%s\npid=%s\nppid=%s\ndisplay=%s\nstarted_at=%s\n' \
  "$RUNNER_ID" "$$" "$PPID" "${DISPLAY:-}" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$READY_FILE"

deadline=$((SECONDS + RUNNER_TIMEOUT_SEC))
while [ ! -f "$COMMAND_FILE" ]; do
  # A pre-armed command avoids an SSH round trip after a short-lived session starts.
  # mv is atomic on this directory, so at most one runner can claim the command.
  if [ -f "$ARMED_FILE" ] && mv "$ARMED_FILE" "$COMMAND_FILE" 2>/dev/null; then
    break
  fi
  if [ "$SECONDS" -ge "$deadline" ]; then
    exit 0
  fi
  sleep 1
done

run_id=
target_percent=
duration_sec=
workers=1
while IFS='=' read -r key value; do
  case "$key" in
    run_id) run_id=$value ;;
    target_percent) target_percent=$value ;;
    duration_sec) duration_sec=$value ;;
    workers) workers=$value ;;
  esac
done < "$COMMAND_FILE"

case "$run_id" in
  ''|*[!A-Za-z0-9_-]*) exit 2 ;;
esac
case "$target_percent" in
  ''|*[!0-9.]*) exit 2 ;;
esac
case "$duration_sec" in
  ''|*[!0-9]*) exit 2 ;;
esac
case "$workers" in
  ''|*[!0-9]*) exit 2 ;;
esac

exec python3 "$SCRIPT_DIR/cpu_load.py" \
  --run-id "$run_id" \
  --target-percent "$target_percent" \
  --duration-sec "$duration_sec" \
  --workers "$workers" \
  --state-path "$CONTROL_ROOT/runs/$run_id.json"
