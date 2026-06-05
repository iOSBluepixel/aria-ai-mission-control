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
      signal: options?.signal ?? AbortSignal.timeout(120000), // 120s timeout — Heavy models take time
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
}): Promise<{ disconnect: () => void; socket: any }> {
  // Only connect on the client side
  if (typeof window === 'undefined') {
    return { disconnect: () => {}, socket: null }
  }

  try {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.host
    const hostname = window.location.hostname
    const isLocal = !hostname || hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '[::1]' || hostname.startsWith('192.168.') || hostname.startsWith('10.') || hostname.startsWith('172.')
    const wsUrls = isLocal ? [
      // Direct backend path using resolved host
      `${protocol}//${hostname || 'localhost'}:${BACKEND_PORT}/ws`,
      // Direct backend path using 127.0.0.1 (forces IPv4 to match uvicorn bind)
      `${protocol}//127.0.0.1:${BACKEND_PORT}/ws`,
      // Caddy gateway path, used when the app is opened through port 81.
      `${protocol}//${host}/ws?XTransformPort=${BACKEND_PORT}`,
    ] : [
      // Caddy gateway path, used when the app is opened through port 81.
      `${protocol}//${host}/ws?XTransformPort=${BACKEND_PORT}`,
      // Direct backend path using 127.0.0.1 (forces IPv4 to match uvicorn bind)
      `${protocol}//127.0.0.1:${BACKEND_PORT}/ws`,
      // Direct backend path using resolved host
      `${protocol}//${hostname || 'localhost'}:${BACKEND_PORT}/ws`,
    ]

    const listeners: Record<string, Array<(data?: unknown) => void>> = {}
    const sendQueue: any[] = []
    let socket: WebSocket | null = null
    let connected = false
    let closedByClient = false
    let activeUrlIndex = 0

    const socketProxy = {
      on: (event: string, callback: (data?: unknown) => void) => {
        if (!listeners[event]) listeners[event] = []
        listeners[event].push(callback)
      },
      emit: (event: string, data: any) => {
        if (socket?.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({ type: event, ...data }))
        } else {
          sendQueue.push({ type: event, ...data })
        }
      },
      send: (data: any) => {
        if (socket?.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify(data))
        } else {
          sendQueue.push(data)
        }
      },
      disconnect: () => {
        closedByClient = true
        if (socket) {
          socket.onopen = null
          socket.onclose = null
          socket.onerror = null
          socket.onmessage = null
          socket.close()
        }
      },
      get readyState() {
        return socket?.readyState ?? WebSocket.CLOSED
      },
    }

    const connectTo = (urlIndex: number) => {
      if (socket) {
        socket.onopen = null
        socket.onclose = null
        socket.onerror = null
        socket.onmessage = null
        socket.close()
      }
      activeUrlIndex = urlIndex
      const currentSocket = new WebSocket(wsUrls[urlIndex])
      socket = currentSocket

      currentSocket.onopen = () => {
        if (socket !== currentSocket) return
        connected = true
        options?.onConnect?.()
        listeners.connect?.forEach(cb => cb())
        while (sendQueue.length > 0 && socket?.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify(sendQueue.shift()))
        }
      }

      currentSocket.onclose = () => {
        if (socket !== currentSocket) return
        if (closedByClient) {
          options?.onDisconnect?.()
          listeners.disconnect?.forEach(cb => cb())
          return
        }

        if (!connected && urlIndex < wsUrls.length - 1) {
          connectTo(urlIndex + 1)
          return
        }

        options?.onDisconnect?.()
        listeners.disconnect?.forEach(cb => cb())
      }

      currentSocket.onerror = () => {
        if (socket !== currentSocket) return
        if (!connected) {
          currentSocket.close()
        }
      }

      currentSocket.onmessage = (event) => {
        if (socket !== currentSocket) return
        try {
          const message = JSON.parse(event.data)
          const type = message.type
          const data = message.data || message

          if (type && listeners[type]) {
            listeners[type].forEach(cb => cb(data))
          }

          if (type) {
            options?.onEvent?.(type, data)
          }
        } catch (err) {
          console.warn('Failed to parse WebSocket message:', err)
        }
      }
    }

    connectTo(0)

    return {
      disconnect: () => {
        closedByClient = true
        if (socket) {
          socket.onopen = null
          socket.onclose = null
          socket.onerror = null
          socket.onmessage = null
          socket.close()
        }
      },
      socket: socketProxy,
    }
  } catch (_e) {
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
