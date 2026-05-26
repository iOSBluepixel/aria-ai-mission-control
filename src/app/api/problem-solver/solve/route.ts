import { NextRequest } from 'next/server'

export async function POST(req: NextRequest) {
  const body = await req.json()

  // Proxy SSE stream from Python backend
  const backendUrl = 'http://localhost:8080/problem-solver/solve'

  try {
    const backendRes = await fetch(backendUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })

    if (!backendRes.ok || !backendRes.body) {
      return new Response(
        `data: ${JSON.stringify({ type: 'solve:error', message: 'Backend unavailable' })}\n\ndata: {"type":"solve:done"}\n\n`,
        { headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' } }
      )
    }

    // Pass through the SSE stream directly
    return new Response(backendRes.body, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
      },
    })
  } catch (_err) {
    return new Response(
      `data: ${JSON.stringify({ type: 'solve:error', message: 'Backend connection failed' })}\n\ndata: {"type":"solve:done"}\n\n`,
      { headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' } }
    )
  }
}
