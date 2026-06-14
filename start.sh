#!/usr/bin/env bash
#
# start.sh — 一键启动 Quality Test Platform 前后端
#
# 用法:
#   ./start.sh              # 前台启动，Ctrl+C 停止所有服务
#   ./start.sh --build      # 首次运行：安装依赖后再启动
#
# 后端地址: http://localhost:8000
# 前端地址: http://localhost:5173
# API 文档: http://localhost:8000/docs
#

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

# ── 清理函数 ───────────────────────────────────────────────────────────────

cleanup() {
    echo ""
    echo "[start.sh] 正在停止服务..."
    if [ -n "${BACKEND_PID:-}" ]; then
        kill "$BACKEND_PID" 2>/dev/null || true
        wait "$BACKEND_PID" 2>/dev/null || true
    fi
    if [ -n "${FRONTEND_PID:-}" ]; then
        kill "$FRONTEND_PID" 2>/dev/null || true
        wait "$FRONTEND_PID" 2>/dev/null || true
    fi
    echo "[start.sh] 已停止所有服务。"
}
trap cleanup EXIT INT TERM

# ── 依赖安装（可选） ────────────────────────────────────────────────────────

if [ "${1:-}" = "--build" ]; then
    echo "[start.sh] 安装后端依赖..."
    cd "$BACKEND_DIR"
    uv sync
    echo "[start.sh] 安装前端依赖..."
    cd "$FRONTEND_DIR"
    npm install
fi

# ── 检查必要工具 ────────────────────────────────────────────────────────────

command -v uv >/dev/null 2>&1 || { echo "[start.sh] 错误: 未找到 uv，请先安装 https://docs.astral.sh/uv/"; exit 1; }
command -v node >/dev/null 2>&1 || { echo "[start.sh] 错误: 未找到 Node.js，请先安装 https://nodejs.org/"; exit 1; }

# ── 释放已占用端口 ──────────────────────────────────────────────────────────

_existing_backend=$(ss -tlnp "sport = :${BACKEND_PORT}" 2>/dev/null | grep -oP 'pid=\K\d+' | head -1 || true)
if [ -n "${_existing_backend}" ]; then
    echo "[start.sh] 端口 ${BACKEND_PORT} 被 pid ${_existing_backend} 占用，正在释放..."
    kill "$_existing_backend" 2>/dev/null || true
    sleep 1
fi

_existing_frontend=$(ss -tlnp "sport = :${FRONTEND_PORT}" 2>/dev/null | grep -oP 'pid=\K\d+' | head -1 || true)
if [ -n "${_existing_frontend}" ]; then
    echo "[start.sh] 端口 ${FRONTEND_PORT} 被 pid ${_existing_frontend} 占用，正在释放..."
    kill "$_existing_frontend" 2>/dev/null || true
    sleep 1
fi

# ── 启动后端 ────────────────────────────────────────────────────────────────

echo "[start.sh] 启动后端 (FastAPI) 于 http://localhost:${BACKEND_PORT} ..."
cd "$BACKEND_DIR"
uv run uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" --reload &
BACKEND_PID=$!

# ── 启动前端 ────────────────────────────────────────────────────────────────

echo "[start.sh] 启动前端 (Vite) 于 http://localhost:${FRONTEND_PORT} ..."
cd "$FRONTEND_DIR"
npm run dev -- --port "$FRONTEND_PORT" &
FRONTEND_PID=$!

# ── 等待就绪 ────────────────────────────────────────────────────────────────

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║     Quality Test Platform                            ║"
echo "╠══════════════════════════════════════════════════════╣"
echo "║  前端:    http://localhost:${FRONTEND_PORT}                       ║"
echo "║  后端:    http://localhost:${BACKEND_PORT}                       ║"
echo "║  API 文档: http://localhost:${BACKEND_PORT}/docs                  ║"
echo "║  Health:   http://localhost:${BACKEND_PORT}/health                ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""
echo "[start.sh] 按 Ctrl+C 停止所有服务。"

# 等待任意子进程退出
wait -n "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
