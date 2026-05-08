# Task: Connect Next.js Frontend to Python Backend (Port 8080)

## Summary

Connected the Next.js frontend at `/home/z/my-project/` to a Python backend running on port 8080, with graceful fallback to simulated/local AI when the backend is unavailable.

## Files Created

1. **`/home/z/my-project/src/services/backend.ts`** — Backend service module
   - `getBackendUrl(path)` → Returns `http://localhost:8080${path}` for server-side use
   - `getGatewayUrl(path)` → Returns relative URL with `?XTransformPort=8080` for client-side use
   - `fetchBackend(path, options)` → Fetch wrapper with 10s timeout, returns `null` on failure for graceful fallback
   - `isBackendHealthy()` → Health check against `/health`
   - `fetchSystemStatus()` → Fetches `/status` endpoint
   - `connectWebSocket()` → Async function that connects to socket.io using `io("/?XTransformPort=8080")` pattern, listens for `agent_status`, `agent_output`, `metrics_update`, `swarm_update`, `system_status`, and `activity` events
   - `BACKEND_PATHS` — Constants for all backend API paths

## Files Modified

2. **`/home/z/my-project/src/stores/mission-store.ts`** — Added backend connection state
   - Added `backendConnected: boolean` + `setBackendConnected()` — Tracks whether Python backend is reachable
   - Added `backendStatus: Record<string, unknown> | null` + `setBackendStatus()` — Stores latest backend status payload
   - Preserved existing `wsConnected` / `setWsConnected` for WebSocket state

3. **`/home/z/my-project/src/app/api/agent/route.ts`** — Proxies to Python backend
   - POST: Tries `fetchBackend('/agents/execute')` first, then falls back to z-ai-web-dev-sdk, then static responses
   - GET: Tries `fetchBackend('/agents')` first, then falls back to static agent list
   - All responses from backend include `source: 'python-backend'` field

4. **`/home/z/my-project/src/app/api/monitor/route.ts`** — Proxies to Python backend
   - GET: Tries `fetchBackend('/monitor/dashboard')` first, then falls back to simulated dashboard data

5. **`/home/z/my-project/src/app/api/rag/search/route.ts`** — Proxies to Python backend
   - POST: Tries `fetchBackend('/rag/search')` first, then falls back to z-ai-web-dev-sdk, then local knowledge base

6. **`/home/z/my-project/src/app/api/demo/roast/route.ts`** — Proxies to Python backend
   - POST: Tries `fetchBackend('/demo/roast')` first, then falls back to z-ai-web-dev-sdk, then static roasts

7. **`/home/z/my-project/src/app/api/demo/temperature/route.ts`** — Proxies to Python backend
   - POST: Tries `fetchBackend('/demo/temperature')` first, then falls back to z-ai-web-dev-sdk, then simulated responses

8. **`/home/z/my-project/src/app/api/demo/image/route.ts`** — Proxies to Python backend
   - POST: Tries `fetchBackend('/demo/image')` first, then falls back to z-ai-web-dev-sdk, then SVG placeholder

9. **`/home/z/my-project/src/app/page.tsx`** — Main page with real backend integration
   - On mount: Checks backend health via `/api/monitor`, logs connection status
   - WebSocket: Connects via `connectWebSocket()` with handlers for `agent_status`, `agent_output`, `metrics_update`, `activity`, and `system_status` events
   - Metrics: Fetches real metrics from `/api/monitor` every 2s when backend is connected; uses simulated metrics as fallback
   - Agent activity: Only runs simulated agent progression when backend is NOT connected; real events come via WebSocket when connected
   - Backend polling: Health check every 30s to detect backend coming online/offline
   - Cleanup: Properly disconnects WebSocket and clears intervals on unmount

## Key Design Decisions

- **Three-tier fallback**: Python backend → z-ai-web-dev-sdk → static/simulated data
- **Graceful degradation**: App works fully without Python backend, falls back automatically
- **No absolute URLs**: All client-side requests use relative paths; server-side API routes use `http://localhost:8080` internally
- **WebSocket via gateway**: Uses `io("/?XTransformPort=8080")` pattern per Caddy gateway requirements
- **Async WebSocket**: `connectWebSocket()` returns a Promise for clean async/await usage
- **Lint clean**: All files pass ESLint with no errors
