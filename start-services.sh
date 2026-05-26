#!/bin/bash
# Start AI Mission Control services
# Properly handles cleanup when the terminal window is closed.

# Get the directory of this script
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"

# ── Process group cleanup ────────────────────────────────────────────────────
# Store PIDs so we can kill them on exit (even if window is closed)
BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
    echo ""
    echo "Shutting down services..."
    # Kill backend
    if [ -n "$BACKEND_PID" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
        echo "Stopping backend (PID: $BACKEND_PID)..."
        kill -TERM "$BACKEND_PID" 2>/dev/null
    fi
    # Kill frontend
    if [ -n "$FRONTEND_PID" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
        echo "Stopping frontend (PID: $FRONTEND_PID)..."
        kill -TERM "$FRONTEND_PID" 2>/dev/null
    fi
    # Kill any remaining orphan processes
    pkill -f "uvicorn app.main" 2>/dev/null
    pkill -f "next dev" 2>/dev/null
    echo "All services stopped."
    exit 0
}

# Trap SIGINT (Ctrl+C), SIGTERM (window close), and EXIT
trap cleanup SIGINT SIGTERM EXIT

# ── Kill stale processes from previous runs ──────────────────────────────────
echo "Cleaning up any stale processes..."
pkill -f "uvicorn app.main" 2>/dev/null
pkill -f "next dev" 2>/dev/null
sleep 1

# ── Start Python backend ─────────────────────────────────────────────────────
echo "Starting Python backend..."
cd "$BASE_DIR/mini-services/ai-engine" || exit 1
source venv/bin/activate
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8080 --reload &
BACKEND_PID=$!
echo "Backend PID: $BACKEND_PID"

# Wait for backend to be ready (max 30 seconds)
echo "Waiting for backend to be ready..."
READY=0
for i in {1..15}; do
    if curl -s http://localhost:8080/health >/dev/null 2>&1; then
        echo "Backend ready!"
        READY=1
        break
    fi
    sleep 2
done

if [ $READY -eq 0 ]; then
    echo "⚠️  Backend did not become ready in 30s — it may still be initializing."
    echo "    Check logs for errors. Continuing to start frontend anyway..."
fi

# ── Start Next.js frontend ───────────────────────────────────────────────────
echo "Starting Next.js frontend..."
cd "$BASE_DIR" || exit 1
npm run dev &
FRONTEND_PID=$!
echo "Frontend PID: $FRONTEND_PID"

echo ""
echo "✅ Both services started!"
echo "   Backend:  http://localhost:8080"
echo "   Frontend: http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop all services."
echo ""

# Keep this script alive so the trap fires on exit
wait
