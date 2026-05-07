import { NextResponse } from 'next/server'

export async function GET() {
  return NextResponse.json({
    status: 'operational',
    services: {
      ollama: { status: 'running', models: 5, version: '0.5.7' },
      vectorDb: { status: 'running', collections: 3, documents: 247 },
      agents: { status: 'ready', count: 8, active: 0 },
      inference: { status: 'idle', queue: 0, avgLatency: '1.2s' },
    },
    hardware: {
      gpu: 'Apple M4 GPU',
      ram: '16 GB Unified',
      storage: '80 GB Available',
      neuralEngine: 'Active',
    },
  })
}
