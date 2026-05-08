/**
 * Backend Service Module
 *
 * Provides utility functions for communicating with the Python backend
 * running on port 8080 via the Caddy gateway.
 *
 * IMPORTANT: All API requests use relative paths with ?XTransformPort=8080
 * NEVER use absolute URLs like http://localhost:8080/...
 */

const BACKEND_PORT = 8080

/**
 * Get the backend URL for a given path (for use in Next.js API routes on the server side).
 * On the server side, we can use localhost directly.
 * @param path - The API path (e.g., '/agents', '/health')
 * @returns The full URL for the backend
 */
export function getBackendUrl(path: string): string {
  // Server-side: direct access to the Python backend
  return `http://localhost:${BACKEND_PORT}${path}`
}

/**
 * Get the gateway-proxied URL for a given path (for use on the client side).
 * Uses the XTransformPort query parameter pattern for Caddy gateway routing.
 * @param path - The API path (e.g., 'agents', 'health')
 * @returns The relative URL with XTransformPort query param
 */
export function getGatewayUrl(path: string): string {
  const cleanPath = path.startsWith('/') ? path.slice(1) : path
  return `/${cleanPath}?XTransformPort=${BACKEND_PORT}`
}

/**
 * Fetch wrapper for backend calls from Next.js API routes (server-side).
 * Handles connection errors and returns null if backend is unavailable.
 * @param path - The API path on the backend (e.g., '/health')
 * @param options - Fetch options
 * @returns The Response object, or null if the backend is unreachable
 */
export async function fetchBackend(
  path: string,
  options?: RequestInit
): Promise<Response | null> {
  const url = getBackendUrl(path)
  try {
    const response = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
      signal: options?.signal ?? AbortSignal.timeout(10000), // 10s timeout
    })
    return response
  } catch (_e) {
    // Backend is unreachable — return null so callers can fall back
    return null
  }
}

/**
 * Check if the Python backend is healthy.
 * @returns true if the backend responds to /health, false otherwise
 */
export async function isBackendHealthy(): Promise<boolean> {
  const response = await fetchBackend('/health')
  return response !== null && response.ok
}

/**
 * Fetch the full system status from the backend.
 * @returns The status object, or null if unavailable
 */
export async function fetchSystemStatus(): Promise<Record<string, unknown> | null> {
  const response = await fetchBackend('/status')
  if (!response || !response.ok) return null
  try {
    return await response.json()
  } catch (_e) {
    return null
  }
}

/**
 * Connect to the backend WebSocket for real-time events.
 * Uses socket.io-client with the gateway pattern: io("/?XTransformPort=8080")
 * @param onEvent - Callback for incoming WebSocket events
 * @param onConnect - Callback when connected
 * @param onDisconnect - Callback when disconnected
 * @returns An object with a disconnect function
 */
export async function connectWebSocket(options?: {
  onEvent?: (event: string, data: unknown) => void
  onConnect?: () => void
  onDisconnect?: () => void
}): Promise<{ disconnect: () => void; socket: unknown }> {
  // Only connect on the client side
  if (typeof window === 'undefined') {
    return { disconnect: () => {}, socket: null }
  }

  try {
    const { io } = await import('socket.io-client')

    const socket = io('/', {
      query: { XTransformPort: BACKEND_PORT },
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: 20,
      reconnectionDelay: 2000,
      timeout: 10000,
    })

    socket.on('connect', () => {
      options?.onConnect?.()
    })

    socket.on('disconnect', () => {
      options?.onDisconnect?.()
    })

    socket.on('connect_error', () => {
      options?.onDisconnect?.()
    })

    // Listen for common backend events
    const eventTypes = [
      'agent_status',
      'agent_output',
      'metrics_update',
      'swarm_update',
      'system_status',
      'activity',
    ]

    eventTypes.forEach((eventType) => {
      socket.on(eventType, (data: unknown) => {
        options?.onEvent?.(eventType, data)
      })
    })

    return {
      disconnect: () => {
        socket.disconnect()
      },
      socket,
    }
  } catch (_e) {
    // socket.io-client not available
    return { disconnect: () => {}, socket: null }
  }
}

/**
 * Backend API paths constant for reference
 */
export const BACKEND_PATHS = {
  HEALTH: '/health',
  STATUS: '/status',
  AGENTS: '/agents',
  AGENTS_EXECUTE: '/agents/execute',
  SWARM_LAUNCH: '/swarm/launch',
  SWARM_STATUS: '/swarm/status',
  RAG_SEARCH: '/rag/search',
  RAG_STATS: '/rag/stats',
  MONITOR_DASHBOARD: '/monitor/dashboard',
  MONITOR_METRICS: '/monitor/metrics',
  DEMO_ROAST: '/demo/roast',
  DEMO_TEMPERATURE: '/demo/temperature',
  DEMO_IMAGE: '/demo/image',
  WS: '/ws',
} as const
