#!/bin/bash
# Start AI Mission Control services

# Kill existing processes
pkill -f "uvicorn app.main" 2>/dev/null
sleep 1

# Start Python backend
cd /home/z/my-project/mini-services/ai-engine
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8080 &
echo "Backend PID: $!"

# Wait for backend to be ready
for i in {1..10}; do
    if curl -s http://localhost:8080/health > /dev/null 2>&1; then
        echo "Backend ready!"
        break
    fi
    sleep 2
done

# Start Next.js frontend
cd /home/z/my-project
bun run dev &
echo "Frontend PID: $!"

echo "Both services started!"
