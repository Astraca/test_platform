#!/usr/bin/env bash
# Bounded CPU load generator for manual idle-policy experiments.
# Usage: ./manual_cpu_load.sh <percent-per-worker> <duration-sec> [workers]
set -u

TARGET_PERCENT=${1:-}
DURATION_SEC=${2:-}
WORKERS=${3:-1}

usage() {
  echo "用法: $0 <CPU百分比/worker> <持续秒数> [worker数量]" >&2
  echo "示例: $0 70 90 1" >&2
  exit 2
}

is_integer_or_decimal() {
  [[ "$1" =~ ^[0-9]+([.][0-9]+)?$ ]]
}

[[ -n "$TARGET_PERCENT" && -n "$DURATION_SEC" ]] || usage
is_integer_or_decimal "$TARGET_PERCENT" || usage
[[ "$DURATION_SEC" =~ ^[0-9]+$ && "$DURATION_SEC" -ge 1 && "$DURATION_SEC" -le 1800 ]] || usage
[[ "$WORKERS" =~ ^[1-8]$ ]] || usage

# Keep the manual test bounded and avoid accidentally saturating the host.
if ! awk -v value="$TARGET_PERCENT" 'BEGIN { exit !(value > 0 && value <= 95) }'; then
  usage
fi

if ! command -v yes >/dev/null 2>&1; then
  echo "错误: 找不到 yes 命令" >&2
  exit 1
fi

LOAD_PIDS=()
STOP_REQUESTED=0

cleanup() {
  STOP_REQUESTED=1
  for pid in "${LOAD_PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  for pid in "${LOAD_PIDS[@]}"; do
    wait "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

worker() {
  local percent="$1"
  local duration="$2"
  local busy idle load_pid=""
  worker_cleanup() {
    if [[ -n "$load_pid" ]]; then
      kill "$load_pid" 2>/dev/null || true
      wait "$load_pid" 2>/dev/null || true
    fi
  }
  trap worker_cleanup EXIT INT TERM
  busy=$(awk -v p="$percent" 'BEGIN { printf "%.3f", p / 100 }')
  idle=$(awk -v p="$percent" 'BEGIN { printf "%.3f", 1 - p / 100 }')

  while (( SECONDS < duration )) && (( STOP_REQUESTED == 0 )); do
    yes >/dev/null &
    load_pid=$!
    sleep "$busy"
    kill "$load_pid" 2>/dev/null || true
    wait "$load_pid" 2>/dev/null || true
    if ! awk -v idle="$idle" 'BEGIN { exit !(idle > 0) }'; then
      sleep "$idle"
    fi
  done
}

echo "CPU负载开始：每个 worker ${TARGET_PERCENT}%｜worker ${WORKERS}｜持续 ${DURATION_SEC}s"
for ((index = 0; index < WORKERS; index++)); do
  worker "$TARGET_PERCENT" "$DURATION_SEC" &
  LOAD_PIDS+=("$!")
done

wait
echo "CPU负载结束"
